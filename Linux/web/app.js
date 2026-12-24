const $ = (id) => document.getElementById(id);
const AVATAR_COLORS = ["#7C5CE0", "#0EA5E9", "#EC4899", "#F59E0B", "#10B981", "#6366F1", "#F43F5E", "#14B8A6"];
const CATEGORY_IDS = ["other", "work", "personal", "finance", "social", "email", "games", "shopping", "entertainment", "education"];
const PRESET_IDS = ["strong", "easy", "pin", "passphrase", "custom"];
const KIND_IDS = ["password", "note", "card", "document", "api", "ssh", "license"];
const KIND_ICONS = { note: "📝", card: "💳", document: "📄", api: "🔑", ssh: "🔐", license: "📜" };

let api = null;
const S = {
  title: "MultiPass by Critica",
  version: "1.2.2",
  lang: "ru",
  langName: "Русский",
  strings: {},
  langs: [],
  themes: [],
  services: [],
  categories: [],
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
  entryType: "password",
  settingsOpen: false,
  settings: {
    auto_lock_minutes: 5,
    clipboard_seconds: 15,
    close_to_tray: true,
    hotkeys_enabled: true,
    autostart: false,
    hotkeys: { toggle: "Ctrl+Alt+M", lock: "Ctrl+Alt+L", autotype: "Ctrl+Alt+A", search: "Ctrl+Alt+F" },
    gen_profiles: [],
  },
  kind: "password",
  breachedOnly: false,
  attachments: [],
  currentTotp: "",
  lastActivity: Date.now(),
  fillingSettings: false,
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
  closeAllModals();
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
    title = S.user_name ? t("login_title", { name: S.user_name }) : "MultiPass";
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
    let res = await api.auth(mode, p1, p2);
    if (res && res.needs_factor) {
      const msg = S.lang === "ru"
        ? "Укажите путь к ключевому файлу или вставьте два кода восстановления MPR1-... через пробел"
        : "Enter keyfile path or paste two MPR1-... recovery codes separated by a space";
      const factor = window.prompt(msg, "");
      if (!factor) { errorEl.textContent = res.error || ""; return; }
      res = await api.auth(mode, p1, p2, factor);
    }
    if (res.error) { errorEl.textContent = res.error; return; }
    if (res.user_name !== undefined) S.user_name = res.user_name;
    if (res.settings) S.settings = Object.assign(S.settings, res.settings);
    if (res.next === "main") {
      S.has_vault = true;
      S.entries = res.entries || [];
      S.trash = res.trash || [];
      openMain(res.status || "");
    } else if (res.next === "reset") {
      showAuth("reset");
    }
  } catch (err) {
    errorEl.textContent = String(err);
  }
}

/* ---------- categories & presets ---------- */

function categoryLabel(id) {
  const key = `cat_${id}`;
  const text = t(key);
  return text === key ? id : text;
}

function renderCategoryOptions() {
  const ids = S.categories && S.categories.length ? S.categories : CATEGORY_IDS;
  const categoryInput = $("categoryInput");
  const categoryFilter = $("categoryFilter");
  const curInput = categoryInput.value || "other";
  const curFilter = categoryFilter.value || "";
  categoryInput.innerHTML = ids.map((id) =>
    `<option value="${esc(id)}">${esc(categoryLabel(id))}</option>`).join("");
  categoryInput.value = ids.includes(curInput) ? curInput : (ids[0] || "other");
  categoryFilter.innerHTML = `<option value="">${esc(t("filter_all"))}</option>` +
    ids.map((id) => `<option value="${esc(id)}">${esc(categoryLabel(id))}</option>`).join("");
  categoryFilter.value = ids.includes(curFilter) ? curFilter : "";
}

function renderTagFilter() {
  const sel = $("tagFilter");
  const prev = sel.value || "";
  const tags = [];
  const seen = new Set();
  S.entries.forEach((e) => (e.tags || []).forEach((tag) => {
    const low = String(tag).toLowerCase();
    if (!seen.has(low)) { seen.add(low); tags.push(String(tag)); }
  }));
  tags.sort((a, b) => a.localeCompare(b));
  sel.innerHTML = `<option value="">${esc(t("filter_all_tags"))}</option>` +
    tags.map((tag) => `<option value="${esc(tag)}">${esc(tag)}</option>`).join("");
  sel.value = tags.includes(prev) ? prev : "";
}

function renderFolderFilter() {
  const sel = $("folderFilter");
  if (!sel) return;
  const prev = sel.value || "";
  const folders = Array.from(new Set(S.entries.map((e) => String(e.folder || "").trim()).filter(Boolean))).sort((a, b) => a.localeCompare(b));
  sel.innerHTML = `<option value="">${esc(t("filter_all_folders"))}</option>` + folders.map((f) => `<option value="${esc(f)}">${esc(f)}</option>`).join("");
  sel.value = folders.includes(prev) ? prev : "";
  const dl = $("folderDatalist");
  if (dl) dl.innerHTML = folders.map((f) => `<option value="${esc(f)}"></option>`).join("");
}

function renderSortOptions() {
  const sel = $("sortSelect");
  if (!sel) return;
  const prev = sel.value || "";
  const opts = [["", "sort_default"], ["name", "sort_name"], ["updated", "sort_updated"], ["created", "sort_created"], ["category", "sort_category"]];
  sel.innerHTML = opts.map(([id, key]) => `<option value="${id}">${esc(t(key))}</option>`).join("");
  sel.value = opts.some(([id]) => id === prev) ? prev : "";
}

function renderBreachOptions() {
  const sel = $("breachFilter");
  if (!sel) return;
  const prev = sel.value || "";
  const opts = [["", "filter_breach_all"], ["only", "filter_breach_only"]];
  sel.innerHTML = opts.map(([id, key]) => `<option value="${id}">${esc(t(key))}</option>`).join("");
  sel.value = opts.some(([id]) => id === prev) ? prev : "";
}

function renderKindOptions() {
  const sel = $("kindSelect");
  if (!sel) return;
  const prev = sel.value || "password";
  sel.innerHTML = KIND_IDS.map((id) => `<option value="${esc(id)}">${esc(t(`kind_${id}`))}</option>`).join("");
  sel.value = KIND_IDS.includes(prev) ? prev : "password";
}

function renderGenProfiles() {
  const sel = $("genProfileSelect");
  if (!sel) return;
  const list = (S.settings && S.settings.gen_profiles) || [];
  const prev = sel.value || "";
  sel.innerHTML = `<option value="">${esc(t("gen_profile_label"))}</option>` + list.map((p) => `<option value="${esc(p.name)}">${esc(p.name)}</option>`).join("");
  sel.value = list.some((p) => p.name === prev) ? prev : "";
}

function renderPresetOptions() {
  const sel = $("presetSelect");
  const prev = sel.value || "strong";
  sel.innerHTML = PRESET_IDS.map((id) =>
    `<option value="${id}">${esc(t(`preset_${id}`))}</option>`).join("");
  sel.value = PRESET_IDS.includes(prev) ? prev : "strong";
  syncPresetUI(false);
}

const TEMPLATE_IDS = ["password", "card", "document", "api", "ssh", "license", "wifi", "note"];

function renderTemplateOptions() {
  const sel = $("templateSelect");
  if (!sel) return;
  const prev = sel.value || "password";
  sel.innerHTML = TEMPLATE_IDS.map((id) => `<option value="${id}">${esc(t(`tpl_${id}`))}</option>`).join("");
  sel.value = TEMPLATE_IDS.includes(prev) ? prev : "password";
}

