const $ = (id) => document.getElementById(id);
const AVATAR_COLORS = ["#7C5CE0", "#0EA5E9", "#EC4899", "#F59E0B", "#10B981", "#6366F1", "#F43F5E", "#14B8A6"];

let api = null;
const S = {
  title: "MultiPass by Critica",
  version: "1.1.2",
  lang: "ru",
  langName: "Русский",
  strings: {},
  langs: [],
  themes: [],
  services: [],
  theme: "dark",
  base: "dark",
  new_year: false,
  user_name: "",
  has_vault: false,
  screen: "auth",
  authMode: "login",
  entries: [],
  selected: null,
  isNew: true,
  settingsOpen: false,
};

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function t(key, vars = {}) {
  let text = S.strings[key] ?? key;
  for (const [k, v] of Object.entries(vars)) text = text.replaceAll(`{${k}}`, v);
  return text;
}

function toast(text) {
  if (!text) return;
  const el = $("toast");
  el.textContent = text;
  el.hidden = false;
  clearTimeout(el._timer);
  el._timer = setTimeout(() => { el.hidden = true; }, 2800);
}

function hexToRgb(hex) {
  const h = String(hex || "").replace("#", "");
  const n = h.length === 3 ? h.split("").map((c) => c + c).join("") : h;
  if (n.length !== 6) return "180, 156, 255";
  return `${parseInt(n.slice(0, 2), 16)}, ${parseInt(n.slice(2, 4), 16)}, ${parseInt(n.slice(4, 6), 16)}`;
}

function applyPalette(palette, base) {
  if (!palette) return;
  const map = {
    BG: "--bg", SURFACE: "--surface", SURFACE_HI: "--surface-hi", INPUT: "--input",
    BORDER: "--border", BORDER_HI: "--border-hi", TEXT: "--text", MUTED: "--muted",
    ACCENT: "--accent", ACCENT_HOVER: "--accent-hover", ACCENT_LIGHT: "--accent-light",
    ACCENT_SOFT: "--accent-soft", ACCENT_SOFT_HOVER: "--accent-soft-hover",
    ACCENT_EDGE: "--accent-edge", ON_ACCENT: "--on-accent", CYAN: "--cyan",
    SUCCESS: "--success", ERROR: "--error", WARN: "--warn", DANGER_BG: "--danger-bg",
    DANGER_HOVER: "--danger-hover", DANGER_BORDER: "--danger-border", TRACK: "--track",
  };
  for (const [key, css] of Object.entries(map)) {
    if (palette[key]) document.documentElement.style.setProperty(css, palette[key]);
  }
  document.documentElement.style.setProperty("--accent-rgb", hexToRgb(palette.ACCENT));
  document.documentElement.style.setProperty("--cyan-rgb", hexToRgb(palette.CYAN));
  S.base = base || "dark";
  if ($("themeToggle")) $("themeToggle").textContent = S.base === "dark" ? "☀" : "☾";
}

function applyStaticStrings() {
  document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => { el.placeholder = t(el.dataset.i18nPlaceholder); });
}

function refreshLangLabel() {
  const current = S.langs.find((l) => l.code === S.lang);
  S.langName = current ? current.name : S.lang;
  $("langBtnLabel").textContent = S.langName;
}

function renderNewYear() {
  const decor = $("newYearDecor");
  if (!S.new_year) {
    decor.hidden = true;
    decor.innerHTML = "";
    return;
  }
  decor.hidden = false;
  let html = '<div class="garland"></div>';
  for (let i = 0; i < 18; i++) {
    const left = Math.random() * 100;
    const size = 9 + Math.random() * 10;
    const dur = 7 + Math.random() * 7;
    const delay = Math.random() * 9;
    html += `<span class="flake" style="left:${left}%;font-size:${size}px;animation-duration:${dur}s;animation-delay:-${delay}s">❄</span>`;
  }
  decor.innerHTML = html;
}

/* ---------- auth ---------- */

