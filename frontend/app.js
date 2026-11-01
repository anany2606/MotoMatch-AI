"use strict";
// Backend URL comes from config.js (empty = same server). Set it there when packaging the mobile app.
const API = typeof window.MOTOMATCH_API === "string" && window.MOTOMATCH_API ? window.MOTOMATCH_API.replace(/\/$/, "") : (location.protocol.startsWith("http") ? "" : "http://localhost:5000");
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = { get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch { return d; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { } }, del(k) { try { localStorage.removeItem(k); } catch { } } };
const DEFAULT_CFG = { IN: { name: "India", symbol: "₹", budget: { min: 50000, max: 4000000, step: 10000, default: 200000 } }, US: { name: "USA", symbol: "$", budget: { min: 2000, max: 30000, step: 500, default: 8000 } } };
const TABS = ["auth", "hub", "find", "budgetpage", "search", "compare", "saved", "hist", "gear", "launches", "account", "insights", "admin"];
const ADMIN_TABS = ["insights", "admin"];
const isAdmin = () => !!store.get("mm_admin", false);
function applyRole() { document.querySelectorAll(".adm").forEach(e => e.hidden = !isAdmin()); }
const CATS = ["Naked", "Sports", "Cruiser", "Adventure", "Touring", "Scrambler", "Classic", "Commuter", "Scooter"];
let token = store.get("mm_token", null), mode = "login", CFG = {}, I18N = { en: {} }, cty = store.get("mm_cty", "IN"), lang = store.get("mm_lang", "en");
let cmp = store.get("mm_cmp", []), lastInputs = null, timer, seq = 0, current = "auth", histData = [], deferredPrompt = null, obStep = 0;
const known = {};
const t = k => (I18N[lang] && I18N[lang][k]) || (I18N.en && I18N.en[k]) || k;
const fmt = (n, c = cty) => money(n, c);
function toast(msg) { const el = $("toast"); el.textContent = msg; el.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove("on"), 3200); }
async function api(path, body, method) {
  let r;
  try { r = await fetch(API + path, { method: method || (body ? "POST" : "GET"), headers: { "Content-Type": "application/json", ...(token && { Authorization: "Bearer " + token }) }, body: body ? JSON.stringify(body) : undefined }); }
  catch { throw new Error(navigator.onLine ? "Cannot reach the server. Please try again." : t("offline")); }
  let d = {}; try { d = await r.json(); } catch { }
  if (r.status === 401 && token && !path.startsWith("/api/login")) { logout(true); throw new Error("Session expired. Please log in again."); }
  if (!r.ok) throw new Error(d.error || `Something went wrong (${r.status})`);
  return d;
}
const event = name => { if (token) api("/api/event", { name }).catch(() => { }); };
// ---------- bike pictures: img/<slug>.jpg, else a generated illustration ----------
const ACC = { Naked: "#e10600", Sports: "#ff3b30", Cruiser: "#c49a2c", Adventure: "#2fa36b", Touring: "#3b82f6", Scrambler: "#e67e22", Classic: "#a0a0a0", Commuter: "#22b8cf", Scooter: "#e056c1" };
function art(cat) {
  const a = ACC[cat] || "#e10600", sc = cat === "Scooter";
  const body = sc ? `<path d="M72 128 Q100 124 112 104 L196 104 Q222 104 238 128" stroke="${a}" stroke-width="16" fill="none" stroke-linecap="round"/><path d="M232 126 L240 62 L264 60" stroke="#ccc" stroke-width="7" fill="none" stroke-linecap="round"/><rect x="118" y="86" width="78" height="14" rx="7" fill="#ddd"/>`
    : `<path d="M72 128 L128 86 L208 86 L248 128 M168 86 L200 128" stroke="#bbb" stroke-width="7" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="M120 84 Q152 50 198 82 Z" fill="${a}"/><rect x="176" y="76" width="56" height="9" rx="4" fill="#ddd"/><path d="M232 122 L242 62 L264 60" stroke="#ccc" stroke-width="7" fill="none" stroke-linecap="round"/>`;
  const w = x => `<circle cx="${x}" cy="130" r="36" fill="#0b0b0d" stroke="#ddd" stroke-width="8"/><circle cx="${x}" cy="130" r="8" fill="${a}"/>`;
  return "data:image/svg+xml;utf8," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 180"><rect width="320" height="180" fill="#15151a"/><rect y="166" width="320" height="14" fill="#0b0b0d"/>${body}${w(70)}${w(250)}</svg>`);
}
const pic = b => `<img class="bimg" loading="lazy" src="img/${esc(b.slug)}.jpg" data-cat="${esc(b.category)}" alt="${esc(b.brand + " " + b.model)}">`;
const fixImgs = root => root.querySelectorAll("img[data-cat]").forEach(i => { i.onerror = () => { i.onerror = null; i.src = art(i.dataset.cat); }; if (i.complete && i.naturalWidth === 0) i.onerror(); });
// ---------- language, theme, country ----------
function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach(e => e.textContent = t(e.dataset.i18n));
  document.querySelectorAll("[data-i18n-ph]").forEach(e => e.placeholder = t(e.dataset.i18nPh));
  $("authgo").textContent = t(mode); $("gobtn").textContent = t("find_btn"); updateBadge(); if (!$("search").hidden) updateProf();
}
function applyTheme(th) {
  th = th || store.get("mm_theme", "dark"); document.documentElement.dataset.theme = th; store.set("mm_theme", th);
  document.querySelector('meta[name="theme-color"]').content = th === "dark" ? "#0a0a0a" : "#eef3f8";
  $("theme").title = th === "dark" ? "Ducati dark — switch to BMW light" : "BMW light — switch to Ducati dark";
}
function paintBudget() { if (!$("bmin")) return; $("omin").textContent = fmt($("bmin").value); $("omax").textContent = fmt($("bmax").value); }
function budgetPresets() {
  if (!$("bpresets")) return;
  const items = cty === "IN"
    ? [[100000, 150000, "₹1–1.5 L"], [150000, 200000, "₹1.5–2 L"], [200000, 250000, "₹2–2.5 L"], [250000, 300000, "₹2.5–3 L"], [100000, 300000, "₹1–3 L"]]
    : [[2000, 5000, "$2–5k"], [5000, 10000, "$5–10k"], [2000, 15000, "$2–15k"]];
  $("bpresets").innerHTML = items.map(([lo, hi, lab], i) => `<button type="button" data-lo="${lo}" data-hi="${hi}" class="${i === items.length - 1 ? "on" : ""}">${esc(lab)}</button>`).join("");
}
function applyCountry(reset) {
  const B = CFG[cty].budget, bind = (id, val) => { const s = $(id); if (!s) return; Object.assign(s, { min: B.min, max: B.max, step: B.step }); if (reset) s.value = val; };
  bind("budget", B.default);
  if (cty === "IN") { bind("bmin", 0); bind("bmax", 300000); } else { bind("bmin", 0); bind("bmax", B.default); }
  if ($("bminv")) { $("bminv").value = $("bmin").value; $("bmaxv").value = $("bmax").value; }
  $("ob").textContent = fmt($("budget").value); paintBudget(); budgetPresets();
}
const updateBadge = () => { $("cbadge").textContent = cmp.length ? `(${cmp.length})` : ""; };
// ---------- navigation ----------
function show(name) {
  current = name; TABS.forEach(s => $(s).hidden = s !== name);
  document.querySelectorAll("nav [data-t]").forEach(b => { const on = b.dataset.t === name; b.classList.toggle("on", on); if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current"); });
  $("nav").hidden = name === "auth"; const h = document.querySelector(`#${name} h1, #${name} h2`); if (h) h.focus({ preventScroll: true }); window.scrollTo({ top: 0 });
}
function openTab(name) {
  if (ADMIN_TABS.includes(name) && !isAdmin()) { toast("That page is for admins only."); name = "hub"; }
  show(name);
  ({ hub: renderHub, search: openSearch, budgetpage: openBudget, compare: renderCompare, saved: loadSaved, hist: loadHist, gear: openGear, launches: loadPosts, insights: loadInsights, admin: loadAdmin, account: loadMe }[name] || (() => { }))();
}
document.querySelectorAll("nav [data-t]").forEach(b => b.onclick = () => openTab(b.dataset.t));
function logout(silent) {
  token = null; store.del("mm_token"); store.del("mm_admin"); cmp = []; store.del("mm_cmp");
  Object.keys(localStorage).filter(k => k.startsWith("mm_wl_") || k.startsWith("mm_rm_")).forEach(k => store.del(k));
  $("res").innerHTML = ""; $("sg").innerHTML = ""; updateBadge(); show("auth"); if (!silent) toast("Logged out");
}
// ---------- auth ----------
const setMode = m => { mode = m; $("tl").classList.toggle("on", m === "login"); $("tr").classList.toggle("on", m === "register"); $("em").hidden = m !== "register"; $("authgo").textContent = t(m); $("p").autocomplete = m === "login" ? "current-password" : "new-password"; $("aerr").textContent = ""; };
$("tl").onclick = () => setMode("login"); $("tr").onclick = () => setMode("register");
$("sp").onchange = () => $("p").type = $("sp").checked ? "text" : "password";
$("authgo").onclick = async () => {
  $("aerr").textContent = ""; $("authgo").disabled = true;
  try { const body = { username: $("u").value, password: $("p").value }; if (mode === "register") body.email = $("em").value; const d = await api("/api/" + mode, body); token = d.token; store.set("mm_token", token); store.set("mm_admin", !!d.is_admin); $("p").value = ""; afterLogin(mode === "register"); }
  catch (e) { $("aerr").textContent = e.message; } finally { $("authgo").disabled = false; }
};
["u", "p", "em"].forEach(i => $(i).addEventListener("keydown", e => { if (e.key === "Enter") $("authgo").click(); }));
$("forgotbtn").onclick = () => { $("forgotbox").hidden = !$("forgotbox").hidden; };
$("fsend").onclick = async () => { try { const d = await api("/api/forgot", { identifier: $("fid").value }); $("fmsg").textContent = d.message; if (d.dev_token) $("rtok").value = d.dev_token; } catch (e) { $("fmsg").textContent = e.message; } };
$("rgo").onclick = async () => { try { const d = await api("/api/reset", { token: $("rtok").value.trim(), password: $("rpw").value }); $("fmsg").textContent = d.message; $("rpw").value = ""; $("forgotbox").hidden = true; setMode("login"); } catch (e) { $("fmsg").textContent = e.message; } };
function afterLogin(isNew) { applyRole(); openTab("hub"); if (isNew || !store.get("mm_onboarded", false)) showOnboarding(); }
// ---------- onboarding ----------
function showOnboarding() { obStep = 0; renderOb(); $("onb").hidden = false; $("obnext").focus(); }
function renderOb() { $("obp").textContent = t("ob" + (obStep + 1)); $("obnext").textContent = t(obStep === 2 ? "done" : "next"); }
function closeOb() { $("onb").hidden = true; store.set("mm_onboarded", true); }
$("obnext").onclick = () => { if (obStep >= 2) closeOb(); else { obStep++; renderOb(); } }; $("obskip").onclick = closeOb;
document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("onb").hidden) closeOb(); });
// ---------- find form ----------
[["height", "oh"], ["weight", "ow"], ["experience", "oe"], ["daily_km", "od"]].forEach(([i, o]) => $(i).oninput = () => $(o).textContent = $(i).value);
$("budget").oninput = () => $("ob").textContent = fmt($("budget").value);
$("bpresets").onclick = e => {
  const b = e.target.closest("button[data-lo]"); if (!b) return;
  $("bmin").value = b.dataset.lo; $("bmax").value = b.dataset.hi; syncBudgetInputs();
  $("bpresets").querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b)); runBudget();
};
const prof = () => ({ country: cty, height: +$("height").value, weight: +$("weight").value, experience: +$("experience").value, budget: +$("budget").value, daily_km: +$("daily_km").value, use: $("use").value, style: $("style").value, road: $("road").value, license: $("license").value, powertrain: $("powertrain").value, pillion: $("pillion").checked });
const kv = (l, v) => `<div><small>${esc(l)}</small><b>${esc(v)}</b></div>`;
function bikeCard(b, o = {}) {
  known[b.model] = b; const m = esc(b.model), inC = cmp.includes(b.model);
  const tags = `<span>${esc(b.category)}</span><span>${esc(b.engine)}</span><span>${b.hp} hp</span><span>Seat ${b.seat_mm} mm</span><span>${b.weight_kg} kg</span><span>${esc(b.efficiency)}</span><span>${esc(b.price_text)}</span>${b.readiness != null ? `<span>${esc(t("skill_btn"))} ${b.readiness}%</span>` : ""}`;
  const score = b.match ?? b.budget_fit;
  const head = (o.result || score != null) ? `<div class="bike"><div class="ring" data-v="${score}" role="img" aria-label="Match ${score} percent"><i>${score}%</i></div><div><h3>${esc(b.brand)} ${esc(b.model)}</h3><div class="tags">${tags}</div></div></div>`
    : `<div class="bike plain"><div><h3>${esc(b.brand)} ${esc(b.model)}</h3><div class="tags">${tags}</div></div></div>`;
  const extra = o.result ? `<details open><summary>${esc(t("why"))}</summary><ul class="reasons">${b.reasons.map(r => `<li>${esc(r)}</li>`).join("")}</ul></details>
    <details><summary>${esc(t("cost"))}</summary><div class="kv">${kv(t("on_road"), b.tco.on_road_text)}${kv(t("monthly"), b.tco.monthly_text)}${kv(t("total3"), b.tco.total3_text)}${kv("Per km", b.tco.per_km_text)}</div><p class="sub"><small>${esc(b.tco.note)}</small></p></details>
    <details><summary>${esc(t("min_gear"))} (~${esc(b.gear.min_budget_text)})</summary>${b.gear.items.map(g => `<div class="gear"><div>${esc(g.item)}<small>${esc(g.why)}</small></div><div>${esc(g.price_text)}<br>${g.essential ? '<span class="ess">MUST</span>' : "<small>optional</small>"}</div></div>`).join("")}</details>` : "";
  const fb = o.result ? `<div class="fb"><span>${esc(t("helpful"))}</span><button data-act="up" data-m="${m}" aria-label="Helpful">👍</button><button data-act="down" data-m="${m}" aria-label="Not helpful">👎</button></div>` : "";
  return `<article class="card">${pic(b)}${head}${extra}<div class="actions"><button data-act="save" data-m="${m}" class="${b.saved ? "on" : ""}" aria-pressed="${!!b.saved}">${b.saved ? esc(t("unsave")) : "♡ " + esc(t("save"))}</button>
    <button data-act="cmp" data-m="${m}" class="${inC ? "on" : ""}" aria-pressed="${inC}">${inC ? esc(t("in_compare")) : esc(t("add_compare"))}</button><button data-act="gap" data-m="${m}">${esc(t("skill_btn"))}</button><button data-act="share" data-m="${m}">${esc(t("share"))}</button></div>${fb}</article>`;
}
function animateRings(root) { requestAnimationFrame(() => root.querySelectorAll(".ring").forEach(r => r.style.setProperty("--v", r.dataset.v))); }
$("f").onsubmit = async e => {
  e.preventDefault(); $("ferr").textContent = ""; $("gobtn").disabled = true; $("gobtn").textContent = t("analysing");
  try { lastInputs = prof(); const d = await api("/api/recommend", lastInputs); $("res").innerHTML = d.bikes.map(b => bikeCard(b, { result: true })).join(""); fixImgs($("res")); animateRings($("res")); $("res").scrollIntoView({ behavior: "smooth" }); }
  catch (err) { $("ferr").textContent = err.message; $("res").innerHTML = ""; }
  $("gobtn").disabled = false; $("gobtn").textContent = t("find_btn");
};
$("cty").onchange = () => { cty = $("cty").value; store.set("mm_cty", cty); cmp = []; store.set("mm_cmp", cmp); updateBadge(); applyCountry(true); $("res").innerHTML = ""; $("sg").innerHTML = ""; $("blist").innerHTML = ""; delete $("blist").dataset.key; if (current !== "auth") openTab(current === "find" ? "find" : current); };
// ---------- actions (event delegation) ----------
function syncButtons(m) {
  const b = known[m], inC = cmp.includes(m);
  document.querySelectorAll("[data-act=save]").forEach(e => { if (e.dataset.m === m) { e.classList.toggle("on", !!b.saved); e.setAttribute("aria-pressed", !!b.saved); e.textContent = b.saved ? t("unsave") : "♡ " + t("save"); } });
  document.querySelectorAll("[data-act=cmp]").forEach(e => { if (e.dataset.m === m) { e.classList.toggle("on", inC); e.setAttribute("aria-pressed", inC); e.textContent = inC ? t("in_compare") : t("add_compare"); } });
}
async function toggleSave(m) {
  const b = known[m];
  if (b.saved) { await api(`/api/wishlist?model=${encodeURIComponent(m)}&country=${cty}`, null, "DELETE"); b.saved = false; } else { await api("/api/wishlist", { model: m, country: cty }); b.saved = true; }
  syncButtons(m); if (current === "saved") loadSaved();
}
function toggleCmp(m) {
  if (cmp.includes(m)) cmp = cmp.filter(x => x !== m); else if (cmp.length >= 3) { toast("You can compare up to 3 bikes."); return; } else cmp.push(m);
  store.set("mm_cmp", cmp); updateBadge(); syncButtons(m); if (current === "compare") renderCompare();
}
async function shareText(text) {
  event("share");
  if (navigator.share) { try { await navigator.share({ title: "MotoMatch AI", text, url: location.origin }); } catch { } return; }
  try { await navigator.clipboard.writeText(text + " " + location.origin); toast("Copied to clipboard"); } catch { window.open("https://wa.me/?text=" + encodeURIComponent(text), "_blank", "noopener"); }
}
const shareBike = m => { const b = known[m]; return shareText(`${b.brand} ${b.model} (${b.price_text}) - found with MotoMatch AI`); };
async function sendFeedback(m, helpful, el) {
  await api("/api/feedback", { model: m, country: cty, helpful, inputs: lastInputs || undefined });
  el.parentElement.querySelectorAll("button").forEach(x => x.disabled = true); el.style.borderColor = "var(--red)"; toast(t("thanks"));
}
function rerun(i) {
  const x = histData[i]?.inputs; if (!x) return;
  if (x.country !== cty && CFG[x.country]) { cty = x.country; store.set("mm_cty", cty); $("cty").value = cty; applyCountry(true); }
  ["height", "weight", "experience", "budget", "daily_km", "use", "style", "road", "license", "powertrain"].forEach(k => { if (x[k] !== undefined) $(k).value = x[k]; });
  $("pillion").checked = !!x.pillion; ["oh:height", "ow:weight", "oe:experience", "od:daily_km"].forEach(p => { const [o, i2] = p.split(":"); $(o).textContent = $(i2).value; }); $("ob").textContent = fmt($("budget").value); show("find");
}
document.addEventListener("click", async e => {
  const el = e.target.closest("[data-act]"); if (!el) return; const m = el.dataset.m, act = el.dataset.act;
  try {
    if (act === "save") await toggleSave(m); else if (act === "cmp") toggleCmp(m);
    else if (act === "gap") { if (current !== "search") { show("search"); updateProf(); } await gap(m); }
    else if (act === "share") await shareBike(m); else if (act === "up" || act === "down") await sendFeedback(m, act === "up", el);
    else if (act === "rerun") rerun(+el.dataset.i);
    else if (act === "delh") { await api("/api/history?id=" + encodeURIComponent(el.dataset.id), null, "DELETE"); loadHist(); }
  } catch (err) { toast(err.message); }
});
// ---------- search + skill gap ----------
function updateProf() { const p = prof(); $("prof").textContent = `${CFG[cty].name}: ${p.height} cm, ${p.weight} kg, ${p.experience} yrs, ${fmt(p.budget)}, ${p.daily_km} km/day.`; }
function openSearch() {
  if ($("fcat").options.length < 2) CATS.forEach(c => $("fcat").add(new Option(c, c)));
  updateProf(); doSearch();
}
async function doSearch() {
  const my = ++seq;
  try {
    const qs = new URLSearchParams({ country: cty, q: $("q").value, category: $("fcat").value, fuel: $("ffuel").value }); const l = await api("/api/bikes?" + qs); if (my !== seq) return;
    l.forEach(b => known[b.model] = b);
    $("sl").innerHTML = l.length ? l.map(b => `<button class="item" data-act="gap" data-m="${esc(b.model)}"><span class="th">${pic(b)}</span><span class="nm"><b>${esc(b.brand)} ${esc(b.model)}</b><small>${esc(b.category)} / ${esc(b.engine)} / ${b.hp} hp</small></span><span class="pr">${esc(b.price_text)}</span></button>`).join("") : "<p class='sub'>No bike found.</p>";
    fixImgs($("sl"));
  } catch (e) { if (my === seq) $("sl").textContent = e.message; }
}
$("q").oninput = () => { clearTimeout(timer); timer = setTimeout(doSearch, 180); }; $("fcat").onchange = doSearch; $("ffuel").onchange = doSearch;
function openBudget() { event("open_budget"); syncBudgetInputs(); runBudget(); }
const budgetVals = () => { let lo = Math.max(0, +$("bminv").value || 0), hi = Math.max(0, +$("bmaxv").value || 0); if (lo > hi) [lo, hi] = [hi, lo]; return { lo, hi }; };
function syncBudgetInputs() { $("bminv").value = $("bmin").value; $("bmaxv").value = $("bmax").value; paintBudget(); }
function budgetFromSliders() { syncBudgetInputs(); scheduleBudget(); }
function budgetFromTyped() {
  const { lo, hi } = budgetVals(), sl = $("bmin"), sh = $("bmax");
  sl.value = Math.min(Math.max(lo, +sl.min), +sl.max); sh.value = Math.min(Math.max(hi, +sh.min), +sh.max);
  paintBudget(); scheduleBudget();
}
let budgetTimer;
function scheduleBudget() { clearTimeout(budgetTimer); budgetTimer = setTimeout(runBudget, 300); }
async function runBudget() {
  clearTimeout(budgetTimer);
  const { lo, hi } = budgetVals();
  if (!hi) { $("berr").textContent = "Type a maximum budget to see bikes."; $("blist").innerHTML = ""; $("bcount").textContent = ""; delete $("blist").dataset.key; return; }
  const key = cty + ":" + lo + ":" + hi;
  if ($("blist").dataset.key === key && $("blist").childElementCount) return;
  const my = ++budgetSeq; $("berr").textContent = ""; $("bgo").disabled = true;
  try {
    const d = await api(`/api/budget-bikes?country=${encodeURIComponent(cty)}&min=${lo}&max=${hi}`);
    if (my !== budgetSeq) return;
    d.bikes.forEach(b => known[b.model] = b);
    $("bcount").textContent = `${d.total} ${t("budget_count")} (${fmt(d.min)} to ${fmt(d.max)})`;
    $("blist").innerHTML = d.bikes.map(b => bikeCard(b, { result: false })).join("");
    $("blist").dataset.key = key; fixImgs($("blist")); animateRings($("blist"));
  } catch (e) { if (my === budgetSeq) { $("berr").textContent = e.message; $("blist").innerHTML = ""; $("bcount").textContent = ""; delete $("blist").dataset.key; } }
  $("bgo").disabled = false;
}
let budgetSeq = 0;
$("bgo").onclick = runBudget;
["bmin", "bmax"].forEach(id => $(id).oninput = budgetFromSliders);
["bminv", "bmaxv"].forEach(id => $(id).oninput = budgetFromTyped);
$("uxsend").onclick = async () => {
  try { await api("/api/ux-feedback", { rating: +$("uxrate").value, comment: $("uxnote").value, area: current }); event("send_ux"); $("uxnote").value = ""; toast(t("thanks")); }
  catch (e) { toast(e.message); }
};
const rmKey = m => `mm_rm_${cty}_${m}`;
function roadmapHTML(m, rm) {
  if (!rm.phases.length) return "<p>No training needed: you already meet this bike's skill needs.</p>";
  const done = new Set(store.get(rmKey(m), [])), total = rm.phases.reduce((n, p) => n + p.tasks.length, 0);
  return `<p>About <b>${rm.total_weeks} weeks</b> in total. Tick tasks as you finish them.</p><div class="bar"><i id="rmbar" style="width:${Math.round(done.size / total * 100)}%"></i></div><small id="rmtxt" class="tip">${done.size} of ${total} done</small>
    ${rm.phases.map((p, pi) => `<div class="phase"><b>Week ${p.start}${p.weeks > 1 ? "-" + (p.start + p.weeks - 1) : ""}: ${esc(p.phase)}</b>${p.tasks.map((x, ti) => `<label><input type="checkbox" data-rm="${esc(m)}" data-k="${pi}-${ti}" data-total="${total}" ${done.has(pi + "-" + ti) ? "checked" : ""}> <span>${esc(x)}</span></label>`).join("")}</div>`).join("")}`;
}
document.addEventListener("change", e => {
  const c = e.target; if (!c.matches || !c.matches("input[data-rm]")) return;
  const m = c.dataset.rm, done = new Set(store.get(rmKey(m), [])); if (c.checked) done.add(c.dataset.k); else done.delete(c.dataset.k); store.set(rmKey(m), [...done]);
  const total = +c.dataset.total; $("rmbar").style.width = Math.round(done.size / total * 100) + "%"; $("rmtxt").textContent = `${done.size} of ${total} done`;
});
async function gap(model) {
  $("sg").innerHTML = "<p class='sub'>Loading...</p>";
  try {
    const d = await api("/api/skillgap", { model, ...prof() }), b = d.bike, tc = d.tco, tm = d.time; known[b.model] = b; event("open_skillgap"); if (d.roadmap.phases.length) event("view_roadmap");
    $("sg").innerHTML = `<article class="card">${pic(b)}<div class="bike"><div class="ring" data-v="${d.readiness}" role="img" aria-label="Readiness ${d.readiness} percent"><i>${d.readiness}%</i></div>
      <div><h3>${esc(b.brand)} ${esc(b.model)}</h3><div class="tags"><span>${esc(b.price_text)}</span><span>${esc(b.engine)}</span><span>${b.hp} hp</span><span>${esc(b.efficiency)}</span><span>${esc(d.verdict)}</span><span>You: ${esc(d.your_level)}</span><span>Bike needs: ${esc(d.needed_level)}</span></div></div></div>
      <div class="actions"><button data-act="save" data-m="${esc(b.model)}" class="${b.saved ? "on" : ""}">${b.saved ? esc(t("unsave")) : "♡ " + esc(t("save"))}</button><button data-act="cmp" data-m="${esc(b.model)}" class="${cmp.includes(b.model) ? "on" : ""}">${cmp.includes(b.model) ? esc(t("in_compare")) : esc(t("add_compare"))}</button><button data-act="share" data-m="${esc(b.model)}">${esc(t("share"))}</button></div>
      <h3 class="sec">Skill gap</h3>${d.skills.map(s => `<div class="sk"><div class="skh"><span>${esc(s.skill)}</span><small>${s.current} / ${s.required}${s.gap > 0 ? ` &middot; gap ${s.gap}` : " &middot; OK"}</small></div><div class="bar"><i style="width:${Math.min(100, s.current / s.required * 100)}%"></i></div>${s.gap > 0 ? `<small class="tip">${esc(s.tip)}</small>` : ""}</div>`).join("")}
      <h3 class="sec">How much to learn</h3>${tm.structured_years > 0 ? `<p>With a rider course and about ${tm.hours_per_week} hrs/week of practice: <b>~${Math.ceil(tm.structured_years * 12)} months</b> (about ${tm.practice_hours} practice hours).<br>Just riding casually: about <b>${tm.casual_years} years</b>.</p>` : "<p>No extra training needed.</p>"}
      <h3 class="sec">${esc(t("roadmap"))}</h3>${roadmapHTML(b.model, d.roadmap)}${d.roadmap.phases.length ? `<p><a href="${esc(d.training_search_url)}" target="_blank" rel="noopener">Find rider-training schools near you</a></p>` : ""}
      <h3 class="sec">${esc(t("cost"))}</h3><div class="kv">${kv(t("on_road"), tc.on_road_text)}${kv(t("monthly"), tc.monthly_text)}${kv(t("total3"), tc.total3_text)}${kv("Per km", tc.per_km_text)}</div><p class="sub"><small>${esc(tc.note)} Based on ${tc.daily_km} km/day.</small></p>
      <h3 class="sec">Physical, licence and budget fit</h3>${d.fit.map(f => `<div class="gear"><div>${esc(f.check)}<small>${esc(f.note)}</small></div><span class="st ${f.status}">${f.status.toUpperCase()}</span></div>`).join("")}
      <details><summary>${esc(t("min_gear"))} (~${esc(d.gear.min_budget_text)})</summary>${d.gear.items.map(g => `<div class="gear"><div>${esc(g.item)}<small>${esc(g.why)}</small></div><div>${esc(g.price_text)}<br>${g.essential ? '<span class="ess">MUST</span>' : "<small>optional</small>"}</div></div>`).join("")}</details>
      ${d.stepping_stones.length ? `<h3 class="sec">Good bikes to start on first</h3>${d.stepping_stones.map(s => `<div class="gear"><div>${esc(s.brand)} ${esc(s.model)}<small>${s.hp} hp</small></div><div>${esc(s.price_text)}</div></div>`).join("")}` : ""}
      <p class="sub"><small>Estimates use simple rule-of-thumb levels. They are guidance, not a safety certification. Take a certified rider-training course.</small></p></article>`;
    fixImgs($("sg")); animateRings($("sg")); $("sg").scrollIntoView({ behavior: "smooth" });
  } catch (e) { $("sg").innerHTML = `<p class="err" role="alert">${esc(e.message)}</p>`; }
}
// ---------- compare ----------
async function renderCompare() {
  const out = $("cmpout"); $("cmphint").textContent = t("compare_hint");
  if (cmp.length < 2) { out.innerHTML = cmp.length ? `<p>Selected: <b>${esc(cmp.join(", "))}</b>. Pick one more.</p>` : ""; return; }
  out.innerHTML = "<p class='sub'>Loading...</p>"; event("open_compare");
  try {
    const d = await api("/api/compare", { models: cmp, ...prof() }), B = d.bikes;
    const rows = [["Price", x => x.bike.price_text], [t("on_road"), x => x.tco.on_road_text, x => x.tco.on_road, "min"], [t("monthly"), x => x.tco.monthly_text, x => x.tco.monthly, "min"], [t("total3"), x => x.tco.total3_text, x => x.tco.total3, "min"],
      ["Engine", x => x.bike.engine], ["Power", x => x.bike.hp + " hp", x => x.bike.hp, "max"], ["Weight", x => x.bike.weight_kg + " kg", x => x.bike.weight_kg, "min"], ["Seat height", x => x.bike.seat_mm + " mm", x => x.bike.seat_mm, "min"],
      ["Efficiency", x => x.bike.efficiency], ["Skill readiness", x => x.readiness + "%", x => x.readiness, "max"], ["Verdict", x => x.verdict], ["Time to learn", x => x.time.structured_years > 0 ? "~" + Math.ceil(x.time.structured_years * 12) + " months" : "None", x => x.time.structured_years, "min"], [t("min_gear"), x => x.gear_min_text]];
    out.innerHTML = `<div class="tblwrap"><table><thead><tr><th></th>${B.map(x => `<th>${esc(x.bike.brand)} ${esc(x.bike.model)}<br><button class="link" data-act="cmp" data-m="${esc(x.bike.model)}">remove</button></th>`).join("")}</tr></thead><tbody>${rows.map(([l, f, n, w]) => {
      const vals = n ? B.map(n) : [], best = n && new Set(vals).size > 1 ? (w === "min" ? Math.min(...vals) : Math.max(...vals)) : null;
      return `<tr><th scope="row">${esc(l)}</th>${B.map((x, i) => `<td class="${best !== null && vals[i] === best ? "best" : ""}">${esc(f(x))}</td>`).join("")}</tr>`;
    }).join("")}</tbody></table></div><p class="sub"><small>Green = best in that row. Costs are estimates.</small></p>`;
  } catch (e) { out.innerHTML = `<p class="err" role="alert">${esc(e.message)}</p>`; }
}
// ---------- saved, history, insights, account ----------
async function loadSaved() {
  let l;
  try { l = await api("/api/wishlist?country=" + cty); store.set("mm_wl_" + cty, l); } catch (e) { l = store.get("mm_wl_" + cty, null); if (l === null) { $("svl").innerHTML = `<p class="err">${esc(e.message)}</p>`; return; } toast("Showing saved list from this device"); }
  $("svl").innerHTML = l.length ? l.map(b => bikeCard(b)).join("") : `<p class="sub">${esc(t("empty_saved"))}</p>`; fixImgs($("svl")); $("shareall").hidden = !l.length;
  $("shareall").onclick = () => shareText("My MotoMatch AI shortlist: " + l.map(b => `${b.brand} ${b.model} (${b.price_text})`).join(", "));
}
async function loadHist() {
  try {
    histData = await api("/api/history");
    $("hl").innerHTML = histData.length ? histData.map((x, i) => `<div class="hrow"><div><b>${esc(x.top)}</b><br><small>${x.inputs.height} cm, ${x.inputs.weight} kg, ${x.inputs.experience} yrs, ${fmt(x.inputs.budget, x.inputs.country || "IN")}, ${esc(x.inputs.use)}/${esc(x.inputs.style)} &middot; ${esc(x.created)}</small></div><div class="actions"><button data-act="rerun" data-i="${i}">Re-run</button><button data-act="delh" data-id="${x.id}" aria-label="Delete this search">✕</button></div></div>`).join("") : "<p class='sub'>No searches yet.</p>";
    $("clearh").hidden = !histData.length;
  } catch (e) { $("hl").textContent = e.message; }
}
$("clearh").onclick = async () => { try { await api("/api/history", null, "DELETE"); loadHist(); } catch (e) { toast(e.message); } };
async function loadInsights() {
  const o = $("insout"); event("open_insights");
  try {
    const d = await api("/api/evaluation"); if (!d.available) { o.innerHTML = "<p class='sub'>Run <code>python evaluate.py</code> to generate the evaluation.</p>"; return; }
    const pc = x => (x * 100).toFixed(1) + "%", m = d.model, bl = d.baselines, c = d.constraints, f = d.feedback, mx = d.confusion_matrix;
    const bar = (l, v) => `<div class="sk"><div class="skh"><span>${esc(l)}</span><small>${pc(v)}</small></div><div class="bar"><i style="width:${v * 100}%"></i></div></div>`;
    o.innerHTML = `<div class="warnbox"><b>Read this first.</b> ${esc(d.caveat)}</div>
      <div class="tiles"><div><b>${pc(m.accuracy)}</b><small>Accuracy (held-out test, ${d.test_rows} riders)</small></div><div><b>${pc(m.top3_accuracy)}</b><small>Top-3 accuracy</small></div><div><b>${pc(m.macro_f1)}</b><small>Macro F1</small></div><div><b>${pc(m.fresh_data_accuracy)}</b><small>On freshly generated riders</small></div></div>
      <h3 class="sec">Model vs baselines</h3>${bar("ML model", m.accuracy)}${bar("Expert rules vs noisy labels (ceiling)", bl.expert_rules_vs_noisy_labels)}${bar("Logistic regression", bl.logistic_regression)}${bar("Always the most common class", bl.always_most_common_class)}
      <h3 class="sec">Safety and constraint checks (${c.riders_tested} random riders)</h3><div class="tiles"><div><b>${c.constraint_violations}</b><small>Constraint violations (budget, beginner limits, licence, fuel)</small></div><div><b>${c.failures_bike_existed_but_none_returned}</b><small>Failures where a valid bike existed</small></div><div><b>${c.no_bike_exists_for_filters}</b><small>No bike exists for the filters (explained to user)</small></div><div><b>${c.avg_ms_per_request} ms</b><small>Average time per request</small></div></div>
      <h3 class="sec">Real user feedback</h3><p>${f.total} responses, ${f.helpful} marked helpful${f.total ? ` (${Math.round(f.helpful / f.total * 100)}%)` : ""}. Real accuracy needs this number to grow.</p>
      <h3 class="sec">Confusion matrix (rows = true, columns = predicted)</h3><div class="tblwrap"><table class="cm"><tr><th></th>${d.classes.map(k => `<th>${esc(k.slice(0, 4))}</th>`).join("")}</tr>${mx.map((r, i) => { const s = r.reduce((a, b) => a + b, 0) || 1; return `<tr><th>${esc(d.classes[i])}</th>${r.map((v, j) => `<td style="background:rgba(225,6,0,${(v / s * (i === j ? .8 : 2.5)).toFixed(2)})">${v}</td>`).join("")}</tr>`; }).join("")}</table></div>`;
  } catch (e) { o.textContent = e.message; }
}
async function loadMe() { try { const d = await api("/api/me"); $("me").textContent = `${d.username}${d.email ? " · " + d.email : ""}${d.is_admin ? " · admin" : ""}`; $("ntf").checked = !!d.notify; store.set("mm_admin", !!d.is_admin); applyRole(); } catch (e) { $("me").textContent = e.message; } }
$("out").onclick = () => logout(false);
$("lall").onclick = async () => { try { const d = await api("/api/logout-all", {}); token = d.token; store.set("mm_token", token); toast("Signed out of all other devices"); } catch (e) { toast(e.message); } };
$("exp").onclick = async () => { try { const d = await api("/api/me/export"), a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(d, null, 2)], { type: "application/json" })); a.download = "motomatch-my-data.json"; a.click(); URL.revokeObjectURL(a.href); } catch (e) { toast(e.message); } };
$("del").onclick = async () => {
  $("derr").textContent = ""; if (!$("dpw").value) { $("derr").textContent = "Enter your password to confirm."; return; }
  if (!confirm("Delete your account and all saved data permanently?")) return;
  try { await api("/api/me", { password: $("dpw").value }, "DELETE"); $("dpw").value = ""; logout(true); toast("Account deleted"); } catch (e) { $("derr").textContent = e.message; }
};
window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); deferredPrompt = e; $("inst").hidden = false; });
$("inst").onclick = async () => { if (!deferredPrompt) return; deferredPrompt.prompt(); await deferredPrompt.userChoice; deferredPrompt = null; $("inst").hidden = true; event("install"); };
const netBanner = () => { $("offline").hidden = navigator.onLine; $("offline").textContent = navigator.onLine ? "" : t("offline"); };
window.addEventListener("online", netBanner); window.addEventListener("offline", netBanner);
$("theme").onclick = () => applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
// ---------- boot ----------
(async () => {
  if (document.readyState === "loading") await new Promise(r => document.addEventListener("DOMContentLoaded", r));
  applyTheme();
  try { I18N = await (await fetch("i18n.json")).json(); } catch { I18N = { en: {} }; }
  if (!I18N[lang]) lang = "en";
  $("lang").innerHTML = Object.entries(I18N._names || { en: "English" }).map(([k, n]) => `<option value="${k}">${esc(n)}</option>`).join(""); $("lang").value = lang;
  $("lang").onchange = () => { lang = $("lang").value; store.set("mm_lang", lang); applyLang(); };
  try { CFG = await api("/api/config"); store.set("mm_cfg", CFG); } catch { CFG = store.get("mm_cfg", null) || DEFAULT_CFG; }
  if (!CFG[cty]) cty = "IN";
  $("cty").innerHTML = Object.entries(CFG).map(([k, c]) => `<option value="${k}">${esc(c.symbol)} ${esc(c.name)}</option>`).join(""); $("cty").value = cty;
  applyCountry(true); setMode("login"); applyLang(); netBanner();
  const rt = new URLSearchParams(location.search).get("reset");
  if (rt) { $("rtok").value = rt; $("forgotbox").hidden = false; history.replaceState(null, "", location.pathname); token = null; show("auth"); return; }
  if (token) { try { const me = await api("/api/me"); store.set("mm_admin", !!me.is_admin); } catch { } }
  applyRole(); initPages();
  if (token) afterLogin(false); else show("auth");
})();
if ("serviceWorker" in navigator && location.protocol.startsWith("http")) navigator.serviceWorker.register("sw.js").catch(() => { });
