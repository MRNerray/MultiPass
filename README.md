# MultiPass by Critica

**A local password manager for Windows and Linux** that keeps logins and passwords in a single encrypted file on your computer — no cloud, no accounts, no subscriptions.

**Project website:** https://mrnerray.github.io/MultiPass/ — the page source is [docs/index.html](docs/index.html) (a single self-contained HTML file)

[Русская версия](README.ru.md)

---

## What's new in 1.1.2

- **New interface — pywebview + HTML/CSS/JS** — the GUI is rewritten as a web interface in a native pywebview window. True Liquid Glass: CSS `backdrop-filter: blur`, an animated aurora background, noise, glass panels and modal windows, gradient highlights and a frameless title bar. The Python backend is kept: encryption, 241 languages, generator, themes, New Year mode, export/import. The old Tk interface is kept as `src\multipass_tk.py`
- **100 built-in services** — the service list grew from 50 to 100 unique entries: VK, Yandex, banks, mobile operators, marketplaces, delivery, cinemas, music, clouds and more
- **Linux version** — a separate `Desktop\MultiPass\Linux` folder with sources and the `run.sh`, `run-cli.sh`, `install.sh` and `build_linux.sh` scripts. Native Linux window frame, a Linux theme in the Yaru style, DejaVu Sans fonts, a PNG icon and XDG data paths. The Linux sources are updated for the new web interface
- **Version and builds** — version bumped to 1.1.2 in the metadata of `multipass.exe` and `multipass-cli.exe`, in the installer and uninstaller, in the installer greeting in all 241 languages, in `install.json` and README; rebuilt `multipass.exe`, `multipass-cli.exe`, `Uninstall.exe` and `MultiPass-Setup.exe`; updated `Desktop\MultiPass`, `Desktop\MultiPass\Windows` and the installed copy in `%APPDATA%\Critica\MultiPass`

## What's new in 1.1

- **New Year mode** — a small **«🎄 Switch to New Year mode»** button in the Settings window, to the right of the «Color theme» heading (translated into all 241 interface languages). Clicking it turns on the Midnight theme and adds a festive garland under the window header: blinking lights, Christmas-tree baubles with highlights and snowflakes; the window title becomes «MultiPass ❄»
- Clicking the button again (**«🎄 Exit New Year mode»**) removes the decorations; Midnight stays on. Selecting any other theme turns the mode off automatically
- The state is saved in `data/settings.json` (`new_year`)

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
- **Liquid Glass web interface** — pywebview + HTML/CSS/JS: animated aurora background, noise, glass panels and modal windows, gradient highlights and a frameless title bar
- **Two interfaces** — the pywebview web GUI and a console CLI sharing the same vault; the previous Tk GUI is kept as `src\multipass_tk.py`
- **100 built-in services** — suggestions for the service field when adding an entry: VK, Yandex, banks, mobile operators, marketplaces, delivery, cinemas, music, cloud storage and more
- **7 color themes** — dark, midnight, forest, sunset, light, sand, ocean; the Linux edition adds a «Linux» theme in the Yaru style and uses it by default
- **New Year mode** — one button in Settings turns on the Midnight theme, adds a garland under the window header (blinking lights, baubles with highlights, snowflakes) and changes the title to «MultiPass ❄»; the state is stored in `settings.json` (`new_year`) and resets when another theme is selected
- **241 interface languages** — Russian, English, Kazakh, German, French, Spanish, Chinese, Japanese, and 230 more, from Arabic to Zulu
- **User profile** — the app greets you by the name you enter once
- **Windows and Linux** — an installer and uninstaller for Windows 10/11, standalone executables, and a Linux edition with `run.sh`, `run-cli.sh`, `install.sh` and `build_linux.sh`

## Tech stack

