# MultiPass by Critica

**A local password manager for Windows, Linux and Android** that keeps logins and passwords in a single encrypted file on your device — no cloud, no accounts, no subscriptions.

**Project website:** https://mrnerray.github.io/MultiPass/ — the page source is [docs/index.html](docs/index.html) (a single self-contained HTML file)

**Releases:** https://github.com/MRNerray/MultiPass/releases — ready Windows and Android builds, the Linux archive and source archives

**Channels:** [VK Video](https://vkvideo.ru/@club244495332) · [MAX](https://max.ru/join/L11YEkfwF6BXE8D17MwyvMmBgjnSTQRrNBbBO6kBYpw) — project news and videos

[Русская версия](README.ru.md)

---

## What's new in 1.2.3 (Android)

- **Android app 1.2.3** — `MultiPass-Android-1.2.3.apk` (versionCode 123): a native Android 8.0+ application (Java, no Google dependencies)
- **Argon2id and a format shared with Windows/Linux** — the key is derived with Argon2id (64 MiB, 2 iterations, 2 lanes, BouncyCastle 1.80); the vault (`MPV5`) and export (`MPX5`) are desktop-compatible: AES-256-GCM, the KDF header is authenticated as associated data. Old Android `MPV1` vaults (PBKDF2, 120 000 iterations) are opened and migrate automatically on unlock
- **Entries and tools** — service (350 built-in suggestions), login, password, URL, category, folder, tags, notes, TOTP (RFC 6238), favourite, pin, password-change reminder, secure notes and entry kinds (bank card, document, API key, SSH key, Wi-Fi, licence, note); password history, attachments (up to 10 MB per file, 25 MB per entry, 50 files), search
- **Interface and tools** — 17 themes and an animated aurora background; generator of passwords and passphrases (EFF Large Wordlist, 7772 words), password audit, trash, activity journal, backups (5 latest), Have I Been Pwned breach check (k-anonymity), `.mpvault` export/import, CSV import, master password change
- **Desktop sources** — `Windows/src` and `Linux/src`: `crypto.py` — KDF input v2 (master password plus domain-separated HMAC of the second factor), reading old vaults with the previous second-factor format (legacy fallback) and best-effort buffer wiping via `ctypes.memset`; `login_guard.py` — `security.json` v3 with a machine tag: moving to another computer does not block login, corruption on the same machine is treated as a bypass attempt
- **Version 1.2.3** — `MultiPass-Android-1.2.3.apk`; if version 1.4.0 is installed (versionCode 140), uninstall it first — Android does not install an update with a lower versionCode (123). The Windows and Linux builds are unchanged from 1.3.0

## What's new in 1.3.0

- **Argon2id instead of scrypt** — the vault key is derived with Argon2id (64 MiB, 2 lanes, iterations auto-calibrated to the machine for ≈0.5 s); new `MPV5` / `MPX5` / `MPJ4` format: KDF parameters are stored in the header and authenticated as associated data; older `MPV4` / `MPV3` / `MPV2` vaults are read and migrate automatically on unlock
- **Second factor** — a `MultiPass keyfile v1` key file or two `MPR1-…` recovery codes (Shamir 2-of-3) are mixed into the master password when deriving the key
- **Window screen-capture protection** — Windows cannot capture the window via Print Screen, OBS or screen sharing (`WDA_EXCLUDEFROMCAPTURE`); passwords blur when focus is lost; process crash dumps are disabled
- **Panic mode `Ctrl+Alt+P`** — instantly locks the vault, clears the clipboard, hides the window to the tray and wipes data from memory
- **Re-authentication** — the master password is requested before export, entry deletion and backup restore
- **Import and backup protection** — 1Password `.1pux` import; zip-bomb and path-traversal checks, attachment limits, warnings about dangerous extensions; automatic backup integrity verification
- **Action journal — HMAC chain** — events are linked into a chain (`seq`, `prev`, `mac`) with a `verify()` integrity check
- **Signed Ed25519 updates** — manifest `{version, url, sha256, signature}`; Ed25519 signature over `version|url|sha256`, HTTPS only, the file is checked against SHA-256 (up to 300 MB)
- **Version 1.3.0** — `multipass.exe`, `multipass-cli.exe`, `Uninstall.exe` and `MultiPass-Setup.exe` rebuilt

## What's new in 1.2.2 — technical security update

**1.2.2 is a technical security update:** stronger cryptography, login protection and private data storage.

- **Cryptography — AES-256-GCM** — the custom crypto scheme is replaced by AES-256-GCM from the `cryptography` library; the key is derived with scrypt (`N=2^17, r=8, p=1`, maxmem 256 MB; vault unlock ≈ 0.36 s). New `MPV4` / `MPX4` / `MPJ3` formats: KDF parameters are written into the header and authenticated as associated data; older v3/v2 formats are still read and migrate automatically on load. `crypto._open` now distinguishes a wrong password, corruption and an unknown format; damaged files are logged to `data/crypto_errors.log`
- **Master password — at least 10 characters and zxcvbn ≥ 3** — on create, change, reset and export, in both GUI and CLI
- **Passphrases from the EFF Large Wordlist (7772 words)** — 6 words by default (3–10), entropy is calculated and shown in the interface; generator profiles are fixed to 3–10 words with 6 by default too
- **`multipass-cli` is wired to `login_guard`** — attempt limit, delay and attempt logging work in the CLI as well, including master password changes
- **`data/security.json` is encrypted** — AES-256-GCM with a key from MachineGuid / machine-id, writes under RLock, login attempts are stored inside the encrypted state; deleting or corrupting the file while a vault exists is treated as a bypass attempt and locks login for 30 seconds; the old plain JSON migrates automatically
- **Personal data moved into encrypted metadata of `data/multipass.dat`** — user name, sync mode, path and login, auto-sync, generator profiles, auto-lock, clipboard, hotkeys, autostart, reminders. `data/settings.json` now holds only language, theme and New Year mode, and `data/name.txt` is no longer created; existing `name.txt` and plain fields from `settings.json` are moved into the vault and removed. Locking clears the name, sync settings and profiles from memory
- **WebDAV — password in the system keychain** (Windows Credential Manager / Linux Secret Service), HTTPS only with certificate verification; sync conflicts keep the losing version in `multipass.conflict-*.dat` / `multipass-webdav-*-conflict-*.dat`; ETag/If-Match, If-Unmodified-Since and If-None-Match are used; sync statuses and WebDAV errors are localized
- **Clipboard and auto-type hardening** — copying a password sets `ExcludeClipboardContentFromMonitorProcessing` and `CanIncludeInClipboardHistory = 0` (Win+V and cloud clipboard do not keep it), the default clear timeout is 15 s; auto-type is allowed only in browser windows; the lock monitor reacts to PC suspend/resume and uses `GetLastInputInfo`; CSP added to `web/index.html`; XML import via `defusedxml` with a 50 MB limit; the HIBP breach check runs on a button with confirmation
- **POSIX permissions** — 600 for vault, backup, journal, `settings.json`, `security.json`, exports and conflict files, 700 for `data/` and `backups/`; `.gitignore`; `SHA256SUMS.txt`; README and site fixed — removed the wrong claims that the app never touches the network
- **Localization** — `src/extra_i18n_data.py` (303 extra keys × 256 languages), 249 languages fully translated, 7 rare ones (jam, la, mni, ndc, tk, yo, mni-Mtei) fall back to English; sync statuses and errors, import errors, note templates, size units, HTML audit report and Emergency Kit, file dialogs are localized
- **Version 1.2.2** — `multipass.exe`, `multipass-cli.exe`, `Uninstall.exe` and `MultiPass-Setup.exe` rebuilt

## What's new in 1.2.1

- **15 more languages — 256 in total** — `zh-HK`, `fil`, `es-419`, `pt-BR`, `fr-CA`, `de-AT`, `nl-BE`, `ar-SA`, `bn-IN`, `pa-Arab`, `ms-Arab`, `bs-Cyrl`, `mni-Mtei`, `nb`, `sh`; translations in `src/i18n.py` and `installer/i18n.py`
- **Encrypted file sync** — via a shared folder (Yandex Disk, OneDrive, Dropbox) or WebDAV; «Choose folder» and «Sync now» buttons, optional sync after saving
- **Password breach check** — Have I Been Pwned via k-anonymity (only the first 5 characters of the SHA-1 hash are sent); breached entries are flagged in the audit
- **Import from KeePass (KDBX), Bitwarden, 1Password, Chrome/Edge and CSV** — with field mapping and duplicate removal
- **Entry types and templates** — regular entry, bank card, documents/passport, API keys, SSH keys, software licenses, Wi-Fi and secure note; URL field with an «Open» button
- **Folders, tags, categories, favorites and pinning** — list sorting and filters: by name, date, category, breach status
- **Entry password history** — previous passwords with dates, any of them can be restored
- **Trash** — deleted entries can be restored
- **Action journal** — when an entry was created or edited, when the vault was unlocked and what login errors occurred
- **Login protection** — inactivity auto-lock, delay after failed attempts and a login attempt limit, lock on Windows lock
- **Configurable hotkeys and Windows autostart** — quick search on `Ctrl+Alt+F`, copy a password from the tray menu
- **Passphrase generator and generator profiles** — Strong, Easy, PIN, Passphrase and a custom mode
- **Rotating automatic backups**, PDF/HTML audit report, Windows notifications about overdue reminders, Emergency Kit
- **Version 1.2.1** — `multipass.exe`, `multipass-cli.exe` and `MultiPass-Setup.exe` rebuilt; `docs\MultiPass.{pptx,pdf,docx}` and the presentation updated

## What's new in 1.2.0

- **TOTP (2FA) codes** — every entry can store a TOTP secret (base32 or an `otpauth://` link); the app shows the current one-time code with a countdown and copies it in one click
- **Password audit** — a built-in report finds weak, reused, outdated (older than 180 days) and short passwords, gives an overall score and lists issues per entry; available in the GUI and as CLI item 12
- **Password generator presets** — Strong, Easy, PIN and Passphrase (words joined with `-`), plus a custom mode: length, uppercase / lowercase / digits / symbols and «exclude similar characters»
- **Rich entries** — category (work, personal, finance, social, email, games, shopping, entertainment, education, other), tags, notes, file attachments (up to 10 MB each, 25 MB per entry) and password history (up to 20 previous passwords, restorable)
- **Filters and search** — filter entries by category and tags; search by service, login and tags
- **Desktop integration (Windows)** — system tray icon (show/hide, lock, auto-type, exit), global hotkeys (`Ctrl+Alt+M` show/hide, `Ctrl+Alt+L` lock, `Ctrl+Alt+A` auto-type), auto-type (login → Tab → password → Enter via Win32 API without external dependencies) and clipboard auto-clear for copied secrets
- **Security and behaviour settings** — auto-lock timer (default 5 min), clipboard clearing time (default 20 s), close to tray, global hotkeys on/off — stored in `data/settings.json`
- **CLI** — menu item 12 «Аудит» (Audit), generator presets, TOTP codes, attachments and history in the entry view
- **Version 1.2.0** — `multipass.exe`, `multipass-cli.exe` and `MultiPass-Setup.exe` rebuilt; metadata, installer and uninstaller sources updated

## What's new in 1.1.2

- **New interface — pywebview + HTML/CSS/JS** — the GUI is rewritten as a web interface in a native pywebview window. True Liquid Glass: CSS `backdrop-filter: blur`, an animated aurora background, noise, glass panels and modal windows, gradient highlights and a frameless title bar. The Python backend is kept: encryption, 241 languages, generator, themes, New Year mode, export/import. The old Tk interface is kept as `src\multipass_tk.py`
- **100 built-in services** — the service list grew from 50 to 100 unique entries: VK, Yandex, banks, mobile operators, marketplaces, delivery, cinemas, music, clouds and more
- **Linux version** — a separate `Linux/` folder with sources and the `run.sh`, `run-cli.sh`, `install.sh` and `build_linux.sh` scripts. Native Linux window frame, a Linux theme in the Yaru style, DejaVu Sans fonts, a PNG icon and XDG data paths. The Linux sources are updated for the new web interface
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

- **Encrypted vault** — one file protected by a master password: AES-256-GCM (`cryptography`), key derived with Argon2id (64 MiB, 2 lanes, iterations auto-calibrated to the machine, ≈0.5 s), KDF parameters stored in the header and authenticated as associated data (`MPV5`); older MPV4/MPV3/MPV2 formats are read and migrate automatically
- **Safe writes** — every save creates a backup (`backups/multipass.bak`) and replaces the vault atomically
- **Password generator** — presets Strong, Easy, PIN and Passphrase (EFF Large Wordlist, 7772 words, 6 words by default, 3–10) plus a custom mode: length 4–64, lowercase / uppercase / digits / symbols and «exclude similar characters»; never equals the master password
- **Strength assessment** — zxcvbn-based score with four levels (Low → Legend)
- **TOTP (2FA) codes** — a base32 secret or an `otpauth://` link per entry; the current code with a countdown and one-click copy
- **Password audit** — weak, reused, old (older than 180 days) and short passwords with an overall score
- **Rich entries** — category, tags, notes, attachments (up to 10 MB per file, 25 MB per entry) and password history (up to 20 versions, restorable)
- **Encrypted export/import** — vault entries are exported to a password-protected `MPX5` file and imported back
- **Legacy migration** — the old plain-text vault (`data/multipass.txt`) is read and converted to the encrypted format on first save
- **Liquid Glass web interface** — pywebview + HTML/CSS/JS: animated aurora background, noise, glass panels and modal windows, gradient highlights and a frameless title bar
- **Two interfaces** — the pywebview web GUI and a console CLI sharing the same vault; the previous Tk GUI is kept as `src\multipass_tk.py`
- **Desktop integration (Windows)** — system tray icon, global hotkeys (`Ctrl+Alt+M` show/hide, `Ctrl+Alt+L` lock, `Ctrl+Alt+A` auto-type), auto-type and clipboard auto-clear
- **Auto-lock and behaviour settings** — auto-lock timer, clipboard clearing time, close to tray and global hotkeys toggle (`data/settings.json`)
- **350 built-in services** — suggestions for the service field when adding an entry: VK, Yandex, banks, mobile operators, marketplaces, delivery, cinemas, music, cloud storage and more
- **17 color themes** — dark, midnight, forest, sunset, light, sand, ocean, rose (Rose Quartz), lavender, mint, arctic, graphite, amber, crimson, nord, coffee, neon; the Linux edition adds a «Linux» theme in the Yaru style and uses it by default
- **New Year mode** — one button in Settings turns on the Midnight theme, adds a garland under the window header (blinking lights, baubles with highlights, snowflakes) and changes the title to «MultiPass ❄»; the state is stored in `settings.json` (`new_year`) and resets when another theme is selected
- **256 interface languages** — Russian, English, Kazakh, German, French, Spanish, Chinese, Japanese, and 248 more, from Arabic to Zulu
- **User profile** — the app greets you by the name you enter once
- **Windows and Linux** — an installer and uninstaller for Windows 10/11, standalone executables, and a Linux edition with `run.sh`, `run-cli.sh`, `install.sh` and `build_linux.sh`
- **Android app** — a native Android 8.0+ application (`Android/`): an `MPV5` encrypted vault (Argon2id + AES-256-GCM, a format shared with Windows/Linux), entries with folders, tags, password history, attachments, TOTP and secure notes, 17 themes, 350 services, passphrases, generator, audit, trash, activity journal, backups, Have I Been Pwned breach check, `.mpvault` export/import, CSV import, master password change

## Tech stack

- Python 3 (standard library: `hashlib`, `hmac`, `secrets`, `json`, `ctypes`) and [cryptography](https://cryptography.io/) — AES-256-GCM, Argon2id and scrypt (for old formats) for the vault, exports and journal, Ed25519 for update signatures
- [defusedxml](https://github.com/tiran/defusedxml) — safe XML parsing for import
- EFF Large Wordlist (`src/wordlist.py`) — 7772 words for passphrases
- [pywebview](https://pywebview.flowrl.com/) — native window and Python↔JS bridge for the web interface
- HTML / CSS / JavaScript — the Liquid Glass interface (`web/index.html`, `web/style.css`, `web/app.js`): `backdrop-filter: blur`, animated aurora background, noise, glass panels and modal windows
- Win32 API via `ctypes` (no external dependencies) — tray icon, global hotkeys, auto-type, clipboard auto-clear
- [customtkinter](https://github.com/TomSchimansky/CustomTkinter) — the kept Tk interface (`src\multipass_tk.py`) and the custom installer UI
- [Pillow](https://python-pillow.org/) — images, icons and theme rendering
- [zxcvbn](https://github.com/dropbox/zxcvbn) — password strength estimation
- PyInstaller — standalone executables (Windows and Linux)
- A custom Python installer (Inno-style UI)
- Java and the Android SDK (API 26–34, `android.jar`, `org.json`) — the Android app (`Android/src/com/critica/multipass/`): `AES/GCM/NoPadding` via `javax.crypto`, Argon2id via BouncyCastle (`Android/libs/bcprov-jdk18on-1.80.jar`), `PBKDF2WithHmacSHA256` to read old `MPV1` vaults, `HttpURLConnection` for the HIBP check

## Releases

Ready builds and source archives are published on GitHub Releases: https://github.com/MRNerray/MultiPass/releases

| Asset | Platform | Contents |
| --- | --- | --- |
| `MultiPass-Setup-x86_x64.exe` | Windows | Installer (GUI) |
| `multipass-portable-x86_x64.exe` | Windows | Portable GUI (`multipass.exe`) |
| `multipass-cli-x86_x64.exe` | Windows | Console CLI |
| `multipass-windows-x86_x64.zip` | Windows | Sources of the Windows edition (`Windows/`) |
| `multipass-linux-x86_x64.tar.gz` | Linux | Sources and scripts of the Linux edition (`Linux/`) |
| `MultiPass-Android-1.2.3.apk` | Android | APK for Android 8.0+ (API 26) |
| `multipass-android-1.2.3-src.zip` | Android | Sources of the Android app (`Android/`) |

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

### Option D — Android

Download `MultiPass-Android-1.2.3.apk` from [Releases](https://github.com/MRNerray/MultiPass/releases) and install it on an Android 8.0+ device (allow installation from unknown sources when prompted). If version 1.4.0 is installed (versionCode 140), uninstall it first: Android does not install an update with a lower versionCode over it (1.2.3 has versionCode 123). The app needs no Google services and works offline; the Internet permission is used only for the Have I Been Pwned check.

On first launch create a master password (at least 6 characters) — it is not recoverable. The vault is stored in the app's private storage (`multipass_vault.dat`, `MPV5` format — it can be moved between Android and desktop); the «Menu» button opens the audit, activity journal, backups, generator, trash, breach check, export/import and master password change. Sources and build notes: `Android/README.md`.

## Usage

**GUI**

1. Enter your name — the app will greet you by it.
2. Create a master password (or log in with the existing one) to unlock/decrypt the vault.
3. Add entries: service (pick from 350 suggestions or type your own), login, password (use the generator presets), plus category, tags, notes, a TOTP secret and attachments.
4. Use the search box and category/tag filters; edit, delete, export or import entries. The «Audit» button shows weak, reused, old and short passwords.
5. Change the theme and language in the sidebar / title bar; settings also include auto-lock, clipboard clearing, tray and hotkeys.

**CLI menu**

```
1. List          2. Show password   3. Add        4. Delete
5. Generate      6. Check password  7. Edit       8. Find
9. Change master 10. Export         11. Import   12. Audit   0. Exit
```

## Project structure

In the GitHub repository the sources are split into platform folders: `Windows/` (Windows edition), `Linux/` (Linux edition) and `Android/` (Android app).

```
Chat-9/
├── src/                   source code
│   ├── multipass.py       GUI entry point (launches the pywebview web interface)
│   ├── web_ui.py          pywebview window and Python backend API
│   ├── multipass_tk.py    previous Tk interface (kept)
│   ├── multipass_cli.py   CLI entry point
│   ├── crypto.py          Argon2id, AES-256-GCM, MPV5/MPX5/MPJ4 formats, second factor
│   ├── recovery.py        Shamir 2-of-3, MPR1 recovery codes, keyfile, second factor
│   ├── updater.py         signed updates (Ed25519 + SHA-256)
│   ├── security_extra.py  window screen-capture protection, HIBP, dangerous attachments
│   ├── vault_core.py      encrypted vault, backups, export/import, attachments, history
│   ├── passwords.py       generator presets and strength levels
│   ├── totp_tool.py       TOTP (2FA) codes
│   ├── audit_tool.py      password audit (weak, reused, old, short)
│   ├── sync_tool.py       vault file sync (shared folder, WebDAV)
│   ├── importers.py       KeePass / Bitwarden / 1Password and CSV import
│   ├── journal_tool.py    action journal
│   ├── login_guard.py     login attempt limit, delay and encrypted security.json
│   ├── secret_store.py    WebDAV password in Windows Credential Manager / Linux Secret Service
│   ├── wordlist.py        EFF Large Wordlist (7772 words) for passphrases
│   ├── autostart.py       Windows autostart
│   ├── clipboard_tool.py  clipboard auto-clear
│   ├── desktop_integration.py  system tray, global hotkeys, auto-type (Windows)
│   ├── extra_i18n.py      additional UI strings for the 1.2 features
│   ├── extra_i18n_data.py 303 extra keys × 256 languages
│   ├── services.py        350 built-in services
│   ├── i18n.py            256 languages, UI strings
│   ├── theme.py           17 color themes (+ the Linux theme)
│   ├── ui_*.py            Tk interface screens (auth, main, dialogs, base widgets)
│   ├── settings.py        language, theme and New Year mode (other settings live in encrypted vault metadata)
│   └── paths.py           data locations
├── web/                   Liquid Glass interface (index.html, style.css, app.js, icon.png)
├── android/               Android app: AndroidManifest.xml, src/…/{MainActivity,VaultManager,Themes,AuroraBackgroundView}.java, assets/, libs/, res/, README.md
├── installer/             custom setup/uninstall UI
├── assets/                icon and images
├── docs/                  site source (index.html) and presentation
├── dist/                  ready-to-run builds (multipass.exe, multipass-cli.exe, Uninstall.exe, MultiPass-Setup.exe)
├── *.spec                 PyInstaller build specs
└── test_*.py              GUI/CLI/installer test scripts
```

The Linux edition is a separate folder — `Desktop\MultiPass\Linux` — with its own `src/`, `web/`, `assets/`, `run.sh`, `run-cli.sh`, `install.sh`, `build_linux.sh` and `README_LINUX.md`.

The Android app lives in `Android/` (the working folder is `android/`): `AndroidManifest.xml`, `src/com/critica/multipass/` (`MainActivity.java`, `VaultManager.java`, `Themes.java`, `AuroraBackgroundView.java`), `assets/` (`services.json`, `themes.json`, `wordlist.txt`), `libs/bcprov-jdk18on-1.80.jar`, `res/` and `README.md`. It is built with the Android SDK build tools (aapt2, javac, d8, zipalign, apksigner) — see `Android/README.md`.

## Where data is stored

**Windows** — all data lives next to the executable (or the project root when run from source):

| Path | Contents |
| --- | --- |
| `data/multipass.dat` | Encrypted vault (MPV5 format): entries and metadata — user name, sync settings, generator profiles, auto-lock, clipboard, hotkeys, autostart, reminders |
| `data/journal.dat` | Action journal (HMAC chain, MPJ4 format) |
| `data/factor.json` | Second-factor state (enabled/fingerprint) |
| `data/updates/` | Downloaded and verified updates |
| `backups/multipass.bak` | Previous vault version |
| `data/settings.json` | Language, theme and New Year mode only |
| `data/security.json` | Encrypted login-protection state (attempts, lockouts) |
| `data/crypto_errors.log` | Log of corrupted encryption files |
| `data/name.txt` | No longer created: the old file is moved into the vault and removed on first sign-in |
| `data/multipass.txt` | Legacy plain-text vault (migrated and removed on first encrypted save) |

**Linux** — XDG paths: `~/.local/share/Critica/MultiPass/data` and `~/.local/share/Critica/MultiPass/backups` (override with `MULTIPASS_HOME`). The file formats are the same as on Windows.

**Android** — the vault lives in the app's private storage: `multipass_vault.dat` (format `MPV5`: magic `MPV5`, 4-byte KDF parameters — Argon2id, 64 MiB, 2 iterations, 2 lanes, 16-byte salt, 12-byte nonce, AES-256-GCM ciphertext; the header is authenticated as AAD). Automatic backups go to `backups/multipass-<time>.bak` (the 5 latest are kept). Android backup is disabled (`allowBackup="false"`), so the file is not copied to Google cloud backups.

> Keep `data/multipass.dat` and your master password safe. There is no recovery: without the master password the vault cannot be decrypted.

## Security notes

- The vault file (MPV5) has a header with KDF parameters (salt, nonce) and the AES-256-GCM ciphertext; the header is authenticated as associated data, so a wrong password, corruption or an unknown format is rejected, and damaged files are logged to `data/crypto_errors.log`.
- The key is derived with Argon2id (64 MiB, 2 lanes; iterations auto-calibrated to the machine for ≈0.5 s); the master password must be at least 10 characters with a zxcvbn score ≥ 3 (GUI and CLI); a second factor (keyfile or two recovery codes) is mixed into the master password through a domain-separated HMAC (`MultiPass KDF input v2`); old vaults with the previous second-factor format are opened via a legacy fallback.
- The window is protected from screen capture (`WDA_EXCLUDEFROMCAPTURE`) and passwords blur when focus is lost; panic mode `Ctrl+Alt+P` instantly locks the vault, clears the clipboard and wipes data from memory; the master password is required before export, entry deletion and backup restore.
- The action journal is protected by an HMAC chain (`verify()`); updates are accepted only with a valid Ed25519 signature and matching SHA-256; import checks for zip bombs and path traversal; backup integrity is verified automatically.
- `data/security.json` (v3) is encrypted with a key derived from MachineGuid / machine-id and carries a machine tag; login attempts are stored inside, corruption of the file on the same machine locks login for 30 seconds, while moving the vault together with the file to another computer does not (the state is recreated).
- The WebDAV password lives in Windows Credential Manager / Linux Secret Service; WebDAV works over HTTPS only with certificate verification; sync conflicts keep the losing version in `multipass.conflict-*`; ETag/If-Match, If-Unmodified-Since and If-None-Match are used.
- Auto-type is allowed only in browser windows; copying a password marks the clipboard to be excluded from history and monitoring; on POSIX data files get mode 600 and directories 700; CSP is added to `web/index.html`; XML import uses `defusedxml` with a 50 MB limit.
- On Windows the vault, backups and export files are marked hidden.
- The vault is stored locally; no accounts or telemetry. Network is used only for optional encrypted sync (folder/WebDAV) and the explicit Have I Been Pwned check, which sends only the first 5 characters of a SHA-1 hash.
- The Android app keeps the vault only in app-private storage (`allowBackup="false"`); the key is derived with Argon2id (64 MiB, 2 iterations, 2 lanes), the master password must be at least 6 characters and is not recoverable. The Internet permission is used only for the optional Have I Been Pwned check (k-anonymity: only the first 5 characters of the SHA-1 hash are sent).

## License

The project is distributed under the [GNU GPL v3](LICENSE).

© Critica

##THANKS
Many thanks to the participant Prostislavchiks for their help in developing this project.
