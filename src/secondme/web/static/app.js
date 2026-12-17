/* SecondMe UI — plain JS single-page app (no build step, works offline). */
"use strict";

const API = "/api/v1";
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const view = $("#view");

// ================================================================ icons (Lucide-style line icons)
const ICONS = {
  home: '<path d="m3 9.5 9-7 9 7V20a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 20z"/><path d="M9.5 21.5V13h5v8.5"/>',
  chat: '<path d="M21 14.5a2 2 0 0 1-2 2H8l-5 4.5V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  memory: '<path d="m12 2.5 9.5 4.8-9.5 4.8-9.5-4.8z"/><path d="m2.5 16.7 9.5 4.8 9.5-4.8"/><path d="m2.5 12 9.5 4.8 9.5-4.8"/>',
  book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2.5H20v19H6.5A2.5 2.5 0 0 1 4 19V5a2.5 2.5 0 0 1 2.5-2.5z"/>',
  graph: '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="m8.2 13.3 7.6 4.4M15.8 6.3l-7.6 4.4"/>',
  zap: '<path d="M13 2.5 4 14h7.5l-1 7.5L20 10h-7.5z"/>',
  bot: '<rect x="4" y="8" width="16" height="12" rx="2.5"/><path d="M12 8V4.5M9 4.5h6M9.5 13.5v1.5M14.5 13.5v1.5"/>',
  users: '<path d="M16 20.5v-1.5a4 4 0 0 0-4-4H6.5a4 4 0 0 0-4 4v1.5"/><circle cx="9.25" cy="7.5" r="3.75"/><path d="M21.5 20.5v-1.5a4 4 0 0 0-3-3.85M15.5 3.75a3.75 3.75 0 0 1 0 7.5"/>',
  wand: '<path d="m4 20 11-11M14 4v3M12.5 5.5h3M19 9v3M17.5 10.5h3M19 3v1.5M18.25 3.75h1.5"/><path d="m13 7 4 4"/>',
  plug: '<path d="M12 21.5v-4.5M9 8V2.5M15 8V2.5M18 8v4a6 6 0 0 1-12 0V8z"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1.5 14h5M9.5 8h5M17.5 16h5"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20.5 20.5-4.3-4.3"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  play: '<path d="M7 4.5v15l12-7.5z"/>',
  pencil: '<path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4z"/>',
  trash: '<path d="M3.5 6h17M9 6V4h6v2M18.5 6l-.9 13.5a1.5 1.5 0 0 1-1.5 1.5H7.9a1.5 1.5 0 0 1-1.5-1.5L5.5 6"/>',
  refresh: '<path d="M20.5 12a8.5 8.5 0 1 1-2.6-6.1L20.5 8.5"/><path d="M20.5 3.5v5h-5"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  up: '<path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/>',
  upload: '<path d="M20.5 15v4a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19v-4M16.5 8 12 3.5 7.5 8M12 3.5V15"/>',
  copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4.5A1.5 1.5 0 0 1 3 13.5v-9A1.5 1.5 0 0 1 4.5 3h9A1.5 1.5 0 0 1 15 4.5V5"/>',
  link: '<path d="M10 13.5a4.5 4.5 0 0 0 6.8.5l2.9-2.9a4.5 4.5 0 0 0-6.4-6.4l-1.6 1.6"/><path d="M14 10.5a4.5 4.5 0 0 0-6.8-.5l-2.9 2.9a4.5 4.5 0 0 0 6.4 6.4l1.6-1.6"/>',
  note: '<path d="M14 2.5H6.5A1.5 1.5 0 0 0 5 4v16a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 19 20V7.5z"/><path d="M14 2.5v5h5M9 13h6M9 17h6"/>',
  arrowout: '<path d="M7 17 17 7M8 7h9v9"/>',
  cpu: '<rect x="5.5" y="5.5" width="13" height="13" rx="2"/><path d="M9.5 9.5h5v5h-5zM9.5 2.5v3M14.5 2.5v3M9.5 18.5v3M14.5 18.5v3M2.5 9.5h3M2.5 14.5h3M18.5 9.5h3M18.5 14.5h3"/>',
  terminal: '<path d="m4.5 17 6-5-6-5M12.5 19h7"/>',
  bell: '<path d="M6 8.5a6 6 0 0 1 12 0c0 6.5 3 8 3 8H3s3-1.5 3-8"/><path d="M10.3 20a1.9 1.9 0 0 0 3.4 0"/>',
  shield: '<path d="M12 21.5s8-3.5 8-10V5l-8-3-8 3v6.5c0 6.5 8 10 8 10z"/>',
  clip: '<path d="m21 11.5-8.6 8.6a5.5 5.5 0 0 1-7.8-7.8l8.6-8.6a3.7 3.7 0 0 1 5.2 5.2l-8.6 8.6a1.8 1.8 0 0 1-2.6-2.6l8-8"/>',
  wrench: '<path d="M14.7 6.3a4 4 0 0 0-5.3 5.3L3.5 17.5a1.5 1.5 0 0 0 2.1 2.1l5.9-5.9a4 4 0 0 0 5.3-5.3l-2.6 2.6-2.1-.5-.5-2.1z"/>',
  calendar: '<rect x="3.5" y="5" width="17" height="15.5" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
  globe: '<circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19M12 2.5c2.6 2.7 4 6 4 9.5s-1.4 6.8-4 9.5c-2.6-2.7-4-6-4-9.5s1.4-6.8 4-9.5z"/>',
  branch: '<circle cx="6" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="7" r="2.5"/><path d="M6 7.5v9M18 9.5c0 4-4 4.5-9.5 7.5"/>',
  board: '<rect x="3" y="3.5" width="18" height="17" rx="2"/><path d="M9 3.5v17M15 3.5v17M5.5 7.5h1.5M11 7.5h2M11 11h2M17 7.5h1.5"/>',
  mail: '<rect x="2.5" y="4.5" width="19" height="15" rx="2"/><path d="m3 6 9 7 9-7"/>',
};
// The SecondMe "Echo" mark — colours come from the theme (see --mark-* in styles.css).
const MARK = `<svg viewBox="10.25 9 82 82" aria-hidden="true"><circle class="mk-solid" cx="40" cy="50" r="26"/>
  <circle class="mk-ring" cx="60" cy="50" r="26" stroke-width="5"/><path class="mk-lens" d="M50 26 A26 26 0 0 1 50 74 A26 26 0 0 1 50 26 Z"/></svg>`;
// App icon tile (logo on ink), used for the assistant avatar and the chat hero.
const TILE = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" rx="22.5" fill="#0E0F13"/><g transform="translate(50 50) scale(0.78) translate(-51.25 -50)"><circle cx="40" cy="50" r="26" fill="#F4F4EF"/><circle cx="60" cy="50" r="26" fill="none" stroke="#C6F432" stroke-width="6"/><path d="M50 26 A26 26 0 0 1 50 74 A26 26 0 0 1 50 26 Z" fill="#C6F432"/></g></svg>`;
const icon = (name, cls = "") => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ""}</svg>`;

// ================================================================ helpers
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// session: signed-in user, their workspaces, the active one (remembered per browser)
const session = { user: null, workspaces: [], workspace: null, status: null };
const WS_KEY = "secondme.workspace";
const savedWorkspace = () => { try { return localStorage.getItem(WS_KEY) || ""; } catch { return ""; } };
const saveWorkspace = (id) => { try { id ? localStorage.setItem(WS_KEY, id) : localStorage.removeItem(WS_KEY); } catch { /* ignore */ } };

async function api(path, { method = "GET", body, form } = {}) {
  // X-Requested-With: CSRF guard for cookie sessions. X-Workspace: which workspace we act in.
  const opts = { method, headers: { "X-Requested-With": "secondme" } };
  if (savedWorkspace()) opts.headers["X-Workspace"] = savedWorkspace();
  if (form) opts.body = form;
  else if (body !== undefined) { opts.body = JSON.stringify(body); opts.headers["Content-Type"] = "application/json"; }
  const res = await fetch(API + path, opts);
  const json = await res.json().catch(() => ({}));
  if (res.status === 401 && !path.startsWith("/auth/")) { showAuth(); throw new Error("Please sign in"); }
  if (!res.ok || json.success === false) {
    let detail = json.detail ?? json.message ?? res.statusText;
    if (Array.isArray(json.errors)) detail = json.errors.map((e) => `${e.field || e.loc?.join(".") || ""}: ${e.message || e.msg}`).join("; ");
    else if (typeof detail !== "string") detail = JSON.stringify(detail);
    throw new Error(detail);
  }
  return json.data;
}

function toast(message, isError = false) {
  const el = document.createElement("div");
  el.className = "toast" + (isError ? " err" : "");
  el.textContent = message;
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), isError ? 7000 : 3000);
}

// ================================================================ notifications (alarms)
const LEVEL_ICON = { info: "bell", success: "check", warning: "shield", error: "x" };
const notif = { known: new Set(), started: false, items: [], unread: 0 };
/** A notification as a pop-up (click to open its page). */
function alarmToast(n) {
  const el = document.createElement("button");
  el.className = `toast alarm ${n.level}`;
  el.innerHTML = `${icon(LEVEL_ICON[n.level] || "bell", "sm")}<div><b>${esc(n.title)}</b>${n.body ? `<div class="small">${esc(n.body).slice(0, 220)}</div>` : ""}</div>`;
  el.onclick = () => { openNotification(n); el.remove(); };
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), n.level === "error" || n.level === "warning" ? 12000 : 6000);
}
async function openNotification(n) {
  if (!n.read_at) { try { await api(`/notifications/${n.id}/read`, { method: "POST" }); } catch { /* ignore */ } }
  $("#notif-panel").hidden = true;
  if (n.link) location.hash = n.link.replace(/^#/, "#");
  pollNotifications();
}
function drawNotifications() {
  const badge = $("#bell-n");
  badge.hidden = !notif.unread;
  badge.textContent = notif.unread > 99 ? "99+" : String(notif.unread);
  const panel = $("#notif-panel");
  if (panel.hidden) return;
  panel.innerHTML = `<div class="card-head"><h2>Notifications</h2>${notif.unread ? `<button class="btn ghost sm" id="notif-all">Mark all read</button>` : ""}</div>
    <div class="list">${notif.items.map((n) => `<button class="li notif ${n.read_at ? "" : "unread"} ${n.level}" data-nid="${n.id}">
      <div class="ico">${icon(LEVEL_ICON[n.level] || "bell", "sm")}</div>
      <div><div class="title">${esc(n.title)}</div>${n.body ? `<div class="desc">${esc(n.body)}</div>` : ""}<div class="meta">${ago(n.created_at)}</div></div></button>`).join("")
      || empty("All quiet", "Finished runs, failures and security events show up here.")}</div>`;
  panel.onclick = async (e) => {
    if (e.target.closest("#notif-all")) { await api("/notifications/read-all", { method: "POST" }); return pollNotifications(); }
    const item = e.target.closest("[data-nid]");
    if (item) openNotification(notif.items.find((x) => x.id === item.dataset.nid));
  };
}
async function pollNotifications() {
  let r;
  try { r = await api("/notifications?limit=30"); } catch { return; }
  for (const n of r.items) {
    // pop up what arrived since the app opened (not the backlog)
    if (notif.started && !notif.known.has(n.id) && !n.read_at) alarmToast(n);
    notif.known.add(n.id);
  }
  notif.started = true;
  notif.items = r.items; notif.unread = r.unread;
  drawNotifications();
}
function startNotifications() {
  $("#bell").onclick = (e) => {
    e.stopPropagation();
    const panel = $("#notif-panel");
    panel.hidden = !panel.hidden;
    drawNotifications();
  };
  document.addEventListener("click", (e) => {
    if (!e.target.closest("#notif-panel, #bell")) $("#notif-panel").hidden = true;
  });
  pollNotifications();
  setInterval(() => { if (!document.hidden) pollNotifications(); }, 15000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) pollNotifications(); });
}

/** Location: while the app is open it sends this device's position (GPS / Wi-Fi) to SecondMe, so the brain knows
 * where you are ("near me", weather). Sent when you moved ~200 m or every 10 minutes. Off: Settings > Location. */
const geo = { watch: null, last: null, sentAt: 0 };
const geoEnabled = () => { try { return localStorage.getItem("secondme.location") !== "0"; } catch { return true; } };
function startLocation() {
  if (!navigator.geolocation || !geoEnabled() || geo.watch !== null) return;
  geo.watch = navigator.geolocation.watchPosition(sendPosition, () => { /* denied or no fix: Windows Location / IP is used */ },
    { enableHighAccuracy: true, maximumAge: 120000, timeout: 60000 });
}
function stopLocation() {
  if (geo.watch !== null) navigator.geolocation.clearWatch(geo.watch);
  geo.watch = null;
}
async function sendPosition(pos, force = false) {
  const { latitude, longitude, accuracy } = pos.coords;
  const moved = geo.last ? metresBetween(geo.last, pos.coords) : Infinity;
  if (!force && moved < 200 && Date.now() - geo.sentAt < 600000) return;
  geo.last = { latitude, longitude }; geo.sentAt = Date.now();
  try { return await api("/location", { method: "POST", body: { latitude, longitude, accuracy } }); } catch { return null; }
}
function metresBetween(a, b) {
  const rad = Math.PI / 180, dLat = (b.latitude - a.latitude) * rad, dLng = (b.longitude - a.longitude) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.latitude * rad) * Math.cos(b.latitude * rad) * Math.sin(dLng / 2) ** 2;
  return 12742000 * Math.asin(Math.sqrt(h));
}

/** Run an async action with a busy button and an error toast. */
async function busy(button, fn) {
  const label = button?.innerHTML;
  if (button) { button.disabled = true; button.innerHTML = `<span class="spin"></span>`; }
  try { return await fn(); }
  catch (err) { toast(err.message || String(err), true); }
  finally { if (button) { button.disabled = false; button.innerHTML = label; } }
}

/** Safe markdown (all text is escaped): headings, ``` code blocks, tables, nested / numbered lists, quotes,
 * rules, images, links, **bold**, *italic*, ~~strike~~ and `code`. */
function md(text) {
  return mdBlocks(String(text || "").replace(/\r\n?/g, "\n").split("\n"));
}

const MD_ITEM = /^(\s*)([-*+•]|\d{1,3}[.)])\s+(.*)$/;
const mdIndent = (line) => line.match(/^\s*/)[0].replace(/\t/g, "    ").length;

/** Block level: one pass over the lines, each block type is detected by its first line. */
function mdBlocks(lines) {
  const out = [];
  let para = [];
  const flush = () => { if (para.length) { out.push(`<p>${para.map(mdInline).join("<br>")}</p>`); para = []; } };
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    let m;
    if ((m = line.match(/^\s*(`{3,}|~{3,})\s*([\w+#.-]*)/))) {  // fenced code block
      flush();
      const fence = m[1], body = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith(fence)) body.push(lines[i++]);
      i++;  // the closing fence
      out.push(`<pre class="md-code">${m[2] ? `<span class="md-lang">${esc(m[2])}</span>` : ""}<code>${esc(body.join("\n"))}</code></pre>`);
      continue;
    }
    if (!line.trim()) { flush(); i++; continue; }
    if ((m = line.match(/^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/))) {  // heading
      flush();
      const level = Math.min(m[1].length + 1, 6);  // # -> h2: an answer is never a page title
      out.push(`<h${level}>${mdInline(m[2])}</h${level}>`);
      i++; continue;
    }
    if (/^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(line)) { flush(); out.push("<hr>"); i++; continue; }  // --- rule
    if (/^\s{0,3}>/.test(line)) {  // > quote (may hold any markdown)
      flush();
      const quote = [];
      while (i < lines.length && /^\s{0,3}>/.test(lines[i])) quote.push(lines[i++].replace(/^\s{0,3}> ?/, ""));
      out.push(`<blockquote>${mdBlocks(quote)}</blockquote>`);
      continue;
    }
    if (line.includes("|") && /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(lines[i + 1] || "")) {  // table
      flush();
      const cells = (row) => row.trim().replace(/\\\|/g, "\u0001").replace(/^\|/, "").replace(/\|$/, "")
        .split("|").map((c) => c.trim().replace(/\u0001/g, "|"));
      const aligns = cells(lines[i + 1]).map((c) => (c.endsWith(":") ? (c.startsWith(":") ? "center" : "right") : ""));
      const cell = (tag, c, n) => `<${tag}${aligns[n] ? ` style="text-align:${aligns[n]}"` : ""}>${mdInline(c)}</${tag}>`;
      const header = cells(line);
      const rows = [];
      i += 2;
      while (i < lines.length && lines[i].includes("|") && lines[i].trim()) rows.push(cells(lines[i++]));
      out.push(`<div class="md-table"><table><thead><tr>${header.map((c, n) => cell("th", c, n)).join("")}</tr></thead><tbody>${
        rows.map((r) => `<tr>${header.map((_, n) => cell("td", r[n] || "", n)).join("")}</tr>`).join("")}</tbody></table></div>`);
      continue;
    }
    if (MD_ITEM.test(line)) { flush(); const [html, next] = mdList(lines, i); out.push(html); i = next; continue; }
    para.push(line.trim());
    i++;
  }
  flush();
  return out.join("");
}

/** A list starting at lines[start]; each item's own lines (nested lists, code...) go through mdBlocks again. */
function mdList(lines, start) {
  const first = lines[start].match(MD_ITEM);
  const base = mdIndent(lines[start]);
  const ordered = /\d/.test(first[2]);
  const items = [];
  let i = start, blank = false, content = 0;  // content: the column an item's text starts at
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { blank = true; items[items.length - 1].push(""); i++; continue; }
    const indent = mdIndent(line);
    const m = line.match(MD_ITEM);
    if (m && indent <= base + 1) {
      if (/\d/.test(m[2]) !== ordered) break;  // another kind of list starts
      items.push([m[3]]);
      content = indent + m[2].length + 1;
      blank = false;
    } else if (indent > base) {  // nested list, code block or paragraph of this item
      items[items.length - 1].push(line.replace(/^\s+/, (w) => w.replace(/\t/g, "    ")).slice(Math.min(indent, content)));
    } else if (!blank && !/^\s*(`{3,}|~{3,}|#{1,6}\s|>|\|)/.test(line)) {
      items[items.length - 1].push(line.trim());  // a wrapped line of the same item
    } else break;
    i++;
  }
  while (i > start && !lines[i - 1].trim()) i--;  // leave trailing blank lines to the caller
  const tag = ordered ? "ol" : "ul";
  const startAttr = ordered && parseInt(first[2], 10) !== 1 ? ` start="${parseInt(first[2], 10)}"` : "";
  return [`<${tag}${startAttr}>${items.map((it) => `<li>${mdBlocks(it)}</li>`).join("")}</${tag}>`, i];
}

/** Inline: code spans, images and links are cut out first, so nothing inside them is formatted again. */
function mdInline(text) {
  const saved = [];
  const keep = (html) => `\u0000${saved.push(html) - 1}\u0000`;
  const safeUrl = (url) => (/^https?:\/\//i.test(url) || url.startsWith("/") ? url : "");
  let s = String(text);
  s = s.replace(/(`+)(.+?)\1(?!`)/g, (_, __, code) => keep(`<code>${esc(code.trim())}</code>`));
  s = s.replace(/!\[([^\]]*)\]\(\s*<?([^\s)>]+)>?(?:\s+"[^"]*")?\s*\)/g, (all, alt, url) => (safeUrl(url)
    ? keep(`<a class="md-img" href="${esc(url)}" target="_blank" rel="noopener"><img src="${esc(url)}" alt="${esc(alt)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.parentNode.remove()"></a>`)
    : all));
  s = s.replace(/\[([^\]]+)\]\(\s*<?([^\s)>]+)>?(?:\s+"[^"]*")?\s*\)/g, (all, label, url) => (safeUrl(url)
    ? keep(`<a href="${esc(url)}" target="_blank" rel="noopener">${mdFormat(esc(label))}</a>`) : all));
  s = s.replace(/https?:\/\/[^\s<>"']+[^\s<>"'.,;:!?)\]]/g, (url) => keep(`<a href="${esc(url)}" target="_blank" rel="noopener">${esc(url)}</a>`));
  s = mdFormat(esc(s));
  return s.replace(/\u0000(\d+)\u0000/g, (_, n) => saved[Number(n)]);
}
const mdFormat = (html) => html
  .replace(/\*\*\*(\S(?:.*?\S)?)\*\*\*/g, "<strong><em>$1</em></strong>")
  .replace(/\*\*(\S(?:.*?\S)?)\*\*/g, "<strong>$1</strong>")
  .replace(/(^|\W)__(\S(?:.*?\S)?)__(?!\w)/g, "$1<strong>$2</strong>")
  .replace(/(^|[^*\w])\*([^\s*](?:.*?[^\s*])?)\*(?!\w)/g, "$1<em>$2</em>")
  .replace(/(^|\W)_([^\s_](?:.*?[^\s_])?)_(?!\w)/g, "$1<em>$2</em>")
  .replace(/~~(\S(?:.*?\S)?)~~/g, "<del>$1</del>");

const ago = (iso) => {
  if (!iso) return "";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
};
const host = (url) => { try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return ""; } };
const csv = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);
const tagsHtml = (tags) => (tags || []).map((t) => `<button class="tag" data-tag="${esc(t)}">${esc(t)}</button>`).join("");
const head = (title, sub, actions = "") =>
  `<header class="page-head"><div><h1>${title}</h1>${sub ? `<p>${sub}</p>` : ""}</div><div class="actions">${actions}</div></header>`;
const empty = (title, text = "") => `<div class="empty"><h3>${title}</h3>${text}</div>`;
const field = (label, input, hint = "") => `<label class="field">${label}${hint ? ` <span class="hint">${hint}</span>` : ""}${input}</label>`;

/** Pager under a list: "21–40 of 134   ‹ 1 … 2 3 4 … 7 ›". `p` = {page, pages, total, page_size}. */
function pagerHtml(p, noun = "items") {
  if (!p || !p.total) return "";
  if (p.pages <= 1) return `<div class="pager"><span class="muted small">${p.total} ${noun}</span></div>`;
  const from = (p.page - 1) * p.page_size + 1, to = Math.min(p.total, p.page * p.page_size);
  const nums = [];
  for (let n = 1; n <= p.pages; n++) {
    if (n === 1 || n === p.pages || Math.abs(n - p.page) <= 1) nums.push(n);
    else if (nums[nums.length - 1] !== "…") nums.push("…");
  }
  return `<div class="pager"><span class="muted small">${from}–${to} of ${p.total} ${noun}</span><div class="pages">
    <button class="btn ghost sm" data-page="${p.page - 1}" ${p.page <= 1 ? "disabled" : ""} title="Previous page">‹</button>
    ${nums.map((n) => n === "…" ? `<span class="muted small">…</span>`
      : `<button class="btn sm ${n === p.page ? "on" : "ghost"}" data-page="${n}">${n}</button>`).join("")}
    <button class="btn ghost sm" data-page="${p.page + 1}" ${p.page >= p.pages ? "disabled" : ""} title="Next page">›</button></div></div>`;
}
const onPager = (el, go) => { el.onclick = (e) => { const b = e.target.closest("[data-page]"); if (b && !b.disabled) go(Number(b.dataset.page)); }; };
/** Client-side page of an array (same shape as the server's pages). */
const pageOf = (items, page, size) => {
  const pages = Math.max(1, Math.ceil(items.length / size));
  page = Math.min(Math.max(1, page), pages);
  return { items: items.slice((page - 1) * size, page * size), total: items.length, page, page_size: size, pages };
};

// ================================================================ shell
const NAV = [
  ["", [["home", "home", "Home"], ["brain", "chat", "Ask brain"]]],
  ["Knowledge", [["memory", "memory", "Memory"], ["knowledge", "book", "Library"], ["map", "graph", "Map"]]],
  ["Agents", [["skills", "zap", "Skills"], ["agents", "bot", "Agents"], ["teams", "users", "Teams"], ["tools", "wrench", "Tools"], ["builder", "wand", "Builder"]]],
  ["Work", [["work", "board", "Repos & work"], ["connections", "link", "Connections"], ["watches", "bell", "Alerts"]]],
  ["System", [["integrations", "plug", "Integrations"], ["settings", "sliders", "Settings"], ["account", "users", "Account"], ["audit", "shield", "Audit log"]]],
];
$("#sidebar").innerHTML = `
  <div class="brand">${MARK}<span>SecondMe</span>
    <button class="bell" id="bell" title="Notifications" aria-label="Notifications">${icon("bell")}<span class="bell-n" id="bell-n" hidden></span></button></div>
  <div class="notif-panel card" id="notif-panel" hidden></div>
  <select id="ws-switch" class="ws-switch" title="Workspace"></select>
  <button class="search-btn" id="open-palette">${icon("search", "sm")}<span>Search or capture…</span><kbd>Ctrl K</kbd></button>
  ${NAV.map(([label, items]) => `${label ? `<div class="nav-label">${label}</div>` : ""}<nav class="nav">${items.map(([route, ic, text]) =>
    `<a href="#/${route}" data-route="${route}">${icon(ic)}<span>${text}</span></a>`).join("")}</nav>`).join("")}
  <div class="side-foot"><a class="model-status" id="ai-status" href="#/settings"><span class="dot"></span><span class="txt">…</span></a>
    <a class="model-status" id="me-link" href="#/account"></a></div>`;

