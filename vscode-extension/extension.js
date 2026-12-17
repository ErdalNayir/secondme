// SecondMe Code - the VS Code extension.
//
// The coding agent runs in SecondMe (POST /api/v1/code/chat, server-sent events). When it wants to
// read, search, edit or run something, the server sends an "editor_tool" event; this extension does
// it here in the editor (asking the user first for file changes and commands) and posts the result
// to /api/v1/code/tool-results/{id}. So the code never has to be on the SecondMe server.

const vscode = require("vscode");
const cp = require("child_process");
const crypto = require("crypto");
const fs = require("fs");
const os = require("os");
const path = require("path");

const SKIP = "**/{.git,node_modules,.venv,venv,__pycache__,dist,build,target,out,.idea,.gradle}/**";
const MAX_RESULT = 30000; // characters of one tool result sent back to the model

function activate(context) {
  const proposals = new Proposals();
  const output = vscode.window.createOutputChannel("SecondMe");
  const chat = new ChatView(context, proposals, output);
  context.subscriptions.push(
    output,
    vscode.window.registerWebviewViewProvider("secondme.chat", chat, { webviewOptions: { retainContextWhenHidden: true } }),
    vscode.workspace.registerTextDocumentContentProvider("secondme-proposed", proposals),
    vscode.commands.registerCommand("secondme.openChat", () => vscode.commands.executeCommand("secondme.chat.focus")), // editor title bar button
    vscode.commands.registerCommand("secondme.newChat", () => chat.newChat()),
    vscode.commands.registerCommand("secondme.history", () => chat.showHistory()),
    // Close (X) button in the chat title bar: hides whichever side bar / panel the chat sits in.
    vscode.commands.registerCommand("secondme.closeChatSidebar", () => vscode.commands.executeCommand("workbench.action.closeSidebar")),
    vscode.commands.registerCommand("secondme.closeChatAuxiliaryBar", () => vscode.commands.executeCommand("workbench.action.closeAuxiliaryBar")),
    vscode.commands.registerCommand("secondme.closeChatPanel", () => vscode.commands.executeCommand("workbench.action.closePanel")),
    vscode.commands.registerCommand("secondme.setToken", () => setToken(context)),
    vscode.commands.registerCommand("secondme.askAboutSelection", () => chat.askAboutSelection()),
  );
}

function deactivate() {}

// ---------------------------------------------------------------------------
// Connection: settings -> env -> ~/.secondme/client.json (written by `secondme-client login`)
// ---------------------------------------------------------------------------

function clientFile() {
  const home = process.env.SECONDME_HOME || path.join(os.homedir(), ".secondme");
  try {
    return JSON.parse(fs.readFileSync(path.join(home, "client.json"), "utf8"));
  } catch {
    return {};
  }
}

async function connection(context) {
  const settings = vscode.workspace.getConfiguration("secondme");
  const file = clientFile();
  const server = (settings.get("server") || process.env.SECONDME_SERVER || file.server || "http://127.0.0.1:8765").replace(/\/+$/, "");
  const token = (await context.secrets.get("secondme.token")) || process.env.SECONDME_TOKEN || file.token || "";
  const workspace = settings.get("workspace") || process.env.SECONDME_WORKSPACE || file.workspace || "";
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (workspace) headers["X-Workspace"] = workspace;
  return { server, api: `${server}/api/v1`, headers, hasToken: Boolean(token) };
}

async function setToken(context) {
  const token = await vscode.window.showInputBox({
    prompt: "SecondMe access token (create one in SecondMe > Account > Access tokens)",
    password: true,
    ignoreFocusOut: true,
  });
  if (token === undefined) return;
  if (token.trim()) await context.secrets.store("secondme.token", token.trim());
  else await context.secrets.delete("secondme.token");
  vscode.window.showInformationMessage(token.trim() ? "SecondMe token saved." : "SecondMe token removed.");
}

async function problem(response, conn) {
  if (response.status === 401) {
    return "SecondMe needs an access token: create one in SecondMe > Account > Access tokens, then run “SecondMe: Set Access Token”.";
  }
  try {
    const body = await response.json();
    return body.message || body.detail || `SecondMe answered ${response.status}`;
  } catch {
    return `SecondMe at ${conn.server} answered ${response.status}`;
  }
}

// Server-sent events: "data: {json}" blocks separated by a blank line.
async function readEvents(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += decoder.decode(value, { stream: true });
    let end;
    while ((end = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      for (const line of block.split("\n")) {
        if (line.startsWith("data: ")) onEvent(JSON.parse(line.slice(6)));
      }
    }
  }
}

// ---------------------------------------------------------------------------
// The chat panel
// ---------------------------------------------------------------------------

