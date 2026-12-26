package com.critica.multipass;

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
import java.util.List;

import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

/** Encrypted local vault for the Android build of MultiPass. */
public class VaultManager {
    private static final byte[] MAGIC = "MPV1".getBytes(StandardCharsets.US_ASCII);
    private static final int SALT_LEN = 16;
    private static final int IV_LEN = 12;
    private static final int ITERATIONS = 120000;
    private static final int KEY_BITS = 256;

    private final File file;
    private final SecureRandom random = new SecureRandom();

    public static class Entry {
        public String service = "";
        public String login = "";
        public String password = "";
        public String url = "";
        public String category = "";
        public String notes = "";
        public String totp = "";
        public String kind = "password";
        public boolean favorite;
        public boolean pinned;
        public boolean trash;
        public long createdAt;
        public long updatedAt;
        public long passwordUpdatedAt;
        public int remindDays = 90;
    }

    public static class WrongPasswordException extends Exception {
        public WrongPasswordException() {
            super("Неверный мастер-пароль");
        }
    }

    public VaultManager(File filesDir) {
        this.file = new File(filesDir, "multipass_vault.dat");
    }

    public boolean exists() {
        return file.exists();
    }

    public void create(String password) throws Exception {
        save(password, new ArrayList<Entry>());
    }

    public ArrayList<Entry> unlock(String password) throws Exception {
        return decrypt(readAll(file), password);
    }

    public static ArrayList<Entry> decrypt(byte[] data, String password) throws Exception {
        int minLen = MAGIC.length + SALT_LEN + IV_LEN + 16;
        if (data.length < minLen) {
            throw new IOException("Файл хранилища повреждён");
        }
        for (int i = 0; i < MAGIC.length; i++) {
            if (data[i] != MAGIC[i]) {
                throw new IOException("Неизвестный формат хранилища");
            }
        }
        int pos = MAGIC.length;
        byte[] salt = Arrays.copyOfRange(data, pos, pos + SALT_LEN);
        pos += SALT_LEN;
        byte[] iv = Arrays.copyOfRange(data, pos, pos + IV_LEN);
        pos += IV_LEN;
        byte[] cipherText = Arrays.copyOfRange(data, pos, data.length);

        SecretKey key = deriveKey(password, salt);
        byte[] plain;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, iv));
            plain = cipher.doFinal(cipherText);
        } catch (AEADBadTagException e) {
            throw new WrongPasswordException();
        } catch (GeneralSecurityException e) {
            throw new GeneralSecurityException("Не удалось расшифровать хранилище", e);
        }

        JSONArray array = new JSONArray(new String(plain, StandardCharsets.UTF_8));
        ArrayList<Entry> entries = new ArrayList<>();
        for (int i = 0; i < array.length(); i++) {
            JSONObject o = array.getJSONObject(i);
            Entry e = new Entry();
            e.service = o.optString("service", "");
            e.login = o.optString("login", "");
            e.password = o.optString("password", "");
            e.url = o.optString("url", "");
            e.category = o.optString("category", "");
            e.notes = o.optString("notes", "");
            e.totp = o.optString("totp", "");
            e.kind = o.optString("kind", "password");
            if (e.kind.isEmpty()) {
                e.kind = "password";
            }
            e.favorite = o.optBoolean("favorite", false);
            e.pinned = o.optBoolean("pinned", false);
            e.trash = o.optBoolean("trash", false);
            e.createdAt = o.optLong("createdAt", 0L);
            e.updatedAt = o.optLong("updatedAt", 0L);
            e.passwordUpdatedAt = o.optLong("passwordUpdatedAt", 0L);
            e.remindDays = o.optInt("remindDays", 90);
            entries.add(e);
        }
        return entries;
    }

    public static byte[] encrypt(String password, List<Entry> entries) throws Exception {
        JSONArray array = new JSONArray();
        for (Entry e : entries) {
            JSONObject o = new JSONObject();
            o.put("service", e.service);
            o.put("login", e.login);
            o.put("password", e.password);
            o.put("url", e.url);
            o.put("category", e.category);
            o.put("notes", e.notes);
            o.put("totp", e.totp);
            o.put("kind", e.kind);
            o.put("favorite", e.favorite);
            o.put("pinned", e.pinned);
            o.put("trash", e.trash);
            o.put("createdAt", e.createdAt);
            o.put("updatedAt", e.updatedAt);
            o.put("passwordUpdatedAt", e.passwordUpdatedAt);
            o.put("remindDays", e.remindDays);
            array.put(o);
        }

        SecureRandom rng = new SecureRandom();
        byte[] salt = new byte[SALT_LEN];
        byte[] iv = new byte[IV_LEN];
        rng.nextBytes(salt);
        rng.nextBytes(iv);

        SecretKey key = deriveKey(password, salt);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key, new GCMParameterSpec(128, iv));
        byte[] cipherText = cipher.doFinal(array.toString().getBytes(StandardCharsets.UTF_8));

        ByteArrayOutputStream out = new ByteArrayOutputStream();
        out.write(MAGIC);
        out.write(salt);
        out.write(iv);
        out.write(cipherText);
        return out.toByteArray();
    }

    public void save(String password, List<Entry> entries) throws Exception {
        byte[] data = encrypt(password, entries);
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

    private static SecretKey deriveKey(String password, byte[] salt) throws GeneralSecurityException {
        SecretKeyFactory factory = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
        PBEKeySpec spec = new PBEKeySpec(password.toCharArray(), salt, ITERATIONS, KEY_BITS);
        try {
            byte[] keyBytes = factory.generateSecret(spec).getEncoded();
            return new SecretKeySpec(keyBytes, "AES");
        } finally {
            spec.clearPassword();
        }
    }

    private static byte[] readAll(File f) throws IOException {
        try (FileInputStream in = new FileInputStream(f)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) != -1) {
                out.write(buf, 0, n);
            }
            return out.toByteArray();
        }
    }
}
