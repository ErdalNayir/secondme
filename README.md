# SecondMe

Your brain, in software. A local-first desktop app that remembers every AI tool,
library, article and note you find, and puts agents to work on them.

Built on **corewishlib** (FastAPI scaffold, CQRS mediator, `corewishlib.ai` agents).

## What it does (demo v0.1)

| Area | What you get |
|---|---|
| **Capture** | Paste a URL → page fetched, summarized, auto-tagged, categorized. Notes too. Duplicate URLs detected. |
| **Bookmark import** | Import Chrome/Edge/Firefox/Safari bookmark exports. Folders become tags. |
| **Ask brain** | Chat that searches your knowledge, saves URLs you send, **auto-runs matching skills** and can hand work to teams. |
| **Knowledge map** | Interactive graph: links/notes ↔ tags ↔ skills. |
| **Habits** | Dashboard: activity by day, top interests, most used, **forgotten gems** (saved, never opened). |
| **Skills** | Reusable procedures (instructions + trigger keywords + allowed tools). |
| **Agents** | Role + prompt + skills + tools. |
| **Teams** | `hierarchical` (supervisor delegates to members as tools), `sequential` (pipeline), `cooperative` (discussion rounds + synthesis). Run history kept. |
| **Builder** | Describe what you want to create → skills + agents + team designed for it, grounded in what you saved. Review/edit, then create. |
| **Memory** | Per-project long-term memory (decisions, preferences, facts, todos) with near-duplicate merging, ranked recall and a project briefing. Imports Claude Code's memory files. |
| **Claude Code & VS Code** | One MCP server (`project_context`, `remember`, `recall`, `search_knowledge`, `save_url`, `run_skill`, `run_team`...). Optional Claude Code hooks load project memory at session start and log prompts as work history. Skills import/export with `~/.claude/skills`. |
| **Workers** | Agents that build: **Built-in coder** (file tools locked to the project folder, any provider incl. vLLM), **Claude Code** (headless `claude -p`), **CLI tool** (Aider / Codex / Gemini … via a command template). Teams run in a project folder: thinkers plan and review, workers write code; every step lists changed files and the run is saved to the project's memory. |
| **AI providers** | Several at once: Claude, OpenAI, any OpenAI-compatible server (Ollama, LM Studio, vLLM). Pick a default, a cheap enrichment model, and a model per agent / skill. Offline mode when none. |

A starter kit (3 skills, 3 agents, 3 teams — one per mode) is installed on first run.

## Run

```bash
# one-time setup (Python 3.10+; 3.12 recommended)
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -e ../corewishlib_python[fastapi,database,migrations,ai,ai-openai]
pip install -e .[dev,desktop]

secondme                 # native desktop window (starts the background server if needed)
secondme --browser       # same app in your browser
secondme --background    # background server only: no window, no console
secondme --headless      # server in this console (Ctrl+C to stop) → http://127.0.0.1:8765
uvicorn main:app --reload --port 8765   # development with auto-reload
```

### Runs in the background

SecondMe is a background server; the window is only a view of it. Closing the window keeps it
running, so Claude Code, VS Code and other assistants keep their memory. If it isn't running, the
MCP server and the Claude Code hooks start it themselves (`secondme --background`, detached, one
instance). **Settings > Run in background**: start it when you sign in (Windows: `HKCU\...\Run`,
macOS: LaunchAgent, Linux: `~/.config/autostart` entry) or stop it.

While it runs in the background it shows a **tray icon** (Windows: notification area next to the
clock; Linux: KDE, XFCE, Cinnamon, or GNOME with the *AppIndicator* extension; macOS: menu bar)
with *Open SecondMe*, *Start at login* and *Quit SecondMe*. `secondme --background --no-tray` (or
`SECONDME_NO_TRAY=1`) runs without it. On Linux, `sudo apt install gir1.2-ayatanaappindicator3-0.1`
gives the best tray support.

### Where your data lives

Everything is in one folder, `~/.secondme` (Windows: `C:\Users\<you>\.secondme`); move it with `SECONDME_HOME`.

