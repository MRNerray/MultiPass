package com.critica.multipass;

import org.bouncycastle.crypto.generators.Argon2BytesGenerator;
import org.bouncycastle.crypto.params.Argon2Parameters;
import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;

import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

/** Encrypted local vault for Android, binary-compatible with the desktop MPV5/MPX5 format. */
public class VaultManager {
    private static final byte[] MAGIC_VAULT = "MPV5".getBytes(StandardCharsets.US_ASCII);
    private static final byte[] MAGIC_EXPORT = "MPX5".getBytes(StandardCharsets.US_ASCII);
    private static final byte[] LEGACY_MAGIC_V1 = "MPV1".getBytes(StandardCharsets.US_ASCII);
    private static final int SALT_LEN = 16;
    private static final int NONCE_LEN = 12;
    private static final int TAG_LEN = 16;
    private static final int PARAM_LEN = 4;
    private static final int KDF_ARGON2 = 2;
    private static final int ARGON2_LOG_MEM = 16;       // 64 MiB, same as desktop
    private static final int ARGON2_ITERATIONS = 2;
    private static final int ARGON2_LANES = 2;
    private static final int LEGACY_V1_ITERATIONS = 120000;
    private static final int MAX_BACKUPS = 5;
    public static final int MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024;
    public static final int MAX_ATTACHMENTS_TOTAL = 25 * 1024 * 1024;
    public static final int MAX_ATTACHMENTS = 50;

    private final File file;
    private final File backupDir;
    private final SecureRandom random = new SecureRandom();
    /** Desktop-compatible vault metadata; preserved on every Android save. */
    public JSONObject meta = new JSONObject();

    public static class HistoryItem {
        public String password = "";
        public long changedAt;
    }

    public static class Attachment {
        public String id = "";
        public String name = "";
        public String mime = "";
        public byte[] data = new byte[0];
    }

    public static class JournalEvent {
        public long time;
        public String type = "";
        public String detail = "";
    }

    public static class Entry {
        public String id = "";
        public String service = "";
        public String login = "";
        public String password = "";
        public String url = "";
        public String category = "";
        public String folder = "";
        public String tags = "";
        public String notes = "";
        public String totp = "";
        public String kind = "password";
        public boolean favorite;
        public boolean pinned;
        public boolean trash;
        public boolean breach;
        public long createdAt;
        public long updatedAt;
        public long passwordUpdatedAt;
        public long deletedAt;
        public int remindDays = 90;
        public ArrayList<HistoryItem> history = new ArrayList<>();
        public ArrayList<Attachment> attachments = new ArrayList<>();
    }

    public static class VaultData {
        public ArrayList<Entry> entries = new ArrayList<>();
        public ArrayList<JournalEvent> journal = new ArrayList<>();
        public JSONObject meta = new JSONObject();
    }

    public static class WrongPasswordException extends Exception {
        public WrongPasswordException() {
            super("Неверный мастер-пароль");
        }
    }

    public VaultManager(File filesDir) {
        this.file = new File(filesDir, "multipass_vault.dat");
        this.backupDir = new File(filesDir, "backups");
    }

    public boolean exists() {
        return file.exists();
    }

    public void create(String password) throws Exception {
        VaultData data = new VaultData();
        meta = data.meta;
        save(password, data);
    }

    public VaultData unlock(String password) throws Exception {
        byte[] blob = readAll(file);
        boolean legacy = startsWith(blob, LEGACY_MAGIC_V1);
        VaultData data = decrypt(blob, password);
        this.meta = data.meta == null ? new JSONObject() : data.meta;
        if (legacy) {
            // Автоматическая миграция старого Android-сейфа MPV1/PBKDF2 в MPV5/Argon2id.
            save(password, data);
        }
        return data;
    }

    public static VaultData decrypt(byte[] blob, String password) throws Exception {
        if (startsWith(blob, MAGIC_VAULT) || startsWith(blob, MAGIC_EXPORT)) {
            return decryptDesktop(blob, password);
        }
        if (startsWith(blob, LEGACY_MAGIC_V1)) {
            return decryptLegacyV1(blob, password);
        }
        throw new IOException("Неизвестный формат хранилища");
    }

    // ---------- new desktop-compatible format (MPV5 / MPX5, Argon2id + AES-256-GCM) ----------