class ChatView {
  constructor(context, proposals, output) {
    this.context = context;
    this.proposals = proposals;
    this.output = output;
    this.view = null;
    this.conversationId = null;
    this.run = null; // the running request: { controller, tools }
    this.decisions = new Map(); // approval id -> resolve
    this.seq = 0;
    this.running = {}; // server tool name -> ids of its steps still running
    this.jobs = new Map(); // background commands: id -> { command, child, output, done, code, waiters }
    this.waiting = []; // messages sent while working that the server couldn't take: sent next
    // ask: confirm edits + commands · acceptEdits: confirm commands · auto: confirm nothing · plan: look, then propose
    this.mode = context.globalState.get("secondme.mode", "ask");
    this.effort = context.globalState.get("secondme.effort", ""); // "" = the model's default reasoning
  }

  resolveWebviewView(view) {
    this.view = view;
    view.webview.options = { enableScripts: true, localResourceRoots: [vscode.Uri.joinPath(this.context.extensionUri, "media")] };
    view.webview.html = this.html(view.webview);
    view.webview.onDidReceiveMessage((message) => this.onMessage(message));
  }

  post(message) {
    if (this.view) this.view.webview.postMessage(message);
  }

  async onMessage(message) {
    if (message.type === "ready") {
      this.post({ type: "settings", mode: this.mode, effort: this.effort });
      const conn = await connection(this.context);
      if (!conn.hasToken) {
        this.post({ type: "notice", text: "No access token yet: create one in SecondMe > Account > Access tokens, then run “SecondMe: Set Access Token”." });
      }
    } else if (message.type === "send") {
      this.send(message.text, message.images || [], message.mode);
    } else if (message.type === "mode") {
      this.mode = message.mode;
      this.context.globalState.update("secondme.mode", message.mode);
    } else if (message.type === "effort") {
      this.effort = message.effort;
      this.context.globalState.update("secondme.effort", message.effort);
    } else if (message.type === "stop") {
      this.stop();
    } else if (message.type === "stopJob") {
      try { this.stopJob(message.id); } catch { /* already gone */ }
    } else if (message.type === "decide") {
      const resolve = this.decisions.get(message.id);
      if (resolve) {
        this.decisions.delete(message.id);
        resolve({ ok: message.ok, note: message.note || "" });
      }
    }
  }

  newChat() {
    this.stop();
    this.conversationId = null;
    this.post({ type: "clear" });
  }

  // ---- session history: the saved chats, opened again and continued ----

  async showHistory() {
    const conn = await connection(this.context);
    let chats;
    try {
      const response = await fetch(`${conn.api}/code/conversations`, { headers: conn.headers });
      if (!response.ok) throw new Error(await problem(response, conn));
      chats = (await response.json()).data;
    } catch (error) {
      vscode.window.showErrorMessage(`SecondMe: can't load the chat history: ${error.message === "fetch failed" ? `is SecondMe running at ${conn.server}?` : error.message}`);
      return;
    }
    const trash = { iconPath: new vscode.ThemeIcon("trash"), tooltip: "Delete this chat" };
    const pick = vscode.window.createQuickPick();
    pick.placeholder = chats.length ? "Open a past chat" : "No saved chats yet";
    pick.matchOnDescription = true;
    pick.items = chats.map((c) => ({
      label: c.title || "Chat", id: c.id, buttons: [trash],
      description: [c.project, ago(c.updated_at)].filter(Boolean).join(" · "),
      picked: c.id === this.conversationId,
    }));
    pick.onDidTriggerItemButton(async ({ item }) => {
      const response = await fetch(`${conn.api}/code/conversations/${item.id}`, { method: "DELETE", headers: conn.headers });
      if (!response.ok) return vscode.window.showErrorMessage(`SecondMe: ${await problem(response, conn)}`);
      pick.items = pick.items.filter((i) => i.id !== item.id);
      if (item.id === this.conversationId) this.newChat();
    });
    pick.onDidAccept(() => {
      const [item] = pick.selectedItems;
      pick.hide();
      if (item) this.openChat(item.id);
    });
    pick.onDidHide(() => pick.dispose());
    pick.show();
  }

  async openChat(id) {
    const conn = await connection(this.context);
    let chat;
    try {
      const response = await fetch(`${conn.api}/code/conversations/${id}`, { headers: conn.headers });
      if (!response.ok) throw new Error(await problem(response, conn));
      chat = (await response.json()).data;
    } catch (error) {
      vscode.window.showErrorMessage(`SecondMe: can't open the chat: ${error.message}`);
      return;
    }
    await vscode.commands.executeCommand("secondme.chat.focus");
    this.stop();
    this.post({ type: "clear" });
    for (const item of chat.items) {
      if (item.type === "step") {
        const args = item.arguments || {};
        const label = SERVER_LABELS[item.tool] ? `${SERVER_LABELS[item.tool]} ${args.query || args.url || ""}`.trim() : toolLabel(item.tool, args);
        this.post({ type: "step", id: `h${++this.seq}`, label, state: item.state, detail: item.detail });
      } else {
        this.post(item);
      }
    }
    this.conversationId = chat.id; // the next message continues this chat
    this.post({ type: "tokens", tokens: chat.context_tokens });
    this.post({ type: "notice", text: `Opened “${chat.title}”: write to continue it.` });
  }