async function refreshStatus() {
  try {
    const st = (await api("/settings")).status;
    const extra = st.providers.length > 1 ? ` +${st.providers.length - 1}` : "";
    $("#ai-status").innerHTML = `<span class="dot ${st.online ? "on" : ""}"></span><span class="txt">${
      st.online ? `${esc(st.provider)} · ${esc(st.model)}${extra}` : "Offline — add a model"}</span>`;
  } catch { /* ignore */ }
}

// shared caches
const cache = { tools: [], skills: [], agents: [], teams: [], providers: [], runners: [] };
async function loadCatalog() {
  const [tools, skills, agents, teams, settings, runners] = await Promise.all([
    api("/brain/tools"), api("/skills"), api("/agents"), api("/teams"), api("/settings"), api("/runners"),
  ]);
  Object.assign(cache, { tools: tools.items, skills: skills.items, agents: agents.items, teams: teams.items,
    providers: settings.providers, runners: runners.items });
}
const runnerOnline = (r) => r.last_seen_at && (Date.now() - new Date(r.last_seen_at).getTime()) < 90000;

/** Poll a background job and render its live progress; resolves with the final job. */
async function followJob(jobId, el, { onDone } = {}) {
  let since = 0;
  const lines = [];
  const draw = (job) => {
    const running = !["done", "failed", "cancelled"].includes(job.status);
    el.innerHTML = `<div class="live">
      <div class="row"><span class="badge ${job.status === "done" ? "ok" : job.status === "failed" ? "" : "accent"}">${running ? `<span class="spin"></span>` : ""}${esc(job.status)}</span>
        <span class="muted small">${esc(job.title)}</span><span class="spacer"></span>
        ${running ? `<button class="btn ghost sm danger" data-cancel="${job.id}">Cancel</button>` : ""}</div>
      ${lines.length ? `<div class="events">${lines.map((e) => `<div class="ev ev-${esc(e.kind)}"><span class="muted">${esc((e.at || "").slice(11, 19))}</span>
        <span>${esc(e.message || e.kind)}${e.model ? ` <span class="badge">${icon("cpu")}${esc(e.model)}</span>` : ""}${
          e.files?.length ? ` <span class="badge">${e.files.length} files</span>` : ""}</span></div>`).join("")}</div>` : ""}
      ${job.error ? `<p style="color:var(--err)" class="small mt">${esc(job.error)}</p>` : ""}</div>`;
  };
  el.onclick = async (e) => {
    const b = e.target.closest("[data-cancel]");
    if (b) await busy(b, () => api(`/jobs/${b.dataset.cancel}/cancel`, { method: "POST" }));
  };
  for (;;) {
    const job = await api(`/jobs/${jobId}?since=${since}`);
    lines.push(...job.events.filter((e) => e.kind !== "heartbeat"));
    since = job.event_count;
    draw(job);
    if (["done", "failed", "cancelled"].includes(job.status)) { onDone?.(job); return job; }
    if (!document.body.contains(el)) return job;  // user navigated away; the job keeps running
    await new Promise((r) => setTimeout(r, 1000));
  }
}
const providerName = (id) => (id ? cache.providers.find((p) => p.id === id)?.name || "missing provider" : "Default model");
const providerSelect = (selected = "") => field("Model", `<select name="provider_id"><option value="">Default model</option>${cache.providers.map((p) =>
  `<option value="${p.id}" ${p.id === selected ? "selected" : ""}>${esc(p.name)} · ${esc(p.model)}</option>`).join("")}</select>`,
  "Mix providers inside one team.");

// recent project folders for worker runs (browser storage is optional)
const recentDirs = () => { try { return JSON.parse(localStorage.getItem("secondme.dirs") || "[]"); } catch { return []; } };
const rememberDir = (dir) => {
  if (!dir) return;
  try { localStorage.setItem("secondme.dirs", JSON.stringify([dir, ...recentDirs().filter((d) => d !== dir)].slice(0, 8))); } catch { /* ignore */ }
};
const WORKERS = {
  "": ["Thinker", "Plans, researches and reviews — answers in text."],
  coder: ["Built-in coder", "Edits files in the project folder with SecondMe's own agent — works with any provider, incl. vLLM / Ollama."],
  "claude-code": ["Claude Code", "Runs Claude Code headless in the folder (your Claude login, or an Anthropic-compatible provider)."],
  cli: ["CLI tool", "Runs any coding CLI (Aider, Codex, Gemini…) from a command template."],
};
const CLI_PRESETS = {
  Aider: "aider --yes-always --no-auto-commits --model openai/{model} --openai-api-base {base_url} --openai-api-key {api_key} --message {task}",
  Codex: "codex exec --full-auto {task}",
  Gemini: "gemini --yolo -p {task}",
};

// ================================================================ resources
function resourceRow(r) {
  const title = r.url
    ? `<a href="${esc(r.url)}" target="_blank" rel="noopener" data-open="${r.id}">${esc(r.title)}</a>`
    : esc(r.title);
  return `<div class="li" data-id="${r.id}">
    <div class="ico">${icon(r.url ? "link" : "note", "sm")}</div>
    <div>
      <div class="title">${title}</div>
      ${r.summary ? `<div class="desc">${esc(r.summary)}</div>` : ""}
      <div class="meta">${r.url ? `<span>${esc(host(r.url))}</span><span class="sep"></span>` : ""}${r.category ? `<span>${esc(r.category)}</span><span class="sep"></span>` : ""}
        <span>${ago(r.created_at)}</span>${r.open_count ? `<span class="sep"></span><span>opened ${r.open_count}×</span>` : ""}
        ${r.tags?.length ? `<span class="tags" style="margin-left:4px">${tagsHtml(r.tags)}</span>` : ""}</div>
    </div>
    <div class="acts">
      <button class="btn ghost icon sm" data-act="refresh" title="Re-fetch and re-summarize">${icon("refresh")}</button>
      <button class="btn ghost icon sm" data-act="edit" title="Edit tags">${icon("pencil")}</button>
      <button class="btn ghost icon sm danger" data-act="delete" title="Delete">${icon("trash")}</button>
    </div></div>`;
}

function wireResourceList(container, onChange, onTag) {
  container.addEventListener("click", async (e) => {
    const openLink = e.target.closest("[data-open]");
    if (openLink) { api(`/resources/${openLink.dataset.open}/open`, { method: "POST" }).catch(() => {}); return; }
    const tagBtn = e.target.closest("[data-tag]");
    if (tagBtn) { onTag ? onTag(tagBtn.dataset.tag) : (location.hash = `#/knowledge?tag=${encodeURIComponent(tagBtn.dataset.tag)}`); return; }
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const id = btn.closest(".li").dataset.id;
    if (btn.dataset.act === "delete") {
      if (!confirm("Delete this item?")) return;
      await busy(btn, async () => { await api(`/resources/${id}`, { method: "DELETE" }); toast("Deleted"); onChange(); });
    } else if (btn.dataset.act === "refresh") {
      await busy(btn, async () => { await api(`/resources/${id}/refresh`, { method: "POST" }); toast("Refreshed"); onChange(); });
    } else if (btn.dataset.act === "edit") {
      const current = $$(".tag", btn.closest(".li")).map((t) => t.dataset.tag).join(", ");
      const next = prompt("Tags (comma separated)", current);
      if (next === null) return;
      await busy(btn, async () => { await api(`/resources/${id}`, { method: "PATCH", body: { tags: csv(next) } }); onChange(); });
    }
  });
}

/** URL(s) -> saved links; anything else -> a note. */
async function capture(text, button) {
  const urls = text.match(/https?:\/\/[^\s<>"')\]]+/g) || [];
  return busy(button, async () => {
    if (urls.length) {
      for (const url of urls) {
        const r = await api("/resources/url", { method: "POST", body: { url: url.replace(/[.,;:!?]+$/, ""), note: text.replace(url, "").trim() } });
        toast(r.created ? `Saved · ${r.resource.title}` : `Already saved · ${r.resource.title}`);
      }
    } else {
      await api("/resources/note", { method: "POST", body: { title: text.split("\n")[0].slice(0, 80), text } });
      toast("Note saved");
    }
    return true;
  });
}

// ================================================================ pages
const pages = {};

pages.home = async () => {
  const d = await api("/activity/dashboard");
  const t = d.totals;
  const max = Math.max(1, ...d.activity_by_day.map((x) => x.count));
  const firstRun = t.resources + t.notes + t.memories === 0;
  view.innerHTML = `<div class="page">
    ${head("Home", "Everything you save, remember and run — in one place.",
      `<a class="btn" href="#/knowledge">${icon("upload")}Import bookmarks</a><a class="btn primary" href="#/brain">${icon("chat")}Ask brain</a>`)}
    <div class="card capture" style="margin-bottom:16px">${icon("plus")}
      <input id="cap" placeholder="Paste a link or jot a note — Enter to save" autofocus>
      <button class="btn primary" id="cap-btn">Save</button></div>
    ${firstRun ? `<div class="card card-body row" style="margin-bottom:16px"><div class="spacer"><h2>Start with what you already have</h2>
      <p class="muted">Import browser bookmarks, your Claude Code memories, or load a few demo tools.</p></div>
      <a class="btn" href="#/knowledge">Bookmarks</a><a class="btn" href="#/memory">Claude memories</a><button class="btn" id="demo">Demo data</button></div>` : ""}
    <div class="card stats" style="margin-bottom:16px">
      ${[["resources", "Links"], ["notes", "Notes"], ["memories", "Memories"], ["skills", "Skills"], ["agents", "Agents"], ["teams", "Teams"]]
        .map(([k, l]) => `<div class="stat"><div class="n">${t[k]}</div><div class="l">${l}</div></div>`).join("")}
    </div>
    <div class="cols">
      <div class="stack">
      <section class="card"><div class="card-head"><h2>Recently saved</h2><a class="btn ghost sm" href="#/knowledge">View all</a></div>
        <div class="list" id="recent">${d.recent.map(resourceRow).join("") || empty("Nothing saved yet", "Paste a link above.")}</div></section>
      <section class="card"><div class="card-head"><h2>Forgotten</h2><span class="hint">Saved a while ago, never opened</span></div>
        <div class="list" id="forgotten">${d.forgotten.map(resourceRow).join("") || empty("Nothing forgotten", "Items show up here a few days after you save them.")}</div></section>
      </div>
      <div class="stack">
      <section class="card"><div class="card-head"><h2>Activity</h2><span class="hint">Last ${d.activity_by_day.length} days</span></div>
        <div class="card-body"><div class="bars">${d.activity_by_day.map((x) => `<div class="${x.count ? "has" : ""}" title="${x.day}: ${x.count}" style="height:${Math.max(4, (x.count / max) * 100)}%"></div>`).join("")}</div>
        <div class="bars-axis"><span>${d.activity_by_day[0]?.day.slice(5) || ""}</span><span>today</span></div>
        <div class="tags mt">${d.activity_by_kind.map(([k, n]) => `<span class="badge">${esc(k.replace(/_/g, " "))} <b>${n}</b></span>`).join("")}</div></div></section>
      <section class="card"><div class="card-head"><h2>Interests</h2><span class="hint">From your tags</span></div>
        <div class="card-body"><div class="tags">${d.top_tags.map(([tag, n]) => `<button class="tag" data-tag="${esc(tag)}">${esc(tag)} <span style="opacity:.6;margin-left:4px">${n}</span></button>`).join("") || `<span class="muted">Tags appear as you save things.</span>`}</div>
        <div class="tags mt">${d.categories.map(([c, n]) => `<span class="badge solid">${esc(c)} ${n}</span>`).join("")}</div></div></section>
      </div>
    </div></div>`;
  const doCapture = async () => {
    const value = $("#cap").value.trim();
    if (value && await capture(value, $("#cap-btn"))) { $("#cap").value = ""; pages.home(); }
  };
  $("#cap-btn").onclick = doCapture;
  $("#cap").onkeydown = (e) => { if (e.key === "Enter") doCapture(); };
  $("#demo")?.addEventListener("click", (e) => busy(e.currentTarget, async () => { await api("/system/demo-data", { method: "POST" }); pages.home(); }));
  $$("#forgotten, #recent").forEach((el) => wireResourceList(el, pages.home));
  $$(".card-body .tag").forEach((el) => el.addEventListener("click", () => { location.hash = `#/knowledge?tag=${encodeURIComponent(el.dataset.tag)}`; }));
};

// -- ask brain
const chatState = { conversationId: null, messages: [] };
/** Friendly names for what the brain is doing. */
const STEP_NAMES = {
  web_search: "Searching the web", read_url: "Reading a web page", search_knowledge: "Searching your library",
  recall: "Recalling your memories", remember: "Saving a memory", save_url: "Saving a link", save_note: "Saving a note",
  run_python: "Running code", read_file: "Reading a file", list_files: "Looking at your files", create_tool: "Preparing a new tool",
  youtube_search: "Searching YouTube", youtube_channel_latest: "Finding the channel's latest videos",
  gmail_search: "Searching Gmail", gmail_recent: "Reading your Gmail inbox", gmail_read: "Reading an email",
  gmail_send: "Preparing an email", gmail_reply: "Preparing a reply", outlook_recent: "Reading your Outlook inbox",
  outlook_search: "Searching Outlook", outlook_read: "Reading an email", outlook_send: "Preparing an email",
  outlook_calendar: "Reading your calendar", calendar_events: "Reading your calendar", drive_search: "Searching Drive",
  onedrive_search: "Searching OneDrive", places_search: "Searching Google Maps", weather: "Checking the weather",
  watch_create: "Creating an alert", run_team: "Starting a team in the background", run_agent_background: "Starting an agent in the background",
  run_skill: "Running a skill", find_skills: "Looking for skills on GitHub", run_subagents: "Running sub-agents in parallel",
  create_image: "Creating a picture", image_search: "Searching for pictures",
};
const stepName = (tool) => STEP_NAMES[tool] || (tool.includes("__") ? `Using ${tool.replace("__", " › ")}` : tool.replace(/_/g, " "));
/** Fold one live event into the pending answer's step list. */
function applyStep(m, ev) {
  const steps = m.steps;
  if (ev.kind === "tool_start") steps.push({ text: stepName(ev.tool), detail: ev.message, tool: ev.tool, state: "run" });
  else if (ev.kind === "tool_done") {
    const step = [...steps].reverse().find((x) => x.tool === ev.tool && x.state === "run");
    if (step) { step.state = ev.ok === false ? "err" : "ok"; if (ev.ok === false) step.detail = ev.message; }
  } else if (ev.message) {
    steps.filter((x) => x.state === "run" && !x.tool).forEach((x) => { x.state = "ok"; });
    steps.push({ text: ev.message, state: "run", kind: ev.kind });
  }
}
const stepsHtml = (steps) => steps.map((x) => `<div class="step ${x.state}">${x.state === "run" ? `<span class="spin"></span>`
  : icon(x.state === "err" ? "x" : "check", "sm")}<span>${esc(x.text)}${x.detail ? ` <span class="muted">· ${esc(String(x.detail).slice(0, 90))}</span>` : ""}</span></div>`).join("");
/** POST /brain/chat/stream: calls onEvent for each live step, resolves with the final answer. */
async function streamChat(body, onEvent) {
  const headers = { "Content-Type": "application/json", "X-Requested-With": "secondme" };
  const ws = savedWorkspace();
  if (ws) headers["X-Workspace"] = ws;
  const res = await fetch(API + "/brain/chat/stream", { method: "POST", headers, body: JSON.stringify(body), credentials: "same-origin" });
  if (!res.ok || !res.body) throw new Error(`stream unavailable (${res.status})`);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let cut;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, cut); buffer = buffer.slice(cut + 2);
      const line = chunk.split("\n").find((l) => l.startsWith("data: "));
      if (!line) continue;
      const ev = JSON.parse(line.slice(6));
      if (ev.type === "progress") onEvent(ev);
      else if (ev.type === "done") return ev.data;
      else if (ev.type === "error") { const err = new Error(ev.message); err.status = ev.status; throw err; }
    }
  }
  throw new Error("The answer stream ended early");
}
const parseJson = (text) => { try { return JSON.parse(text); } catch { return null; } };
/** Players for media an answer talks about: YouTube, Vimeo, Spotify, and maps for places (at most 4).
 * Embeds need to say which site they are on (YouTube error 153 otherwise) while SecondMe's pages send no
 * Referer, so only these iframes send the site's origin. */
