// The chat panel (webview). It only shows things; extension.js talks to SecondMe and runs the tools.

const vscode = acquireVsCodeApi();
const log = document.getElementById("log");
const form = document.getElementById("ask");
const input = document.getElementById("input");
const sendButton = document.getElementById("send");
const stopButton = document.getElementById("stop");

let bot = null; // the assistant message being written: { steps, text, raw }
let frame = 0;

function esc(text) {
  return String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

// Small markdown: ``` code blocks, headings, lists, `code`, **bold**. Everything is escaped first.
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
  const flushText = () => { if (text.length) html += `<p>${text.map(inline).join("<br>")}</p>`; text = []; };
  const flushList = () => { if (list.length) html += `<ul>${list.map((l) => `<li>${inline(l)}</li>`).join("")}</ul>`; list = []; };
  for (const line of block.split("\n")) {
    const heading = line.match(/^#{1,4}\s+(.*)$/);
    const item = line.match(/^\s*(?:[-*]|\d+[.)])\s+(.*)$/);
    if (heading) { flushText(); flushList(); html += `<h4>${inline(heading[1])}</h4>`; }
    else if (item) { flushText(); list.push(item[1]); }
    else if (line.trim()) { flushList(); text.push(line); }
  }
  flushText();
  flushList();
  return html;
}

function inline(text) {
  return esc(text).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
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
  add("notice", "Ask SecondMe to change, explain or test the code in this folder. It shows every file change as a diff "
    + "and asks before running commands. It also uses your SecondMe memory and saved knowledge.");
}

function approvalCard(message) {
  const yes = message.kind === "command" ? "Run" : "Accept";
  const no = message.kind === "command" ? "Don't run" : "Reject";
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

window.addEventListener("message", ({ data: message }) => {
  if (message.type === "user") {
    add("msg user", esc(message.text));
    bot = null;
  } else if (message.type === "token") {
    currentBot().raw += message.text;
    if (!frame) frame = requestAnimationFrame(drawText);
  } else if (message.type === "turn") {
    if (bot) { bot.raw = ""; drawText(); } // a new model turn after tools: its text replaces the previous one
  } else if (message.type === "answer") {
    currentBot().raw = message.text;
    drawText();
    bot = null;
  } else if (message.type === "step") {
    const steps = currentBot().steps;
    let step = steps.querySelector(`.step[data-id="${CSS.escape(message.id)}"]`);
    if (!step) {
      step = document.createElement("div");
      step.dataset.id = message.id;
      steps.appendChild(step);
    }
    step.className = `step ${message.state}`;
    step.innerHTML = `<span class="dot"></span>${esc(message.label)}${message.detail ? `<div class="detail">${esc(message.detail)}</div>` : ""}`;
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
    sendButton.disabled = message.running;
  } else if (message.type === "clear") {
    log.innerHTML = "";
    bot = null;
    welcome();
  } else if (message.type === "prefill") {
    input.value = message.text;
    input.focus();
  }
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text || sendButton.disabled) return;
  vscode.postMessage({ type: "send", text });
  input.value = "";
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

stopButton.addEventListener("click", () => vscode.postMessage({ type: "stop" }));

welcome();
vscode.postMessage({ type: "ready" });
