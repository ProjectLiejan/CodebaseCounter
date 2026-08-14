# Codebase Counter

A tiny tool that counts lines of code in a folder. It walks through the
codebase, counts every line, and shows you the total
when it's done.

## How to run

```bash
python main.py
```

Then type (or paste) the path to your codebase folder and press Enter.
You can also pass the path directly:

```bash
python main.py /path/to/your/codebase
```

## What it does

- Counts code files only: `.js`, `.dart`, `.html`, `.css`, `.c`, `.asm`
  and many more. Images, fonts and other resources are usually skipped.
- Shows each file's line count, then the total number of files and lines.
- Never changes anything in your codebase. It only reads. So your codebase is safe, you can inspect the program.

## Ignoring files

### ignore.count

Put a file named `ignore.count` in the root of the codebase to skip
files or folders:

```text
#ignore.count
"/Assets/Fonts/*",
"/Developer/*",
"/.git/*",
```

- One entry per line, relative to the codebase root.
- `/` and `./` at the start both work, `*` is a wildcard.
- A trailing `/` skips a whole folder.
- Nothing outside the codebase can be ignored.

If the file is missing, you'll be asked to confirm before continuing. Just to let you know it may not be accurate, especially for assets like fontawesome's .js and .css files.

### .gitignore

Any `.gitignore` files in the codebase are respected too, so common
rules like `build/`, `*.log` or `node_modules/` are handled the same
way git does, including negations (`!`) and nested `.gitignore` files.

## Additional Features

- Arrow keys work while typing the path (left/right to move, up/down
  to scroll through previous paths).
- Your previously used paths are remembered in a `.history` file next
  to the program's folder.