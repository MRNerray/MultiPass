package com.critica.multipass;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.OpenableColumns;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.ArrayAdapter;
import android.widget.AutoCompleteTextView;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/** Native Android build of MultiPass by Critica. */
public class MainActivity extends Activity {
    private static final int REQ_EXPORT_VAULT = 1001;
    private static final int REQ_IMPORT_VAULT = 1002;
    private static final int REQ_IMPORT_CSV = 1003;
    private static final int REQ_ADD_ATTACHMENT = 1004;
    private static final int REQ_SAVE_ATTACHMENT = 1005;

    private static final String[] KIND_IDS = {
            "password", "note", "bank", "document", "api_key", "ssh_key", "wifi", "license"
    };

    private int BG, CARD, CARD2, FIELD, TEXT, MUTED, ACCENT, ACCENT_HOVER, ACCENT_LIGHT,
            ACCENT_SOFT, ON_ACCENT, CYAN, SUCCESS, WARN, DANGER, BORDER, BORDER_HI, TRACK;
    private boolean LIGHT;
    private Themes.Theme currentTheme;
    private final List<Themes.Theme> themeList = new ArrayList<>();
    private boolean newYear;

    private VaultManager vault;
    private ArrayList<VaultManager.Entry> entries;
    private ArrayList<VaultManager.JournalEvent> journal;
    private String masterPassword;
    private boolean unlocked;
    private boolean lockOnResume;
    private boolean externalPickerActive;
    private String query = "";
    private String filter = "all";
    private LinearLayout listContainer;
    private LinearLayout filterRow;
    private TextView countView;
    private EditText searchField;
    private AlertDialog currentDialog;
    private SharedPreferences prefs;
    private byte[] pendingExportBytes;
    private VaultManager.Entry pendingAttachmentEntry;
    private byte[] pendingAttachmentBytes;
    private String pendingAttachmentName;
    private String pendingAttachmentMime;
    private int sessionToken = 0;
    private final SecureRandom rng = new SecureRandom();
    private Handler handler;
    private Runnable autoLockRunnable;
    private long lastInteraction;
    private final List<String> services = new ArrayList<>();
    private final List<String> wordlist = new ArrayList<>();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE,
                WindowManager.LayoutParams.FLAG_SECURE);
        prefs = getSharedPreferences("multipass", MODE_PRIVATE);
        loadAssets();
        themeList.addAll(Themes.load(this));
        currentTheme = findTheme(prefs.getString("theme", "dark"));
        applyTheme();
        newYear = prefs.getBoolean("new_year", false);
        vault = new VaultManager(getFilesDir());
        lastInteraction = System.currentTimeMillis();
        handler = new Handler(Looper.getMainLooper());
        autoLockRunnable = new Runnable() {
            @Override
            public void run() {
                if (unlocked) {
                    int mins = prefs.getInt("autolock", 5);
                    if (mins > 0 && System.currentTimeMillis() - lastInteraction > mins * 60000L) {
                        clearUnlockedState();
                        lockOnResume = false;
                        renderAuth();
                        toast("Хранилище заблокировано по бездействию");
                    }
                }
                handler.postDelayed(this, 5000);
            }
        };
        handler.postDelayed(autoLockRunnable, 5000);
        renderAuth();
    }

    private void loadAssets() {
        try (InputStream in = getAssets().open("services.json")) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[4096];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
            JSONArray arr = new JSONArray(new String(out.toByteArray(), StandardCharsets.UTF_8));
            for (int i = 0; i < arr.length(); i++) services.add(arr.getString(i));
        } catch (Exception ignored) {
        }
        try (BufferedReader br = new BufferedReader(new InputStreamReader(getAssets().open("wordlist.txt"), StandardCharsets.UTF_8))) {
            String line;
            while ((line = br.readLine()) != null) {
                line = line.trim();
                if (!line.isEmpty()) wordlist.add(line);
            }
        } catch (Exception ignored) {
        }
    }

    private Themes.Theme findTheme(String id) {
        for (Themes.Theme t : themeList) {
            if (t.id.equals(id)) return t;
        }
        return themeList.isEmpty() ? new Themes.Theme() : themeList.get(0);
    }

    private void applyTheme() {
        Themes.Theme t = currentTheme == null ? new Themes.Theme() : currentTheme;
        LIGHT = t.light;
        BG = t.bg;
        CARD = t.surface;
        CARD2 = t.surfaceHi;
        FIELD = t.input;
        BORDER = t.border;
        BORDER_HI = t.borderHi;
        TEXT = t.text;
        MUTED = t.muted;
        ACCENT = t.accent;
        ACCENT_HOVER = t.accentHover;
        ACCENT_LIGHT = t.accentLight;
        ACCENT_SOFT = t.accentSoft;
        ON_ACCENT = t.onAccent;
        CYAN = t.cyan;
        SUCCESS = t.success;
        WARN = t.warn;
        DANGER = t.error;
        TRACK = t.track;
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
    }

    @Override
    protected void onResume() {
        super.onResume();
        lastInteraction = System.currentTimeMillis();
        if (lockOnResume) {
            lockOnResume = false;
            renderAuth();
        }
    }

    @Override
    protected void onStop() {
        super.onStop();
        if (unlocked && !externalPickerActive) {
            clearUnlockedState();
            lockOnResume = true;
        }
    }

    @Override
    protected void onDestroy() {
        if (handler != null && autoLockRunnable != null) {
            handler.removeCallbacks(autoLockRunnable);
        }
        super.onDestroy();
    }

    @Override
    public void onUserInteraction() {
        super.onUserInteraction();
        lastInteraction = System.currentTimeMillis();
    }

    @Override
    public void onBackPressed() {
        if (unlocked) {
            clearUnlockedState();
            lockOnResume = false;
            renderAuth();
        } else {
            super.onBackPressed();
        }
    }

    private void clearUnlockedState() {
        sessionToken++;
        if (currentDialog != null && currentDialog.isShowing()) {
            currentDialog.dismiss();
        }
        currentDialog = null;
        unlocked = false;
        masterPassword = null;
        entries = null;
        journal = null;
        query = "";
        filter = "all";
        pendingExportBytes = null;
        pendingAttachmentEntry = null;
        pendingAttachmentBytes = null;
        pendingAttachmentName = null;
        pendingAttachmentMime = null;
    }

    // ---------- UI helpers ----------

    private int dp(float value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private static int withAlpha(int color, int alpha) {
        return (color & 0x00FFFFFF) | ((alpha & 0xFF) << 24);
    }

    private GradientDrawable rounded(int color, float radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(radiusDp));
        return d;
    }

    private GradientDrawable glass(float radiusDp, int alpha) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(withAlpha(CARD, alpha));
        d.setCornerRadius(dp(radiusDp));
        d.setStroke(dp(1), BORDER);
        return d;
    }

    private GradientDrawable inputBackground() {
        GradientDrawable d = new GradientDrawable();
        d.setColor(withAlpha(FIELD, 0xF2));
        d.setCornerRadius(dp(14));
        d.setStroke(dp(1), BORDER);
        return d;
    }

    private GradientDrawable gradient(int c1, int c2, float radiusDp) {
        GradientDrawable d = new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[]{c1, c2});
        d.setCornerRadius(dp(radiusDp));
        return d;
    }

    private TextView textView(String text, float sp, int color, boolean bold) {
        TextView v = new TextView(this);
        v.setText(text);
        v.setTextSize(sp);
        v.setTextColor(color);
        if (bold) v.setTypeface(Typeface.DEFAULT_BOLD);
        return v;
    }

    private void styleInput(EditText e, String hint, int inputType) {
        e.setHint(hint);
        e.setHintTextColor(MUTED);
        e.setTextColor(TEXT);
        e.setTextSize(15);
        e.setBackground(inputBackground());
        e.setPadding(dp(14), dp(12), dp(14), dp(12));
        e.setInputType(inputType);
        e.setSingleLine(true);
    }

    private EditText input(String hint, int inputType) {
        EditText e = new EditText(this);
        styleInput(e, hint, inputType);
        return e;
    }

    private CheckBox check(String label, boolean checked) {
        CheckBox c = new CheckBox(this);
        c.setText(label);
        c.setTextColor(TEXT);
        c.setTextSize(13);
        c.setChecked(checked);
        c.setPadding(0, dp(2), 0, dp(2));
        return c;
    }

    private Button button(String label, int bg, int fg) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextColor(fg);
        b.setTextSize(15);
        b.setBackground(rounded(bg, 14));
        b.setPadding(dp(12), dp(10), dp(12), dp(10));
        b.setMinHeight(0);
        b.setMinimumHeight(0);
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setStateListAnimator(null);
        b.setElevation(0);
        b.setGravity(Gravity.CENTER);
        return b;
    }

    private Button primaryButton(String label) {
        Button b = button(label, ACCENT, ON_ACCENT);
        b.setBackground(gradient(ACCENT, ACCENT_HOVER, 16));
        return b;
    }

    private Button smallButton(String label, int bg, int fg) {
        Button b = button(label, bg, fg);
        b.setTextSize(12);
        b.setPadding(dp(6), dp(8), dp(6), dp(8));
        return b;
    }

    private LinearLayout.LayoutParams lp(int w, int h) {
        return new LinearLayout.LayoutParams(w, h);
    }

    private LinearLayout.LayoutParams lpMargins(int w, int h, int l, int t, int r, int b) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(w, h);
        p.setMargins(dp(l), dp(t), dp(r), dp(b));
        return p;
    }

    private LinearLayout.LayoutParams weightLp(float weight, int l, int r) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, weight);
        p.setMargins(dp(l), 0, dp(r), 0);
        return p;
    }

    private LinearLayout screenRoot() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(18), dp(22), dp(18), dp(22));
        return root;
    }

    private LinearLayout glassCard() {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setBackground(glass(24, 0xEB));
        card.setPadding(dp(18), dp(16), dp(18), dp(16));
        return card;
    }

    private void setScreen(View content, boolean scrollable) {
        FrameLayout frame = new FrameLayout(this);
        frame.addView(new AuroraBackgroundView(this, currentTheme, newYear),
                new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        View shown = content;
        if (scrollable) {
            ScrollView sv = new ScrollView(this);
            sv.setFillViewport(true);
            sv.addView(content, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            frame.addView(sv, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            shown = sv;
        } else {
            frame.addView(content, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        }
        setContentView(frame);
        shown.setAlpha(0f);
        shown.setTranslationY(dp(14));
        shown.animate().alpha(1f).translationY(0f).setDuration(240).start();
    }

    private AlertDialog.Builder dialogBuilder() {
        return new AlertDialog.Builder(this, LIGHT
                ? android.R.style.Theme_Material_Light_Dialog_Alert
                : android.R.style.Theme_Material_Dialog_Alert);
    }

    private void styleDialogButtons(AlertDialog d) {
        try {
            Button p = d.getButton(AlertDialog.BUTTON_POSITIVE);
            if (p != null) p.setTextColor(ACCENT);
            Button n = d.getButton(AlertDialog.BUTTON_NEGATIVE);
            if (n != null) n.setTextColor(MUTED);
            Button nu = d.getButton(AlertDialog.BUTTON_NEUTRAL);
            if (nu != null) nu.setTextColor(MUTED);
        } catch (Exception ignored) {
        }
    }

    private AlertDialog showDialog(AlertDialog d) {
        currentDialog = d;
        d.show();
        styleDialogButtons(d);
        return d;
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show();
    }

    private void copyText(final String text, String message) {
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm == null) return;
        cm.setPrimaryClip(ClipData.newPlainText("MultiPass", text));
        final int secs = prefs.getInt("clipboard_clear", 15);
        if (secs > 0) {
            toast(message + " Буфер очистится через " + secs + " с.");
            handler.postDelayed(new Runnable() {
                @Override
                public void run() {
                    try {
                        ClipboardManager cm2 = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                        if (cm2 == null) return;
                        ClipData clip = cm2.getPrimaryClip();
                        if (clip != null && clip.getItemCount() > 0) {
                            CharSequence cur = clip.getItemAt(0).coerceToText(MainActivity.this);
                            if (cur != null && text.contentEquals(cur)) {
                                if (Build.VERSION.SDK_INT >= 28) {
                                    cm2.clearPrimaryClip();
                                } else {
                                    cm2.setPrimaryClip(ClipData.newPlainText("", ""));
                                }
                            }
                        }
                    } catch (Exception ignored) {
                    }
                }
            }, secs * 1000L);
        } else {
            toast(message);
        }
    }

    private void log(String type, String detail) {
        if (journal == null) journal = new ArrayList<>();
        VaultManager.JournalEvent ev = new VaultManager.JournalEvent();
        ev.time = System.currentTimeMillis();
        ev.type = type;
        ev.detail = detail == null ? "" : detail;
        journal.add(ev);
        while (journal.size() > 2000) journal.remove(0);
    }

    private String journalLabel(String type) {
        if ("login".equals(type)) return "Вход выполнен";
        if ("entry_add".equals(type)) return "Запись создана";
        if ("entry_update".equals(type)) return "Запись изменена";
        if ("entry_delete".equals(type)) return "Запись удалена";
        if ("entry_restore".equals(type)) return "Запись восстановлена";
        if ("trash_purge".equals(type)) return "Удалено навсегда";
        if ("trash_empty".equals(type)) return "Корзина очищена";
        if ("import".equals(type)) return "Импорт";
        if ("export".equals(type)) return "Экспорт";
        if ("master_set".equals(type)) return "Мастер-пароль создан";
        if ("master_changed".equals(type)) return "Мастер-пароль изменён";
        if ("backup_restore".equals(type)) return "Восстановление из копии";
        if ("attachment_add".equals(type)) return "Вложение добавлено";
        if ("attachment_remove".equals(type)) return "Вложение удалено";
        return type;
    }

    private boolean persist() {
        if (masterPassword == null || entries == null) return false;
        try {
            vault.save(masterPassword, entries, journal == null ? new ArrayList<>() : journal);
            return true;
        } catch (Exception ex) {
            toast("Не удалось сохранить: " + ex.getMessage());
            return false;
        }
    }

    private int trashCount() {
        int n = 0;
        if (entries != null) {
            for (VaultManager.Entry e : entries) if (e.trash) n++;
        }
        return n;
    }

    private String summarize(List<String> names) {
        if (names.isEmpty()) return "—";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < Math.min(names.size(), 8); i++) {
            if (i > 0) sb.append(", ");
            sb.append(names.get(i));
        }
        if (names.size() > 8) sb.append(" и ещё ").append(names.size() - 8);
        return sb.toString();
    }

    private int parseIntOr(String s, int fallback) {
        try {
            return Integer.parseInt(s.trim());
        } catch (Exception ex) {
            return fallback;
        }
    }

    private String kindLabel(String kind) {
        if ("note".equals(kind)) return "Заметка";
        if ("bank".equals(kind)) return "Банковская карта";
        if ("document".equals(kind)) return "Документ";
        if ("api_key".equals(kind)) return "API-ключ";
        if ("ssh_key".equals(kind)) return "SSH-ключ";
        if ("wifi".equals(kind)) return "Wi-Fi";
        if ("license".equals(kind)) return "Лицензия";
        return "Обычная запись";
    }

    // ---------- auth ----------

    private void renderAuth() {
        boolean hasVault = vault.exists();
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER_HORIZONTAL);
        root.setPadding(dp(24), dp(38), dp(24), dp(24));

        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.ic_launcher);
        root.addView(logo, lpMargins(dp(78), dp(78), 0, 0, 0, 10));

        TextView brand = textView("MultiPass", 34, TEXT, true);
        brand.setGravity(Gravity.CENTER_HORIZONTAL);
        root.addView(brand);
        TextView by = textView("by Critica", 14, ACCENT, false);
        by.setGravity(Gravity.CENTER_HORIZONTAL);
        root.addView(by, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 20));

        LinearLayout card = glassCard();
        root.addView(card, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 16));

        String uname = prefs.getString("user_name", "");
        TextView title = textView(hasVault
                ? (uname.isEmpty() ? "Вход в хранилище" : "Здравствуйте, " + uname + "!")
                : "Создание хранилища", 21, TEXT, true);
        card.addView(title, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 6));
        TextView subtitle = textView(hasVault
                ? "Введите мастер-пароль, чтобы открыть сохранённые записи."
                : "Придумайте мастер-пароль (минимум 6 символов). Он не восстанавливается — не забывайте его.",
                14, MUTED, false);
        card.addView(subtitle, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 16));

        if (hasVault) {
            final EditText password = input("Мастер-пароль", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
            card.addView(password, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 14));
            final Button login = primaryButton("Войти");
            card.addView(login, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 4));
            login.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    String p = password.getText().toString();
                    if (p.isEmpty()) {
                        toast("Введите мастер-пароль");
                        return;
                    }
                    long now = System.currentTimeMillis();
                    long until = prefs.getLong("fail_until", 0L);
                    if (now < until) {
                        toast("Слишком много попыток. Подождите " + ((until - now) / 1000 + 1) + " с.");
                        return;
                    }
                    try {
                        VaultManager.VaultData data = vault.unlock(p);
                        entries = data.entries;
                        journal = data.journal;
                        masterPassword = p;
                        unlocked = true;
                        prefs.edit().remove("fail_count").remove("fail_until").apply();
                        log("login", "Вход выполнен");
                        persist();
                        renderMain();
                    } catch (VaultManager.WrongPasswordException ex) {
                        int fails = prefs.getInt("fail_count", 0) + 1;
                        if (fails >= 5) {
                            prefs.edit().putInt("fail_count", 0)
                                    .putLong("fail_until", System.currentTimeMillis() + 30000L).apply();
                            toast("Неверный мастер-пароль. Слишком много попыток — вход приостановлен на 30 с.");
                        } else {
                            prefs.edit().putInt("fail_count", fails).apply();
                            toast("Неверный мастер-пароль");
                        }
                        password.setText("");
                    } catch (Exception ex) {
                        toast("Ошибка: " + ex.getMessage());
                    }
                }
            });
        } else {
            final EditText name = input("Ваше имя (необязательно)", InputType.TYPE_CLASS_TEXT);
            card.addView(name, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 10));
            final EditText password = input("Мастер-пароль", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
            card.addView(password, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 10));
            final EditText repeat = input("Повторите мастер-пароль", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
            card.addView(repeat, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 14));
            final Button create = primaryButton("Создать хранилище");
            card.addView(create, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 4));
            create.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    String p1 = password.getText().toString();
                    String p2 = repeat.getText().toString();
                    if (p1.length() < 6) {
                        toast("Мастер-пароль должен быть не короче 6 символов");
                        return;
                    }
                    if (!p1.equals(p2)) {
                        toast("Пароли не совпадают");
                        return;
                    }
                    String nm = name.getText().toString().trim();
                    if (!nm.isEmpty()) prefs.edit().putString("user_name", nm).apply();
                    masterPassword = p1;
                    entries = new ArrayList<>();
                    journal = new ArrayList<>();
                    unlocked = true;
                    log("master_set", "Хранилище создано");
                    if (persist()) {
                        renderMain();
                        toast("Хранилище создано");
                    } else {
                        unlocked = false;
                        masterPassword = null;
                        entries = null;
                        journal = null;
                    }
                }
            });
        }

        TextView note = textView(
                "Данные хранятся только на этом устройстве в зашифрованном виде (AES-256-GCM, ключ из мастер-пароля через PBKDF2).",
                12, MUTED, false);
        note.setGravity(Gravity.CENTER_HORIZONTAL);
        root.addView(note, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 2, 0, 0));

        setScreen(root, true);
    }

    // ---------- main list ----------

    private void renderMain() {
        query = "";
        filter = "all";
        LinearLayout root = screenRoot();

        LinearLayout header = new LinearLayout(this);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout titleCol = new LinearLayout(this);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        TextView brand = textView(newYear ? "MultiPass ❄" : "MultiPass", 25, TEXT, true);
        titleCol.addView(brand);
        String uname = prefs.getString("user_name", "");
        TextView sub = textView(uname.isEmpty() ? "by Critica" : "Здравствуйте, " + uname, 12, ACCENT, false);
        titleCol.addView(sub);
        header.addView(titleCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Button menu = smallButton("Меню", CARD2, TEXT);
        header.addView(menu);
        root.addView(header, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 12));
        menu.setOnClickListener(v -> openMenu());

        searchField = input("Поиск: сервис, логин, тег…", InputType.TYPE_CLASS_TEXT);
        searchField.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {
                query = s == null ? "" : s.toString();
                renderListItems();
            }
            @Override public void afterTextChanged(Editable s) {}
        });
        root.addView(searchField, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 9));

        HorizontalScrollView hscroll = new HorizontalScrollView(this);
        hscroll.setHorizontalScrollBarEnabled(false);
        filterRow = new LinearLayout(this);
        filterRow.setOrientation(LinearLayout.HORIZONTAL);
        hscroll.addView(filterRow);
        root.addView(hscroll, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 10));
        renderFilterChips();

        LinearLayout actions = new LinearLayout(this);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        Button add = primaryButton("Добавить запись");
        Button change = button("Сменить пароль", CARD2, TEXT);
        actions.addView(add, weightLp(1f, 0, 5));
        actions.addView(change, weightLp(1f, 5, 0));
        root.addView(actions, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 12));
        add.setOnClickListener(v -> openEditor(null));
        change.setOnClickListener(v -> openChangeMaster());

        ScrollView listScroll = new ScrollView(this);
        listScroll.setFillViewport(true);
        listContainer = new LinearLayout(this);
        listContainer.setOrientation(LinearLayout.VERTICAL);
        listScroll.addView(listContainer);
        root.addView(listScroll, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        countView = textView("", 12, MUTED, false);
        countView.setPadding(0, dp(8), 0, 0);
        root.addView(countView);

        setScreen(root, false);
        renderListItems();
    }

    private void renderFilterChips() {
        if (filterRow == null) return;
        filterRow.removeAllViews();
        String[][] defs = {
                {"all", "Все"}, {"fav", "★ Избранное"}, {"pinned", "Закреплённые"},
                {"notes", "Заметки"}, {"weak", "Слабые"}, {"breach", "Утечки"}
        };
        for (String[] d : defs) {
            final String id = d[0];
            boolean active = id.equals(filter);
            Button chip = smallButton(d[1], active ? ACCENT : CARD2, active ? ON_ACCENT : TEXT);
            if (active) chip.setBackground(gradient(ACCENT, ACCENT_HOVER, 14));
            chip.setOnClickListener(v -> {
                filter = id;
                renderFilterChips();
                renderListItems();
            });
            filterRow.addView(chip, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 6, 0));
        }
    }

    private boolean matchesQuery(VaultManager.Entry e, String q) {
        if (q.isEmpty()) return true;
        String hay = (e.service + " " + e.login + " " + e.url + " " + e.category + " "
                + e.folder + " " + e.tags + " " + e.notes + " " + e.totp).toLowerCase(Locale.ROOT);
        return hay.contains(q);
    }

    private boolean passesFilter(VaultManager.Entry e) {
        if ("fav".equals(filter)) return e.favorite;
        if ("pinned".equals(filter)) return e.pinned;
        if ("notes".equals(filter)) return "note".equals(e.kind);
        if ("weak".equals(filter)) {
            return !"note".equals(e.kind) && e.password != null && !e.password.isEmpty()
                    && (e.password.length() < 10 || passwordClasses(e.password) < 3);
        }
        if ("breach".equals(filter)) return e.breach;
        return true;
    }

    private void renderListItems() {
        if (listContainer == null || entries == null) return;
        listContainer.removeAllViews();
        String q = query.trim().toLowerCase(Locale.ROOT);
        int activeCount = 0;
        final List<VaultManager.Entry> shown = new ArrayList<>();
        for (VaultManager.Entry e : entries) {
            if (e.trash) continue;
            activeCount++;
            if (matchesQuery(e, q) && passesFilter(e)) shown.add(e);
        }
        Collections.sort(shown, new Comparator<VaultManager.Entry>() {
            @Override
            public int compare(VaultManager.Entry a, VaultManager.Entry b) {
                int c = Boolean.compare(b.pinned, a.pinned);
                if (c != 0) return c;
                c = Boolean.compare(b.favorite, a.favorite);
                if (c != 0) return c;
                return a.service.compareToIgnoreCase(b.service);
            }
        });
        for (VaultManager.Entry e : shown) {
            listContainer.addView(buildEntryCard(e), lpMargins(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 11));
        }
        if (shown.isEmpty()) {
            TextView empty = textView(activeCount == 0
                    ? "Пока нет записей. Нажмите «Добавить запись»."
                    : "Ничего не найдено.", 14, MUTED, false);
            empty.setGravity(Gravity.CENTER);
            empty.setPadding(dp(12), dp(34), dp(12), dp(34));
            listContainer.addView(empty, lp(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        }
        if (countView != null) {
            String text = "Записей: " + activeCount;
            if (!q.isEmpty() || !"all".equals(filter)) text += " · показано: " + shown.size();
            if (trashCount() > 0) text += " · корзина: " + trashCount();
            countView.setText(text);
        }
    }

    private String reminderText(VaultManager.Entry e) {
        if ("note".equals(e.kind) || e.remindDays <= 0 || e.passwordUpdatedAt <= 0) return null;
        long age = System.currentTimeMillis() - e.passwordUpdatedAt;
        long limit = e.remindDays * 86400000L;
        if (age > limit) {
            long days = Math.max(1, age / 86400000L);
            return "Пора обновить пароль: прошло " + days + " дн.";
        }
        return null;
    }

    private int serviceColor(String service) {
        int[] cols = {ACCENT, CYAN, SUCCESS, WARN, ACCENT_LIGHT, ACCENT_HOVER};
        int h = Math.abs(service == null ? 0 : service.hashCode());
        return cols[h % cols.length];
    }

    private int contrastText(int color) {
        double lum = 0.299 * ((color >> 16) & 0xFF) + 0.587 * ((color >> 8) & 0xFF) + 0.114 * (color & 0xFF);
        return lum > 150 ? 0xFF071021 : 0xFFFFFFFF;
    }

    private String buildMeta(VaultManager.Entry e) {
        StringBuilder sb = new StringBuilder();
        if (e.folder != null && !e.folder.trim().isEmpty()) sb.append("Папка: ").append(e.folder.trim());
        if (e.tags != null && !e.tags.trim().isEmpty()) {
            if (sb.length() > 0) sb.append("  ·  ");
            String[] tags = e.tags.split(",");
            for (String t : tags) {
                String tag = t.trim();
                if (!tag.isEmpty()) sb.append("#").append(tag).append(" ");
            }
        }
        return sb.toString().trim();
    }

    private View buildEntryCard(final VaultManager.Entry e) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setBackground(glass(20, 0xEB));
        card.setPadding(dp(14), dp(13), dp(14), dp(11));

        LinearLayout top = new LinearLayout(this);
        top.setOrientation(LinearLayout.HORIZONTAL);
        String name = e.service.trim().isEmpty() ? "Без названия" : e.service;
        int sc = serviceColor(name);
        TextView avatar = textView(name.substring(0, 1).toUpperCase(Locale.ROOT), 18, contrastText(sc), true);
        avatar.setGravity(Gravity.CENTER);
        avatar.setBackground(rounded(sc, 22));
        top.addView(avatar, lpMargins(dp(42), dp(42), 0, 0, 12, 0));

        LinearLayout info = new LinearLayout(this);
        info.setOrientation(LinearLayout.VERTICAL);

        LinearLayout titleRow = new LinearLayout(this);
        titleRow.setOrientation(LinearLayout.HORIZONTAL);
        titleRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView service = textView(name, 17, TEXT, true);
        titleRow.addView(service, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        if (!"password".equals(e.kind)) {
            TextView badge = textView(kindLabel(e.kind), 10, ACCENT, true);
            badge.setBackground(rounded(withAlpha(ACCENT_SOFT, 0xF0), 8));
            badge.setPadding(dp(6), dp(2), dp(6), dp(2));
            titleRow.addView(badge);
        }
        info.addView(titleRow);

        if (e.pinned || e.favorite) {
            String tags = (e.pinned ? "Закреплено  " : "") + (e.favorite ? "★ Избранное" : "");
            info.addView(textView(tags.trim(), 11, ACCENT, false));
        }

        if ("note".equals(e.kind)) {
            if (!e.notes.trim().isEmpty()) {
                String preview = e.notes.length() > 160 ? e.notes.substring(0, 160) + "…" : e.notes;
                TextView noteView = textView(preview, 13, TEXT, false);
                noteView.setPadding(0, dp(4), 0, 0);
                noteView.setMaxLines(4);
                info.addView(noteView);
            }
        } else {
            if (!e.login.trim().isEmpty()) {
                TextView login = textView("Логин: " + e.login, 13, MUTED, false);
                login.setPadding(0, dp(3), 0, 0);
                info.addView(login);
            }
            if (!e.url.trim().isEmpty()) {
                final String rawUrl = e.url.trim();
                TextView url = textView(rawUrl, 12, ACCENT, false);
                url.setPadding(0, dp(3), 0, 0);
                url.setSingleLine(true);
                url.setOnClickListener(v -> {
                    try {
                        String u = rawUrl.contains("://") ? rawUrl : "https://" + rawUrl;
                        startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(u)));
                    } catch (Exception ex) {
                        toast("Не удалось открыть ссылку");
                    }
                });
                info.addView(url);
            }
            if (!e.category.trim().isEmpty()) {
                TextView cat = textView("Категория: " + e.category, 12, MUTED, false);
                cat.setPadding(0, dp(3), 0, 0);
                info.addView(cat);
            }
            String meta = buildMeta(e);
            if (!meta.isEmpty()) {
                TextView mv = textView(meta, 12, MUTED, false);
                mv.setPadding(0, dp(3), 0, 0);
                info.addView(mv);
            }
            String reminder = reminderText(e);
            if (reminder != null) {
                TextView rem = textView(reminder, 12, DANGER, true);
                rem.setPadding(0, dp(4), 0, 0);
                info.addView(rem);
            }
            if (e.breach) {
                TextView br = textView("Найден в утечках", 12, DANGER, true);
                br.setPadding(0, dp(4), 0, 0);
                info.addView(br);
            }
        }
        top.addView(info);
        card.addView(top);

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, dp(9), 0, 0);
        Button edit = smallButton("Изменить", CARD2, TEXT);
        Button copy = smallButton("Копировать", CARD2, TEXT);
        Button delete = smallButton("Удалить", withAlpha(DANGER, 0x33), DANGER);
        row.addView(edit, weightLp(1f, 0, 4));
        row.addView(copy, weightLp(1f, 4, 4));
        row.addView(delete, weightLp(1f, 4, 0));
        card.addView(row);
        edit.setOnClickListener(v -> openEditor(e));
        copy.setOnClickListener(v -> {
            if ("note".equals(e.kind)) {
                if (e.notes == null || e.notes.isEmpty()) toast("Заметка пуста");
                else copyText(e.notes, "Текст заметки скопирован");
            } else {
                copyPassword(e);
            }
        });
        delete.setOnClickListener(v -> confirmDelete(e));

        boolean hasTotp = !"note".equals(e.kind) && e.totp != null && !e.totp.trim().isEmpty();
        if (hasTotp || !e.attachments.isEmpty()) {
            LinearLayout extra = new LinearLayout(this);
            extra.setOrientation(LinearLayout.HORIZONTAL);
            extra.setPadding(0, dp(6), 0, 0);
            if (hasTotp) {
                Button totpBtn = smallButton("TOTP-код", withAlpha(ACCENT_SOFT, 0xEE), ACCENT);
                extra.addView(totpBtn, weightLp(1f, 0, 4));
                totpBtn.setOnClickListener(v -> showTotp(e));
            }
            Button attBtn = smallButton("Вложения" + (e.attachments.isEmpty() ? "" : " (" + e.attachments.size() + ")"),
                    withAlpha(ACCENT_SOFT, 0xEE), ACCENT);
            extra.addView(attBtn, hasTotp ? weightLp(1f, 4, 0) : weightLp(1f, 0, 0));
            attBtn.setOnClickListener(v -> openAttachmentsDialog(e));
            card.addView(extra);
        } else {
            Button attBtn = smallButton("Вложения", CARD2, TEXT);
            card.addView(attBtn, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 7, 0, 0));
            attBtn.setOnClickListener(v -> openAttachmentsDialog(e));
        }
        return card;
    }

    private void copyPassword(VaultManager.Entry e) {
        if (e.password == null || e.password.isEmpty()) {
            toast("Пароль пуст");
            return;
        }
        copyText(e.password, "Пароль скопирован");
    }

    private void confirmDelete(final VaultManager.Entry e) {
        AlertDialog dialog = dialogBuilder()
                .setTitle("Переместить в корзину?")
                .setMessage("Запись «" + (e.service.trim().isEmpty() ? "Без названия" : e.service) + "» можно будет восстановить из корзины.")
                .setPositiveButton("В корзину", (d, which) -> {
                    e.trash = true;
                    e.deletedAt = System.currentTimeMillis();
                    e.updatedAt = e.deletedAt;
                    log("entry_delete", e.service);
                    if (!persist()) {
                        e.trash = false;
                    } else {
                        renderListItems();
                        toast("Запись перемещена в корзину");
                    }
                })
                .setNegativeButton("Отмена", null)
                .create();
        showDialog(dialog);
    }

    // ---------- entry editor ----------

    private void label(LinearLayout parent, String text) {
        TextView l = textView(text, 12, MUTED, false);
        l.setPadding(0, dp(8), 0, dp(4));
        parent.addView(l);
    }

    private EditText labeledField(LinearLayout parent, String label, String hint, int inputType) {
        label(parent, label);
        EditText f = input(hint, inputType);
        parent.addView(f, lp(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return f;
    }

    private void openEditor(final VaultManager.Entry existing) {
        final boolean isNew = existing == null;
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(20), dp(4), dp(20), dp(4));

        label(form, "Сервис *");
        final AutoCompleteTextView service = new AutoCompleteTextView(this);
        styleInput(service, "Например, Gmail", InputType.TYPE_CLASS_TEXT);
        service.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_dropdown_item_1line, services));
        service.setThreshold(1);
        form.addView(service, lp(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        final String[] selectedKind = {isNew ? "password" : existing.kind};
        final Button kindBtn = smallButton("Тип: " + kindLabel(selectedKind[0]), CARD2, TEXT);
        form.addView(kindBtn, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 8, 0, 0));
        kindBtn.setOnClickListener(v -> {
            int checked = 0;
            String[] labels = new String[KIND_IDS.length];
            for (int i = 0; i < KIND_IDS.length; i++) {
                labels[i] = kindLabel(KIND_IDS[i]);
                if (KIND_IDS[i].equals(selectedKind[0])) checked = i;
            }
            AlertDialog pick = dialogBuilder()
                    .setTitle("Тип записи")
                    .setSingleChoiceItems(labels, checked, (dlg, which) -> {
                        selectedKind[0] = KIND_IDS[which];
                        kindBtn.setText("Тип: " + kindLabel(KIND_IDS[which]));
                        dlg.dismiss();
                    })
                    .setNegativeButton("Отмена", null)
                    .create();
            showDialog(pick);
        });

        final EditText login = labeledField(form, "Логин", "Email или имя пользователя", InputType.TYPE_CLASS_TEXT);
        final EditText password = labeledField(form, "Пароль", "Пароль", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        final CheckBox show = check("Показать пароль", false);
        form.addView(show, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 2, 0, 0));
        show.setOnCheckedChangeListener((buttonView, isChecked) -> {
            int type = InputType.TYPE_CLASS_TEXT | (isChecked
                    ? InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
                    : InputType.TYPE_TEXT_VARIATION_PASSWORD);
            password.setInputType(type);
            password.setSingleLine(true);
            password.setSelection(password.getText().length());
        });

        Button gen = smallButton("Сгенерировать пароль по настройкам", CARD2, TEXT);
        form.addView(gen, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 2));
        gen.setOnClickListener(v -> {
            password.setText(generatePasswordFromSettings());
            password.setSelection(password.getText().length());
        });

        if (!isNew && !existing.history.isEmpty()) {
            Button history = smallButton("История паролей (" + existing.history.size() + ")", withAlpha(ACCENT_SOFT, 0xEE), ACCENT);
            form.addView(history, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 2));
            history.setOnClickListener(v -> openHistoryDialog(existing, password));
        }

        final EditText url = labeledField(form, "Сайт / URL", "https://example.com", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        final EditText category = labeledField(form, "Категория", "Например, Работа", InputType.TYPE_CLASS_TEXT);
        final EditText folder = labeledField(form, "Папка", "Например, Личное", InputType.TYPE_CLASS_TEXT);
        final EditText tags = labeledField(form, "Теги (через запятую)", "работа, почта", InputType.TYPE_CLASS_TEXT);
        final EditText totp = labeledField(form, "Код 2FA (TOTP)", "Секрет base32 или otpauth://", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        final EditText remind = labeledField(form, "Напоминать о смене пароля через (дней, 0 — не напоминать)", "90", InputType.TYPE_CLASS_NUMBER);
        final EditText notes = labeledField(form, "Заметки", "Дополнительная информация…", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        notes.setSingleLine(false);
        notes.setMinLines(2);
        notes.setGravity(Gravity.TOP | Gravity.START);

        final CheckBox noteBox = check("Защищённая заметка (без пароля)", "note".equals(selectedKind[0]));
        final CheckBox favorite = check("★ Избранное", !isNew && existing.favorite);
        final CheckBox pinned = check("Закрепить вверху списка", !isNew && existing.pinned);
        form.addView(noteBox, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 4, 0, 0));
        form.addView(favorite, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));
        form.addView(pinned, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 2));

        if (!isNew) {
            service.setText(existing.service);
            login.setText(existing.login);
            password.setText(existing.password);
            url.setText(existing.url);
            category.setText(existing.category);
            folder.setText(existing.folder);
            tags.setText(existing.tags);
            totp.setText(existing.totp);
            remind.setText(String.valueOf(existing.remindDays));
            notes.setText(existing.notes);
        } else {
            remind.setText(String.valueOf(prefs.getInt("default_remind", 90)));
        }

        ScrollView scroll = new ScrollView(this);
        scroll.addView(form, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        int maxHeight = (int) (getResources().getDisplayMetrics().heightPixels * 0.64);
        scroll.setLayoutParams(new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, maxHeight));

        AlertDialog dialog = dialogBuilder()
                .setTitle(isNew ? "Новая запись" : "Редактировать запись")
                .setView(scroll)
                .setPositiveButton("Сохранить", null)
                .setNegativeButton("Отмена", null)
                .create();
        currentDialog = dialog;
        dialog.setOnShowListener(d -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String svc = service.getText().toString().trim();
            String pwd = password.getText().toString();
            boolean isNote = noteBox.isChecked() || "note".equals(selectedKind[0]);
            if (svc.isEmpty()) {
                toast("Укажите название сервиса");
                return;
            }
            if (!isNote && pwd.isEmpty()) {
                toast("Введите пароль");
                return;
            }
            long now = System.currentTimeMillis();
            VaultManager.Entry target = isNew ? new VaultManager.Entry() : existing;
            String oldPassword = isNew ? "" : existing.password;
            long oldPasswordAt = isNew ? 0L : existing.passwordUpdatedAt;
            target.service = svc;
            target.login = login.getText().toString().trim();
            target.url = url.getText().toString().trim();
            target.category = category.getText().toString().trim();
            target.folder = folder.getText().toString().trim();
            target.tags = tags.getText().toString().trim();
            target.notes = notes.getText().toString();
            target.totp = totp.getText().toString().trim().replace(" ", "").toUpperCase(Locale.ROOT);
            target.kind = isNote ? "note" : selectedKind[0];
            target.remindDays = Math.max(0, Math.min(3650, parseIntOr(remind.getText().toString(), 90)));
            target.favorite = favorite.isChecked();
            target.pinned = pinned.isChecked();
            target.updatedAt = now;
            if (isNew) {
                target.createdAt = now;
                target.password = pwd;
                target.passwordUpdatedAt = (!isNote && !pwd.isEmpty()) ? now : 0L;
                entries.add(0, target);
                log("entry_add", svc);
            } else {
                if (!isNote && !pwd.isEmpty() && !pwd.equals(oldPassword)) {
                    if (!oldPassword.isEmpty()) {
                        VaultManager.HistoryItem h = new VaultManager.HistoryItem();
                        h.password = oldPassword;
                        h.changedAt = oldPasswordAt > 0 ? oldPasswordAt : now;
                        target.history.add(0, h);
                        while (target.history.size() > 20) target.history.remove(target.history.size() - 1);
                    }
                    target.passwordUpdatedAt = now;
                } else if (isNote || pwd.isEmpty()) {
                    target.passwordUpdatedAt = 0L;
                } else if (target.passwordUpdatedAt == 0L) {
                    target.passwordUpdatedAt = now;
                }
                target.password = pwd;
                if (target.createdAt == 0L) target.createdAt = now;
                log("entry_update", svc);
            }
            if (persist()) {
                renderListItems();
                dialog.dismiss();
            }
        }));
        showDialog(dialog);
    }

    private void openHistoryDialog(final VaultManager.Entry e, final EditText passwordField) {
        if (e.history.isEmpty()) {
            toast("Истории пока нет");
            return;
        }
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setPadding(dp(20), dp(8), dp(20), dp(8));
        SimpleDateFormat fmt = new SimpleDateFormat("dd.MM.yyyy HH:mm", Locale.getDefault());
        for (int i = 0; i < e.history.size(); i++) {
            final VaultManager.HistoryItem h = e.history.get(i);
            LinearLayout item = new LinearLayout(this);
            item.setOrientation(LinearLayout.VERTICAL);
            item.setBackground(rounded(withAlpha(CARD2, 0xF0), 14));
            item.setPadding(dp(12), dp(10), dp(12), dp(8));
            item.addView(textView("Заменён " + fmt.format(new Date(h.changedAt)), 11, MUTED, false));
            TextView pv = textView(h.password, 14, TEXT, true);
            pv.setPadding(0, dp(3), 0, dp(6));
            item.addView(pv);
            Button restore = smallButton("Восстановить", withAlpha(ACCENT_SOFT, 0xEE), ACCENT);
            restore.setOnClickListener(v -> {
                passwordField.setText(h.password);
                passwordField.setSelection(passwordField.getText().length());
                toast("Пароль подставлен — нажмите «Сохранить»");
                if (currentDialog != null) currentDialog.dismiss();
            });
            item.addView(restore, lp(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            list.addView(item, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 8));
        }
        ScrollView scroll = new ScrollView(this);
        scroll.addView(list);
        scroll.setLayoutParams(new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                (int) (getResources().getDisplayMetrics().heightPixels * 0.55)));
        AlertDialog dialog = dialogBuilder()
                .setTitle("История паролей")
                .setMessage("Предыдущие пароли записи «" + e.service + "».")
                .setView(scroll)
                .setPositiveButton("Закрыть", null)
                .create();
        showDialog(dialog);
    }

    // ---------- attachments ----------

    private String displayName(Uri uri) {
        try (Cursor c = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                String n = c.getString(0);
                if (n != null && !n.isEmpty()) return n;
            }
        } catch (Exception ignored) {
        }
        return "file";
    }

    private void openAttachmentsDialog(final VaultManager.Entry e) {
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setPadding(dp(20), dp(8), dp(20), dp(8));
        if (e.attachments.isEmpty()) {
            TextView empty = textView("Нет вложений. Нажмите «Добавить файл».", 14, MUTED, false);
            empty.setPadding(0, dp(16), 0, dp(16));
            list.addView(empty);
        } else {
            for (int i = 0; i < e.attachments.size(); i++) {
                final VaultManager.Attachment a = e.attachments.get(i);
                LinearLayout item = new LinearLayout(this);
                item.setOrientation(LinearLayout.VERTICAL);
                item.setBackground(rounded(withAlpha(CARD2, 0xF0), 14));
                item.setPadding(dp(12), dp(10), dp(12), dp(8));
                item.addView(textView(a.name, 14, TEXT, true));
                item.addView(textView((a.data.length / 1024) + " КБ · " + (a.mime == null ? "" : a.mime), 11, MUTED, false));
                LinearLayout row = new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                row.setPadding(0, dp(7), 0, 0);
                Button save = smallButton("Сохранить", withAlpha(ACCENT_SOFT, 0xEE), ACCENT);
                Button remove = smallButton("Убрать", withAlpha(DANGER, 0x33), DANGER);
                row.addView(save, weightLp(1f, 0, 4));
                row.addView(remove, weightLp(1f, 4, 0));
                item.addView(row);
                save.setOnClickListener(v -> {
                    pendingAttachmentEntry = e;
                    pendingAttachmentBytes = a.data;
                    pendingAttachmentName = a.name;
                    pendingAttachmentMime = a.mime;
                    if (currentDialog != null) currentDialog.dismiss();
                    launchSaveAttachment();
                });
                remove.setOnClickListener(v -> {
                    e.attachments.remove(a);
                    log("attachment_remove", a.name);
                    persist();
                    if (currentDialog != null) currentDialog.dismiss();
                    openAttachmentsDialog(e);
                });
                list.addView(item, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 8));
            }
        }
        TextView limits = textView("Ограничения: до 10 МБ на файл, 25 МБ на запись, до 50 файлов.", 11, MUTED, false);
        limits.setPadding(0, dp(8), 0, dp(4));
        list.addView(limits);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(list);
        scroll.setLayoutParams(new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                (int) (getResources().getDisplayMetrics().heightPixels * 0.55)));
        AlertDialog dialog = dialogBuilder()
                .setTitle("Вложения: " + (e.service.trim().isEmpty() ? "Без названия" : e.service))
                .setView(scroll)
                .setPositiveButton("Добавить файл", null)
                .setNegativeButton("Закрыть", null)
                .create();
        showDialog(dialog);
        Button addBtn = dialog.getButton(AlertDialog.BUTTON_POSITIVE);
        if (addBtn != null) {
            addBtn.setOnClickListener(v -> {
                pendingAttachmentEntry = e;
                if (currentDialog != null) currentDialog.dismiss();
                externalPickerActive = true;
                Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("*/*");
                startActivityForResult(intent, REQ_ADD_ATTACHMENT);
            });
        }
    }

    private void launchSaveAttachment() {
        externalPickerActive = true;
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType(pendingAttachmentMime == null || pendingAttachmentMime.isEmpty()
                ? "application/octet-stream" : pendingAttachmentMime);
        intent.putExtra(Intent.EXTRA_TITLE, pendingAttachmentName == null ? "file" : pendingAttachmentName);
        startActivityForResult(intent, REQ_SAVE_ATTACHMENT);
    }

    // ---------- TOTP ----------

    private String extractTotpSecret(String raw) {
        if (raw == null) return null;
        String s = raw.trim();
        if (s.toLowerCase(Locale.ROOT).startsWith("otpauth://")) {
            try {
                Uri uri = Uri.parse(s);
                String sec = uri.getQueryParameter("secret");
                if (sec != null && !sec.trim().isEmpty()) return sec.trim();
            } catch (Exception ignored) {
            }
            int idx = s.indexOf("secret=");
            if (idx >= 0) {
                String rest = s.substring(idx + 7);
                int amp = rest.indexOf('&');
                return amp >= 0 ? rest.substring(0, amp) : rest;
            }
            return null;
        }
        int idx = s.indexOf("secret=");
        if (s.contains("otpauth") && idx >= 0) {
            String rest = s.substring(idx + 7);
            int amp = rest.indexOf('&');
            return amp >= 0 ? rest.substring(0, amp) : rest;
        }
        return s.replace(" ", "").replace("=", "");
    }

    private static byte[] base32Decode(String secret) {
        if (secret == null) return null;
        String s = secret.trim().replace(" ", "").replace("=", "").toUpperCase(Locale.ROOT);
        final String alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        int buffer = 0;
        int bits = 0;
        for (int i = 0; i < s.length(); i++) {
            int v = alphabet.indexOf(s.charAt(i));
            if (v < 0) return null;
            buffer = (buffer << 5) | v;
            bits += 5;
            if (bits >= 8) {
                out.write((buffer >> (bits - 8)) & 0xFF);
                bits -= 8;
            }
        }
        byte[] result = out.toByteArray();
        return result.length == 0 ? null : result;
    }

    private static String totpCode(String rawSecret, long timeMillis) {
        String secret = rawSecret;
        if (secret == null) return null;
        if (secret.startsWith("otpauth://") || secret.contains("secret=")) {
            int idx = secret.indexOf("secret=");
            if (idx >= 0) {
                String rest = secret.substring(idx + 7);
                int amp = rest.indexOf('&');
                secret = amp >= 0 ? rest.substring(0, amp) : rest;
            }
        }
        byte[] key = base32Decode(secret);
        if (key == null) return null;
        try {
            long counter = (timeMillis / 1000L) / 30L;
            byte[] data = new byte[8];
            for (int i = 7; i >= 0; i--) {
                data[i] = (byte) (counter & 0xFF);
                counter >>= 8;
            }
            Mac mac = Mac.getInstance("HmacSHA1");
            mac.init(new SecretKeySpec(key, "HmacSHA1"));
            byte[] hash = mac.doFinal(data);
            int offset = hash[hash.length - 1] & 0x0F;
            int binary = ((hash[offset] & 0x7F) << 24)
                    | ((hash[offset + 1] & 0xFF) << 16)
                    | ((hash[offset + 2] & 0xFF) << 8)
                    | (hash[offset + 3] & 0xFF);
            return String.format(Locale.ROOT, "%06d", binary % 1000000);
        } catch (Exception ex) {
            return null;
        }
    }

    private void showTotp(final VaultManager.Entry e) {
        final String secret = extractTotpSecret(e.totp);
        final String code = totpCode(secret, System.currentTimeMillis());
        if (code == null || secret == null) {
            toast("Неверный секрет TOTP");
            return;
        }
        final Handler h = new Handler(Looper.getMainLooper());
        final Runnable[] upd = new Runnable[1];
        long remaining = 30L - ((System.currentTimeMillis() / 1000L) % 30L);
        final AlertDialog dialog = dialogBuilder()
                .setTitle("TOTP: " + (e.service.trim().isEmpty() ? "Без названия" : e.service))
                .setMessage("Код: " + code + "\nДействует ещё " + remaining + " с")
                .setPositiveButton("Копировать", null)
                .setNegativeButton("Закрыть", null)
                .create();
        upd[0] = new Runnable() {
            @Override
            public void run() {
                if (!dialog.isShowing()) return;
                long now = System.currentTimeMillis();
                String c = totpCode(secret, now);
                long sec = 30L - ((now / 1000L) % 30L);
                dialog.setMessage("Код: " + c + "\nДействует ещё " + sec + " с");
                h.postDelayed(this, 1000);
            }
        };
        dialog.setOnDismissListener(d -> h.removeCallbacks(upd[0]));
        showDialog(dialog);
        Button copyBtn = dialog.getButton(AlertDialog.BUTTON_POSITIVE);
        if (copyBtn != null) {
            copyBtn.setOnClickListener(v -> copyText(totpCode(secret, System.currentTimeMillis()), "Код 2FA скопирован"));
        }
        h.postDelayed(upd[0], 1000);
    }

    // ---------- audit ----------

    private int passwordClasses(String pw) {
        int c = 0;
        boolean lower = false, upper = false, digit = false, other = false;
        for (int i = 0; i < pw.length(); i++) {
            char ch = pw.charAt(i);
            if (ch >= 'a' && ch <= 'z') lower = true;
            else if (ch >= 'A' && ch <= 'Z') upper = true;
            else if (ch >= '0' && ch <= '9') digit = true;
            else other = true;
        }
        if (lower) c++;
        if (upper) c++;
        if (digit) c++;
        if (other) c++;
        return c;
    }

    private void openAudit() {
        List<VaultManager.Entry> active = new ArrayList<>();
        for (VaultManager.Entry e : entries) {
            if (!e.trash && !"note".equals(e.kind)) active.add(e);
        }
        int weak = 0, old = 0, breach = 0;
        List<String> weakNames = new ArrayList<>();
        List<String> oldNames = new ArrayList<>();
        Map<String, Integer> counts = new HashMap<>();
        for (VaultManager.Entry e : active) {
            String pw = e.password == null ? "" : e.password;
            if (pw.isEmpty()) continue;
            counts.put(pw, counts.containsKey(pw) ? counts.get(pw) + 1 : 1);
            if (pw.length() < 10 || passwordClasses(pw) < 3) {
                weak++;
                weakNames.add(e.service);
            }
            if (reminderText(e) != null) {
                old++;
                oldNames.add(e.service);
            }
            if (e.breach) breach++;
        }
        List<String> reusedNames = new ArrayList<>();
        for (VaultManager.Entry e : active) {
            String pw = e.password == null ? "" : e.password;
            if (!pw.isEmpty() && counts.containsKey(pw) && counts.get(pw) > 1) reusedNames.add(e.service);
        }
        int score = 100 - Math.min(100, weak * 8 + reusedNames.size() * 6 + old * 4 + breach * 15);
        score = Math.max(0, score);
        StringBuilder msg = new StringBuilder();
        msg.append("Активных записей с паролями: ").append(active.size()).append("\n");
        msg.append("Оценка: ").append(score).append(" из 100\n\n");
        msg.append("Слабые пароли: ").append(weak).append("\n").append(summarize(weakNames)).append("\n\n");
        msg.append("Повторяющиеся пароли: ").append(reusedNames.size()).append("\n").append(summarize(reusedNames)).append("\n\n");
        msg.append("Пора обновить пароль: ").append(old).append("\n").append(summarize(oldNames)).append("\n\n");
        msg.append("Найдено в утечках: ").append(breach);
        AlertDialog dialog = dialogBuilder()
                .setTitle("Аудит паролей")
                .setMessage(msg.toString())
                .setPositiveButton("OK", null)
                .create();
        showDialog(dialog);
    }

    // ---------- trash ----------

    private void openTrash() {
        final List<VaultManager.Entry> trashed = new ArrayList<>();
        for (VaultManager.Entry e : entries) if (e.trash) trashed.add(e);
        if (trashed.isEmpty()) {
            toast("Корзина пуста");
            return;
        }
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setPadding(dp(20), dp(8), dp(20), dp(8));
        SimpleDateFormat fmt = new SimpleDateFormat("dd.MM.yyyy HH:mm", Locale.getDefault());
        for (int i = 0; i < trashed.size(); i++) {
            final VaultManager.Entry e = trashed.get(i);
            LinearLayout card = new LinearLayout(this);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setBackground(rounded(withAlpha(CARD2, 0xF0), 14));
            card.setPadding(dp(12), dp(10), dp(12), dp(8));
            String name = e.service.trim().isEmpty() ? "Без названия" : e.service;
            card.addView(textView(name, 15, TEXT, true));
            if (!e.login.trim().isEmpty()) card.addView(textView(e.login, 12, MUTED, false));
            if (e.deletedAt > 0) card.addView(textView("Удалено " + fmt.format(new Date(e.deletedAt)), 11, MUTED, false));
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setPadding(0, dp(6), 0, 0);
            Button restore = smallButton("Восстановить", withAlpha(ACCENT_SOFT, 0xEE), ACCENT);
            Button forever = smallButton("Удалить навсегда", withAlpha(DANGER, 0x33), DANGER);
            row.addView(restore, weightLp(1f, 0, 4));
            row.addView(forever, weightLp(1f, 4, 0));
            card.addView(row);
            list.addView(card, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 8));
            restore.setOnClickListener(v -> {
                e.trash = false;
                e.updatedAt = System.currentTimeMillis();
                log("entry_restore", e.service);
                if (persist()) {
                    toast("Запись восстановлена");
                    renderListItems();
                    if (currentDialog != null) currentDialog.dismiss();
                    if (trashCount() > 0) openTrash();
                } else {
                    e.trash = true;
                }
            });
            forever.setOnClickListener(v -> {
                entries.remove(e);
                log("trash_purge", e.service);
                persist();
                renderListItems();
                if (currentDialog != null) currentDialog.dismiss();
                toast("Удалено навсегда");
                if (trashCount() > 0) openTrash();
            });
        }
        ScrollView scroll = new ScrollView(this);
        scroll.addView(list);
        scroll.setLayoutParams(new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                (int) (getResources().getDisplayMetrics().heightPixels * 0.58)));
        AlertDialog dialog = dialogBuilder()
                .setTitle("Корзина (" + trashed.size() + ")")
                .setView(scroll)
                .setPositiveButton("Очистить корзину", (d, which) -> {
                    for (int i = entries.size() - 1; i >= 0; i--) {
                        if (entries.get(i).trash) entries.remove(i);
                    }
                    log("trash_empty", "");
                    persist();
                    renderListItems();
                    toast("Корзина очищена");
                })
                .setNegativeButton("Закрыть", null)
                .create();
        showDialog(dialog);
    }

    // ---------- menu ----------

    private void openMenu() {
        int tc = trashCount();
        String[] items = {
                "Сгенерировать пароль",
                "Настройки генератора",
                "Аудит паролей",
                "Журнал действий",
                tc > 0 ? "Корзина (" + tc + ")" : "Корзина",
                "Проверка утечек (HIBP)",
                "Резервные копии",
                "Темы оформления",
                "Настройки",
                "Экспорт зашифрованного хранилища",
                "Импорт .mpvault",
                "Импорт CSV",
                "Сменить мастер-пароль",
                "Заблокировать"
        };
        AlertDialog dialog = dialogBuilder()
                .setTitle("Меню")
                .setItems(items, (d, which) -> {
                    switch (which) {
                        case 0: openGeneratedPassword(); break;
                        case 1: openGeneratorSettings(); break;
                        case 2: openAudit(); break;
                        case 3: openJournal(); break;
                        case 4: openTrash(); break;
                        case 5: openBreachCheck(); break;
                        case 6: openBackups(); break;
                        case 7: openThemes(); break;
                        case 8: openSettings(); break;
                        case 9: launchExportVault(); break;
                        case 10: launchImportVault(); break;
                        case 11: launchImportCsv(); break;
                        case 12: openChangeMaster(); break;
                        case 13:
                            clearUnlockedState();
                            lockOnResume = false;
                            renderAuth();
                            break;
                    }
                })
                .setNegativeButton("Закрыть", null)
                .create();
        showDialog(dialog);
    }

    // ---------- generator ----------

    private void openGeneratorSettings() {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(20), dp(4), dp(20), dp(4));

        LinearLayout presets = new LinearLayout(this);
        presets.setOrientation(LinearLayout.HORIZONTAL);
        Button strong = smallButton("Надёжный", CARD2, TEXT);
        Button easy = smallButton("Удобный", CARD2, TEXT);
        Button pin = smallButton("PIN", CARD2, TEXT);
        Button phraseBtn = smallButton("Фраза", CARD2, TEXT);
        presets.addView(strong, weightLp(1f, 0, 3));
        presets.addView(easy, weightLp(1f, 3, 3));
        presets.addView(pin, weightLp(1f, 3, 3));
        presets.addView(phraseBtn, weightLp(1f, 3, 0));
        form.addView(presets, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 4, 0, 4));

        final CheckBox phrase = check("Парольная фраза (слова через «-»)", prefs.getBoolean("gen_phrase", false));
        final EditText length = labeledField(form, "Длина пароля (4–128)", "18", InputType.TYPE_CLASS_NUMBER);
        length.setText(String.valueOf(prefs.getInt("gen_len", 18)));
        final EditText words = labeledField(form, "Количество слов (3–10)", "6", InputType.TYPE_CLASS_NUMBER);
        words.setText(String.valueOf(prefs.getInt("gen_words", 6)));
        final CheckBox lower = check("Строчные буквы (a–z)", prefs.getBoolean("gen_lower", true));
        final CheckBox upper = check("Заглавные буквы (A–Z)", prefs.getBoolean("gen_upper", true));
        final CheckBox digits = check("Цифры (0–9)", prefs.getBoolean("gen_digits", true));
        final CheckBox symbols = check("Символы (!@#$%^&*-_=+)", prefs.getBoolean("gen_symbols", true));
        final CheckBox similar = check("Исключать похожие (0, O, 1, l, I)", prefs.getBoolean("gen_similar", false));
        form.addView(phrase, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));
        form.addView(lower, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));
        form.addView(upper, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));
        form.addView(digits, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));
        form.addView(symbols, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));
        form.addView(similar, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));

        strong.setOnClickListener(v -> setGenPreset(phrase, length, words, lower, upper, digits, symbols, similar, false, 24, 6, true, true, true, true, false));
        easy.setOnClickListener(v -> setGenPreset(phrase, length, words, lower, upper, digits, symbols, similar, false, 16, 6, true, true, true, false, true));
        pin.setOnClickListener(v -> setGenPreset(phrase, length, words, lower, upper, digits, symbols, similar, false, 6, 6, false, false, true, false, false));
        phraseBtn.setOnClickListener(v -> setGenPreset(phrase, length, words, lower, upper, digits, symbols, similar, true, 18, 6, true, true, true, true, false));

        AlertDialog dialog = dialogBuilder()
                .setTitle("Настройки генератора")
                .setView(form)
                .setPositiveButton("Сохранить", null)
                .setNegativeButton("Отмена", null)
                .create();
        currentDialog = dialog;
        dialog.setOnShowListener(d -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            int len = parseIntOr(length.getText().toString(), 18);
            int wc = parseIntOr(words.getText().toString(), 6);
            if (len < 4 || len > 128) {
                toast("Длина должна быть от 4 до 128");
                return;
            }
            if (wc < 3 || wc > 10) {
                toast("Количество слов — от 3 до 10");
                return;
            }
            if (!phrase.isChecked() && !lower.isChecked() && !upper.isChecked() && !digits.isChecked() && !symbols.isChecked()) {
                toast("Выберите хотя бы один набор символов");
                return;
            }
            prefs.edit()
                    .putBoolean("gen_phrase", phrase.isChecked())
                    .putInt("gen_len", len)
                    .putInt("gen_words", wc)
                    .putBoolean("gen_lower", lower.isChecked())
                    .putBoolean("gen_upper", upper.isChecked())
                    .putBoolean("gen_digits", digits.isChecked())
                    .putBoolean("gen_symbols", symbols.isChecked())
                    .putBoolean("gen_similar", similar.isChecked())
                    .apply();
            toast("Настройки генератора сохранены");
            dialog.dismiss();
        }));
        showDialog(dialog);
    }

    private void setGenPreset(CheckBox phrase, EditText length, EditText words,
                              CheckBox lower, CheckBox upper, CheckBox digits, CheckBox symbols, CheckBox similar,
                              boolean phraseMode, int len, int wc, boolean lo, boolean up, boolean di, boolean sy, boolean sim) {
        phrase.setChecked(phraseMode);
        length.setText(String.valueOf(len));
        words.setText(String.valueOf(wc));
        lower.setChecked(lo);
        upper.setChecked(up);
        digits.setChecked(di);
        symbols.setChecked(sy);
        similar.setChecked(sim);
    }

    private String generatePasswordFromSettings() {
        if (prefs.getBoolean("gen_phrase", false)) {
            int count = Math.max(3, Math.min(10, prefs.getInt("gen_words", 6)));
            if (wordlist.isEmpty()) return "correct-horse-battery-staple";
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < count; i++) {
                if (i > 0) sb.append("-");
                sb.append(wordlist.get(rng.nextInt(wordlist.size())));
            }
            return sb.toString();
        }
        int len = Math.max(4, Math.min(128, prefs.getInt("gen_len", 18)));
        boolean similar = prefs.getBoolean("gen_similar", false);
        String lower = similar ? "abcdefghijkmnopqrstuvwxyz" : "abcdefghijklmnopqrstuvwxyz";
        String upper = similar ? "ABCDEFGHJKLMNPQRSTUVWXYZ" : "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
        String digits = similar ? "23456789" : "0123456789";
        String sym = "!@#$%^&*-_=+";
        List<String> groups = new ArrayList<>();
        if (prefs.getBoolean("gen_lower", true)) groups.add(lower);
        if (prefs.getBoolean("gen_upper", true)) groups.add(upper);
        if (prefs.getBoolean("gen_digits", true)) groups.add(digits);
        if (prefs.getBoolean("gen_symbols", true)) groups.add(sym);
        if (groups.isEmpty()) {
            groups.add(lower);
            groups.add(digits);
        }
        StringBuilder all = new StringBuilder();
        for (String g : groups) all.append(g);
        StringBuilder sb = new StringBuilder(len);
        for (String g : groups) {
            if (sb.length() >= len) break;
            sb.append(g.charAt(rng.nextInt(g.length())));
        }
        while (sb.length() < len) sb.append(all.charAt(rng.nextInt(all.length())));
        for (int i = sb.length() - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            char t = sb.charAt(i);
            sb.setCharAt(i, sb.charAt(j));
            sb.setCharAt(j, t);
        }
        return sb.toString();
    }

    private void openGeneratedPassword() {
        final String pw = generatePasswordFromSettings();
        AlertDialog dialog = dialogBuilder()
                .setTitle("Сгенерированный пароль")
                .setMessage(pw)
                .setPositiveButton("Копировать", (d, which) -> copyText(pw, "Пароль скопирован"))
                .setNegativeButton("Закрыть", null)
                .create();
        showDialog(dialog);
        TextView msg = dialog.findViewById(android.R.id.message);
        if (msg != null) msg.setTextIsSelectable(true);
    }

    // ---------- journal ----------

    private void openJournal() {
        StringBuilder sb = new StringBuilder();
        SimpleDateFormat fmt = new SimpleDateFormat("dd.MM.yyyy HH:mm", Locale.getDefault());
        if (journal != null) {
            for (int i = journal.size() - 1; i >= 0; i--) {
                VaultManager.JournalEvent ev = journal.get(i);
                if (sb.length() > 0) sb.append("\n");
                sb.append(fmt.format(new Date(ev.time))).append(" — ").append(journalLabel(ev.type));
                if (ev.detail != null && !ev.detail.isEmpty()) sb.append(": ").append(ev.detail);
            }
        }
        if (sb.length() == 0) sb.append("Событий пока нет.");
        final AlertDialog dialog = dialogBuilder()
                .setTitle("Журнал действий")
                .setMessage(sb.toString())
                .setPositiveButton("Очистить журнал", null)
                .setNegativeButton("Закрыть", null)
                .create();
        dialog.setOnShowListener(d -> {
            Button p = dialog.getButton(AlertDialog.BUTTON_POSITIVE);
            if (p != null) p.setOnClickListener(v -> {
                journal = new ArrayList<>();
                persist();
                dialog.dismiss();
                toast("Журнал очищен");
            });
        });
        showDialog(dialog);
    }

    // ---------- settings & themes ----------

    private void openSettings() {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(20), dp(4), dp(20), dp(4));
        final EditText auto = labeledField(form, "Автоблокировка, мин (0 — выкл.)", "5", InputType.TYPE_CLASS_NUMBER);
        auto.setText(String.valueOf(prefs.getInt("autolock", 5)));
        final EditText clip = labeledField(form, "Очистка буфера, сек (0 — выкл.)", "15", InputType.TYPE_CLASS_NUMBER);
        clip.setText(String.valueOf(prefs.getInt("clipboard_clear", 15)));
        final EditText remind = labeledField(form, "Напоминать о смене пароля по умолчанию, дн (0 — выкл.)", "90", InputType.TYPE_CLASS_NUMBER);
        remind.setText(String.valueOf(prefs.getInt("default_remind", 90)));
        final CheckBox ny = check("🎄 Новогодний режим", newYear);
        form.addView(ny, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 6, 0, 0));
        TextView hint = textView("Тема выбирается в меню «Темы оформления».", 12, MUTED, false);
        hint.setPadding(0, dp(8), 0, 0);
        form.addView(hint);

        AlertDialog dialog = dialogBuilder()
                .setTitle("Настройки")
                .setView(form)
                .setPositiveButton("Сохранить", null)
                .setNegativeButton("Отмена", null)
                .create();
        currentDialog = dialog;
        dialog.setOnShowListener(d -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            int a = Math.max(0, Math.min(120, parseIntOr(auto.getText().toString(), 5)));
            int c = Math.max(0, Math.min(300, parseIntOr(clip.getText().toString(), 15)));
            int r = Math.max(0, Math.min(3650, parseIntOr(remind.getText().toString(), 90)));
            prefs.edit().putInt("autolock", a).putInt("clipboard_clear", c)
                    .putInt("default_remind", r).putBoolean("new_year", ny.isChecked()).apply();
            newYear = ny.isChecked();
            dialog.dismiss();
            toast("Настройки сохранены");
            if (unlocked) renderMain(); else renderAuth();
        }));
        showDialog(dialog);
    }

    private void openThemes() {
        if (themeList.isEmpty()) {
            toast("Темы не загружены");
            return;
        }
        String[] names = new String[themeList.size()];
        int checked = 0;
        for (int i = 0; i < themeList.size(); i++) {
            names[i] = themeList.get(i).name;
            if (themeList.get(i).id.equals(currentTheme.id)) checked = i;
        }
        AlertDialog dialog = dialogBuilder()
                .setTitle("Темы оформления")
                .setSingleChoiceItems(names, checked, (d, which) -> {
                    Themes.Theme t = themeList.get(which);
                    currentTheme = t;
                    prefs.edit().putString("theme", t.id).apply();
                    applyTheme();
                    d.dismiss();
                    if (unlocked) renderMain(); else renderAuth();
                    toast("Тема: " + t.name);
                })
                .setNegativeButton("Закрыть", null)
                .create();
        showDialog(dialog);
    }

    // ---------- backups ----------

    private void openBackups() {
        final List<String> names = vault.listBackups();
        if (names.isEmpty()) {
            toast("Резервных копий пока нет");
            return;
        }
        AlertDialog dialog = dialogBuilder()
                .setTitle("Резервные копии")
                .setItems(names.toArray(new String[0]), (d, which) -> promptRestoreBackup(names.get(which)))
                .setNegativeButton("Закрыть", null)
                .create();
        showDialog(dialog);
    }

    private void promptRestoreBackup(final String name) {
        final EditText pw = input("Мастер-пароль резервной копии", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        LinearLayout wrap = new LinearLayout(this);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setPadding(dp(20), dp(8), dp(20), dp(4));
        wrap.addView(pw, lp(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        AlertDialog dialog = dialogBuilder()
                .setTitle("Восстановить копию?")
                .setMessage(name)
                .setView(wrap)
                .setPositiveButton("Восстановить", null)
                .setNegativeButton("Отмена", null)
                .create();
        dialog.setOnShowListener(d -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String pass = pw.getText().toString();
            if (pass.isEmpty()) {
                toast("Введите пароль копии");
                return;
            }
            try {
                VaultManager.VaultData data = VaultManager.decrypt(vault.readBackup(name), pass);
                entries = data.entries;
                journal = data.journal;
                vault.meta = data.meta == null ? new org.json.JSONObject() : data.meta;
                log("backup_restore", name);
                if (persist()) {
                    dialog.dismiss();
                    renderMain();
                    toast("Восстановлено из резервной копии");
                }
            } catch (VaultManager.WrongPasswordException ex) {
                toast("Неверный пароль резервной копии");
            } catch (Exception ex) {
                toast("Ошибка восстановления: " + ex.getMessage());
            }
        }));
        showDialog(dialog);
    }

    // ---------- master password ----------

    private void openChangeMaster() {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(20), dp(4), dp(20), dp(4));
        final EditText current = labeledField(form, "Текущий мастер-пароль", "Текущий пароль",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        final EditText fresh = labeledField(form, "Новый мастер-пароль", "Минимум 6 символов",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        final EditText repeat = labeledField(form, "Повторите новый пароль", "Повторите пароль",
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        AlertDialog dialog = dialogBuilder()
                .setTitle("Смена мастер-пароля")
                .setView(form)
                .setPositiveButton("Сменить", null)
                .setNegativeButton("Отмена", null)
                .create();
        currentDialog = dialog;
        dialog.setOnShowListener(d -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String cur = current.getText().toString();
            String n1 = fresh.getText().toString();
            String n2 = repeat.getText().toString();
            if (masterPassword == null || !cur.equals(masterPassword)) {
                toast("Неверный текущий мастер-пароль");
                return;
            }
            if (n1.length() < 6) {
                toast("Новый пароль должен быть не короче 6 символов");
                return;
            }
            if (!n1.equals(n2)) {
                toast("Новые пароли не совпадают");
                return;
            }
            String old = masterPassword;
            masterPassword = n1;
            log("master_changed", "");
            if (persist()) {
                toast("Мастер-пароль изменён");
                dialog.dismiss();
            } else {
                masterPassword = old;
                if (journal != null && !journal.isEmpty()) journal.remove(journal.size() - 1);
            }
        }));
        showDialog(dialog);
    }

    // ---------- export / import ----------

    private void launchExportVault() {
        try {
            log("export", "Экспорт хранилища");
            persist();
            pendingExportBytes = VaultManager.encrypt(masterPassword, entries, journal);
        } catch (Exception ex) {
            toast("Ошибка экспорта: " + ex.getMessage());
            return;
        }
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("application/octet-stream");
        String name = "MultiPass-" + new SimpleDateFormat("yyyyMMdd-HHmm", Locale.US).format(new Date()) + ".mpvault";
        intent.putExtra(Intent.EXTRA_TITLE, name);
        externalPickerActive = true;
        startActivityForResult(intent, REQ_EXPORT_VAULT);
    }

    private void launchImportVault() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        externalPickerActive = true;
        startActivityForResult(intent, REQ_IMPORT_VAULT);
    }

    private void launchImportCsv() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType("*/*");
        intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{
                "text/csv", "text/comma-separated-values", "application/csv", "text/plain", "application/vnd.ms-excel"
        });
        externalPickerActive = true;
        startActivityForResult(intent, REQ_IMPORT_CSV);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        externalPickerActive = false;
        if (requestCode == REQ_EXPORT_VAULT) {
            byte[] bytes = pendingExportBytes;
            pendingExportBytes = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null && bytes != null) {
                try {
                    writeUriBytes(data.getData(), bytes);
                    toast("Хранилище экспортировано");
                } catch (Exception ex) {
                    toast("Ошибка записи: " + ex.getMessage());
                }
            }
            return;
        }
        if (requestCode == REQ_SAVE_ATTACHMENT) {
            byte[] bytes = pendingAttachmentBytes;
            pendingAttachmentBytes = null;
            pendingAttachmentName = null;
            pendingAttachmentMime = null;
            VaultManager.Entry entry = pendingAttachmentEntry;
            pendingAttachmentEntry = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null && bytes != null) {
                try {
                    writeUriBytes(data.getData(), bytes);
                    toast("Файл сохранён");
                } catch (Exception ex) {
                    toast("Ошибка записи: " + ex.getMessage());
                }
            }
            if (entry != null && unlocked) openAttachmentsDialog(entry);
            return;
        }
        if (requestCode == REQ_ADD_ATTACHMENT) {
            VaultManager.Entry entry = pendingAttachmentEntry;
            pendingAttachmentEntry = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null && entry != null && unlocked) {
                try {
                    byte[] bytes = readUriBytes(data.getData());
                    long total = 0;
                    for (VaultManager.Attachment a : entry.attachments) total += a.data.length;
                    if (bytes.length > VaultManager.MAX_ATTACHMENT_BYTES) {
                        toast("Файл больше 10 МБ");
                    } else if (entry.attachments.size() >= VaultManager.MAX_ATTACHMENTS) {
                        toast("Слишком много вложений");
                    } else if (total + bytes.length > VaultManager.MAX_ATTACHMENTS_TOTAL) {
                        toast("Суммарный размер вложений больше 25 МБ");
                    } else {
                        VaultManager.Attachment a = new VaultManager.Attachment();
                        a.name = displayName(data.getData());
                        String mime = getContentResolver().getType(data.getData());
                        a.mime = mime == null || mime.isEmpty() ? "application/octet-stream" : mime;
                        a.data = bytes;
                        entry.attachments.add(a);
                        entry.updatedAt = System.currentTimeMillis();
                        log("attachment_add", a.name);
                        persist();
                        toast("Вложение добавлено");
                    }
                } catch (Exception ex) {
                    toast("Ошибка чтения файла: " + ex.getMessage());
                }
            }
            if (entry != null && unlocked) openAttachmentsDialog(entry);
            return;
        }
        if (resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        if (requestCode == REQ_IMPORT_VAULT) {
            try {
                byte[] bytes = readUriBytes(uri);
                promptImportVaultPassword(bytes);
            } catch (Exception ex) {
                toast("Ошибка чтения: " + ex.getMessage());
            }
        } else if (requestCode == REQ_IMPORT_CSV) {
            try {
                byte[] bytes = readUriBytes(uri);
                importCsvBytes(bytes);
            } catch (Exception ex) {
                toast("Ошибка импорта: " + ex.getMessage());
            }
        }
    }

    private void promptImportVaultPassword(final byte[] bytes) {
        final EditText pw = input("Мастер-пароль импортируемого файла", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        LinearLayout wrap = new LinearLayout(this);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setPadding(dp(20), dp(8), dp(20), dp(4));
        wrap.addView(pw, lp(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        AlertDialog dialog = dialogBuilder()
                .setTitle("Импорт .mpvault")
                .setView(wrap)
                .setPositiveButton("Импортировать", null)
                .setNegativeButton("Отмена", null)
                .create();
        dialog.setOnShowListener(d -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String pass = pw.getText().toString();
            if (pass.isEmpty()) {
                toast("Введите пароль файла");
                return;
            }
            try {
                VaultManager.VaultData data = VaultManager.decrypt(bytes, pass);
                int added = mergeImported(data);
                log("import", "Импортировано записей: " + added);
                if (persist()) {
                    renderListItems();
                    toast("Импортировано записей: " + added);
                    dialog.dismiss();
                }
            } catch (VaultManager.WrongPasswordException ex) {
                toast("Неверный пароль файла");
            } catch (Exception ex) {
                toast("Не удалось импортировать: " + ex.getMessage());
            }
        }));
        showDialog(dialog);
    }

    private int mergeImported(VaultManager.VaultData data) {
        Set<String> existing = new HashSet<>();
        for (VaultManager.Entry e : entries) {
            existing.add((e.service + "|" + e.login + "|" + e.password).toLowerCase(Locale.ROOT));
        }
        int added = 0;
        long now = System.currentTimeMillis();
        for (VaultManager.Entry e : data.entries) {
            if (e == null) continue;
            if (e.service.trim().isEmpty()) e.service = "Импорт";
            if (e.kind == null || e.kind.isEmpty()) e.kind = "password";
            if (e.createdAt == 0L) e.createdAt = now;
            if (e.updatedAt == 0L) e.updatedAt = now;
            if (e.remindDays < 0) e.remindDays = 90;
            String key = (e.service + "|" + e.login + "|" + e.password).toLowerCase(Locale.ROOT);
            if (existing.contains(key)) continue;
            existing.add(key);
            entries.add(e);
            added++;
        }
        return added;
    }

    private void importCsvBytes(byte[] bytes) {
        String text = new String(bytes, StandardCharsets.UTF_8);
        if (text.startsWith("\uFEFF")) text = text.substring(1);
        String[] lines = text.split("\\r?\\n");
        if (lines.length == 0) {
            toast("Файл пуст");
            return;
        }
        List<String> first = parseCsvLine(lines[0]);
        int colService = -1, colLogin = -1, colPassword = -1, colUrl = -1, colCategory = -1, colNotes = -1, colTotp = -1;
        boolean header = false;
        for (int i = 0; i < first.size(); i++) {
            String h = first.get(i).trim().toLowerCase(Locale.ROOT);
            if (h.equals("service") || h.equals("сервис") || h.equals("name") || h.equals("название")
                    || h.equals("password") || h.equals("пароль") || h.equals("login") || h.equals("логин")) {
                header = true;
                break;
            }
        }
        int startRow = 0;
        if (header) {
            startRow = 1;
            for (int i = 0; i < first.size(); i++) {
                String h = first.get(i).trim().toLowerCase(Locale.ROOT);
                if (h.equals("service") || h.equals("сервис") || h.equals("name") || h.equals("название")) colService = i;
                else if (h.equals("login") || h.equals("логин") || h.equals("username") || h.equals("email")) colLogin = i;
                else if (h.equals("password") || h.equals("пароль")) colPassword = i;
                else if (h.equals("url") || h.equals("сайт") || h.equals("ссылка")) colUrl = i;
                else if (h.equals("category") || h.equals("категория")) colCategory = i;
                else if (h.equals("notes") || h.equals("заметки") || h.equals("note")) colNotes = i;
                else if (h.equals("totp") || h.equals("totp_secret")) colTotp = i;
            }
        } else {
            colService = 0;
            colLogin = 1;
            colPassword = 2;
            colUrl = 3;
            colNotes = 4;
        }
        int added = 0;
        long now = System.currentTimeMillis();
        for (int r = startRow; r < lines.length; r++) {
            if (lines[r].trim().isEmpty()) continue;
            List<String> cells = parseCsvLine(lines[r]);
            VaultManager.Entry e = new VaultManager.Entry();
            e.service = cell(cells, colService);
            e.login = cell(cells, colLogin);
            e.password = cell(cells, colPassword);
            e.url = cell(cells, colUrl);
            e.category = cell(cells, colCategory);
            e.notes = cell(cells, colNotes);
            e.totp = cell(cells, colTotp);
            if (e.service.isEmpty() && e.password.isEmpty() && e.notes.isEmpty()) continue;
            if (e.service.isEmpty()) e.service = "Импорт";
            e.kind = "password";
            e.createdAt = now;
            e.updatedAt = now;
            e.passwordUpdatedAt = e.password.isEmpty() ? 0L : now;
            e.remindDays = 90;
            entries.add(0, e);
            added++;
        }
        if (added == 0) {
            toast("В CSV не найдено записей");
            return;
        }
        log("import", "CSV: " + added);
        if (persist()) {
            renderListItems();
            toast("Импортировано из CSV: " + added);
        }
    }

    private static String cell(List<String> cells, int idx) {
        if (idx < 0 || idx >= cells.size()) return "";
        return cells.get(idx).trim();
    }

    private static List<String> parseCsvLine(String line) {
        List<String> out = new ArrayList<>();
        StringBuilder cur = new StringBuilder();
        boolean quoted = false;
        for (int i = 0; i < line.length(); i++) {
            char c = line.charAt(i);
            if (quoted) {
                if (c == '"') {
                    if (i + 1 < line.length() && line.charAt(i + 1) == '"') {
                        cur.append('"');
                        i++;
                    } else {
                        quoted = false;
                    }
                } else {
                    cur.append(c);
                }
            } else if (c == '"') {
                quoted = true;
            } else if (c == ',') {
                out.add(cur.toString());
                cur.setLength(0);
            } else {
                cur.append(c);
            }
        }
        out.add(cur.toString());
        return out;
    }

    private byte[] readUriBytes(Uri uri) throws Exception {
        try (InputStream in = getContentResolver().openInputStream(uri)) {
            if (in == null) throw new Exception("Поток не открыт");
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
            return out.toByteArray();
        }
    }

    private void writeUriBytes(Uri uri, byte[] data) throws Exception {
        try (OutputStream out = getContentResolver().openOutputStream(uri, "w")) {
            if (out == null) throw new Exception("Поток не открыт");
            out.write(data);
            out.flush();
        }
    }

    // ---------- breach check ----------

    private void openBreachCheck() {
        final List<VaultManager.Entry> candidates = new ArrayList<>();
        for (VaultManager.Entry e : entries) {
            if (!e.trash && !"note".equals(e.kind) && e.password != null && !e.password.isEmpty()) {
                candidates.add(e);
            }
        }
        if (candidates.isEmpty()) {
            toast("Нет паролей для проверки");
            return;
        }
        final AlertDialog loading = dialogBuilder()
                .setTitle("Проверка утечек")
                .setMessage("Проверяю пароли через Have I Been Pwned (k-anonymity)…")
                .setCancelable(false)
                .create();
        showDialog(loading);
        final int token = sessionToken;
        new Thread(() -> {
            Map<String, Integer> results = new HashMap<>();
            String error = null;
            try {
                Set<String> checked = new HashSet<>();
                for (VaultManager.Entry e : candidates) {
                    if (!checked.add(e.password)) continue;
                    results.put(e.password, pwnedCount(e.password));
                }
            } catch (Exception ex) {
                error = ex.getMessage() == null ? ex.getClass().getSimpleName() : ex.getMessage();
            }
            final String err = error;
            final Map<String, Integer> res = results;
            runOnUiThread(() -> {
                if (token != sessionToken || !unlocked) return;
                if (currentDialog != null && currentDialog.isShowing()) currentDialog.dismiss();
                currentDialog = null;
                List<String> breached = new ArrayList<>();
                if (err == null) {
                    for (VaultManager.Entry e : candidates) {
                        Integer cnt = res.get(e.password);
                        e.breach = cnt != null && cnt > 0;
                        if (e.breach) breached.add(e.service.trim().isEmpty() ? "Без названия" : e.service);
                    }
                    persist();
                    renderListItems();
                }
                showBreachResult(breached, err, candidates.size());
            });
        }).start();
    }

    private int pwnedCount(String password) throws Exception {
        MessageDigest sha1 = MessageDigest.getInstance("SHA-1");
        byte[] digest = sha1.digest(password.getBytes(StandardCharsets.UTF_8));
        StringBuilder hex = new StringBuilder();
        for (byte b : digest) hex.append(String.format(Locale.ROOT, "%02X", b & 0xFF));
        String prefix = hex.substring(0, 5);
        String suffix = hex.substring(5);
        HttpURLConnection conn = null;
        try {
            URL url = new URL("https://api.pwnedpasswords.com/range/" + prefix);
            conn = (HttpURLConnection) url.openConnection();
            conn.setConnectTimeout(10000);
            conn.setReadTimeout(15000);
            conn.setRequestProperty("User-Agent", "MultiPass-Android/2.0");
            conn.setRequestProperty("Add-Padding", "true");
            int code = conn.getResponseCode();
            if (code != 200) throw new Exception("HTTP " + code);
            try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = br.readLine()) != null) {
                    int idx = line.indexOf(':');
                    if (idx > 0 && line.substring(0, idx).equalsIgnoreCase(suffix)) {
                        try {
                            return Integer.parseInt(line.substring(idx + 1).trim());
                        } catch (NumberFormatException ex) {
                            return 1;
                        }
                    }
                }
            }
            return 0;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private void showBreachResult(List<String> breached, String error, int checkedCount) {
        String message;
        if (error != null) {
            message = "Не удалось проверить утечки: " + error + "\nПроверено паролей: " + checkedCount;
        } else if (breached.isEmpty()) {
            message = "Утечек не найдено. Проверено паролей: " + checkedCount;
        } else {
            message = "Найдены в утечках:\n" + summarize(breached)
                    + "\n\nПроверено паролей: " + checkedCount
                    + ".\nОтправлялись только первые 5 символов SHA-1 (k-anonymity).";
        }
        AlertDialog dialog = dialogBuilder()
                .setTitle("Проверка утечек")
                .setMessage(message)
                .setPositiveButton("OK", null)
                .create();
        showDialog(dialog);
    }
}