- Python 3 (standard library: `hashlib`, `hmac`, `secrets`, `json`)
- [pywebview](https://pywebview.flowrl.com/) — native window and Python↔JS bridge for the web interface
- HTML / CSS / JavaScript — the Liquid Glass interface (`web/index.html`, `web/style.css`, `web/app.js`): `backdrop-filter: blur`, animated aurora background, noise, glass panels and modal windows
- [customtkinter](https://github.com/TomSchimansky/CustomTkinter) — the kept Tk interface (`src\multipass_tk.py`) and the custom installer UI
- [Pillow](https://python-pillow.org/) — images, icons and theme rendering
- [zxcvbn](https://github.com/dropbox/zxcvbn) — password strength estimation
- PyInstaller — standalone executables (Windows and Linux)
- A custom Python installer (Inno-style UI)

## Quick start

### Option A — run the ready-made build (Windows)

No Python needed. Ready builds live in `dist\`, in `Desktop\MultiPass` and in `Desktop\MultiPass\Windows`:

| File | Purpose |
| --- | --- |
| `multipass.exe` | GUI application (pywebview + HTML/CSS/JS) — just double-click |
| `multipass-cli.exe` | Command-line version — run from a terminal |
| `MultiPass-Setup.exe` | Installer for the GUI version |
| `Uninstall.exe` | Uninstaller |

On first launch the app asks for your name and lets you create a master password. The vault is created next to the executable in `data\multipass.dat`; backups go to `backups\multipass.bak`.

To run the CLI build from a terminal:

```bat
cd dist
multipass-cli.exe
```

### Option B — run from source (Windows)

Requirements: Windows, Python 3.10+ (tested on 3.13).

```powershell
# 1. Go to the project folder
cd Chat-9

# 2. (Recommended) create a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install pywebview customtkinter pillow zxcvbn

# 4. Run the GUI (pywebview web interface)
python src\multipass.py

# or the kept Tk interface
python src\multipass_tk.py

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

### Option C — Linux edition

The Linux edition lives in `Desktop\MultiPass\Linux` and contains the sources, the `web/` assets and scripts. Requirements: Python 3 with `pywebview` and the same Python dependencies (`pip install pywebview customtkinter pillow zxcvbn`; on Debian/Ubuntu also `python3-tk` and the WebKit/GTK runtime for pywebview).

```bash
cd Linux
./run.sh          # GUI (web interface)
./run-cli.sh      # console version

bash install.sh        # install for the current user (~/.local, desktop entry, icon)
bash build_linux.sh    # build standalone binaries (run on Linux; no cross-compile from Windows)
```

Linux specifics: native Linux window frame, the default «Linux» theme in the Yaru style (accent `#E95420`), `DejaVu Sans` / `DejaVu Sans Mono` fonts, a PNG icon, and XDG data paths (`~/.local/share/Critica/MultiPass/data` and `.../backups`, overridable with `MULTIPASS_HOME`). See `Linux/README_LINUX.md` for details.

## Usage

**GUI**

1. Enter your name — the app will greet you by it.
2. Create a master password (or log in with the existing one) to unlock/decrypt the vault.
3. Add entries: service (pick from 100 suggestions or type your own), login, password (generate a strong one with one click).
4. Use the search box to filter entries; edit, delete, export or import them from the interface.
5. Change the theme and language in the sidebar / title bar.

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
│   ├── multipass.py       GUI entry point (launches the pywebview web interface)
│   ├── web_ui.py          pywebview window and Python backend API
│   ├── multipass_tk.py    previous Tk interface (kept)
│   ├── multipass_cli.py   CLI entry point
│   ├── crypto.py          scrypt KDF, HMAC-SHA256 keystream, MAC
│   ├── vault_core.py      encrypted vault, backups, export/import
│   ├── passwords.py       generator and strength levels
│   ├── services.py        100 built-in services
│   ├── i18n.py            241 languages, UI strings
│   ├── theme.py           7 color themes (+ the Linux theme)
│   ├── ui_*.py            Tk interface screens (auth, main, dialogs, base widgets)
│   ├── settings.py        language, theme and New Year mode persistence
│   └── paths.py           data locations
├── web/                   Liquid Glass interface (index.html, style.css, app.js, icon.png)
├── installer/             custom setup/uninstall UI
├── assets/                icon and images
├── docs/                  site source (index.html) and presentation
├── dist/                  ready-to-run builds (multipass.exe, multipass-cli.exe, Uninstall.exe, MultiPass-Setup.exe)
├── *.spec                 PyInstaller build specs
└── test_*.py              GUI/CLI/installer test scripts
```

The Linux edition is a separate folder — `Desktop\MultiPass\Linux` — with its own `src/`, `web/`, `assets/`, `run.sh`, `run-cli.sh`, `install.sh`, `build_linux.sh` and `README_LINUX.md`.

## Where data is stored

**Windows** — all data lives next to the executable (or the project root when run from source):

| Path | Contents |
| --- | --- |
| `data/multipass.dat` | Encrypted vault (MPV2 format) |
| `backups/multipass.bak` | Previous vault version |
| `data/settings.json` | Language, theme and New Year mode (`new_year`) |
| `data/name.txt` | User name |
| `data/multipass.txt` | Legacy plain-text vault (migrated and removed on first encrypted save) |

**Linux** — XDG paths: `~/.local/share/Critica/MultiPass/data` and `~/.local/share/Critica/MultiPass/backups` (override with `MULTIPASS_HOME`). The file formats are the same as on Windows.

> Keep `data/multipass.dat` and your master password safe. There is no recovery: without the master password the vault cannot be decrypted.

## Security notes

- The vault file contains a 64-byte header (salt, nonce, MAC) followed by the ciphertext; both are authenticated, so a wrong password or a tampered file is rejected.
- On Windows the vault, backups and export files are marked hidden.
- This is a local, offline tool: it does not sync, does not phone home and does not store any data outside the project folder.

## License

Add a `LICENSE` file before publishing. © Critica.