const youtubeIds = (text) => [...new Set([...String(text || "").matchAll(/(?:youtube\.com\/watch\?v=|youtu\.be\/|"video_id":\s*")([\w-]{11})/g)].map((m) => m[1]))];
function mediaEmbeds(answer, toolResults = "") {
  const text = String(answer || "");
  const frames = [];
  const yt = youtubeIds(text).length ? youtubeIds(text) : youtubeIds(toolResults).slice(0, 1);
  yt.slice(0, 3).forEach((id) => frames.push({ src: `https://www.youtube-nocookie.com/embed/${id}?rel=0&origin=${encodeURIComponent(location.origin)}`,
    link: `https://www.youtube.com/watch?v=${id}`, label: "YouTube", ratio: "16 / 9" }));
  [...new Set([...text.matchAll(/vimeo\.com\/(\d{6,12})/g)].map((m) => m[1]))].slice(0, 2).forEach((id) =>
    frames.push({ src: `https://player.vimeo.com/video/${id}`, link: `https://vimeo.com/${id}`, label: "Vimeo", ratio: "16 / 9" }));
  [...new Set([...text.matchAll(/open\.spotify\.com\/(track|album|playlist|episode|show)\/([A-Za-z0-9]{10,40})/g)].map((m) => `${m[1]}/${m[2]}`))].slice(0, 2)
    .forEach((path) => frames.push({ src: `https://open.spotify.com/embed/${path}`, link: `https://open.spotify.com/${path}`, label: "Spotify", ratio: "auto", height: 152 }));
  const place = [...String(toolResults).matchAll(/"lat":\s*([\d.-]+),\s*"lng":\s*([\d.-]+)/g)][0];
  if (place) frames.push({ src: `https://maps.google.com/maps?q=${place[1]},${place[2]}&z=15&output=embed`,
    link: `https://www.google.com/maps?q=${place[1]},${place[2]}`, label: "Google Maps", ratio: "16 / 9" });
  return frames.length ? `<div class="videos">${frames.slice(0, 4).map((f) => `<div class="video">
    <iframe src="${esc(f.src)}" title="${f.label}" referrerpolicy="strict-origin-when-cross-origin"
      style="aspect-ratio:${f.ratio};${f.height ? `height:${f.height}px` : ""}"
      allow="accelerometer; autoplay; clipboard-write; encrypted-media; picture-in-picture; fullscreen" allowfullscreen loading="lazy"></iframe>
    <a class="small muted" href="${esc(f.link)}" target="_blank" rel="noopener">${icon("arrowout", "sm")}Open on ${f.label}</a></div>`).join("")}</div>` : "";
}
const videoEmbeds = mediaEmbeds;
/** An email an agent prepared: the person sends or discards it. */
const approvalCard = (a) => `<div class="approval card" data-approval="${esc(a.id)}">
  <div class="card-head"><h2>${icon("mail", "sm")} Send this email?</h2><span class="badge accent">needs your approval</span></div>
  <div class="card-body stack">
    <div class="meta"><b>To</b>&nbsp;${esc(a.to || "the sender")}${a.cc ? ` · <b>Cc</b>&nbsp;${esc(a.cc)}` : ""}</div>
    <div class="title">${a.message_id && !a.subject ? "Reply" : esc(a.subject || "")}</div><pre class="mailbody">${esc(a.body)}</pre>
    <div class="row end"><button class="btn ghost" data-decide="reject">Discard</button><button class="btn primary" data-decide="approve">${icon("up", "sm")}Send</button></div>
  </div></div>`;
const eventCard = (a) => `<div class="approval card" data-approval="${esc(a.id)}">
  <div class="card-head"><h2>${icon("calendar", "sm")} Create this event?</h2><span class="badge accent">needs your approval</span></div>
  <div class="card-body stack">
    <div class="title">${esc(a.summary)}</div>
    <div class="meta">${esc(a.start)} → ${esc(a.end)}${a.attendees?.length ? ` · invites ${a.attendees.map(esc).join(", ")}` : ""}</div>
    ${a.description ? `<pre class="mailbody">${esc(a.description)}</pre>` : ""}
    <div class="row end"><button class="btn ghost" data-decide="reject">Discard</button><button class="btn primary" data-decide="approve">${icon("check", "sm")}Create</button></div>
  </div></div>`;
const toolCard = (a) => `<div class="approval card" data-approval="${esc(a.id)}">
  <div class="card-head"><h2>${icon("wrench", "sm")} Save new tool “${esc(a.name)}”?</h2><span class="badge accent">review the code</span></div>
  <div class="card-body stack"><div class="muted">${esc(a.description || "")}</div>
    <pre class="mailbody mono">${esc(a.code || "")}</pre>
    <div class="row end"><button class="btn ghost" data-decide="reject">Discard</button><button class="btn primary" data-decide="approve">${icon("check", "sm")}Save tool</button></div>
  </div></div>`;
/** The right card for a prepared action (from a chat tool result or the waiting list). */
function actionCard(kind, a) {
  if (["gmail_send", "outlook_send", "gmail_reply", "outlook_reply"].includes(kind)) return approvalCard(a);
  if (["calendar_create", "calendar_create_event", "outlook_event", "outlook_create_event"].includes(kind)) return eventCard(a);
  if (kind === "create_tool") return toolCard(a);
  return "";
}
async function decideApproval(button) {
  const card = button.closest("[data-approval]");
  const ok = button.dataset.decide === "approve";
  await busy(button, async () => {
    await api(`/approvals/${card.dataset.approval}/${ok ? "approve" : "reject"}`, { method: "POST" });
    card.querySelector(".card-body").innerHTML = `<div class="muted">${ok ? "Done — you'll get a notification when it's finished." : "Discarded."}</div>`;
  });
}
pages.brain = async () => {
  view.innerHTML = `<div class="chat">
    <div class="chat-head"><div class="row">${icon("chat")}<h2>Ask brain</h2></div>
      <button class="btn ghost sm" id="new-chat">${icon("plus")}New chat</button></div>
    <div class="chat-scroll" id="scroll"><div class="chat-col" id="msgs"></div></div>
    <div class="composer-wrap">
      <div class="attachments" id="attachments"></div>
      <div class="composer"><button class="btn ghost icon" id="attach" type="button" title="Attach files (Excel, CSV, PDF, Word, images…)">${icon("clip")}</button>
        <input type="file" id="attach-input" multiple hidden>
        <button class="btn ghost icon web-toggle" id="web" type="button" aria-pressed="false"
          title="Search the web before answering (people, companies, news, anything recent)">${icon("globe")}</button>
        <textarea id="ask" rows="1" placeholder="Ask about your tools, memories, or hand work to a team…"></textarea>
        <button class="btn primary" id="send" title="Send">${icon("up")}</button></div>
      <div class="composer-hint" id="composer-hint"></div>
    </div></div>`;
  const msgs = $("#msgs");
  const SUGGEST = [
    ["What AI tools have I saved?", "Search your library"],
    ["Recommend a library for building agents", "Runs the “Find the right tool” skill"],
    ["What did I forget about?", "Rediscover old saves"],
    ["Ask the Build Squad to plan a RAG app over my notes", "Hand work to a team"],
  ];
  const avatar = `<div class="avatar">${TILE}</div>`;
  const botHtml = (m) => {
    if (m.pending) return `<div class="msg-bot">${avatar}<div class="live"><div class="steps" id="live-steps">${stepsHtml(m.steps || [])}</div>
      <div class="prose writing" id="live-text">${m.text ? md(m.text) : ""}</div>
      <div class="thinking" id="live-dots" ${m.text ? "hidden" : ""}><i></i><i></i><i></i></div></div></div>`;
    const calls = (m.calls || []).map((c) => `<details class="tool"><summary>${icon(c.is_error ? "x" : "terminal", "sm")}<b>${esc(c.name)}</b>
      <span>${esc(JSON.stringify(c.arguments)).slice(0, 90)}</span></summary><pre>${esc(c.result)}</pre></details>`).join("");
    const skills = m.skills?.length ? `<div class="row" style="margin-bottom:8px"><span class="badge accent">${icon("zap")}${m.skills.map(esc).join(", ")}</span></div>` : "";
    const sources = m.sources?.length ? `<div class="sources">${icon("globe", "sm")}<span>Sources</span>${m.sources.map((x) =>
      `<a href="${esc(x.url)}" target="_blank" rel="noopener" title="${esc(x.url)}">[${x.n}] ${esc(x.title || host(x.url))}</a>`).join("")}</div>` : "";
    const webErr = m.webError ? `<div class="sources err">${icon("globe", "sm")}<span>${esc(m.webError)}</span></div>` : "";
    const stepsDone = m.steps?.length ? `<details class="steps-done"><summary>${icon("check", "sm")}${m.steps.length} step${m.steps.length > 1 ? "s" : ""}: ${esc(m.steps.map((x) => x.text).slice(0, 3).join(" · ")).slice(0, 120)}</summary>
      <div class="steps">${stepsHtml(m.steps.map((x) => ({ ...x, state: x.state === "run" ? "ok" : x.state })))}</div></details>` : "";
    const checked = m.review?.fixed
      ? `<div class="checked fixed" title="${esc((m.review.issues || []).join("\n"))}">${icon("shield", "sm")}Corrected after a check: ${esc((m.review.issues || []).join(" · ")).slice(0, 220)}</div>`
      : m.review?.checked ? `<div class="checked">${icon("check", "sm")}Checked against the tool results</div>` : "";
    const copy = `<div class="msg-acts"><button class="btn ghost sm" data-copy-msg="${chatState.messages.indexOf(m)}" title="Copy answer">${icon("copy", "sm")}Copy</button></div>`;
    const actions = (m.calls || []).map((c) => {
      const r = parseJson(c.result);
      if (r?.approval_id) return actionCard(c.name, { id: r.approval_id, ...r });
      if (c.name === "run_python" || r?.files) {  // charts / files the code made
        const files = r?.files || [];
        return files.length ? `<div class="artifacts">${files.map((f) => f.kind === "image"
          ? `<a href="${esc(f.url)}" target="_blank" rel="noopener"><img src="${esc(f.url)}" alt="${esc(f.name)}" loading="lazy"></a>`
          : `<a class="badge" href="${esc(f.url)}" target="_blank" rel="noopener">${icon("note", "sm")}${esc(f.name)}</a>`).join("")}</div>` : "";
      }
      if (c.name === "run_team" && r?.job_id) return `<div class="card bgjob" data-follow="${esc(r.job_id)}"><div class="card-head"><h2>${icon("users", "sm")} ${esc(r.team)} is working in the background</h2></div><div class="card-body" data-live></div></div>`;
      return "";
    }).join("");
    const videos = mediaEmbeds(m.text, (m.calls || []).filter((c) => ["youtube_search", "places_search"].includes(c.name)).map((c) => c.result).join(" "));
    // pictures from image_search; a broken one falls back to its thumbnail, then disappears
    const gallery = m.images?.length ? `<div class="gallery">${m.images.map((im) => `<a href="${esc(im.source || im.image)}" target="_blank"
      rel="noopener" title="${esc(im.title)}"><img src="${esc(im.image)}" alt="${esc(im.title)}" loading="lazy" referrerpolicy="no-referrer"
      ${im.thumbnail ? `data-fallback="${esc(im.thumbnail)}"` : ""} onerror="if (this.dataset.fallback) { this.src = this.dataset.fallback; delete this.dataset.fallback; } else this.parentNode.remove()"></a>`).join("")}</div>` : "";
    return `<div class="msg-bot">${avatar}<div>${skills}${calls ? `<div class="tool-calls">${calls}</div>` : ""}<div class="prose">${md(m.text)}</div>${gallery}${videos}${actions}${sources}${webErr}${checked}${stepsDone}${copy}</div></div>`;
  };
  const render = () => {
    msgs.innerHTML = chatState.messages.length
      ? chatState.messages.map((m) => (m.role === "user" ? `<div class="msg-user">${esc(m.text)}</div>` : botHtml(m))).join("")
      : `<div class="hero"><div class="echo">${TILE}</div><h1>What do you want to know?</h1><p>Your saved tools, memories, skills and teams — one question away.</p>
         <div class="suggest">${SUGGEST.map(([q, s]) => `<button data-s="${esc(q)}">${esc(q)}<span>${esc(s)}</span></button>`).join("")}</div></div>`;
    $("#scroll").scrollTop = $("#scroll").scrollHeight;
    $$("[data-follow]:not([data-following])", msgs).forEach((card) => {
      card.dataset.following = "1";
      followJob(card.dataset.follow, $("[data-live]", card));
    });
  };
  const grow = () => { const a = $("#ask"); a.style.height = "auto"; a.style.height = Math.min(a.scrollHeight, 200) + "px"; };
  // Web mode: SecondMe searches the web and reads the top pages before the model answers.
  let webOn = (() => { try { return localStorage.getItem("secondme.web") === "1"; } catch { return false; } })();
  const drawWeb = () => {
    $("#web").classList.toggle("on", webOn);
    $("#web").setAttribute("aria-pressed", String(webOn));
    $("#composer-hint").textContent = webOn
      ? "Web search on · searches the internet first and answers with sources"
      : "Searches your library and memory · the globe searches the web first · runs matching skills and teams";
  };
  $("#web").onclick = () => { webOn = !webOn; try { localStorage.setItem("secondme.web", webOn ? "1" : "0"); } catch { /* ignore */ } drawWeb(); };
  drawWeb();
  // Attachments: uploaded to your file folder; the brain reads / analyses them (run_python, read_file).
  let attached = [];
  const drawAttached = () => {
    $("#attachments").innerHTML = attached.map((f, i) => `<span class="chip">${icon("note", "sm")}${esc(f.name)}
      <button type="button" class="btn ghost icon sm" data-unattach="${i}" title="Remove">${icon("x", "sm")}</button></span>`).join("");
  };
  const upload = async (fileList) => {
    const files = [...fileList];
    if (!files.length) return;
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    try {
      const r = await api("/files", { method: "POST", form });
      attached = attached.concat(r.items); drawAttached();
      toast(`${r.items.length} file${r.items.length > 1 ? "s" : ""} ready — ask about ${r.items.length > 1 ? "them" : "it"}`);
    } catch (err) { toast(err.message, true); }
  };
  $("#attach").onclick = () => $("#attach-input").click();
  $("#attach-input").onchange = (e) => { upload(e.target.files); e.target.value = ""; };
  $("#attachments").onclick = (e) => { const b = e.target.closest("[data-unattach]"); if (b) { attached.splice(Number(b.dataset.unattach), 1); drawAttached(); } };
  const chatEl = $(".chat");
  chatEl.addEventListener("dragover", (e) => { e.preventDefault(); chatEl.classList.add("dropping"); });
  chatEl.addEventListener("dragleave", () => chatEl.classList.remove("dropping"));
  chatEl.addEventListener("drop", (e) => { e.preventDefault(); chatEl.classList.remove("dropping"); upload(e.dataTransfer.files); });
  const send = async () => {
    let text = $("#ask").value.trim();
    if (!text && !attached.length) return;
    if (attached.length) {
      text = `${text || "Look at these files."}\n\n[Attached files: ${attached.map((f) => f.name).join(", ")}]`;
      attached = []; drawAttached();
    }
    $("#ask").value = ""; grow();
    const pending = { role: "bot", pending: true, steps: [] };
    chatState.messages.push({ role: "user", text }, pending);
    render();
    const body = { message: text, conversation_id: chatState.conversationId, web: webOn };
    try {
      let r;
      try {
        let frame = 0;
        const drawText = () => {
          frame = 0;
          const el = $("#live-text");
          if (el) el.innerHTML = md(pending.text || "");
          const dots = $("#live-dots");
          if (dots) dots.hidden = Boolean(pending.text);
          const sc = $("#scroll");
          if (sc.scrollHeight - sc.scrollTop - sc.clientHeight < 160) sc.scrollTop = sc.scrollHeight;  // follow, unless you scrolled up
        };
        r = await streamChat(body, (ev) => {
          if (ev.kind === "turn") { pending.text = ""; if (!frame) frame = requestAnimationFrame(drawText); return; }
          if (ev.kind === "token") { pending.text = (pending.text || "") + ev.message; if (!frame) frame = requestAnimationFrame(drawText); return; }
          applyStep(pending, ev);
          const live = $("#live-steps");
          if (live) { live.innerHTML = stepsHtml(pending.steps); }
          if (ev.kind === "review" && String(ev.message).startsWith("Fixing")) { pending.text = ""; drawText(); }
        });
      } catch (err) {
        if (err.status) throw err;  // a real error from the brain (e.g. the model is down)
        r = await api("/brain/chat", { method: "POST", body });  // no streaming: plain request
      }
      chatState.conversationId = r.conversation_id;
      chatState.messages[chatState.messages.length - 1] = { role: "bot", text: r.answer, calls: r.tool_calls, skills: r.matched_skills,
        sources: r.sources, webError: r.web_error, review: r.review, steps: pending.steps, images: r.images };
    } catch (err) {
      chatState.messages[chatState.messages.length - 1] = { role: "bot", text: "Something went wrong: " + err.message };
    }
    render();
  };
  msgs.onclick = async (e) => {
    const c = e.target.closest("[data-copy-msg]");
    if (c) {
      const m = chatState.messages[Number(c.dataset.copyMsg)];
      try { await navigator.clipboard.writeText(m?.text || ""); toast("Copied"); } catch { toast("Select the text and press Ctrl+C", true); }
      return;
    }
    const d = e.target.closest("[data-decide]");
    if (d) { decideApproval(d); return; }
    const b = e.target.closest("[data-s]"); if (b) { $("#ask").value = b.dataset.s; send(); }
  };
  $("#send").onclick = send;
  $("#ask").oninput = grow;
  $("#ask").onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } };
  $("#new-chat").onclick = () => { chatState.conversationId = null; chatState.messages = []; render(); };
  render();
  $("#ask").focus();
  api("/approvals").then((r) => {
    if (!r.items.length) return;
    const bar = document.createElement("div");
    bar.className = "chat-col approvals-bar";
    bar.innerHTML = `<div class="small muted">${r.items.length} action${r.items.length > 1 ? "s" : ""} waiting for your approval</div>` +
      r.items.map((a) => actionCard(a.kind, { id: a.id, ...a.payload })).join("");
    bar.onclick = (e) => { const d = e.target.closest("[data-decide]"); if (d) decideApproval(d); };
    $("#scroll").prepend(bar);
  }).catch(() => {});
  const queued = sessionStorage.getItem("secondme.ask");
  if (queued) { sessionStorage.removeItem("secondme.ask"); $("#ask").value = queued; grow(); }
};

// -- memory
const KINDS = ["fact", "decision", "preference", "feedback", "todo", "reference", "user", "project", "session"];
pages.memory = async (params) => {
  const initial = params.has("project") ? params.get("project") : "__all";
  const projects = (await api("/memories/projects")).items;
  view.innerHTML = `<div class="page">
    ${head("Memory", "Decisions, conventions and preferences — per project. Claude Code and VS Code read and write this.",
      `<button class="btn" id="imp">${icon("upload")}Import Claude Code memories</button>`)}
    <div class="split">
      <section class="card">
        <div class="card-head" style="gap:8px">
          <select id="proj" style="max-width:220px"><option value="__all">All projects</option><option value="">Global (about you)</option>
            ${projects.filter((p) => p.project).map((p) => `<option value="${esc(p.project)}">${esc(p.project)} (${p.count})</option>`).join("")}</select>
          <select id="kind" style="max-width:140px"><option value="">All kinds</option>${KINDS.map((k) => `<option>${k}</option>`).join("")}</select>
          <input id="mq" placeholder="Search…">
        </div>
        <div class="list scroll" id="mlist"></div>
        <div id="mpager"></div>
      </section>
      <div class="stack">
        <form class="card" id="mf"><div class="card-head"><h2>Remember something</h2></div><div class="card-body stack">
          <textarea name="content" required placeholder="We use Postgres 16; migrations only via Alembic — because …"></textarea>
          <div class="grid g3">
            ${field("Project", `<input name="project" list="projlist" placeholder="empty = global">`)}
            ${field("Kind", `<select name="kind">${KINDS.map((k) => `<option>${k}</option>`).join("")}</select>`)}
            ${field("Importance", `<select name="importance">${[1, 2, 3, 4, 5].map((i) => `<option ${i === 3 ? "selected" : ""}>${i}</option>`).join("")}</select>`)}
          </div>
          <datalist id="projlist">${projects.map((p) => `<option value="${esc(p.project)}">`).join("")}</datalist>
          <div class="row end"><button class="btn primary" type="submit">Save memory</button></div></div></form>
        <section class="card"><div class="card-head"><h2>Project briefing</h2><span class="hint">What Claude gets from <code>project_context</code></span></div>
          <div class="card-body prose" id="brief"><span class="muted">Choose a project to preview its briefing.</span></div></section>
      </div>
    </div></div>`;
  $("#proj").value = initial;
  let items = [];
  let page = 1;
  const load = async () => {
    const sel = $("#proj").value;
    const qs = new URLSearchParams({ kind: $("#kind").value, q: $("#mq").value.trim(), page, page_size: 20 });
    if (sel !== "__all") qs.set("project", sel);
    const r = await api(`/memories?${qs}`);
    items = r.items; page = r.page;
    $("#mpager").innerHTML = pagerHtml(r, "memories");
    $("#mlist").innerHTML = items.map((m) => `<div class="li" data-id="${m.id}">
        <div class="ico">${icon("memory", "sm")}</div>
        <div><div class="row" style="gap:6px;margin-bottom:4px"><span class="badge solid">${esc(m.kind)}</span>
          <span class="badge">${esc(m.project || "global")}</span>${m.importance >= 4 ? `<span class="badge accent">important</span>` : ""}</div>
          <div class="prose clamp" title="Click to expand">${md(m.content)}</div>
          <div class="meta"><span>${esc(m.source)}</span><span class="sep"></span><span>${ago(m.updated_at)}</span>
            ${m.use_count ? `<span class="sep"></span><span>recalled ${m.use_count}×</span>` : ""}</div></div>
        <div class="acts"><button class="btn ghost icon sm" data-act="edit" title="Edit">${icon("pencil")}</button>
          <button class="btn ghost icon sm danger" data-act="del" title="Forget">${icon("trash")}</button></div></div>`).join("")
      || empty("No memories here yet", "Save one on the right, or connect Claude Code in Integrations.");
    if (sel !== "__all") $("#brief").innerHTML = md((await api(`/memories/context?project=${encodeURIComponent(sel)}`)).markdown);
  };
  let timer;
  $("#mq").oninput = () => { clearTimeout(timer); timer = setTimeout(() => { page = 1; load(); }, 250); };
  $("#proj").onchange = () => { page = 1; load(); };
  $("#kind").onchange = () => { page = 1; load(); };
  onPager($("#mpager"), (n) => { page = n; load().then(() => { $("#mlist").scrollTop = 0; }); });
  $("#mlist").onclick = async (e) => {
    const clamp = e.target.closest(".clamp");
    if (clamp && !e.target.closest("a")) { clamp.classList.toggle("open"); return; }
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const m = items.find((x) => x.id === btn.closest(".li").dataset.id);
    if (btn.dataset.act === "del" && confirm("Forget this memory?")) {
      await busy(btn, async () => { await api(`/memories/${m.id}`, { method: "DELETE" }); load(); });
    } else if (btn.dataset.act === "edit") {
      const content = prompt("Memory", m.content);
      if (content === null) return;
      const importance = Number(prompt("Importance 1–5", String(m.importance))) || m.importance;
      await busy(btn, async () => { await api(`/memories/${m.id}`, { method: "PATCH", body: { content, importance } }); load(); });
    }
  };
  $("#mf").onsubmit = (e) => {
    e.preventDefault();
    const f = e.target;
    busy(e.submitter, async () => {
      const r = await api("/memories", { method: "POST", body: { content: f.content.value, project: f.project.value.trim(),
        kind: f.kind.value, importance: Number(f.importance.value) } });
      toast(r.created ? "Saved to memory" : "Merged with an existing memory");
      f.content.value = ""; page = 1; load();
    });
  };
  $("#imp").onclick = (e) => busy(e.currentTarget, async () => {
    const r = await api("/memories/import/claude-code", { method: "POST" });
    toast(`${r.imported} new, ${r.updated} updated · ${r.projects.length} projects`);
    pages.memory(new URLSearchParams());
  });
  await load();
};

// -- library
pages.knowledge = async (params) => {
  let tag = params.get("tag") || "";
  view.innerHTML = `<div class="page">
    ${head("Library", "Every tool, library, article and note you saved — summarized and tagged.",
      `<label class="btn" style="cursor:pointer">${icon("upload")}Import bookmarks<input type="file" id="bm-file" accept=".html,.htm" hidden></label>`)}
    <div class="card capture" style="margin-bottom:16px">${icon("plus")}
      <input id="add-text" placeholder="Paste one or more links (with an optional note), or write a note">
      <button class="btn primary" id="add-btn">Save</button></div>
    <section class="card">
      <div class="card-head"><div class="row spacer" style="flex-wrap:nowrap">${icon("search")}<input id="q" placeholder="Search your library…" style="border:0;box-shadow:none;padding:0"></div><span id="tagf"></span></div>
      <div class="list scroll" id="list"></div>
      <div id="lpager"></div>
    </section>
    <p class="muted small mt">Export bookmarks: Chrome/Edge → Bookmark manager → ⋮ → Export. Firefox → Library → Import and Backup → Export to HTML. Folders become tags.</p></div>`;
  let page = 1;
  const load = async () => {
    const q = $("#q").value.trim();
    const r = await api(`/resources?${new URLSearchParams({ q, tag, page, page_size: 25 })}`);
    page = r.page;
    $("#lpager").innerHTML = pagerHtml(r);
    $("#tagf").innerHTML = tag ? `<button class="tag active" id="clear-tag">${esc(tag)} ${icon("x", "sm")}</button>` : `<span class="muted small">${r.total} items</span>`;
    $("#clear-tag")?.addEventListener("click", () => { tag = ""; page = 1; load(); });
    $("#list").innerHTML = r.items.map(resourceRow).join("") || (q || tag ? empty("No matches") : empty("Your library is empty", "Paste a link above or import your bookmarks."));
  };
  let timer;
  $("#q").oninput = () => { clearTimeout(timer); timer = setTimeout(() => { page = 1; load(); }, 250); };
  onPager($("#lpager"), (n) => { page = n; load().then(() => { $("#list").scrollTop = 0; }); });
  const add = async () => {
    const text = $("#add-text").value.trim();
    if (text && await capture(text, $("#add-btn"))) { $("#add-text").value = ""; load(); }
  };
  $("#add-btn").onclick = add;
  $("#add-text").onkeydown = (e) => { if (e.key === "Enter") add(); };
  $("#bm-file").onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const form = new FormData(); form.append("file", file);
    try {
      const r = await api("/resources/import/bookmarks", { method: "POST", form });
      toast(`Imported ${r.imported} bookmarks · ${r.skipped} skipped`); load();
    } catch (err) { toast(err.message, true); }
  };
  wireResourceList($("#list"), load, (t) => { tag = t; page = 1; load(); });
  await load();
};

// -- map
pages.map = async () => {
  view.innerHTML = `<div class="page wide">
    ${head("Map", "Links, notes, memories and skills — connected by tags and projects. Drag, scroll to zoom, click a node.",
      `<button class="btn" id="relayout">${icon("refresh")}Re-layout</button>`)}
    <div class="map"><canvas id="graph"></canvas>
      <div class="legend">${[["url", "link"], ["note", "note"], ["memory", "memory"], ["project", "project"], ["skill", "skill"], ["tag", "tag"]]
        .map(([k, l]) => `<span><i style="background:var(--node-${k})"></i>${l}</span>`).join("")}</div>
      <div id="node-panel"></div></div></div>`;
  const g = await api("/resources/graph");
  if (!g.nodes.length) { $(".map").innerHTML = empty("Nothing to map yet", "The map grows as you save links and memories."); return; }
  startGraph($("#graph"), g);
};

function startGraph(canvas, graph) {
  const css = getComputedStyle(document.documentElement);
  const color = (v) => css.getPropertyValue(v).trim();
  const colors = {};
  for (const k of ["url", "note", "tag", "skill", "memory", "project"]) colors[k] = color(`--node-${k}`);
  const ctx = canvas.getContext("2d");
  const index = new Map();
  const nodes = graph.nodes.map((n, i) => {
    const a = (i / graph.nodes.length) * Math.PI * 2, r = 120 + Math.random() * 200;
    const node = { ...n, x: Math.cos(a) * r, y: Math.sin(a) * r, vx: 0, vy: 0,
      r: n.type === "tag" ? 3 + Math.min(8, Math.sqrt(n.count || 1) * 2) : n.type === "project" ? 9 : n.type === "skill" ? 6 : 4.5 };
    index.set(n.id, node);
    return node;
  });
  const edges = graph.edges.map((e) => ({ s: index.get(e.source), t: index.get(e.target) })).filter((e) => e.s && e.t);
  let alpha = 1, scale = 1, ox = 0, oy = 0, hover = null, drag = null, pan = null, selected = null, moved = false;

  const resize = () => {
    const dpr = window.devicePixelRatio || 1, rect = canvas.getBoundingClientRect();
    canvas.width = rect.width * dpr; canvas.height = rect.height * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!ox && !oy) { ox = rect.width / 2; oy = rect.height / 2; }
  };
  resize();
  window.addEventListener("resize", resize);

  const step = () => {
    const k = alpha;
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j];
        let dx = b.x - a.x, dy = b.y - a.y; const d2 = dx * dx + dy * dy || 0.01;
        if (d2 > 90000) continue;
        const f = (900 / d2) * k;
        dx *= f; dy *= f; a.vx -= dx; a.vy -= dy; b.vx += dx; b.vy += dy;
      }
      a.vx -= a.x * 0.004 * k; a.vy -= a.y * 0.004 * k;
    }
    for (const { s, t } of edges) {
      const dx = t.x - s.x, dy = t.y - s.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
      const f = ((d - 70) / d) * 0.05 * k;
      s.vx += dx * f; s.vy += dy * f; t.vx -= dx * f; t.vy -= dy * f;
    }
    for (const n of nodes) {
      if (n === drag) { n.vx = n.vy = 0; continue; }
      n.vx *= 0.6; n.vy *= 0.6; n.x += n.vx; n.y += n.vy;
    }
    alpha = Math.max(0, alpha * 0.985 - 0.0005);
  };

  const draw = () => {
    ctx.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight);
    ctx.save(); ctx.translate(ox, oy); ctx.scale(scale, scale);
    const focus = hover || selected;
    const near = new Set();
    if (focus) for (const { s, t } of edges) { if (s === focus) near.add(t); if (t === focus) near.add(s); }
    ctx.lineWidth = 1 / scale;
    for (const { s, t } of edges) {
      ctx.strokeStyle = focus && (s === focus || t === focus) ? colors[focus.type] || color("--edge") : color("--edge");
      ctx.beginPath(); ctx.moveTo(s.x, s.y); ctx.lineTo(t.x, t.y); ctx.stroke();
    }
    for (const n of nodes) {
      ctx.globalAlpha = focus && n !== focus && !near.has(n) ? 0.18 : 1;
      ctx.fillStyle = colors[n.type] || colors.url;
      ctx.beginPath(); ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2); ctx.fill();
      if (n === focus) { ctx.strokeStyle = colors[n.type]; ctx.lineWidth = 2 / scale; ctx.beginPath(); ctx.arc(n.x, n.y, n.r + 3, 0, Math.PI * 2); ctx.stroke(); ctx.lineWidth = 1 / scale; }
      const label = n.type === "project" || n.type === "skill" || (n.type === "tag" && scale > 0.8) || n === focus || near.has(n) || scale > 1.7;
      if (label) {
        ctx.fillStyle = color(n.type === "tag" ? "--muted" : "--text");
        ctx.font = `${n.type === "project" ? 600 : 400} ${(n.type === "project" ? 12.5 : 11) / Math.max(scale, 0.7)}px Inter, Segoe UI, system-ui`;
        const text = n.label.length > 38 ? n.label.slice(0, 37) + "…" : n.label;
        ctx.fillText(text, n.x + n.r + 4, n.y + 4);
      }
    }
    ctx.globalAlpha = 1; ctx.restore();
  };

  function up() { if (drag && !moved) select(drag); if (pan && !moved) select(null); drag = null; pan = null; }
  const loop = () => {
    if (!document.body.contains(canvas)) { window.removeEventListener("resize", resize); window.removeEventListener("mouseup", up); return; }
    if (alpha > 0) step();
    draw();
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);

  const toWorld = (e) => { const r = canvas.getBoundingClientRect(); return { x: (e.clientX - r.left - ox) / scale, y: (e.clientY - r.top - oy) / scale }; };
  const hit = (p) => { for (let i = nodes.length - 1; i >= 0; i--) { const n = nodes[i]; if ((n.x - p.x) ** 2 + (n.y - p.y) ** 2 <= (n.r + 4) ** 2) return n; } return null; };
  canvas.onmousedown = (e) => { moved = false; const n = hit(toWorld(e)); if (n) { drag = n; alpha = Math.max(alpha, 0.3); } else pan = { x: e.clientX - ox, y: e.clientY - oy }; };
  canvas.onmousemove = (e) => {
    const p = toWorld(e);
    if (drag) { drag.x = p.x; drag.y = p.y; moved = true; return; }
    if (pan) { ox = e.clientX - pan.x; oy = e.clientY - pan.y; moved = true; return; }
    hover = hit(p); canvas.style.cursor = hover ? "pointer" : "grab";
  };
  window.addEventListener("mouseup", up);
  canvas.onwheel = (e) => {
    e.preventDefault();
    const r = canvas.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    const next = Math.min(4, Math.max(0.2, scale * (e.deltaY < 0 ? 1.12 : 1 / 1.12)));
    ox = mx - ((mx - ox) * next) / scale; oy = my - ((my - oy) * next) / scale; scale = next;
  };
  $("#relayout").onclick = () => { nodes.forEach((n) => { n.x = (Math.random() - 0.5) * 400; n.y = (Math.random() - 0.5) * 400; }); alpha = 1; };

  function select(n) {
    selected = n;
    const panel = $("#node-panel");
    if (!n) { panel.innerHTML = ""; return; }
    let body = `<div class="row"><span class="badge solid">${esc(n.kind || n.type)}</span>${n.count ? `<span class="badge">${n.count} items</span>` : ""}</div>
      <h2 style="margin-top:8px">${esc(n.label)}</h2>`;
    if (n.url) body += `<p class="mt"><a class="link" href="${esc(n.url)}" target="_blank" rel="noopener" data-open="${esc(n.id.slice(2))}">${esc(host(n.url))} ↗</a></p>`;
    if (n.content) body += `<div class="prose mt">${md(n.content)}</div>`;
    const go = { tag: `#/knowledge?tag=${encodeURIComponent(n.label)}`, skill: "#/skills", memory: "#/memory",
      project: `#/memory?project=${encodeURIComponent(n.label === "(global)" ? "" : n.label)}` }[n.type];
    if (go) body += `<div class="row mt"><a class="btn sm" href="${go}">Open</a></div>`;
    panel.innerHTML = `<div class="card card-body node-panel">${body}</div>`;
    $("[data-open]", panel)?.addEventListener("click", (e) => api(`/resources/${e.target.dataset.open}/open`, { method: "POST" }).catch(() => {}));
  }
}

