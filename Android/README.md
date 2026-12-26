# MultiPass for Android

Native Android app of **MultiPass by Critica** — a local password manager: the vault is stored only on the device and is encrypted with a master password. There are no accounts, clouds or subscriptions.

Version 1.2.3 · package `com.critica.multipass` · Android 8.0+ (API 26) · target API 34 · Java, no Google dependencies.

> If version 1.4.0 (versionCode 140) is installed, uninstall it before installing 1.2.3: Android does not install an update with a lower versionCode (123).

[Русское описание](#русское-описание)

## Features

- Create or unlock an encrypted vault with a master password (at least 6 characters, not recoverable)
- Entries: service (350 built-in suggestions from `assets/services.json`), login, password, URL, category, folder, tags, notes, TOTP secret (RFC 6238, SHA-1), favourite, pin to top, password-change reminder (days), secure notes and entry kinds (bank card, document, API key, SSH key, Wi-Fi, licence, note)
- Password history (previous passwords with dates), attachments (up to 10 MB per file, 25 MB per entry, 50 files) and an activity journal
- Search by service, login, URL and notes; pinned and favourite entries are marked
- Password generator: length 4–128, lowercase / uppercase / digits / symbols, «exclude similar» (0, O, 1, l, I); passphrase mode from the EFF Large Wordlist (7772 words, `assets/wordlist.txt`); settings are saved
- Password audit: weak (shorter than 10 characters or fewer than 3 character types), reused and overdue passwords
- Trash: move to trash, restore, delete forever, clear the trash
- Breach check via Have I Been Pwned (k-anonymity): only the first 5 characters of the SHA-1 hash are sent to `api.pwnedpasswords.com/range/`; the comparison is done locally
- 17 desktop themes (`assets/themes.json`, `Themes.java`) and an animated aurora background (`AuroraBackgroundView.java`)
- Automatic backups: before every save a copy is written to `backups/multipass-<time>.bak` (the 5 latest are kept) and can be restored from the menu
- Encrypted export to `.mpvault` (`MPX5`) and import of an `.mpvault` file (asks for the file's master password); CSV import with header detection (`service` / `name` / `login` / `username` / `email` / `password` / `url` / `category` / `notes` / `totp`; English and Russian header names are recognised) and quoted fields
- Change master password (re-encrypts the vault) and Lock

## Storage and cryptography

- Vault file: `multipass_vault.dat` in the app's private files directory
- Format `MPV5` (the same format as the desktop app; export uses `MPX5`): magic (4 bytes) + KDF parameters (4 bytes: Argon2id, log2 memory, iterations, lanes) + salt (16 bytes) + nonce (12 bytes) + AES-256-GCM ciphertext with a 128-bit tag; the header is authenticated as associated data (AAD)
- Key: Argon2id (BouncyCastle `bcprov-jdk18on-1.80.jar`), 64 MiB, 2 iterations, 2 lanes, 256-bit key (`VaultManager.java`)
- Payload: JSON, `"version": 3`, `entries`, `trash`, `meta` — the same entry fields as the desktop vault (`type`, `service`, `login`, `password`, `url`, `category`, `folder`, `tags`, `notes`, `totp`, `favorite`, `pinned`, `created`, `updated`, `password_changed`, `breach`, `history`, `attachments`); the Android journal is stored in `meta.android_journal`
- Legacy: old Android `MPV1` vaults (PBKDF2-HMAC-SHA256, 120 000 iterations) are still read and are re-saved as `MPV5` on unlock
- Saves go through a temporary file `multipass_vault.tmp` with `fsync`
- `android:allowBackup="false"` — the vault is not copied to Google cloud backups
- Permission: only `INTERNET`, used for the optional Have I Been Pwned check

## Source layout

```
Android/
├── AndroidManifest.xml                             manifest (package, version 1.2.3 / versionCode 123)
├── src/com/critica/multipass/MainActivity.java     UI and app logic (screens, editor, generator, audit, trash, export/import, TOTP, HIBP, journal, backups, themes)
├── src/com/critica/multipass/VaultManager.java     vault encryption and storage (MPV5/MPX5, Argon2id, AES-256-GCM, MPV1 migration, backups)
├── src/com/critica/multipass/Themes.java           loads the 17 desktop themes from assets/themes.json
├── src/com/critica/multipass/AuroraBackgroundView.java  animated aurora background
├── assets/services.json                            350 services for the «Service» suggestions
├── assets/themes.json                              17 themes (palettes)
├── assets/wordlist.txt                             EFF Large Wordlist (7772 words) for passphrases
├── libs/bcprov-jdk18on-1.80.jar                    BouncyCastle (Argon2id)
├── res/values/styles.xml                           app theme
└── res/drawable/ic_launcher.png                    icon
```

## Building

There is no Gradle project: the APK is assembled with the Android SDK build tools and a JDK.

1. `aapt2 compile --dir res -o res.zip` and `aapt2 link ... --manifest AndroidManifest.xml -I $ANDROID_HOME/platforms/android-34/android.jar` → a resource APK and the generated `R.java`
2. `javac -source 1.8 -target 1.8 -cp libs/bcprov-jdk18on-1.80.jar -bootclasspath $ANDROID_HOME/platforms/android-34/android.jar` — compile `src/` and `R.java`
3. `d8 --lib $ANDROID_HOME/platforms/android-34/android.jar --output dex <classes and bcprov-jdk18on-1.80.jar>` → `classes.dex` (BouncyCastle is included, so the dex is ~4.7 MB)
4. add `classes.dex` and `assets/` to the APK, `zipalign -f 4`, then `apksigner sign --ks <keystore>` (the release keystore is not published)

Minimum SDK 26 (Android 8.0), target SDK 34.

## Русское описание

Нативное Android-приложение **MultiPass by Critica** — локальный менеджер паролей: хранилище лежит только на устройстве и зашифровано мастер-паролем. Без аккаунтов, облака и подписок.

Версия 1.2.3 · пакет `com.critica.multipass` · Android 8.0+ (API 26) · целевой API 34 · Java, без зависимостей от Google.

> Если установлена версия 1.4.0 (versionCode 140), перед установкой 1.2.3 её нужно удалить: Android не ставит обновление с меньшим versionCode (123).

### Возможности

- Создание и вход в шифрованное хранилище по мастер-паролю (минимум 6 символов, не восстанавливается)
- Записи: сервис (350 встроенных подсказок из `assets/services.json`), логин, пароль, URL, категория, папка, теги, заметки, секрет TOTP (RFC 6238, SHA-1), избранное, закрепление вверху списка, напоминание о смене пароля (дней), защищённые заметки и типы записей (банковская карта, документ, API-ключ, SSH-ключ, Wi-Fi, лицензия, заметка)
- История паролей (прошлые пароли с датами), вложения (до 10 МБ на файл, 25 МБ на запись, 50 файлов) и журнал действий
- Поиск по сервису, логину, URL и заметкам; закреплённые и избранные записи помечены
- Генератор паролей: длина 4–128, строчные / заглавные / цифры / символы, «исключать похожие» (0, O, 1, l, I); режим парольной фразы по EFF Large Wordlist (7772 слова, `assets/wordlist.txt`); настройки генератора сохраняются
- Аудит паролей: слабые (короче 10 символов или меньше 3 типов), повторяющиеся и устаревшие
- Корзина: перемещение, восстановление, удаление навсегда, очистка корзины
- Проверка утечек через Have I Been Pwned (k-anonymity): на сервер `api.pwnedpasswords.com/range/` отправляются только первые 5 символов SHA-1-хеша, сравнение локальное
- 17 десктопных тем (`assets/themes.json`, `Themes.java`) и анимированный aurora-фон (`AuroraBackgroundView.java`)
- Автоматические резервные копии: перед каждым сохранением копия пишется в `backups/multipass-<время>.bak` (хранятся 5 последних), восстановить можно из меню
- Зашифрованный экспорт в `.mpvault` (`MPX5`) и импорт `.mpvault` по мастер-паролю файла; импорт CSV с определением заголовка (`service` / `name` / `название` / `login` / `логин` / `username` / `email` / `password` / `пароль` / `url` / `сайт` / `ссылка` / `category` / `категория` / `notes` / `заметки` / `totp`) и полей в кавычках
- Смена мастер-пароля (перешифровка хранилища) и блокировка

### Хранение и шифрование

- Файл хранилища: `multipass_vault.dat` в приватном каталоге приложения
- Формат `MPV5` (тот же, что в десктопе; экспорт — `MPX5`): magic (4 байта) + параметры KDF (4 байта: Argon2id, log2 памяти, итерации, потоки) + соль (16 байт) + nonce (12 байт) + шифротекст AES-256-GCM со 128-битным тегом; заголовок аутентифицируется как associated data (AAD)
- Ключ: Argon2id (BouncyCastle `bcprov-jdk18on-1.80.jar`), 64 МиБ, 2 итерации, 2 потока, 256 бит (`VaultManager.java`)
- Полезная нагрузка: JSON, `"version": 3`, `entries`, `trash`, `meta` — те же поля записей, что и в десктопном сейфе (`type`, `service`, `login`, `password`, `url`, `category`, `folder`, `tags`, `notes`, `totp`, `favorite`, `pinned`, `created`, `updated`, `password_changed`, `breach`, `history`, `attachments`); журнал Android хранится в `meta.android_journal`
- Старые Android-сейфы `MPV1` (PBKDF2-HMAC-SHA256, 120 000 итераций) по-прежнему читаются и при входе пересохраняются как `MPV5`
- Запись идёт через временный файл `multipass_vault.tmp` с `fsync`
- `android:allowBackup="false"` — хранилище не попадает в облачные копии Google
- Разрешение: только `INTERNET` — для необязательной проверки утечек Have I Been Pwned

### Структура исходников

```
Android/
├── AndroidManifest.xml                             манифест (пакет, версия 1.2.3 / versionCode 123)
├── src/com/critica/multipass/MainActivity.java     интерфейс и логика (экраны, редактор, генератор, аудит, корзина, экспорт/импорт, TOTP, HIBP, журнал, резервные копии, темы)
├── src/com/critica/multipass/VaultManager.java     шифрование и хранение хранилища (MPV5/MPX5, Argon2id, AES-256-GCM, миграция MPV1, резервные копии)
├── src/com/critica/multipass/Themes.java           загрузка 17 десктопных тем из assets/themes.json
├── src/com/critica/multipass/AuroraBackgroundView.java  анимированный aurora-фон
├── assets/services.json                            350 сервисов для подсказки поля «Сервис»
├── assets/themes.json                              17 тем (палитры)
├── assets/wordlist.txt                             EFF Large Wordlist (7772 слова) для парольных фраз
├── libs/bcprov-jdk18on-1.80.jar                    BouncyCastle (Argon2id)
├── res/values/styles.xml                           тема приложения
└── res/drawable/ic_launcher.png                    иконка
```

### Сборка

Gradle-проекта нет: APK собирается инструментами Android SDK и JDK.

1. `aapt2 compile --dir res -o res.zip` и `aapt2 link ... --manifest AndroidManifest.xml -I $ANDROID_HOME/platforms/android-34/android.jar` → APK с ресурсами и сгенерированный `R.java`
2. `javac -source 1.8 -target 1.8 -cp libs/bcprov-jdk18on-1.80.jar -bootclasspath $ANDROID_HOME/platforms/android-34/android.jar` — компиляция `src/` и `R.java`
3. `d8 --lib $ANDROID_HOME/platforms/android-34/android.jar --output dex <классы и bcprov-jdk18on-1.80.jar>` → `classes.dex` (BouncyCastle включается в dex, поэтому он ~4,7 МБ)
4. добавить `classes.dex` и `assets/` в APK, `zipalign -f 4`, затем `apksigner sign --ks <keystore>` (релизный keystore не публикуется)

Минимальный SDK 26 (Android 8.0), целевой SDK 34.
