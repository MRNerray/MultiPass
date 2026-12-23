# MultiPass by Critica

**A local password manager for Windows** that keeps logins and passwords in a single encrypted file on your computer — no cloud, no accounts, no subscriptions.

**Project website:** https://mrnerray.github.io/MultiPass/ 

[Русская версия](README.ru.md)

---

## What's new in 1.1

- **New Year mode** — a small **«🎄 Switch to New Year mode»** button in the Settings window, to the right of the «Color theme» heading (translated into all 241 interface languages). Clicking it turns on the Midnight theme and adds a festive garland under the window header: blinking lights, Christmas-tree baubles with highlights and snowflakes; the window title becomes «MultiPass ❄»
- Clicking the button again (**«🎄 Exit New Year mode»**) removes the decorations; Midnight stays on. Selecting any other theme turns the mode off automatically
- The state is saved in `data/settings.json` (`new_year`)
- Version bumped to **1.1.0** — metadata of `multipass.exe` and `multipass-cli.exe`, the «MultiPass 1.1» label in the installer and uninstaller, and the version string in the setup window

## What's new in 1.0

- **Interface translated into 241 languages** — all UI strings are available in 241 locales, from Russian and English to rare and regional languages (241 entries in `LANGS` / `STRINGS`)
- Translation files for all languages are published and included in the build
- Everything else works as before: encrypted vault, generator, export/import, GUI and CLI

## Features

- **Encrypted vault** — one file protected by a master password; entries are encrypted with an HMAC-SHA256 keystream, keys are derived with scrypt (`N=2^15, r=8, p=1`, 64-byte output), and integrity is checked with HMAC-SHA256 (encrypt-then-MAC)
- **Safe writes** — every save creates a backup (`backups/multipass.bak`) and replaces the vault atomically
- **Password generator** — configurable length (8–64), guaranteed mix of lowercase, uppercase, digits and symbols, never equals the master password
- **Strength assessment** — zxcvbn-based score with four levels (Low → Legend)
- **Encrypted export/import** — vault entries are exported to a password-protected `MPX2` file and imported back
- **Legacy migration** — the old plain-text vault (`data/multipass.txt`) is read and converted to the encrypted format on first save
- **Two interfaces** — a full GUI and a console CLI
- **7 color themes** — dark, midnight, forest, sunset, light, sand, ocean
- **New Year mode** — one button in Settings turns on the Midnight theme, adds a garland under the window header (blinking lights, baubles with highlights, snowflakes) and changes the title to «MultiPass ❄»; the state is stored in `settings.json` (`new_year`) and resets when another theme is selected
- **241 interface languages** — Russian, English, Kazakh, German, French, Spanish, Chinese, Japanese, and 230 more, from Arabic to Zulu
- **User profile** — the app greets you by the name you enter once
- **Installer and uninstaller** for Windows

## Tech stack

- Python 3 (standard library: `tkinter`, `hashlib`, `hmac`, `secrets`, `json`)
- [customtkinter](https://github.com/TomSchimansky/CustomTkinter) — GUI widgets
- [Pillow](https://python-pillow.org/) — images, icons and theme rendering
- [zxcvbn](https://github.com/dropbox/zxcvbn) — password strength estimation
- PyInstaller — standalone executables
- A custom Python installer (Inno-style UI built on customtkinter)

## Quick start

### Option A — run the ready-made build (Windows)

No Python needed.

| File | Purpose |
| --- | --- |
| `multipass.exe` (or `dist-final\multipass.exe`) | GUI application — just double-click |
| `multipass-cli.exe` (or `dist-final\multipass-cli.exe`) | Command-line version — run from a terminal |
| `dist-installer\MultiPass-Setup.exe` | Installer for the GUI version |

On first launch the app asks for your name and lets you create a master password. The vault is created next to the executable in `data\multipass.dat`; backups go to `backups\multipass.bak`.

To run the CLI build from a terminal:

```bat
cd dist-final
multipass-cli.exe
```

### Option B — run from source

Requirements: Windows, Python 3.10+ (tested on 3.13), Tk included with the standard installer.

```powershell
# 1. Go to the project folder
cd Chat-9

# 2. (Recommended) create a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install customtkinter pillow zxcvbn

# 4. Run the GUI
python src\multipass.py

# or run the CLI
python src\multipass_cli.py
```

> Note: the CLI prints its menu in Russian while the GUI is fully multilingual.

To build standalone executables yourself, install PyInstaller and use the bundled spec files:

```powershell
pip install pyinstaller
pyinstaller multipass.spec
pyinstaller multipass-cli.spec
```

The builds will appear in `dist\`.

## Usage

**GUI**

1. Enter your name — the app will greet you by it.
2. Create a master password (or log in with the existing one) to unlock/decrypt the vault.
3. Add entries: service, login, password (generate a strong one with one click).
4. Use the search box to filter entries; edit, delete, export or import them from the interface.
5. Change the theme and language in the sidebar.

**CLI menu**

```
1. List          2. Show password   3. Add        4. Delete
5. Generate      6. Check password  7. Edit       8. Find
9. Change master 10. Export         11. Import   0. Exit
```

## Project structure

```
Chat-9/
├── src/                   source code
│   ├── multipass.py       GUI entry point (customtkinter)
│   ├── multipass_cli.py   CLI entry point
│   ├── crypto.py          scrypt KDF, HMAC-SHA256 keystream, MAC
│   ├── vault_core.py      encrypted vault, backups, export/import
│   ├── passwords.py       generator and strength levels
│   ├── i18n.py            241 languages, UI strings
│   ├── theme.py           7 color themes
│   ├── ui_*.py            GUI screens (auth, main, dialogs, base widgets)
│   ├── settings.py        language and theme persistence
│   └── paths.py           data locations
├── installer/             custom setup/uninstall UI
├── assets/                icon and images
├── docs/                  presentation
├── dist-final/            ready-to-run executables (multipass.exe, multipass-cli.exe)
├── dist-installer/        ready-to-run installer (MultiPass-Setup.exe)
├── *.spec                 PyInstaller build specs
└── test_*.py              GUI/CLI/installer test scripts
```

## Where data is stored

All data lives next to the executable (or the project root when run from source):

| Path | Contents |
| --- | --- |
| `data/multipass.dat` | Encrypted vault (MPV2 format) |
| `backups/multipass.bak` | Previous vault version |
| `data/settings.json` | Language, theme and New Year mode (`new_year`) |
| `data/name.txt` | User name |
| `data/multipass.txt` | Legacy plain-text vault (migrated and removed on first encrypted save) |

> Keep `data/multipass.dat` and your master password safe. There is no recovery: without the master password the vault cannot be decrypted.

## Security notes

- The vault file contains a 64-byte header (salt, nonce, MAC) followed by the ciphertext; both are authenticated, so a wrong password or a tampered file is rejected.
- On Windows the vault, backups and export files are marked hidden.
- This is a local, offline tool: it does not sync, does not phone home and does not store any data outside the project folder.
- The vault file contains a 64-byte header (salt, nonce, MAC) followed by the ciphertext; both are authenticated, so a wrong password or a tampered file is rejected.
- On Windows the vault, backups and export files are marked hidden.
- This is a local, offline tool: it does not sync, does not phone home and does not store any data outside the project folder.

