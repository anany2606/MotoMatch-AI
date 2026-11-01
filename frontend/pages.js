"use strict";
// Pages added in v3: home hub, riding gear, hot launches, admin settings, account settings.
// Uses helpers from app.js (api, $, esc, store, show, openTab, toast, fmt, cty, CFG, token, isAdmin, applyRole).
const PW_RULE = "Password needs 8+ characters with at least one letter and one number.";
const REACTION_LABEL = { like: "👍 Like", fire: "🔥 Fire", insightful: "💡 Insightful" };
const GEAR_PRESET = { IN: [[10000, "₹10 k"], [25000, "₹25 k"], [60000, "₹60 k"]], US: [[300, "$300"], [600, "$600"], [1500, "$1,500"]] };
let gearSeq = 0, feedSeq = 0;

function initPages() {
  // Home hub cards go to their page. Buttons carry data-go instead of a nav item.
  document.querySelectorAll("[data-go]").forEach(b => b.onclick = () => openTab(b.dataset.go));

  // Riding gear: its own budget, separate from the bike budget.
  $("gbud").oninput = () => { $("gbudr").value = $("gbud").value; gearSyncOut(); gearScheduleRun(); };
  $("gbudr").oninput = () => { $("gbud").value = $("gbudr").value; gearSyncOut(); gearScheduleRun(); };
  $("gstyle").onchange = () => gearRun();
  $("gcity").onchange = () => gearRun();
  $("ggo").onclick = () => gearRun();
  $("gpresets").onclick = e => { const b = e.target.closest("button[data-v]"); if (!b) return; $("gbud").value = b.dataset.v; $("gbudr").value = b.dataset.v; gearSyncOut(); gearRun(); };

  // Hot launches: admin composer and member actions (event delegation).
  $("ppost").onclick = postCreate;
  $("feed").addEventListener("click", feedClick);
  $("feed").addEventListener("submit", feedSubmit);

  // Account settings.
  startBg3D();
  $("ntf").onchange = async () => {
    try { const d = await api("/api/me/settings", { notify: $("ntf").checked }); $("ntfmsg").textContent = d.notify ? "Notifications are on." : "Notifications are off."; }
    catch (e) { $("ntf").checked = !$("ntf").checked; $("ntfmsg").textContent = e.message; }
  };
  $("pwgo").onclick = passwordChange;

  // Admin settings.
  $("asave").onclick = adminSave;
}

// ---------- home hub ----------
async function renderHub() {
  try {
    const s = await (await fetch((window.MOTOMATCH_API || "") + "/api/settings")).json();
    $("ann").hidden = !s.announcement; $("ann").textContent = s.announcement || "";
    document.querySelectorAll('[data-go="launches"]').forEach(b => b.hidden = !s.show_hot_launches && !isAdmin());
    document.querySelectorAll('[data-go="gear"]').forEach(b => b.hidden = !s.gear_enabled && !isAdmin());
    document.querySelector('nav [data-t="gear"]').hidden = !s.gear_enabled && !isAdmin();
    document.querySelector('nav [data-t="launches"]').hidden = !s.show_hot_launches && !isAdmin();
  } catch { $("ann").hidden = true; }
}

