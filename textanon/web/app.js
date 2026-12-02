// Text Anonymizer -- review screen. Plain JS, no build step.
// Name, logo, texts and colours come from /api/brand (TEXTANON_BRAND_DIR), the types it
// hides from the active profile (TEXTANON_PROFILE).
"use strict";

const T = {
  ja: {
    tagline: "文書の匿名化 · オープンソース", title: "AIや社外に渡す前に、文書の個人情報をマスキング",
    intro: "ファイルやフォルダをアップロードすると、人名・会社名・住所・電話/FAX・メール・年齢などを検出して黒塗りします。元の文書と並べてページごとに確認し、必要なら範囲を追加して、マスク済みPDF、またはAIにそのまま渡せるMarkdown/JSONでダウンロードできます。すべて自分のサーバーで動きます。",
    dropTitle: "ここにファイルまたはフォルダをドロップ", dropSub: "PDF・画像・Word・Excel・PowerPoint・メール（.msg/.eml）・テキスト",
    chooseFiles: "ファイルを選択", chooseFolder: "フォルダを選択", hides: "マスク対象:",
    t_person: "人名", t_company: "会社名", t_shipyard: "造船所", t_ship: "船名・船番", t_address: "住所",
    t_phone: "電話・FAX", t_email: "メール", t_age: "年齢", t_id: "ID番号", t_name: "宛名", t_manual: "手動", t_region: "手動（範囲）",
    keeps: "（日付・型式・数値は残します）", recent: "最近のファイル", none: "まだありません",
    h1: "アップロード", h1s: "PDF・Office・メール・スキャン画像。フォルダごとでも。",
    h2: "確認", h2s: "元の文書と並べて確認。クリックで解除、ドラッグで追加。",
    h3: "書き出し", h3s: "マスク済みPDF、またはLLM・RAG用のMarkdown / JSON。",
    f_open: "オープンソース", f_api: "API", f_license: "ライセンス",
    back: "← 戻る", maskedName: "マスク後のファイル名:", download: "ダウンロード",
    v_pages: "ページ", v_text: "テキスト（AI用）", open: "別ウィンドウで開く",
    openOrig: "元の文書（別ウィンドウ）", openMasked: "マスク後（別ウィンドウ）", openBoth: "左右比較（別ウィンドウ）",
    openPdf: "マスク済みPDF（ブラウザで表示）", openText: "AI用テキスト（別ウィンドウ）",
    d_pdf: "マスク済みPDF", d_pdf_s: "印刷・共有用", d_md: "Markdown（AI用）", d_md_s: "LLM・RAGにそのまま渡せるテキスト",
    d_json: "JSON（AI用）", d_json_s: "ページ別テキスト・チャンク・マスク一覧",
    textHint: "マスク済みの本文です（名前は [PERSON 1] などのラベル）。LLMやRAGにそのまま渡せます。元の名前は含まれません。",
    copy: "コピー", copied: "コピーしました", popOrig: "このページ（元）を別ウィンドウで開く", popMasked: "このページ（マスク後）を別ウィンドウで開く",
    o_pdf: "黒塗りした文書", o_md: "AIにそのまま渡せる本文", o_json: "ページ・チャンク付き", o_api: "エージェント・自動化用",
    original: "元の文書", masked: "マスク後", hidden: "マスクした項目",
    sideHint: "スイッチでオン/オフ。項目をクリックすると該当箇所へ移動します。",
    drawHint: "元の文書上をドラッグすると、その範囲を追加でマスクします（同じ文字は他のページでも自動でマスク）。枠をクリックするとその1か所だけ解除/再マスクします。",
    s_reading: "読み取り", s_finding: "検出", s_masking: "マスク", s_checking: "確認",
    queued: "順番待ち", running: "処理中", done: "完了", error: "エラー",
    pages: (n) => `${n}ページ`, places: (n) => `${n}か所`,
    leaks: (n) => `確認で ${n} 件、マスク後も読める箇所が見つかりました。該当ページを確認し、範囲を追加してください。`,
    added: (t, n) => t ? `「${t}」を ${n} か所マスクしました` : `範囲をマスクしました`,
    uploaded: (n) => `${n} 件のファイルを処理しています`, unsupported: (n) => `対応していない形式のため ${n} 件をスキップしました`,
    failed: "処理できませんでした", theme: "表示切替",
    authIntro: "メールアドレスとパスワードでサインインしてください。初めての方はアカウントを作成できます。",
    signIn: "サインイン", signUp: "アカウント作成", signOut: "サインアウト", f_name: "お名前", f_email: "メールアドレス",
    f_password: "パスワード", f_login: "ユーザー名またはメールアドレス", createAccount: "アカウントを作成",
    pwHint: (n) => `${n}文字以上。メールアドレスの@より前の部分は含めないでください。`,
    withProvider: (p) => `${p}のアカウントでサインイン`, orProvider: "または",
    providerNote: (p) => `${p}のユーザー名（またはメールアドレス）とパスワードを入力してください。${p}にサインイン済みのブラウザでは自動でサインインします。`,
    backToAccount: "← このアプリのアカウントでサインイン", signedInVia: (p) => `${p}でサインイン`,
    e_bad_credentials: "メールアドレスまたはパスワードが違います。", e_email_taken: "このメールアドレスのアカウントはすでにあります。サインインしてください。",
    e_weak_password: "パスワードが短すぎるか、メールアドレスを含んでいます。", e_bad_email: "メールアドレスの形式が正しくありません。",
    e_name_required: "お名前を入力してください。", e_email_domain: "このメールアドレスのドメインでは登録できません。",
    e_signup_closed: "現在、新しいアカウントは作成できません。", e_locked: "失敗が続いたため、しばらくお待ちください（5分）。",
    e_provider_down: "接続先のサービスに接続できません。しばらくしてからお試しください。", e_csrf: "ページを再読み込みしてください。",
    sets: "確認ラウンド", results: "結果をCSVで", all: "すべて", v_unchecked: "未確認", v_ok: "OK", v_missed: "見落としあり", v_over: "消しすぎ",
    verdictQ: "このファイルの確認結果:", nextUnchecked: "次の未確認 →", notePh: "メモ（例: 2ページ目の担当者名が残っている）",
    setProgress: (d, n) => `処理済み ${d}/${n}`, checked: (c, n) => `確認済み ${c}/${n}`, allChecked: "すべて確認しました",
    filesN: (n) => `${n}ファイル`, inSet: (name, i, n) => `${name} · ${i}/${n}`,
  },
  en: {
    tagline: "Open-source document anonymizer", title: "Mask personal details before documents go to an AI, or anywhere else",
    intro: "Upload files or a folder: names of people and companies, addresses, phone/fax numbers, e-mails, ages and more are found and blacked out. Review every page next to the original, mask more areas if needed, then download the masked PDF or LLM-ready Markdown / JSON. It all runs on your own machine.",
    dropTitle: "Drop files or a folder here", dropSub: "PDF, images, Word, Excel, PowerPoint, e-mail (.msg/.eml), text",
    chooseFiles: "Choose files", chooseFolder: "Choose a folder", hides: "Hides:",
    t_person: "People", t_company: "Companies", t_shipyard: "Shipyards", t_ship: "Ships / hull no.", t_address: "Addresses",
    t_phone: "Phone / fax", t_email: "E-mail", t_age: "Ages", t_id: "ID numbers", t_name: "Addressees", t_manual: "Manual", t_region: "Manual (area)",
    keeps: "(dates, model codes and values stay)", recent: "Recent files", none: "Nothing yet",
    h1: "Upload", h1s: "PDF, Office, e-mail, scans. A whole folder at once.",
    h2: "Review", h2s: "Side by side with the original. Click to unmask, drag to mask more.",
    h3: "Export", h3s: "A masked PDF, or Markdown / JSON ready for your LLM or RAG.",
    f_open: "open source", f_api: "API", f_license: "license",
    back: "← Back", maskedName: "Masked file name:", download: "Download",
    v_pages: "Pages", v_text: "Text (for AI)", open: "Open in new window",
    openOrig: "Original (new window)", openMasked: "Masked (new window)", openBoth: "Side by side (new window)",
    openPdf: "Masked PDF (in the browser)", openText: "AI-ready text (new window)",
    d_pdf: "Masked PDF", d_pdf_s: "to print or share", d_md: "Markdown (for AI)", d_md_s: "text ready for an LLM or RAG",
    d_json: "JSON (for AI)", d_json_s: "page texts, chunks, what was hidden",
    textHint: "The masked text (names are labels like [PERSON 1]); ready for an LLM or RAG. It never contains the original names.",
    copy: "Copy", copied: "Copied", popOrig: "Open this original page in a new window", popMasked: "Open this masked page in a new window",
    o_pdf: "the blacked-out document", o_md: "text ready for an LLM", o_json: "with pages and chunks", o_api: "for agents and automation",
    original: "Original", masked: "Masked", hidden: "What was hidden",
    sideHint: "Switch an item off or on. Click an item to jump to it.",
    drawHint: "Drag on the original to mask an extra area (the same text is masked on every page). Click a box to unmask or re-mask just that spot.",
    s_reading: "Reading", s_finding: "Finding", s_masking: "Masking", s_checking: "Checking",
    queued: "Queued", running: "Working", done: "Done", error: "Error",
    pages: (n) => `${n} page${n === 1 ? "" : "s"}`, places: (n) => `${n}×`,
    leaks: (n) => `The check found ${n} place(s) still readable after masking. Look at those pages and draw a box over them.`,
    added: (t, n) => t ? `Masked “${t}” in ${n} place${n === 1 ? "" : "s"}` : `Masked the area`,
    uploaded: (n) => `Working on ${n} file(s)`, unsupported: (n) => `Skipped ${n} file(s) of a type not supported yet`,
    failed: "Could not process it", theme: "Theme",
    authIntro: "Sign in with your e-mail and password. New here? Create an account.",
    signIn: "Sign in", signUp: "Create account", signOut: "Sign out", f_name: "Name", f_email: "E-mail",
    f_password: "Password", f_login: "User name or e-mail", createAccount: "Create account",
    pwHint: (n) => `At least ${n} characters, and not the part of your e-mail before the @.`,
    withProvider: (p) => `Sign in with ${p}`, orProvider: "or",
    providerNote: (p) => `Enter your ${p} user name (or e-mail) and password. If this browser is signed in to ${p} already, you are signed in automatically.`,
    backToAccount: "← Sign in with an account of this app", signedInVia: (p) => `signed in with ${p}`,
    e_bad_credentials: "Wrong e-mail or password.", e_email_taken: "There is an account with this e-mail already. Sign in instead.",
    e_weak_password: "The password is too short, or contains your e-mail name.", e_bad_email: "That does not look like an e-mail address.",
    e_name_required: "Please enter your name.", e_email_domain: "Accounts with this e-mail domain cannot be created here.",
    e_signup_closed: "New accounts cannot be created at the moment.", e_locked: "Too many tries. Please wait 5 minutes.",
    e_provider_down: "Could not reach the sign-in service. Try again in a moment.", e_csrf: "Please reload the page.",
    sets: "Review rounds", results: "Results (CSV)", all: "All", v_unchecked: "Not checked", v_ok: "OK", v_missed: "Missed something", v_over: "Too much hidden",
    verdictQ: "Your check of this file:", nextUnchecked: "Next unchecked →", notePh: "Note (e.g. the staff name on page 2 is still readable)",
    setProgress: (d, n) => `processed ${d}/${n}`, checked: (c, n) => `checked ${c}/${n}`, allChecked: "All checked",
    filesN: (n) => `${n} file${n === 1 ? "" : "s"}`, inSet: (name, i, n) => `${name} · ${i}/${n}`,
  },
};
const BASE_ORDER = ["person", "name", "company", "shipyard", "ship", "address", "phone", "email", "age", "id"];
let ORDER = [...BASE_ORDER, "manual", "region"];
let brand = { profile: { types: [] } };
const STEPS = ["reading", "finding", "masking", "checking"];
let lang = "en", fmt = { extensions: [], view_dpi: 110, max_mb: 200 };
let cur = null, ver = Date.now(), poll = null, view = "pages";
const bc = "BroadcastChannel" in window ? new BroadcastChannel("textanon") : null;   // viewer windows
const openWin = (url, name) => window.open(url, name, "popup=yes,width=980,height=1100");
const $ = (s, el = document) => el.querySelector(s);
const t = (k, ...a) => {
  const v = T[lang][k] ?? T.en[k];
  if (v === undefined && k.startsWith("t_")) return k.slice(2).replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  return typeof v === "function" ? v(...a) : v ?? k;
};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opts = {}) {
  const headers = { "X-Requested-With": "textanon" };
  if (opts.body && !(opts.body instanceof FormData)) headers["Content-Type"] = "application/json";
  const r = await fetch("api/" + path, { ...opts, headers });
  if (!r.ok) {
    const detail = (await r.json().catch(() => ({}))).detail || r.status;
    if (r.status === 401 && detail === "not_signed_in" && !path.startsWith("auth/")) showAuth();
    const err = new Error(detail); err.code = detail; throw err;
  }
  return r.json();
}
function toast(msg) {
  const el = $("#toast"); el.textContent = msg; el.classList.add("show");
  clearTimeout(toast.h); toast.h = setTimeout(() => el.classList.remove("show"), 3200);
}