function showAuth(mode) {
  S.screen = "auth";
  S.authMode = mode;
  $("authScreen").hidden = false;
  $("mainScreen").hidden = true;
  $("settingsModal").hidden = true;
  S.settingsOpen = false;
  renderAuth();
}

function renderAuth() {
  const mode = S.authMode;
  let title = "", subtitle = "", fields = "", button = "", footer = "", hint = "";
  if (mode === "name") {
    title = t("name_title");
    subtitle = t("name_sub");
    fields = `<span class="field-label">${esc(t("name_label"))}</span>
      <input id="authName" class="glass-input" type="text" autocomplete="off">`;
    button = t("btn_continue");
  } else if (mode === "login") {
    title = t("login_title", { name: S.user_name });
    subtitle = t("login_sub");
    hint = `<div class="hint-box">${esc(t("hint_hidden"))}</div>`;
    fields = `<label class="field-label" for="authP1">${esc(t("label_master"))}</label>
      <input id="authP1" class="glass-input" type="password" autocomplete="off">`;
    button = t("btn_login");
    footer = `<div class="auth-footer">${esc(t("auth_footer"))}</div>`;
  } else if (mode === "create") {
    title = t("create_title", { name: S.user_name });
    subtitle = t("create_sub");
    fields = `<label class="field-label" for="authP1">${esc(t("label_master"))}</label>
      <input id="authP1" class="glass-input" type="password" autocomplete="off">
      <label class="field-label" for="authP2">${esc(t("label_repeat"))}</label>
      <input id="authP2" class="glass-input" type="password" autocomplete="off">`;
    button = t("btn_create");
    footer = `<div class="auth-footer">${esc(t("auth_footer"))}</div>`;
  } else {
    title = t("reset_title");
    subtitle = t("reset_sub");
    fields = `<label class="field-label" for="authP1">${esc(t("label_master"))}</label>
      <input id="authP1" class="glass-input" type="password" autocomplete="off">
      <label class="field-label" for="authP2">${esc(t("label_repeat"))}</label>
      <input id="authP2" class="glass-input" type="password" autocomplete="off">`;
    button = t("btn_reset");
    footer = `<div class="auth-footer">${esc(t("auth_footer"))}</div>`;
  }
  $("authTitle").textContent = title;
  $("authSubtitle").textContent = subtitle;
  $("authForm").innerHTML = `${hint}${fields}
    <p id="authError" class="error"></p>
    <button id="authSubmit" class="glass-btn primary" type="button">${esc(button)}</button>
    ${footer}`;
  const first = $("authForm").querySelector("input");
  if (first) {
    first.focus();
    $("authForm").querySelectorAll("input").forEach((inp) => {
      inp.addEventListener("keydown", (e) => { if (e.key === "Enter") submitAuthForm(); });
    });
  }
  $("authSubmit").addEventListener("click", submitAuthForm);
}

async function submitAuthForm() {
  const errorEl = $("authError");
  errorEl.textContent = "";
  const mode = S.authMode;
  try {
    if (mode === "name") {
      const res = await api.save_name($("authName").value);
      if (res.error) { errorEl.textContent = res.error; return; }
      S.user_name = res.user_name;
      showAuth(res.next);
      return;
    }
    const p1 = $("authP1").value;
    const p2 = $("authP2") ? $("authP2").value : "";
    const res = await api.auth(mode, p1, p2);
    if (res.error) { errorEl.textContent = res.error; return; }
    if (res.next === "main") {
      S.entries = res.entries || [];
      openMain(res.status || "");
    } else if (res.next === "reset") {
      showAuth("reset");
    }
  } catch (err) {
    errorEl.textContent = String(err);
  }
}

/* ---------- main ---------- */

function openMain(status = "") {
  S.screen = "main";
  $("authScreen").hidden = true;
  $("mainScreen").hidden = false;
  $("settingsModal").hidden = true;
  S.settingsOpen = false;
  updateMainStrings();
  if (S.entries.length) selectEntry(0);
  else newEntry();
  if (status) setStatus(status, true);
  refreshList();
}