// -- run output (skills / agents / teams)
const filesHtml = (files) => files?.length ? `<details class="tool" style="margin-top:8px" open><summary>${icon("note", "sm")}<b>${files.length} file${files.length > 1 ? "s" : ""} changed</b></summary>
  <pre>${files.map(esc).join("\n")}</pre></details>` : "";
function runOutput(r) {
  const folderName = (r.workdir || "").replace(/[\/]+$/, "").split(/[\/]/).pop();
  const meta = `${r.workdir ? `<span class="badge" title="${esc(r.workdir)}">${icon("book")}${esc(folderName)}</span>` : ""}${r.tools_used.map((t) => `<span class="badge">${icon("terminal")}${esc(t)}</span>`).join("")}
    ${r.tokens ? `<span class="badge">${r.tokens.toLocaleString()} tokens</span>` : ""}${r.completed ? "" : `<span class="badge">stopped early</span>`}`;
  const steps = r.steps.length > 1 ? `<h3 class="mt" style="margin-bottom:10px">How the team got there</h3><div class="timeline">${r.steps.map((s) => `
    <div class="tl"><div class="node"></div><div>
      <div class="who">${esc(s.agent)}${s.model ? `<span class="badge">${icon("cpu")}${esc(s.model)}</span>` : ""}
        ${s.tools_used.map((t) => `<span class="badge">${esc(t)}</span>`).join("")}</div>
      <details><summary>Instruction</summary><pre>${esc(s.input)}</pre></details>
      <div class="out prose">${md(s.output || "(no output)")}${filesHtml(s.files)}</div></div></div>`).join("")}</div>` : "";
  return `<div class="result"><div class="result-head"><h3>Result</h3>${meta}</div><div class="prose">${md(r.output || "(empty)")}</div>${filesHtml(r.files)}</div>${steps}`;
}

const toolChecks = (selected = []) => cache.tools.filter((t) => !t.orchestration)
  .map((t) => `<label class="chk" title="${esc(t.description)}"><input type="checkbox" name="tools" value="${t.name}" ${selected.includes(t.name) ? "checked" : ""}>${t.name}</label>`).join("");
const checked = (form, name) => $$(`input[name="${name}"]:checked`, form).map((i) => i.value);

/** List on the left, run/edit panel on the right. */
function entityPage(cfg) {
  return async (params = new URLSearchParams()) => {
    await loadCatalog();
    const items = cache[cfg.path];
    view.innerHTML = `<div class="page">
      ${head(cfg.title, cfg.sub, `${cfg.headActions || ""}<button class="btn primary" id="new">${icon("plus")}New ${cfg.singular}</button>`)}
      <div class="split">
        <section class="card">
          ${items.length > 5 ? `<div class="card-head"><div class="row spacer" style="flex-wrap:nowrap">${icon("search")}
            <input id="ent-q" placeholder="Search ${cfg.title.toLowerCase()}…" style="border:0;box-shadow:none;padding:0"></div></div>` : ""}
          <div class="list scroll" id="items"></div><div id="ent-pager"></div></section>
        <section class="card" id="panel">${empty(`Select ${/^[aeiou]/i.test(cfg.singular) ? "an" : "a"} ${cfg.singular}`, "Run it, or edit how it works.")}</section>
      </div></div>`;
    const panel = $("#panel");
    const PAGE_SIZE = 12;
    let listPage = 1, selectedId = "";
    const matches = () => {
      const q = ($("#ent-q")?.value || "").trim().toLowerCase();
      return q ? items.filter((it) => [it.name, it.description, it.role, it.goal, ...(it.triggers || [])]
        .some((v) => (v || "").toLowerCase().includes(q))) : items;
    };
    const renderList = () => {
      const p = pageOf(matches(), listPage, PAGE_SIZE);
      listPage = p.page;
      $("#items").innerHTML = p.items.map((it) => `<div class="li ${it.id === selectedId ? "selected" : ""}" data-id="${it.id}" style="cursor:pointer">
          <div class="ico">${icon(cfg.icon, "sm")}</div><div>${cfg.itemHtml(it)}</div>
          <div class="acts"><button class="btn ghost icon sm danger" data-act="delete" title="Delete">${icon("trash")}</button></div></div>`).join("")
        || (items.length ? empty("No matches") : empty(`No ${cfg.title.toLowerCase()} yet`, cfg.empty));
      $("#ent-pager").innerHTML = pagerHtml(p, cfg.title.toLowerCase());
    };
    renderList();
    let qTimer;
    if ($("#ent-q")) $("#ent-q").oninput = () => { clearTimeout(qTimer); qTimer = setTimeout(() => { listPage = 1; renderList(); }, 150); };
    onPager($("#ent-pager"), (n) => { listPage = n; renderList(); $("#items").scrollTop = 0; });
    const open = (item, tab = "run") => {
      selectedId = item ? item.id : "";
      $$("#items .li").forEach((li) => li.classList.toggle("selected", Boolean(item) && li.dataset.id === item.id));
      const extra = (cfg.extraTabs || []).map((t) => `<button data-tab="${t.id}" class="${tab === t.id ? "on" : ""}">${t.label}</button>`).join("");
      const tabs = item ? `<div class="tabs"><button data-tab="run" class="${tab === "run" ? "on" : ""}">Run</button>${extra}<button data-tab="edit" class="${tab === "edit" ? "on" : ""}">Edit</button></div>` : "";
      panel.innerHTML = `<div class="card-head"><h2>${item ? esc(item.name) : `New ${cfg.singular}`}</h2>${tabs}</div><div class="card-body" id="pbody"></div>`;
      $$("[data-tab]", panel).forEach((b) => (b.onclick = () => open(item, b.dataset.tab)));
      const extraTab = (cfg.extraTabs || []).find((t) => t.id === tab);
      if (item && extraTab) extraTab.render(item, $("#pbody"));
      else if (item && tab === "run") runner(item); else editor(item);
    };
    const editor = (item) => {
      $("#pbody").innerHTML = `<form class="stack" id="ed">${cfg.formHtml(item || {})}
        <div class="row end"><button class="btn primary" type="submit">${item ? "Save changes" : `Create ${cfg.singular}`}</button></div></form>`;
      $("#ed").onsubmit = (e) => {
        e.preventDefault();
        busy(e.submitter, async () => {
          await api(item ? `/${cfg.path}/${item.id}` : `/${cfg.path}`, { method: item ? "PATCH" : "POST", body: cfg.readForm(e.target) });
          toast("Saved"); pages[current.route]();
        });
      };
    };
    const runner = (item) => {
      const needsDir = cfg.needsDir ? cfg.needsDir(item) : false;
      $("#pbody").innerHTML = `<div class="stack">${cfg.runIntro ? cfg.runIntro(item) : ""}
        <textarea id="run-in" placeholder="${esc(cfg.runPlaceholder)}"></textarea>
        ${cfg.needsDir ? field("Project folder", `<input id="run-dir" list="dirs" placeholder="C:\\code\\my-project — created if it doesn't exist">
          <datalist id="dirs">${recentDirs().map((d) => `<option value="${esc(d)}">`).join("")}</datalist>`,
          needsDir ? "Required: this has worker agents that write code here." :
            (session.status?.deployment === "server" ? "Optional: gives the team this project's memory."
              : "Where the team writes its files. Empty = your “SecondMe Projects” folder (one folder per team).")) : ""}
        ${needsDir ? field("Run workers on", `<select id="run-runner">${session.status?.deployment === "server" ? "" : `<option value="">This computer (SecondMe app)</option>`}
          ${cache.runners.map((r) => `<option value="${r.id}">${esc(r.name)} — ${runnerOnline(r) ? "online" : "offline"}</option>`).join("")}</select>`,
          cache.runners.length ? "Your runners only — nobody else can run code on your computer." :
          (session.status?.deployment === "server" ? "Start a runner on your computer: <code>secondme-client runner</code>" : "")) : ""}
        <div class="row end"><button class="btn primary" id="run-btn">${icon("play")}${cfg.runLabel}</button></div>
        <div id="run-out"></div>${cfg.path === "teams" ? `<div id="history"></div>` : ""}</div>`;
      $("#run-btn").onclick = (e) => busy(e.currentTarget, async () => {
        const workdir = $("#run-dir")?.value.trim() || "";
        if (needsDir && !workdir) throw new Error("Choose a project folder for the worker agents");
        const runnerId = $("#run-runner")?.value || "";
        if (needsDir && session.status?.deployment === "server" && !runnerId) throw new Error("Start a runner on your computer first");
        rememberDir(workdir);
        const job = await api("/jobs", { method: "POST", body: { kind: cfg.jobKind, target_id: item.id,
          input: $("#run-in").value, workdir, runner_id: runnerId } });
        const live = document.createElement("div");
        $("#run-out").innerHTML = "";
        $("#run-out").appendChild(live);
        followJob(job.id, live, { onDone: (done) => {
          if (done.status === "done") live.insertAdjacentHTML("beforeend", `<div class="mt">${runOutput(done.result)}</div>`);
        } });
      });
      if (cfg.path === "teams") {
        api(`/teams/runs?team_id=${item.id}&limit=10`).then((r) => {
          if (!r.items.length) return;
          $("#history").innerHTML = `<h3 class="mt">Previous runs</h3><div class="list">${r.items.map((run) => `<details style="padding:8px 0">
            <summary class="small" style="cursor:pointer;overflow-wrap:anywhere">${ago(run.created_at)} · ${esc(run.detail.task)}${run.detail.workdir ? ` · <span class="muted">${esc(run.detail.workdir.split(/[\/]/).pop())}</span>` : ""}</summary>
            <div class="mt">${runOutput({ output: run.detail.output, steps: run.detail.steps || [], tools_used: [], completed: true,
              files: run.detail.files || [], workdir: run.detail.workdir })}</div></details>`).join("")}</div>`;
        }).catch((err) => console.error("history:", err));
      }
    };
    const newWorker = () => {
      open(null, "edit");
      const sel = $("#ed [name=worker]");
      if (sel) { sel.value = "coder"; sel.dispatchEvent(new Event("change", { bubbles: true })); }
    };
    $("#new").onclick = () => open(null, "edit");
    cfg.onPage?.({ panel, open, items });
    $("#new-worker")?.addEventListener("click", newWorker);
    // deep links: #/agents?new=worker · #/teams?new=1 · #/teams?id=<id>
    if (params.get("new") === "worker") newWorker();
    else if (params.get("new")) open(null, "edit");
    else if (params.get("id")) {
      const at = items.findIndex((x) => x.id === params.get("id"));
      if (at >= 0) { listPage = Math.floor(at / PAGE_SIZE) + 1; renderList(); open(items[at]); }
    }
    $("#items").onclick = async (e) => {
      const li = e.target.closest(".li");
      if (!li || e.target.closest("[data-export]")) return;
      const item = items.find((x) => x.id === li.dataset.id);
      if (e.target.closest("[data-act=delete]")) {
        if (confirm(`Delete “${item.name}”?`)) await busy(e.target.closest("button"), async () => { await api(`/${cfg.path}/${item.id}`, { method: "DELETE" }); pages[current.route](); });
        return;
      }
      open(item);
    };
  };
}

const RISK = { high: "Risky", medium: "Check", low: "Looks safe" };
function renderDiscover(panel) {
  $$("#items .li").forEach((li) => li.classList.remove("selected"));
  panel.innerHTML = `<div class="card-head"><h2>Discover skills</h2><span class="hint">Nothing is installed until you approve it</span></div>
    <div class="card-body stack">
      <form class="row" id="disc"><input name="q" placeholder="What should the skill do? e.g. write release notes" required style="flex:1">
        <button class="btn primary" type="submit">${icon("search")}Search GitHub</button></form>
      <form class="row" id="disc-url"><input name="url" placeholder="…or paste a GitHub link to a skill folder / SKILL.md" required style="flex:1">
        <button class="btn" type="submit">Add</button></form>
      <div id="cands"></div></div>`;
  const draw = async () => {
    const items = (await api("/skills/candidates/list")).items;
    $("#cands").innerHTML = items.map((c) => `<div class="cand" data-id="${c.id}">
      <div class="row"><strong>${esc(c.name)}</strong><span class="badge ${c.risk === "high" ? "danger-b" : c.risk === "medium" ? "" : "ok"}">${RISK[c.risk]}</span>
        ${c.license ? `<span class="badge solid">${esc(c.license)}</span>` : ""}<span class="spacer"></span>
        <a class="link small" href="${esc(c.source_url)}" target="_blank" rel="noopener">source ↗</a></div>
      <div class="muted small" style="margin-top:4px">${esc(c.description)}</div>
      ${c.risk_flags.length ? `<ul class="flags">${c.risk_flags.map((f) => `<li class="flag-${f.level}">${esc(f.message)}</li>`).join("")}</ul>` : ""}
      <details><summary class="small muted" style="cursor:pointer">Read the instructions before approving</summary><pre class="skill-pre">${esc(c.instructions)}</pre></details>
      <div class="row end"><button class="btn ghost sm danger" data-reject="${c.id}">Reject</button>
        <button class="btn sm ${c.risk === "high" ? "" : "primary"}" data-approve="${c.id}">${c.risk === "high" ? "Install anyway" : "Approve & install"}</button></div></div>`).join("")
      || empty("No skills waiting for review", "Search above, or ask the brain to “find a skill for …”.");
  };
  $("#disc").onsubmit = (e) => { e.preventDefault(); busy(e.submitter, async () => {
    const r = await api("/skills/candidates/discover", { method: "POST", body: { query: e.target.q.value } });
    toast(`${r.items.length} skill(s) found — review them below`); draw();
  }); };
  $("#disc-url").onsubmit = (e) => { e.preventDefault(); busy(e.submitter, async () => {
    await api("/skills/candidates/from-url", { method: "POST", body: { url: e.target.url.value } }); e.target.reset(); draw();
  }); };
  $("#cands").onclick = async (e) => {
    const ok = e.target.closest("[data-approve]"), no = e.target.closest("[data-reject]");
    if (ok && (ok.textContent.includes("anyway") ? confirm("This skill has high-risk findings. Install it anyway?") : true)) {
      await busy(ok, async () => { const s = await api(`/skills/candidates/${ok.dataset.approve}/approve`, { method: "POST", body: {} });
        toast(`Installed ${s.name}`); pages.skills(); });
    } else if (no) await busy(no, async () => { await api(`/skills/candidates/${no.dataset.reject}/reject`, { method: "POST" }); draw(); });
  };
  draw();
}

async function renderEvals(skill, el) {
  const draw = async () => {
    const { cases, runs } = await api(`/skills/${skill.id}/evals`);
    el.innerHTML = `<div class="stack">
      <p class="muted small">Test cases check this skill on one or more models. Answers are graded by rule checks and an AI judge.</p>
      <div class="list card">${cases.map((c) => `<div class="li" style="grid-template-columns:minmax(0,1fr) auto"><div>
          <div class="title small">${esc(c.name)}</div><div class="meta">${esc(c.input).slice(0, 140)}</div>
          ${c.expectations ? `<div class="meta">expects: ${esc(c.expectations).slice(0, 140)}</div>` : ""}
          ${c.must_include.length ? `<div class="meta">must include: ${c.must_include.map(esc).join(", ")}</div>` : ""}</div>
          <button class="btn ghost icon sm danger" data-del="${c.id}" title="Delete">${icon("trash")}</button></div>`).join("") || empty("No test cases yet")}</div>
      <details><summary class="small" style="cursor:pointer">Add a test case</summary><form class="stack mt" id="case">
        ${field("Name", `<input name="name" placeholder="Typical request">`)}${field("Input", `<textarea name="input" required></textarea>`)}
        ${field("A good answer…", `<input name="expectations" placeholder="names a concrete library and how to install it">`)}
        <div class="grid g2">${field("Must include", `<input name="inc" placeholder="comma separated">`)}${field("Must not include", `<input name="exc">`)}</div>
        <div class="row end"><button class="btn" type="submit">Add case</button></div></form></details>
      <div class="row"><button class="btn" id="gen">${icon("wand")}Draft cases with AI</button><span class="spacer"></span>
        <div class="checks" id="models"><label class="chk"><input type="checkbox" value="" checked>Default model</label>${cache.providers.map((p) =>
          `<label class="chk"><input type="checkbox" value="${p.id}">${esc(p.name)}</label>`).join("")}</div>
        <button class="btn primary" id="run-eval">${icon("play")}Run eval</button></div>
      <div id="eval-live"></div>
      ${runs.length ? `<h3>History</h3><div class="list card">${runs.map((r) => `<details class="li" style="display:block">
        <summary class="row" style="cursor:pointer"><span class="score ${r.score >= 6 ? "good" : "bad"}">${r.score.toFixed(1)}</span>
          <strong class="small">${esc(r.model_label)}</strong><span class="muted small">${r.passed}/${r.total} passed · ${ago(r.created_at)}</span></summary>
        <div class="stack mt">${r.results.map((x) => `<div class="small"><span class="badge ${x.passed ? "ok" : ""}">${x.score}</span> <strong>${esc(x.case)}</strong> — ${esc(x.reason)}
          <details><summary class="muted">output</summary><pre class="skill-pre">${esc(x.output)}</pre></details></div>`).join("")}</div></details>`).join("")}</div>` : ""}
    </div>`;
    $("#case").onsubmit = (e) => { e.preventDefault(); const f = e.target; busy(e.submitter, async () => {
      await api(`/skills/${skill.id}/evals/cases`, { method: "POST", body: { name: f.name.value || "Case", input: f.input.value,
        expectations: f.expectations.value, must_include: csv(f.inc.value), must_not_include: csv(f.exc.value) } }); draw(); }); };
    $("#gen").onclick = (e) => busy(e.currentTarget, async () => { await api(`/skills/${skill.id}/evals/generate`, { method: "POST" }); draw(); });
    $("#run-eval").onclick = (e) => busy(e.currentTarget, async () => {
      const provider_ids = $$("#models input:checked").map((i) => i.value);
      const job = await api(`/skills/${skill.id}/evals/run`, { method: "POST", body: { provider_ids } });
      followJob(job.id, $("#eval-live"), { onDone: () => setTimeout(draw, 300) });
    });
    el.onclick = async (e) => { const d = e.target.closest("[data-del]"); if (d) await busy(d, async () => { await api(`/skills/evals/cases/${d.dataset.del}`, { method: "DELETE" }); draw(); }); };
  };
  await draw();
}

pages.skills = entityPage({
  title: "Skills", singular: "skill", path: "skills", icon: "zap", runLabel: "Run skill", runField: "input", jobKind: "skill_run",
  headActions: `<button class="btn" id="discover-btn">${icon("search")}Discover skills</button>`,
  extraTabs: [{ id: "evals", label: "Evals", render: (item, el) => renderEvals(item, el) }],
  onPage: ({ panel }) => { $("#discover-btn").onclick = () => renderDiscover(panel); },
  runPlaceholder: "Input for the skill (fills {{input}})",
  sub: "Reusable procedures. Trigger words make the brain run them automatically when your message matches.",
  empty: "Create one, or import your Claude Code skills from Integrations.",
  itemHtml: (s) => `<div class="title">${esc(s.name)}</div><div class="desc">${esc(s.description)}</div>
    <div class="meta">${s.source === "claude-code" ? `<span class="badge accent">Claude Code</span>` : ""}<span>${esc(providerName(s.provider_id))}</span>
      <span class="sep"></span><span>ran ${s.run_count}×</span>${s.triggers.length ? `<span class="sep"></span><span>${s.triggers.map(esc).join(", ")}</span>` : ""}
      ${s.source === "claude-code" ? "" : `<button class="btn ghost sm" data-export="${s.id}" title="Write to ~/.claude/skills">${icon("arrowout")}Export to Claude Code</button>`}</div>`,
  formHtml: (s) => `${field("Name", `<input name="name" required value="${esc(s.name)}">`)}
    ${field("Description", `<input name="description" value="${esc(s.description)}">`)}
    ${field("Instructions", `<textarea name="instructions" required rows="7">${esc(s.instructions)}</textarea>`, "Step by step. {{input}} is replaced by the run input.")}
    ${field("Trigger words", `<input name="triggers" value="${esc((s.triggers || []).join(", "))}" placeholder="tool for, recommend">`, "Comma separated.")}
    ${field("Tools", `<div class="checks">${toolChecks(s.tools || [])}</div>`)}${providerSelect(s.provider_id)}`,
  readForm: (f) => ({ name: f.name.value, description: f.description.value, instructions: f.instructions.value,
    triggers: csv(f.triggers.value), tools: checked(f, "tools"), provider_id: f.provider_id.value }),
});

pages.agents = entityPage({
  title: "Agents", singular: "agent", path: "agents", icon: "bot", runLabel: "Ask agent", runField: "prompt", jobKind: "agent_run",
  runPlaceholder: "What should this agent do?",
  sub: "Specialists with a role, skills, tools — and their own model. Put agents on different providers to mix them in a team.",
  empty: "Create one, or let the Builder design a set for you.",
  needsDir: (a) => Boolean(a.worker),
  headActions: `<button class="btn" id="new-worker">${icon("terminal")}New worker</button>`,
  runIntro: (a) => a.worker ? `<p class="muted">${esc(WORKERS[a.worker]?.[1] || "")}</p>` : "",
  itemHtml: (a) => `<div class="title">${esc(a.name)}</div><div class="desc">${esc(a.role)}</div>
    <div class="meta">${a.worker ? `<span class="badge accent">${icon("terminal")}${esc(WORKERS[a.worker]?.[0] || a.worker)}</span>` : ""}<span class="badge">${icon("cpu")}${esc(providerName(a.provider_id))}</span>
      ${a.skill_ids.length ? `<span>${esc(a.skill_ids.map((id) => cache.skills.find((s) => s.id === id)?.name).filter(Boolean).join(", "))}</span>` : ""}</div>`,
  formHtml: (a) => `${field("Name", `<input name="name" required value="${esc(a.name)}">`)}
    ${field("Role", `<input name="role" required value="${esc(a.role)}" placeholder="a pragmatic software architect">`)}
    ${field("Instructions", `<textarea name="system_prompt" rows="4">${esc(a.system_prompt)}</textarea>`, "How this agent should think and work.")}
    ${field("Type", `<select name="worker">${Object.entries(WORKERS).map(([k, [l]]) => `<option value="${k}" ${(a.worker || "") === k ? "selected" : ""}>${l}</option>`).join("")}</select>`,
      `<span id="worker-help">${esc(WORKERS[a.worker || ""][1])}</span>`)}
    <div id="worker-opts" class="stack" ${a.worker ? "" : "hidden"}>
      <div id="cli-opts" class="stack" ${a.worker === "cli" ? "" : "hidden"}>
        ${field("Command", `<input name="command" value="${esc(a.worker_config?.command || "")}" placeholder="aider --yes-always --model openai/{model} --openai-api-base {base_url} --message {task}">`,
          "Placeholders: {task} {model} {base_url} {api_key} {workdir} — filled from the model provider below.")}
        <div class="row" style="gap:4px">${Object.keys(CLI_PRESETS).map((k) => `<button type="button" class="btn sm" data-cli="${k}">${k}</button>`).join("")}</div>
      </div>
      <label class="chk" style="align-self:flex-start"><input type="checkbox" name="allow_commands" ${a.worker_config?.allow_commands ? "checked" : ""}>Allow shell commands (tests, installs, builds)</label>
      ${field("Timeout (seconds)", `<input name="timeout" type="number" min="30" max="7200" value="${a.worker_config?.timeout || 900}">`)}
    </div>
    ${providerSelect(a.provider_id)}
    ${field("Skills", `<div class="checks">${cache.skills.map((s) => `<label class="chk"><input type="checkbox" name="skills" value="${s.id}" ${(a.skill_ids || []).includes(s.id) ? "checked" : ""}>${esc(s.name)}</label>`).join("") || `<span class="muted">No skills yet</span>`}</div>`)}
    ${field("Tools", `<div class="checks">${toolChecks(a.tools || [])}</div>`)}`,
  readForm: (f) => ({ name: f.name.value, role: f.role.value, system_prompt: f.system_prompt.value,
    skill_ids: checked(f, "skills"), tools: checked(f, "tools"), provider_id: f.provider_id.value,
    worker: f.worker.value, worker_config: f.worker.value ? { command: f.command.value.trim(),
      allow_commands: f.allow_commands.checked, timeout: Number(f.timeout.value || 900) } : {} }),
});
document.addEventListener("change", (e) => {
  if (e.target.name !== "worker") return;
  const kind = e.target.value;
  $("#worker-help").textContent = WORKERS[kind][1];
  $("#worker-opts").hidden = !kind;
  $("#cli-opts").hidden = kind !== "cli";
});
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-cli]");
  if (b) $("#ed [name=command]").value = CLI_PRESETS[b.dataset.cli];
});