| Path | What |
|---|---|
| `secondme.db` | SQLite: users, workspaces, links, notes, memories, skills, agents, teams, history, model providers (keys encrypted) |
| `logs/` | Rotating app logs |
| `webview/` | The desktop window's browser cache |
| `secret.key` | Signs sessions and encrypts API keys (local installs; servers use `SECRET_KEY`) |
| `client.json` | Server URL + access token used by the MCP server and hooks |

Not stored: chat conversations (in memory until the app closes). Written elsewhere only when you ask:
worker output in the project folder you choose; `~/.claude.json`, `~/.claude/settings.json`,
`~/.claude/skills/<name>/` and VS Code's `mcp.json` from the Integrations page (each backed up as `*.secondme-backup`).

## Multi-user server

SecondMe runs the same way on your PC (desktop app) or as a shared server for a team.

| | Local (desktop) | Shared server |
|---|---|---|
| Database | SQLite in `~/.secondme` | Postgres (+ pgvector) |
| Sign-in | First account = admin | Admin creates accounts (or `ALLOW_SIGNUP=true`) |
| Data | Workspaces: a private **Personal** one per user + shared **team** workspaces (owner / editor / viewer) | same |
| Model API keys | Per workspace, encrypted (AES-GCM) with `SECRET_KEY` | same — set `SECRET_KEY` and never change it |
| Claude Code / VS Code | `secondme-client login --server http://127.0.0.1:8765` | `secondme-client login --server https://secondme.company.com` |

```bash
cp .env.server.example .env        # set SECRET_KEY, POSTGRES_PASSWORD, PUBLIC_URL
docker compose up -d --build       # app + Postgres/pgvector + Redis on :8765
```

On each developer's computer: `pip install secondme` (from this repo), then
`secondme-client login --server <url>`, `secondme-client import-claude` (uploads your Claude Code skills and
memories), and register the MCP server below. Access tokens are managed on the Account page.

Security: session cookie is HttpOnly + SameSite=Strict with a CSRF header check; tokens are stored as SHA-256;
roles are enforced for every command; the URL fetcher refuses internal addresses on a server (SSRF);
features that would touch the server's own disk are disabled in `DEPLOYMENT=server`.

## Background jobs, runners, search, discovery, evals

- **Jobs:** team / agent / skill runs, evals and re-indexing run in the background with a live progress
  feed (`POST /jobs`, poll `GET /jobs/{id}?since=n`, cancel). Queue: in-process locally, Redis on a server
  (`REDIS_URL`), so any replica can take a job.
- **Runners:** worker agents (built-in coder, Claude Code, CLI tools) run on the user's own computer:
  `secondme-client runner --root C:/code`. A runner only receives tasks its owner started and only works
  under its allowed roots. The built-in coder's model calls go through the server (`/llm/complete`), so
  workspace API keys never leave it.
- **Meaning-based search:** pick an embedding model in Settings (any OpenAI-compatible endpoint: OpenAI,
  vLLM, Ollama). Search ranks by keywords + meaning; pgvector on Postgres, in-process on SQLite.
  "Re-index everything" embeds existing data.
- **Web search:** the brain can `web_search`, read results and save useful tools. DuckDuckGo (no key; may be
  blocked on some networks), SearXNG (self-hosted, recommended for servers), Tavily or Brave.
- **Skill discovery:** Skills > Discover searches GitHub (or takes a link). Each candidate gets risk flags
  (prompt-injection phrases, bundled scripts, download-and-run commands, license) and is installed only
  after you approve it. The brain's `find_skills` can propose, never install. `GITHUB_TOKEN` raises limits.
- **Skill evals:** Skills > Evals: test cases (input, expectations, must / must-not include), drafted by AI
  or written by hand; run on one or more models, graded by rule checks + an AI judge, kept as history.

## Connectors: GitHub, Azure DevOps, Gmail, Drive, git

**Connections** page: add GitHub or Azure DevOps with a personal access token, or sign in with Google
(OAuth 2.0 + PKCE, read-only Gmail and Drive). **Repos & work** page: your Azure DevOps work items
(change state, comment, create), repos and PRs; GitHub repos, issues and PRs; clone any repo and
status / pull / branch / commit / push local folders. Agents and the brain get the same abilities as
tools (`devops_my_work_items`, `github_create_pull_request`, `git_clone`, `git_push`, `gmail_search`...).