  async askAboutSelection() {
    await vscode.commands.executeCommand("secondme.chat.focus");
    this.post({ type: "prefill", text: "Explain the selected code" });
  }

  stop() {
    if (!this.run) return;
    this.run.controller.abort(); // the server sees the closed stream and stops working
    for (const resolve of this.decisions.values()) resolve({ ok: false, note: "" });
    this.decisions.clear();
    this.run = null;
    this.post({ type: "status", running: false });
  }

  async send(text, images, mode) {
    if (!text.trim()) return;
    if (text.trim() === "/compact") return this.compact();
    if (text.trim() === "/clear") return this.newChat();
    if (text.trim() === "/history") return this.showHistory();
    if (this.run) return this.addToRunning(text, images || []);
    const conn = await connection(this.context);
    this.conversationId = this.conversationId || crypto.randomUUID(); // known before the first answer: new messages can join
    // mode: a one-off mode ("Yes, go ahead" after a plan) or the picked one
    const run = { controller: new AbortController(), tools: Promise.resolve(), mode: mode || this.mode };
    this.running = {};
    this.run = run;
    this.post({ type: "user", text, images });
    this.post({ type: "status", running: true });
    const folder = vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders[0];
    const body = {
      message: text, conversation_id: this.conversationId, project: folder ? folder.uri.fsPath : "", context: editorContext(),
      mode: run.mode, effort: this.effort, images,
    };
    try {
      const response = await fetch(`${conn.api}/code/chat`, {
        method: "POST", headers: conn.headers, body: JSON.stringify(body), signal: run.controller.signal,
      });
      if (!response.ok) throw new Error(await problem(response, conn));
      await readEvents(response, (event) => this.onEvent(event, run, conn));
    } catch (error) {
      if (error.name === "AbortError") this.post({ type: "notice", text: "Stopped." });
      else if (error.message === "fetch failed") this.post({ type: "error", text: `Can't reach SecondMe at ${conn.server} — is the app running?` });
      else this.post({ type: "error", text: String(error.message || error) });
    } finally {
      if (this.run === run) {
        this.run = null;
        this.post({ type: "status", running: false });
        const next = this.waiting.shift(); // a message that came too late to join: it goes now
        if (next) this.send(next.text, next.images);
      }
    }
  }

  // Sent while SecondMe works: the running task takes it in at its next step (like typing to Claude Code meanwhile).
  async addToRunning(text, images) {
    const id = `u${++this.seq}`;
    this.post({ type: "user", text, images, id, queued: true });
    if (!images.length) {
      const conn = await connection(this.context);
      try {
        const response = await fetch(`${conn.api}/code/conversations/${this.conversationId}/messages`, {
          method: "POST", headers: conn.headers, body: JSON.stringify({ message: text }),
        });
        if (response.ok) {
          (this.joining = this.joining || []).push(id);
          return;
        }
      } catch {
        // not reachable: send it after this task
      }
    }
    this.waiting.push({ text, images, id });
  }

  onEvent(event, run, conn) {
    if (this.run !== run) return;
    if (event.type === "done") {
      this.conversationId = event.data.conversation_id;
      this.post({ type: "answer", text: event.data.answer, plan: event.data.mode === "plan", tokens: event.data.context_tokens });
    } else if (event.type === "error") {
      this.post({ type: "error", text: event.message });
    } else if (event.kind === "token") {
      this.post({ type: "token", text: event.message });
    } else if (event.kind === "turn") {
      this.post({ type: "turn" });
    } else if (event.kind === "user_added") {
      const id = (this.joining || []).shift();
      if (id) this.post({ type: "joined", id });
    } else if (event.kind === "compact") {
      this.post({ type: "notice", text: "Compacting the conversation to save context…" });
    } else if (event.kind === "editor_tool") {
      if (LOOKING_TOOLS.has(event.tool)) this.runTool(event, run, conn); // reads run at once (sub-agents work in parallel)
      else run.tools = run.tools.then(() => this.runTool(event, run, conn)); // changes one at a time: one diff, one question
    } else if (event.kind === "tool_start") { // SecondMe's own tools (web search, memory) and sub-agents
      const id = `s${++this.seq}`;
      (this.running[event.tool] = this.running[event.tool] || []).push(id);
      const label = event.tool.startsWith("Sub-agent") ? `${event.tool}: ${event.message}` : `${SERVER_LABELS[event.tool] || event.tool} ${event.message || ""}`.trim();
      this.post({ type: "step", id, label, state: "run" });
    } else if (event.kind === "tool_done") {
      const id = (this.running[event.tool] || []).shift();
      if (id) this.post({ type: "step", id, state: event.ok === false ? "error" : "ok", detail: event.ok === false ? event.message : "" });
    }
  }