function createFromTemplate() {
  const kind = $("templateSelect").value || "password";
  if (kind === "note") { newEntry("note"); return; }
  if (kind === "wifi") {
    newEntry("password");
    $("serviceInput").value = "Wi-Fi";
    $("categoryInput").value = "other";
    $("notesInput").value = t("tpl_notes_wifi");
  } else if (kind === "card") {
    newEntry("card");
    $("serviceInput").value = t("tpl_card");
    $("categoryInput").value = "finance";
    $("notesInput").value = t("tpl_notes_card");
  } else if (kind === "document") {
    newEntry("document");
    $("serviceInput").value = t("tpl_document");
    $("categoryInput").value = "personal";
    $("notesInput").value = t("tpl_notes_document");
  } else if (kind === "api") {
    newEntry("api");
    $("serviceInput").value = t("tpl_api");
    $("categoryInput").value = "work";
    $("notesInput").value = t("tpl_notes_api");
  } else if (kind === "ssh") {
    newEntry("ssh");
    $("serviceInput").value = t("tpl_ssh");
    $("categoryInput").value = "work";
    $("notesInput").value = t("tpl_notes_ssh");
  } else if (kind === "license") {
    newEntry("license");
    $("serviceInput").value = t("tpl_license");
    $("categoryInput").value = "work";
    $("notesInput").value = t("tpl_notes_license");
  } else {
    newEntry(kind);
  }
  $("serviceInput").focus();
}

function renderSyncModeOptions() {
  const sel = $("syncMode");
  if (!sel) return;
  const prev = sel.value || S.settings.sync_mode || "off";
  const opts = [["off", "sync_off"], ["folder", "sync_folder"], ["webdav", "sync_webdav"]];
  sel.innerHTML = opts.map(([id, key]) => `<option value="${id}">${esc(t(key))}</option>`).join("");
  sel.value = opts.some(([id]) => id === prev) ? prev : "off";
  updateSyncFieldsState();
}

function updateSyncFieldsState() {
  const mode = $("syncMode") ? $("syncMode").value : "off";
  const disabled = mode === "off";
  if ($("syncPath")) $("syncPath").disabled = disabled;
  if ($("chooseSyncFolderBtn")) $("chooseSyncFolderBtn").disabled = disabled || mode !== "folder";
  if ($("syncNowBtn")) $("syncNowBtn").disabled = disabled;
  const dav = mode === "webdav";
  if ($("syncUser")) $("syncUser").disabled = !dav;
  if ($("syncPass")) $("syncPass").disabled = !dav;
}

function syncPresetUI(resetLength = true) {
  const preset = $("presetSelect").value || "strong";
  const custom = preset === "custom";
  const lengthInput = $("lengthInput");
  ["genUpper", "genLower", "genDigits", "genSymbols", "genNoSimilar"].forEach((id) => { $(id).disabled = !custom; });
  $("genOptions").classList.toggle("disabled", !custom);
  if (resetLength) {
    if (preset === "strong" || preset === "easy") lengthInput.value = "16";
    else if (preset === "pin") lengthInput.value = "6";
    else if (preset === "passphrase") lengthInput.value = "4";
    else lengthInput.value = "16";
  }
  const editable = ["easy", "pin", "passphrase", "custom"].includes(preset);
  lengthInput.disabled = !editable;
  lengthInput.title = preset === "passphrase" ? t("gen_words") : "";
  const pass = $("passOptions");
  if (pass) pass.hidden = preset !== "passphrase";
}

/* ---------- main ---------- */

function closeAllModals() {
  $("settingsModal").hidden = true;
  $("auditModal").hidden = true;
  $("historyModal").hidden = true;
  $("trashModal").hidden = true;
  $("journalModal").hidden = true;
  $("dialogModal").hidden = true;
  $("confirmModal").hidden = true;
  $("langPopover").hidden = true;
  $("serviceDrop").hidden = true;
  S.settingsOpen = false;
}

function openMain(status = "") {
  S.screen = "main";
  $("authScreen").hidden = true;
  $("mainScreen").hidden = false;
  closeAllModals();
  S.lastActivity = Date.now();
  renderCategoryOptions();
  renderPresetOptions();
  renderTemplateOptions();
  renderTagFilter();
  renderFolderFilter();
  renderSortOptions();
  renderBreachOptions();
  renderKindOptions();
  renderGenProfiles();
  updateMainStrings();
  renderSettings();
  if (S.entries.length) selectEntry(0);
  else newEntry();
  if (status) setStatus(status, true);
  refreshList();
  updateTotp();
  checkReminders();
}

