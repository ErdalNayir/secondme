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

## In the chat

- **Mode**: pick it below the input, or press Shift+Tab to switch.
  - **Ask before edits**: you accept or reject every diff and every command.
  - **Auto-accept edits**: file changes are applied directly, and Ctrl+Z undoes them. Commands still ask.
  - **Auto**: nothing asks.
  - **Plan first**: SecondMe only reads, then proposes a plan. Click "Yes, auto-accept edits" or "Yes, ask before each edit" to carry it out.
- **Reasoning**: how hard the model thinks: default, off, low, medium, high, xhigh or max. On Claude it sets adaptive thinking with that effort (off means low, because current Claude models always think). On OpenAI-compatible models (GPT, Qwen and others) it sets `reasoning_effort`. If the model doesn't have the level you picked, the closest one it has is used; for example, medium on Qwen becomes high. Models without reasoning levels ignore it.
- **Images**: paste a screenshot, drop it on the panel, or click **+**. Up to 5 per message, 5 MB each. The model must support images.
- **Context**: the chat shows the conversation's approximate size. Long chats are compacted automatically, which means the earlier part is replaced by a summary. Type `/compact` to compact the chat yourself.
- **History**: click the clock icon in the chat's title bar, or type `/history`, to open a past chat with its messages, diffs and commands, then write to continue it. The trash button next to a chat deletes it. Chats are saved in SecondMe, without pasted images.
- **Pictures**: ask for a logo, icon or illustration and SecondMe draws it and saves it in the project. In Ask mode it shows the picture first and asks before saving. You need an image model set in SecondMe > Settings > Image model.
- **Web**: SecondMe searches the web and reads pages when it needs to, such as for library docs or error messages.

## Settings

| Setting | Default | |
|---|---|---|
| `secondme.server` | from `client.json`, else `http://127.0.0.1:8765` | SecondMe URL |
| `secondme.workspace` | from `client.json`, else personal | Workspace id |
| `secondme.commandTimeoutSeconds` | `180` | Time limit for commands |

## Install

```
cd vscode-extension
npx @vscode/vsce package --skip-license --allow-missing-repository
code --install-extension secondme-code-0.3.0.vsix
```

To develop it, open this folder in VS Code and press F5. There is no build step: it is plain JavaScript.