  async runTool(event, run, conn) {
    const args = event.arguments || {};
    const label = toolLabel(event.tool, args);
    this.post({ type: "step", id: event.id, label, state: "run" });
    let result;
    let isError = false;
    try {
      result = String(await this.tool(event.tool, args, run));
    } catch (error) {
      result = String(error.message || error);
      isError = true;
    }
    if (this.run !== run) return;
    this.post({ type: "step", id: event.id, label, state: isError ? "error" : "ok", detail: isError ? result : "" });
    try {
      await fetch(`${conn.api}/code/tool-results/${event.id}`, {
        method: "POST", headers: conn.headers, signal: run.controller.signal,
        body: JSON.stringify({ result: cut(result), is_error: isError }),
      });
    } catch {
      // stopped meanwhile
    }
  }

  async tool(name, args, run) {
    const root = projectRoot();
    if (name === "list_files") return listFiles(root, args.pattern || "**/*");
    if (name === "read_file") return readFile(root, args.path, args.start_line || 1, args.end_line || 400);
    if (name === "search") return search(root, args.text || "", args.pattern || "**/*");
    if (name === "get_diagnostics") return diagnostics(root, args.path || "");
    if (name === "edit_file") return this.editFile(root, args, run);
    if (name === "write_file") return this.writeFile(root, args, run);
    if (name === "delete_file") return this.deleteFile(root, args.path, run);
    if (name === "rename_file") return this.renameFile(root, args.path, args.new_path, run);
    if (name === "run_command") return this.runCommand(root, args.command || "", run, Boolean(args.background));
    if (name === "command_output") return this.commandOutput(args.job_id, args.wait_seconds || 0);
    if (name === "stop_command") return this.stopJob(args.job_id);
    if (name === "save_image") return this.saveImage(root, args, run);
    throw new Error(`Unknown tool ${name}`);
  }

  async editFile(root, args, run) {
    const uri = inside(root, args.path);
    if (!(await exists(uri))) throw new Error(`No such file: ${args.path} — use write_file to create it`);
    const text = await readText(uri);
    let oldText = args.old_text || "";
    let newText = args.new_text || "";
    if (!oldText) throw new Error("old_text is empty");
    let count = occurrences(text, oldText);
    if (count === 0 && text.includes("\r\n") && !oldText.includes("\r\n")) { // a Windows file: match its line endings
      oldText = oldText.replace(/\n/g, "\r\n");
      newText = newText.replace(/\r?\n/g, "\r\n");
      count = occurrences(text, oldText);
    }
    if (count !== 1) {
      throw new Error(`old_text occurs ${count} times in ${args.path}; it must occur exactly once (read the file and copy the text exactly)`);
    }
    return this.change(uri, args.path, text, text.replace(oldText, () => newText), run, false);
  }

  async writeFile(root, args, run) {
    const uri = inside(root, args.path);
    const isNew = !(await exists(uri));
    const before = isNew ? "" : await readText(uri);
    let content = args.content || "";
    if (before.includes("\r\n") && !content.includes("\r\n")) content = content.replace(/\n/g, "\r\n");
    return this.change(uri, args.path, before, content, run, isNew);
  }

  // Show the change as a diff, ask (unless edits are auto-accepted), then apply it.
  async change(uri, rel, before, after, run, isNew) {
    rel = rel.replace(/\\/g, "/");
    if (before === after) return `${rel} already has this content (nothing changed)`;
    if (run.mode === "ask") { // acceptEdits / auto: apply directly (Ctrl+Z undoes it)
      const proposed = vscode.Uri.from({ scheme: "secondme-proposed", path: `/${rel}`, query: `p${++this.seq}` });
      const empty = vscode.Uri.from({ scheme: "secondme-proposed", path: `/${rel}`, query: "empty" });
      this.proposals.texts.set(proposed.toString(), after);
      await vscode.commands.executeCommand("vscode.diff", isNew ? empty : uri, proposed, `${rel} ↔ SecondMe's change`, { preview: true });
      const decision = await this.ask(isNew ? `Create ${rel}?` : `Apply the change to ${rel}?`, diffStat(before, after), "edit");
      this.proposals.texts.delete(proposed.toString());
      closeDiff(proposed);
      if (!decision.ok || this.run !== run) {
        throw new Error(`The user rejected this change to ${rel}.${decision.note ? ` They said: ${decision.note}` : ""}`);
      }
    }
    await applyText(uri, after, isNew);
    this.post({ type: "diff", path: rel, isNew, stat: diffStat(before, after), lines: diffLines(before, after) });
    return `${isNew ? "created" : "edited"} ${rel} (${diffStat(before, after)})`;
  }