// ---------------------------------------------------------------- language / theme
function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach((el) => (el.textContent = t(el.dataset.t)));
  document.querySelectorAll("[data-lang]").forEach((b) => { b.classList.toggle("on", b.dataset.lang === lang); b.setAttribute("aria-checked", b.dataset.lang === lang); });
  $("#formats").textContent = fmt.extensions.join(" ") + (fmt.max_mb ? ` · ≤ ${fmt.max_mb} MB` : "");
  $("#theme").title = t("theme");
  renderHides(); renderFoot();
  if (!$("#auth").hidden) renderAuth();
  else route();
}

// ---------------------------------------------------------------- brand (name, logo, texts) + profile
async function loadBrand() {
  try { brand = await api("brand"); } catch (e) { return; }
  for (const [l, texts] of Object.entries(brand.i18n || {})) T[l] = { ...(T[l] || T.en), ...texts };
  if (brand.name) { $("#bname").textContent = brand.name; document.title = brand.name; }
  if (brand.logo) $("#logo").src = brand.logo;
  if (brand.favicon) $("#favicon").href = brand.favicon;
  const langs = brand.languages || ["en", "ja"];
  document.querySelectorAll("[data-lang]").forEach((b) => (b.hidden = !langs.includes(b.dataset.lang)));
  if (langs.length < 2) $(".top .seg").hidden = true;
  $("#how").hidden = brand.how === false;
  const types = (brand.profile && brand.profile.types) || [];
  ORDER = [...BASE_ORDER.filter((k) => types.includes(k) || k === "name"), ...types.filter((k) => !BASE_ORDER.includes(k)), "manual", "region"];
}
function renderHides() {
  const shown = ORDER.filter((k) => !["name", "manual", "region"].includes(k) && (brand.profile.types || []).includes(k));
  $("#hides").innerHTML = `<span>${esc(t("hides"))}</span>` +
    shown.map((k) => `<span class="chip ${esc(k)}">${esc(t("t_" + k))}</span>`).join("") +
    `<span class="muted">${esc(t("keeps"))}</span>`;
}
function renderFoot() {
  const c = brand.credit || { text: "Built on Text Anonymizer by Aryanacoder", url: "https://github.com/Aryanacoder/text-anonymizer" };
  // apps built on this one keep this line (see LICENSE); the built-in look links the project itself
  $("#foot").innerHTML = c.custom
    ? `<a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.text)}</a>`
    : `<span><b>Text Anonymizer</b> · ${esc(t("f_open"))}</span>
       <a href="${esc(c.url)}" target="_blank" rel="noopener">GitHub</a>
       <a href="api/docs" target="_blank" rel="noopener">${esc(t("f_api"))}</a>
       <a href="${esc(c.url)}/blob/main/LICENSE" target="_blank" rel="noopener">${esc(t("f_license"))}</a>
       <span class="muted">by Aryanacoder</span>`;
}
function applyThemeBtn() {
  const night = document.documentElement.dataset.theme === "dark";
  $("#theme").innerHTML = night
    ? '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/></svg>'
    : '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>';
  $("#theme").title = t("theme");
}
$("#theme").onclick = () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("textanon-theme", next); } catch (e) {}
  applyThemeBtn();
};
document.querySelectorAll("[data-lang]").forEach((b) => (b.onclick = () => {
  lang = b.dataset.lang; try { localStorage.setItem("textanon-lang", lang); } catch (e) {}
  applyLang();
}));