function updateMainStrings() {
  $("greeting").textContent = t("greeting", { name: S.user_name });
  applyStaticStrings();
  $("editorTitle").textContent = S.isNew ? t("editor_new") : t("editor_title");
  $("searchInput").placeholder = t("search_ph");
  $("serviceSearch").placeholder = t("search_ph");
  renderCategoryOptions();
  renderPresetOptions();
  renderTemplateOptions();
  renderSyncModeOptions();
  fillSettingsUI();
  renderTagFilter();
  renderFolderFilter();
  renderSortOptions();
  renderBreachOptions();
  renderKindOptions();
  renderGenProfiles();
  renderAttachments();
  refreshList();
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

function entryMatches(entry, query, category, tag, folder = "", breachOnly = false) {
  if (category && (entry.category || "other") !== category) return false;
  if (tag && !(entry.tags || []).some((x) => String(x).toLowerCase() === tag.toLowerCase())) return false;
  if (folder && String(entry.folder || "") !== folder) return false;
  if (breachOnly && !(Number(entry.breach || 0) > 0)) return false;
  if (!query) return true;
  const hay = [
    entry.service || "", entry.login || "", entry.notes || "", entry.folder || "",
    (entry.tags || []).join(" "),
  ].join(" ").toLowerCase();
  return hay.includes(query);
}

function refreshList() {
  const list = $("entriesList");
  if (!list) return;
  const query = ($("searchInput").value || "").trim().toLowerCase();
  const category = $("categoryFilter").value || "";
  const tag = $("tagFilter").value || "";
  const folder = $("folderFilter") ? ($("folderFilter").value || "") : "";
  const breachOnly = $("breachFilter") ? $("breachFilter").value === "only" : false;
  const sort = $("sortSelect") ? ($("sortSelect").value || "") : "";
  const indices = [];
  S.entries.forEach((entry, index) => {
    if (entryMatches(entry, query, category, tag, folder, breachOnly)) indices.push(index);
  });
  indices.sort((a, b) => {
    const ea = S.entries[a], eb = S.entries[b];
    if (sort === "name") return String(ea.service || "").localeCompare(String(eb.service || ""));
    if (sort === "updated") return Number(eb.updated || 0) - Number(ea.updated || 0);
    if (sort === "created") return Number(eb.created || 0) - Number(ea.created || 0);
    if (sort === "category") return String(ea.category || "").localeCompare(String(eb.category || "")) || String(ea.service || "").localeCompare(String(eb.service || ""));
    if (Boolean(ea.pinned) !== Boolean(eb.pinned)) return ea.pinned ? -1 : 1;
    if (Boolean(ea.favorite) !== Boolean(eb.favorite)) return ea.favorite ? -1 : 1;
    return String(ea.service || "").localeCompare(String(eb.service || ""));
  });
  $("entriesCount").textContent = t("entries_count", { n: S.entries.length });
  if (!indices.length) {
    list.innerHTML = `<div class="empty-list">○<br>${esc(query || category || tag ? t("empty_search") : t("empty_none"))}</div>`;
    return;
  }
  list.innerHTML = indices.map((index) => {
    const entry = S.entries[index];
    const service = entry.service || "";
    const login = entry.login || "";
    const selected = !S.isNew && S.selected === index;
    const color = entryColor(service);
    const isNote = entry.type === "note";
    const kindIcon = KIND_ICONS[entry.type || "password"] || (entry.type === "password" || !entry.type ? (service.trim()[0] || "?").toUpperCase() : "🔑");
    const initial = kindIcon;
    const tags = (entry.tags || []).slice(0, 2).map((x) => `<span class="mini-tag">${esc(x)}</span>`).join("");
    const folderChip = entry.folder ? `<span class="mini-tag folder-tag">📁 ${esc(entry.folder)}</span>` : "";
    const breachChip = Number(entry.breach || 0) > 0 ? `<span class="mini-tag bad">⚠</span>` : "";
    const marks = `${entry.pinned ? "📌 " : ""}${entry.favorite ? "★ " : ""}`;
    return `<button class="entry-row${selected ? " selected" : ""}" data-index="${index}" type="button">
      <span class="avatar" style="background:${color}">${esc(initial)}</span>
      <span class="entry-info">
        <span class="entry-service">${marks}${esc(service)}</span>
        <span class="entry-login">${esc(isNote ? t("tpl_note") : (login || t("no_login")))}</span>
        ${tags || folderChip || breachChip ? `<span class="mini-tags">${tags}${folderChip}${breachChip}</span>` : ""}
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
  const entry = S.entries[index];
  S.kind = KIND_IDS.includes(entry.type) ? entry.type : "password";
  S.entryType = S.kind === "note" ? "note" : "password";
  $("kindSelect").value = S.kind;
  $("serviceInput").value = entry.service || "";
  $("loginInput").value = entry.login || "";
  $("passwordInput").value = entry.password || "";
  $("urlInput").value = entry.url || "";
  $("folderInput").value = entry.folder || "";
  $("categoryInput").value = entry.category || "other";
  $("tagsInput").value = (entry.tags || []).join(", ");
  $("totpInput").value = entry.totp || "";
  $("notesInput").value = entry.notes || "";
  $("favoriteInput").checked = !!entry.favorite;
  $("pinnedInput").checked = !!entry.pinned;
  S.attachments = (entry.attachments || []).map((a) => ({ ...a }));
  $("showPwd").checked = false;
  $("passwordInput").type = "password";
  $("editorTitle").textContent = S.entryType === "note" ? t("note_editor_title") : t("editor_title");
  $("editorBody").classList.toggle("note-mode", S.entryType === "note");
  $("deleteBtn").disabled = false;
  $("historyBtn").disabled = S.entryType === "note";
  $("autotypeBtn").disabled = S.entryType === "note";
  setStatus("");
  updateStrength(entry.password || "");
  renderAttachments();
  refreshList();
  updateTotp();
  S.lastActivity = Date.now();
}

function newEntry(kind = "password") {
  if (typeof kind !== "string" || !KIND_IDS.includes(kind)) kind = "password";
  S.selected = null;
  S.isNew = true;
  S.kind = kind;
  S.entryType = kind === "note" ? "note" : "password";
  if ($("kindSelect")) $("kindSelect").value = kind;
  $("serviceInput").value = "";
  $("loginInput").value = "";
  $("passwordInput").value = "";
  $("urlInput").value = "";
  if ($("folderInput")) $("folderInput").value = "";
  $("categoryInput").value = "other";
  $("tagsInput").value = "";
  $("totpInput").value = "";
  $("notesInput").value = "";
  $("favoriteInput").checked = false;
  $("pinnedInput").checked = false;
  S.attachments = [];
  S.currentTotp = "";
  $("totpCode").textContent = "—";
  $("showPwd").checked = false;
  $("passwordInput").type = "password";
  $("lengthInput").value = "16";
  $("editorTitle").textContent = S.entryType === "note" ? t("note_new_title") : t("editor_new");
  $("editorBody").classList.toggle("note-mode", S.entryType === "note");
  $("deleteBtn").disabled = true;
  $("historyBtn").disabled = true;
  setStatus("");
  updateStrength("");
  renderAttachments();
  refreshList();
  S.lastActivity = Date.now();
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
  const preset = $("presetSelect").value || "strong";
  const lengthRaw = $("lengthInput").value;
  const payload = {
    preset,
    length: parseInt(lengthRaw, 10) || 16,
    words: parseInt(lengthRaw, 10) || 6,
    separator: $("genSeparator") ? $("genSeparator").value : "-",
    capitalize: $("genCapitalize") ? $("genCapitalize").checked : false,
    digits_tail: $("genDigitsTail") ? $("genDigitsTail").checked : false,
    upper: $("genUpper").checked,
    lower: $("genLower").checked,
    digits: $("genDigits").checked,
    symbols: $("genSymbols").checked,
    exclude_similar: $("genNoSimilar").checked,
  };
  try {
    const res = await api.generate(payload);
    if (res.error) { setStatus(res.error, false); return; }
    $("passwordInput").value = res.password;
    $("showPwd").checked = true;
    $("passwordInput").type = "text";
    applyStrength(res.strength);
    if (res.entropy_bits) setStatus(`${res.status} · ${t("entropy_bits", { n: res.entropy_bits })}`, true);
    else setStatus(res.status, true);
  } catch (err) { setStatus(String(err), false); }
}

function fallbackCopy(text) {
  const ta = document.createElement("textarea");
  ta.value = text;
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand("copy"); } catch (_) {}
  ta.remove();
}

async function copySecret(text, baseStatus = "") {
  if (!text) { setStatus(t("status_need_pwd"), false); return; }
  let res = null;
  try { res = await api.copy_secret(text); } catch (_) { res = null; }
  if (res && res.ok) {
    const secs = Number(res.seconds || 0);
    if (res.autoclear && secs > 0) setStatus(t("status_copied_clear", { sec: secs }), true);
    else setStatus(baseStatus || t("status_copied"), true);
    return;
  }
  try { await navigator.clipboard.writeText(text); }
  catch (_) { fallbackCopy(text); }
  const secs = res && res.seconds ? Number(res.seconds) : 0;
  if (secs > 0) {
    setTimeout(() => {
      try {
        navigator.clipboard.readText().then((cur) => {
          if (cur === text) navigator.clipboard.writeText("");
        }).catch(() => {});
      } catch (_) {}
    }, secs * 1000);
  }
  setStatus(baseStatus || t("status_copied"), true);
}

async function copyPassword() {
  await copySecret($("passwordInput").value, t("status_copied"));
}

async function copyTotp() {
  if (!S.currentTotp) { setStatus(t("totp_invalid"), false); return; }
  await copySecret(S.currentTotp, t("status_totp_copied"));
}

async function updateTotp() {
  if (S.screen !== "main") return;
  const secret = ($("totpInput").value || "").trim();
  const el = $("totpCode");
  if (!secret) {
    S.currentTotp = "";
    el.textContent = t("totp_none");
    el.classList.remove("bad");
    return;
  }
  try {
    const res = await api.totp_code(secret);
    if (res && res.ok) {
      S.currentTotp = res.code;
      el.textContent = t("totp_code", { code: res.code, sec: res.remaining });
      el.classList.remove("bad");
    } else {
      S.currentTotp = "";
      el.textContent = t("totp_invalid");
      el.classList.add("bad");
    }
  } catch (_) {
    el.textContent = t("totp_invalid");
  }
}

/* ---------- attachments ---------- */

function fmtSize(bytes) {
  const n = Number(bytes || 0);
  if (n < 1024) return `${n} ${t("size_b")}`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} ${t("size_kb")}`;
  return `${(n / (1024 * 1024)).toFixed(2)} ${t("size_mb")}`;
}

function renderAttachments() {
  const list = $("attList");
  if (!list) return;
  if (!S.attachments.length) {
    list.innerHTML = `<div class="att-empty">${esc(t("att_empty"))}</div>`;
    return;
  }
  list.innerHTML = S.attachments.map((a, i) => `<div class="att-row">
      <span class="att-name" title="${esc(a.name)}">📎 ${esc(a.name)}</span>
      <span class="att-size">${esc(fmtSize(a.size))}</span>
      <button class="glass-btn small" type="button" data-att-open="${i}">${esc(t("btn_open"))}</button>
      <button class="glass-btn small ghost" type="button" data-att-remove="${i}">${esc(t("btn_remove"))}</button>
    </div>`).join("");
  list.querySelectorAll("[data-att-open]").forEach((btn) => {
    btn.addEventListener("click", () => saveAttachment(Number(btn.dataset.attOpen)));
  });
  list.querySelectorAll("[data-att-remove]").forEach((btn) => {
    btn.addEventListener("click", () => {
      S.attachments.splice(Number(btn.dataset.attRemove), 1);
      renderAttachments();
      setStatus(t("status_attachment_removed"), true);
    });
  });
}

async function addAttachment() {
  try {
    const res = await api.pick_attachment();
    if (!res || res.cancelled) return;
    if (res.error) { setStatus(res.error, false); return; }
    if (res.ok && res.attachment) {
      const total = S.attachments.reduce((sum, a) => sum + Number(a.size || 0), 0) + Number(res.attachment.size || 0);
      if (total > 25 * 1024 * 1024) { setStatus(t("att_total_too_big"), false); return; }
      S.attachments.push(res.attachment);
      renderAttachments();
      setStatus(t("status_attachment_added"), true);
    }
  } catch (err) { setStatus(String(err), false); }
}

async function saveAttachment(index) {
  const att = S.attachments[index];
  if (!att) return;
  try {
    const res = await api.save_attachment(att.name, att.data);
    if (!res || res.cancelled) return;
    if (res.error) { setStatus(res.error, false); return; }
    toast(res.status || t("status_attachment_saved"));
  } catch (err) { setStatus(String(err), false); }
}

/* ---------- save / delete / auto-type ---------- */

async function saveEntry() {
  const isNote = S.entryType === "note";
  if (isNote && !$("serviceInput").value.trim() && !$("notesInput").value.trim()) {
    setStatus(t("status_note_empty"), false);
    return;
  }
  const tags = ($("tagsInput").value || "").split(",").map((x) => x.trim()).filter(Boolean);
  const kindValue = $("kindSelect") ? ($("kindSelect").value || S.kind || "password") : (S.kind || "password");
  const payload = {
    type: kindValue,
    service: $("serviceInput").value,
    login: $("loginInput").value,
    password: $("passwordInput").value,
    url: $("urlInput").value,
    folder: $("folderInput") ? $("folderInput").value : "",
    category: $("categoryInput").value || "other",
    tags,
    totp: $("totpInput").value,
    notes: $("notesInput").value,
    attachments: S.attachments,
    favorite: $("favoriteInput").checked,
    pinned: $("pinnedInput").checked,
    is_new: S.isNew,
    index: S.selected,
  };
  try {
    const res = await api.save_entry(payload);
    if (res.error) { setStatus(res.error, false); return; }
    S.entries = res.entries;
    S.selected = res.index;
    S.isNew = false;
    const saved = S.entries[S.selected];
    S.kind = saved && KIND_IDS.includes(saved.type) ? saved.type : "password";
    S.entryType = S.kind === "note" ? "note" : "password";
    if ($("kindSelect")) $("kindSelect").value = S.kind;
    S.attachments = (saved && saved.attachments || []).map((a) => ({ ...a }));
    $("searchInput").value = "";
    $("editorTitle").textContent = S.entryType === "note" ? t("note_editor_title") : t("editor_title");
    $("editorBody").classList.toggle("note-mode", S.entryType === "note");
    $("deleteBtn").disabled = false;
    $("historyBtn").disabled = S.entryType === "note";
    $("autotypeBtn").disabled = S.entryType === "note";
    renderTagFilter();
    renderFolderFilter();
    renderAttachments();
    refreshList();
    setStatus(res.status, true);
    S.lastActivity = Date.now();
    checkReminders();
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

async function ensureReauth() {
  const msg = S.lang === "ru" ? "Подтвердите мастер-пароль для этого действия" : "Confirm your master password for this action";
  const pwd = window.prompt(msg, "");
  if (!pwd) return false;
  try {
    const res = await api.reauth(pwd);
    if (res.error) { toast(res.error); return false; }
    return true;
  } catch (err) { toast(String(err)); return false; }
}

async function deleteEntry() {
  if (S.isNew || S.selected === null) return;
  if (!(await ensureReauth())) return;
  const service = S.entries[S.selected].service || "";
  askConfirm(t("confirm_title"), t("confirm_text", { service }), async () => {
    try {
      const res = await api.delete_entry(S.selected);
      if (res.error) { setStatus(res.error, false); return; }
      S.entries = res.entries;
      if (res.trash) S.trash = res.trash;
      renderTagFilter();
      renderFolderFilter();
      if (S.entries.length) selectEntry(res.index ?? 0);
      else newEntry();
      setStatus(res.status, true);
    } catch (err) { setStatus(String(err), false); }
  });
}

async function autoTypeEntry() {
  if (S.screen !== "main") return;
  try {
    const res = await api.auto_type($("loginInput").value, $("passwordInput").value, $("totpInput").value);
    if (res && res.error) { setStatus(res.error, false); toast(res.error); return; }
    if (res && res.status) { toast(res.status); setStatus(res.status, true); }
  } catch (err) { setStatus(String(err), false); }
}

async function lockApp(auto = false) {
  try { await api.lock(); } catch (_) {}
  S.entries = [];
  S.trash = [];
  S.selected = null;
  S.isNew = true;
  S.attachments = [];
  S.user_name = "";
  showAuth("login");
  if (auto) toast(t("status_auto_locked"));
}

/* ---------- audit & history ---------- */

async function openAudit() {
  if (S.screen !== "main") return;
  $("auditModal").hidden = false;
  $("auditBody").innerHTML = `<div class="empty-list">…</div>`;
  try {
    const res = await api.audit();
    renderAudit(res);
  } catch (err) { $("auditBody").innerHTML = `<p class="error">${esc(String(err))}</p>`; }
}

function renderAudit(res) {
  const body = $("auditBody");
  if (!res || !res.total) {
    body.innerHTML = `<div class="empty-list">${esc(t("audit_empty"))}</div>`;
    return;
  }
  const stats = [
    [t("audit_total"), res.total, ""],
    [t("audit_weak"), res.weak, res.weak ? "bad" : ""],
    [t("audit_reused"), res.reused, res.reused ? "bad" : ""],
    [t("audit_old"), res.old, res.old ? "warn" : ""],
    [t("audit_score"), res.score, res.score >= 80 ? "good" : (res.score >= 50 ? "warn" : "bad")],
  ];
  const scoreClass = res.score >= 80 ? "good" : (res.score >= 50 ? "warn" : "bad");
  let html = `<div class="audit-top">
    <div class="audit-score ${scoreClass}"><span class="audit-score-num">${esc(res.score)}</span><span class="audit-score-label">${esc(t("audit_score"))}</span></div>
    <div class="audit-stats">${stats.map(([label, value, cls]) => `<div class="audit-stat ${cls}"><b>${esc(value)}</b><span>${esc(label)}</span></div>`).join("")}</div>
  </div>`;
  if (res.good) {
    html += `<div class="audit-good">✓ ${esc(t("audit_good"))}</div>`;
  } else {
    html += `<div class="audit-issues">` + res.issues.map((issue) => {
      const parts = [];
      (issue.codes || []).forEach((code) => {
        if (code === "weak") parts.push(t("audit_issue_weak"));
        else if (code === "reused") parts.push(t("audit_issue_reused", { n: issue.reuse_count || 2 }));
        else if (code === "old") parts.push(t("audit_issue_old", { days: issue.days || 180 }));
        else if (code === "short") parts.push(t("audit_issue_short"));
        else if (code === "breach") parts.push(t("audit_issue_breached", { n: issue.breach_count || 1 }));
      });
      return `<button class="audit-issue" data-index="${issue.index}" type="button">
        <span class="audit-issue-name">${esc(issue.service)}<small>${esc(issue.login || "")}</small></span>
        <span class="audit-issue-codes">${parts.map((p) => `<span class="mini-tag bad">${esc(p)}</span>`).join("")}</span>
      </button>`;
    }).join("") + `</div>`;
  }
  body.innerHTML = html;
  body.querySelectorAll(".audit-issue").forEach((btn) => {
    btn.addEventListener("click", () => {
      $("auditModal").hidden = true;
      selectEntry(Number(btn.dataset.index));
    });
  });
}

function openHistory() {
  if (S.isNew || S.selected === null) return;
  const entry = S.entries[S.selected];
  $("historySub").textContent = t("history_sub", { service: entry.service || "" });
  const history = (entry.history || []).slice().reverse();
  const list = $("historyList");
  if (!history.length) {
    list.innerHTML = `<div class="empty-list">${esc(t("history_empty"))}</div>`;
  } else {
    list.innerHTML = history.map((item, idx) => {
      let when = "";
      try { when = new Date(Number(item.at || 0) * 1000).toLocaleString(S.lang || undefined); } catch (_) { when = ""; }
      return `<div class="history-row">
        <div class="history-info">
          <code class="history-pwd">${esc(item.pwd || "")}</code>
          <span class="history-at">${esc(t("history_at", { date: when }))}</span>
        </div>
        <button class="glass-btn small" type="button" data-history-index="${idx}">${esc(t("history_restore"))}</button>
      </div>`;
    }).join("");
    list.querySelectorAll("[data-history-index]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const item = history[Number(btn.dataset.historyIndex)];
        $("passwordInput").value = item.pwd || "";
        updateStrength(item.pwd || "");
        $("historyModal").hidden = true;
        setStatus(t("status_history_restored"), true);
      });
    });
  }
  $("historyModal").hidden = false;
}

/* ---------- trash, journal, profiles, report, kit, backups ---------- */

function fmtDate(ts) {
  try { return new Date(Number(ts) * 1000).toLocaleString(S.lang || undefined); } catch (_) { return ""; }
}

async function openTrash() {
  if (S.screen !== "main") return;
  $("trashModal").hidden = false;
  await refreshTrash();
}

function renderTrash(list) {
  const box = $("trashList");
  if (!box) return;
  if (!list || !list.length) {
    box.innerHTML = `<div class="empty-list">${esc(t("trash_empty"))}</div>`;
    if ($("trashEmptyBtn")) $("trashEmptyBtn").disabled = true;
    return;
  }
  if ($("trashEmptyBtn")) $("trashEmptyBtn").disabled = false;
  box.innerHTML = list.map((item) => `<div class="history-row">
      <div class="history-info">
        <code class="history-pwd">${esc(item.service || "—")}</code>
        <span class="history-at">${esc(item.login || "")}${item.deleted_at ? " · " + esc(t("trash_deleted_at", { date: fmtDate(item.deleted_at) })) : ""}</span>
      </div>
      <div class="row-actions">
        <button class="glass-btn small" type="button" data-trash-restore="${item.index}">${esc(t("trash_restore"))}</button>
        <button class="glass-btn small danger" type="button" data-trash-purge="${item.index}">${esc(t("trash_purge"))}</button>
      </div>
    </div>`).join("");
  box.querySelectorAll("[data-trash-restore]").forEach((btn) => btn.addEventListener("click", () => restoreTrash(Number(btn.dataset.trashRestore))));
  box.querySelectorAll("[data-trash-purge]").forEach((btn) => btn.addEventListener("click", () => purgeTrash(Number(btn.dataset.trashPurge))));
}

async function refreshTrash() {
  try {
    const res = await api.trash_list();
    S.trash = Array.isArray(res) ? res : [];
    renderTrash(S.trash);
  } catch (err) { $("trashList").innerHTML = `<p class="error">${esc(String(err))}</p>`; }
}

async function restoreTrash(index) {
  try {
    const res = await api.restore_trash(index);
    if (res.error) { toast(res.error); return; }
    S.entries = res.entries || S.entries;
    S.trash = res.trash || [];
    renderTrash(S.trash);
    renderTagFilter(); renderFolderFilter(); refreshList();
    toast(res.status);
  } catch (err) { toast(String(err)); }
}

async function purgeTrash(index) {
  try {
    const res = await api.purge_trash(index);
    if (res.error) { toast(res.error); return; }
    S.trash = res.trash || [];
    renderTrash(S.trash);
    toast(res.status);
  } catch (err) { toast(String(err)); }
}

function emptyTrash() {
  if (!S.trash || !S.trash.length) return;
  askConfirm(t("confirm_trash_empty_title"), t("confirm_trash_empty_text"), async () => {
    try {
      const res = await api.empty_trash();
      if (res.error) { toast(res.error); return; }
      S.trash = [];
      renderTrash([]);
      toast(res.status);
    } catch (err) { toast(String(err)); }
  });
}

async function openJournal() {
  if (S.screen !== "main") return;
  $("journalModal").hidden = false;
  await refreshJournal();
}

function renderJournal(events) {
  const box = $("journalList");
  if (!box) return;
  if (!events || !events.length) {
    box.innerHTML = `<div class="empty-list">${esc(t("journal_empty"))}</div>`;
    return;
  }
  box.innerHTML = events.map((ev) => {
    const key = "jr_" + String(ev.kind || "");
    let label = t(key);
    if (label === key) label = String(ev.kind || "");
    const detail = ev.text ? ` · ${ev.text}` : "";
    return `<div class="journal-row">
      <span class="journal-kind${ev.kind === "login_fail" ? " bad" : ""}">${esc(label)}${esc(detail)}</span>
      <span class="history-at">${esc(fmtDate(ev.at))}</span>
    </div>`;
  }).join("");
}

async function refreshJournal() {
  try {
    const res = await api.journal(200);
    renderJournal((res && res.events) || []);
  } catch (err) { $("journalList").innerHTML = `<p class="error">${esc(String(err))}</p>`; }
}

async function clearJournal() {
  try {
    const res = await api.clear_journal();
    if (!res || res.error) { toast((res && res.error) || "error"); return; }
    renderJournal([]);
    toast(res.status);
  } catch (err) { toast(String(err)); }
}

function generatorOptions() {
  return {
    preset: $("presetSelect").value || "strong",
    length: parseInt($("lengthInput").value, 10) || 16,
    words: parseInt($("lengthInput").value, 10) || 6,
    separator: $("genSeparator") ? ($("genSeparator").value || "-") : "-",
    capitalize: $("genCapitalize") ? $("genCapitalize").checked : false,
    digits_tail: $("genDigitsTail") ? $("genDigitsTail").checked : false,
    upper: $("genUpper").checked,
    lower: $("genLower").checked,
    digits: $("genDigits").checked,
    symbols: $("genSymbols").checked,
    exclude_similar: $("genNoSimilar").checked,
  };
}

function applyGenProfile() {
  const name = $("genProfileSelect").value || "";
  const list = (S.settings && S.settings.gen_profiles) || [];
  const p = list.find((x) => x.name === name);
  if (!p) return;
  $("presetSelect").value = PRESET_IDS.includes(p.preset) ? p.preset : "strong";
  $("lengthInput").value = p.preset === "passphrase" ? String(p.words || 6) : String(p.length || 16);
  $("genUpper").checked = p.upper !== false;
  $("genLower").checked = p.lower !== false;
  $("genDigits").checked = p.digits !== false;
  $("genSymbols").checked = p.symbols !== false;
  $("genNoSimilar").checked = !!p.exclude_similar;
  if ($("genSeparator")) $("genSeparator").value = p.separator || "-";
  if ($("genCapitalize")) $("genCapitalize").checked = !!p.capitalize;
  if ($("genDigitsTail")) $("genDigitsTail").checked = !!p.digits_tail;
  syncPresetUI(false);
}

function saveGenProfile() {
  openDialog({
    title: t("gen_profile_save"), sub: t("gen_profile_label"),
    fields: [{ label: t("gen_profile_name_label"), type: "text" }],
    submit: async (v) => {
      const name = (v[0] || "").trim();
      const res = await api.save_gen_profile(name, generatorOptions());
      if (res.error) return res;
      S.settings.gen_profiles = res.gen_profiles || [];
      renderGenProfiles();
      if ($("genProfileSelect")) $("genProfileSelect").value = name;
      toast(res.status);
      return res;
    },
  });
}

async function deleteGenProfile() {
  const name = $("genProfileSelect") ? ($("genProfileSelect").value || "") : "";
  if (!name) return;
  try {
    const res = await api.delete_gen_profile(name);
    if (!res || res.error) { toast((res && res.error) || "error"); return; }
    S.settings.gen_profiles = res.gen_profiles || [];
    renderGenProfiles();
    toast(res.status);
  } catch (err) { toast(String(err)); }
}

async function importManagersFlow() {
  try {
    const path = await api.choose_import_file();
    if (!path) return;
    const res = await api.import_manager(path);
    if (!res || res.error) { toast((res && res.error) || "error"); return; }
    S.entries = res.entries || S.entries;
    renderTagFilter(); renderFolderFilter(); refreshList();
    toast(res.status || "OK");
  } catch (err) { toast(String(err)); }
}

async function exportAuditReport() {
  try {
    const path = await api.choose_report_path();
    if (!path) return;
    const res = await api.export_audit_report(path);
    if (!res || res.error) { toast((res && res.error) || "error"); return; }
    toast(res.status || "OK");
  } catch (err) { toast(String(err)); }
}

async function exportEmergencyKit() {
  try {
    const path = await api.choose_kit_path();
    if (!path) return;
    const res = await api.export_emergency_kit(path);
    if (!res || res.error) { toast((res && res.error) || "error"); return; }
    toast(res.status || "OK");
  } catch (err) { toast(String(err)); }
}

async function loadBackups() {
  const box = $("backupsList");
  if (!box) return;
  try {
    const res = await api.backups_list();
    const list = (res && res.backups) || [];
    if (!list.length) { box.innerHTML = `<div class="empty-list">${esc(t("backups_empty"))}</div>`; return; }
    box.innerHTML = list.map((b) => `<div class="history-row">
        <div class="history-info">
          <code class="history-pwd">${esc(b.name)}</code>
          <span class="history-at">${esc(fmtDate(b.mtime))}</span>
        </div>
        <button class="glass-btn small" type="button" data-backup="${esc(b.name)}">${esc(t("btn_restore"))}</button>
      </div>`).join("");
    box.querySelectorAll("[data-backup]").forEach((btn) => btn.addEventListener("click", () => restoreBackup(btn.dataset.backup)));
  } catch (_) { box.innerHTML = ""; }
}

async function restoreBackup(name) {
  if (!(await ensureReauth())) return;
  askConfirm(t("btn_restore"), name, async () => {
    try {
      const res = await api.restore_backup(name);
      if (res.error) { toast(res.error); return; }
      S.entries = res.entries || [];
      S.trash = res.trash || [];
      if (res.user_name !== undefined) S.user_name = res.user_name;
      if (res.settings) S.settings = Object.assign(S.settings, res.settings);
      updateMainStrings();
      renderTagFilter(); renderFolderFilter(); refreshList();
      if (S.entries.length) selectEntry(0); else newEntry();
      toast(res.status);
    } catch (err) { toast(String(err)); }
  });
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
      updateStrength($("passwordInput").value);
      if (S.settingsOpen) renderSettings();
      updateTotp();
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
  fillSettingsUI();
}

function fillSettingsUI() {
  if (!$("setAutoLock")) return;
  S.fillingSettings = true;
  $("setAutoLock").value = S.settings.auto_lock_minutes ?? 5;
  $("setClipboard").value = S.settings.clipboard_seconds ?? 20;
  $("setReminders").value = S.settings.password_reminder_days ?? 90;
  $("setTray").checked = S.settings.close_to_tray !== false;
  $("setHotkeys").checked = S.settings.hotkeys_enabled !== false;
  if ($("setAutostart")) $("setAutostart").checked = !!S.settings.autostart;
  const hk = S.settings.hotkeys || {};
  if ($("hkToggle")) $("hkToggle").value = hk.toggle || "Ctrl+Alt+M";
  if ($("hkLock")) $("hkLock").value = hk.lock || "Ctrl+Alt+L";
  if ($("hkAutotype")) $("hkAutotype").value = hk.autotype || "Ctrl+Alt+A";
  if ($("hkSearch")) $("hkSearch").value = hk.search || "Ctrl+Alt+F";
  renderGenProfiles();
  loadBackups();
  if ($("syncMode")) {
    renderSyncModeOptions();
    $("syncMode").value = S.settings.sync_mode || "off";
    $("syncPath").value = S.settings.sync_path || "";
    $("syncUser").value = S.settings.sync_user || "";
    $("syncPass").value = "";
    $("syncPass").placeholder = S.settings.has_sync_password ? "••••••••" : "";
    $("syncAuto").checked = !!S.settings.sync_auto;
    updateSyncFieldsState();
  }
  S.fillingSettings = false;
}

async function saveSettingsFromUI() {
  if (S.fillingSettings) return;
  const payload = {
    auto_lock_minutes: Math.max(0, Math.min(120, parseInt($("setAutoLock").value, 10) || 0)),
    clipboard_seconds: Math.max(0, Math.min(120, parseInt($("setClipboard").value, 10) || 0)),
    password_reminder_days: Math.max(0, Math.min(3650, parseInt($("setReminders").value, 10) || 0)),
    close_to_tray: $("setTray").checked,
    hotkeys_enabled: $("setHotkeys").checked,
    autostart: $("setAutostart") ? $("setAutostart").checked : false,
    hotkeys: {
      toggle: $("hkToggle") ? $("hkToggle").value.trim() : ((S.settings.hotkeys && S.settings.hotkeys.toggle) || "Ctrl+Alt+M"),
      lock: $("hkLock") ? $("hkLock").value.trim() : ((S.settings.hotkeys && S.settings.hotkeys.lock) || "Ctrl+Alt+L"),
      autotype: $("hkAutotype") ? $("hkAutotype").value.trim() : ((S.settings.hotkeys && S.settings.hotkeys.autotype) || "Ctrl+Alt+A"),
      search: $("hkSearch") ? $("hkSearch").value.trim() : ((S.settings.hotkeys && S.settings.hotkeys.search) || "Ctrl+Alt+F"),
    },
    sync_mode: $("syncMode") ? $("syncMode").value : "off",
    sync_path: $("syncPath") ? $("syncPath").value.trim() : "",
    sync_user: $("syncUser") ? $("syncUser").value.trim() : "",
    sync_password: $("syncPass") ? $("syncPass").value : "",
    sync_auto: $("syncAuto") ? $("syncAuto").checked : false,
  };
  try {
    const res = await api.update_settings(payload);
    if (res && res.ok) {
      S.settings = res.settings;
      fillSettingsUI();
      S.lastActivity = Date.now();
      toast(res.status || t("status_settings_saved"));
    } else if (res && res.error) {
      toast(res.error);
    }
  } catch (err) { toast(String(err)); }
}

async function chooseSyncFolder() {
  try {
    const path = await api.choose_sync_folder();
    if (!path) return;
    $("syncPath").value = path;
    $("syncMode").value = "folder";
    updateSyncFieldsState();
    await saveSettingsFromUI();
  } catch (err) { toast(String(err)); }
}

async function syncNow() {
  try {
    const res = await api.sync_now();
    if (!res || res.error) {
      const msg = (res && res.error) || "error";
      toast(t("sync_error", { err: msg }));
      return;
    }
    if (res.user_name !== undefined) S.user_name = res.user_name;
    if (res.settings) S.settings = Object.assign(S.settings, res.settings);
    if (res.entries) {
      S.entries = res.entries;
      renderTagFilter();
      if (S.entries.length) selectEntry(S.selected !== null ? Math.min(S.selected, S.entries.length - 1) : 0);
      else newEntry();
      refreshList();
    }
    if (res.user_name !== undefined || res.settings) updateMainStrings();
    toast(t("sync_done", { action: res.status || res.action || "" }));
  } catch (err) { toast(String(err)); }
}

async function importCsvFlow() {
  try {
    const path = await api.choose_csv_path();
    if (!path) return;
    const res = await api.import_csv(path);
    if (!res || res.error) { toast((res && res.error) || "error"); return; }
    S.entries = res.entries || S.entries;
    renderTagFilter();
    refreshList();
    toast(res.status || "OK");
  } catch (err) { toast(String(err)); }
}

async function checkReminders() {
  if (S.screen !== "main") return;
  try {
    const list = await api.reminders();
    if (Array.isArray(list) && list.length) {
      toast(t("reminders_toast", { n: list.length }));
      setStatus(t("reminders_toast", { n: list.length }), true);
    }
  } catch (_) {}
}

function checkBreaches() {
  askConfirm(t("hibp_warning_title"), t("hibp_warning_text"), runBreachCheck);
}

async function runBreachCheck() {
  const btn = $("breachBtn"), out = $("breachResult");
  if (btn) btn.disabled = true;
  if (out) out.textContent = t("breach_checking");
  try {
    const res = await api.breach_check();
    if (res && res.error) {
      if (out) out.textContent = t("breach_error", { err: res.error });
      return;
    }
    if (out) out.textContent = t("breach_result", { checked: res.checked, breached: res.breached });
    if (res.issues && res.issues.length) {
      const extra = document.createElement("div");
      extra.className = "breach-issues";
      extra.innerHTML = res.issues.map((it) => `<div class="breach-issue"><b>${esc(it.service)}</b> <span>${esc(it.login || "")}</span> <span class="mini-tag bad">${esc(t("audit_issue_breached", { n: it.count }))}</span></div>`).join("");
      const auditBody = $("auditBody");
      if (auditBody) auditBody.prepend(extra);
    }
  } catch (err) {
    if (out) out.textContent = t("breach_error", { err: String(err) });
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function openUrl() {
  const url = ($("urlInput").value || "").trim();
  if (!url) return;
  try {
    const res = await api.open_url(url);
    if (res && res.error) toast(res.error);
  } catch (err) { toast(String(err)); }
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
  if (!(await ensureReauth())) return;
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
          if (S.screen === "main") {
            renderTagFilter();
            refreshList();
          }
          toast(res.status);
        }
        return res;
      },
    });
  } catch (err) { toast(String(err)); }
}