  // A picture SecondMe created: shown in the chat, saved in the project (asks first in "ask" mode).
  async saveImage(root, args, run) {
    const rel = String(args.path || "").replace(/\\/g, "/");
    const uri = inside(root, rel);
    const existed = await exists(uri);
    this.post({ type: "image", path: rel, media_type: args.media_type, data: args.data });
    if (run.mode === "ask") {
      const decision = await this.ask(existed ? `Replace ${rel} with this picture?` : `Save this picture as ${rel}?`, args.prompt || "", "image");
      if (!decision.ok || this.run !== run) {
        throw new Error(`The user rejected this picture.${decision.note ? ` They said: ${decision.note}` : ""}`);
      }
    }
    await vscode.workspace.fs.createDirectory(vscode.Uri.file(path.dirname(uri.fsPath)));
    await vscode.workspace.fs.writeFile(uri, Buffer.from(args.data || "", "base64"));
    return `${existed ? "replaced" : "saved"} the picture as ${rel}`;
  }

  // Deleting asks unless the mode is Auto; it goes to the recycle bin.
  async deleteFile(root, rel, run) {
    const uri = inside(root, rel);
    if (uri.fsPath === root.fsPath) throw new Error("Refusing to delete the project folder itself");
    if (!(await exists(uri))) throw new Error(`No such file or folder: ${rel}`);
    const folder = (await vscode.workspace.fs.stat(uri)).type === vscode.FileType.Directory;
    const decision = run.mode === "auto" ? { ok: true, note: "" }
      : await this.ask(`Delete ${folder ? "the folder" : ""} ${rel}?`.replace("  ", " "), "It goes to the recycle bin.", "delete");
    if (!decision.ok || this.run !== run) {
      throw new Error(`The user did not allow deleting ${rel}.${decision.note ? ` They said: ${decision.note}` : ""}`);
    }
    await vscode.workspace.fs.delete(uri, { recursive: true, useTrash: true });
    return `deleted ${rel}`;
  }

  async renameFile(root, rel, newRel, run) {
    const source = inside(root, rel);
    const target = inside(root, newRel || "");
    if (source.fsPath === root.fsPath || !(await exists(source))) throw new Error(`No such file or folder: ${rel}`);
    if (await exists(target)) throw new Error(`${newRel} already exists`);
    const decision = run.mode === "auto" ? { ok: true, note: "" } : await this.ask(`Rename ${rel}?`, `${rel} → ${newRel}`, "rename");
    if (!decision.ok || this.run !== run) {
      throw new Error(`The user did not allow renaming ${rel}.${decision.note ? ` They said: ${decision.note}` : ""}`);
    }
    await vscode.workspace.fs.createDirectory(vscode.Uri.file(path.dirname(target.fsPath)));
    const edit = new vscode.WorkspaceEdit(); // through the editor: open tabs follow the file
    edit.renameFile(source, target, { overwrite: false });
    if (!(await vscode.workspace.applyEdit(edit))) throw new Error(`VS Code could not rename ${rel}`);
    return `moved ${rel} -> ${newRel}`;
  }

  async runCommand(root, command, run, background) {
    if (!command.trim()) throw new Error("No command given");
    const title = background ? "Run this command in the background?" : "Run this command?";
    const decision = run.mode === "auto" ? { ok: true, note: "" } : await this.ask(title, command, "command");
    if (!decision.ok || this.run !== run) {
      throw new Error(`The user did not allow this command.${decision.note ? ` They said: ${decision.note}` : ""}`);
    }
    if (background) return this.startJob(root, command);
    const timeout = (vscode.workspace.getConfiguration("secondme").get("commandTimeoutSeconds") || 180) * 1000;
    this.output.appendLine(`\n> ${command}`);
    const done = await new Promise((resolve) => {
      const child = cp.exec(command, { cwd: root.fsPath, timeout, maxBuffer: 20 * 1024 * 1024, windowsHide: true },
        (error, stdout, stderr) => {
          const code = !error ? 0 : error.killed ? `killed after ${timeout / 1000}s` : (error.code ?? 1);
          resolve({ code, text: `${stdout}${stderr}` });
        });
      run.controller.signal.addEventListener("abort", () => killTree(child));
    });
    this.output.append(done.text);
    this.post({ type: "command", command, output: tail(done.text, 4000), code: done.code }); // IN / OUT card
    return `exit ${done.code}\n${tail(done.text, 12000)}`;
  }

  // ---- background commands (docker build / push, long builds): they keep running between messages ----