function updateMainStrings() {
  $("greeting").textContent = t("greeting", { name: S.user_name });
  applyStaticStrings();
  $("editorTitle").textContent = S.isNew ? t("editor_new") : t("editor_title");
  $("searchInput").placeholder = t("search_ph");
  $("serviceSearch").placeholder = t("search_ph");
}

function setStatus(text, ok = true) {
  const el = $("formStatus");
  if (!el) return;
  el.textContent = text || "";
  el.classList.toggle("bad", !ok);
}

function entryColor(service) {
  let sum = 0;
  for (const ch of String(service || "")) sum += ch.codePointAt(0);
  return AVATAR_COLORS[sum % AVATAR_COLORS.length];
}

function refreshList() {
  const list = $("entriesList");
  if (!list) return;
  const query = ($("searchInput").value || "").trim().toLowerCase();
  const indices = [];
  S.entries.forEach((entry, index) => {
    if (!query || entry[0].toLowerCase().includes(query) || (entry[1] || "").toLowerCase().includes(query)) indices.push(index);
  });
  $("entriesCount").textContent = t("entries_count", { n: S.entries.length });
  if (!indices.length) {
    list.innerHTML = `<div class="empty-list">○<br>${esc(query ? t("empty_search") : t("empty_none"))}</div>`;
    return;
  }
  list.innerHTML = indices.map((index) => {
    const [service, login] = S.entries[index];
    const selected = !S.isNew && S.selected === index;
    const color = entryColor(service);
    const initial = (service.trim()[0] || "?").toUpperCase();
    return `<button class="entry-row${selected ? " selected" : ""}" data-index="${index}" type="button">
      <span class="avatar" style="background:${color}">${esc(initial)}</span>
      <span class="entry-info">
        <span class="entry-service">${esc(service)}</span>
        <span class="entry-login">${esc(login || t("no_login"))}</span>
      </span>
    </button>`;
  }).join("");
  list.querySelectorAll(".entry-row").forEach((row) => {
    row.addEventListener("click", () => selectEntry(Number(row.dataset.index)));
  });
}

function selectEntry(index) {
  if (!(0 <= index && index < S.entries.length)) return;
  S.selected = index;
  S.isNew = false;
  const [service, login, password] = S.entries[index];
  $("serviceInput").value = service;
  $("loginInput").value = login;
  $("passwordInput").value = password;
  $("showPwd").checked = false;
  $("passwordInput").type = "password";
  $("editorTitle").textContent = t("editor_title");
  $("deleteBtn").disabled = false;
  setStatus("");
  updateStrength(password);
  refreshList();
}

function newEntry() {
  S.selected = null;
  S.isNew = true;
  $("serviceInput").value = "";
  $("loginInput").value = "";
  $("passwordInput").value = "";
  $("showPwd").checked = false;
  $("passwordInput").type = "password";
  $("lengthInput").value = "16";
  $("editorTitle").textContent = t("editor_new");
  $("deleteBtn").disabled = true;
  setStatus("");
  updateStrength("");
  refreshList();
}

let strengthSeq = 0;
function applyStrength(result) {
  const label = $("strengthLabel");
  const bars = $("strengthBars").querySelectorAll("i");
  label.textContent = result.label || "";
  const filled = Number(result.filled || 0);
  bars.forEach((bar, i) => {
    bar.classList.toggle("on", i < filled);
    bar.classList.toggle("max", result.key === "legend" && i < filled);
  });
}

async function updateStrength(password) {
  const seq = ++strengthSeq;
  if (!password) {
    applyStrength({ label: t("strength_none"), filled: 0, key: "" });
    return;
  }
  try {
    const res = await api.strength(password);
    if (seq === strengthSeq) applyStrength(res);
  } catch (err) {
    if (seq === strengthSeq) applyStrength({ label: "", filled: 0, key: "" });
  }
}