/* ---------- inactivity auto-lock & global actions ---------- */

function markActivity() {
  if (S.screen === "main") S.lastActivity = Date.now();
}

let autoLockBusy = false;
async function checkAutoLock() {
  if (S.screen !== "main" || autoLockBusy) return;
  const minutes = Number(S.settings.auto_lock_minutes || 0);
  if (minutes <= 0) return;
  const localIdle = (Date.now() - S.lastActivity) / 1000;
  let systemIdle = 0;
  if (localIdle <= minutes * 60) {
    autoLockBusy = true;
    try { systemIdle = Number(await api.system_idle_seconds() || 0); } catch (_) { systemIdle = 0; }
    autoLockBusy = false;
  }
  if (localIdle > minutes * 60 || systemIdle > minutes * 60) {
    autoLockBusy = true;
    await lockApp(true);
    autoLockBusy = false;
  }
}

window.__externalAction = async function (action) {
  if (action === "lock") {
    S.entries = [];
    S.selected = null;
    S.isNew = true;
    S.attachments = [];
    showAuth("login");
  } else if (action === "autotype") {
    if (S.screen === "main") await autoTypeEntry();
  } else if (action === "search") {
    if (S.screen === "main") {
      const input = $("searchInput");
      if (input) { input.focus(); input.select(); }
    }
  }
};

