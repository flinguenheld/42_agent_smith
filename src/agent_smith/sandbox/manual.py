"""The sandbox manual: what the LLM reads to know its functions.

Generated from the connected MCP server.
"""

from __future__ import annotations

from typing import Any

from agent_smith.sandbox.config import SandboxConfig
from agent_smith.sandbox.mcp_client import (
    NO_PROMPTS,
    NO_RESOURCES,
    MCPConnection,
    ToolSpec,
)

_JSON_TYPES = {
    "string": "str",
    "integer": "int",
    "number": "float",
    "boolean": "bool",
    "object": "dict",
    "null": "None",
}


def type_name(schema: dict[str, Any]) -> str:
    """A parameter's JSON Schema as a Python type: "list[str]", "int"..."""
    if "anyOf" in schema:  # Optional[int] -> anyOf: [integer, null]
        return " | ".join(type_name(option) for option in schema["anyOf"])
    kind = schema.get("type")
    if kind == "array":
        return f"list[{type_name(schema.get('items', {}))}]"
    if isinstance(kind, str):
        return _JSON_TYPES.get(kind, kind)
    return "Any"


def signature(spec: ToolSpec) -> str:
    """name(param: type, other: type = default) -> str"""
    properties = spec.schema.get("properties", {})
    required = set(spec.schema.get("required", []))
    params = []
    for name in spec.parameters:
        prop = properties.get(name, {})
        text = f"{name}: {type_name(prop)}"
        if name not in required:
            text += f" = {prop.get('default')!r}"
        params.append(text)
    return f"{spec.name}({', '.join(params)}) -> str"


def summary(description: str) -> str:
    """The first paragraph of a description, on one line."""
    first = description.strip().split("\n\n")[0]
    return " ".join(first.split())


def _imports(config: SandboxConfig) -> str:
    """Allowed imports, short: "x" and "x.*" become "x (+ submodules)"."""
    names: list[str] = []
    for entry in config.authorized_imports:
        base = entry.removesuffix(".*")
        if entry.endswith(".*"):
            label = f"{base} (+ submodules)"
            names = [label if n == base else n for n in names]
            if label not in names:
                names.append(label)
        elif f"{base} (+ submodules)" not in names:
            names.append(base)
    return ", ".join(names)


def _rules(config: SandboxConfig) -> list[str]:
    """What the code may do, in a few lines."""
    return [
        "Your code runs in a restricted Python 3.10 sandbox. Variables "
        "persist between runs.",
        f"Allowed imports: {_imports(config)}.",
        f"Files: only under {', '.join(config.allowed_directories)}. "
        "No network.",
        f"Each run: at most {config.max_execution_time_seconds} s and "
        f"{config.max_memory_mb} MB.",
    ]


def _functions(mcp: MCPConnection | None) -> list[str]:
    """One entry per function: signature, then a one-line description."""
    lines = [
        "- final_answer(answer)",
        "  Submit your final answer and end the task.",
    ]
    for spec in mcp.specs() if mcp else []:
        lines.append(f"- {signature(spec)}")
        if spec.description:
            lines.append(f"  {summary(spec.description)}")
    return lines


def _extras(mcp: MCPConnection | None) -> list[str]:
    """Resources and prompts, only if the server really has some."""
    lines: list[str] = []
    if mcp and mcp.has_resources():
        listed = mcp.list_resources()
        if listed != NO_RESOURCES:
            lines += ["Resources, read with read_resource(uri):", listed]
    if mcp and mcp.has_prompts():
        listed = mcp.list_prompts()
        if listed != NO_PROMPTS:
            lines += ["Prompts, get with get_prompt(name, **args):", listed]
    return lines


def build_manual(config: SandboxConfig, mcp: MCPConnection | None) -> str:
    """The manual for the system prompt: rules, functions, extras."""
    parts = [
        "\n".join(_rules(config)),
        "Functions you can call in your code (tools return text):\n"
        + "\n".join(_functions(mcp)),
    ]
    extras = _extras(mcp)
    if extras:
        parts.append("\n".join(extras))
    return "\n\n".join(parts)
