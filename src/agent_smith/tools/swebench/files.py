"""SWE-bench file tools: read, edit and list the repo's files."""

from __future__ import annotations

from agent_smith.tools.swebench.repo import cap_lines, resolve


def read_file(
    filepath: str, start_line: int = 1, end_line: int | None = None
) -> str:
    """Return lines start_line..end_line (1-based, inclusive) of a file,
    each as '<line_number>: <line_content>', like cat -n."""

    text = resolve(filepath).read_text(errors="replace")
    start = max(start_line, 1)
    # the slice handles end_line=None and an end_line past the end
    lines = text.splitlines()[start - 1:end_line]
    return "\n".join(f"{n}: {line}" for n, line in enumerate(lines, start))


def edit_file(filepath: str, old_str: str, new_str: str) -> str:
    """Replace old_str by new_str in a file. old_str must appear exactly
    once, so the edit can't land in the wrong place."""

    path = resolve(filepath)
    text = path.read_text()
    count = text.count(old_str)
    if count != 1:
        raise ValueError(
            f"old_str found {count} times in '{filepath}', expected 1: "
            "copy it exactly, with more lines around it"
        )
    path.write_text(text.replace(old_str, new_str))
    return f"Edited {path}"


def list_files(directory: str = ".", pattern: str = "*") -> str:
    """List the files of a directory matching a glob pattern, one absolute
    path per line. Use '**/*.py' to search subdirectories too."""

    paths = sorted(
        str(path) for path in resolve(directory).glob(pattern)
        if path.is_file() and ".git" not in path.parts
    )
    return cap_lines(paths)