const MODE_HELP = {
  hierarchical: "A lead plans and delegates sub-tasks to the members (they are its tools), then merges the results.",
  sequential: "A pipeline: members run in order, each continuing the previous member's work.",
  cooperative: "Members discuss on a shared transcript for N rounds, then the lead synthesizes the answer.",
};
let memberOrder = [];
pages.teams = entityPage({
  title: "Teams", singular: "team", path: "teams", icon: "users", runLabel: "Run team", runField: "task", jobKind: "team_run",
  runPlaceholder: "What should the team do?",
  sub: "Agents working together — each can run on a different model (Claude, OpenAI, local Ollama…).",
  empty: "Create one, or describe what you want in the Builder.",
  itemHtml: (t) => {
    const members = t.member_ids.map((id) => cache.agents.find((x) => x.id === id)).filter(Boolean);
    return `<div class="title">${esc(t.name)}</div><div class="desc">${esc(t.goal)}</div>
      <div class="meta"><span class="badge solid">${esc(t.mode)}</span><span>${members.map((a) => esc(a.name) + (a.id === t.supervisor_id ? " (lead)" : "")).join(" → ") || "no members"}</span></div>`;
  },
  needsDir: (t) => t.member_ids.some((id) => cache.agents.find((x) => x.id === id)?.worker),
  runIntro: (t) => {
    const members = t.member_ids.map((id) => cache.agents.find((x) => x.id === id)).filter(Boolean);
    return `<p class="muted">${esc(MODE_HELP[t.mode] || "")}</p><div class="tags">${members.map((a) =>
      `<span class="badge ${a.worker ? "accent" : ""}">${icon(a.worker ? "terminal" : "bot")}${esc(a.name)} · ${esc(a.worker ? WORKERS[a.worker][0] + " · " : "")}${esc(providerName(a.provider_id))}</span>`).join("")}</div>`;
  },
  formHtml: (t) => {
    memberOrder = [...(t.member_ids || [])];
    return `${field("Name", `<input name="name" required value="${esc(t.name)}">`)}
    ${field("Goal", `<input name="goal" value="${esc(t.goal)}">`)}
    ${field("Mode", `<select name="mode">${Object.keys(MODE_HELP).map((m) => `<option ${t.mode === m ? "selected" : ""}>${m}</option>`).join("")}</select>`,
      `<span id="mode-help">${MODE_HELP[t.mode || "hierarchical"]}</span>`)}
    ${field("Members", `<div class="checks">${cache.agents.map((a) => `<label class="chk"><input type="checkbox" name="members" value="${a.id}" ${(t.member_ids || []).includes(a.id) ? "checked" : ""}>${esc(a.name)} <span class="muted">${esc(providerName(a.provider_id))}</span></label>`).join("") || `<span class="muted">Create agents first</span>`}</div>`, "Click order = run order in sequential mode.")}
    ${field("Lead / synthesizer", `<select name="supervisor"><option value="">First member</option>${cache.agents.map((a) => `<option value="${a.id}" ${t.supervisor_id === a.id ? "selected" : ""}>${esc(a.name)}</option>`).join("")}</select>`)}
    ${field("Discussion rounds", `<input name="rounds" type="number" min="1" max="5" value="${t.rounds || 2}">`, "Cooperative mode only.")}`;
  },
  readForm: (f) => {
    const picked = checked(f, "members");
    return { name: f.name.value, goal: f.goal.value, mode: f.mode.value,
      member_ids: [...memberOrder.filter((id) => picked.includes(id)), ...picked.filter((id) => !memberOrder.includes(id))],
      supervisor_id: f.supervisor.value, rounds: Number(f.rounds.value || 2) };
  },
});
document.addEventListener("change", (e) => {
  if (e.target.name === "mode" && $("#mode-help")) $("#mode-help").textContent = MODE_HELP[e.target.value];
  if (e.target.name === "members") {
    memberOrder = memberOrder.filter((id) => id !== e.target.value);
    if (e.target.checked) memberOrder.push(e.target.value);
  }
});
document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-export]");
  if (!btn) return;
  e.stopPropagation();
  busy(btn, async () => {
    const r = await api(`/integrations/claude-code/skills/${btn.dataset.export}/export`, { method: "POST" });
    toast(`Exported · ${r.path}`);
  });
}, true);

// -- builder
let lastBlueprint = null;
pages.builder = async () => {
  view.innerHTML = `<div class="page">
    ${head("Builder", "Describe what you want to create. SecondMe designs the skills, agents and team — using the tools you already saved.")}
    <div class="card" style="margin-bottom:16px"><div class="card-body stack">
      <textarea id="desc" rows="4" placeholder="A tool that watches my saved AI libraries and writes me a weekly “what's new — should I try it?” report"></textarea>
      <div class="row end"><button class="btn primary" id="gen">${icon("wand")}Design it</button></div></div></div>
    <div id="bp"></div></div>`;
  const show = (bp) => {
    lastBlueprint = bp;
    const col = (title, ic, rows) => `<div><h3 class="row" style="margin-bottom:8px">${icon(ic, "sm")}${title}</h3><div class="stack" style="gap:6px">${rows || `<span class="muted">none</span>`}</div></div>`;
    const box = (name, sub) => `<div class="card" style="padding:9px 11px"><div style="font-weight:500">${esc(name)}</div><div class="muted small">${esc(sub)}</div></div>`;
    $("#bp").innerHTML = `<section class="card"><div class="card-head"><h2>Blueprint</h2>
        <span class="badge ${bp.generated_by === "llm" ? "accent" : ""}">${bp.generated_by === "llm" ? "Designed by AI" : "Offline template"}</span></div>
      <div class="card-body stack">
        <div class="prose">${md(bp.summary)}</div>
        ${bp.related_resources.length ? `<div class="tags"><span class="muted small" style="margin-right:4px">Uses from your library:</span>${bp.related_resources.map((r) => `<a class="badge" href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.title)}</a>`).join("")}</div>` : ""}
        <div class="grid g3">
          ${col("Skills", "zap", bp.skills.map((s) => box(s.name, s.description)).join(""))}
          ${col("Agents", "bot", bp.agents.map((a) => box(a.name, a.role)).join(""))}
          ${col("Team", "users", bp.team ? box(`${bp.team.name} · ${bp.team.mode}`, bp.team.members.join(" → ")) : "")}
        </div>
        <details><summary class="muted small" style="cursor:pointer">Edit as JSON</summary>
          <textarea id="bp-json" rows="14" style="font-family:var(--mono);font-size:12px;margin-top:8px">${esc(JSON.stringify({ skills: bp.skills, agents: bp.agents, team: bp.team }, null, 2))}</textarea></details>
        <div class="row end"><button class="btn primary" id="apply">${icon("check")}Create all</button></div>
      </div></section>`;
    $("#apply").onclick = (e) => busy(e.currentTarget, async () => {
      let blueprint;
      try { blueprint = { ...lastBlueprint, ...JSON.parse($("#bp-json").value) }; } catch { throw new Error("The JSON is not valid"); }
      const r = await api("/brain/build/apply", { method: "POST", body: { blueprint } });
      toast(`Created ${r.skills.length} skills, ${r.agents.length} agents${r.team ? " and " + r.team.name : ""}`);
      location.hash = "#/teams";
    });
  };
  $("#gen").onclick = (e) => busy(e.currentTarget, async () => {
    const description = $("#desc").value.trim();
    if (!description) throw new Error("Describe what you want to create first");
    show(await api("/brain/build/plan", { method: "POST", body: { description } }));
  });
  if (lastBlueprint) { $("#desc").value = lastBlueprint.description; show(lastBlueprint); }
};

// -- integrations
pages.integrations = async () => {
  const runners = await api("/runners");
  const s = session.status?.deployment === "server" ? { claude_code: {}, vscode: { snippet: {} }, mcp_env: {}, mcp_command: ["python"], recent_calls: [], frozen: false, server: true }
    : await api("/integrations");
  const cc = s.claude_code, vs = s.vscode;
  const state = (on, yes = "Connected", no = "Not connected") => `<span class="status-line"><span class="dot ${on ? "on" : ""}"></span>${on ? yes : no}</span>`;
  const codebox = (text, wrap = false) => `<div class="codebox${wrap ? " wrap" : ""}"><pre>${esc(text)}</pre><button class="btn icon sm" data-copy="${esc(text)}" title="Copy">${icon("copy")}</button></div>`;
  const mcpCmd = `claude mcp add --scope user secondme ${Object.entries(s.mcp_env).map(([k, v]) => `-e ${k}=${v} `).join("")}-- "${s.mcp_command[0]}" ${s.mcp_command.slice(1).join(" ")}`;
  view.innerHTML = `<div class="page">
    ${head("Integrations", "One MCP server gives Claude Code and VS Code your memory, library, skills and teams.")}
    ${s.frozen ? `<div class="card card-body" style="margin-bottom:16px">The packaged app can't be an MCP server (no console). Run SecondMe from its Python install to connect.</div>` : ""}
    <div class="grid g2 even">
      <section class="card"><div class="card-head"><h2>Claude Code</h2>${state(cc.mcp_registered)}</div>
        <div class="card-body stack">
          <p class="muted">Adds <code>project_context</code>, <code>remember</code>, <code>recall</code>, <code>search_knowledge</code>, <code>run_team</code> and more to every session.</p>
          <div class="row"><button class="btn ${cc.mcp_registered ? "" : "primary"}" data-connect="claude-code" data-on="${!cc.mcp_registered}">${cc.mcp_registered ? "Disconnect" : "Connect"}</button>
            ${cc.cli ? "" : `<span class="muted small">claude CLI not found on PATH</span>`}</div>
          ${codebox(mcpCmd, true)}
        </div>
        <div class="card-head" style="border-top:1px solid var(--border)"><h2>Automatic session memory</h2>${state(cc.hooks_installed, "On", "Off")}</div>
        <div class="card-body stack">
          <p class="muted">Every session starts with the project's memory briefing; your prompts are logged as work history. Edits <code>~/.claude/settings.json</code> (backup kept).</p>
          <div class="row"><button class="btn" data-connect="hooks" data-on="${!cc.hooks_installed}">${cc.hooks_installed ? "Turn off" : "Turn on"}</button></div>
        </div>
        <div class="card-head" style="border-top:1px solid var(--border)"><h2>Skills & memories</h2><span class="hint">${cc.skills_found} skills found</span></div>
        <div class="card-body row"><button class="btn" id="imp-skills">${icon("upload")}Import skills</button><button class="btn" id="imp-mem">${icon("upload")}Import memories</button></div>
      </section>
      <section class="card"><div class="card-head"><h2>VS Code</h2>${state(vs.mcp_registered)}</div>
        <div class="card-body stack">
          <p class="muted">Writes your user <code>mcp.json</code>. In VS Code: Chat → Agent mode → Tools → SecondMe. The Claude Code extension uses the Claude Code connection.</p>
          <div class="row"><button class="btn ${vs.mcp_registered ? "" : "primary"}" data-connect="vscode" data-on="${!vs.mcp_registered}">${vs.mcp_registered ? "Disconnect" : "Connect"}</button></div>
          ${codebox(JSON.stringify(vs.snippet, null, 2))}
        </div>
        <div class="card-head" style="border-top:1px solid var(--border)"><h2>Recent assistant activity</h2></div>
        <div class="list">${s.recent_calls.map((c) => `<div class="li" style="grid-template-columns:auto minmax(0,1fr)"><div class="ico">${icon("terminal", "sm")}</div>
          <div><div class="title small">${esc(c.kind.replace(/_/g, " "))}${c.project ? ` · ${esc(c.project)}` : ""}</div><div class="meta">${esc(c.subject).slice(0, 90)} · ${ago(c.at)}</div></div></div>`).join("")
          || empty("No activity yet", "Connect, then ask Claude “what do you remember about this project?”")}</div>
      </section>
    </div>
      <section class="card section-gap"><div class="card-head"><h2>Runners — your computers</h2><span class="hint">Worker agents write code here, never on the server</span></div>
        <div class="list" id="runner-list">${runners.items.map((r) => `<div class="li" style="grid-template-columns:auto minmax(0,1fr) auto">
          <div class="ico">${icon("terminal", "sm")}</div><div><div class="title">${esc(r.name)} <span class="status-line" style="display:inline-flex"><span class="dot ${runnerOnline(r) ? "on" : ""}"></span>
          <span class="small muted">${runnerOnline(r) ? "online" : `last seen ${ago(r.last_seen_at)}`}</span></span></div><div class="meta">${esc(r.platform)}</div></div>
          <button class="btn ghost sm danger" data-rm-runner="${r.id}">Remove</button></div>`).join("") || empty("No runners yet", "Run this on each computer that should build code:")}</div>
        <div class="card-body">${codebox(`secondme-client login --server ${location.origin}\nsecondme-client runner --root C:/code`)}</div></section></div>`;
  view.onclick = async (e) => {
    const copy = e.target.closest("[data-copy]");
    if (copy) { await navigator.clipboard.writeText(copy.dataset.copy).catch(() => {}); toast("Copied"); return; }
    const rm = e.target.closest("[data-rm-runner]");
    if (rm && confirm("Remove this runner?")) { await busy(rm, async () => { await api(`/runners/${rm.dataset.rmRunner}`, { method: "DELETE" }); pages.integrations(); }); return; }
    const btn = e.target.closest("[data-connect]");
    if (!btn) return;
    const enabled = btn.dataset.on === "true";
    if (btn.dataset.connect === "hooks" && enabled && !confirm("Add SecondMe hooks to ~/.claude/settings.json? A backup is kept.")) return;
    await busy(btn, async () => {
      await api(`/integrations/${btn.dataset.connect}`, { method: "POST", body: { enabled } });
      toast(enabled ? "Connected — restart Claude Code / reload VS Code" : "Disconnected");
      pages.integrations();
    });
  };
  $("#imp-skills").onclick = (e) => busy(e.currentTarget, async () => {
    const r = await api("/integrations/claude-code/skills/import", { method: "POST" });
    toast(`Skills · ${r.imported} imported, ${r.updated} updated, ${r.skipped} skipped`);
  });
  $("#imp-mem").onclick = (e) => busy(e.currentTarget, async () => {
    const r = await api("/memories/import/claude-code", { method: "POST" });
    toast(`Memories · ${r.imported} new, ${r.updated} updated`);
  });
};

// -- settings
/** SecondMe keeps running without a window, so Claude Code / VS Code / other assistants always reach it. */
async function renderBackground(el) {
  if (!el || session.status?.deployment === "server") return;
  let b;
  try { b = await api("/system/background"); } catch { return; }
  el.innerHTML = `<section class="card" style="margin-bottom:16px"><div class="card-head"><h2>Run in background</h2>
      <span class="status-line"><span class="dot ${b.background ? "on" : ""}"></span>${b.background ? `Running in the background · pid ${b.pid}` : "Running inside this window"}</span></div>
    <div class="card-body stack">
      <p class="muted">Claude Code, VS Code and other assistants use SecondMe through its MCP server even when this window is closed.
        If SecondMe isn't running, they start it in the background automatically.</p>
      <label class="chk"><input type="checkbox" id="bg-autostart" ${b.autostart ? "checked" : ""}> Start SecondMe when I sign in to this computer</label>
      <div class="row">${b.background ? `<button class="btn ghost danger" id="bg-stop">Stop background server</button>` : ""}
        <span class="muted small">Port ${b.port}</span></div>
    </div></section>`;
  $("#bg-autostart").onchange = async (e) => {
    try {
      await api("/system/background/autostart", { method: "PUT", body: { enabled: e.target.checked } });
      toast(e.target.checked ? "SecondMe will start when you sign in" : "Start at login turned off");
    } catch (err) { e.target.checked = !e.target.checked; toast(err.message, true); }
  };
  const stop = $("#bg-stop");
  if (stop) stop.onclick = () => {
    if (!confirm("Stop SecondMe? Open windows lose their connection; Claude Code / VS Code start it again when needed.")) return;
    busy(stop, async () => { await api("/system/background/stop", { method: "POST" }); toast("SecondMe stopped"); });
  };
}
/** Where SecondMe thinks you are, where that came from, and the switch for this device's GPS. */
async function renderLocation(el) {
  if (!el) return;
  const SOURCES = { gps: "this device's GPS / Wi-Fi", windows: "Windows Location", ip: "your IP address (city level)" };
  const draw = (here) => {
    el.innerHTML = `<section class="card" style="margin-bottom:16px"><div class="card-head"><h2>Location</h2>
        <span class="status-line"><span class="dot ${here ? "on" : ""}"></span>${here ? `From ${SOURCES[here.source] || here.source} · ${ago(here.updated_at)}` : "Unknown"}</span></div>
      <div class="card-body stack">
        <p class="muted">The brain uses it for "near me", weather and local questions. SecondMe checks this computer's location every 15 minutes
          in the background (Windows Location, or your IP address when it's off); while the app is open it also uses this device's GPS.</p>
        ${here ? `<div><b>${esc(here.address || `${here.latitude}, ${here.longitude}`)}</b>
          <div class="muted small">${here.latitude}, ${here.longitude}${here.accuracy_m ? ` · ±${here.accuracy_m} m` : ""} ·
          <a href="https://www.google.com/maps?q=${here.latitude},${here.longitude}" target="_blank" rel="noopener">Open in maps</a></div></div>` : ""}
        <label class="chk"><input type="checkbox" id="loc-gps" ${geoEnabled() ? "checked" : ""}> Use this device's precise location while the app is open</label>
        <div class="row"><button class="btn" id="loc-refresh">${icon("refresh")}Update now</button></div>
      </div></section>`;
    $("#loc-gps").onchange = (e) => {
      try { localStorage.setItem("secondme.location", e.target.checked ? "1" : "0"); } catch { /* ignore */ }
      if (e.target.checked) startLocation(); else stopLocation();
      toast(e.target.checked ? "Precise location on" : "Precise location off");
    };
    $("#loc-refresh").onclick = (e) => busy(e.currentTarget, async () => {
      let r = await api("/location/refresh", { method: "POST" });
      if (geoEnabled() && navigator.geolocation) {  // the device's GPS is more precise than Windows / IP
        const pos = await new Promise((ok) => navigator.geolocation.getCurrentPosition(ok, () => ok(null),
          { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }));
        if (pos) r = { location: (await sendPosition(pos, true)) || r.location };
      }
      draw(r.location);
      toast(r.location ? "Location updated" : "Couldn't find your location", !r.location);
    });
  };
  try { draw((await api("/location")).location); } catch { el.innerHTML = ""; }
}
// Worker agents of a shared SecondMe server run on this computer: sign in once, the app runs them in the background.
async function renderHostRunner(el) {
  if (!el) return;
  let r;
  try { r = await api("/host-runner"); } catch { el.innerHTML = ""; return; }
  if (!r.available) { el.innerHTML = ""; return; }
  const STATES = { online: "Running", connecting: "Connecting…", error: "Can't reach the server", off: "Not connected" };
  el.innerHTML = `<section class="card" style="margin-bottom:16px"><div class="card-head"><h2>Shared server workers</h2>
      <span class="status-line"><span class="dot ${r.state === "online" ? "on" : ""}"></span>${STATES[r.state] || r.state}</span></div>
    <div class="card-body stack">
      <p class="muted">Does your team use a shared SecondMe server? Sign in here once: this app then runs its worker agents
        (coder, Claude Code, git) on this computer in the background — whenever SecondMe runs, also after a restart. No command needed.</p>
      ${r.connected ? `<div><b>${esc(r.server)}</b><div class="muted small">This computer: ${esc(r.name)}</div>
          ${r.error ? `<div class="small" style="color:var(--err)">${esc(r.error)}</div>` : ""}</div>
        <div class="row"><button class="btn" id="runner-off">Disconnect</button></div>`
      : `<form id="runner-form" class="stack">
          ${field("Server", `<input name="server" placeholder="https://secondme.company.com" required>`)}
          ${field("Email", `<input name="email" type="email" autocomplete="username">`)}
          ${field("Password", `<input name="password" type="password" autocomplete="current-password">`, "or paste an access token below")}
          ${field("Access token", `<input name="token" type="password" autocomplete="off" spellcheck="false">`, "optional")}
          <div class="row"><button class="btn primary">Connect</button></div></form>`}
    </div></section>`;
  const form = $("#runner-form");
  if (form) form.onsubmit = (e) => { e.preventDefault(); busy(form.querySelector("button"), async () => {
    const f = Object.fromEntries(new FormData(form));
    await api("/host-runner", { method: "POST", body: f });
    toast("Connected: this computer now runs the server's worker agents");
    renderHostRunner(el);
  }); };
  const off = $("#runner-off");
  if (off) off.onclick = () => busy(off, async () => { await api("/host-runner", { method: "DELETE" }); renderHostRunner(el); });
}
const PRESETS = {
  claude: { name: "Claude", type: "anthropic", model: "claude-opus-5-5", base_url: "" },
  openai: { name: "OpenAI", type: "openai", model: "gpt-4.1-mini", base_url: "" },
  ollama: { name: "Ollama (local)", type: "openai", model: "llama3.1", base_url: "http://localhost:11434/v1" },
  vllm: { name: "vLLM", type: "openai", model: "Qwen/Qwen2.5-Coder-32B-Instruct", base_url: "http://localhost:8000/v1" },
  lmstudio: { name: "LM Studio (local)", type: "openai", model: "local-model", base_url: "http://localhost:1234/v1" },
};
pages.settings = async () => {
  const s = await api("/settings");
  const st = (id) => s.status.providers.find((p) => p.id === id) || {};
  const opts = (sel, emptyLabel) => `<option value="">${emptyLabel}</option>` + s.providers.map((p) =>
    `<option value="${p.id}" ${p.id === sel ? "selected" : ""}>${esc(p.name)} · ${esc(p.model)}</option>`).join("");
  view.innerHTML = `<div class="page">
    ${head("Settings", "Add several model providers, then pick per agent and skill which one runs it. Keys stay on this computer.")}
    <div id="bg-card"></div>
    <div id="loc-card"></div>
    <div id="runner-card"></div>
    <div class="split">
      <div class="stack">
        <section class="card"><div class="card-head"><h2>Model providers</h2><span class="hint">${s.providers.length} configured</span></div>
          <div class="list" id="plist">${s.providers.map((p) => `<div class="li" data-id="${p.id}">
            <div class="ico">${icon("cpu", "sm")}</div>
            <div><div class="title row" style="gap:6px">${esc(p.name)}${p.id === s.default_provider_id ? `<span class="badge accent">default</span>` : ""}${p.id === s.enrich_provider_id ? `<span class="badge">enrichment</span>` : ""}</div>
              <div class="meta"><span class="dot ${st(p.id).online ? "on" : "err"}"></span><span>${esc(p.model)}</span><span class="sep"></span><span>${p.type === "anthropic" ? "Anthropic" : "OpenAI-compatible"}</span>
                ${p.base_url ? `<span class="sep"></span><span>${esc(p.base_url)}</span>` : ""}${p.api_key_set ? `<span class="sep"></span><span>key ${esc(p.api_key_hint || "set")}</span>` : ""}
                ${p.tls_mode === "custom" ? `<span class="badge accent" title="${esc(p.ca_info?.subject || "")}">${icon("shield")}pinned certificate</span>` : ""}
                ${p.tls_mode === "insecure" ? `<span class="badge danger-b">TLS not verified</span>` : ""}</div>
              ${st(p.id).error ? `<div class="meta" style="color:var(--err)">${esc(st(p.id).error)}</div>` : ""}</div>
            <div class="row" style="gap:2px"><button class="btn sm" data-act="test">Test</button><button class="btn ghost icon sm" data-act="edit" title="Edit">${icon("pencil")}</button>
              <button class="btn ghost icon sm danger" data-act="del" title="Remove">${icon("trash")}</button></div></div>`).join("")
            || empty("No providers", "SecondMe runs in offline mode. Add Claude, OpenAI or a local model.")}</div></section>
        <form class="card" id="df"><div class="card-head"><h2>Defaults</h2></div><div class="card-body stack">
          ${field("Default model", `<select name="default_provider_id">${opts(s.default_provider_id, "Offline (no AI)")}</select>`, "Chat, Builder, and agents without their own model.")}
          ${field("Enrichment model", `<select name="enrich_provider_id">${opts(s.enrich_provider_id, "Same as default")}</select>`, "Summaries and tags for saved links — a cheap or local model is ideal.")}
          ${field("Max tool steps per run", `<input name="ai_max_iterations" type="number" min="1" max="30" value="${s.ai_max_iterations}">`)}
          <label class="chk"><input type="checkbox" name="verify_answers" ${s.verify_answers !== false ? "checked" : ""}>
            Double-check answers before showing them (links, facts vs tool results, whether the task was really done)</label>
          <div class="row end"><button class="btn primary" type="submit">Save defaults</button></div></div></form>
        <form class="card" id="sf2"><div class="card-head"><h2>Web search, meaning-based search & pictures</h2></div><div class="card-body stack">
          ${field("Web search", `<select name="search_provider">${[["", "Default (DuckDuckGo locally, off on a server)"], ["duckduckgo", "DuckDuckGo (no key)"],
            ["searxng", "SearXNG (self-hosted, private)"], ["tavily", "Tavily (API key)"], ["brave", "Brave Search (API key)"]].map(([v, l]) =>
            `<option value="${v}" ${s.search_provider === v ? "selected" : ""}>${l}</option>`).join("")}</select>`, "Lets the brain find new tools and save them for you.")}
          <div class="grid g2">${field("SearXNG URL", `<input name="search_url" value="${esc(s.search_url)}" placeholder="http://searxng:8080">`)}
            ${field("Search API key", `<input name="search_api_key" type="password" placeholder="${s.search_api_key_set ? "•••• saved" : "Tavily / Brave key"}">`)}</div>
          ${field("Embedding model", `<div class="grid g2"><select name="embedding_provider_id"><option value="">Off (keyword search)</option>${s.providers.filter((p) => p.type === "openai").map((p) =>
            `<option value="${p.id}" ${p.id === s.embedding_provider_id ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>
            <div class="row" style="gap:6px;flex-wrap:nowrap"><input name="embedding_model" list="emb-models" value="${esc(s.embedding_model)}" placeholder="text-embedding-3-small · bge-m3 · nomic-embed-text">
              <button type="button" class="btn sm" id="find-models" title="Ask the provider which models it serves">${icon("search", "sm")}Find models</button></div>
            <datalist id="emb-models"></datalist></div><div id="models-found" class="small muted"></div>`,
            "OpenAI-compatible provider (OpenAI, vLLM, Ollama). Finds things by meaning, not just keywords.")}
          ${field("Image model", `<div class="grid g2"><select name="image_provider_id"><option value="">Off (no pictures)</option>${s.providers.filter((p) => p.type === "openai").map((p) =>
            `<option value="${p.id}" ${p.id === s.image_provider_id ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>
            <input name="image_model" value="${esc(s.image_model)}" placeholder="gpt-image-1 · dall-e-3 · flux"></div>`,
            "OpenAI-compatible provider with an image model. The brain and the VS Code chat can then create pictures.")}
          ${field("Google API keys", `<div class="grid g2">
              <input name="google_api_key" type="password" autocomplete="off" placeholder="${s.google_api_key_set ? "•••• saved — YouTube" : "API key — YouTube search"}">
              <input name="google_maps_api_key" type="password" autocomplete="off" placeholder="${s.google_maps_api_key_set ? "•••• saved — Maps" : "Maps key — Places & Weather (optional)"}"></div>`,
            "From Google Cloud > Credentials. Public data only — Gmail, Drive and Calendar use “Sign in with Google”. Restrict each key to its APIs.")}
          <div class="row end"><button type="button" class="btn" id="reindex">${icon("refresh")}Re-index everything</button><button class="btn primary" type="submit">Save</button></div>
          <div id="reindex-live"></div></div></form>
      </div>
      <form class="card" id="pf"><div class="card-head"><h2 id="pf-title">Add provider</h2>
          <div class="row" style="gap:4px">${Object.entries(PRESETS).map(([k, p]) => `<button type="button" class="btn sm" data-preset="${k}">${p.name}</button>`).join("")}</div></div>
        <div class="card-body stack"><input type="hidden" name="id">
          ${field("Name", `<input name="name" placeholder="Claude, Ollama (local)…">`)}
          ${field("Type", `<select name="type"><option value="anthropic">Anthropic (Claude)</option><option value="openai">OpenAI-compatible (OpenAI, Ollama, LM Studio, vLLM…)</option></select>`)}
          ${field("Model", `<input name="model" required placeholder="claude-opus-5-5 · gpt-4.1-mini · llama3.1">`)}
          ${field("API key", `<input name="api_key" type="password" autocomplete="off" placeholder="sk-…">`, `<span id="key-hint">Empty = use ANTHROPIC_API_KEY / OPENAI_API_KEY. Local servers need none.</span>`)}
          ${field("Base URL", `<input name="base_url" placeholder="http://localhost:8000/v1">`, "OpenAI-compatible servers (vLLM, Ollama, LM Studio), or an Anthropic-compatible gateway.")}
          ${field("Certificate (HTTPS)", `<select name="tls_mode">
              <option value="system">Trust this computer's certificates (recommended)</option>
              <option value="custom">Trust a specific certificate — self-signed or private CA (e.g. HPE PCAI)</option>
              <option value="insecure">Don't verify (not secure)</option></select>`,
            "Company servers with their own CA work once that CA is installed on this computer.")}
          <div class="tls-custom stack" id="tls-custom" hidden>
            <div class="row"><button type="button" class="btn sm" id="fetch-cert">${icon("shield", "sm")}Fetch from server</button>
              <span class="muted small">Reads the certificate at the Base URL so you can check and pin it.</span></div>
            <div id="cert-info"></div>
            <textarea name="ca_pem" rows="4" spellcheck="false" placeholder="-----BEGIN CERTIFICATE-----  … the server's certificate or your company's root CA"></textarea>
          </div>
          <div class="warnbox" id="tls-insecure" hidden>${icon("shield", "sm")}<span>Anyone on the network could read your prompts and the API key. Use this only to test, then pin the certificate instead.</span></div>
          <div class="row end"><button type="button" class="btn ghost" id="pf-reset">Clear</button><button class="btn primary" type="submit">Save provider</button></div>
          <p class="muted small">Use models that support tool calling for chat, skills, teams and the built-in coder.
            vLLM: start it with <code>--enable-auto-tool-choice --tool-call-parser hermes</code> (parser depends on the model).</p></div></form>
    </div></div>`;
  const pf = $("#pf");
  const certCard = (c, pinned = false) => `<div class="certcard">
      <div class="row" style="gap:6px">${icon("shield", "sm")}<b>${esc(c.subject)}</b>
        ${c.trusted_by_system ? `<span class="badge ok">trusted by this computer</span>` : (pinned ? `<span class="badge accent">pinned</span>` : `<span class="badge danger-b">not trusted yet</span>`)}</div>
      <div class="meta">Issuer: ${esc(c.issuer)}${c.self_signed ? " (self-signed)" : ""}</div>
      <div class="meta">Valid until ${esc((c.not_after || "").slice(0, 10))}</div>
      <div class="meta mono">SHA-256 ${esc(c.sha256)}</div></div>`;
  const tlsUi = () => {
    $("#tls-custom").hidden = pf.tls_mode.value !== "custom";
    $("#tls-insecure").hidden = pf.tls_mode.value !== "insecure";
  };
  pf.tls_mode.onchange = tlsUi;
  const fetchCert = async (button) => {
    const url = pf.base_url.value.trim();
    if (!url.startsWith("https://")) { toast("Enter the https:// Base URL first", true); return; }
    await busy(button, async () => {
      const c = await api("/settings/providers/certificate", { method: "POST", body: { url } });
      const ca = c.issuer_ca;
      $("#cert-info").innerHTML = certCard(c) + (c.trusted_by_system
        ? `<p class="muted small">This computer already trusts this server — “Trust this computer's certificates” is enough.</p>`
        : (ca ? `<p class="small" style="margin:8px 0 4px">Issued by a CA found in this computer's ${esc(ca.store)} store:</p>${certCard(ca)}` : "")
          + `<div class="row" style="margin-top:6px;gap:6px">
             ${ca ? `<button type="button" class="btn primary sm" data-pin="ca">${icon("check", "sm")}Trust the issuing CA (recommended)</button>` : ""}
             <button type="button" class="btn ${ca ? "" : "primary"} sm" data-pin="leaf">${icon("check", "sm")}Trust only this server's certificate</button></div>
           <p class="muted small">${ca ? "The CA covers every server it signs and outlives certificate renewals. " : ""}Compare the fingerprint with your admin before trusting it.</p>`);
      $$("#cert-info [data-pin]").forEach((b) => b.onclick = () => {
        pf.ca_pem.value = b.dataset.pin === "ca" ? ca.pem : c.pem;
        toast(`${b.dataset.pin === "ca" ? "CA" : "Certificate"} added — save the provider`);
        $$("#cert-info [data-pin]").forEach((x) => { x.disabled = x !== b; });
      });
    });
  };
  $("#fetch-cert").onclick = (e) => fetchCert(e.currentTarget);
  const fill = (p) => {
    pf.id.value = p.id || ""; pf.name.value = p.name || ""; pf.type.value = p.type || "anthropic";
    pf.model.value = p.model || ""; pf.base_url.value = p.base_url || ""; pf.api_key.value = "";
    pf.tls_mode.value = p.tls_mode || "system"; pf.ca_pem.value = "";
    $("#cert-info").innerHTML = p.ca_info ? certCard(p.ca_info, true) + `<p class="muted small">Pinned. Paste or fetch a new one to replace it.</p>` : "";
    tlsUi();
    $("#pf-title").textContent = p.id ? `Edit ${p.name}` : "Add provider";
    $("#key-hint").textContent = p.api_key_set ? `A key is saved (${p.api_key_hint || "hidden"}). Leave empty to keep it.` : "Empty = use the environment variable. Local servers need none.";
  };
  pf.onclick = (e) => { const b = e.target.closest("[data-preset]"); if (b) fill({ ...PRESETS[b.dataset.preset], id: pf.id.value }); };
  $("#pf-reset").onclick = () => fill({});
  pf.onsubmit = (e) => {
    e.preventDefault();
    busy(e.submitter, async () => {
      const body = { id: pf.id.value || null, name: pf.name.value.trim(), type: pf.type.value,
        model: pf.model.value.trim(), base_url: pf.base_url.value.trim(), api_key: pf.api_key.value, tls_mode: pf.tls_mode.value };
      if (pf.tls_mode.value === "custom" && pf.ca_pem.value.trim()) body.ca_pem = pf.ca_pem.value.trim();
      if (pf.tls_mode.value !== "custom") body.ca_pem = "";
      await api("/settings/providers", { method: "POST", body });
      toast("Provider saved"); refreshStatus(); pages.settings();
    });
  };
  $("#df").onsubmit = (e) => {
    e.preventDefault();
    const f = e.target;
    busy(e.submitter, async () => {
      await api("/settings", { method: "PUT", body: { default_provider_id: f.default_provider_id.value,
        enrich_provider_id: f.enrich_provider_id.value, ai_max_iterations: Number(f.ai_max_iterations.value || 8),
        verify_answers: f.verify_answers.checked } });
      toast("Saved"); refreshStatus(); pages.settings();
    });
  };
  $("#sf2").onsubmit = (e) => {
    e.preventDefault();
    const f = e.target;
    busy(e.submitter, async () => {
      const body = { search_provider: f.search_provider.value, search_url: f.search_url.value.trim(),
        embedding_provider_id: f.embedding_provider_id.value, embedding_model: f.embedding_model.value.trim(),
        image_provider_id: f.image_provider_id.value, image_model: f.image_model.value.trim() };
      if (f.search_api_key.value) body.search_api_key = f.search_api_key.value;
      if (f.google_api_key.value) body.google_api_key = f.google_api_key.value.trim();
      if (f.google_maps_api_key.value) body.google_maps_api_key = f.google_maps_api_key.value.trim();
      await api("/settings", { method: "PUT", body });
      toast("Saved"); pages.settings();
    });
  };
  $("#find-models").onclick = (e) => {
    const pid = $("#sf2").embedding_provider_id.value;
    if (!pid) { toast("Choose the provider first", true); return; }
    busy(e.currentTarget, async () => {
      const r = await api(`/settings/providers/${pid}/models`);
      $("#emb-models").innerHTML = r.items.map((m) => `<option value="${esc(m.id)}">${m.embedding ? "embedding" : "chat"}</option>`).join("");
      $("#models-found").innerHTML = r.embedding.length
        ? `Embedding models on this server: ${r.embedding.map((m) => `<button type="button" class="tag" data-emb="${esc(m)}">${esc(m)}</button>`).join(" ")}`
        : `<span style="color:var(--warn)">This server serves no embedding model (only: ${r.items.map((m) => esc(m.id)).join(", ") || "nothing"}).
           Add one (e.g. bge-m3) on the server — chat models can't do meaning-based search.</span>`;
      $$("#models-found [data-emb]").forEach((b) => b.onclick = () => { $("#sf2").embedding_model.value = b.dataset.emb; });
    });
  };
  $("#reindex").onclick = (e) => busy(e.currentTarget, async () => {
    const job = await api("/resources/semantic/reindex", { method: "POST" });
    followJob(job.id, $("#reindex-live"));
  });
  $("#plist").onclick = async (e) => {
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const p = s.providers.find((x) => x.id === btn.closest(".li").dataset.id);
    if (btn.dataset.act === "edit") fill(p);
    else if (btn.dataset.act === "del" && confirm(`Remove ${p.name}?`)) {
      await busy(btn, async () => { await api(`/settings/providers/${p.id}`, { method: "DELETE" }); refreshStatus(); pages.settings(); });
    } else if (btn.dataset.act === "test") {
      await busy(btn, async () => {
        const r = await api(`/settings/providers/${p.id}/test`, { method: "POST" });
        if (r.ok) { toast(`${p.name} works · “${r.reply}”`); return; }
        toast(`${p.name}: ${r.error}`, true);
        if (r.certificate) {  // self-signed / private CA: open the provider with the certificate fetched
          fill(p); pf.tls_mode.value = "custom"; tlsUi();
          pf.scrollIntoView({ behavior: "smooth", block: "start" });
          fetchCert($("#fetch-cert"));
        }
      });
    }
  };
  renderBackground($("#bg-card"));
  renderLocation($("#loc-card"));
  renderHostRunner($("#runner-card"));
};

