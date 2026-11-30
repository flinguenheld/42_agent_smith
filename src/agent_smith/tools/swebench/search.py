"""SWE-bench search tools: grep-like searches over the repo's files.

Every result line is '/absolute/path.py:<line_number> <line_content>'.
"""

from __future__ import annotations

import re

from agent_smith.tools.swebench.repo import cap_lines, repo_root


def search_code(pattern: str, file_pattern: str = "*.py") -> str:
    """Find the lines matching a regex in the files matching file_pattern
    (searched in every subdirectory)."""

    regex = re.compile(pattern)
    results = []
    for path in sorted(repo_root().rglob(file_pattern)):
        if not path.is_file() or ".git" in path.parts:
            continue
        lines = path.read_text(errors="replace").splitlines()
        for number, line in enumerate(lines, 1):
            if regex.search(line):
                results.append(f"{path}:{number} {line.strip()}")
    return cap_lines(results)


def search_function_or_class_definition_in_code(name: str) -> str:
    """Find where a function or a class is defined (def / class)."""

    return search_code(rf"^\s*(async\s+)?(def|class)\s+{re.escape(name)}\b")


def find_references(name: str, filepath: str = "", line: int = 0) -> str:
    """Find every line that uses a symbol, as a whole word.

    filepath and line (where the symbol is) are part of the subject's
    signature; this text search doesn't need them.
    """

    return search_code(rf"\b{re.escape(name)}\b")