// ---------------------------------------------------------------- home: upload + recent
const supported = (name) => fmt.extensions.includes(("." + name.split(".").pop()).toLowerCase());
async function upload(files) {
  const ok = [...files].filter((f) => supported(f.name));
  if (ok.length < files.length) toast(t("unsupported", files.length - ok.length));
  if (!ok.length) return;
  $("#drop").classList.add("busy");
  const ids = [];
  try {
    for (const f of ok) {
      const fd = new FormData(); fd.append("file", f, f.name);
      ids.push((await api("jobs", { method: "POST", body: fd })).id);
    }
  } catch (e) { toast(t("failed") + ": " + e.message); }
  $("#drop").classList.remove("busy");
  if (ids.length === 1) location.hash = "#/j/" + ids[0];
  else { toast(t("uploaded", ids.length)); showHome(); }
}
$("#files").onchange = (e) => { upload(e.target.files); e.target.value = ""; };
$("#folder").onchange = (e) => { upload(e.target.files); e.target.value = ""; };
$("#pickFolder").onclick = (e) => { e.preventDefault(); e.stopPropagation(); $("#folder").click(); };
const drop = $("#drop");
drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
drop.ondragleave = () => drop.classList.remove("over");
drop.ondrop = async (e) => {
  e.preventDefault(); drop.classList.remove("over");
  const files = [];
  const walk = async (entry) => {
    if (entry.isFile) files.push(await new Promise((res) => entry.file(res)));
    else if (entry.isDirectory) {
      const rd = entry.createReader();
      let batch;
      do { batch = await new Promise((res) => rd.readEntries(res)); for (const en of batch) await walk(en); } while (batch.length);
    }
  };
  const items = [...(e.dataTransfer.items || [])].map((i) => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean);
  if (items.length) { for (const it of items) await walk(it); upload(files); }
  else upload(e.dataTransfer.files);
};