  startJob(root, command) {
    const id = `job${++this.seq}`;
    const job = { command, output: "", done: false, code: null, waiters: [] };
    job.child = cp.spawn(command, { cwd: root.fsPath, shell: true, windowsHide: true });
    const take = (data) => {
      job.output += data.toString();
      if (job.output.length > 200000) job.output = job.output.slice(-100000);
      this.output.append(data.toString());
    };
    job.child.stdout.on("data", take);
    job.child.stderr.on("data", take);
    const finish = (code) => {
      if (job.done) return;
      job.done = true;
      job.code = code;
      clearInterval(job.timer);
      this.post({ type: "job", id, command, output: tail(job.output, 3000), state: "done", code });
      job.waiters.splice(0).forEach((wake) => wake());
    };
    job.child.on("close", (code) => finish(code ?? "killed"));
    job.child.on("error", (error) => { job.output += `\n${error.message}`; finish("failed"); });
    job.timer = setInterval(() => this.post({ type: "job", id, command, output: tail(job.output, 3000), state: "running" }), 1500);
    this.jobs.set(id, job);
    this.output.appendLine(`\n> [background ${id}] ${command}`);
    this.post({ type: "job", id, command, output: "", state: "running" });
    return `started in the background as ${id}: check it with command_output("${id}")`;
  }

  async commandOutput(id, waitSeconds) {
    const job = this.jobs.get(id);
    if (!job) throw new Error(`No background command ${id}`);
    if (!job.done && waitSeconds > 0) {
      await new Promise((resolve) => {
        const timer = setTimeout(resolve, waitSeconds * 1000);
        job.waiters.push(() => { clearTimeout(timer); resolve(); });
      });
    }
    return `${job.done ? `finished: exit ${job.code}` : "still running"}\n${tail(job.output, 12000)}`;
  }

  stopJob(id) {
    const job = this.jobs.get(id);
    if (!job) throw new Error(`No background command ${id}`);
    if (!job.done) killTree(job.child);
    return `stopped ${id}`;
  }

  // /compact: the server replaces the conversation so far with a summary.
  async compact() {
    if (!this.conversationId) {
      this.post({ type: "notice", text: "Nothing to compact yet." });
      return;
    }
    const conn = await connection(this.context);
    try {
      const response = await fetch(`${conn.api}/code/conversations/${this.conversationId}/compact`, { method: "POST", headers: conn.headers });
      if (!response.ok) throw new Error(await problem(response, conn));
      const body = await response.json();
      this.post({ type: "notice", text: "Conversation compacted: the earlier part is now a summary." });
      this.post({ type: "tokens", tokens: body.data.context_tokens });
    } catch (error) {
      this.post({ type: "error", text: String(error.message || error) });
    }
  }

  // An approval card in the chat; resolves with { ok, note } when the user clicks.
  ask(title, detail, kind) {
    const id = `a${++this.seq}`;
    if (this.view && this.view.show) this.view.show(true);
    this.post({ type: "approval", id, title, detail, kind });
    return new Promise((resolve) => {
      this.decisions.set(id, (decision) => {
        this.post({ type: "decided", id, ok: decision.ok });
        resolve(decision);
      });
    });
  }