/** Audit log page: everything people did — chats, web searches, agent tools, settings, sign-ins... */
pages.audit = async () => {
  if (!(session.workspace.role === "owner" || session.user.is_admin)) {
    view.innerHTML = `<div class="page">${head("Audit log", "")}${empty("Owners only", "Ask a workspace owner to see this workspace's audit log.")}</div>`;
    return;
  }
  view.innerHTML = `<div class="page">
    ${head("Audit log", "Everything done in this workspace: chats, web searches, agent tools, settings, connections, members and sign-ins — who, when, from where.")}
    <section class="card">
      <div class="card-head" style="flex-wrap:wrap;gap:8px">
        <div class="row" style="gap:6px;flex-wrap:wrap">
          <input id="au-q" placeholder="Action: chat, tool:, web_search, login, provider…" style="width:250px">
          <input id="au-who" placeholder="User email" style="width:180px">
          <select id="au-out" style="width:120px"><option value="">All results</option><option value="ok">ok</option><option value="denied">denied</option><option value="failed">failed</option></select>
          ${session.user.is_admin ? `<label class="chk"><input type="checkbox" id="au-sys"> System (accounts)</label>` : ""}</div>
        <label class="row small muted" style="gap:6px">Keep for <select id="au-ret" style="width:110px"></select></label></div>
      <div class="list scroll" id="au-list"></div><div id="au-pager"></div></section></div>`;
  let page = 1;
  const load = async () => {
    const qs = new URLSearchParams({ page, page_size: 25, action: $("#au-q").value.trim(), actor: $("#au-who").value.trim(),
      outcome: $("#au-out").value, system: Boolean($("#au-sys")?.checked) });
    let r;
    try { r = await api(`/audit?${qs}`); } catch (err) { $("#au-list").innerHTML = empty("Can't load the audit log", esc(err.message)); return; }
    page = r.page;
    const ret = $("#au-ret");
    ret.innerHTML = r.retention_choices.map((d) => `<option value="${d}" ${d === r.retention_days ? "selected" : ""}>${d} day${d > 1 ? "s" : ""}</option>`).join("");
    ret.disabled = !r.can_change_retention;
    $("#au-list").innerHTML = r.items.map((e) => `<div class="li audit">
        <div class="ico">${icon(e.outcome === "ok" ? (e.action.startsWith("tool:") ? "terminal" : e.action === "chat" ? "chat" : e.action === "web_search" ? "globe" : "check") : "x", "sm")}</div>
        <div><div class="title"><span class="mono">${esc(e.action)}</span> ${e.target ? `<span class="muted">· ${esc(e.target)}</span>` : ""}
          ${e.outcome !== "ok" ? `<span class="badge danger-b">${esc(e.outcome)}</span>` : ""}</div>
          <div class="meta"><span>${esc(e.actor_email || "system")}</span>${e.ip ? `<span class="sep"></span><span>${esc(e.ip)}</span>` : ""}
            <span class="sep"></span><span title="${esc(e.created_at)}">${ago(e.created_at)}</span>${e.detail?.error ? `<span class="sep"></span><span style="color:var(--err)">${esc(e.detail.error)}</span>` : ""}</div>
          ${Object.keys(e.detail || {}).length ? `<details class="small muted"><summary>details</summary><pre>${esc(JSON.stringify(e.detail, null, 2))}</pre></details>` : ""}</div></div>`).join("")
      || empty("Nothing recorded", "Chats, web searches, agent tools and changes appear here.");
    $("#au-pager").innerHTML = pagerHtml(r, "events");
  };
  let t;
  const later = () => { clearTimeout(t); t = setTimeout(() => { page = 1; load(); }, 250); };
  $("#au-q").oninput = later; $("#au-who").oninput = later;
  $("#au-out").onchange = () => { page = 1; load(); };
  if ($("#au-sys")) $("#au-sys").onchange = () => { page = 1; load(); };
  $("#au-ret").onchange = async (e) => {
    try { await api("/audit/retention", { method: "PUT", body: { days: Number(e.target.value) } }); toast(`Audit log kept for ${e.target.value} days`); }
    catch (err) { toast(err.message, true); load(); }
  };
  onPager($("#au-pager"), (n) => { page = n; load().then(() => { $("#au-list").scrollTop = 0; }); });
  await load();
};

// ================================================================ command palette (Ctrl/Cmd + K)
function openPalette() {
  if ($(".overlay")) return;
  const navItems = NAV.flatMap(([, items]) => items.map(([route, ic, text]) => ({ group: "Go to", icon: ic, label: text, run: () => (location.hash = `#/${route}`) })));
  const overlay = document.createElement("div");
  overlay.className = "overlay";
  overlay.innerHTML = `<div class="palette"><input placeholder="Search, paste a link, ask something…"><div class="opts"></div></div>`;
  document.body.appendChild(overlay);
  const input = $("input", overlay), list = $(".opts", overlay);
  let options = [], active = 0;
  const close = () => overlay.remove();
  const render = () => {
    const q = input.value.trim();
    options = [];
    if (q) {
      const isUrl = /https?:\/\//.test(q);
      options.push({ group: "Actions", icon: isUrl ? "link" : "note", label: isUrl ? "Save link" : `Save as note: “${q.slice(0, 50)}”`,
        run: () => capture(q, null).then(() => current.route === "home" && pages.home()) });
      options.push({ group: "Actions", icon: "chat", label: `Ask brain: “${q.slice(0, 50)}”`,
        run: () => { location.hash = "#/brain"; setTimeout(() => { const a = $("#ask"); if (a) { a.value = q; $("#send").click(); } }, 150); } });
      options.push({ group: "Actions", icon: "search", label: `Search library for “${q.slice(0, 40)}”`,
        run: () => { location.hash = "#/knowledge"; setTimeout(() => { const s = $("#q"); if (s) { s.value = q; s.dispatchEvent(new Event("input")); } }, 150); } });
      options.push({ group: "Actions", icon: "memory", label: `Remember: “${q.slice(0, 50)}”`,
        run: () => api("/memories", { method: "POST", body: { content: q } }).then(() => toast("Saved to memory")).catch((e) => toast(e.message, true)) });
    }
    options.push(...navItems.filter((n) => !q || n.label.toLowerCase().includes(q.toLowerCase())));
    active = Math.max(0, Math.min(active, options.length - 1));
    let lastGroup = "";
    list.innerHTML = options.map((o, i) => {
      const g = o.group !== lastGroup ? `<div class="group">${o.group}</div>` : "";
      lastGroup = o.group;
      return `${g}<div class="opt ${i === active ? "on" : ""}" data-i="${i}">${icon(o.icon)}<span>${esc(o.label)}</span>${i === active ? `<span class="k">Enter</span>` : ""}</div>`;
    }).join("");
  };
  input.oninput = () => { active = 0; render(); };
  input.onkeydown = (e) => {
    if (e.key === "ArrowDown") { active = Math.min(active + 1, options.length - 1); render(); e.preventDefault(); }
    else if (e.key === "ArrowUp") { active = Math.max(active - 1, 0); render(); e.preventDefault(); }
    else if (e.key === "Enter") { const o = options[active]; close(); o?.run(); }
    else if (e.key === "Escape") close();
  };
  list.onclick = (e) => { const el = e.target.closest("[data-i]"); if (el) { close(); options[Number(el.dataset.i)].run(); } };
  overlay.onclick = (e) => { if (e.target === overlay) close(); };
  render();
  input.focus();
}
document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); }
});
$("#open-palette").onclick = openPalette;

// -- connections (GitHub, Azure DevOps, Google)
const KIND_LABEL = { github: "GitHub", azure_devops: "Azure DevOps", google: "Google", microsoft: "Microsoft 365" };
const KIND_ICON = { github: "branch", azure_devops: "board", google: "mail", microsoft: "mail" };
const isTeamWs = () => (session.workspaces.find((w) => w.id === session.workspace.id) || {}).kind === "team";
const scopeField = () => isTeamWs() && session.workspace.role === "owner"
  ? field("Who can use it", `<select name="scope"><option value="personal">Only me</option><option value="workspace">Everyone in this workspace</option></select>`,
    "shared tokens are only sent to owners' runners") : "";
const conns = { items: [], loaded: false };
async function loadConnections() { Object.assign(conns, await api("/connections"), { loaded: true }); return conns; }
const connOptions = (kind) => conns.items.filter((c) => c.kind === kind && c.status === "active")
  .map((c) => `<option value="${esc(c.id)}">${esc(c.name)}${c.account ? ` · ${esc(c.account)}` : ""}</option>`).join("");

