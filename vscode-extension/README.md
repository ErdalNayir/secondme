# SecondMe Code (VS Code extension)

A coding assistant in VS Code. The agent runs in SecondMe and uses your memory and saved knowledge. It reads, searches, edits and tests the open folder through VS Code.

## How it works

1. The extension posts your message, the open file, the selection and any errors to `POST /api/v1/code/chat`. The server answers with server-sent events.
2. When the agent needs a file or a command, the server sends an `editor_tool` event.
3. The extension runs the tool in VS Code:
   - `list_files`, `read_file`, `search` and `get_diagnostics` run directly.
   - `edit_file` and `write_file` open a diff, and you choose Accept or Reject.
   - `run_command` asks first, then runs in the project folder. Its output appears in the "SecondMe" output panel.
4. The extension posts the result to `POST /api/v1/code/tool-results/{id}`, and the agent continues.

Your files never have to be on the SecondMe server, so this also works with a shared server.

## Set up

1. Start SecondMe.
2. Create a token in SecondMe under **Account › Access tokens**.
3. In VS Code, run **SecondMe: Set Access Token** and paste the token.

If you already ran `secondme-client login`, steps 2 and 3 aren't needed: the server and token are read from `~/.secondme/client.json`.

## Settings

| Setting | Default | |
|---|---|---|
| `secondme.server` | from `client.json`, else `http://127.0.0.1:8765` | SecondMe URL |
| `secondme.workspace` | from `client.json`, else personal | Workspace id |
| `secondme.approvals` | `ask` | `acceptEdits` applies file changes without asking; you can undo them with Ctrl+Z. Commands always ask. |
| `secondme.commandTimeoutSeconds` | `180` | Time limit for commands |

## Install

```
cd vscode-extension
npx @vscode/vsce package --skip-license --allow-missing-repository
code --install-extension secondme-code-0.1.0.vsix
```

To develop it, open this folder in VS Code and press F5. There is no build step: it is plain JavaScript.
