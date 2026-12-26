# MultiPass for Android

Native Android app of **MultiPass by Critica** — a local password manager: the vault is stored only on the device and is encrypted with a master password. There are no accounts, clouds or subscriptions.

Version 1.4.0 · package `com.critica.multipass` · Android 8.0+ (API 26) · target API 34 · Java, no Google dependencies.

[Русское описание](#русское-описание)

## Features

- Create or unlock an encrypted vault with a master password (at least 6 characters, not recoverable)
- Entries: service, login, password, URL, category, notes, TOTP secret (RFC 6238, SHA-1), favourite, pin to top, password-change reminder (days) and secure notes without a password
- Search by service, login, URL and notes; pinned and favourite entries are marked
- Password generator: length 4–128, lowercase / uppercase / digits / symbols, «exclude similar» (0, O, 1, l, I); generator settings are saved
- Password audit: weak (shorter than 10 characters or fewer than 3 character types), reused and overdue passwords
- Trash: move to trash, restore, delete forever, clear the trash
- Breach check via Have I Been Pwned (k-anonymity): only the first 5 characters of the SHA-1 hash are sent to `api.pwnedpasswords.com/range/`; the comparison is done locally
- Encrypted export to `.mpvault` (the same `MPV1` format) and import of an `.mpvault` file (asks for the file's master password)
- CSV import with header detection (`service` / `name` / `login` / `username` / `email` / `password` / `url` / `category` / `notes` / `totp`; English and Russian header names are recognised) and quoted fields
- Change master password (re-encrypts the vault) and Lock

## Storage and cryptography

- Vault file: `multipass_vault.dat` in the app's private files directory
- Format `MPV1`: magic `MPV1` (4 bytes) + salt (16 bytes) + nonce (12 bytes) + AES-256-GCM ciphertext with a 128-bit tag; entries are stored as a JSON array
- Key: PBKDF2-HMAC-SHA256, 120 000 iterations, 256-bit key (`VaultManager.java`)
- Saves go through a temporary file `multipass_vault.tmp` with `fsync`
- `android:allowBackup="false"` — the vault is not copied to Google cloud backups
- Permission: only `INTERNET`, used for the optional Have I Been Pwned check

## Source layout

```
Android/
├── AndroidManifest.xml                             manifest (package, version 1.4.0 / versionCode 140)
├── src/com/critica/multipass/MainActivity.java     UI and app logic (screens, editor, generator, audit, trash, export/import, TOTP, HIBP)
├── src/com/critica/multipass/VaultManager.java     vault encryption and storage (MPV1, AES-256-GCM, PBKDF2-HMAC-SHA256)
├── res/values/styles.xml                           app theme
└── res/drawable/ic_launcher.png                    icon
```

## Building

There is no Gradle project: the APK is assembled with the Android SDK build tools and a JDK.

1. `aapt2 compile --dir res -o res.zip` and `aapt2 link ... --manifest AndroidManifest.xml -I $ANDROID_HOME/platforms/android-34/android.jar` → a resource APK and the generated `R.java`
2. `javac -source 1.8 -target 1.8 -bootclasspath $ANDROID_HOME/platforms/android-34/android.jar` — compile `src/` and `R.java`
3. `d8 --lib $ANDROID_HOME/platforms/android-34/android.jar --output dex` → `classes.dex`
4. add `classes.dex` to the APK, `zipalign -f 4`, then `apksigner sign --ks <keystore>` (the release keystore is not published)

Minimum SDK 26 (Android 8.0), target SDK 34.

## Русское описание

Нативное Android-приложение **MultiPass by Critica** — локальный менеджер паролей: хранилище лежит только на устройстве и зашифровано мастер-паролем. Без аккаунтов, облака и подписок.

Версия 1.4.0 · пакет `com.critica.multipass` · Android 8.0+ (API 26) · целевой API 34 · Java, без зависимостей от Google.

### Возможности

- Создание и вход в шифрованное хранилище по мастер-паролю (минимум 6 символов, не восстанавливается)
- Записи: сервис, логин, пароль, URL, категория, заметки, секрет TOTP (RFC 6238, SHA-1), избранное, закрепление вверху списка, напоминание о смене пароля (дней) и защищённые заметки без пароля
- Поиск по сервису, логину, URL и заметкам; закреплённые и избранные записи помечены
- Генератор паролей: длина 4–128, строчные / заглавные / цифры / символы, «исключать похожие» (0, O, 1, l, I); настройки генератора сохраняются
- Аудит паролей: слабые (короче 10 символов или меньше 3 типов), повторяющиеся и устаревшие
- Корзина: перемещение, восстановление, удаление навсегда, очистка корзины
- Проверка утечек через Have I Been Pwned (k-anonymity): на сервер `api.pwnedpasswords.com/range/` отправляются только первые 5 символов SHA-1-хеша, сравнение локальное
- Зашифрованный экспорт в `.mpvault` (тот же формат `MPV1`) и импорт `.mpvault` по мастер-паролю файла
- Импорт CSV с определением заголовка (`service` / `name` / `название` / `login` / `логин` / `username` / `email` / `password` / `пароль` / `url` / `сайт` / `ссылка` / `category` / `категория` / `notes` / `заметки` / `totp`) и полей в кавычках
- Смена мастер-пароля (перешифровка хранилища) и блокировка

### Хранение и шифрование

- Файл хранилища: `multipass_vault.dat` в приватном каталоге приложения
- Формат `MPV1`: magic `MPV1` (4 байта) + соль (16 байт) + nonce (12 байт) + шифротекст AES-256-GCM со 128-битным тегом; записи — JSON-массив
- Ключ: PBKDF2-HMAC-SHA256, 120 000 итераций, 256 бит (`VaultManager.java`)
- Запись идёт через временный файл `multipass_vault.tmp` с `fsync`
- `android:allowBackup="false"` — хранилище не попадает в облачные копии Google
- Разрешение: только `INTERNET` — для необязательной проверки утечек Have I Been Pwned

### Структура исходников

```
Android/
├── AndroidManifest.xml                             манифест (пакет, версия 1.4.0 / versionCode 140)
├── src/com/critica/multipass/MainActivity.java     интерфейс и логика (экраны, редактор, генератор, аудит, корзина, экспорт/импорт, TOTP, HIBP)
├── src/com/critica/multipass/VaultManager.java     шифрование и хранение хранилища (MPV1, AES-256-GCM, PBKDF2-HMAC-SHA256)
├── res/values/styles.xml                           тема приложения
└── res/drawable/ic_launcher.png                    иконка
```

### Сборка

Gradle-проекта нет: APK собирается инструментами Android SDK и JDK.

1. `aapt2 compile --dir res -o res.zip` и `aapt2 link ... --manifest AndroidManifest.xml -I $ANDROID_HOME/platforms/android-34/android.jar` → APK с ресурсами и сгенерированный `R.java`
2. `javac -source 1.8 -target 1.8 -bootclasspath $ANDROID_HOME/platforms/android-34/android.jar` — компиляция `src/` и `R.java`
3. `d8 --lib $ANDROID_HOME/platforms/android-34/android.jar --output dex` → `classes.dex`
4. добавить `classes.dex` в APK, `zipalign -f 4`, затем `apksigner sign --ks <keystore>` (релизный keystore не публикуется)

Минимальный SDK 26 (Android 8.0), целевой SDK 34.