pages.connections = async () => {
  await loadConnections();
  const gapp = await api("/connections/google/app").catch(() => ({ configured: false }));
  const mapp = await api("/connections/microsoft/app").catch(() => ({ configured: false }));
  const isAdmin = session.user.is_admin;
  const STEPS = `<ol class="steps">
      <li>Open <a href="https://console.cloud.google.com/projectcreate" target="_blank" rel="noopener">Google Cloud → New project</a> (any name, e.g. “SecondMe”).</li>
      <li>Enable the <a href="https://console.cloud.google.com/apis/library/gmail.googleapis.com" target="_blank" rel="noopener">Gmail API</a> and the
        <a href="https://console.cloud.google.com/apis/library/drive.googleapis.com" target="_blank" rel="noopener">Drive API</a>.</li>
      <li><a href="https://console.cloud.google.com/auth/branding" target="_blank" rel="noopener">OAuth consent screen</a>: app name SecondMe;
        audience <b>Internal</b> if you use Google Workspace, otherwise <b>External</b> and add yourself as a test user.</li>
      <li><a href="https://console.cloud.google.com/auth/clients/create" target="_blank" rel="noopener">Create an OAuth client</a> of type
        ${session.status?.deployment === "server"
          ? `<b>Web application</b> with this redirect URL: <code>${esc(conns.google_redirect_uri)}</code>`
          : `<b>Desktop app</b> — no redirect URL needed`} — and paste its ID and secret below.</li></ol>`;
  const googleCard = gapp.configured
    ? `<form class="card-body stack" data-google>
        <p class="muted">Read-only access to your Gmail and Drive. You'll pick the Google account and approve it on Google's page.</p>
        ${field("Name", `<input name="name" value="Google" maxlength="120">`)}
        ${scopeField()}
        <div class="row"><button class="btn primary">${icon("mail", "sm")}Sign in with Google</button></div>
        <div id="g-next" class="small muted"></div>
        ${isAdmin && gapp.source === "settings" ? `<details class="small muted"><summary>Admin: Google sign-in is set up (${esc(gapp.client_id.slice(0, 18))}…)</summary>
          <button type="button" class="btn ghost sm danger" id="g-app-clear">Remove SecondMe's Google client</button></details>` : ""}</form>`
    : isAdmin
      ? `<form class="card-body stack" data-google-app>
          <p class="small"><b>One-time setup.</b> Google only lets registered apps read Gmail and Drive, so SecondMe needs its own
            Google client — about 3 minutes, once. After that everyone just clicks <b>Sign in with Google</b>.</p>
          ${STEPS}
          ${field("Client ID", `<input name="client_id" required spellcheck="false" placeholder="….apps.googleusercontent.com">`)}
          ${field("Client secret", `<input name="client_secret" type="password" required autocomplete="off">`)}
          <div class="row"><button class="btn primary">Save — enable Google sign-in</button></div></form>`
      : `<div class="card-body"><p class="muted">Google sign-in isn't set up yet. Ask an admin to enable it once on this page —
          then you just click “Sign in with Google”.</p></div>`;
  const viewer = session.workspace.role === "viewer";
  const row = (c) => `<div class="li" style="grid-template-columns:auto minmax(0,1fr) auto">
    <div class="ico">${icon(KIND_ICON[c.kind], "sm")}</div>
    <div><div class="title">${esc(c.name)} <span class="badge">${KIND_LABEL[c.kind]}</span> <span class="badge ${c.scope === "workspace" ? "accent" : "solid"}">${c.scope === "workspace" ? "Shared" : "Personal"}</span></div>
      <div class="meta"><span class="status-line" style="display:inline-flex"><span class="dot ${c.status === "active" ? "on" : ""}"></span>${
        c.status === "active" ? `Connected as ${esc(c.account || "—")}` : c.status === "pending" ? "Waiting for sign-in" : `Error: ${esc(c.status_detail).slice(0, 160)}`}</span>
        · ${esc(c.config.org_url || c.config.base_url || c.config.client_id || "")}${c.config.default_project ? ` · project ${esc(c.config.default_project)}` : ""}
        ${c.last_checked_at ? ` · checked ${ago(c.last_checked_at)}` : ""}</div></div>
    <div class="row">${c.kind !== "google" ? `<button class="btn ghost sm" data-token="${c.id}">Replace token</button>` : ""}
      <button class="btn ghost sm" data-test="${c.id}">${icon("refresh", "sm")}Test</button>
      <button class="btn ghost sm danger" data-rm="${c.id}">Remove</button></div></div>`;
  const pat = (kind) => `<form class="card-body stack" data-add="${kind}">
    ${field("Name", `<input name="name" placeholder="${kind === "github" ? "Work GitHub" : "Company DevOps"}" maxlength="120">`)}
    ${kind === "github"
      ? field("API URL", `<input name="base_url" placeholder="https://api.github.com">`, "GitHub Enterprise: https://ghe.company.com/api/v3")
      : field("Organization URL", `<input name="org_url" required placeholder="https://dev.azure.com/your-org">`)
        + field("Default project", `<input name="default_project" placeholder="optional">`)}
    ${scopeField()}
    ${field("Personal access token", `<input name="token" type="password" required autocomplete="off" spellcheck="false">`,
      kind === "github" ? "fine-grained: Contents R/W, Issues R/W, Pull requests R/W, Metadata R"
        : "scopes: Code R/W, Work Items R/W, Project & Team R, Build R")}
    <div class="row"><button class="btn primary">${icon("plus", "sm")}Connect ${KIND_LABEL[kind]}</button></div></form>`;
  view.innerHTML = `<div class="page">
    ${head("Connections", "Your accounts on GitHub, Azure DevOps, Microsoft 365 and Google. Tokens are encrypted, tested, and never shown again.",
      `<a class="btn" href="#/work">${icon("branch", "sm")}Repos & work</a>`)}
    <section class="card" style="margin-bottom:16px"><div class="card-head"><h2>Connected</h2><span class="hint">${conns.items.length} connection${conns.items.length === 1 ? "" : "s"}</span></div>
      <div class="list">${conns.items.map(row).join("") || empty("Nothing connected yet", "Add GitHub or Azure DevOps with a personal access token, or sign in with Google.")}</div></section>
    ${viewer ? `<div class="card card-body muted">You have view-only access in this workspace.</div>` : `<div class="grid g2">
      <section class="card"><div class="card-head"><h2>${icon("branch", "sm")} GitHub</h2></div>${pat("github")}</section>
      <section class="card"><div class="card-head"><h2>${icon("board", "sm")} Azure DevOps</h2></div>${pat("azure_devops")}</section>
      <section class="card"><div class="card-head"><h2>${icon("mail", "sm")} Outlook, Calendar & OneDrive</h2><span class="hint">Microsoft 365</span></div>
        ${mapp.configured
          ? `<form class="card-body stack" data-microsoft>
              <p class="muted">Read and send mail (sending needs your approval), calendar and Teams meetings, OneDrive files.</p>
              ${field("Name", `<input name="name" value="Microsoft 365" maxlength="120">`)}${scopeField()}
              <div class="row"><button class="btn primary">${icon("mail", "sm")}Sign in with Microsoft</button></div>
              <div id="m-next" class="small muted"></div></form>`
          : isAdmin ? `<form class="card-body stack" data-microsoft-app>
              <p class="small"><b>One-time setup</b> (an admin of your Microsoft 365, ~3 minutes):</p>
              <ol class="steps"><li><a href="https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade" target="_blank" rel="noopener">Entra ID → App registrations</a> → <b>New registration</b>, name “SecondMe”.</li>
                <li>Redirect URI: platform <b>Public client/native (mobile & desktop)</b> → <code>${esc(mapp.redirect_uri || "")}</code></li>
                <li>API permissions → Microsoft Graph → Delegated: <code>Mail.ReadWrite Mail.Send Calendars.ReadWrite Files.Read User.Read offline_access</code> → <b>Grant admin consent</b>.</li>
                <li>Copy the <b>Application (client) ID</b> (and Directory/tenant ID for company-only sign-in) below.</li></ol>
              ${field("Application (client) ID", `<input name="client_id" required spellcheck="false" placeholder="1a2b3c4d-…">`)}
              ${field("Tenant (optional)", `<input name="tenant" placeholder="your tenant id or ozdilek.com.tr — empty: any account">`)}
              <div class="row"><button class="btn primary">Save — enable Microsoft sign-in</button></div></form>`
          : `<div class="card-body"><p class="muted">Microsoft sign-in isn't set up yet. Ask an admin to enable it once on this page.</p></div>`}</section>
      <section class="card"><div class="card-head"><h2>${icon("mail", "sm")} Gmail, Drive & Calendar</h2><span class="hint">Google</span></div>
        ${googleCard}</section></div>`}
  </div>`;
  view.onclick = async (e) => {
    const copy = e.target.closest("[data-copy]");
    if (copy) { e.preventDefault(); await navigator.clipboard.writeText(copy.dataset.copy).catch(() => {}); toast("Copied"); return; }
    const test = e.target.closest("[data-test]");
    if (test) { await busy(test, async () => { const c = await api(`/connections/${test.dataset.test}/test`, { method: "POST" });
      toast(c.status === "active" ? `OK · ${c.account}` : c.status_detail, c.status !== "active"); pages.connections(); }); return; }
    const rm = e.target.closest("[data-rm]");
    if (rm && confirm("Remove this connection? The token is deleted from SecondMe (revoke it at the provider too).")) {
      await busy(rm, async () => { await api(`/connections/${rm.dataset.rm}`, { method: "DELETE" }); pages.connections(); }); return; }
    const tok = e.target.closest("[data-token]");
    if (tok) {
      const token = prompt("New personal access token (stored encrypted):");
      if (token) await busy(tok, async () => { const c = await api(`/connections/${tok.dataset.token}`, { method: "PATCH", body: { token } });
        toast(c.status === "active" ? "Token replaced" : c.status_detail, c.status !== "active"); pages.connections(); });
    }
  };
  $$("form[data-add]").forEach((form) => form.onsubmit = (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(form));
    const kind = form.dataset.add;
    const config = kind === "github" ? { base_url: f.base_url } : { org_url: f.org_url, default_project: f.default_project };
    busy(form.querySelector(".btn.primary"), async () => {
      const c = await api("/connections", { method: "POST", body: { kind, name: f.name || KIND_LABEL[kind], scope: f.scope || "personal", config, token: f.token } });
      toast(c.status === "active" ? `Connected as ${c.account}` : `Saved, but the test failed: ${c.status_detail}`, c.status !== "active");
      pages.connections();
    });
  });
  const g = $("form[data-google]");
  if (g) g.onsubmit = (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(g));
    busy(g.querySelector(".btn.primary"), async () => {
      const r = await api("/connections/google/start", { method: "POST", body: { name: f.name, scope: f.scope || "personal" } });
      window.open(r.auth_url, "_blank", "noopener");
      $("#g-next").innerHTML = `Finish signing in in your browser, then <a href="#/connections" id="g-done">refresh</a>.
        If no window opened, <a href="${esc(r.auth_url)}" target="_blank" rel="noopener">open the sign-in page</a>.`;
      $("#g-done").onclick = (ev) => { ev.preventDefault(); pages.connections(); };
    });
  };
  const ms = $("form[data-microsoft]");
  if (ms) ms.onsubmit = (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(ms));
    busy(ms.querySelector(".btn.primary"), async () => {
      const r = await api("/connections/microsoft/start", { method: "POST", body: { name: f.name, scope: f.scope || "personal" } });
      window.open(r.auth_url, "_blank", "noopener");
      $("#m-next").innerHTML = `Finish signing in in your browser, then <a href="#/connections" id="m-done">refresh</a>.`;
      $("#m-done").onclick = (ev) => { ev.preventDefault(); pages.connections(); };
    });
  };
  const ma = $("form[data-microsoft-app]");
  if (ma) ma.onsubmit = (e) => {
    e.preventDefault();
    busy(ma.querySelector(".btn.primary"), async () => {
      await api("/connections/microsoft/app", { method: "PUT", body: { client_id: ma.client_id.value.trim(), tenant: ma.tenant.value.trim() } });
      toast("Microsoft sign-in is ready for everyone"); pages.connections();
    });
  };
  const ga = $("form[data-google-app]");
  if (ga) ga.onsubmit = (e) => {
    e.preventDefault();
    busy(ga.querySelector(".btn.primary"), async () => {
      await api("/connections/google/app", { method: "PUT", body: { client_id: ga.client_id.value.trim(), client_secret: ga.client_secret.value.trim() } });
      toast("Google sign-in is ready for everyone"); pages.connections();
    });
  };
  const gc = $("#g-app-clear");
  if (gc) gc.onclick = () => {
    if (!confirm("Remove SecondMe's Google client? Existing Google connections stop refreshing.")) return;
    busy(gc, async () => { await api("/connections/google/app", { method: "PUT", body: { clear: true } }); pages.connections(); });
  };
};

// -- repos & work items (Azure DevOps, GitHub, local git)
const work = { tab: "devops", project: "", repo: "", folder: "" };
const PROTECTED = ["main", "master", "develop", "release", "production", "prod"];
const runnerPick = () => {
  const server = session.status?.deployment === "server";
  const options = cache.runners.map((r) => `<option value="${r.id}">${esc(r.name)}${runnerOnline(r) ? "" : " (offline)"}</option>`).join("");
  return field("Where", `<select name="runner_id">${server ? "" : `<option value="">This computer</option>`}${options}</select>`,
    server ? "git runs on your computer (runner)" : "");
};
async function gitOp(op, body, button) {
  let result;
  await busy(button, async () => { result = await api(`/git/${op}`, { method: "POST", body }); });
  return result;
}
function cloneDialog(url, name) {
  const base = recentDirs()[0] || "";
  const sep = base.includes("\\") ? "\\" : "/";
  const folder = prompt(`Clone ${url}\ninto folder:`, base ? `${base.replace(/[\\/]+$/, "")}${sep}${name}` : name);
  if (!folder) return;
  const runner_id = $("#work-runner")?.value || "";
  const button = document.activeElement;
  gitOp("clone", { url, folder, runner_id }, button).then((r) => {
    if (!r) return;
    rememberDir(folder.replace(/[\\/][^\\/]+$/, "") || folder);
    toast(`Cloned to ${r.folder} (${r.branch})`);
    work.folder = r.folder; work.tab = "local"; pages.work();
  });
}

pages.work = async () => {
  await Promise.all([loadConnections(), loadCatalog()]);
  const has = (k) => conns.items.some((c) => c.kind === k && c.status === "active");
  const tabs = [["devops", "Azure DevOps"], ["github", "GitHub"], ["local", "Local repos"], ["google", "Gmail & Drive"]];
  view.innerHTML = `<div class="page">
    ${head("Repos & work", "Work items, issues and pull requests — and git on your own folders. Agents get the same abilities as tools.",
      `<a class="btn" href="#/connections">${icon("link", "sm")}Connections</a>`)}
    <div class="row" style="margin-bottom:14px;justify-content:space-between"><div class="tabs">${tabs.map(([k, t]) =>
      `<button data-wtab="${k}" class="${work.tab === k ? "on" : ""}">${t}</button>`).join("")}</div>
      <div style="min-width:220px">${runnerPick().replace('name="runner_id"', 'id="work-runner" name="runner_id"')}</div></div>
    <div id="work-body"></div></div>`;
  view.onclick = (e) => {
    const t = e.target.closest("[data-wtab]");
    if (t) { work.tab = t.dataset.wtab; pages.work(); return; }
    const c = e.target.closest("[data-clone]");
    if (c) cloneDialog(c.dataset.clone, c.dataset.name);
  };
  const body = $("#work-body");
  const need = (k) => { body.innerHTML = empty(`No ${KIND_LABEL[k]} connection`, `<a class="btn" href="#/connections">Connect ${KIND_LABEL[k]}</a>`); };
  if (work.tab === "devops") return has("azure_devops") ? workDevOps(body) : need("azure_devops");
  if (work.tab === "github") return has("github") ? workGitHub(body) : need("github");
  if (work.tab === "google") return has("google") ? workGoogle(body) : need("google");
  return workLocal(body);
};

const linkOut = (url) => url ? `<a class="btn ghost sm icon" href="${esc(url)}" target="_blank" rel="noopener" title="Open">${icon("arrowout", "sm")}</a>` : "";

async function workDevOps(body) {
  const sel = (id) => `<select id="${id}">${connOptions("azure_devops")}</select>`;
  body.innerHTML = `<div class="row frow" style="gap:10px;margin-bottom:12px">${field("Connection", sel("ado-conn"))}${field("Project", `<select id="ado-project"><option value="">All projects</option></select>`)}</div>
    <div class="grid g2">
      <section class="card"><div class="card-head"><h2>My work items</h2><button class="btn ghost sm" id="ado-reload">${icon("refresh", "sm")}</button></div>
        <div class="list" id="ado-items"><div class="card-body muted">Loading…</div></div></section>
      <section class="card"><div class="card-head"><h2>New work item</h2></div>
        <form class="card-body stack" id="ado-new">
          <div class="row">${field("Type", `<select name="item_type"><option>Task</option><option>Bug</option><option>User Story</option><option>Issue</option><option>Feature</option></select>`)}</div>
          ${field("Title", `<input name="title" required maxlength="256">`)}
          ${field("Description", `<textarea name="description" rows="3"></textarea>`)}
          <div class="row"><button class="btn primary">${icon("plus", "sm")}Create</button></div></form>
        <div class="card-head" style="border-top:1px solid var(--border)"><h2>Repositories</h2></div><div class="list" id="ado-repos"></div>
        <div class="card-head" style="border-top:1px solid var(--border)"><h2>Active pull requests</h2></div><div class="list" id="ado-prs"></div></section>
    </div>`;
  const conn = () => $("#ado-conn").value;
  const project = () => $("#ado-project").value;
  const q = (extra = {}) => "?" + new URLSearchParams({ connection: conn(), ...extra });
  const def = conns.items.find((c) => c.id === conn())?.config.default_project || "";
  api(`/connectors/devops/projects${q()}`).then((r) => {
    $("#ado-project").innerHTML = `<option value="">All projects</option>` + r.items.map((p) => `<option ${p.name === (work.project || def) ? "selected" : ""}>${esc(p.name)}</option>`).join("");
    loadAll();
  }).catch((err) => { $("#ado-items").innerHTML = empty("Can't reach Azure DevOps", esc(err.message)); });
  const loadAll = () => {
    work.project = project();
    api(`/connectors/devops/work-items${q({ project: project() })}`).then((r) => {
      $("#ado-items").innerHTML = r.items.map((w) => `<div class="li" style="grid-template-columns:minmax(0,1fr) auto">
        <div><div class="title">#${w.id} ${esc(w.title)}</div><div class="meta">${esc(w.type)} · ${esc(w.project)} · ${esc(w.iteration)}</div></div>
        <div class="row"><select data-state="${w.id}" title="State">${[...new Set([w.state, "New", "Active", "Resolved", "Closed"])].map((s) =>
          `<option ${s === w.state ? "selected" : ""}>${esc(s)}</option>`).join("")}</select>
          <button class="btn ghost sm" data-comment="${w.id}" title="Comment">${icon("chat", "sm")}</button>
          <button class="btn ghost sm" data-ask="${w.id}" data-title="${esc(w.title)}" title="Ask the brain to plan it">${icon("wand", "sm")}</button>${linkOut(w.url)}</div></div>`).join("")
        || empty("Nothing assigned to you", "Open work items assigned to you show up here.");
    }).catch((err) => { $("#ado-items").innerHTML = empty("Error", esc(err.message)); });
    if (!project()) { $("#ado-repos").innerHTML = `<div class="card-body muted small">Choose a project.</div>`; $("#ado-prs").innerHTML = ""; return; }
    api(`/connectors/devops/repos${q({ project: project() })}`).then((r) => {
      $("#ado-repos").innerHTML = r.items.map((x) => `<div class="li" style="grid-template-columns:minmax(0,1fr) auto"><div><div class="title">${esc(x.name)}</div>
        <div class="meta">${esc(x.default_branch)}</div></div><div class="row"><button class="btn sm" data-clone="${esc(x.clone_url)}" data-name="${esc(x.name)}">Clone</button>${linkOut(x.url)}</div></div>`).join("") || empty("No repositories");
    }).catch((err) => { $("#ado-repos").innerHTML = empty("Error", esc(err.message)); });
    api(`/connectors/devops/pulls${q({ project: project() })}`).then((r) => {
      $("#ado-prs").innerHTML = r.items.map((p) => `<div class="li" style="grid-template-columns:minmax(0,1fr) auto"><div><div class="title">!${p.id} ${esc(p.title)}</div>
        <div class="meta">${esc(p.repo)} · ${esc(p.source)} → ${esc(p.target)} · ${esc(p.author)}</div></div>${linkOut(p.url)}</div>`).join("") || empty("No active pull requests");
    }).catch(() => { $("#ado-prs").innerHTML = ""; });
  };
  $("#ado-conn").onchange = () => workDevOps(body);
  $("#ado-project").onchange = loadAll;
  $("#ado-reload").onclick = loadAll;
  body.onchange = async (e) => {
    const s = e.target.closest("[data-state]");
    if (!s) return;
    try { await api(`/connectors/devops/work-items/${s.dataset.state}`, { method: "PATCH", body: { state: s.value, connection: conn() } }); toast(`#${s.dataset.state} → ${s.value}`); }
    catch (err) { toast(err.message, true); loadAll(); }
  };
  body.onclick = async (e) => {
    const c = e.target.closest("[data-comment]");
    if (c) { const comment = prompt("Comment:"); if (comment) await busy(c, async () => {
      await api(`/connectors/devops/work-items/${c.dataset.comment}`, { method: "PATCH", body: { comment, connection: conn() } }); toast("Comment added"); }); return; }
    const a = e.target.closest("[data-ask]");
    if (a) { sessionStorage.setItem("secondme.ask", `Read Azure DevOps work item #${a.dataset.ask} ("${a.dataset.title}") and make a plan to implement it.`); location.hash = "#/brain"; }
  };
  $("#ado-new").onsubmit = (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    if (!project() && !def) { toast("Choose a project first", true); return; }
    busy(e.target.querySelector(".btn.primary"), async () => {
      const w = await api("/connectors/devops/work-items", { method: "POST", body: { ...f, project: project() || def, connection: conn() } });
      toast(`Created #${w.id}`); e.target.reset(); loadAll();
    });
  };
}

async function workGitHub(body) {
  body.innerHTML = `<div class="row frow" style="gap:10px;margin-bottom:12px">${field("Connection", `<select id="gh-conn">${connOptions("github")}</select>`)}</div>
    <div class="grid g2">
      <section class="card"><div class="card-head"><h2>Repositories</h2></div><div class="list" id="gh-repos"><div class="card-body muted">Loading…</div></div></section>
      <section class="card"><div class="card-head"><h2 id="gh-title">Issues</h2><span class="hint">pick a repository</span></div>
        <div class="list" id="gh-issues"></div>
        <div class="card-head" style="border-top:1px solid var(--border)"><h2>Pull requests</h2></div><div class="list" id="gh-prs"></div>
        <form class="card-body stack" id="gh-new" hidden style="border-top:1px solid var(--border)">
          ${field("New issue", `<input name="title" required maxlength="256" placeholder="Title">`)}
          <textarea name="body" rows="3" placeholder="Description (markdown)"></textarea>
          <div class="row"><button class="btn primary">${icon("plus", "sm")}Create issue</button></div></form></section></div>`;
  const conn = () => $("#gh-conn").value;
  const q = (extra = {}) => "?" + new URLSearchParams({ connection: conn(), ...extra });
  const loadRepo = (repo) => {
    work.repo = repo;
    $("#gh-title").textContent = `Issues · ${repo}`;
    $("#gh-new").hidden = false;
    api(`/connectors/github/issues${q({ repo })}`).then((r) => {
      $("#gh-issues").innerHTML = r.items.map((i) => `<div class="li" style="grid-template-columns:minmax(0,1fr) auto"><div><div class="title">#${i.number} ${esc(i.title)}</div>
        <div class="meta">${esc(i.author)}${i.labels.length ? " · " + i.labels.map(esc).join(", ") : ""}</div></div>${linkOut(i.url)}</div>`).join("") || empty("No open issues");
    }).catch((err) => { $("#gh-issues").innerHTML = empty("Error", esc(err.message)); });
    api(`/connectors/github/pulls${q({ repo })}`).then((r) => {
      $("#gh-prs").innerHTML = r.items.map((p) => `<div class="li" style="grid-template-columns:minmax(0,1fr) auto"><div><div class="title">#${p.number} ${esc(p.title)}</div>
        <div class="meta">${esc(p.head)} → ${esc(p.base)} · ${esc(p.author)}${p.draft ? " · draft" : ""}</div></div>${linkOut(p.url)}</div>`).join("") || empty("No open pull requests");
    }).catch(() => { $("#gh-prs").innerHTML = ""; });
  };
  api(`/connectors/github/repos${q()}`).then((r) => {
    $("#gh-repos").innerHTML = r.items.map((x) => `<div class="li" style="grid-template-columns:minmax(0,1fr) auto"><div style="cursor:pointer" data-repo="${esc(x.full_name)}">
      <div class="title">${esc(x.full_name)} ${x.private ? `<span class="badge solid">private</span>` : ""}</div><div class="meta">${esc(x.description).slice(0, 90)} · ${ago(x.updated_at)}</div></div>
      <div class="row"><button class="btn sm" data-clone="${esc(x.clone_url)}" data-name="${esc(x.full_name.split("/")[1])}">Clone</button>${linkOut(x.url)}</div></div>`).join("") || empty("No repositories");
    if (work.repo) loadRepo(work.repo);
  }).catch((err) => { $("#gh-repos").innerHTML = empty("Can't reach GitHub", esc(err.message)); });
  $("#gh-conn").onchange = () => workGitHub(body);
  body.onclick = (e) => { const r = e.target.closest("[data-repo]"); if (r) loadRepo(r.dataset.repo); };
  $("#gh-new").onsubmit = (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    busy(e.target.querySelector(".btn.primary"), async () => {
      const i = await api("/connectors/github/issues", { method: "POST", body: { ...f, repo: work.repo, connection: conn() } });
      toast(`Created #${i.number}`); e.target.reset(); loadRepo(work.repo);
    });
  };
}

async function workLocal(body) {
  body.innerHTML = `<section class="card"><div class="card-body stack">
      ${field("Repository folder", `<input id="git-folder" list="dirs" value="${esc(work.folder)}" placeholder="C:\\code\\my-app">`)}
      <datalist id="dirs">${recentDirs().map((d) => `<option value="${esc(d)}">`).join("")}</datalist>
      <div class="row"><button class="btn" data-git="status">Status</button><button class="btn" data-git="pull">${icon("refresh", "sm")}Pull</button>
        <button class="btn" data-git="log">History</button><button class="btn" data-git="diff">Diff</button></div></div>
    <div class="card-body stack" style="border-top:1px solid var(--border)">
      <div class="row frow" style="gap:10px;align-items:end">${field("New branch", `<input id="git-branch" placeholder="feature/my-change">`)}<button class="btn" data-git="branch">Create branch</button></div>
      <div class="row frow" style="gap:10px;align-items:end">${field("Commit message", `<input id="git-msg" placeholder="Describe the change">`)}<button class="btn" data-git="commit">Commit all</button>
        <button class="btn primary" data-git="push">${icon("up", "sm")}Push</button></div></div>
    <div class="card-body" style="border-top:1px solid var(--border)"><pre class="git-out" id="git-out">Choose a folder and run Status.</pre></div></section>`;
  const out = $("#git-out");
  const show = (r) => {
    if (!r) return;
    if (r.changes) out.textContent = `${r.summary}\n${r.changes.join("\n") || "(clean)"}`;
    else if (r.commits) out.textContent = r.commits.map((c) => `${c.sha}  ${c.subject}  — ${c.author}, ${c.when}`).join("\n") || "(no commits)";
    else if (r.patch !== undefined) out.textContent = `${r.stat}\n\n${r.patch}` || "(no changes)";
    else out.textContent = [r.branch ? `branch: ${r.branch}` : "", r.sha ? `commit: ${r.sha}` : "", r.output || ""].filter(Boolean).join("\n") || "done";
  };
  body.onclick = async (e) => {
    const b = e.target.closest("[data-git]");
    if (!b) return;
    const folder = $("#git-folder").value.trim();
    if (!folder) { toast("Enter the repository folder", true); return; }
    work.folder = folder;
    const op = b.dataset.git;
    const req = { folder, runner_id: $("#work-runner")?.value || "" };
    if (op === "branch") req.name = $("#git-branch").value.trim();
    if (op === "commit") { req.message = $("#git-msg").value.trim(); if (!req.message) { toast("Write a commit message", true); return; } }
    if (op === "push") {
      const st = await gitOp("status", { folder, runner_id: req.runner_id }, b);
      if (!st) return;
      if (PROTECTED.includes(st.branch)) {
        if (!confirm(`Push directly to protected branch '${st.branch}'?\nUsually you push a feature branch and open a pull request.`)) return;
        req.allow_protected = true;
      }
    }
    const r = await gitOp(op, req, b);
    if (r) { show(r); if (op !== "status" && op !== "log" && op !== "diff") toast(`git ${op} done`); if (op === "commit") $("#git-msg").value = ""; }
  };
  if (work.folder) $("[data-git=status]").click();
}

