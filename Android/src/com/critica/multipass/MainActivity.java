package com.critica.multipass;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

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
import java.util.Arrays;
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
    private static final int BG = 0xFF070B18;
    private static final int CARD = 0xFF111A33;
    private static final int CARD2 = 0xFF1B294A;
    private static final int FIELD = 0xFF10192F;
    private static final int TEXT = 0xFFEAF0FF;
    private static final int MUTED = 0xFF8A9BC2;
    private static final int ACCENT = 0xFF6EA8FF;
    private static final int ON_ACCENT = 0xFF071021;
    private static final int DANGER = 0xFFFF6B7A;

    private static final int REQ_EXPORT_VAULT = 1001;
    private static final int REQ_IMPORT_VAULT = 1002;
    private static final int REQ_IMPORT_CSV = 1003;

    private VaultManager vault;
    private ArrayList<VaultManager.Entry> entries;
    private String masterPassword;
    private boolean unlocked;
    private boolean lockOnResume;
    private boolean externalPickerActive;
    private String query = "";
    private LinearLayout listContainer;
    private TextView countView;
    private EditText searchField;
    private AlertDialog currentDialog;
    private SharedPreferences prefs;
    private byte[] pendingExportBytes;
    private int sessionToken = 0;
    private final SecureRandom rng = new SecureRandom();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE,
                WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        prefs = getSharedPreferences("multipass", MODE_PRIVATE);
        vault = new VaultManager(getFilesDir());
        renderAuth();
    }

    @Override
    protected void onResume() {
        super.onResume();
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
        query = "";
        pendingExportBytes = null;
    }

    // ---------- small UI helpers ----------

    private int dp(float value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private GradientDrawable rounded(int color, float radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(radiusDp));
        return d;
    }

    private TextView textView(String text, float sp, int color, boolean bold) {
        TextView v = new TextView(this);
        v.setText(text);
        v.setTextSize(sp);
        v.setTextColor(color);
        if (bold) {
            v.setTypeface(Typeface.DEFAULT_BOLD);
        }
        return v;
    }

    private EditText input(String hint, int inputType) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setHintTextColor(MUTED);
        e.setTextColor(TEXT);
        e.setTextSize(15);
        e.setBackground(rounded(FIELD, 12));
        e.setPadding(dp(14), dp(12), dp(14), dp(12));
        e.setInputType(inputType);
        e.setSingleLine(true);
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
        root.setBackgroundColor(BG);
        root.setPadding(dp(20), dp(28), dp(20), dp(24));
        return root;
    }

    private void setScreenInScroll(View content) {
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(BG);
        scroll.setFillViewport(true);
        scroll.addView(content, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        setContentView(scroll);
    }

    private void toast(String message) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show();
    }

    private void copyText(String text, String message) {
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null) {
            cm.setPrimaryClip(ClipData.newPlainText("MultiPass", text));
            toast(message);
        }
    }

    private String summarize(List<String> names) {
        if (names.isEmpty()) {
            return "—";
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < Math.min(names.size(), 8); i++) {
            if (i > 0) sb.append(", ");
            sb.append(names.get(i));
        }
        if (names.size() > 8) {
            sb.append(" и ещё ").append(names.size() - 8);
        }
        return sb.toString();
    }

    private int trashCount() {
        int n = 0;
        if (entries != null) {
            for (VaultManager.Entry e : entries) {
                if (e.trash) n++;
            }
        }
        return n;
    }

    // ---------- auth ----------

    private void renderAuth() {
        boolean hasVault = vault.exists();
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BG);
        root.setPadding(dp(24), dp(48), dp(24), dp(24));

        TextView brand = textView("MultiPass", 34, TEXT, true);
        brand.setGravity(Gravity.CENTER_HORIZONTAL);
        root.addView(brand);
        TextView by = textView("by Critica", 14, ACCENT, false);
        by.setGravity(Gravity.CENTER_HORIZONTAL);
        root.addView(by, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 30));

        TextView title = textView(hasVault ? "Вход в хранилище" : "Создание хранилища", 21, TEXT, true);
        root.addView(title, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 6));
        TextView subtitle = textView(
                hasVault ? "Введите мастер-пароль, чтобы открыть сохранённые записи."
                        : "Придумайте мастер-пароль (минимум 6 символов). Он не восстанавливается — не забывайте его.",
                14, MUTED, false);
        root.addView(subtitle, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 20));

        if (hasVault) {
            final EditText password = input("Мастер-пароль", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
            root.addView(password, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 14));

            final Button login = button("Войти", ACCENT, ON_ACCENT);
            root.addView(login, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 14));
            login.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    String p = password.getText().toString();
                    if (p.isEmpty()) {
                        toast("Введите мастер-пароль");
                        return;
                    }
                    try {
                        entries = vault.unlock(p);
                        masterPassword = p;
                        unlocked = true;
                        renderMain();
                    } catch (VaultManager.WrongPasswordException ex) {
                        toast("Неверный мастер-пароль");
                        password.setText("");
                    } catch (Exception ex) {
                        toast("Ошибка: " + ex.getMessage());
                    }
                }
            });
        } else {
            final EditText password = input("Мастер-пароль", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
            root.addView(password, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 10));
            final EditText repeat = input("Повторите мастер-пароль", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
            root.addView(repeat, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 14));

            final Button create = button("Создать хранилище", ACCENT, ON_ACCENT);
            root.addView(create, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 18));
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
                    try {
                        vault.create(p1);
                        masterPassword = p1;
                        entries = new ArrayList<>();
                        unlocked = true;
                        renderMain();
                        toast("Хранилище создано");
                    } catch (Exception ex) {
                        toast("Ошибка: " + ex.getMessage());
                    }
                }
            });
        }

        TextView note = textView(
                "Данные хранятся только на этом устройстве в зашифрованном виде (AES-256-GCM, ключ из мастер-пароля через PBKDF2).",
                12, MUTED, false);
        root.addView(note, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 8, 0, 0));

        setScreenInScroll(root);
    }

    // ---------- main list ----------

    private void renderMain() {
        query = "";
        LinearLayout root = screenRoot();

        LinearLayout header = new LinearLayout(this);
        header.setOrientation(LinearLayout.HORIZONTAL);
        header.setGravity(Gravity.CENTER_VERTICAL);
        TextView brand = textView("MultiPass", 25, TEXT, true);
        header.addView(brand, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        Button menu = button("Меню", CARD2, TEXT);
        menu.setTextSize(12);
        menu.setPadding(dp(12), dp(8), dp(12), dp(8));
        header.addView(menu);
        root.addView(header, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 14));
        menu.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openMenu();
            }
        });

        searchField = input("Поиск по сервису, логину, URL, заметкам", InputType.TYPE_CLASS_TEXT);
        searchField.addTextChangedListener(new TextWatcher() {
            @Override
            public void beforeTextChanged(CharSequence s, int start, int count, int after) {
            }

            @Override
            public void onTextChanged(CharSequence s, int start, int before, int count) {
                query = s == null ? "" : s.toString();
                renderListItems();
            }

            @Override
            public void afterTextChanged(Editable s) {
            }
        });
        root.addView(searchField, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 10));

        LinearLayout actions = new LinearLayout(this);
        actions.setOrientation(LinearLayout.HORIZONTAL);
        Button add = button("Добавить запись", ACCENT, ON_ACCENT);
        Button change = button("Сменить пароль", CARD2, TEXT);
        actions.addView(add, weightLp(1f, 0, 5));
        actions.addView(change, weightLp(1f, 5, 0));
        root.addView(actions, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 12));

        add.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openEditor(null);
            }
        });
        change.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openChangeMaster();
            }
        });

        ScrollView listScroll = new ScrollView(this);
        listScroll.setFillViewport(true);
        listContainer = new LinearLayout(this);
        listContainer.setOrientation(LinearLayout.VERTICAL);
        listScroll.addView(listContainer);
        root.addView(listScroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        countView = textView("", 12, MUTED, false);
        countView.setPadding(0, dp(8), 0, 0);
        root.addView(countView);

        setContentView(root);
        renderListItems();
    }

    private void openMenu() {
        int tc = trashCount();
        String[] items = {
                "Сгенерировать пароль",
                "Настройки генератора",
                "Аудит паролей",
                tc > 0 ? "Корзина (" + tc + ")" : "Корзина",
                "Проверка утечек (HIBP)",
                "Экспорт зашифрованного хранилища",
                "Импорт .mpvault",
                "Импорт CSV",
                "Сменить мастер-пароль",
                "Заблокировать"
        };
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Меню")
                .setItems(items, (d, which) -> {
                    switch (which) {
                        case 0:
                            openGeneratedPassword();
                            break;
                        case 1:
                            openGeneratorSettings();
                            break;
                        case 2:
                            openAudit();
                            break;
                        case 3:
                            openTrash();
                            break;
                        case 4:
                            openBreachCheck();
                            break;
                        case 5:
                            launchExportVault();
                            break;
                        case 6:
                            launchImportVault();
                            break;
                        case 7:
                            launchImportCsv();
                            break;
                        case 8:
                            openChangeMaster();
                            break;
                        case 9:
                            clearUnlockedState();
                            lockOnResume = false;
                            renderAuth();
                            break;
                    }
                })
                .setNegativeButton("Закрыть", null)
                .create();
        currentDialog = dialog;
        dialog.show();
    }

    private boolean matchesQuery(VaultManager.Entry e, String q) {
        if (q.isEmpty()) {
            return true;
        }
        String hay = (e.service + " " + e.login + " " + e.url + " " + e.category + " " + e.notes + " " + e.totp)
                .toLowerCase(Locale.ROOT);
        return hay.contains(q);
    }

    private void renderListItems() {
        if (listContainer == null || entries == null) {
            return;
        }
        listContainer.removeAllViews();
        String q = query.trim().toLowerCase(Locale.ROOT);
        int activeCount = 0;
        final List<VaultManager.Entry> shown = new ArrayList<>();
        for (final VaultManager.Entry e : entries) {
            if (e.trash) continue;
            activeCount++;
            if (matchesQuery(e, q)) {
                shown.add(e);
            }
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

        for (final VaultManager.Entry e : shown) {
            listContainer.addView(buildEntryCard(e), lpMargins(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 10));
        }

        if (shown.isEmpty()) {
            TextView empty = textView(activeCount == 0
                    ? "Пока нет записей. Нажмите «Добавить запись»."
                    : "Ничего не найдено.", 14, MUTED, false);
            empty.setGravity(Gravity.CENTER);
            empty.setPadding(dp(12), dp(30), dp(12), dp(30));
            listContainer.addView(empty, lp(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        }

        if (countView != null) {
            String text = "Записей: " + activeCount;
            if (!q.isEmpty()) {
                text += " · найдено: " + shown.size();
            }
            if (trashCount() > 0) {
                text += " · корзина: " + trashCount();
            }
            countView.setText(text);
        }
    }

    private String reminderText(VaultManager.Entry e) {
        if ("note".equals(e.kind) || e.remindDays <= 0 || e.passwordUpdatedAt <= 0) {
            return null;
        }
        long age = System.currentTimeMillis() - e.passwordUpdatedAt;
        long limit = e.remindDays * 86400000L;
        if (age > limit) {
            long days = Math.max(1, age / 86400000L);
            return "Пора обновить пароль: прошло " + days + " дн.";
        }
        return null;
    }

    private View buildEntryCard(final VaultManager.Entry e) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setBackground(rounded(CARD, 18));
        card.setPadding(dp(14), dp(12), dp(14), dp(10));

        if (e.pinned || e.favorite || "note".equals(e.kind)) {
            StringBuilder tags = new StringBuilder();
            if (e.pinned) tags.append("Закреплено  ");
            if (e.favorite) tags.append("★ Избранное  ");
            if ("note".equals(e.kind)) tags.append("Защищённая заметка");
            TextView tag = textView(tags.toString().trim(), 11, ACCENT, false);
            card.addView(tag);
        }

        String name = e.service.trim().isEmpty() ? "Без названия" : e.service;
        TextView service = textView(name, 17, TEXT, true);
        card.addView(service);

        if ("note".equals(e.kind)) {
            if (!e.notes.trim().isEmpty()) {
                String preview = e.notes.length() > 160 ? e.notes.substring(0, 160) + "…" : e.notes;
                TextView noteView = textView(preview, 13, TEXT, false);
                noteView.setPadding(0, dp(4), 0, 0);
                noteView.setMaxLines(4);
                card.addView(noteView);
            }
        } else {
            if (!e.login.trim().isEmpty()) {
                TextView login = textView("Логин: " + e.login, 13, MUTED, false);
                login.setPadding(0, dp(3), 0, 0);
                card.addView(login);
            }
            if (!e.url.trim().isEmpty()) {
                TextView url = textView(e.url, 12, ACCENT, false);
                url.setPadding(0, dp(3), 0, 0);
                url.setSingleLine(true);
                card.addView(url);
            }
            if (!e.category.trim().isEmpty()) {
                TextView cat = textView("Категория: " + e.category, 12, MUTED, false);
                cat.setPadding(0, dp(3), 0, 0);
                card.addView(cat);
            }
            String reminder = reminderText(e);
            if (reminder != null) {
                TextView rem = textView(reminder, 12, DANGER, true);
                rem.setPadding(0, dp(4), 0, 0);
                card.addView(rem);
            }
        }

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setPadding(0, dp(8), 0, 0);

        Button edit = smallButton("Изменить", CARD2, TEXT);
        Button copy = smallButton("note".equals(e.kind) ? "Копировать" : "Копировать", CARD2, TEXT);
        Button delete = smallButton("Удалить", 0xFF3A1620, DANGER);
        row.addView(edit, weightLp(1f, 0, 4));
        row.addView(copy, weightLp(1f, 4, 4));
        row.addView(delete, weightLp(1f, 4, 0));
        card.addView(row);

        edit.setOnClickListener(v -> openEditor(e));
        copy.setOnClickListener(v -> {
            if ("note".equals(e.kind)) {
                if (e.notes == null || e.notes.isEmpty()) {
                    toast("Заметка пуста");
                } else {
                    copyText(e.notes, "Текст заметки скопирован");
                }
            } else {
                copyPassword(e);
            }
        });
        delete.setOnClickListener(v -> confirmDelete(e));

        if (!"note".equals(e.kind) && e.totp != null && !e.totp.trim().isEmpty()) {
            Button totpBtn = smallButton("Показать TOTP-код", CARD2, ACCENT);
            card.addView(totpBtn, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 7, 0, 0));
            totpBtn.setOnClickListener(v -> showTotp(e));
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
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Переместить в корзину?")
                .setMessage("Запись «" + (e.service.trim().isEmpty() ? "Без названия" : e.service) + "» можно будет восстановить из корзины.")
                .setPositiveButton("В корзину", (d, which) -> {
                    e.trash = true;
                    e.updatedAt = System.currentTimeMillis();
                    if (!persist()) {
                        e.trash = false;
                    } else {
                        renderListItems();
                        toast("Запись перемещена в корзину");
                    }
                })
                .setNegativeButton("Отмена", null)
                .create();
        currentDialog = dialog;
        dialog.show();
    }

    private boolean persist() {
        if (masterPassword == null || entries == null) {
            return false;
        }
        try {
            vault.save(masterPassword, entries);
            return true;
        } catch (Exception ex) {
            toast("Не удалось сохранить: " + ex.getMessage());
            return false;
        }
    }

    // ---------- entry editor ----------

    private EditText labeledField(LinearLayout parent, String label, String hint, int inputType) {
        TextView l = textView(label, 12, MUTED, false);
        l.setPadding(0, dp(8), 0, dp(4));
        parent.addView(l);
        EditText f = input(hint, inputType);
        parent.addView(f, lp(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return f;
    }

    private int parseRemindDays(String s) {
        try {
            int v = Integer.parseInt(s.trim());
            if (v < 0) return 0;
            return Math.min(v, 3650);
        } catch (Exception ex) {
            return 90;
        }
    }

    private void openEditor(final VaultManager.Entry existing) {
        final boolean isNew = existing == null;
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(20), dp(4), dp(20), dp(4));

        final EditText service = labeledField(form, "Сервис *", "Например, Gmail", InputType.TYPE_CLASS_TEXT);
        final CheckBox noteBox = check("Защищённая заметка (без пароля)", !isNew && "note".equals(existing.kind));
        form.addView(noteBox, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 6, 0, 2));

        final EditText login = labeledField(form, "Логин", "Email или имя пользователя", InputType.TYPE_CLASS_TEXT);
        final EditText password = labeledField(form, "Пароль *", "Пароль", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);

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

        final EditText url = labeledField(form, "URL", "https://example.com", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        final EditText category = labeledField(form, "Категория", "Например, Работа", InputType.TYPE_CLASS_TEXT);
        final EditText totp = labeledField(form, "Секрет TOTP (Base32)", "Например, JBSWY3DPEHPK3PXP", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        final EditText remind = labeledField(form, "Напоминать о смене пароля через (дней, 0 — не напоминать)", "90", InputType.TYPE_CLASS_NUMBER);
        final EditText notes = labeledField(form, "Заметки", "Дополнительная информация", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        notes.setSingleLine(false);
        notes.setMinLines(2);
        notes.setGravity(Gravity.TOP | Gravity.START);

        final CheckBox favorite = check("★ Избранное", !isNew && existing.favorite);
        final CheckBox pinned = check("Закрепить вверху списка", !isNew && existing.pinned);
        form.addView(favorite, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 4, 0, 0));
        form.addView(pinned, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 2));

        if (!isNew) {
            service.setText(existing.service);
            login.setText(existing.login);
            password.setText(existing.password);
            url.setText(existing.url);
            category.setText(existing.category);
            totp.setText(existing.totp);
            remind.setText(String.valueOf(existing.remindDays));
            notes.setText(existing.notes);
        } else {
            remind.setText("90");
        }

        ScrollView scroll = new ScrollView(this);
        scroll.addView(form, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        int maxHeight = (int) (getResources().getDisplayMetrics().heightPixels * 0.62);
        scroll.setLayoutParams(new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, maxHeight));

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle(isNew ? "Новая запись" : "Редактировать запись")
                .setView(scroll)
                .setPositiveButton("Сохранить", null)
                .setNegativeButton("Отмена", null)
                .create();
        currentDialog = dialog;
        dialog.setOnShowListener(d -> {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setTextColor(ACCENT);
            dialog.getButton(AlertDialog.BUTTON_NEGATIVE).setTextColor(MUTED);
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                String svc = service.getText().toString().trim();
                String pwd = password.getText().toString();
                boolean isNote = noteBox.isChecked();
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
                String oldPassword = isNew ? null : existing.password;
                target.service = svc;
                target.login = login.getText().toString().trim();
                target.password = pwd;
                target.url = url.getText().toString().trim();
                target.category = category.getText().toString().trim();
                target.notes = notes.getText().toString();
                target.totp = totp.getText().toString().trim().replace(" ", "").toUpperCase(Locale.ROOT);
                target.kind = isNote ? "note" : "password";
                target.favorite = favorite.isChecked();
                target.pinned = pinned.isChecked();
                target.remindDays = parseRemindDays(remind.getText().toString());
                target.updatedAt = now;
                if (isNew) {
                    target.createdAt = now;
                    target.passwordUpdatedAt = (!isNote && !pwd.isEmpty()) ? now : 0L;
                    entries.add(0, target);
                } else {
                    if (!isNote && !pwd.isEmpty() && !pwd.equals(oldPassword)) {
                        target.passwordUpdatedAt = now;
                    }
                    if (isNote || pwd.isEmpty()) {
                        target.passwordUpdatedAt = 0L;
                    }
                    if (target.createdAt == 0L) {
                        target.createdAt = now;
                    }
                }
                if (persist()) {
                    renderListItems();
                    dialog.dismiss();
                }
            });
        });
        dialog.show();
    }

    // ---------- generator ----------

    private void openGeneratorSettings() {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(20), dp(4), dp(20), dp(4));

        final EditText length = labeledField(form, "Длина пароля (4–128)", "18", InputType.TYPE_CLASS_NUMBER);
        length.setText(String.valueOf(prefs.getInt("gen_len", 18)));
        final CheckBox lower = check("Строчные буквы (a–z)", prefs.getBoolean("gen_lower", true));
        final CheckBox upper = check("Заглавные буквы (A–Z)", prefs.getBoolean("gen_upper", true));
        final CheckBox digits = check("Цифры (0–9)", prefs.getBoolean("gen_digits", true));
        final CheckBox symbols = check("Символы (!@#$%^&*-_=+)", prefs.getBoolean("gen_symbols", true));
        final CheckBox similar = check("Исключать похожие (0, O, 1, l, I)", prefs.getBoolean("gen_similar", false));
        form.addView(lower, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 4, 0, 0));
        form.addView(upper, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));
        form.addView(digits, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));
        form.addView(symbols, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));
        form.addView(similar, lpMargins(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 0));

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Настройки генератора")
                .setView(form)
                .setPositiveButton("Сохранить", null)
                .setNegativeButton("Отмена", null)
                .create();
        currentDialog = dialog;
        dialog.setOnShowListener(d -> {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setTextColor(ACCENT);
            dialog.getButton(AlertDialog.BUTTON_NEGATIVE).setTextColor(MUTED);
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                int len;
                try {
                    len = Integer.parseInt(length.getText().toString().trim());
                } catch (Exception ex) {
                    toast("Некорректная длина");
                    return;
                }
                if (len < 4 || len > 128) {
                    toast("Длина должна быть от 4 до 128");
                    return;
                }
                if (!lower.isChecked() && !upper.isChecked() && !digits.isChecked() && !symbols.isChecked()) {
                    toast("Выберите хотя бы один набор символов");
                    return;
                }
                prefs.edit()
                        .putInt("gen_len", len)
                        .putBoolean("gen_lower", lower.isChecked())
                        .putBoolean("gen_upper", upper.isChecked())
                        .putBoolean("gen_digits", digits.isChecked())
                        .putBoolean("gen_symbols", symbols.isChecked())
                        .putBoolean("gen_similar", similar.isChecked())
                        .apply();
                toast("Настройки генератора сохранены");
                dialog.dismiss();
            });
        });
        dialog.show();
    }

    private String generatePasswordFromSettings() {
        int len = prefs.getInt("gen_len", 18);
        if (len < 4) len = 4;
        if (len > 128) len = 128;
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
        while (sb.length() < len) {
            sb.append(all.charAt(rng.nextInt(all.length())));
        }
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
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Сгенерированный пароль")
                .setMessage(pw)
                .setPositiveButton("Копировать", (d, which) -> copyText(pw, "Пароль скопирован"))
                .setNegativeButton("Закрыть", null)
                .create();
        currentDialog = dialog;
        dialog.show();
        if (dialog.findViewById(android.R.id.message) instanceof TextView) {
            ((TextView) dialog.findViewById(android.R.id.message)).setTextIsSelectable(true);
        }
    }

    // ---------- TOTP ----------

    private static byte[] base32Decode(String secret) {
        if (secret == null) return null;
        String s = secret.trim().replace(" ", "").replace("=", "").toUpperCase(Locale.ROOT);
        final String alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        int buffer = 0;
        int bits = 0;
        for (int i = 0; i < s.length(); i++) {
            int v = alphabet.indexOf(s.charAt(i));
            if (v < 0) {
                return null;
            }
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

    private static String totpCode(String secret, long timeMillis) {
        byte[] key = base32Decode(secret);
        if (key == null) {
            return null;
        }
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

    private void showTotp(VaultManager.Entry e) {
        final String code = totpCode(e.totp, System.currentTimeMillis());
        if (code == null) {
            toast("Некорректный секрет TOTP");
            return;
        }
        long remaining = 30L - ((System.currentTimeMillis() / 1000L) % 30L);
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("TOTP: " + (e.service.trim().isEmpty() ? "Без названия" : e.service))
                .setMessage("Код: " + code + "\nДействует ещё " + remaining + " с")
                .setPositiveButton("Копировать", (d, which) -> copyText(code, "TOTP-код скопирован"))
                .setNegativeButton("Закрыть", null)
                .create();
        currentDialog = dialog;
        dialog.show();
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
        int weak = 0;
        int old = 0;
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
        }
        List<String> reusedNames = new ArrayList<>();
        for (VaultManager.Entry e : active) {
            String pw = e.password == null ? "" : e.password;
            if (!pw.isEmpty() && counts.containsKey(pw) && counts.get(pw) > 1) {
                reusedNames.add(e.service);
            }
        }
        StringBuilder msg = new StringBuilder();
        msg.append("Активных записей с паролями: ").append(active.size()).append("\n\n");
        msg.append("Слабые пароли (короче 10 символов или менее 3 типов): ").append(weak).append("\n");
        msg.append(summarize(weakNames)).append("\n\n");
        msg.append("Повторяющиеся пароли: ").append(reusedNames.size()).append("\n");
        msg.append(summarize(reusedNames)).append("\n\n");
        msg.append("Пора обновить пароль: ").append(old).append("\n");
        msg.append(summarize(oldNames));
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Аудит паролей")
                .setMessage(msg.toString())
                .setPositiveButton("OK", null)
                .create();
        currentDialog = dialog;
        dialog.show();
    }

    // ---------- trash ----------

    private void openTrash() {
        final List<VaultManager.Entry> trashed = new ArrayList<>();
        for (VaultManager.Entry e : entries) {
            if (e.trash) trashed.add(e);
        }
        if (trashed.isEmpty()) {
            toast("Корзина пуста");
            return;
        }
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setPadding(dp(20), dp(8), dp(20), dp(8));
        for (final VaultManager.Entry e : trashed) {
            LinearLayout card = new LinearLayout(this);
            card.setOrientation(LinearLayout.VERTICAL);
            card.setBackground(rounded(CARD, 14));
            card.setPadding(dp(12), dp(10), dp(12), dp(8));
            String name = e.service.trim().isEmpty() ? "Без названия" : e.service;
            card.addView(textView(name, 15, TEXT, true));
            if (!e.login.trim().isEmpty()) {
                card.addView(textView(e.login, 12, MUTED, false));
            }
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setPadding(0, dp(6), 0, 0);
            Button restore = smallButton("Восстановить", CARD2, ACCENT);
            Button forever = smallButton("Удалить навсегда", 0xFF3A1620, DANGER);
            row.addView(restore, weightLp(1f, 0, 4));
            row.addView(forever, weightLp(1f, 4, 0));
            card.addView(row);
            list.addView(card, lpMargins(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, 0, 0, 0, 8));

            restore.setOnClickListener(v -> {
                e.trash = false;
                e.updatedAt = System.currentTimeMillis();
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
                persist();
                renderListItems();
                if (currentDialog != null) currentDialog.dismiss();
                toast("Удалено навсегда");
                if (trashCount() > 0) openTrash();
            });
        }
        ScrollView scroll = new ScrollView(this);
        scroll.addView(list);
        int maxHeight = (int) (getResources().getDisplayMetrics().heightPixels * 0.6);
        scroll.setLayoutParams(new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, maxHeight));
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Корзина (" + trashed.size() + ")")
                .setView(scroll)
                .setPositiveButton("Очистить корзину", (d, which) -> {
                    for (int i = entries.size() - 1; i >= 0; i--) {
                        if (entries.get(i).trash) entries.remove(i);
                    }
                    persist();
                    renderListItems();
                    toast("Корзина очищена");
                })
                .setNegativeButton("Закрыть", null)
                .create();
        currentDialog = dialog;
        dialog.show();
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

        ScrollView scroll = new ScrollView(this);
        scroll.addView(form, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        int maxHeight = (int) (getResources().getDisplayMetrics().heightPixels * 0.5);
        scroll.setLayoutParams(new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, maxHeight));

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Смена мастер-пароля")
                .setView(scroll)
                .setPositiveButton("Сменить", null)
                .setNegativeButton("Отмена", null)
                .create();
        currentDialog = dialog;
        dialog.setOnShowListener(d -> {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setTextColor(ACCENT);
            dialog.getButton(AlertDialog.BUTTON_NEGATIVE).setTextColor(MUTED);
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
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
                try {
                    vault.save(n1, entries);
                    masterPassword = n1;
                    toast("Мастер-пароль изменён");
                    dialog.dismiss();
                } catch (Exception ex) {
                    toast("Ошибка: " + ex.getMessage());
                }
            });
        });
        dialog.show();
    }

    // ---------- export / import ----------

    private void launchExportVault() {
        try {
            pendingExportBytes = VaultManager.encrypt(masterPassword, entries);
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
            if (resultCode != RESULT_OK || data == null || data.getData() == null || bytes == null) {
                return;
            }
            try {
                writeUriBytes(data.getData(), bytes);
                toast("Хранилище экспортировано");
            } catch (Exception ex) {
                toast("Ошибка записи: " + ex.getMessage());
            }
            return;
        }
        if (resultCode != RESULT_OK || data == null || data.getData() == null) {
            return;
        }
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
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Импорт .mpvault")
                .setView(wrap)
                .setPositiveButton("Импортировать", (d, which) -> {
                    String pass = pw.getText().toString();
                    if (pass.isEmpty()) {
                        toast("Введите пароль файла");
                        return;
                    }
                    try {
                        ArrayList<VaultManager.Entry> imported = VaultManager.decrypt(bytes, pass);
                        int added = mergeImported(imported);
                        if (persist()) {
                            renderListItems();
                            toast("Импортировано записей: " + added);
                        }
                    } catch (VaultManager.WrongPasswordException ex) {
                        toast("Неверный пароль файла");
                    } catch (Exception ex) {
                        toast("Не удалось импортировать: " + ex.getMessage());
                    }
                })
                .setNegativeButton("Отмена", null)
                .create();
        currentDialog = dialog;
        dialog.show();
    }

    private int mergeImported(List<VaultManager.Entry> imported) {
        int added = 0;
        long now = System.currentTimeMillis();
        for (VaultManager.Entry e : imported) {
            if (e == null) continue;
            if (e.service.trim().isEmpty()) e.service = "Импорт";
            if (e.kind == null || e.kind.isEmpty()) e.kind = "password";
            if (e.createdAt == 0L) e.createdAt = now;
            if (e.updatedAt == 0L) e.updatedAt = now;
            if (e.remindDays < 0) e.remindDays = 90;
            entries.add(e);
            added++;
        }
        return added;
    }

    private void importCsvBytes(byte[] bytes) {
        String text = new String(bytes, StandardCharsets.UTF_8);
        if (text.startsWith("\uFEFF")) {
            text = text.substring(1);
        }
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
            } else {
                if (c == '"') {
                    quoted = true;
                } else if (c == ',') {
                    out.add(cur.toString());
                    cur.setLength(0);
                } else {
                    cur.append(c);
                }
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
            while ((n = in.read(buf)) != -1) {
                out.write(buf, 0, n);
            }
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
        final AlertDialog loading = new AlertDialog.Builder(this)
                .setTitle("Проверка утечек")
                .setMessage("Проверяю пароли через Have I Been Pwned (k-anonymity)…")
                .setCancelable(false)
                .create();
        currentDialog = loading;
        loading.show();
        final int token = sessionToken;
        new Thread(() -> {
            List<String> breached = new ArrayList<>();
            String error = null;
            try {
                Set<String> checked = new HashSet<>();
                for (VaultManager.Entry e : candidates) {
                    if (!checked.add(e.password)) continue;
                    int count = pwnedCount(e.password);
                    if (count > 0) {
                        for (VaultManager.Entry x : candidates) {
                            if (e.password.equals(x.password)) {
                                breached.add(x.service.trim().isEmpty() ? "Без названия" : x.service);
                            }
                        }
                    }
                }
            } catch (Exception ex) {
                error = ex.getMessage() == null ? ex.getClass().getSimpleName() : ex.getMessage();
            }
            final String err = error;
            final List<String> result = breached;
            runOnUiThread(() -> {
                if (token != sessionToken || !unlocked) {
                    return;
                }
                if (currentDialog != null && currentDialog.isShowing()) currentDialog.dismiss();
                currentDialog = null;
                showBreachResult(result, err, candidates.size());
            });
        }).start();
    }

    private int pwnedCount(String password) throws Exception {
        MessageDigest sha1 = MessageDigest.getInstance("SHA-1");
        byte[] digest = sha1.digest(password.getBytes(StandardCharsets.UTF_8));
        StringBuilder hex = new StringBuilder();
        for (byte b : digest) {
            hex.append(String.format(Locale.ROOT, "%02X", b & 0xFF));
        }
        String prefix = hex.substring(0, 5);
        String suffix = hex.substring(5);
        HttpURLConnection conn = null;
        try {
            URL url = new URL("https://api.pwnedpasswords.com/range/" + prefix);
            conn = (HttpURLConnection) url.openConnection();
            conn.setConnectTimeout(10000);
            conn.setReadTimeout(15000);
            conn.setRequestProperty("User-Agent", "MultiPass-Android/1.4");
            conn.setRequestProperty("Add-Padding", "true");
            int code = conn.getResponseCode();
            if (code != 200) {
                throw new Exception("HTTP " + code);
            }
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
            message = "Найдены в утечках (пароль встречается в публичных утечках):\n"
                    + summarize(breached)
                    + "\n\nПроверено паролей: " + checkedCount
                    + ".\nОтправлялись только первые 5 символов SHA-1 (k-anonymity).";
        }
        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Проверка утечек")
                .setMessage(message)
                .setPositiveButton("OK", null)
                .create();
        currentDialog = dialog;
        dialog.show();
    }
}
