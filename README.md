# EXTRACT_ENV

Python utility to scan a root folder recursively, find project `.env` and `.env.local` files, and copy them into a mirrored export folder with renamed filenames.

## Requirements

- Python 3.14 or newer

## Create a Python environment

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

### Git Bash on Windows

Use the Bash activation script, not `Activate.ps1`.

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install --upgrade pip
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

This project uses only the Python standard library, so there are no extra packages to install.

If you got:

```text
bash: ..venvScriptsActivate.ps1: command not found
```

that happened because Bash tried to run the PowerShell activation script. In Bash or Git Bash, use:

```bash
source .venv/Scripts/activate
```

## Run the script

### Default output location

This creates the export folder in the current working directory when that is safe.

```powershell
python extract_env.py "C:\path\to\source-root"
```

If the input root is `source-root`, the script creates:

```text
<current-working-directory>\source-root\
```

If the current working directory would place the export inside the source tree, the script automatically falls back to:

```text
<nearest-safe-parent>\extract_env_exports\<input-root-name>\
```

### Custom output location

Use `--output-base` to choose where the export root is created.

```powershell
python extract_env.py "C:\path\to\source-root" --output-base "C:\path\to\exports"
```

This creates:

```text
C:\path\to\exports\source-root\
```

## Example

Source tree:

```text
source-root/
  project-group/
    service-api/.env
    web-client/.env.local
    content-admin/.env
```

Command:

```powershell
python extract_env.py "C:\projects\source-root" --output-base "C:\exports"
```

Result:

```text
C:\exports\source-root\
  project-group\
    service-api.env
    web-client.env.local
    content-admin.env
```

## Behavior

- Scans recursively under the selected root folder
- Treats any folder containing `.env` or `.env.local` as a project folder
- Copies both files if both exist
- Skips common generated/vendor folders:
  `.git`, `node_modules`, `.next`, `dist`, `build`, `venv`, `.venv`, `__pycache__`
- Deletes an existing export folder before creating a fresh snapshot
- Fails fast on invalid paths or copy errors
- Automatically chooses a safe fallback output folder when the default location overlaps the source tree
- Still rejects an explicitly provided `--output-base` when it overlaps the source tree

## Run tests

```powershell
python -m unittest discover -s tests -v
```