async function workGoogle(body) {
  body.innerHTML = `<div class="row frow" style="gap:10px;margin-bottom:12px">${field("Connection", `<select id="g-conn">${connOptions("google")}</select>`)}</div>
    <div class="grid g2">
      <section class="card"><div class="card-head"><h2>Gmail</h2></div><form class="card-body row" id="g-mail"><input name="q" value="newer_than:7d" style="flex:1"><button class="btn">${icon("search", "sm")}</button></form>
        <div class="list" id="g-mails"></div></section>
      <section class="card"><div class="card-head"><h2>Drive</h2></div><form class="card-body row" id="g-drive"><input name="q" placeholder="search files" style="flex:1" required><button class="btn">${icon("search", "sm")}</button></form>
        <div class="list" id="g-files"></div></section></div>`;
  const conn = () => $("#g-conn").value;
  $("#g-mail").onsubmit = (e) => {
    e.preventDefault();
    busy(e.target.querySelector(".btn"), async () => {
      const r = await api(`/connectors/google/gmail?${new URLSearchParams({ q: e.target.q.value, connection: conn() })}`);
      $("#g-mails").innerHTML = r.items.map((m) => `<div class="li" style="grid-template-columns:minmax(0,1fr)"><div><div class="title">${esc(m.subject || "(no subject)")}</div>
        <div class="meta">${esc(m.from)} · ${esc(m.date)}</div><div class="meta">${esc(m.snippet)}</div></div></div>`).join("") || empty("No messages");
    });
  };
  $("#g-drive").onsubmit = (e) => {
    e.preventDefault();
    busy(e.target.querySelector(".btn"), async () => {
      const r = await api(`/connectors/google/drive?${new URLSearchParams({ q: e.target.q.value, connection: conn() })}`);
      $("#g-files").innerHTML = r.items.map((f) => `<div class="li" style="grid-template-columns:minmax(0,1fr) auto"><div><div class="title">${esc(f.name)}</div>
        <div class="meta">${esc(f.type.split(".").pop())} · ${ago(f.modified)}</div></div>${linkOut(f.url)}</div>`).join("") || empty("No files");
    });
  };
  $("#g-mail").requestSubmit();
}

// -- alerts ("tell me when ...")
const WATCH_KINDS = { gmail: "Gmail", outlook: "Outlook", youtube_channel: "YouTube channel (new videos)", devops_work_items: "Azure DevOps work items", github_issues: "GitHub issues" };
pages.watches = async () => {
  const r = await api("/watches");
  view.innerHTML = `<div class="page">
    ${head("Alerts", "Checked in the background every 2 minutes — new matches pop up, go to the bell and appear as Windows notifications. Easiest: ask the brain, e.g. “tell me when an email from the bank arrives”.")}
    <div class="cols"><section class="card"><div class="card-head"><h2>Your alerts</h2><span class="hint">${r.items.length}</span></div>
      <div class="list">${r.items.map((w) => `<div class="li" data-id="${w.id}" style="grid-template-columns:auto minmax(0,1fr) auto">
        <div class="ico">${icon("bell", "sm")}</div>
        <div><div class="title">${esc(w.label)} ${w.active ? "" : `<span class="badge">paused</span>`}</div>
          <div class="meta"><span>${esc(WATCH_KINDS[w.kind] || w.kind)}</span>${w.query ? `<span class="sep"></span><span class="mono">${esc(w.query)}</span>` : ""}
            <span class="sep"></span><span>${w.hits} alert${w.hits === 1 ? "" : "s"}</span>${w.last_checked_at ? `<span class="sep"></span><span>checked ${ago(w.last_checked_at)}</span>` : ""}</div>
          ${w.last_error ? `<div class="meta" style="color:var(--err)">${esc(w.last_error)}</div>` : ""}</div>
        <div class="row"><button class="btn ghost sm" data-toggle="${w.active ? "0" : "1"}">${w.active ? "Pause" : "Resume"}</button>
          <button class="btn ghost icon sm danger" data-del title="Delete">${icon("trash")}</button></div></div>`).join("")
        || empty("No alerts yet", "Create one here, or ask the brain.")}</div></section>
      <form class="card" id="wf"><div class="card-head"><h2>New alert</h2></div><div class="card-body stack">
        ${field("Watch", `<select name="kind">${Object.entries(WATCH_KINDS).map(([k, l]) => `<option value="${k}">${l}</option>`).join("")}</select>`)}
        ${field("Name", `<input name="label" placeholder="Mail from the bank" maxlength="200">`)}
        ${field("What to watch for", `<input name="query" placeholder="from:bank@example.com subject:invoice">`,
          "Gmail / Outlook: search words. YouTube: @channel or name. GitHub: owner/repo. Azure DevOps: project (optional).")}
        <div class="row end"><button class="btn primary">${icon("plus", "sm")}Create alert</button></div></div></form></div></div>`;
  view.onclick = async (e) => {
    const li = e.target.closest(".li[data-id]");
    if (!li) return;
    const t = e.target.closest("[data-toggle]");
    if (t) { await busy(t, async () => { await api(`/watches/${li.dataset.id}`, { method: "PATCH", body: { active: t.dataset.toggle === "1" } }); pages.watches(); }); return; }
    const d = e.target.closest("[data-del]");
    if (d && confirm("Delete this alert?")) await busy(d, async () => { await api(`/watches/${li.dataset.id}`, { method: "DELETE" }); pages.watches(); });
  };
  $("#wf").onsubmit = (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    busy(e.target.querySelector(".btn.primary"), async () => {
      await api("/watches", { method: "POST", body: f });
      toast("Alert created — you'll hear about new matches"); pages.watches();
    });
  };
};

// -- tools you add without code changes (+ your files)
pages.tools = async () => {
  const [r, files] = await Promise.all([api("/tools/custom"), api("/files").catch(() => ({ items: [], code_enabled: false }))]);
  const KIND = { python: "Python", http: "HTTP API", mcp: "MCP server" };
  const sizeKb = (n) => `${Math.max(1, Math.round(n / 1024))} KB`;
  view.innerHTML = `<div class="page">
    ${head("Tools", "Give the brain new abilities without changing SecondMe: an HTTP API, an MCP server, or Python code. The brain can also write code itself and save it here — after you approve it.")}
    <div class="cols"><div class="stack">
      <section class="card"><div class="card-head"><h2>Your tools</h2><span class="hint">${r.items.length}</span></div>
        <div class="list">${r.items.map((t) => `<div class="li" data-id="${t.id}" style="grid-template-columns:auto minmax(0,1fr) auto">
          <div class="ico">${icon(t.kind === "mcp" ? "plug" : t.kind === "http" ? "link" : "terminal", "sm")}</div>
          <div><div class="title"><span class="mono">${esc(t.name)}</span> <span class="badge">${KIND[t.kind]}</span>
              ${t.scope === "workspace" ? `<span class="badge accent">shared</span>` : ""}${t.enabled ? "" : `<span class="badge">off</span>`}</div>
            <div class="desc">${esc(t.description || (t.kind === "mcp" ? `${(t.config.tools || []).length} tools: ${(t.config.tools || []).map((x) => x.name).join(", ")}` : ""))}</div>
            ${t.kind === "python" ? `<details class="small"><summary>code</summary><pre class="mono">${esc(t.config.code || "")}</pre></details>` : ""}</div>
          <div class="row">${t.kind === "mcp" ? `<button class="btn ghost sm" data-refresh>${icon("refresh", "sm")}</button>` : ""}
            <button class="btn ghost sm" data-enable="${t.enabled ? "0" : "1"}">${t.enabled ? "Turn off" : "Turn on"}</button>
            <button class="btn ghost icon sm danger" data-del title="Remove">${icon("trash")}</button></div></div>`).join("")
          || empty("No tools yet", "Add one on the right, or ask the brain to write and save one.")}</div></section>
      <section class="card"><div class="card-head"><h2>Your files</h2><span class="hint">${files.code_enabled ? "the brain reads and analyses these" : "running code is off on this server"}</span></div>
        <div class="list scroll">${files.items.map((f) => `<div class="li" style="grid-template-columns:auto minmax(0,1fr) auto">
          <div class="ico">${icon(f.kind === "image" ? "graph" : "note", "sm")}</div>
          <div><div class="title"><a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.name)}</a></div><div class="meta">${sizeKb(f.size)} · ${ago(f.modified)}</div></div>
          <button class="btn ghost icon sm danger" data-delfile="${esc(f.name)}" title="Delete">${icon("trash")}</button></div>`).join("")
          || empty("No files", "Attach files in the chat with the paperclip.")}</div></section></div>
      <section class="card"><div class="card-head"><h2>Add a tool</h2>
          <div class="tabs" id="tk"><button data-k="http" class="on">HTTP API</button><button data-k="mcp">MCP server</button><button data-k="python">Python</button></div></div>
        <form class="card-body stack" id="tf"></form></section></div></div>`;
  const forms = {
    http: `${field("Name", `<input name="name" required placeholder="stock_lookup" pattern="[A-Za-z][A-Za-z0-9_-]{1,40}">`)}
      ${field("What it does", `<textarea name="description" rows="2" required placeholder="Stock of a product in a store. Use when the user asks about stock."></textarea>`, "The brain decides when to call it from this text.")}
      <div class="grid g2">${field("Method", `<select name="method">${["GET", "POST", "PUT", "PATCH", "DELETE"].map((m) => `<option>${m}</option>`).join("")}</select>`)}
        ${field("Auth header", `<input name="auth_header" placeholder="Authorization / X-Api-Key">`)}</div>
      ${field("URL", `<input name="url" required placeholder="https://api.company.com/stock/{sku}">`, "{placeholders} are filled from parameters; the rest go as query (GET) or JSON body.")}
      ${field("Parameters", `<input name="params" placeholder="sku: product code, city: city name">`, "name: description, comma separated.")}
      ${field("Secret (header value)", `<input name="secret" type="password" autocomplete="off" placeholder="Bearer … / API key — stored encrypted">`)}`,
    mcp: `${field("Name", `<input name="name" required placeholder="files_server" pattern="[A-Za-z][A-Za-z0-9_-]{1,40}">`)}
      ${field("Connect via", `<select name="transport"><option value="http">URL (remote MCP server)</option>${session.status?.deployment === "server" ? "" : `<option value="stdio">Command (local program)</option>`}</select>`)}
      ${field("URL or command", `<input name="target" required placeholder="https://mcp.example.com/mcp   or   npx -y @modelcontextprotocol/server-filesystem C:/docs">`)}
      ${field("Bearer token (optional)", `<input name="secret" type="password" autocomplete="off">`)}
      <p class="muted small">All of the server's tools become the brain's tools (named <code>name__tool</code>).</p>`,
    python: `${field("Name", `<input name="name" required placeholder="sales_summary" pattern="[A-Za-z][A-Za-z0-9_-]{1,40}">`)}
      ${field("What it does", `<textarea name="description" rows="2" required></textarea>`)}
      ${field("Code", `<textarea name="code" rows="9" class="mono" required spellcheck="false">def run(file: str):\n    import pandas as pd\n    df = pd.read_excel(file)\n    return {"rows": len(df), "columns": list(df.columns)}\n</textarea>`, "Define run(...). It runs in your file folder; return JSON-friendly data.")}
      ${field("Parameters (JSON Schema)", `<input name="parameters" class="mono" value='{"type":"object","properties":{"file":{"type":"string"}},"required":["file"]}'>`)}`,
  };
  let kind = "http";
  const drawForm = () => { $("#tf").innerHTML = forms[kind] + (session.workspace.role === "owner" ? field("Who can use it", `<select name="scope"><option value="personal">Only me</option><option value="workspace">Everyone in this workspace</option></select>`) : "")
    + `<div class="row end"><button class="btn primary">${icon("plus", "sm")}Add tool</button></div>`; };
  drawForm();
  $("#tk").onclick = (e) => { const b = e.target.closest("[data-k]"); if (!b) return; kind = b.dataset.k; $$("#tk button").forEach((x) => x.classList.toggle("on", x === b)); drawForm(); };
  $("#tf").onsubmit = (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    let body;
    if (kind === "http") {
      const params = (f.params || "").split(",").map((x) => x.trim()).filter(Boolean).map((x) => { const [n, ...d] = x.split(":"); return { name: n.trim(), description: d.join(":").trim(), required: true }; });
      body = { kind, name: f.name, description: f.description, scope: f.scope || "personal", secret: f.secret || "",
        config: { method: f.method, url: f.url, auth_header: f.auth_header, params } };
    } else if (kind === "mcp") {
      const parts = (f.target || "").trim().split(/\s+/);
      body = { kind, name: f.name, scope: f.scope || "personal", secret: f.secret || "",
        config: f.transport === "stdio" ? { transport: "stdio", command: parts[0], args: parts.slice(1) } : { transport: "http", url: f.target.trim() } };
    } else {
      body = { kind, name: f.name, description: f.description, scope: f.scope || "personal", config: { code: f.code, parameters: f.parameters } };
    }
    busy(e.target.querySelector(".btn.primary"), async () => { await api("/tools/custom", { method: "POST", body }); toast("Tool added — the brain can use it now"); pages.tools(); });
  };
  view.onclick = async (e) => {
    const df = e.target.closest("[data-delfile]");
    if (df && confirm(`Delete ${df.dataset.delfile}?`)) { await busy(df, async () => { await api(`/files/${encodeURIComponent(df.dataset.delfile)}`, { method: "DELETE" }); pages.tools(); }); return; }
    const li = e.target.closest(".li[data-id]");
    if (!li) return;
    const id = li.dataset.id;
    const en = e.target.closest("[data-enable]");
    if (en) { await busy(en, async () => { await api(`/tools/custom/${id}`, { method: "PATCH", body: { enabled: en.dataset.enable === "1" } }); pages.tools(); }); return; }
    const rf = e.target.closest("[data-refresh]");
    if (rf) { await busy(rf, async () => { await api(`/tools/custom/${id}/refresh`, { method: "POST" }); toast("Tool list refreshed"); pages.tools(); }); return; }
    const d = e.target.closest("[data-del]");
    if (d && confirm("Remove this tool?")) await busy(d, async () => { await api(`/tools/custom/${id}`, { method: "DELETE" }); pages.tools(); });
  };
};

// ================================================================ router
const current = { route: "home" };
async function route() {
  const [path, query] = (location.hash.slice(2) || "home").split("?");
  const name = pages[path] ? path : "home";
  current.route = name;
  view.onclick = null;
  $$(".nav a").forEach((a) => a.classList.toggle("active", a.dataset.route === name));
  try { await pages[name](new URLSearchParams(query || "")); }
  catch (err) { view.innerHTML = `<div class="page">${empty("Something went wrong", esc(err.message))}</div>`; }
  view.focus({ preventScroll: true });
}
window.addEventListener("hashchange", route);
async function boot() {
  try {
    const me = await api("/auth/me");
    session.user = me.user; session.workspaces = me.workspaces; session.workspace = me.workspace;
  } catch (err) {
    if (savedWorkspace() && /member/i.test(err.message)) { saveWorkspace(""); return boot(); }  // stale workspace
    return showAuth();  // not signed in (or session expired)
  }
  $("#auth")?.remove();
  session.status = await fetch(API + "/auth/status").then((r) => r.json()).then((j) => j.data).catch(() => ({}));
  const sel = $("#ws-switch");
  sel.innerHTML = session.workspaces.map((w) => `<option value="${w.id}" ${w.id === session.workspace.id ? "selected" : ""}>${
    esc(w.name)}${w.kind === "team" ? " · team" : ""}${w.role === "viewer" ? " (view only)" : ""}</option>`).join("");
  sel.onchange = () => { saveWorkspace(sel.value); location.reload(); };
  $("#me-link").innerHTML = `${icon("users", "sm")}<span class="txt">${esc(session.user.email)}</span>`;
  route();
  refreshStatus();
  startNotifications();
  startLocation();
}

async function showAuth() {
  if ($("#auth")) return;
  const status = await fetch(API + "/auth/status").then((r) => r.json()).then((j) => j.data).catch(() => ({}));
  const firstRun = !status.has_users;
  let mode = firstRun ? "register" : "login";
  const el = document.createElement("div");
  el.id = "auth";
  document.body.appendChild(el);
  const render = () => {
    const signup = mode === "register";
    el.innerHTML = `<form class="auth-card card" id="auth-form">
      <div class="auth-logo">${TILE}</div>
      <h1>${firstRun ? "Welcome to SecondMe" : signup ? "Create your account" : "Sign in to SecondMe"}</h1>
      <p class="muted">${firstRun ? "Create the first account — it becomes the administrator." :
        status.deployment === "server" ? "Your team's shared second brain." : "Your second brain, on this computer."}</p>
      ${signup ? field("Name", `<input name="name" autocomplete="name">`) : ""}
      ${field("Email", `<input name="email" type="email" required autocomplete="email" autofocus>`)}
      ${field("Password", `<input name="password" type="password" required minlength="${signup ? 8 : 1}" autocomplete="${signup ? "new-password" : "current-password"}">`,
        signup ? "At least 8 characters." : "")}
      <button class="btn primary auth-submit" type="submit">${signup ? "Create account" : "Sign in"}</button>
      ${!firstRun && status.allow_signup ? `<button type="button" class="btn ghost" id="auth-switch">${signup ? "I have an account" : "Create an account"}</button>` : ""}
      ${!firstRun && !status.allow_signup ? `<p class="muted small">No account? Ask your SecondMe admin.</p>` : ""}
    </form>`;
    $("#auth-switch")?.addEventListener("click", () => { mode = signup ? "login" : "register"; render(); });
    $("#auth-form").onsubmit = (e) => {
      e.preventDefault();
      const f = e.target;
      busy(e.submitter, async () => {
        const body = { email: f.email.value.trim(), password: f.password.value, name: f.name?.value || "" };
        const res = await fetch(`${API}/auth/${signup ? "register" : "login"}`, { method: "POST",
          headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        const json = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(json.detail || json.message || "Failed");
        saveWorkspace("");
        location.hash = "#/home";
        location.reload();
      });
    };
  };
  render();
}

// -- account: profile, access tokens, workspace members, admin
pages.account = async () => {
  const [tokens, members] = await Promise.all([api("/auth/tokens"), api("/workspaces/current/members")]);
  const ws = session.workspaces.find((w) => w.id === session.workspace.id) || {};
  const isOwner = session.workspace.role === "owner";
  const admin = session.user.is_admin ? await api("/admin/users") : null;
  view.innerHTML = `<div class="page">
    ${head("Account", `Signed in as ${esc(session.user.email)}${session.user.is_admin ? " · administrator" : ""}.`,
      `<button class="btn" id="logout">Sign out</button>`)}
    <div class="split">
      <div class="stack">
        <section class="card"><div class="card-head"><h2>Workspace · ${esc(ws.name || "")}</h2><span class="badge solid">${esc(ws.kind || "")} · ${esc(session.workspace.role)}</span></div>
          <div class="list">${members.items.map((m) => `<div class="li" data-user="${m.user_id}" style="grid-template-columns:auto minmax(0,1fr) auto">
            <div class="ico">${icon("users", "sm")}</div><div><div class="title">${esc(m.name)}</div><div class="meta">${esc(m.email)}</div></div>
            <div class="row" style="gap:4px"><span class="badge">${esc(m.role)}</span>${isOwner && ws.kind === "team" && m.user_id !== session.user.id ?
              `<button class="btn ghost icon sm danger" data-remove="${m.user_id}" title="Remove">${icon("trash")}</button>` : ""}</div></div>`).join("")}</div>
          ${isOwner && ws.kind === "team" ? `<form class="card-body row" id="add-member" style="border-top:1px solid var(--border)">
            <input name="email" type="email" placeholder="colleague@company.com" required style="flex:1;min-width:180px">
            <select name="role" style="width:auto"><option>editor</option><option>viewer</option><option>owner</option></select>
            <button class="btn primary" type="submit">Add member</button></form>` : ""}
          ${ws.kind === "personal" ? `<p class="card-body muted small" style="border-top:1px solid var(--border)">Personal workspaces are private. Create a team workspace to share knowledge, memory, skills and agents.</p>` : ""}
          <form class="card-body row" id="new-ws" style="border-top:1px solid var(--border)">
            <input name="name" placeholder="New team workspace name" required style="flex:1;min-width:180px"><button class="btn" type="submit">${icon("plus")}Create team workspace</button></form>
        </section>
        ${admin ? `<section class="card"><div class="card-head"><h2>Users</h2><span class="hint">Administrator</span></div>
          <div class="list">${admin.items.map((u) => `<div class="li" style="grid-template-columns:auto minmax(0,1fr) auto">
            <div class="ico">${icon("users", "sm")}</div><div><div class="title">${esc(u.name)} ${u.is_admin ? `<span class="badge accent">admin</span>` : ""}${u.is_active ? "" : `<span class="badge">disabled</span>`}</div>
              <div class="meta">${esc(u.email)}${u.last_login_at ? ` · last sign-in ${ago(u.last_login_at)}` : ""}</div></div>
            <div>${u.id !== session.user.id ? `<button class="btn sm" data-toggle="${u.id}" data-active="${u.is_active}">${u.is_active ? "Disable" : "Enable"}</button>` : ""}</div></div>`).join("")}</div>
          <form class="card-body stack" id="new-user" style="border-top:1px solid var(--border)">
            <div class="grid g3">${field("Email", `<input name="email" type="email" required>`)}${field("Name", `<input name="name">`)}${field("Temporary password", `<input name="password" type="text" minlength="8" required>`)}</div>
            <div class="row end"><label class="chk"><input type="checkbox" name="is_admin">Administrator</label><button class="btn primary" type="submit">Create user</button></div></form>
        </section>` : ""}
      </div>
      <div class="stack">
        <section class="card"><div class="card-head"><h2>Access tokens</h2><span class="hint">For Claude Code, VS Code and the runner</span></div>
          <div class="card-body stack">
            <p class="muted small">On another computer: <code>secondme-client login --server ${esc(location.origin)} --token &lt;token&gt;</code></p>
            <form class="row" id="new-token"><input name="name" placeholder="e.g. work laptop" required style="flex:1"><button class="btn primary" type="submit">Create token</button></form>
            <div id="token-once"></div></div>
          <div class="list">${tokens.items.map((t) => `<div class="li" style="grid-template-columns:auto minmax(0,1fr) auto">
            <div class="ico">${icon("terminal", "sm")}</div><div><div class="title">${esc(t.name)}</div>
            <div class="meta"><code>${esc(t.prefix)}…</code> · created ${ago(t.created_at)}${t.last_used_at ? ` · used ${ago(t.last_used_at)}` : " · never used"}</div></div>
            <button class="btn ghost sm danger" data-revoke="${t.id}">Revoke</button></div>`).join("") || empty("No tokens yet")}</div></section>
        <form class="card" id="pw"><div class="card-head"><h2>Change password</h2></div><div class="card-body stack">
          ${field("Current password", `<input name="current" type="password" required autocomplete="current-password">`)}
          ${field("New password", `<input name="new" type="password" minlength="8" required autocomplete="new-password">`)}
          <div class="row end"><button class="btn" type="submit">Change password</button></div></div></form>
      </div>
    </div></div>`;
  const reload = () => pages.account();
  $("#logout").onclick = async () => { await fetch(API + "/auth/logout", { method: "POST" }); saveWorkspace(""); location.reload(); };
  $("#new-token").onsubmit = (e) => { e.preventDefault(); busy(e.submitter, async () => {
    const t = await api("/auth/tokens", { method: "POST", body: { name: e.target.name.value } });
    await reload();
    $("#token-once").innerHTML = `<div class="codebox"><pre>${esc(t.token)}</pre><button class="btn icon sm" data-copy="${esc(t.token)}" title="Copy">${icon("copy")}</button></div>
      <p class="small" style="color:var(--warn)">Copy it now — it won't be shown again.</p>`;
  }); };
  $("#new-ws").onsubmit = (e) => { e.preventDefault(); busy(e.submitter, async () => {
    const w = await api("/workspaces", { method: "POST", body: { name: e.target.name.value } });
    saveWorkspace(w.id); location.reload();
  }); };
  $("#add-member")?.addEventListener("submit", (e) => { e.preventDefault(); busy(e.submitter, async () => {
    await api("/workspaces/current/members", { method: "POST", body: { email: e.target.email.value, role: e.target.role.value } });
    toast("Member added"); reload();
  }); });
  $("#new-user")?.addEventListener("submit", (e) => { e.preventDefault(); busy(e.submitter, async () => {
    const f = e.target;
    await api("/admin/users", { method: "POST", body: { email: f.email.value, name: f.name.value, password: f.password.value, is_admin: f.is_admin.checked } });
    toast("User created — share the temporary password with them"); reload();
  }); });
  $("#pw").onsubmit = (e) => { e.preventDefault(); busy(e.submitter, async () => {
    await api("/auth/password", { method: "POST", body: { current: e.target.current.value, new: e.target.new.value } });
    toast("Password changed"); e.target.reset();
  }); };
  view.onclick = async (e) => {
    const copy = e.target.closest("[data-copy]");
    if (copy) { await navigator.clipboard.writeText(copy.dataset.copy).catch(() => {}); toast("Copied"); return; }
    const revoke = e.target.closest("[data-revoke]");
    if (revoke && confirm("Revoke this token? Tools using it stop working.")) await busy(revoke, async () => { await api(`/auth/tokens/${revoke.dataset.revoke}`, { method: "DELETE" }); reload(); });
    const remove = e.target.closest("[data-remove]");
    if (remove && confirm("Remove this member?")) await busy(remove, async () => { await api(`/workspaces/current/members/${remove.dataset.remove}`, { method: "DELETE" }); reload(); });
    const toggle = e.target.closest("[data-toggle]");
    if (toggle) await busy(toggle, async () => { await api(`/admin/users/${toggle.dataset.toggle}`, { method: "PATCH", body: { is_active: toggle.dataset.active !== "true" } }); reload(); });
  };
};

boot();