Security:
- Tokens are AES-GCM encrypted (bound to the connection), tested on save, never returned by the API.
- Personal connections are visible only to their creator; shared (workspace) ones are added by owners,
  used by editors, never by viewers.
- git gets the token only as an in-memory, host-scoped `http.<host>.extraHeader` (no URL, no `.git/config`,
  no credential helper, `GIT_ALLOW_PROTOCOL=https`). On a server, git runs on your **runner**, which fetches
  the credential just in time for a running task; shared tokens only go to owners' runners.
- Agents can't push to `main`/`master`/`develop`/`release`/`prod`: they push a branch and open a PR. In the UI
  a person can confirm a direct push.
- Google OAuth state is random, single-use, hashed at rest and expires in 10 minutes.
- Server: connection URLs must be https and on `CONNECTOR_ALLOWED_HOSTS`
  (default `api.github.com,github.com,dev.azure.com,*.visualstudio.com`); set `PUBLIC_URL` for the OAuth redirect.

Suggested token scopes — GitHub fine-grained: Contents R/W, Issues R/W, Pull requests R/W, Metadata R.
Azure DevOps: Code R/W, Work Items R/W, Project & Team R, Build R.
Google: Google only lets registered apps read Gmail/Drive, so an **admin sets up SecondMe's Google client once**
(Connections page walks through it: new Cloud project, enable Gmail + Drive API, consent screen, OAuth client of
type *Desktop app* — no redirect URL needed; on a shared server use *Web application* + the shown redirect URL, or set
`GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`). After that everyone just clicks **Sign in with Google**.

Web search in chat: the globe button in the chat box makes SecondMe search the web and read the top pages *before*
the model answers, with sources under the answer. DuckDuckGo (the no-key default) often blocks automated searches;
for reliable results add a Brave Search or Tavily key (free tiers) or point it at your own SearXNG in Settings.

## The brain acts on your apps

Ask in plain words; the brain only gets tools for apps you connected:
"show me emails from Ali about the budget" (Gmail search), "send Ali an email that…" (prepared as a card — it is
sent **only after you click Send**), "find a video about…" (YouTube, shown as players), Drive files, GitHub /
Azure DevOps issues, work items and PRs, git on your folders, Google Calendar (events; new events
need your approval), places and weather. YouTube, places and weather only need **Google API keys**
(Settings > Google APIs); Gmail, Drive and Calendar need **Sign in with Google**. While your Google app is in
*Testing*, add each Google account under Google Auth Platform > Audience > Test users. Team runs started from the chat continue in the
background with live progress and a notification when done. New Google permissions (send mail, YouTube) need a
fresh Google sign-in.

## Code, files and tools you add (the brain builds what it needs)

- **Files:** attach Excel, CSV, PDF, Word or images in the chat (paperclip or drag & drop). They go to your file
  folder (Tools › Your files).
- **Code runner:** when no tool fits, the brain writes Python and runs it on your files — analysis with pandas,
  charts with matplotlib (shown in the chat), conversions, calculations. Separate process, 2-minute limit, none of
  SecondMe's secrets. On by default in the desktop app, off on a shared server (`CODE_RUNNER_ENABLED`).
- **Tools without code changes** (sidebar › Tools): an **HTTP API** call, an **MCP server** (all its tools; remote
  URL or a local command), or **Python** code with `def run(...)`. The brain can also save code that worked as a new
  tool with `create_tool` — you review the code and approve it first. Agents and skills can pick these tools too.
- **Alerts** (sidebar › Alerts, or just ask "tell me when an email from X arrives"): Gmail, Outlook, Azure DevOps
  work items assigned to you, GitHub issues — checked every 2 minutes, new matches pop up and go to the bell.
- **Outlook / Microsoft 365:** recent mail, search, read, reply / send (approve first), drafts, calendar and Teams
  meetings, OneDrive. An admin registers SecondMe once in Entra ID (Connections page walks through it).

## Audit log, alerts and private certificates