// ---------- riding gear ----------
function gearSyncOut() { $("ogb").textContent = fmt($("gbud").value, cty); }
function openGear() {
  event("open_gear");
  const B = CFG[cty].gear_budget;
  $("gbud").min = 0; $("gbudr").min = B.min; $("gbudr").max = B.max; $("gbudr").step = B.step;
  if (!$("gbud").value || !$("gbudr").dataset.init) {
    $("gbud").value = B.default; $("gbudr").value = B.default; $("gbudr").dataset.init = "1";
  }
  $("gpresets").innerHTML = (GEAR_PRESET[cty] || []).map(([v, lab]) => `<button type="button" data-v="${v}">${esc(lab)}</button>`).join("");
  $("gerr").textContent = ""; gearSyncOut();
  if (!$("gkit").childElementCount) gearRun();
}
let gearTimer;
function gearScheduleRun() { clearTimeout(gearTimer); gearTimer = setTimeout(gearRun, 300); }
async function gearRun() {
  clearTimeout(gearTimer);
  const my = ++gearSeq; $("gerr").textContent = ""; $("ggo").disabled = true;
  const budget = +$("gbud").value || 0;
  try {
    const q = new URLSearchParams({ country: cty, budget, style: $("gstyle").value, city: $("gcity").value.trim() });
    const d = await api("/api/gear?" + q); if (my !== gearSeq) return;
    renderKit(d);
  } catch (e) { if (my === gearSeq) { $("gerr").textContent = e.message; $("gkit").innerHTML = ""; } }
  $("ggo").disabled = false;
}
function linksHTML(links) { return links.map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.site)}</a>`).join(" · "); }
function renderKit(d) {
  const T = { premium: "Premium", mid: "Mid-range", value: "Value" };
  const head = `<div class="card gear-sum"><div class="tiles"><div><b>${esc(d.total_text)}</b><small>Kit total for ${esc(d.style)} riding</small></div>
    <div><b>${esc(d.budget_text)}</b><small>Your gear budget</small></div>
    <div><b class="${d.fits ? "okt" : "badt"}">${d.fits ? esc(d.remaining_text) + " left" : "Over by " + esc(fmt(d.total - d.budget, cty))}</b><small>${d.fits ? "Fits your budget" : "Cheapest complete kit: " + esc(d.minimum_text)}</small></div></div>
    <p class="sub"><small>${esc(d.note)}${d.city ? " Local stores are searched for " + esc(d.city) + "." : " Add your city to see local stores."}</small></p></div>`;
  const items = d.kit.map(k => {
    const it = k.item;
    return `<article class="card gear-item"><div class="gear-head"><span class="pill">${esc(k.label)}</span><span class="pill ${k.within_allocation ? "okp" : "badp"}">${k.within_allocation ? "Within its share" : "Above its share"}</span></div>
      <h3>${esc(it.brand)}: ${esc(it.name)}</h3>
      <div class="tags"><span>${esc(T[it.tier] || it.tier)}</span><span>${esc(it.price_text)}</span><span>${esc(it.protection)}</span><span>${it.ce_rated ? "CE rated" : "Not CE rated"}</span></div>
      <p class="sub"><small>Share of budget: ${esc(k.allocation_text)}</small></p>
      <p class="links">Buy: ${linksHTML(it.links)}</p>
      <details><summary>Other ${esc(k.label.toLowerCase())} options (${k.options.length})</summary>
        ${k.options.map(o => `<div class="gear"><div>${esc(o.brand)}: ${esc(o.name)}<small>${esc(T[o.tier] || o.tier)} · ${esc(o.protection)}</small><small class="links">${linksHTML(o.links)}</small></div><div>${esc(o.price_text)}</div></div>`).join("")}
      </details></article>`;
  }).join("");
  $("gkit").innerHTML = head + items;
}

// ---------- hot launches ----------
async function loadPosts() {
  event("open_launches");
  const my = ++feedSeq;
  $("composer").hidden = !isAdmin();
  if (isAdmin() && $("pbike").options.length < 2) {
    try { (await api("/api/bikes?country=" + encodeURIComponent(cty))).forEach(b => $("pbike").add(new Option(`${b.brand} ${b.model}`, b.model))); } catch { }
  }
  $("feed").innerHTML = "<p class='sub'>Loading...</p>";
  try {
    const posts = await api("/api/posts"); if (my !== feedSeq) return;
    $("feed").innerHTML = posts.length ? posts.map(renderPost).join("") : "<div class='card'><p class='sub'>No posts yet. Check back soon.</p></div>";
  } catch (e) { if (my === feedSeq) $("feed").innerHTML = `<p class="err" role="alert">${esc(e.message)}</p>`; }
}
function renderPost(p) {
  const total = Object.values(p.reactions).reduce((a, b) => a + b, 0);
  const when = (p.created || "").slice(0, 16);
  return `<article class="card post" data-pid="${p.id}">
    <header class="post-head"><div class="avatar" aria-hidden="true">${esc((p.author || "M")[0].toUpperCase())}</div>
      <div><b>${esc(p.author)}</b><small>MotoMatch team · ${esc(when)}</small></div>
      <span class="pill">${p.tag === "review" ? "Personal review" : "Bike launch"}</span></header>
    <h3>${esc(p.title)}</h3><p class="post-body">${esc(p.body)}</p>
    ${p.bike_model ? `<p><button class="link" data-act="gap" data-m="${esc(p.bike_model)}">See ${esc(p.bike_model)} skill gap and cost</button></p>` : ""}
    <p class="sub"><small>${total} reaction${total === 1 ? "" : "s"} · ${p.comment_count} comment${p.comment_count === 1 ? "" : "s"}</small></p>
    <div class="reacts" role="group" aria-label="React to this post">
      ${Object.keys(REACTION_LABEL).map(k => `<button data-react="${k}" data-pid="${p.id}" class="${p.my_reaction === k ? "on" : ""}" aria-pressed="${p.my_reaction === k}">${REACTION_LABEL[k]} <small>${p.reactions[k]}</small></button>`).join("")}
      ${isAdmin() ? `<button class="danger-s" data-del-post="${p.id}" aria-label="Delete this post">Delete post</button>` : ""}
    </div>
    <details class="comments" data-pid="${p.id}"><summary>Comments (${p.comment_count})</summary>
      <div class="clist" aria-live="polite"></div>
      <form class="cform" data-pid="${p.id}"><label class="vh" for="c${p.id}">Write a comment</label><input id="c${p.id}" maxlength="500" placeholder="Write a comment"><button class="go ghost" type="submit">Post</button></form>
    </details></article>`;
}
async function feedClick(e) {
  const r = e.target.closest("[data-react]"), d = e.target.closest("[data-del-post]"), c = e.target.closest("[data-del-comment]");
  try {
    if (r) { const card = await api(`/api/posts/${r.dataset.pid}/react`, { kind: r.dataset.react }); replacePost(card); }
    else if (d) { if (!confirm("Delete this post for everyone?")) return; await api(`/api/posts/${d.dataset.delPost}`, null, "DELETE"); loadPosts(); }
    else if (c) { await api(`/api/comments/${c.dataset.delComment}`, null, "DELETE"); loadComments(c.closest("details")); }
    else if (e.target.closest("details.comments > summary")) {
      const det = e.target.closest("details.comments"); setTimeout(() => { if (det.open) loadComments(det); }, 0);
    }
  } catch (err) { toast(err.message); }
}
function replacePost(p) {
  const el = document.querySelector(`.post[data-pid="${p.id}"]`); if (!el) return;
  const open = el.querySelector("details.comments").open;
  el.outerHTML = renderPost(p);
  if (open) document.querySelector(`details.comments[data-pid="${p.id}"]`).open = true;
}
async function loadComments(det) {
  const pid = det.dataset.pid, list = det.querySelector(".clist");
  list.innerHTML = "<p class='sub'>Loading...</p>";
  try {
    const cs = await api(`/api/posts/${pid}/comments`);
    list.innerHTML = cs.length ? cs.map(c => `<div class="comment"><div><b>${esc(c.author)}</b> <small>${esc((c.created || "").slice(0, 16))}</small><p>${esc(c.body)}</p></div>${c.mine ? `<button class="link" data-del-comment="${c.id}">Delete</button>` : ""}</div>`).join("") : "<p class='sub'>No comments yet. Be the first.</p>";
  } catch (e) { list.innerHTML = `<p class="err">${esc(e.message)}</p>`; }
}
async function feedSubmit(e) {
  if (!e.target.matches("form.cform")) return;
  e.preventDefault();
  const input = e.target.querySelector("input"), text = input.value.trim(); if (!text) return;
  try {
    await api(`/api/posts/${e.target.dataset.pid}/comments`, { body: text }); input.value = "";
    const det = e.target.closest("details"); det.open = true; await loadComments(det);
  } catch (err) { toast(err.message); }
}
async function postCreate() {
  $("perr").textContent = ""; $("ppost").disabled = true;
  try {
    const p = await api("/api/posts", { tag: $("ptag").value, bike_model: $("pbike").value, title: $("ptitle").value, body: $("pbody").value });
    $("ptitle").value = ""; $("pbody").value = ""; $("pbike").value = ""; toast("Post published");
    loadPosts();
  } catch (e) { $("perr").textContent = e.message; }
  $("ppost").disabled = false;
}

// ---------- admin settings ----------
async function loadAdmin() {
  if (!isAdmin()) return openTab("hub");
  $("amsg").textContent = "";
  try {
    const s = await api("/api/admin/settings");
    $("aann").value = s.announcement || ""; $("ahot").checked = !!s.show_hot_launches; $("agear").checked = !!s.gear_enabled;
  } catch (e) { $("amsg").textContent = e.message; }
}
async function adminSave() {
  $("amsg").textContent = "";
  try {
    await api("/api/admin/settings", { announcement: $("aann").value, show_hot_launches: $("ahot").checked, gear_enabled: $("agear").checked });
    $("amsg").textContent = "Saved. Everyone sees this on their next page load.";
  } catch (e) { $("amsg").textContent = e.message; }
}

// ---------- password change ----------
async function passwordChange() {
  $("pwerr").textContent = ""; $("pwmsg").textContent = "";
  const cur = $("cpw").value, nw = $("npw").value, nw2 = $("npw2").value;
  if (!cur) return ($("pwerr").textContent = "Enter your current password.");
  if (nw !== nw2) return ($("pwerr").textContent = "The new passwords do not match.");
  if (!/^(?=.*[A-Za-z])(?=.*\d).{8,128}$/.test(nw)) return ($("pwerr").textContent = PW_RULE);
  try {
    const d = await api("/api/me/password", { current: cur, password: nw });
    token = d.token; store.set("mm_token", token);
    $("cpw").value = ""; $("npw").value = ""; $("npw2").value = ""; $("pwmsg").textContent = "Password changed. Other devices have been signed out.";
  } catch (e) { $("pwerr").textContent = e.message; }
}

// ---------- 3D background: wireframe sports bikes, rotated in real 3D every frame ----------
function bikeWire(ox, oy) {
  // Side-on sports bike built from 3D points. Returns line segments [x1,y1,z1,x2,y2,z2].
  const L = []; const seg = (a, b) => L.push([...a, ...b]);
  const wheel = (cx, r) => { const pts = []; for (let i = 0; i <= 36; i++) { const t = i / 36 * Math.PI * 2; pts.push([cx + r * Math.cos(t), r * Math.sin(t)]); }
    for (const z of [-0.12, 0.12]) for (let i = 0; i < 36; i++) seg([...pts[i], z], [...pts[i + 1], z]);
    for (let i = 0; i < 8; i++) { const t = i / 8 * Math.PI * 2; seg([cx, 0, 0.12], [cx + r * Math.cos(t), r * Math.sin(t), 0.12]); seg([cx, 0, -0.12], [cx + r * Math.cos(t), r * Math.sin(t), -0.12]); } };
  wheel(-1.25, 0.42); wheel(1.25, 0.42);
  const frame = [[-1.25, 0], [-0.1, 0.25], [-0.35, 0.8], [0.25, 0.95], [0.95, 0.85], [1.25, 0], [-0.1, 0.25], [0.25, 0.95], [-0.35, 0.8], [-1.25, 0]];
  for (const z of [-0.1, 0.1]) for (let i = 0; i < frame.length - 1; i++) seg([...frame[i], z], [...frame[i + 1], z]);
  for (const p of frame) seg([...p, -0.1], [...p, 0.1]);
  seg([0.95, 0.85, 0.1], [1.25, 0, 0.1]); seg([0.95, 0.85, -0.1], [1.25, 0, -0.1]);           // front fork
  const fair = [[0.9, 0.9], [1.2, 0.78], [1.6, 0.62], [1.72, 0.42], [1.4, 0.28], [1.05, 0.38], [0.85, 0.7], [0.9, 0.9]];
  for (const z of [-0.24, 0.24]) for (let i = 0; i < fair.length - 1; i++) seg([...fair[i], z], [...fair[i + 1], z]);
  for (const p of fair) seg([...p, -0.24], [...p, 0.24]);
  const tail = [[-0.35, 0.8], [-0.95, 0.7], [-1.0, 0.55], [-0.4, 0.66]];
  for (const z of [-0.12, 0.12]) for (let i = 0; i < tail.length; i++) seg([...tail[i], z], [...tail[(i + 1) % tail.length], z]);
  return ox || oy ? L.map(([x1, y1, z1, x2, y2, z2]) => [x1 + ox, y1 + oy, z1, x2 + ox, y2 + oy, z2]) : L;
}
function startBg3D() {
  const cv = $("bg3d"); if (!cv || !cv.getContext) return;
  const ctx = cv.getContext("2d"); const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const bikes = [{ segs: bikeWire(0, 0), cx: .3, cy: .72, size: .34, rx: .22, speed: .35, phase: 0 },
                 { segs: bikeWire(0, 0), cx: .78, cy: .28, size: .22, rx: -.3, speed: -.22, phase: 2.2 }];
  let W = 0, H = 0, dpr = 1, t0 = performance.now();
  const size = () => { dpr = Math.min(devicePixelRatio || 1, 1.5); W = innerWidth; H = innerHeight; cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); };
  size(); addEventListener("resize", size);
  const draw = now => {
    const T = (now - t0) / 1000; const accent = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#cc0000";
    ctx.clearRect(0, 0, W, H); ctx.lineWidth = 1.2; ctx.lineCap = "round";
    for (const b of bikes) {
      const sc = Math.min(W, H) * b.size, ang = T * b.speed + b.phase, cx = b.cx * W, cy = b.cy * H, tilt = b.rx + Math.sin(T * .3 + b.phase) * .08;
      const ca = Math.cos(ang), sa = Math.sin(ang), ct = Math.cos(tilt), st = Math.sin(tilt);
      for (const [x1, y1, z1, x2, y2, z2] of b.segs) {
        const p = (x, y, z) => { const rx = x * ca + z * sa, rz = -x * sa + z * ca; const ry = y * ct - rz * st, rz2 = y * st + rz * ct;
          const k = 3.2 / (3.2 + rz2); return [cx + rx * sc * k, cy - ry * sc * k, rz2]; };
        const a = p(x1, y1, z1), c = p(x2, y2, z2); const depth = (a[2] + c[2]) / 2;
        ctx.strokeStyle = accent; ctx.globalAlpha = Math.max(.08, Math.min(.9, .55 - depth * .35));
        ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(c[0], c[1]); ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;
  };
  if (reduce) { draw(t0); return; }
  const loop = now => { draw(now); requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
}