async function generatePassword() {
  try {
    const res = await api.generate($("lengthInput").value);
    if (res.error) { setStatus(res.error, false); return; }
    $("passwordInput").value = res.password;
    $("showPwd").checked = true;
    $("passwordInput").type = "text";
    applyStrength(res.strength);
    setStatus(res.status, true);
  } catch (err) { setStatus(String(err), false); }
}

async function copyPassword() {
  const password = $("passwordInput").value;
  if (!password) { setStatus(t("status_need_pwd"), false); return; }
  try {
    await navigator.clipboard.writeText(password);
  } catch (err) {
    const ta = document.createElement("textarea");
    ta.value = password;
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (_) {}
    ta.remove();
  }
  setStatus(t("status_copied"), true);
}

async function saveEntry() {
  const payload = {
    service: $("serviceInput").value,
    login: $("loginInput").value,
    password: $("passwordInput").value,
    is_new: S.isNew,
    index: S.selected,
  };
  try {
    const res = await api.save_entry(payload);
    if (res.error) { setStatus(res.error, false); return; }
    S.entries = res.entries;
    S.selected = res.index;
    S.isNew = false;
    $("searchInput").value = "";
    $("editorTitle").textContent = t("editor_title");
    $("deleteBtn").disabled = false;
    refreshList();
    setStatus(res.status, true);
  } catch (err) { setStatus(String(err), false); }
}

function askConfirm(title, text, onOk) {
  $("confirmTitle").textContent = title;
  $("confirmText").textContent = text;
  $("confirmModal").hidden = false;
  const close = () => { $("confirmModal").hidden = true; };
  $("confirmCancel").onclick = close;
  $("confirmOk").onclick = async () => { close(); await onOk(); };
}

function deleteEntry() {
  if (S.isNew || S.selected === null) return;
  const service = S.entries[S.selected][0];
  askConfirm(t("confirm_title"), t("confirm_text", { service }), async () => {
    try {
      const res = await api.delete_entry(S.selected);
      if (res.error) { setStatus(res.error, false); return; }
      S.entries = res.entries;
      if (S.entries.length) selectEntry(res.index ?? 0);
      else newEntry();
      setStatus(res.status, true);
    } catch (err) { setStatus(String(err), false); }
  });
}

async function lockApp() {
  try { await api.lock(); } catch (_) {}
  S.entries = [];
  S.selected = null;
  S.isNew = true;
  showAuth("login");
}

/* ---------- language popover ---------- */

function openLangPopover(anchor) {
  const pop = $("langPopover");
  if (!pop.hidden && pop.dataset.anchor === anchor.id) { pop.hidden = true; return; }
  pop.dataset.anchor = anchor.id;
  const rect = anchor.getBoundingClientRect();
  pop.style.position = "fixed";
  pop.style.top = `${Math.min(rect.bottom + 8, window.innerHeight - 340)}px`;
  if (rect.right > window.innerWidth / 2) {
    pop.style.right = `${Math.max(10, window.innerWidth - rect.right)}px`;
    pop.style.left = "auto";
  } else {
    pop.style.left = `${Math.max(10, rect.left)}px`;
    pop.style.right = "auto";
  }
  pop.hidden = false;
  $("langSearch").value = "";
  $("langSearch").placeholder = t("search_ph");
  renderLangList("");
  setTimeout(() => $("langSearch").focus(), 20);
}

function renderLangList(query) {
  const q = (query || "").trim().toLowerCase();
  const items = S.langs.filter((l) => !q || l.name.toLowerCase().includes(q) || l.code.toLowerCase().includes(q));
  $("langList").innerHTML = items.map((l) =>
    `<button class="lang-item${l.code === S.lang ? " active" : ""}" data-code="${esc(l.code)}" type="button">
      <span>${esc(l.name)}</span><code>${esc(l.code)}</code>
    </button>`).join("") || `<div class="empty-list">${esc(t("empty_search"))}</div>`;
  $("langList").querySelectorAll(".lang-item").forEach((btn) => {
    btn.addEventListener("click", () => chooseLang(btn.dataset.code));
  });
}