function only(id) {
  for (const m of ["#home", "#job", "#set", "#auth"]) $(m).hidden = m !== id;
}
async function showHome() {
  if (needAuth()) return;
  only("#home"); cur = null;
  clearTimeout(poll);
  let jobs = [], sets = [];
  try { [jobs, sets] = await Promise.all([api("jobs"), api("sets").catch(() => [])]); } catch (e) {}
  if ($("#home").hidden) return;                      // left the page meanwhile
  $("#sets").hidden = !sets.length;
  $("#setlist").innerHTML = sets.map((st) => {
    const checked = st.files - st.unchecked;
    return `<a class="jobrow setrow" href="#/s/${encodeURIComponent(st.name)}">
      <span class="n"><b>${esc(st.name)}</b> <span class="muted small">${t("filesN", st.files)}</span></span>
      <span class="muted small">${t("setProgress", st.done, st.files)}</span>
      <span class="meter"><span class="bar"><span style="width:${st.files ? (100 * checked) / st.files : 0}%"></span></span></span>
      <span class="muted small">${t("checked", checked, st.files)}</span>
      ${st.missed ? `<span class="vd missed">${t("v_missed")} ${st.missed}</span>` : ""}
      ${st.over ? `<span class="vd over">${t("v_over")} ${st.over}</span>` : ""}
    </a>`;
  }).join("");
  jobs = jobs.filter((j) => !j.set).slice(0, 50);
  $("#jobs").innerHTML = jobs.length ? jobs.map((j) => `
    <a class="jobrow" href="#/j/${j.id}">
      <span class="n" title="${esc(j.name)}">${esc(j.name)}</span>
      <span class="muted small">${j.pages ? t("pages", j.pages) : ""}</span>
      <span class="st ${j.status}">${t(j.status)}${j.status === "running" ? ` ${j.progress}%` : ""}</span>
    </a>`).join("") : `<p class="muted">${t("none")}</p>`;
  if (jobs.some((j) => j.status === "running" || j.status === "queued") || sets.some((x) => x.done + x.error < x.files))
    poll = setTimeout(() => !cur && !$("#home").hidden && showHome(), 3000);
}

