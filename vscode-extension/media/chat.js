// The chat panel (webview). It only shows things; extension.js talks to SecondMe and runs the tools.

const vscode = acquireVsCodeApi();
const log = document.getElementById("log");
const form = document.getElementById("ask");
const input = document.getElementById("input");
const sendButton = document.getElementById("send");
const stopButton = document.getElementById("stop");
const modeButton = document.getElementById("modeButton");
const effortButton = document.getElementById("effortButton");
const menu = document.getElementById("menu");
const fileInput = document.getElementById("file");
const thumbs = document.getElementById("thumbs");
const tokens = document.getElementById("tokens");

const ICONS = {
  ask: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6v.6M12 17h.01"/></svg>',
  acceptEdits: '<svg viewBox="0 0 24 24"><path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/></svg>',
  auto: '<svg viewBox="0 0 24 24"><path d="M13 3L5 14h6l-1 7 8-11h-6l1-7z"/></svg>',
  plan: '<svg viewBox="0 0 24 24"><path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/></svg>',
};
const MODE_INFO = {
  ask: ["Ask before edits", "You accept every change and command"],
  acceptEdits: ["Auto-accept edits", "Changes apply directly, commands still ask"],
  auto: ["Auto", "No questions"],
  plan: ["Plan first", "Only reads, then proposes a plan"],
};
const EFFORT_INFO = {
  "": ["Default", "The model's own setting"], off: ["Off", "Answer without thinking"], low: ["Low", "Quick"],
  medium: ["Medium", "Balanced"], high: ["High", "Thinks harder"], xhigh: ["XHigh", "Thinks a lot"], max: ["Max", "Deepest, slowest"],
};
const MODES = Object.keys(MODE_INFO);
let mode = "ask";
let effort = "";
const IMAGE_TYPES = ["image/png", "image/jpeg", "image/gif", "image/webp"];
let bot = null; // the assistant message being written: { steps, text, raw }
let running = false;
let frame = 0;
let images = []; // pictures waiting to be sent: { media_type, data (base64), url }