async function chooseLang(code) {
  $("langPopover").hidden = true;
  if (!code || code === S.lang) return;
  try {
    const res = await api.set_language(code);
    if (res.error) return;
    S.lang = code;
    S.strings = res.strings;
    refreshLangLabel();
    applyStaticStrings();
    if (S.screen === "auth") {
      renderAuth();
    } else {
      updateMainStrings();
      refreshList();
      updateStrength($("passwordInput").value);
      if (S.settingsOpen) renderSettings();
    }
    const current = S.themes.find((th) => th.id === S.theme);
    if (current) applyPalette(current.palette, current.base);
    document.documentElement.dir = ["ar", "he", "fa", "ur"].includes(S.lang) ? "rtl" : "ltr";
  } catch (err) { toast(String(err)); }
}

/* ---------- service combo ---------- */

function renderServiceList(query) {
  const q = (query || "").trim().toLowerCase();
  const items = S.services.filter((s) => !q || s.toLowerCase().includes(q));
  $("serviceList").innerHTML = items.map((name) =>
    `<button class="service-item" data-name="${esc(name)}" type="button">${esc(name)}</button>`).join("")
    || `<div class="empty-list">${esc(t("empty_search"))}</div>`;
  $("serviceList").querySelectorAll(".service-item").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      $("serviceInput").value = btn.dataset.name;
      $("serviceDrop").hidden = true;
      $("serviceInput").focus();
    });
  });
}

function openServiceDrop() {
  $("serviceDrop").hidden = false;
  $("serviceSearch").value = "";
  renderServiceList("");
  setTimeout(() => $("serviceSearch").focus(), 20);
}

/* ---------- settings ---------- */

function renderSettings() {
  if (!S.settingsOpen) return;
  $("newYearBtn").textContent = "🎄 " + t(S.new_year ? "ny_exit" : "ny_enter");
  $("settingsLangBtn").textContent = S.langName;
  $("themesGrid").innerHTML = S.themes.map((th) => {
    const pal = th.palette;
    const selected = th.id === S.theme;
    return `<button class="theme-card${selected ? " selected" : ""}" data-theme="${esc(th.id)}" type="button"
        style="background:linear-gradient(135deg, ${pal.BG}, ${pal.SURFACE_HI}); color:${pal.TEXT}">
      <span class="theme-name">${esc(th.name)}</span>
      <span class="theme-swatches">
        <span class="theme-swatch" style="background:${pal.SURFACE}"></span>
        <span class="theme-swatch" style="background:${pal.SURFACE_HI}"></span>
        <span class="theme-swatch" style="background:${pal.ACCENT}"></span>
        <span class="theme-swatch" style="background:${pal.ACCENT_LIGHT}"></span>
      </span>
      ${selected ? '<span class="tick">✓</span>' : ""}
    </button>`;
  }).join("");
  $("themesGrid").querySelectorAll(".theme-card").forEach((card) => {
    card.addEventListener("click", () => pickTheme(card.dataset.theme));
  });
  $("themeToggle").textContent = S.base === "dark" ? "☀" : "☾";
}

function openSettings() {
  S.settingsOpen = true;
  $("settingsModal").hidden = false;
  $("langPopover").hidden = true;
  renderSettings();
}

function closeSettings() {
  S.settingsOpen = false;
  $("settingsModal").hidden = true;
}

async function pickTheme(themeId) {
  try {
    const res = await api.set_theme(themeId);
    if (res.error) return;
    S.theme = res.theme;
    S.new_year = res.new_year;
    applyPalette(res.palette, res.base);
    renderSettings();
    renderNewYear();
    if (S.screen === "main") updateMainStrings();
  } catch (err) { toast(String(err)); }
}