  html(webview) {
    const media = (file) => webview.asWebviewUri(vscode.Uri.joinPath(this.context.extensionUri, "media", file));
    const nonce = crypto.randomBytes(16).toString("hex");
    return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${webview.cspSource}; img-src ${webview.cspSource} data:; script-src 'nonce-${nonce}';">
  <link rel="stylesheet" href="${media("chat.css")}">
</head>
<body>
  <div id="log"></div>
  <form id="ask">
    <div id="slash" hidden></div>
    <div id="menu" hidden></div>
    <div id="composer">
    <div id="thumbs"></div>
    <textarea id="input" rows="3" placeholder="Ask SecondMe to change, explain or test your code… (type / for commands, paste or drop screenshots)"></textarea>
    <div class="bar">
      <button type="button" id="attach" class="icon" title="Attach images (or paste / drop them)"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></button>
      <button type="button" id="slashButton" class="icon" title="Commands"><svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="3"/><path d="M14.5 7.5l-5 9"/></svg></button>
      <button type="button" id="modeButton" class="pill" title="Mode (Shift+Tab to switch)"><span id="modeIcon"></span><span id="modeLabel"></span></button>
      <button type="button" id="effortButton" class="pill" title="How hard the model thinks">Reasoning <span id="effortLabel" class="dim"></span></button>
      <span id="tokens" class="dim"></span>
      <span class="spacer"></span>
      <input type="file" id="file" accept="image/png,image/jpeg,image/gif,image/webp" multiple hidden>
      <button type="button" id="stop" class="icon" title="Stop" hidden><svg viewBox="0 0 24 24"><rect x="7" y="7" width="10" height="10" rx="1.5" class="fill"/></svg></button>
      <button type="submit" id="send" title="Send (Enter)"><svg viewBox="0 0 24 24"><path d="M12 19V5M6 11l6-6 6 6"/></svg></button>
    </div>
    </div>
  </form>
  <script nonce="${nonce}" src="${media("chat.js")}"></script>
</body>
</html>`;
  }
}

// Diff tabs show the proposed text from memory.
class Proposals {
  constructor() {
    this.texts = new Map();
  }

  provideTextDocumentContent(uri) {
    return this.texts.get(uri.toString()) || "";
  }
}

// ---------------------------------------------------------------------------
// Editor tools (names and arguments match secondme/application/code/editor.py)
// ---------------------------------------------------------------------------

function projectRoot() {
  const folder = vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders[0];
  if (!folder) throw new Error("No folder is open in VS Code");
  return folder.uri;
}

function inside(root, rel) {
  if (!rel || path.isAbsolute(rel)) throw new Error(`Use a path relative to the project root, not ${JSON.stringify(rel || "")}`);
  const full = path.resolve(root.fsPath, rel);
  const back = path.relative(root.fsPath, full);
  if (back.startsWith("..") || path.isAbsolute(back)) throw new Error(`${rel} is outside the project folder`);
  return vscode.Uri.file(full);
}

function relative(root, uri) {
  return path.relative(root.fsPath, uri.fsPath).split(path.sep).join("/");
}

async function exists(uri) {
  try {
    await vscode.workspace.fs.stat(uri);
    return true;
  } catch {
    return false;
  }
}

// An open document's text includes the user's unsaved changes.
async function readText(uri) {
  const open = vscode.workspace.textDocuments.find((doc) => doc.uri.toString() === uri.toString());
  if (open) return open.getText();
  return new TextDecoder().decode(await vscode.workspace.fs.readFile(uri));
}

async function listFiles(root, pattern) {
  const uris = await vscode.workspace.findFiles(new vscode.RelativePattern(root, pattern), SKIP, 500);
  const names = uris.map((uri) => relative(root, uri)).sort();
  if (!names.length) return `No files match ${pattern}`;
  return names.join("\n") + (names.length >= 500 ? "\n… (more files: use a narrower pattern)" : "");
}

async function readFile(root, rel, start, end) {
  const uri = inside(root, rel);
  if (!(await exists(uri))) throw new Error(`No such file: ${rel}`);
  const lines = (await readText(uri)).split(/\r?\n/);
  const from = Math.max(1, start);
  const to = Math.min(lines.length, Math.max(from, end));
  const body = lines.slice(from - 1, to).map((line, i) => `${String(from + i).padStart(5)}  ${line}`).join("\n");
  return body + (lines.length > to ? `\n… ${lines.length - to} more lines (continue with start_line=${to + 1})` : "");
}

async function search(root, text, pattern) {
  if (!text) throw new Error("Give the text to search for");
  const needle = text.toLowerCase();
  const uris = await vscode.workspace.findFiles(new vscode.RelativePattern(root, pattern), SKIP, 3000);
  const hits = [];
  for (const uri of uris) {
    let content;
    try {
      if ((await vscode.workspace.fs.stat(uri)).size > 1000000) continue;
      content = await readText(uri);
    } catch {
      continue;
    }
    if (content.includes("\u0000") || !content.toLowerCase().includes(needle)) continue; // binary, or no hit
    const lines = content.split(/\r?\n/);
    for (let i = 0; i < lines.length; i++) {
      if (!lines[i].toLowerCase().includes(needle)) continue;
      hits.push(`${relative(root, uri)}:${i + 1}: ${lines[i].trim().slice(0, 200)}`);
      if (hits.length >= 100) return `${hits.join("\n")}\n… (first 100 hits)`;
    }
  }
  return hits.length ? hits.join("\n") : `No matches for "${text}"`;
}

function diagnostics(root, rel) {
  const entries = rel ? [[inside(root, rel), vscode.languages.getDiagnostics(inside(root, rel))]] : vscode.languages.getDiagnostics();
  const lines = [];
  for (const [uri, list] of entries) {
    if (uri.scheme !== "file" || relative(root, uri).startsWith("..")) continue;
    for (const d of list) {
      if (d.severity > vscode.DiagnosticSeverity.Warning) continue;
      const kind = d.severity === vscode.DiagnosticSeverity.Error ? "error" : "warning";
      lines.push(`${relative(root, uri)}:${d.range.start.line + 1}:${d.range.start.character + 1} ${kind}: ${d.message}`);
    }
  }
  if (lines.length) return lines.slice(0, 150).join("\n");
  return rel ? `No errors or warnings in ${rel}` : "No errors or warnings (the editor checks open files; run the build or tests for the rest)";
}

async function applyText(uri, text, isNew) {
  if (isNew) {
    await vscode.workspace.fs.createDirectory(vscode.Uri.file(path.dirname(uri.fsPath)));
    await vscode.workspace.fs.writeFile(uri, new TextEncoder().encode(text));
    return;
  }
  const doc = await vscode.workspace.openTextDocument(uri);
  const edit = new vscode.WorkspaceEdit(); // through the editor: open tabs update and Ctrl+Z undoes it
  edit.replace(uri, new vscode.Range(0, 0, doc.lineCount, 0), text);
  if (!(await vscode.workspace.applyEdit(edit))) throw new Error(`VS Code could not change ${uri.fsPath}`);
  await doc.save();
}

function closeDiff(proposed) {
  const tabs = vscode.window.tabGroups.all.flatMap((group) => group.tabs)
    .filter((tab) => tab.input instanceof vscode.TabInputTextDiff && tab.input.modified.toString() === proposed.toString());
  if (tabs.length) vscode.window.tabGroups.close(tabs);
}

// ---------------------------------------------------------------------------
// helpers
// ---------------------------------------------------------------------------

// What the user is looking at: sent with every message.
function editorContext() {
  const editor = vscode.window.activeTextEditor;
  if (!editor || editor.document.uri.scheme !== "file") return "";
  const doc = editor.document;
  const parts = [`Open file: ${vscode.workspace.asRelativePath(doc.uri, false)} (${doc.languageId}), cursor on line ${editor.selection.active.line + 1}`];
  if (!editor.selection.isEmpty) {
    const { start, end } = editor.selection;
    parts.push(`Selected text (lines ${start.line + 1}-${end.line + 1}):\n${doc.getText(editor.selection).slice(0, 12000)}`);
  }
  const errors = vscode.languages.getDiagnostics(doc.uri).filter((d) => d.severity === vscode.DiagnosticSeverity.Error).slice(0, 20);
  if (errors.length) parts.push(`Errors in this file:\n${errors.map((d) => `line ${d.range.start.line + 1}: ${d.message}`).join("\n")}`);
  return parts.join("\n\n");
}

const LABELS = {
  list_files: "Listing", read_file: "Reading", search: "Searching for", edit_file: "Editing",
  write_file: "Writing", delete_file: "Deleting", rename_file: "Renaming", run_command: "Running",
  command_output: "Checking", stop_command: "Stopping", get_diagnostics: "Checking problems", save_image: "Saving picture",
};
const LOOKING_TOOLS = new Set(["list_files", "read_file", "search", "get_diagnostics", "command_output"]);
const SERVER_LABELS = {
  web_search: "Searching the web for", read_url: "Reading", search_knowledge: "Searching your knowledge for",
  recall: "Recalling", remember: "Remembering", run_subagents: "Starting sub-agents", create_image: "Creating a picture",
};

function toolLabel(name, args) {
  const target = args.path || args.command || args.text || args.job_id || (args.pattern && args.pattern !== "**/*" ? args.pattern : "");
  return `${LABELS[name] || name} ${target}`.trim();
}

// The changed lines with 2 lines of context: [[" " | "+" | "-", line], ...] for the chat's diff card.
function diffLines(before, after) {
  const a = before ? before.split(/\r?\n/) : [];
  const b = after.split(/\r?\n/);
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  let endA = a.length;
  let endB = b.length;
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
    endA--;
    endB--;
  }
  const from = Math.max(0, start - 2);
  const lines = [
    ...a.slice(from, start).map((l) => [" ", l]),
    ...a.slice(start, endA).map((l) => ["-", l]),
    ...b.slice(start, endB).map((l) => ["+", l]),
    ...b.slice(endB, endB + 2).map((l) => [" ", l]),
  ];
  return lines.length > 300 ? [...lines.slice(0, 300), [" ", `… ${lines.length - 300} more lines`]] : lines;
}

// "5 min ago" for the history list.
function ago(iso) {
  const seconds = (Date.now() - new Date(iso).getTime()) / 1000;
  if (!iso || Number.isNaN(seconds)) return "";
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} h ago`;
  if (seconds < 7 * 86400) return `${Math.floor(seconds / 86400)} d ago`;
  return new Date(iso).toLocaleDateString();
}

function tail(text, size) {
  return text.length > size ? `… (start cut)\n${text.slice(-size)}` : text;
}

// Stop a command and what it started (on Windows the shell's children too, e.g. docker).
function killTree(child) {
  if (process.platform === "win32" && child.pid) cp.exec(`taskkill /pid ${child.pid} /T /F`, () => {});
  else child.kill();
}

function occurrences(text, part) {
  return text.split(part).length - 1;
}

function diffStat(before, after) {
  const a = before ? before.split(/\r?\n/) : [];
  const b = after.split(/\r?\n/);
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  let endA = a.length;
  let endB = b.length;
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
    endA--;
    endB--;
  }
  return `+${endB - start} −${endA - start} lines`;
}

function cut(text) {
  return text.length > MAX_RESULT ? `${text.slice(0, MAX_RESULT)}\n… (${text.length - MAX_RESULT} more characters)` : text;
}

module.exports = { activate, deactivate };
