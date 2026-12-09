"""A tiny MCP server (stdio) used by the tests: one tool, add(a, b)."""

from mcp.server.mcpserver import MCPServer

server = MCPServer("Tiny")


@server.tool()
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


if __name__ == "__main__":
    server.run()