// ---------------------------------------------------------------- review rounds
let setFilter = "", setJobs = [];
const vlabel = (j) => { const v = (j.review || {}).verdict; return `<span class="vd ${v || ""}">${t("v_" + (v || "unchecked"))}</span>`; };
async function showSet(name) {
  if (needAuth()) return;
  only("#set"); cur = null; clearTimeout(poll);
  let all = [];
  try { all = await api("jobs"); } catch (e) {}
  setJobs = all.filter((j) => j.set === name).sort((a, b) => a.name.localeCompare(b.name));
  $("#setname").textContent = name;
  $("#setcsv").href = `api/sets/${encodeURIComponent(name)}/results.csv`;
  const c = { ok: 0, missed: 0, over: 0, unchecked: 0 };
  for (const j of setJobs) c[(j.review || {}).verdict || "unchecked"]++;
  const done = setJobs.filter((j) => j.status === "done").length;
  $("#setstats").innerHTML = [["filesN", setJobs.length, ""], ["v_unchecked", c.unchecked, ""], ["v_ok", c.ok, "ok"], ["v_missed", c.missed, "missed"], ["v_over", c.over, "over"]]
    .map(([k, n, cls], i) => `<div class="stat"><b class="${cls}">${i ? n : setJobs.length}</b><span>${i ? t(k) : t("setProgress", done, setJobs.length)}</span></div>`).join("");
  document.querySelectorAll("#setfilter [data-f]").forEach((b) => b.classList.toggle("on", b.dataset.f === setFilter));
  const shown = setJobs.filter((j) => !setFilter || ((j.review || {}).verdict || "unchecked") === setFilter);
  $("#setjobs").innerHTML = shown.map((j) => `
    <a class="jobrow" href="#/j/${j.id}">
      <span class="n" title="${esc(j.name)}">${esc(j.name)}</span>
      <span class="muted small">${j.pages ? t("pages", j.pages) : ""}</span>
      <span class="st ${j.status}">${t(j.status)}${j.status === "running" ? ` ${j.progress}%` : ""}</span>
      ${vlabel(j)}
    </a>`).join("") || `<p class="muted">${t("none")}</p>`;
  if (done + setJobs.filter((j) => j.status === "error").length < setJobs.length)
    poll = setTimeout(() => !$("#set").hidden && showSet(name), 4000);
}
document.querySelectorAll("#setfilter [data-f]").forEach((b) => (b.onclick = () => { setFilter = b.dataset.f; showSet($("#setname").textContent); }));

async function renderVerdict(j) {
  $("#verdict").hidden = !j.set || j.status !== "done";
  if ($("#verdict").hidden) return;
  if (!setJobs.length || setJobs[0].set !== j.set) { try { setJobs = (await api("jobs")).filter((x) => x.set === j.set).sort((a, b) => a.name.localeCompare(b.name)); } catch (e) {} }
  const v = (j.review || {}).verdict || "";
  document.querySelectorAll("[data-v]").forEach((b) => b.classList.toggle("on", b.dataset.v === v));
  if (document.activeElement !== $("#vnote")) $("#vnote").value = (j.review || {}).note || "";
  $("#vnote").placeholder = t("notePh");
  const i = setJobs.findIndex((x) => x.id === j.id);
  $("#vset").innerHTML = `<a href="#/s/${encodeURIComponent(j.set)}">${esc(t("inSet", j.set, i + 1, setJobs.length))}</a>`;
}
async function saveVerdict(verdict) {
  if (!cur) return;
  const j = await api(`jobs/${cur.job.id}/review`, { method: "PATCH", body: JSON.stringify({ verdict, note: $("#vnote").value }) }).catch((e) => toast(t("failed") + ": " + e.message));
  if (!j) return;
  cur.job = j;
  const k = setJobs.findIndex((x) => x.id === j.id); if (k >= 0) setJobs[k] = j;
  renderVerdict(j);
}
document.querySelectorAll("[data-v]").forEach((b) => (b.onclick = () => saveVerdict(b.classList.contains("on") ? "" : b.dataset.v)));
$("#vnote").onchange = () => { const v = (cur && cur.job.review || {}).verdict; if (v) saveVerdict(v); };
$("#vnext").onclick = () => {
  const i = setJobs.findIndex((x) => x.id === (cur && cur.job.id));
  const order = [...setJobs.slice(i + 1), ...setJobs.slice(0, Math.max(i, 0))];
  const next = order.find((x) => !(x.review || {}).verdict && x.status === "done");
  if (next) location.hash = "#/j/" + next.id; else toast(t("allChecked"));
};