/* ---------- wiring ---------- */

function bindEvents() {
  $("langBtn").addEventListener("click", (e) => { e.stopPropagation(); openLangPopover($("langBtn")); });
  $("settingsLangBtn").addEventListener("click", (e) => { e.stopPropagation(); openLangPopover($("settingsLangBtn")); });
  $("langSearch").addEventListener("input", (e) => renderLangList(e.target.value));
  $("langPopover").addEventListener("click", (e) => e.stopPropagation());

  $("themeToggle").addEventListener("click", toggleTheme);
  $("winMin").addEventListener("click", () => api.minimize());
  $("winMax").addEventListener("click", () => api.toggle_maximize());
  $("winClose").addEventListener("click", async () => { try { await api.close(); } catch (_) {} });

  $("settingsBtn").addEventListener("click", openSettings);
  $("lockBtn").addEventListener("click", () => lockApp(false));
  $("settingsClose").addEventListener("click", closeSettings);
  $("settingsLockBtn").addEventListener("click", async () => { closeSettings(); await lockApp(false); });
  $("newYearBtn").addEventListener("click", toggleNewYear);
  $("changeMasterBtn").addEventListener("click", changeMaster);
  $("exportBtn").addEventListener("click", exportVault);
  $("importBtn").addEventListener("click", importVault);

  $("journalBtn").addEventListener("click", openJournal);
  $("trashBtn").addEventListener("click", openTrash);
  $("journalClose").addEventListener("click", () => { $("journalModal").hidden = true; });
  $("trashClose").addEventListener("click", () => { $("trashModal").hidden = true; });
  $("journalClearBtn").addEventListener("click", clearJournal);
  $("trashEmptyBtn").addEventListener("click", emptyTrash);
  $("reportBtn").addEventListener("click", exportAuditReport);
  $("importOtherBtn").addEventListener("click", importManagersFlow);
  $("emergencyKitBtn").addEventListener("click", exportEmergencyKit);
  $("genProfileSelect").addEventListener("change", applyGenProfile);
  $("genProfileSaveBtn").addEventListener("click", saveGenProfile);
  $("genProfileDeleteBtn").addEventListener("click", deleteGenProfile);
  $("auditModal").addEventListener("click", (e) => { if (e.target.id === "auditModal") $("auditModal").hidden = true; });
  $("journalModal").addEventListener("click", (e) => { if (e.target.id === "journalModal") $("journalModal").hidden = true; });
  $("trashModal").addEventListener("click", (e) => { if (e.target.id === "trashModal") $("trashModal").hidden = true; });
  $("auditBtn").addEventListener("click", openAudit);
  $("auditClose").addEventListener("click", () => { $("auditModal").hidden = true; $("breachResult").textContent = ""; });
  $("breachBtn").addEventListener("click", checkBreaches);
  $("templateCreateBtn").addEventListener("click", createFromTemplate);
  $("openUrlBtn").addEventListener("click", openUrl);
  $("chooseSyncFolderBtn").addEventListener("click", chooseSyncFolder);
  $("syncNowBtn").addEventListener("click", syncNow);
  $("importCsvBtn").addEventListener("click", importCsvFlow);
  $("syncMode").addEventListener("change", () => { updateSyncFieldsState(); saveSettingsFromUI(); });
  $("historyClose").addEventListener("click", () => { $("historyModal").hidden = true; });
  $("auditModal").addEventListener("click", (e) => { if (e.target.id === "auditModal") $("auditModal").hidden = true; });
  $("historyModal").addEventListener("click", (e) => { if (e.target.id === "historyModal") $("historyModal").hidden = true; });

  $("searchInput").addEventListener("input", refreshList);
  $("categoryFilter").addEventListener("change", refreshList);
  $("tagFilter").addEventListener("change", refreshList);
  if ($("folderFilter")) $("folderFilter").addEventListener("change", refreshList);
  if ($("breachFilter")) $("breachFilter").addEventListener("change", refreshList);
  if ($("sortSelect")) $("sortSelect").addEventListener("change", refreshList);
  $("newBtn").addEventListener("click", () => newEntry());
  $("saveBtn").addEventListener("click", saveEntry);
  $("deleteBtn").addEventListener("click", deleteEntry);
  $("generateBtn").addEventListener("click", generatePassword);
  $("copyBtn").addEventListener("click", copyPassword);
  $("autotypeBtn").addEventListener("click", autoTypeEntry);
  $("historyBtn").addEventListener("click", openHistory);
  $("addAttBtn").addEventListener("click", addAttachment);
  $("totpCopyBtn").addEventListener("click", copyTotp);
  $("totpInput").addEventListener("input", updateTotp);
  $("presetSelect").addEventListener("change", () => syncPresetUI(true));
  $("showPwd").addEventListener("change", (e) => {
    $("passwordInput").type = e.target.checked ? "text" : "password";
  });
  $("passwordInput").addEventListener("input", (e) => updateStrength(e.target.value));

  ["setAutoLock", "setClipboard", "setReminders", "setTray", "setHotkeys", "setAutostart", "hkToggle", "hkLock", "hkAutotype", "hkSearch", "syncPath", "syncUser", "syncPass", "syncAuto"].forEach((id) => {
    if ($(id)) $(id).addEventListener("change", saveSettingsFromUI);
  });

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

  ["mousemove", "mousedown", "keydown", "wheel", "touchstart", "input"].forEach((ev) => {
    document.addEventListener(ev, markActivity, true);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      $("langPopover").hidden = true;
      $("serviceDrop").hidden = true;
      $("dialogModal").hidden = true;
      $("confirmModal").hidden = true;
      $("auditModal").hidden = true;
      $("historyModal").hidden = true;
      $("trashModal").hidden = true;
      $("journalModal").hidden = true;
      if (S.settingsOpen) closeSettings();
      return;
    }
    if (S.screen !== "main") return;
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && !e.shiftKey && e.key.toLowerCase() === "s") {
      e.preventDefault(); saveEntry();
    } else if (ctrl && !e.shiftKey && e.key.toLowerCase() === "f") {
      e.preventDefault(); $("searchInput").focus(); $("searchInput").select();
    } else if (ctrl && !e.shiftKey && e.key.toLowerCase() === "n") {
      e.preventDefault(); newEntry();
    } else if (ctrl && !e.shiftKey && e.key.toLowerCase() === "g") {
      e.preventDefault(); generatePassword();
    } else if (ctrl && e.shiftKey && e.key.toLowerCase() === "c") {
      e.preventDefault(); copyPassword();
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
  S.categories = boot.categories || CATEGORY_IDS;
  S.settings = Object.assign({
    auto_lock_minutes: 5, clipboard_seconds: 15, close_to_tray: true, hotkeys_enabled: true,
    autostart: false,
    hotkeys: { toggle: "Ctrl+Alt+M", lock: "Ctrl+Alt+L", autotype: "Ctrl+Alt+A", search: "Ctrl+Alt+F" },
    gen_profiles: [],
  }, boot.settings || {});
  S.theme = boot.theme;
  S.new_year = boot.new_year;
  S.user_name = boot.user_name;
  S.has_vault = boot.has_vault;
  const current = S.themes.find((th) => th.id === S.theme) || S.themes[0];
  if (current) applyPalette(current.palette, current.base);
  refreshLangLabel();
  applyStaticStrings();
  renderNewYear();
  renderCategoryOptions();
  renderPresetOptions();
  renderTemplateOptions();
  renderSyncModeOptions();
  fillSettingsUI();
  document.documentElement.dir = ["ar", "he", "fa", "ur"].includes(S.lang) ? "rtl" : "ltr";
  if (S.has_vault) showAuth("login");
  else if (!S.user_name) showAuth("name");
  else showAuth("create");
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
document.addEventListener("DOMContentLoaded", () => {
  setTimeout(startApp, 80);
  setInterval(updateTotp, 1000);
  setInterval(checkAutoLock, 5000);
});
window.addEventListener("blur", () => document.body.classList.add("privacy-blur"));
window.addEventListener("focus", () => document.body.classList.remove("privacy-blur"));
document.addEventListener("visibilitychange", () => {
  document.body.classList.toggle("privacy-blur", !!document.hidden);
});
setInterval(startApp, 120);

function setupFactorButton() {
  const body = document.querySelector("#settingsModal .modal-body");
  if (!body || document.getElementById("factorBtn")) return;
  const btn = document.createElement("button");
  btn.id = "factorBtn";
  btn.type = "button";
  btn.className = "glass-btn small";
  btn.style.margin = "8px 0";
  btn.textContent = S.lang === "ru" ? "Включить ключевой файл + коды" : "Enable keyfile + recovery codes";
  btn.addEventListener("click", async () => {
    try {
      const path = await api.choose_keyfile_path();
      if (!path) return;
      const res = await api.enable_second_factor(path);
      if (res.error) { toast(res.error); return; }
      window.alert((S.lang === "ru" ? "Сохраните коды восстановления (нужны любые 2 из 3):" : "Save recovery codes (any 2 of 3 required):") + "\n\n" + (res.codes || []).join("\n") + "\n\n" + path);
      toast(res.status || "OK");
    } catch (err) { toast(String(err)); }
  });
  body.appendChild(btn);
}
const _origBindEvents = typeof bindEvents === "function" ? bindEvents : null;

const _factorObserver = new MutationObserver(() => { if (!document.getElementById("settingsModal").hidden) setupFactorButton(); });
_factorObserver.observe(document.documentElement, { subtree: true, attributes: true, attributeFilter: ["hidden"] });


/* ---------- авто-смена раскладки внутри MultiPass (Ctrl+Alt+T) ---------- */

const RU_TO_EN_LAYOUT = {
  "ё": "`", "й": "q", "ц": "w", "у": "e", "к": "r", "е": "t", "н": "y", "г": "u",
  "ш": "i", "щ": "o", "з": "p", "х": "[", "ъ": "]", "ф": "a", "ы": "s", "в": "d",
  "а": "f", "п": "g", "р": "h", "о": "j", "л": "k", "д": "l", "ж": ";", "э": "'",
  "я": "z", "ч": "x", "с": "c", "м": "v", "и": "b", "т": "n", "ь": "m", "б": ",",
  "ю": ".", ".": "/",
};
const EN_TO_RU_LAYOUT = {};
Object.keys(RU_TO_EN_LAYOUT).forEach((k) => {
  const v = RU_TO_EN_LAYOUT[k];
  if (v && !(v in EN_TO_RU_LAYOUT)) EN_TO_RU_LAYOUT[v] = k;
});
EN_TO_RU_LAYOUT["`"] = "ё";
EN_TO_RU_LAYOUT["["] = "х";
EN_TO_RU_LAYOUT["]"] = "ъ";
EN_TO_RU_LAYOUT[";"] = "ж";
EN_TO_RU_LAYOUT["'"] = "э";
EN_TO_RU_LAYOUT[","] = "б";
EN_TO_RU_LAYOUT["."] = "ю";
EN_TO_RU_LAYOUT["/"] = ".";

function convertLayoutText(text) {
  const src = String(text || "");
  if (!src) return src;
  const hasCyrillic = /[а-яё]/i.test(src);
  const map = hasCyrillic ? RU_TO_EN_LAYOUT : EN_TO_RU_LAYOUT;
  let out = "";
  for (const ch of src) {
    const low = ch.toLowerCase();
    if (Object.prototype.hasOwnProperty.call(map, low)) {
      const mapped = map[low];
      out += (ch !== low ? mapped.toUpperCase() : mapped);
    } else {
      out += ch;
    }
  }
  return out;
}

function convertActiveInputLayout() {
  const el = document.activeElement;
  if (!el || !(el.tagName === "INPUT" || el.tagName === "TEXTAREA")) return false;
  if (el.type === "password" || el.disabled || el.readOnly) return false;
  const value = String(el.value || "");
  let start = typeof el.selectionStart === "number" ? el.selectionStart : value.length;
  let end = typeof el.selectionEnd === "number" ? el.selectionEnd : value.length;
  const hasSelection = start !== end;
  if (!hasSelection) { start = 0; end = value.length; }
  const segment = value.slice(start, end);
  const converted = convertLayoutText(segment);
  if (converted === segment) return false;
  el.value = value.slice(0, start) + converted + value.slice(end);
  const pos = start + converted.length;
  try { el.setSelectionRange(pos, pos); } catch (_) {}
  el.dispatchEvent(new Event("input", { bubbles: true }));
  if (typeof toast === "function") {
    toast(S.lang === "ru" ? "Раскладка исправлена" : "Layout converted");
  }
  return true;
}

document.addEventListener("keydown", (e) => {
  if (!(e.ctrlKey && e.altKey && !e.shiftKey && (e.code === "KeyT" || String(e.key).toLowerCase() === "t"))) return;
  if (convertActiveInputLayout()) e.preventDefault();
});