function esc(text) {
  return String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

// Small markdown: ``` code blocks, headings, lists, tables, ---, `code`, **bold**, *italic*. Everything is escaped first.
function md(text) {
  return text.split("```").map((part, i) => {
    if (i % 2) {
      const newline = part.indexOf("\n");
      return `<pre><code>${esc((newline >= 0 ? part.slice(newline + 1) : part).replace(/\n$/, ""))}</code></pre>`;
    }
    return part.split(/\n{2,}/).map(paragraph).join("");
  }).join("");
}

function paragraph(block) {
  let html = "";
  let text = [];
  let list = [];
  let ordered = false;
  let table = [];
  const flushText = () => { if (text.length) html += `<p>${text.map(inline).join("<br>")}</p>`; text = []; };
  const flushList = () => {
    const tag = ordered ? "ol" : "ul";
    if (list.length) html += `<${tag}>${list.map((l) => `<li>${inline(l)}</li>`).join("")}</${tag}>`;
    list = [];
  };
  const flushTable = () => {
    if (table.length >= 2 && /^[\s|:-]+$/.test(table[1]) && table[1].includes("-")) html += tableHtml(table);
    else text.push(...table); // not a real table: keep the lines as text
    table = [];
  };
  for (const line of block.split("\n")) {
    const heading = line.match(/^#{1,6}\s+(.*)$/);
    const bullet = line.match(/^\s*[-*+]\s+(.*)$/);
    const number = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (/^\s*\|.*\|\s*$/.test(line)) { flushText(); flushList(); table.push(line); continue; }
    flushTable();
    if (heading) { flushText(); flushList(); html += `<h4>${inline(heading[1])}</h4>`; }
    else if (/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(line)) { flushText(); flushList(); html += "<hr>"; }
    else if (bullet || number) {
      flushText();
      if (list.length && ordered !== Boolean(number)) flushList();
      ordered = Boolean(number);
      list.push((bullet || number)[1]);
    } else if (line.trim()) { flushList(); text.push(line); }
  }
  flushTable();
  flushText();
  flushList();
  return html;
}

function tableHtml(rows) {
  const cells = (row) => row.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
  const head = cells(rows[0]).map((c) => `<th>${inline(c)}</th>`).join("");
  const body = rows.slice(2).map((r) => `<tr>${cells(r).map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("");
  return `<div class="table"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}

// `code` stays as it is; bold and italic only outside of it.
function inline(text) {
  return esc(text).split(/(`[^`]+`)/).map((part, i) => (i % 2 ? `<code>${part.slice(1, -1)}</code>` : emphasis(part))).join("");
}

function emphasis(text) {
  return text
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*\w])\*(?!\s)([^*]+?)\*(?!\w)/g, "$1<em>$2</em>")
    .replace(/(^|[^\w])_(?!\s)([^_]+?)_(?!\w)/g, "$1<em>$2</em>");
}

function add(className, html) {
  const el = document.createElement("div");
  el.className = className;
  el.innerHTML = html;
  log.appendChild(el);
  scrollDown();
  return el;
}

function scrollDown() {
  log.scrollTop = log.scrollHeight;
}

function currentBot() {
  if (!bot) {
    const el = add("msg bot", `<div class="steps"></div><div class="text"></div>`);
    bot = { steps: el.querySelector(".steps"), text: el.querySelector(".text"), raw: "" };
  }
  return bot;
}

function drawText() {
  frame = 0;
  if (bot) {
    bot.text.innerHTML = md(bot.raw);
    scrollDown();
  }
}

function welcome() {
  add("notice", "Ask SecondMe to change, explain or test the code in this folder. Pick how much it may do on its own "
    + "(Shift+Tab), paste screenshots, type /compact when the chat gets long. It uses your SecondMe memory, saved "
    + "knowledge and the web.");
}

function approvalCard(message) {
  const [yes, no] = { command: ["Run", "Don't run"], delete: ["Delete", "Keep"], rename: ["Rename", "Don't rename"], image: ["Save", "Discard"] }[message.kind]
    || ["Accept", "Reject"];
  const card = document.createElement("div");
  card.className = "approval";
  card.dataset.id = message.id;
  card.innerHTML = `<div class="title">${esc(message.title)}</div>
    <pre>${esc(message.detail)}</pre>
    ${message.kind === "edit" ? `<div class="muted">The diff is open in the editor.</div>` : ""}
    <input class="note" placeholder="Optional: tell SecondMe what to do instead">
    <div class="buttons"><button data-ok="1">${yes}</button><button data-ok="0" class="secondary">${no}</button></div>`;
  card.querySelectorAll("button").forEach((button) => {
    button.onclick = () => vscode.postMessage({
      type: "decide", id: message.id, ok: button.dataset.ok === "1", note: card.querySelector(".note").value,
    });
  });
  currentBot().steps.appendChild(card);
  scrollDown();
}

// ---- what SecondMe did, shown in the chat: changes as diffs, commands with their input and output ----

function diffCard(message) {
  const lines = message.lines.map(([kind, line]) => `<div class="dl ${kind === "+" ? "add" : kind === "-" ? "del" : ""}"><span class="sign">${kind === " " ? "" : kind}</span>${esc(line) || " "}</div>`).join("");
  const card = document.createElement("details");
  card.className = "card diff";
  card.open = message.lines.length <= 40;
  card.innerHTML = `<summary><span class="kind">${esc(message.kind || (message.isNew ? "Created" : "Edited"))}</span><span class="path">${esc(message.path)}</span><span class="dim">${esc(message.stat)}</span></summary><div class="code">${lines}</div>`;
  currentBot().steps.appendChild(card);
  scrollDown();
}

function imageCard(message) {
  const card = document.createElement("div");
  card.className = "card picture";
  card.innerHTML = `<img src="data:${esc(message.media_type || "image/png")};base64,${esc(message.data)}" alt=""><div class="dim">${esc(message.path)}</div>`;
  currentBot().steps.appendChild(card);
  card.querySelector("img").onload = scrollDown;
}

function commandCard(message) {
  const card = document.createElement("div");
  card.className = "card command";
  card.innerHTML = `<div class="io"><span class="tag">IN</span><code>${esc(message.command)}</code></div>
    <div class="io"><span class="tag">OUT</span><pre>${esc(message.output || "(no output)")}</pre></div>
    <div class="exit ${message.code === 0 ? "" : "bad"}">exit ${esc(message.code)}</div>`;
  currentBot().steps.appendChild(card);
  scrollDown();
}

function jobCard(message) {
  let card = log.querySelector(`.card.job[data-id="${CSS.escape(message.id)}"]`);
  if (!card) {
    card = document.createElement("div");
    card.className = "card command job";
    card.dataset.id = message.id;
    currentBot().steps.appendChild(card);
  }
  const state = message.state === "running" ? `<span class="spin"></span>Running in the background`
    : `<span class="exit ${message.code === 0 ? "" : "bad"}">exit ${esc(message.code)}</span>`;
  card.innerHTML = `<div class="io"><span class="tag">IN</span><code>${esc(message.command)}</code></div>
    <div class="io"><span class="tag">OUT</span><pre>${esc(message.output || "…")}</pre></div>
    <div class="jobbar">${state}${message.state === "running" ? `<button type="button" class="secondary" data-stop>Stop</button>` : ""}</div>`;
  const stop = card.querySelector("[data-stop]");
  if (stop) stop.onclick = () => vscode.postMessage({ type: "stopJob", id: message.id });
  const out = card.querySelector("pre");
  out.scrollTop = out.scrollHeight;
  scrollDown();
}

// ---- images: paste, drop or the + button ----

function addImages(files) {
  for (const file of files) {
    if (!IMAGE_TYPES.includes(file.type)) continue;
    if (images.length >= 5) { add("notice", "Up to 5 images per message."); break; }
    if (file.size > 5 * 1024 * 1024) { add("notice", `${esc(file.name || "Image")} is larger than 5 MB.`); continue; }
    const reader = new FileReader();
    reader.onload = () => {
      const url = String(reader.result);
      images.push({ media_type: file.type, data: url.slice(url.indexOf(",") + 1), url });
      drawThumbs();
    };
    reader.readAsDataURL(file);
  }
}

function drawThumbs() {
  thumbs.innerHTML = images.map((image, i) => `<span class="thumb"><img src="${image.url}" alt=""><button type="button" data-i="${i}" title="Remove">×</button></span>`).join("");
  thumbs.querySelectorAll("button").forEach((button) => {
    button.onclick = () => { images.splice(Number(button.dataset.i), 1); drawThumbs(); };
  });
}

document.getElementById("attach").addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => { addImages(fileInput.files); fileInput.value = ""; });
input.addEventListener("paste", (event) => {
  const files = [...(event.clipboardData?.items || [])].filter((item) => item.kind === "file").map((item) => item.getAsFile()).filter(Boolean);
  if (files.length) { event.preventDefault(); addImages(files); }
});
document.addEventListener("dragover", (event) => event.preventDefault());
document.addEventListener("drop", (event) => { event.preventDefault(); addImages(event.dataTransfer?.files || []); });

// ---- after a plan: go ahead in the mode the user picks ----

function planButtons() {
  const box = add("plan-actions", `<span class="muted">Go ahead with this plan?</span>
    <button data-mode="acceptEdits">Yes, auto-accept edits</button>
    <button data-mode="ask" class="secondary">Yes, ask before each edit</button>`);
  box.querySelectorAll("button").forEach((button) => {
    button.onclick = () => {
      box.remove();
      setMode(button.dataset.mode);
      vscode.postMessage({ type: "send", text: "Go ahead: implement the plan.", images: [], mode: button.dataset.mode });
    };
  });
}

// ---- mode and reasoning pickers: small menus above the input, like Claude Code ----

function drawPickers() {
  document.getElementById("modeIcon").innerHTML = ICONS[mode];
  document.getElementById("modeLabel").textContent = MODE_INFO[mode][0];
  modeButton.classList.toggle("on", mode !== "ask");
  document.getElementById("effortLabel").textContent = EFFORT_INFO[effort][0];
}

function setMode(value) {
  mode = value;
  drawPickers();
  vscode.postMessage({ type: "mode", mode });
}

function setEffort(value) {
  effort = value;
  drawPickers();
  vscode.postMessage({ type: "effort", effort });
}

function openMenu(button, items, current, pick) {
  if (!menu.hidden && menu.dataset.for === button.id) { closeMenu(); return; }
  menu.dataset.for = button.id;
  menu.innerHTML = Object.entries(items).map(([value, [label, desc]]) => `<div class="item${value === current ? " current" : ""}" data-value="${esc(value)}">
      ${ICONS[value] ? `<span class="ico">${ICONS[value]}</span>` : ""}<span class="label">${esc(label)}</span><span class="desc">${esc(desc)}</span>
      <span class="check">${value === current ? "✓" : ""}</span></div>`).join("");
  menu.hidden = false;
  menu.style.left = `${Math.max(12, Math.min(button.offsetLeft, form.clientWidth - menu.offsetWidth - 12))}px`; // stay inside the panel
  menu.querySelectorAll(".item").forEach((row) => {
    row.onclick = () => { closeMenu(); pick(row.dataset.value); input.focus(); };
  });
}

function closeMenu() {
  menu.hidden = true;
  menu.dataset.for = "";
}

modeButton.addEventListener("click", () => openMenu(modeButton, MODE_INFO, mode, setMode));
effortButton.addEventListener("click", () => openMenu(effortButton, EFFORT_INFO, effort, setEffort));
document.addEventListener("mousedown", (event) => {
  if (!menu.hidden && !menu.contains(event.target) && !event.target.closest(".pill")) closeMenu();
});
document.addEventListener("keydown", (event) => { if (event.key === "Escape") closeMenu(); });

window.addEventListener("message", ({ data: message }) => {
  if (message.type === "user") {
    const pictures = (message.images || []).map((i) => `<img src="data:${esc(i.media_type)};base64,${esc(i.data)}" alt="">`).join("");
    const el = add("msg user", esc(message.text) + (pictures ? `<div class="pictures">${pictures}</div>` : "")
      + (message.queued ? `<div class="queued dim">Queued: added to the running task at its next step</div>` : ""));
    if (message.id) el.dataset.id = message.id;
    if (!message.queued) bot = null; // a queued message belongs to the answer that is being written
  } else if (message.type === "joined") {
    const el = log.querySelector(`.msg.user[data-id="${CSS.escape(message.id)}"] .queued`);
    if (el) el.textContent = "✓ Added to the running task";
  } else if (message.type === "diff") {
    diffCard(message);
  } else if (message.type === "command") {
    commandCard(message);
  } else if (message.type === "image") {
    imageCard(message);
  } else if (message.type === "job") {
    jobCard(message);
  } else if (message.type === "token") {
    currentBot().raw += message.text;
    if (!frame) frame = requestAnimationFrame(drawText);
  } else if (message.type === "turn") {
    if (bot) { bot.raw = ""; drawText(); } // a new model turn after tools: its text replaces the previous one
  } else if (message.type === "answer") {
    currentBot().raw = message.text;
    drawText();
    bot = null;
    if (message.tokens) tokens.textContent = `≈${Math.round(message.tokens / 1000)}k context`;
    if (message.plan) planButtons();
  } else if (message.type === "tokens") {
    tokens.textContent = `≈${Math.round(message.tokens / 1000)}k context`;
  } else if (message.type === "settings") {
    mode = MODE_INFO[message.mode] ? message.mode : "ask";
    effort = EFFORT_INFO[message.effort] ? message.effort : "";
    drawPickers();
  } else if (message.type === "step") {
    const steps = currentBot().steps;
    let step = steps.querySelector(`.step[data-id="${CSS.escape(message.id)}"]`);
    if (!step) {
      step = document.createElement("div");
      step.dataset.id = message.id;
      steps.appendChild(step);
    }
    if (message.label) step.dataset.label = message.label; // a finished step keeps its label
    step.className = `step ${message.state}`;
    step.innerHTML = `<span class="dot"></span>${esc(step.dataset.label || "")}${message.detail ? `<div class="detail">${esc(message.detail)}</div>` : ""}`;
    scrollDown();
  } else if (message.type === "approval") {
    approvalCard(message);
  } else if (message.type === "decided") {
    const card = log.querySelector(`.approval[data-id="${CSS.escape(message.id)}"]`);
    if (card) {
      card.classList.add("done");
      card.querySelector(".buttons").innerHTML = `<span class="muted">${message.ok ? "Accepted" : "Rejected"}</span>`;
      card.querySelector(".note").disabled = true;
    }
  } else if (message.type === "error") {
    add("msg error", esc(message.text));
    bot = null;
  } else if (message.type === "notice") {
    add("notice", esc(message.text));
  } else if (message.type === "status") {
    stopButton.hidden = !message.running;
    running = message.running; // sending stays possible: a message sent meanwhile joins the task
  } else if (message.type === "clear") {
    log.innerHTML = "";
    bot = null;
    tokens.textContent = "";
    welcome();
  } else if (message.type === "prefill") {
    input.value = message.text;
    input.focus();
  }
});

// ---- "/" command popup ----
// send: sent to extension.js as text. mode: switches the mode here, nothing is sent.

const slash = document.getElementById("slash");
const COMMANDS = [
  { name: "/compact", desc: "Summarize the chat so far to free context", send: true },
  { name: "/clear", desc: "Start a new chat", send: true },
  { name: "/history", desc: "Open a past chat", send: true },
  { name: "/plan", desc: "Mode: plan first", mode: "plan" },
  { name: "/ask", desc: "Mode: ask before edits", mode: "ask" },
  { name: "/accept-edits", desc: "Mode: auto-accept edits", mode: "acceptEdits" },
  { name: "/auto", desc: "Mode: auto (no questions)", mode: "auto" },
];
let matches = [];
let active = 0;

function updateSlash() {
  const text = input.value;
  // only while the whole input is one word that starts with "/"
  matches = /^\/\S*$/.test(text) ? COMMANDS.filter((c) => c.name.startsWith(text.toLowerCase())) : [];
  active = Math.min(active, Math.max(matches.length - 1, 0));
  slash.hidden = !matches.length;
  slash.innerHTML = matches.map((c, i) => `<div class="cmd${i === active ? " active" : ""}" data-i="${i}"><span class="name">${esc(c.name)}</span><span class="desc">${esc(c.desc)}</span></div>`).join("");
  slash.querySelectorAll(".cmd").forEach((row) => {
    row.onmousedown = (event) => { event.preventDefault(); runCommand(matches[Number(row.dataset.i)]); };
  });
}

function hideSlash() {
  matches = [];
  slash.hidden = true;
}

function runCommand(command) {
  hideSlash();
  input.value = "";
  if (command.mode) {
    setMode(command.mode);
    add("notice", esc(`Mode: ${MODE_INFO[mode][0]}`));
  } else if (command.send) {
    vscode.postMessage({ type: "send", text: command.name, images: [] });
  }
  input.focus();
}

input.addEventListener("input", () => { active = 0; updateSlash(); });
input.addEventListener("blur", hideSlash);
document.getElementById("slashButton").addEventListener("click", () => {
  input.value = "/";
  input.focus();
  active = 0;
  updateSlash();
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = input.value.trim();
  const command = COMMANDS.find((c) => c.name === text.toLowerCase());
  if (command) { runCommand(command); return; }
  if (!text) return;
  vscode.postMessage({ type: "send", text, images: images.map(({ media_type, data }) => ({ media_type, data })) });
  input.value = "";
  images = [];
  drawThumbs();
});

input.addEventListener("keydown", (event) => {
  if (matches.length) { // the "/" popup is open: arrows pick, Enter/Tab run, Escape closes
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      active = (active + (event.key === "ArrowDown" ? 1 : matches.length - 1)) % matches.length;
      updateSlash();
      return;
    }
    if ((event.key === "Enter" && !event.shiftKey) || (event.key === "Tab" && !event.shiftKey)) {
      event.preventDefault();
      runCommand(matches[active]);
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      hideSlash();
      return;
    }
  }
  if (event.key === "Tab" && event.shiftKey) { // like Claude Code: Shift+Tab switches the mode
    event.preventDefault();
    setMode(MODES[(MODES.indexOf(mode) + 1) % MODES.length]);
    return;
  }
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

stopButton.addEventListener("click", () => vscode.postMessage({ type: "stop" }));

welcome();
drawPickers();
vscode.postMessage({ type: "ready" });
