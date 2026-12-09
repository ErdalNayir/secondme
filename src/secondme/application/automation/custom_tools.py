"""CustomToolService — tools people (or the brain) add without changing SecondMe's code.

  python  a function `def run(...)` the brain wrote and the person approved (or someone pasted);
          runs in the person's workspace folder through the code runner
  http    one HTTP API call: method + URL with {placeholders}, optional auth header (encrypted)
  mcp     an MCP server — all of its tools become SecondMe tools (remote URL, or a local program)

Personal tools are the creator's; workspace tools are shared (owners add them). Viewers can't add any.
"""

from __future__ import annotations

import json
import re
from uuid import uuid4

from corewishlib.ai import Tool, ToolError
from corewishlib.exceptions import AuthorizationException, BusinessException, ConflictException, NotFoundException

from secondme.application.common.scope import current_scope
from secondme.domain.entities import CustomTool
from secondme.domain.entities.automation import TOOL_KINDS
from secondme.domain.repositories import CustomToolRepository

NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{1,40}$")
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


class CustomToolService:
    def __init__(self, tools: CustomToolRepository, crypto, runner, mcp, *, is_server: bool, http_hooks: dict):
        self._tools = tools
        self._crypto = crypto
        self._runner = runner  # ICodeRunner
        self._mcp = mcp  # IMcpClient
        self._is_server = is_server
        self._http_hooks = http_hooks  # SSRF guard on a shared server
        self.reserved_names: set[str] = set()  # built-in tool names (set by the container)

    # -- visibility / management ----------------------------------------------------------------

    def _can_see(self, tool: CustomTool) -> bool:
        return tool.scope == "workspace" or tool.created_by == current_scope().user_id

    def _can_manage(self, tool: CustomTool) -> bool:
        scope = current_scope()
        return tool.created_by == scope.user_id if tool.scope == "personal" else scope.is_owner

    async def visible(self) -> list[CustomTool]:
        return [t for t in await self._tools.list_all() if self._can_see(t)]

    async def get(self, tool_id: str) -> CustomTool:
        tool = await self._tools.get_by_id(tool_id)
        if tool is None or not self._can_see(tool):
            raise NotFoundException("Tool not found")
        return tool

    async def create(self, kind: str, name: str, description: str, config: dict, secret: str = "",
                     scope: str = "personal") -> CustomTool:
        current = current_scope()
        if not current.can_write:
            raise AuthorizationException("Viewers can't add tools")
        if scope == "workspace" and not current.is_owner:
            raise AuthorizationException("Only workspace owners can add shared tools")
        if kind not in TOOL_KINDS:
            raise BusinessException("kind must be python, http or mcp")
        if not NAME.match(name or ""):
            raise BusinessException("Name: letters, digits, _ or -, starting with a letter (max 41)")
        if name in self.reserved_names:
            raise BusinessException(f"'{name}' is a built-in tool name — choose another")
        if await self._tools.get_by_name(name):
            raise ConflictException(f"A tool named '{name}' already exists")
        tool = CustomTool(id=str(uuid4()), name=name, kind=kind, description=(description or "").strip()[:2000],
                          config=self._validate(kind, config), scope=scope if scope in ("personal", "workspace") else "personal")
        if not tool.description and kind != "mcp":
            raise BusinessException("Describe what the tool does — the model decides from this text")
        if secret:
            tool.secret_enc = self._crypto.encrypt(secret.strip(), tool.id)
        if kind == "mcp":
            tool.config["tools"] = await self._list_mcp(tool)  # also proves the server works
        await self._tools.add(tool)
        return tool

    async def update(self, tool_id: str, enabled: bool | None = None, description: str | None = None,
                     config: dict | None = None, secret: str | None = None) -> CustomTool:
        tool = await self.get(tool_id)
        if not self._can_manage(tool):
            raise AuthorizationException("You can't change this tool")
        if enabled is not None:
            tool.enabled = enabled
        if description is not None:
            tool.description = description.strip()[:2000]
        if config is not None:
            tool.config = {**self._validate(tool.kind, {**tool.config, **config}), "tools": tool.config.get("tools", [])}
        if secret:
            tool.secret_enc = self._crypto.encrypt(secret.strip(), tool.id)
        if tool.kind == "mcp" and (config is not None or secret):
            tool.config["tools"] = await self._list_mcp(tool)
        return await self._tools.update(tool)

    async def refresh(self, tool_id: str) -> CustomTool:
        tool = await self.get(tool_id)
        if tool.kind != "mcp":
            return tool
        tool.config = {**tool.config, "tools": await self._list_mcp(tool)}
        return await self._tools.update(tool)

    async def delete(self, tool_id: str) -> None:
        tool = await self.get(tool_id)
        if not self._can_manage(tool):
            raise AuthorizationException("You can't remove this tool")
        await self._tools.delete(tool.id)

    def _validate(self, kind: str, config: dict) -> dict:
        config = dict(config or {})
        if kind == "python":
            code = str(config.get("code") or "")
            if "def run(" not in code:
                raise BusinessException("The code must define a function: def run(...)")
            if self._is_server and not self._runner.enabled:
                raise BusinessException("Running code is turned off on this server")
            schema = config.get("parameters") or {"type": "object", "properties": {}}
            if isinstance(schema, str):
                schema = json.loads(schema)
            return {"code": code[:100_000], "parameters": _object_schema(schema)}
        if kind == "http":
            method = str(config.get("method") or "GET").upper()
            url = str(config.get("url") or "").strip()
            if method not in METHODS or not url.startswith(("https://", "http://")):
                raise BusinessException("HTTP tools need a method and an http(s) URL")
            if self._is_server and not url.startswith("https://"):
                raise BusinessException("Only https URLs on a shared server")
            params = [{"name": str(p.get("name", "")).strip(), "description": str(p.get("description", ""))[:300],
                       "required": bool(p.get("required", True))}
                      for p in (config.get("params") or []) if NAME.match(str(p.get("name", "")).strip())]
            return {"method": method, "url": url, "params": params,
                    "auth_header": str(config.get("auth_header") or "").strip()[:80]}
        transport = config.get("transport") or ("stdio" if config.get("command") else "http")
        if transport == "stdio":
            if self._is_server:
                raise BusinessException("Local (stdio) MCP servers can't run on a shared server — use an HTTP MCP URL")
            command = str(config.get("command") or "").strip()
            if not command:
                raise BusinessException("Give the command that starts the MCP server, e.g. npx or python")
            args = config.get("args") or []
            if isinstance(args, str):
                args = args.split()
            return {"transport": "stdio", "command": command, "args": [str(a) for a in args][:40],
                    "env": {str(k): str(v) for k, v in (config.get("env") or {}).items()}}
        url = str(config.get("url") or "").strip()
        if not url.startswith(("https://", "http://")):
            raise BusinessException("Give the MCP server's URL (streamable HTTP), e.g. https://mcp.example.com/mcp")
        return {"transport": "http", "url": url}

    async def _list_mcp(self, tool: CustomTool) -> list[dict]:
        try:
            return await self._mcp.list_tools(tool.config, self._secret(tool))
        except Exception as exc:
            raise BusinessException(f"Couldn't reach the MCP server: {type(exc).__name__}: {str(exc)[:300]}") from exc

    def _secret(self, tool: CustomTool) -> str:
        return self._crypto.decrypt(tool.secret_enc, tool.id) if tool.secret_enc else ""

    # -- as model tools ------------------------------------------------------------------------------

    async def catalog(self) -> list[dict]:
        out = []
        for tool in await self.visible():
            if not tool.enabled:
                continue
            if tool.kind == "mcp":
                out += [{"name": _mcp_name(tool.name, t["name"]), "description": t["description"] or tool.name,
                         "orchestration": False, "group": "custom"} for t in tool.config.get("tools", [])]
            else:
                out.append({"name": tool.name, "description": tool.description, "orchestration": False, "group": "custom"})
        return out

    async def as_tools(self, names: list[str] | None = None) -> list[Tool]:
        """Enabled tools as corewishlib Tools (all, or only the named ones)."""
        wanted = set(names) if names is not None else None
        built: list[Tool] = []
        for tool in await self.visible():
            if not tool.enabled:
                continue
            if tool.kind == "mcp":
                for spec in tool.config.get("tools", []):
                    name = _mcp_name(tool.name, spec["name"])
                    if wanted is None or name in wanted:
                        built.append(self._mcp_tool(tool, spec, name))
            elif wanted is None or tool.name in wanted:
                built.append(self._python_tool(tool) if tool.kind == "python" else self._http_tool(tool))
        return built

    def _python_tool(self, tool: CustomTool) -> Tool:
        runner = self._runner

        async def call(**kwargs):
            scope = current_scope()
            out = await runner.run(tool.config["code"], scope.workspace_id, scope.user_id, kwargs)
            if not out["ok"]:
                raise ToolError((out["stderr"] or out["stdout"] or "the tool failed")[-1500:])
            return {"result": out.get("result"), "output": out["stdout"][-2000:], "files": out["files"]}

        return _tool(call, tool.name, tool.description, tool.config.get("parameters"))

    def _http_tool(self, tool: CustomTool) -> Tool:
        config, secret, hooks = tool.config, self._secret(tool), self._http_hooks

        async def call(**kwargs):
            import httpx

            url, rest = config["url"], dict(kwargs)
            for key in list(rest):
                if "{" + key + "}" in url:
                    from urllib.parse import quote

                    url = url.replace("{" + key + "}", quote(str(rest.pop(key)), safe=""))
            headers = {config["auth_header"]: secret} if config.get("auth_header") and secret else {}
            async with httpx.AsyncClient(timeout=30, headers=headers, event_hooks=hooks, follow_redirects=False) as client:
                try:
                    if config["method"] in ("GET", "DELETE"):
                        response = await client.request(config["method"], url, params=rest)
                    else:
                        response = await client.request(config["method"], url, json=rest)
                except Exception as exc:
                    raise ToolError(f"{type(exc).__name__}: {str(exc)[:300]}") from exc
            body = response.text[:8000]
            if response.status_code >= 400:
                raise ToolError(f"HTTP {response.status_code}: {body[:1000]}")
            return body

        properties = {p["name"]: {"type": "string", "description": p["description"]} for p in config.get("params", [])}
        required = [p["name"] for p in config.get("params", []) if p.get("required")]
        return _tool(call, tool.name, tool.description, {"type": "object", "properties": properties, "required": required})

    def _mcp_tool(self, tool: CustomTool, spec: dict, name: str) -> Tool:
        config, secret, mcp = tool.config, self._secret(tool), self._mcp

        async def call(**kwargs):
            try:
                return await mcp.call_tool(config, secret, spec["name"], kwargs)
            except Exception as exc:
                raise ToolError(f"{tool.name}: {str(exc)[:1000]}") from exc

        return _tool(call, name, spec.get("description") or f"{spec['name']} ({tool.name})", spec.get("input_schema"))


def _mcp_name(server: str, tool: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", f"{server}__{tool}")[:64]


def _object_schema(schema: dict | None) -> dict:
    schema = dict(schema or {})
    schema.setdefault("type", "object")
    schema.setdefault("properties", {})
    return schema


def _tool(fn, name: str, description: str, schema: dict | None) -> Tool:
    """A corewishlib Tool whose JSON schema comes from data instead of a Python signature."""
    fn.__name__ = re.sub(r"[^A-Za-z0-9_]", "_", name)[:64] or "tool"
    tool = Tool(fn, name=name, description=(description or name)[:1000])
    tool.parameters = _object_schema(schema)
    return tool
