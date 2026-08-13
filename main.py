#!/usr/bin/env python3
import os
import re
import sys
from pathlib import Path

try:
    import readline
    HistoryFile = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".history")
    try:
        readline.read_history_file(HistoryFile)
    except OSError:
        pass
except ImportError:
    readline = None
    HistoryFile = None

IgnoreFileName = "ignore.count"

IgnoreExample = """#ignore.count
# One entry per line, relative to this codebase (the root).
# Leading "/" or "./" accepted. "*" is a wildcard, a trailing "/"
# ignores a whole folder. Nothing outside this codebase is scanned.
"/Assets/Fonts/*",
"/Developer/*",
"/.git/*",
"/*.lock",
"""

CodeExtensions = {
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".dart", ".html", ".htm", ".css", ".scss", ".sass", ".less",
    ".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".hh",
    ".asm", ".s", ".inc",
    ".py", ".pyw", ".java", ".kt", ".kts", ".go", ".rs",
    ".cs", ".php", ".rb", ".swift", ".m", ".mm", ".lua",
    ".sh", ".bash", ".zsh", ".fish", ".ps1", ".bat", ".cmd",
    ".sql", ".json", ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".md", ".rst", ".tex", ".svg",
    ".pl", ".pm", ".r", ".jl", ".scala", ".groovy", ".vb", ".fs",
    ".fsx", ".ex", ".exs", ".erl", ".hrl", ".clj", ".cljs",
}

CodeFilenames = {
    "makefile", "cmakelists.txt", "dockerfile", "gemfile", "rakefile",
    "justfile", "procfile",
}


def PrintIgnoreHint() -> None:
    print("  No valid ignore.count in the root. Expected format:")
    for line in IgnoreExample.splitlines():
        print(f"    {line}")


def AskYesNo(Prompt: str) -> bool:
    while True:
        Answer = input(Prompt + " [y/N]: ").strip().lower()
        if Answer in ("y", "yes"):
            return True
        if Answer in ("n", "no", ""):
            return False
        print("Please answer 'y' or 'n'.")


def LoadIgnoreCount(RootFolder: Path):
    IgnorePath = RootFolder / IgnoreFileName
    if not IgnorePath.exists():
        PrintIgnoreHint()
        return None

    try:
        RawText = IgnorePath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        PrintIgnoreHint()
        return None

    IgnorePatterns = []
    for Line in RawText.splitlines():
        CleanLine = Line.strip()
        if not CleanLine or CleanLine.startswith("#"):
            continue
        Entry = CleanLine.rstrip(",").strip().strip("'\"").strip()
        if not Entry:
            continue
        Entry = Entry.replace("\\", "/")
        if Entry.startswith(".."):
            continue
        if not (Entry.startswith("/") or Entry.startswith("./") or Entry == "*"):
            continue
        RelativePath = Entry.lstrip("./").lstrip("/")
        if RelativePath.endswith("/"):
            RelativePath = RelativePath[:-1]
        if not RelativePath:
            continue
        Pattern = re.compile(GlobToRegex(RelativePath))
        IgnorePatterns.append(Pattern)
    if not IgnorePatterns:
        PrintIgnoreHint()
        return None
    return IgnorePatterns


def GlobToRegex(GlobPattern: str) -> str:
    Chunks = ["^"]
    Index = 0
    while Index < len(GlobPattern):
        Character = GlobPattern[Index]
        if Character == "*":
            while Index < len(GlobPattern) and GlobPattern[Index] == "*":
                Index += 1
            Chunks.append(".*")
        elif Character == "?":
            Chunks.append(".")
            Index += 1
        else:
            Chunks.append(re.escape(Character))
            Index += 1
    Chunks.append("$")
    return "".join(Chunks)


def IsCountedAsIgnored(RelativePath: str, IgnorePatterns, IsDirectory: bool) -> bool:
    for Pattern in IgnorePatterns:
        if Pattern.match(RelativePath) or (IsDirectory and Pattern.match(RelativePath + "/")):
            return True
    return False


def GitGlobToRegex(GlobPattern: str) -> str:
    Chunks = []
    Index = 0
    Length = len(GlobPattern)
    while Index < Length:
        Character = GlobPattern[Index]
        if Character == "*":
            if Index + 1 < Length and GlobPattern[Index + 1] == "*":
                Index += 2
                Chunks.append(".*")
                if Index < Length and GlobPattern[Index] == "/":
                    Index += 1
            else:
                Chunks.append("[^/]*")
                Index += 1
        elif Character == "?":
            Chunks.append("[^/]")
            Index += 1
        elif Character == "[":
            CloseIndex = GlobPattern.find("]", Index + 1)
            if CloseIndex == -1:
                Chunks.append(r"\[")
                Index += 1
            else:
                ClassBody = GlobPattern[Index + 1:CloseIndex]
                if ClassBody.startswith("!"):
                    ClassBody = "^" + ClassBody[1:]
                Chunks.append("[" + ClassBody + "]")
                Index = CloseIndex + 1
        elif Character == "\\" and Index + 1 < Length:
            Chunks.append(re.escape(GlobPattern[Index + 1]))
            Index += 2
        else:
            Chunks.append(re.escape(Character))
            Index += 1
    return "".join(Chunks)