    private static VaultData decryptDesktop(byte[] blob, String password) throws Exception {
        int minLen = 4 + PARAM_LEN + SALT_LEN + NONCE_LEN + TAG_LEN;
        if (blob.length < minLen) throw new IOException("Файл хранилища повреждён");
        int pos = 4;
        int kdfId = blob[pos] & 0xFF;
        int logMem = blob[pos + 1] & 0xFF;
        int iterations = blob[pos + 2] & 0xFF;
        int lanes = blob[pos + 3] & 0xFF;
        if (kdfId != KDF_ARGON2 || logMem < 14 || logMem > 20 || iterations < 1 || iterations > 10 || lanes < 1 || lanes > 4) {
            throw new IOException("Неподдерживаемые параметры KDF");
        }
        byte[] salt = Arrays.copyOfRange(blob, pos + PARAM_LEN, pos + PARAM_LEN + SALT_LEN);
        byte[] nonce = Arrays.copyOfRange(blob, pos + PARAM_LEN + SALT_LEN, pos + PARAM_LEN + SALT_LEN + NONCE_LEN);
        int headerLen = pos + PARAM_LEN + SALT_LEN + NONCE_LEN;
        byte[] header = Arrays.copyOfRange(blob, 0, headerLen);
        byte[] cipherText = Arrays.copyOfRange(blob, headerLen, blob.length);

        byte[] key = argon2id(password, salt, logMem, iterations, lanes);
        byte[] plain;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, nonce));
            cipher.updateAAD(header);
            plain = cipher.doFinal(cipherText);
        } catch (AEADBadTagException e) {
            throw new WrongPasswordException();
        } catch (GeneralSecurityException e) {
            throw new IOException("Не удалось расшифровать хранилище", e);
        } finally {
            Arrays.fill(key, (byte) 0);
        }
        return parsePayload(new String(plain, StandardCharsets.UTF_8));
    }

    private static byte[] encryptDesktop(String password, VaultData data, byte[] magic) throws Exception {
        byte[] salt = new byte[SALT_LEN];
        byte[] nonce = new byte[NONCE_LEN];
        SecureRandom rng = new SecureRandom();
        rng.nextBytes(salt);
        rng.nextBytes(nonce);
        byte[] params = new byte[]{KDF_ARGON2, ARGON2_LOG_MEM, ARGON2_ITERATIONS, ARGON2_LANES};
        ByteArrayOutputStream headerOut = new ByteArrayOutputStream();
        headerOut.write(magic);
        headerOut.write(params);
        headerOut.write(salt);
        headerOut.write(nonce);
        byte[] header = headerOut.toByteArray();

        byte[] key = argon2id(password, salt, ARGON2_LOG_MEM, ARGON2_ITERATIONS, ARGON2_LANES);
        byte[] cipherText;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, nonce));
            cipher.updateAAD(header);
            cipherText = cipher.doFinal(payloadJson(data).getBytes(StandardCharsets.UTF_8));
        } finally {
            Arrays.fill(key, (byte) 0);
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        out.write(header);
        out.write(cipherText);
        return out.toByteArray();
    }

    private static byte[] argon2id(String password, byte[] salt, int logMem, int iterations, int lanes) {
        Argon2Parameters params = new Argon2Parameters.Builder(Argon2Parameters.ARGON2_id)
                .withVersion(Argon2Parameters.ARGON2_VERSION_13)
                .withIterations(iterations)
                .withMemoryAsKB(1 << logMem)
                .withParallelism(lanes)
                .withSalt(salt)
                .build();
        Argon2BytesGenerator generator = new Argon2BytesGenerator();
        generator.init(params);
        byte[] out = new byte[32];
        generator.generateBytes(password.getBytes(StandardCharsets.UTF_8), out);
        return out;
    }

    // ---------- payload mapping (desktop vault_core + Android journal/meta) ----------

    private static String payloadJson(VaultData data) throws Exception {
        JSONObject root = new JSONObject();
        root.put("version", 3);
        JSONArray entriesArr = new JSONArray();
        JSONArray trashArr = new JSONArray();
        for (Entry e : data.entries) {
            if (e.trash) trashArr.put(entryToJson(e));
            else entriesArr.put(entryToJson(e));
        }
        root.put("entries", entriesArr);
        root.put("trash", trashArr);
        JSONObject meta = new JSONObject();
        if (data.meta != null) {
            java.util.Iterator<String> keys = data.meta.keys();
            while (keys.hasNext()) {
                String k = keys.next();
                meta.put(k, data.meta.get(k));
            }
        }
        meta.put("android_journal", journalToJson(data.journal));
        root.put("meta", meta);
        return root.toString();
    }

    private static VaultData parsePayload(String text) throws Exception {
        String t = text.trim();
        VaultData data = new VaultData();
        if (t.startsWith("[")) {
            // Старый Android MPV1-массив записей.
            data.entries = parseEntryArray(new JSONArray(t), false);
            return data;
        }
        JSONObject root = new JSONObject(t);
        JSONArray entriesArr = root.optJSONArray("entries");
        if (entriesArr != null) data.entries.addAll(parseEntryArray(entriesArr, false));
        JSONArray trashArr = root.optJSONArray("trash");
        if (trashArr != null) data.entries.addAll(parseEntryArray(trashArr, true));
        JSONObject meta = root.optJSONObject("meta");
        if (meta != null) data.meta = meta;
        JSONArray journalArr = null;
        if (data.meta.has("android_journal")) journalArr = data.meta.optJSONArray("android_journal");
        if (journalArr == null && root.has("journal")) journalArr = root.optJSONArray("journal");
        if (journalArr != null) data.journal = parseJournal(journalArr);
        return data;
    }

    private static ArrayList<Entry> parseEntryArray(JSONArray array, boolean defaultTrash) throws Exception {
        ArrayList<Entry> entries = new ArrayList<>();
        for (int i = 0; i < array.length(); i++) {
            JSONObject o = array.getJSONObject(i);
            entries.add(parseEntry(o, defaultTrash));
        }
        return entries;
    }

    private static Entry parseEntry(JSONObject o, boolean defaultTrash) {
        Entry e = new Entry();
        boolean desktop = o.has("type") || o.has("created") || o.has("password_changed");
        e.id = o.optString("id", "");
        e.service = o.optString("service", "");
        e.login = o.optString("login", "");
        e.password = o.optString("password", "");
        e.url = o.optString("url", "");
        String cat = o.optString("category", "");
        e.category = categoryFromDesktop(cat);
        e.folder = o.optString("folder", "");
        Object tagsObj = o.opt("tags");
        if (tagsObj instanceof JSONArray) {
            StringBuilder sb = new StringBuilder();
            JSONArray arr = (JSONArray) tagsObj;
            for (int i = 0; i < arr.length(); i++) {
                if (sb.length() > 0) sb.append(", ");
                sb.append(arr.optString(i, ""));
            }
            e.tags = sb.toString();
        } else {
            e.tags = o.optString("tags", "");
        }
        e.notes = o.optString("notes", "");
        e.totp = o.optString("totp", "");
        String kind = o.optString("kind", "");
        if (kind.isEmpty()) kind = o.optString("type", "password");
        e.kind = kindFromDesktop(kind);
        e.favorite = o.optBoolean("favorite", false);
        e.pinned = o.optBoolean("pinned", false);
        e.trash = defaultTrash || o.optBoolean("trash", false);
        Object breachObj = o.opt("breach");
        if (breachObj instanceof Boolean) e.breach = (Boolean) breachObj;
        else if (breachObj instanceof Number) e.breach = ((Number) breachObj).intValue() > 0;
        e.createdAt = timeFrom(o, "createdAt", "created");
        e.updatedAt = timeFrom(o, "updatedAt", "updated");
        e.passwordUpdatedAt = timeFrom(o, "passwordUpdatedAt", "password_changed");
        e.deletedAt = timeFrom(o, "deletedAt", "deleted_at");
        e.remindDays = o.optInt("remindDays", 90);

        JSONArray harr = o.optJSONArray("history");
        if (harr != null) {
            if (desktop) {
                // Desktop хранит историю от старых к новым; Android показывает новые сверху.
                for (int i = harr.length() - 1; i >= 0; i--) {
                    JSONObject ho = harr.optJSONObject(i);
                    if (ho == null) continue;
                    HistoryItem h = new HistoryItem();
                    h.password = ho.optString("pwd", ho.optString("password", ""));
                    h.changedAt = ho.has("at") ? (long) (ho.optDouble("at", 0) * 1000.0)
                            : ho.optLong("changedAt", 0L);
                    if (!h.password.isEmpty()) e.history.add(h);
                }
            } else {
                for (int i = 0; i < harr.length(); i++) {
                    JSONObject ho = harr.optJSONObject(i);
                    if (ho == null) continue;
                    HistoryItem h = new HistoryItem();
                    h.password = ho.optString("password", ho.optString("pwd", ""));
                    h.changedAt = ho.has("changedAt") ? ho.optLong("changedAt", 0L)
                            : (long) (ho.optDouble("at", 0) * 1000.0);
                    if (!h.password.isEmpty()) e.history.add(h);
                }
            }
        }
        JSONArray aarr = o.optJSONArray("attachments");
        if (aarr != null) {
            long total = 0;
            for (int i = 0; i < aarr.length(); i++) {
                JSONObject ao = aarr.optJSONObject(i);
                if (ao == null) continue;
                Attachment a = new Attachment();
                a.id = ao.optString("id", "");
                a.name = ao.optString("name", "file");
                a.mime = ao.optString("mime", "application/octet-stream");
                try {
                    String b64 = ao.optString("data", "");
                    a.data = b64.isEmpty() ? new byte[0] : Base64.getDecoder().decode(b64);
                } catch (IllegalArgumentException ex) {
                    a.data = new byte[0];
                }
                if (a.data.length == 0 || a.data.length > MAX_ATTACHMENT_BYTES) continue;
                if (e.attachments.size() >= MAX_ATTACHMENTS || total + a.data.length > MAX_ATTACHMENTS_TOTAL) break;
                total += a.data.length;
                e.attachments.add(a);
            }
        }
        return e;
    }

    private static long timeFrom(JSONObject o, String androidKey, String desktopKey) {
        if (o.has(androidKey)) return o.optLong(androidKey, 0L);
        if (o.has(desktopKey)) return (long) (o.optDouble(desktopKey, 0.0) * 1000.0);
        return 0L;
    }

    private static JSONObject entryToJson(Entry e) throws Exception {
        JSONObject o = new JSONObject();
        if (e.id == null || e.id.isEmpty()) e.id = newId();
        o.put("id", e.id);
        o.put("type", typeFromKind(e.kind));
        o.put("service", e.service);
        o.put("login", e.login);
        o.put("password", e.password);
        o.put("url", e.url);
        o.put("category", categoryToDesktop(e.category));
        o.put("folder", e.folder);
        JSONArray tags = new JSONArray();
        if (e.tags != null) {
            for (String tag : e.tags.split(",")) {
                String t = tag.trim();
                if (!t.isEmpty()) tags.put(t);
            }
        }
        o.put("tags", tags);
        o.put("notes", e.notes);
        o.put("totp", e.totp);
        o.put("favorite", e.favorite);
        o.put("pinned", e.pinned);
        o.put("created", e.createdAt > 0 ? e.createdAt / 1000.0 : System.currentTimeMillis() / 1000.0);
        o.put("updated", e.updatedAt > 0 ? e.updatedAt / 1000.0 : System.currentTimeMillis() / 1000.0);
        o.put("password_changed", e.passwordUpdatedAt > 0 ? e.passwordUpdatedAt / 1000.0 : (e.createdAt > 0 ? e.createdAt / 1000.0 : System.currentTimeMillis() / 1000.0));
        if (e.trash) o.put("deleted_at", e.deletedAt > 0 ? e.deletedAt / 1000.0 : System.currentTimeMillis() / 1000.0);
        o.put("breach", e.breach ? 1 : 0);
        JSONArray harr = new JSONArray();
        for (int i = e.history.size() - 1; i >= 0; i--) {
            HistoryItem h = e.history.get(i);
            JSONObject ho = new JSONObject();
            ho.put("pwd", h.password);
            ho.put("at", h.changedAt > 0 ? h.changedAt / 1000.0 : System.currentTimeMillis() / 1000.0);
            harr.put(ho);
        }
        o.put("history", harr);
        JSONArray aarr = new JSONArray();
        for (Attachment a : e.attachments) {
            JSONObject ao = new JSONObject();
            if (a.id == null || a.id.isEmpty()) a.id = newId().substring(0, 12);
            ao.put("id", a.id);
            ao.put("name", a.name);
            ao.put("size", a.data.length);
            ao.put("mime", a.mime);
            ao.put("data", Base64.getEncoder().encodeToString(a.data));
            ao.put("dangerous", false);
            aarr.put(ao);
        }
        o.put("attachments", aarr);
        return o;
    }

    private static JSONArray journalToJson(List<JournalEvent> journal) throws Exception {
        JSONArray array = new JSONArray();
        if (journal != null) {
            for (JournalEvent ev : journal) {
                JSONObject o = new JSONObject();
                o.put("time", ev.time);
                o.put("type", ev.type);
                o.put("detail", ev.detail);
                array.put(o);
            }
        }
        return array;
    }

    private static ArrayList<JournalEvent> parseJournal(JSONArray array) {
        ArrayList<JournalEvent> events = new ArrayList<>();
        if (array == null) return events;
        for (int i = 0; i < array.length(); i++) {
            JSONObject o = array.optJSONObject(i);
            if (o == null) continue;
            JournalEvent ev = new JournalEvent();
            ev.time = o.optLong("time", 0L);
            ev.type = o.optString("type", "");
            ev.detail = o.optString("detail", "");
            events.add(ev);
        }
        return events;
    }

    private static String typeFromKind(String kind) {
        if ("bank".equals(kind)) return "card";
        if ("api_key".equals(kind)) return "api";
        if ("ssh_key".equals(kind)) return "ssh";
        if ("wifi".equals(kind)) return "password";
        if ("note".equals(kind)) return "note";
        if ("document".equals(kind)) return "document";
        if ("license".equals(kind)) return "license";
        return "password";
    }

    private static String kindFromDesktop(String type) {
        if ("card".equals(type)) return "bank";
        if ("api".equals(type)) return "api_key";
        if ("ssh".equals(type)) return "ssh_key";
        if ("note".equals(type)) return "note";
        if ("document".equals(type)) return "document";
        if ("license".equals(type)) return "license";
        if ("bank".equals(type)) return "bank";
        if ("api_key".equals(type)) return "api_key";
        if ("ssh_key".equals(type)) return "ssh_key";
        if ("wifi".equals(type)) return "wifi";
        return "password";
    }

    private static String categoryFromDesktop(String cat) {
        if (cat == null) return "";
        switch (cat) {
            case "other": return "Другое";
            case "work": return "Работа";
            case "personal": return "Личное";
            case "finance": return "Финансы";
            case "social": return "Соцсети";
            case "email": return "Почта";
            case "games": return "Игры";
            case "shopping": return "Покупки";
            case "entertainment": return "Развлечения";
            case "education": return "Учёба";
            default: return cat;
        }
    }

    private static String categoryToDesktop(String cat) {
        if (cat == null) return "other";
        String c = cat.trim();
        switch (c) {
            case "other": case "Другое": return "other";
            case "work": case "Работа": return "work";
            case "personal": case "Личное": return "personal";
            case "finance": case "Финансы": return "finance";
            case "social": case "Соцсети": return "social";
            case "email": case "Почта": return "email";
            case "games": case "Игры": return "games";
            case "shopping": case "Покупки": return "shopping";
            case "entertainment": case "Развлечения": return "entertainment";
            case "education": case "Учёба": return "education";
            default: return "other";
        }
    }

    // ---------- legacy Android MPV1 (PBKDF2 120k) read + migration ----------

    private static VaultData decryptLegacyV1(byte[] blob, String password) throws Exception {
        if (blob.length < 4 + SALT_LEN + NONCE_LEN + TAG_LEN) throw new IOException("Файл хранилища повреждён");
        byte[] salt = Arrays.copyOfRange(blob, 4, 4 + SALT_LEN);
        byte[] nonce = Arrays.copyOfRange(blob, 4 + SALT_LEN, 4 + SALT_LEN + NONCE_LEN);
        byte[] cipherText = Arrays.copyOfRange(blob, 4 + SALT_LEN + NONCE_LEN, blob.length);
        byte[] key;
        try {
            SecretKeyFactory factory = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            PBEKeySpec spec = new PBEKeySpec(password.toCharArray(), salt, LEGACY_V1_ITERATIONS, 256);
            key = factory.generateSecret(spec).getEncoded();
            spec.clearPassword();
        } catch (GeneralSecurityException e) {
            throw new IOException("Не удалось вывести старый ключ", e);
        }
        byte[] plain;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, nonce));
            plain = cipher.doFinal(cipherText);
        } catch (AEADBadTagException e) {
            throw new WrongPasswordException();
        } catch (GeneralSecurityException e) {
            throw new IOException("Не удалось расшифровать старый сейф", e);
        } finally {
            Arrays.fill(key, (byte) 0);
        }
        return parsePayload(new String(plain, StandardCharsets.UTF_8));
    }

    // ---------- public persistence API used by MainActivity ----------

    public static byte[] encrypt(String password, List<Entry> entries, List<JournalEvent> journal) throws Exception {
        VaultData data = new VaultData();
        if (entries != null) data.entries.addAll(entries);
        if (journal != null) data.journal.addAll(journal);
        return encryptDesktop(password, data, MAGIC_EXPORT); // .mpvault = MPX5
    }

    public static byte[] encrypt(String password, VaultData data) throws Exception {
        return encryptDesktop(password, data, MAGIC_EXPORT);
    }

    public void save(String password, List<Entry> entries, List<JournalEvent> journal) throws Exception {
        save(password, buildData(entries, journal, meta));
    }

    public void save(String password, VaultData data) throws Exception {
        if (data.meta == null) data.meta = new JSONObject();
        this.meta = data.meta;
        byte[] blob = encryptDesktop(password, data, MAGIC_VAULT); // .dat = MPV5
        writeVaultBytes(blob);
    }

    private static VaultData buildData(List<Entry> entries, List<JournalEvent> journal, JSONObject meta) {
        VaultData data = new VaultData();
        if (entries != null) data.entries.addAll(entries);
        if (journal != null) data.journal.addAll(journal);
        data.meta = meta == null ? new JSONObject() : meta;
        return data;
    }

    private void writeVaultBytes(byte[] data) throws Exception {
        if (file.exists() && file.length() > 0) makeBackup();
        File tmp = new File(file.getParentFile(), "multipass_vault.tmp");
        try (FileOutputStream fos = new FileOutputStream(tmp)) {
            fos.write(data);
            fos.getFD().sync();
        }
        if (file.exists() && !file.delete()) {
            // best effort; rename below may still replace on some file systems
        }
        if (!tmp.renameTo(file)) {
            try (FileOutputStream fos = new FileOutputStream(file)) {
                fos.write(data);
                fos.getFD().sync();
            }
            //noinspection ResultOfMethodCallIgnored
            tmp.delete();
        }
    }

    private void makeBackup() {
        try {
            if (!backupDir.exists() && !backupDir.mkdirs()) return;
            File dest = new File(backupDir, "multipass-" + System.currentTimeMillis() + ".bak");
            byte[] old = readAll(file);
            try (FileOutputStream fos = new FileOutputStream(dest)) {
                fos.write(old);
            }
            File[] files = backupDir.listFiles();
            if (files == null) return;
            List<File> backups = new ArrayList<>();
            for (File f : files) {
                if (f.isFile() && f.getName().endsWith(".bak")) backups.add(f);
            }
            Collections.sort(backups, new Comparator<File>() {
                @Override
                public int compare(File a, File b) {
                    return b.getName().compareTo(a.getName());
                }
            });
            for (int i = MAX_BACKUPS; i < backups.size(); i++) {
                //noinspection ResultOfMethodCallIgnored
                backups.get(i).delete();
            }
        } catch (Exception ignored) {
            // A failed backup must not block saving the vault.
        }
    }

    public List<String> listBackups() {
        List<String> names = new ArrayList<>();
        if (!backupDir.exists()) return names;
        File[] files = backupDir.listFiles();
        if (files == null) return names;
        for (File f : files) {
            if (f.isFile() && f.getName().endsWith(".bak")) names.add(f.getName());
        }
        Collections.sort(names, Collections.reverseOrder());
        return names;
    }

    public byte[] readBackup(String name) throws IOException {
        if (name == null || name.contains("/") || name.contains("\\") || name.contains("..")) {
            throw new IOException("Некорректное имя резервной копии");
        }
        File f = new File(backupDir, name);
        if (!f.exists()) throw new IOException("Резервная копия не найдена");
        return readAll(f);
    }

    private static boolean startsWith(byte[] data, byte[] prefix) {
        if (data == null || data.length < prefix.length) return false;
        for (int i = 0; i < prefix.length; i++) {
            if (data[i] != prefix[i]) return false;
        }
        return true;
    }

    private static String newId() {
        return UUID.randomUUID().toString().replace("-", "").substring(0, 16);
    }

    private static byte[] readAll(File f) throws IOException {
        try (FileInputStream in = new FileInputStream(f)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
            return out.toByteArray();
        }
    }
}
