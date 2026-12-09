"""MCP server with the 9 SWE-bench tools (repo root: TESTBED_PATH)."""

from mcp.server.fastmcp import FastMCP

from agent_smith.tools.swebench.execution import (
    get_patch,
    run_command,
    run_tests,
)
from agent_smith.tools.swebench.files import edit_file, list_files, read_file
from agent_smith.tools.swebench.search import (
    find_references,
    search_code,
    search_function_or_class_definition_in_code,
)
from agent_smith.tools.serve import serve

TOOLS = [
    read_file, edit_file, list_files,
    search_code, search_function_or_class_definition_in_code,
    find_references,
    get_patch, run_tests, run_command,
]

server = FastMCP("swebench-mcp-server")
for tool in TOOLS:
    server.tool()(tool)  # name, docstring, type hints -> the tool schema

if __name__ == "__main__":
    serve(server)
