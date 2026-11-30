"""Helpers shared by the SWE-bench tools: where the repo is, output size."""

from __future__ import annotations

import os
from pathlib import Path

from agent_smith.data import (
    MAX_TOOL_CHARS,
    MAX_TOOL_LINES,
    TESTBED_PATH_ENV,
)


def repo_root() -> Path:
    """The repo root, from TESTBED_PATH (set by the moulinette or by us)."""

    return Path(os.environ[TESTBED_PATH_ENV]).resolve()


def resolve(filepath: str) -> Path:
    """Return filepath (relative to the repo, or absolute) as an absolute
    path; raise ValueError if it points outside the repo."""

    root = repo_root()
    path = (root / filepath).resolve()  # root / "/abs/x" gives "/abs/x"
    # the tools run outside the sandbox: keep them inside the repo
    if not path.is_relative_to(root):
        raise ValueError(f"'{filepath}' is outside the repository")
    return path


def cap_lines(lines: list[str]) -> str:
    """Join at most MAX_TOOL_LINES lines; say how many were cut."""

    if not lines:
        return "No results."
    text = "\n".join(lines[:MAX_TOOL_LINES])
    if len(lines) > MAX_TOOL_LINES:
        text += f"\n... {len(lines) - MAX_TOOL_LINES} more, be more precise"
    return text


def cap_chars(text: str) -> str:
    """Keep the last MAX_TOOL_CHARS characters: errors come at the end."""

    if len(text) <= MAX_TOOL_CHARS:
        return text
    return "... (start cut)\n" + text[-MAX_TOOL_CHARS:]