async function toggleNewYear() {
  try {
    const res = await api.set_new_year(!S.new_year);
    S.theme = res.theme;
    S.new_year = res.new_year;
    applyPalette(res.palette, res.base);
    renderSettings();
    renderNewYear();
  } catch (err) { toast(String(err)); }
}

async function toggleTheme() {
  const target = S.base === "dark" ? "light" : "dark";
  await pickTheme(target);
}

/* ---------- generic dialog ---------- */

let dialogSubmit = null;

function openDialog({ title, sub, fields, submit }) {
  $("dialogTitle").textContent = title;
  $("dialogSub").textContent = sub || "";
  $("dialogError").textContent = "";
  $("dialogFields").innerHTML = fields.map((f, i) =>
    `<label class="field-label" for="dlgField${i}">${esc(f.label)}</label>
     <input id="dlgField${i}" class="glass-input" type="${f.type === "password" ? "password" : "text"}" autocomplete="off">`).join("");
  $("dialogCancel").textContent = t("btn_cancel");
  $("dialogProceed").textContent = t("btn_proceed");
  $("dialogModal").hidden = false;
  dialogSubmit = submit;
  const first = $("dialogFields").querySelector("input");
  if (first) {
    first.focus();
    $("dialogFields").querySelectorAll("input").forEach((inp) => {
      inp.addEventListener("keydown", (e) => { if (e.key === "Enter") runDialogSubmit(); });
    });
  }
}

function closeDialog() {
  $("dialogModal").hidden = true;
  dialogSubmit = null;
}

async function runDialogSubmit() {
  if (!dialogSubmit) return;
  const values = Array.from($("dialogFields").querySelectorAll("input")).map((i) => i.value);
  $("dialogError").textContent = "";
  try {
    const res = await dialogSubmit(values);
    if (res && res.error) { $("dialogError").textContent = res.error; return; }
    closeDialog();
  } catch (err) {
    $("dialogError").textContent = String(err);
  }
}

function changeMaster() {
  openDialog({
    title: t("change_title"), sub: t("change_sub"),
    fields: [
      { label: t("change_cur"), type: "password" },
      { label: t("change_new"), type: "password" },
      { label: t("change_repeat"), type: "password" },
    ],
    submit: async (v) => {
      const res = await api.change_master(v[0], v[1], v[2]);
      if (!res.error) toast(res.status);
      return res;
    },
  });
}

async function exportVault() {
  try {
    const path = await api.choose_export_path();
    if (!path) return;
    openDialog({
      title: t("export_title"), sub: t("export_sub"),
      fields: [
        { label: t("export_pwd"), type: "password" },
        { label: t("export_repeat"), type: "password" },
      ],
      submit: async (v) => {
        const res = await api.export_vault(path, v[0], v[1]);
        if (!res.error) toast(res.status);
        return res;
      },
    });
  } catch (err) { toast(String(err)); }
}

async function importVault() {
  try {
    const path = await api.choose_import_path();
    if (!path) return;
    openDialog({
      title: t("import_title"), sub: t("import_sub"),
      fields: [{ label: t("import_label"), type: "password" }],
      submit: async (v) => {
        const res = await api.import_vault(path, v[0]);
        if (!res.error) {
          S.entries = res.entries || S.entries;
          if (S.screen === "main") refreshList();
          toast(res.status);
        }
        return res;
      },
    });
  } catch (err) { toast(String(err)); }
}

/* ---------- wiring ---------- */