def ParseGitFile(Content: str) -> list:
    Rules = []
    for RawLine in Content.splitlines():
        Line = RawLine.strip()
        if not Line or Line.startswith("#"):
            continue
        if Line.startswith("\\#"):
            Line = Line[1:]
        Negated = False
        if Line.startswith("!"):
            Negated = True
            Line = Line[1:]
        if not Line:
            continue
        DirectoryOnly = Line.endswith("/")
        if DirectoryOnly:
            Line = Line[:-1]
        if not Line:
            continue
        if Line.startswith("/"):
            Line = Line[1:]
        HasSlash = "/" in Line
        RegexRule = re.compile(GitGlobToRegex(Line))
        Rules.append((Negated, DirectoryOnly, HasSlash, RegexRule))
    return Rules


def LoadGitignoreRules(RootFolder: str, RelativeDirectory: str, Cache: dict) -> list:
    if RelativeDirectory in Cache:
        return Cache[RelativeDirectory]

    RuleChain = []
    DirectoryPrefixes = [""]
    if RelativeDirectory:
        PathParts = RelativeDirectory.split("/")
        DirectoryPrefixes.extend(
            "/".join(PathParts[:Chunk]) for Chunk in range(1, len(PathParts) + 1)
        )
    for Prefix in DirectoryPrefixes:
        Parsed = Cache.get(Prefix)
        if Parsed is None:
            GitIgnorePath = os.path.join(RootFolder, Prefix, ".gitignore")
            try:
                if os.path.isfile(GitIgnorePath):
                    with open(GitIgnorePath, "r", encoding="utf-8", errors="replace") as Handle:
                        Parsed = [(Prefix, *Rule) for Rule in ParseGitFile(Handle.read())]
                else:
                    Parsed = []
            except OSError:
                Parsed = []
            Cache[Prefix] = Parsed
        RuleChain.extend(Parsed)
    Cache[RelativeDirectory] = RuleChain
    return RuleChain


def IsGitIgnored(RuleChain: list, RelativePath: str, IsDirectory: bool) -> bool:
    Ignored = False
    for Base, Negated, DirectoryOnly, HasSlash, RegexRule in RuleChain:
        if DirectoryOnly and not IsDirectory:
            continue
        SubPath = RelativePath
        if Base:
            if not (SubPath == Base or SubPath.startswith(Base + "/")):
                continue
            SubPath = SubPath[len(Base) + 1:]
        MatchTarget = SubPath if HasSlash else RelativePath.rsplit("/", 1)[-1]
        if RegexRule.match(MatchTarget):
            Ignored = not Negated
    return Ignored


def IsCodeFile(BaseName: str) -> bool:
    LowerName = BaseName.lower()
    if LowerName in CodeFilenames:
        return True
    return Path(LowerName).suffix in CodeExtensions


def Main() -> None:
    if len(sys.argv) > 1:
        TargetPath = Path(sys.argv[1])
    else:
        RawPath = input("Path to codebase (folder): ").strip().strip('"')
        if readline is not None:
            try:
                readline.write_history_file(HistoryFile)
            except OSError:
                pass
        TargetPath = Path(RawPath)

    RootFolder = TargetPath.resolve()
    if not RootFolder.is_dir():
        print(f"Error: {TargetPath} is not a folder.")
        sys.exit(1)

    IgnorePatterns = LoadIgnoreCount(RootFolder)
    if IgnorePatterns is None:
        if not AskYesNo(
            "Are you sure to continue? There's no ignore.count file. "
            "Assets that are in .js (e.g FontAwesome JS files), .svg, etc. might also be counted in the total count."
        ):
            print("Aborted.")
            sys.exit(0)
        IgnorePatterns = []
    RuleCache = {}

    TotalFiles = 0
    TotalLines = 0
    for Directory, SubDirectories, FileNames in os.walk(RootFolder):
        RelativeDirectory = os.path.relpath(Directory, RootFolder).replace(os.sep, "/")
        if RelativeDirectory == ".":
            RelativeDirectory = ""
        SubDirectories.sort()
        FileNames.sort()
        GitRules = LoadGitignoreRules(RootFolder, RelativeDirectory, RuleCache)

        for SubDirectory in list(SubDirectories):
            if SubDirectory == ".git":
                SubDirectories.remove(SubDirectory)
                continue
            ChildRelativePath = RelativeDirectory + "/" + SubDirectory if RelativeDirectory else SubDirectory
            if IsCountedAsIgnored(
                ChildRelativePath, IgnorePatterns, True
            ) or IsGitIgnored(GitRules, ChildRelativePath, True):
                SubDirectories.remove(SubDirectory)

        for FileName in FileNames:
            if FileName == ".git":
                continue
            FileRelativePath = RelativeDirectory + "/" + FileName if RelativeDirectory else FileName
            if not IsCodeFile(FileName):
                continue
            if IsCountedAsIgnored(FileRelativePath, IgnorePatterns, False) or IsGitIgnored(
                GitRules, FileRelativePath, False
            ):
                continue
            try:
                with open(os.path.join(Directory, FileName), "rb") as Handle:
                    LineCount = sum(1 for _ in Handle)
            except OSError:
                continue
            TotalFiles += 1
            TotalLines += LineCount
            print(f"{LineCount:>8}  {FileRelativePath}")

    print()
    print(f"Total files in this codebase (folder): {TotalFiles}")
    print(f"Total lines across all files in this codebase (folder): {TotalLines}")


if __name__ == "__main__":
    Main()