**Audit log** (sidebar › Audit log, workspace owners; kept 3 days by default, changeable): chats, web searches, every tool an agent ran, and every configuration and security change — providers, settings,
connections, members, tokens, sign-ins (also failed ones), git pushes, deletions — with who, when, IP and
result (`ok` / `denied` / `failed`). Secrets are redacted. Admins also see the *System* log (accounts).

**Alerts** (bell in the sidebar + pop-up): finished or failed runs, a model provider failing, a connection that
stopped working, failed sign-ins, new access tokens, being added to / removed from a workspace, and
important changes made by someone else. While SecondMe runs in the background the tray shows warnings and
errors as Windows / Linux notifications.

**Private / self-signed HTTPS** (e.g. HPE PCAI LiteLLM): SecondMe trusts the operating system's certificate store.
If Windows doesn't trust the server either (Chrome shows "Not secure"), open the provider, choose
*Certificate > Trust a specific certificate > Fetch from server* and trust the **issuing CA** (found in this
computer's certificate stores; covers all PCAI endpoints and survives renewals) or just that server's certificate.
Compare the SHA-256 fingerprint with your admin. *Don't verify* exists only for testing.

## Claude Code & VS Code

Integrations page → **Connect** (Claude Code and/or VS Code), optionally **Install hooks**. Or by hand:

```bash
claude mcp add --scope user secondme -- "<repo>/.venv/Scripts/python.exe" -m secondme.mcp_server
```

VS Code user `mcp.json`:
```json
{ "servers": { "secondme": { "type": "stdio", "command": "<repo>/.venv/Scripts/python.exe", "args": ["-m", "secondme.mcp_server"] } } }
```

The MCP server and hooks use the same `~/.secondme` database; the app doesn't have to be running.
They need the Python install (the packaged .exe has no console for stdio).

## Build the desktop app

```bash
python packaging/build.py            # add --console to see logs
```

| OS | Output |
|---|---|
| Windows | `dist/SecondMe/SecondMe.exe`, `dist/SecondMe-windows.zip` |
| macOS | `dist/SecondMe.app`, `dist/SecondMe-macos.zip` |
| Linux | `dist/SecondMe/SecondMe`, `dist/SecondMe-linux.tar.gz` (needs GTK WebKit, falls back to the browser) |

PyInstaller builds for the OS it runs on. `.github/workflows/desktop-build.yml` builds all three
(tests first) on a tag push or manual run.

## Architecture

Generated with `corewishlib-api create secondme --api-only --no-auth --ai`, then extended.

```
src/secondme/
  domain/          entities (Resource, Skill, AgentProfile, Team, ActivityEvent) + repository contracts
  application/     CQRS commands/queries (auto-discovered by the mediator)
    knowledge/     KnowledgeService: save/enrich/search/import/map
    brain/         BrainRuntime: tools, skills, agents, team orchestration, chat; Builder
    activity/      history log, dashboard
  infrastructure/  SQLAlchemy repos, web fetcher, model provider, offline model, settings store, starter kit
  application/<feature>/dto.py   request DTOs of that feature
  api/routes/<feature>/<endpoint>.py   ONE endpoint per file, own router (auto-registered)
  api/dependencies/  shared request helpers (services, session cookie, admin guard)
  web/static/      UI (plain HTML/CSS/JS, no build step, works offline)
  desktop.py       launcher: server thread + pywebview window
packaging/         PyInstaller build
```

Adding a capability: write a `@tool` in `BrainRuntime.build_tools()`. It becomes available
to chat, and selectable for skills and agents in the UI.

## Dev

```bash
pytest          # 54 tests, offline (no network, no LLM)
SECONDME_TEST_DATABASE_URL=postgresql+psycopg://... pytest   # same suite on Postgres
ruff check .
python scripts/manage_db.py revision "msg"   # schema change -> Alembic migration (applied at startup)
```

## Next increments (ideas)

- Semantic search with embeddings (corewishlib vector DB service) instead of keywords
- Browser extension / share target to capture URLs in one click
- Scheduled skills (e.g. weekly "what's new in my saved libraries")
- MCP servers as tools; GitHub stars import; streaming answers