function bindEvents() {
  $("langBtn").addEventListener("click", (e) => { e.stopPropagation(); openLangPopover($("langBtn")); });
  $("settingsLangBtn").addEventListener("click", (e) => { e.stopPropagation(); openLangPopover($("settingsLangBtn")); });
  $("langSearch").addEventListener("input", (e) => renderLangList(e.target.value));
  $("langPopover").addEventListener("click", (e) => e.stopPropagation());

  $("themeToggle").addEventListener("click", toggleTheme);
  $("winMin").addEventListener("click", () => api.minimize());
  $("winMax").addEventListener("click", () => api.toggle_maximize());
  $("winClose").addEventListener("click", () => api.close());

  $("settingsBtn").addEventListener("click", openSettings);
  $("lockBtn").addEventListener("click", lockApp);
  $("settingsClose").addEventListener("click", closeSettings);
  $("settingsLockBtn").addEventListener("click", async () => { closeSettings(); await lockApp(); });
  $("newYearBtn").addEventListener("click", toggleNewYear);
  $("changeMasterBtn").addEventListener("click", changeMaster);
  $("exportBtn").addEventListener("click", exportVault);
  $("importBtn").addEventListener("click", importVault);

  $("searchInput").addEventListener("input", refreshList);
  $("newBtn").addEventListener("click", newEntry);
  $("saveBtn").addEventListener("click", saveEntry);
  $("deleteBtn").addEventListener("click", deleteEntry);
  $("generateBtn").addEventListener("click", generatePassword);
  $("copyBtn").addEventListener("click", copyPassword);
  $("showPwd").addEventListener("change", (e) => {
    $("passwordInput").type = e.target.checked ? "text" : "password";
  });
  $("passwordInput").addEventListener("input", (e) => updateStrength(e.target.value));

  $("serviceToggle").addEventListener("click", (e) => {
    e.stopPropagation();
    if ($("serviceDrop").hidden) openServiceDrop();
    else $("serviceDrop").hidden = true;
  });
  $("serviceInput").addEventListener("focus", openServiceDrop);
  $("serviceInput").addEventListener("click", openServiceDrop);
  $("serviceSearch").addEventListener("input", (e) => renderServiceList(e.target.value));
  $("serviceDrop").addEventListener("click", (e) => e.stopPropagation());

  $("dialogCancel").addEventListener("click", closeDialog);
  $("dialogProceed").addEventListener("click", runDialogSubmit);
  $("confirmCancel").addEventListener("click", () => { $("confirmModal").hidden = true; });
  $("settingsModal").addEventListener("click", (e) => { if (e.target.id === "settingsModal") closeSettings(); });
  document.addEventListener("click", () => {
    $("langPopover").hidden = true;
    $("serviceDrop").hidden = true;
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      $("langPopover").hidden = true;
      $("serviceDrop").hidden = true;
      $("dialogModal").hidden = true;
      $("confirmModal").hidden = true;
      if (S.settingsOpen) closeSettings();
    }
  });
}

async function init() {
  api = window.pywebview.api;
  bindEvents();
  const boot = await api.bootstrap();
  S.title = boot.title;
  S.version = boot.version;
  S.lang = boot.lang;
  S.strings = boot.strings;
  S.langs = boot.langs;
  S.themes = boot.themes;
  S.services = boot.services;
  S.theme = boot.theme;
  S.new_year = boot.new_year;
  S.user_name = boot.user_name;
  S.has_vault = boot.has_vault;
  const current = S.themes.find((th) => th.id === S.theme) || S.themes[0];
  if (current) applyPalette(current.palette, current.base);
  refreshLangLabel();
  applyStaticStrings();
  renderNewYear();
  document.documentElement.dir = ["ar", "he", "fa", "ur"].includes(S.lang) ? "rtl" : "ltr";
  if (!S.user_name) showAuth("name");
  else if (!S.has_vault) showAuth("create");
  else showAuth("login");
}

let initStarted = false;

async function startApp() {
  if (initStarted) return;
  if (!window.pywebview || !window.pywebview.api || typeof window.pywebview.api.bootstrap !== 'function') return;
  initStarted = true;
  try {
    await init();
  } catch (err) {
    console.error(err);
    const screen = $("authScreen");
    if (screen) {
      screen.hidden = false;
      $("authTitle").textContent = "MultiPass";
      $("authSubtitle").textContent = String(err && err.message ? err.message : err);
    }
  }
}

window.addEventListener("pywebviewready", startApp);
document.addEventListener("DOMContentLoaded", () => setTimeout(startApp, 80));
setInterval(startApp, 120);
