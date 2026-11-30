"""SWE-bench execution tools: run commands and tests, get the patch."""

from __future__ import annotations

import os
import subprocess
from pathlib import PurePosixPath

from agent_smith.data import (
    COMMAND_TIMEOUT,
    CONTAINER_ENV,
    EVAL_SCRIPT_ENV,
    TESTBED,
)
from agent_smith.tools.swebench.repo import cap_chars, repo_root, resolve


def run_command(command: str, workdir: str = ".") -> str:
    """Run a shell command in workdir (relative to the repo root).

    Return its exit code, stdout and stderr.
    """

    relative = resolve(workdir).relative_to(repo_root())
    container = os.environ.get(CONTAINER_ENV)
    if container:  # our agent: the repo's Python lives in the container
        cwd = None
        args = [
            "docker", "exec", "-i",
            "-w", str(PurePosixPath(TESTBED) / relative),
            container, "bash",
        ]
    else:  # tools tested alone: run where TESTBED_PATH is
        cwd = repo_root() / relative
        args = ["bash"]

    try:
        # the command goes through stdin: no size limit, unlike an argument
        result = subprocess.run(
            args, input=command, cwd=cwd, capture_output=True, text=True,
            timeout=COMMAND_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return f"Timed out after {COMMAND_TIMEOUT} s."
    return cap_chars(
        f"exit code: {result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


def run_tests() -> str:
    """Run the task's evaluation script and return its output."""

    script = os.environ.get(EVAL_SCRIPT_ENV)
    if not script:
        raise RuntimeError(f"{EVAL_SCRIPT_ENV} is not set")
    return run_command(script)


def get_patch() -> str:
    """Return the git diff of every change made to the repo."""

    result = subprocess.run(
        ["git", "-c", "core.fileMode=false", "diff"],
        cwd=repo_root(), capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return result.stdout  # never cut: this is the solution
