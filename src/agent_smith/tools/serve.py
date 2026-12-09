""" Start one of our MCP servers, over stdio or streamable HTTP.

python mcp_tools_mbpp.py                    stdio: the client starts us
python mcp_tools_mbpp.py --transport http   HTTP: we wait for clients
"""

from __future__ import annotations

import argparse

from mcp.server.fastmcp import FastMCP

from agent_smith.cli import Parser
from agent_smith.data import MCP_HTTP_HOST, MCP_HTTP_PORT
from agent_smith.display import Display


def _parse(prog: str, argv: list[str] | None) -> argparse.Namespace:
    """transport stdio|http and, for HTTP, --port."""
    parser = Parser(prog=prog, description="Start this MCP server.")
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default="stdio",
        help="stdio (default): talk on stdin/stdout;" \
        "http: listen for streamable HTTP clients." \
    )
    parser.add_argument(
        "--port",
        type=int,
        default=MCP_HTTP_PORT,
        help=f"HTTP port (default: {MCP_HTTP_PORT})",
    )
    return parser.parse_args(argv)


def serve(server: FastMCP, argv: list[str] | None = None) -> None:
    """Run the server until stopped (EOF on stdio, Ctrl+C on HTTP)."""
    args = _parse(server.name, argv)
    if args.transport == "stdio":
        server.run()
        return
    server.settings.host = MCP_HTTP_HOST
    server.settings.port = args.port
    url = f"http://{MCP_HTTP_HOST}:{args.port}"
    Display.notice(
        f"{server.name}: connect wiht\n"
        f"  uv run sandbox --mcp-server {url}"
        f"{server.settings.streamable_http_path}"
    )
    server.run(transport="streamable-http")