// ---------------------------------------------------------------- sign-in
let auth = { enabled: false, user: null, config: null, checked: false }, amode = "login", aprov = null;
const needAuth = () => { if (auth.enabled && !auth.user) { showAuth(); return true; } return false; };
function showAuth() {
  auth.user = null; renderUser();
  only("#auth"); clearTimeout(poll); cur = null;
  $("#aname").textContent = brand.name || "Text Anonymizer";
  if (brand.logo) $("#alogo").src = brand.logo;
  renderAuth();
}
function renderAuth() {
  const cfg = auth.config || { signup: true, providers: [], min_password: 8 };
  if (!cfg.signup && amode === "signup") amode = "login";
  $("#atabs").hidden = !!aprov || !cfg.signup;
  document.querySelectorAll("[data-amode]").forEach((b) => b.classList.toggle("on", b.dataset.amode === amode));
  const up = amode === "signup" && !aprov;
  $("#fname").hidden = !up;
  $("#phint").hidden = !up; $("#phint").textContent = t("pwHint", cfg.min_password || 8);
  $("#lemail").textContent = aprov ? t("f_login") : t("f_email");
  $("[name=email]").type = aprov ? "text" : "email";
  $("[name=password]").autocomplete = up ? "new-password" : "current-password";
  $("#asubmit").textContent = aprov ? t("withProvider", aprov.name) : up ? t("createAccount") : t("signIn");
  $("#pnote").hidden = !aprov; if (aprov) $("#pnote").textContent = t("providerNote", aprov.name);
  $("#aback").hidden = !aprov;
  $("#providers").innerHTML = aprov ? "" : (cfg.providers || []).map((pv) =>
    `<span class="or">${t("orProvider")}</span><button type="button" class="btn wide" data-prov="${esc(pv.id)}">${esc(t("withProvider", pv.name))}</button>`).join("");
  document.querySelectorAll("[data-prov]").forEach((b) => (b.onclick = () => { aprov = cfg.providers.find((x) => x.id === b.dataset.prov); $("#aerr").hidden = true; renderAuth(); $("[name=email]").focus(); }));
}
document.querySelectorAll("[data-amode]").forEach((b) => (b.onclick = () => { amode = b.dataset.amode; $("#aerr").hidden = true; renderAuth(); }));
$("#aback").onclick = () => { aprov = null; $("#aerr").hidden = true; renderAuth(); };
$("#aform").onsubmit = async (ev) => {
  ev.preventDefault();
  const f = new FormData($("#aform"));
  const body = { email: f.get("email"), password: f.get("password") };
  let path = "auth/login";
  if (aprov) body.provider = aprov.id;
  else if (amode === "signup") { path = "auth/signup"; body.name = f.get("name"); }
  $("#asubmit").disabled = true; $("#aerr").hidden = true;
  try {
    const r = await api(path, { method: "POST", body: JSON.stringify(body) });
    auth.user = r.user; aprov = null; $("#aform").reset(); renderUser();
    if (/^#\/(j|s)\//.test(location.hash)) route(); else { location.hash = "#/"; route(); }
  } catch (e) {
    $("#aerr").textContent = T[lang]["e_" + e.code] || T.en["e_" + e.code] || (t("failed") + ": " + e.message); $("#aerr").hidden = false;
  } finally { $("#asubmit").disabled = false; }
};
function renderUser() {
  const u = auth.user;
  $("#userMenu").hidden = !u;
  if (!u) return;
  $("#uname").textContent = u.name; $("#uname2").textContent = u.name; $("#uemail").textContent = u.email || "";
  $("#uinit").textContent = (u.name || "?").trim().slice(0, 1).toUpperCase();
  const pv = (auth.config && auth.config.providers || []).find((x) => x.id === u.source);
  $("#usource").textContent = pv ? t("signedInVia", pv.name) : "";
}
$("#signout").onclick = async () => {
  $("#userMenu").open = false;
  try { await api("auth/logout", { method: "POST", body: "{}" }); } catch (e) {}
  showAuth();
};

// ---------------------------------------------------------------- job: progress + review
async function showJob(id) {
  if (needAuth()) return;
  only("#job");
  clearTimeout(poll);
  let s;
  try { s = await api("jobs/" + id); } catch (e) { toast(t("failed")); location.hash = "#/"; return; }
  const fresh = !cur || cur.job.id !== id;
  cur = s;
  const j = s.job;
  $("#jname").textContent = j.name; $("#jname").title = j.name;
  $("#jmasked").textContent = j.masked_name || "…";
  const done = j.status === "done";
  for (const m of ["#openMenu", "#dlMenu", "#tabs"]) { $(m).classList.toggle("off", !done); if (!done && $(m).open) $(m).open = false; }
  document.querySelectorAll("[data-fmt]").forEach((a) => (a.href = done ? `api/jobs/${id}/download?format=${a.dataset.fmt}` : "#"));
  $("#jerr").hidden = j.status !== "error"; $("#jerr").textContent = t("failed") + ": " + (j.error || "");
  $("#progress").hidden = done || j.status === "error";
  $("#review").hidden = !done;
  renderVerdict(j);
  if (!done) {
    const at = STEPS.indexOf(j.step);
    $("#steps").innerHTML = STEPS.map((st, i) => `<span class="${i < at ? "done" : i === at ? "on" : ""}">${i < at ? "✓ " : ""}${t("s_" + st)}</span>`).join("");
    $("#bar").style.width = (j.progress || 0) + "%";
    $("#pstatus").textContent = `${t(j.status)} · ${j.pages ? t("pages", j.pages) : ""}`;
    if (j.status !== "error") poll = setTimeout(() => cur && cur.job.id === id && showJob(id), 1000);
    $("#counts").innerHTML = "";
    return;
  }
  $("#leaks").hidden = !(s.leaks && s.leaks.length);
  $("#leaks").textContent = t("leaks", (s.leaks || []).length);
  renderCounts(); renderEnts();
  if (fresh || !$("#pages").children.length) renderPages(); else refreshPages();
  if (fresh) setView("pages"); else if (view === "text") loadText();
}

// ---------------------------------------------------------------- views, windows, downloads
function setView(v) {
  view = v;
  document.querySelectorAll("[data-view]").forEach((b) => { b.classList.toggle("on", b.dataset.view === v); b.setAttribute("aria-selected", b.dataset.view === v); });
  $("#pagesView").hidden = v !== "pages"; $("#textView").hidden = v !== "text";
  if (v === "text") loadText();
}
async function loadText() {
  if (!cur) return;
  try { const r = await fetch(`api/jobs/${cur.job.id}/text`); $("#mdtext").textContent = await r.text(); } catch (e) {}
}
document.querySelectorAll("[data-view]").forEach((b) => (b.onclick = () => setView(b.dataset.view)));
$("#copyText").onclick = async () => { try { await navigator.clipboard.writeText($("#mdtext").textContent); toast(t("copied")); } catch (e) {} };
document.querySelectorAll("[data-open]").forEach((b) => (b.onclick = () => {
  const id = cur.job.id, k = b.dataset.open;
  if (k === "pdf") window.open(`api/jobs/${id}/masked.pdf`, "ta-pdf-" + id);
  else openWin(`viewer.html#${id}/${k}`, `ta-${k}-${id}`);
  $("#openMenu").open = false;
}));
document.querySelectorAll("[data-fmt]").forEach((a) => (a.onclick = () => ($("#dlMenu").open = false)));
document.addEventListener("click", (e) => {
  for (const m of document.querySelectorAll("details.menu[open]")) if (!m.contains(e.target)) m.open = false;
});

function renderCounts() {
  const c = {};
  for (const e of cur.entities) if (e.enabled && e.count) c[e.type] = (c[e.type] || 0) + 1;
  $("#counts").innerHTML = ORDER.filter((k) => c[k]).map((k) => `<span class="chip ${k}">${t("t_" + k)} ${c[k]}</span>`).join("");
}

function renderEnts() {
  const groups = {};
  for (const e of cur.entities) if (e.count) (groups[e.type] = groups[e.type] || []).push(e);
  $("#ents").innerHTML = ORDER.filter((k) => groups[k]).map((k) => `
    <div class="grp"><span class="chip ${k}">${t("t_" + k)}</span>
      ${groups[k].map((e) => `
        <div class="ent ${e.enabled ? "" : "off"}" data-e="${e.id}">
          <span class="lbl">${esc(e.label)}</span>
          <span class="tx" title="${esc(e.text)}">${esc(e.text || e.label)}</span>
          <span class="n">${t("places", e.count)}</span>
          <button class="switch ${e.enabled ? "on" : ""}" role="switch" aria-checked="${e.enabled}" aria-label="${esc(e.text || e.label)}" data-sw="${e.id}"></button>
        </div>`).join("")}
    </div>`).join("");
  $("#ents").onclick = async (ev) => {
    const sw = ev.target.closest("[data-sw]");
    if (sw) {
      const e = cur.entities.find((x) => x.id === +sw.dataset.sw);
      await edit(`jobs/${cur.job.id}/entities/${e.id}`, "PATCH", { enabled: !e.enabled });
      return;
    }
    const row = ev.target.closest("[data-e]");
    if (row) {
      const boxes = [...document.querySelectorAll(`.box[data-ent="${row.dataset.e}"]`)];
      if (boxes[0]) { boxes[0].scrollIntoView({ behavior: "smooth", block: "center" }); boxes.forEach((b) => { b.classList.remove("flash"); void b.offsetWidth; b.classList.add("flash"); }); }
    }
  };
}

function renderPages() {
  const n = cur.job.pages, id = cur.job.id;
  $("#pages").innerHTML = Array.from({ length: n }, (_, i) => `
    <div class="pagerow" data-p="${i}">
      <div class="pg orig"><img alt="${t("original")} ${i + 1}" src="api/jobs/${id}/img/o/${i + 1}.png" loading="lazy" /><span class="pno">${i + 1}</span><button class="pop" data-pop="o" data-n="${i + 1}" title="${t("popOrig")}" aria-label="${t("popOrig")}">⧉</button></div>
      <div class="pg"><img alt="${t("masked")} ${i + 1}" src="api/jobs/${id}/img/m/${i + 1}.png?v=${ver}" loading="lazy" /><span class="pno">${i + 1}</span><button class="pop" data-pop="m" data-n="${i + 1}" title="${t("popMasked")}" aria-label="${t("popMasked")}">⧉</button></div>
    </div>`).join("");
  document.querySelectorAll(".pop").forEach((b) => {
    b.onpointerdown = (ev) => ev.stopPropagation();
    b.onclick = (ev) => { ev.stopPropagation(); openWin(`viewer.html#${id}/${b.dataset.pop}/${b.dataset.n}`, `ta-${b.dataset.pop}-${id}`); };
  });
  document.querySelectorAll(".pg.orig").forEach((pg) => {
    const img = $("img", pg);
    const ready = () => { drawBoxes(pg); enableDraw(pg); };
    img.complete && img.naturalWidth ? ready() : (img.onload = ready);
  });
}
function refreshPages() {
  ver = Date.now();
  document.querySelectorAll(".pagerow").forEach((row) => {
    const m = row.children[1].querySelector("img");
    m.src = m.src.replace(/\?v=\d+/, "") + "?v=" + ver;
    drawBoxes(row.children[0]);
  });
}
const pagePts = (pg) => { const img = $("img", pg); const k = 72 / fmt.view_dpi; return [img.naturalWidth * k, img.naturalHeight * k]; };

function drawBoxes(pg) {
  const p = +pg.parentElement.dataset.p;
  pg.querySelectorAll(".box").forEach((b) => b.remove());
  const [W, H] = pagePts(pg);
  if (!W) return;
  const ents = Object.fromEntries(cur.entities.map((e) => [e.id, e]));
  for (const b of cur.boxes.filter((x) => x.page === p)) {
    const e = ents[b.entity] || { type: "manual", enabled: true, label: "MASK", text: "" };
    const on = b.enabled && e.enabled;
    const d = document.createElement("div");
    d.className = `box ${e.type}${on ? "" : " off"}`;
    d.dataset.ent = b.entity; d.dataset.box = b.id;
    d.title = `${e.label}${e.text ? " · " + e.text : ""}`;
    const [x0, y0, x1, y1] = b.rect;
    Object.assign(d.style, { left: (x0 / W) * 100 + "%", top: (y0 / H) * 100 + "%", width: ((x1 - x0) / W) * 100 + "%", height: ((y1 - y0) / H) * 100 + "%" });
    d.onpointerdown = (ev) => ev.stopPropagation();
    d.onclick = (ev) => { ev.stopPropagation(); edit(`jobs/${cur.job.id}/boxes/${b.id}`, "PATCH", { enabled: !b.enabled }); };
    pg.appendChild(d);
  }
}

function enableDraw(pg) {
  if (pg.dataset.draw) return;
  pg.dataset.draw = 1;
  let start = null, el = null;
  const at = (ev) => { const r = pg.getBoundingClientRect(); return [Math.min(Math.max(ev.clientX - r.left, 0), r.width) / r.width, Math.min(Math.max(ev.clientY - r.top, 0), r.height) / r.height]; };
  pg.onpointerdown = (ev) => {
    if (ev.button !== 0) return;
    start = at(ev); pg.setPointerCapture(ev.pointerId);
    el = document.createElement("div"); el.className = "drawing"; pg.appendChild(el);
  };
  pg.onpointermove = (ev) => {
    if (!start) return;
    const [x, y] = at(ev);
    Object.assign(el.style, { left: Math.min(x, start[0]) * 100 + "%", top: Math.min(y, start[1]) * 100 + "%", width: Math.abs(x - start[0]) * 100 + "%", height: Math.abs(y - start[1]) * 100 + "%" });
  };
  pg.onpointerup = async (ev) => {
    if (!start) return;
    const [x, y] = at(ev), s = start; start = null;
    const [W, H] = pagePts(pg);
    const rect = [Math.min(x, s[0]) * W, Math.min(y, s[1]) * H, Math.max(x, s[0]) * W, Math.max(y, s[1]) * H];
    if (rect[2] - rect[0] < 4 || rect[3] - rect[1] < 4) { el.remove(); return; }
    const res = await edit(`jobs/${cur.job.id}/boxes`, "POST", { page: +pg.parentElement.dataset.p, rect, everywhere: true });
    el.remove();
    if (res && res.added) toast(t("added", res.added.text, res.added.boxes));
  };
}

async function edit(path, method, body) {
  document.body.classList.add("busy");
  try {
    const s = await api(path, { method, body: JSON.stringify(body) });
    cur = s; renderCounts(); renderEnts(); refreshPages();
    if (bc) bc.postMessage({ job: s.job.id, ver });
    if (view === "text") loadText();
    $("#jmasked").textContent = s.job.masked_name || "";
    $("#leaks").hidden = !(s.leaks && s.leaks.length); $("#leaks").textContent = t("leaks", (s.leaks || []).length);
    return s;
  } catch (e) { toast(t("failed") + ": " + e.message); }
  finally { document.body.classList.remove("busy"); }
}

// ---------------------------------------------------------------- routing
function route() {
  if (!auth.checked) return;
  const m = /^#\/j\/([0-9a-f]{16})$/.exec(location.hash), st = /^#\/s\/(.+)$/.exec(location.hash);
  m ? showJob(m[1]) : st ? showSet(decodeURIComponent(st[1])) : showHome();
}
window.onhashchange = route;
(async () => {
  await loadBrand();
  lang = brand.default_lang || "en";
  try { lang = localStorage.getItem("textanon-lang") || lang; } catch (e) {}
  if (!T[lang]) lang = "en";
  try { fmt = await api("formats"); } catch (e) {}
  try {
    const [cfg, me] = await Promise.all([api("auth/config").catch(() => null), api("auth/me").catch((e) => ({ enabled: true, user: null, err: e.code }))]);
    auth = { ...auth, config: cfg, enabled: !!(me && me.enabled), user: me && me.user };
  } catch (e) {}
  auth.checked = true;
  renderUser();
  applyThemeBtn(); applyLang();
})();
