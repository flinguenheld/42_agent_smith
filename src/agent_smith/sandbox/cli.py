"""Entry point of `uv run sandbox`: the interactive sandbox (REPL).

uv run sandbox                          default SandboxConfig
uv run sandbox sandbox_template.json    config from JSON
"""

from __future__ import annotations

import argparse
import signal
import sys
from pathlib import Path
from types import FrameType

from agent_smith.cli import Parser
from agent_smith.display import Display
from agent_smith.sandbox.config import SandboxConfig, SandboxConfigError
from agent_smith.sandbox.host import Sandbox
from agent_smith.sandbox.repl import banner, run_repl


def _parse(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line; a wrong path stops here (usage + exit 2)."""
    parser = Parser(prog="sandbox", description="Interactive sandbox.")
    parser.add_argument(
        "config",
        type=Path,
        nargs="?",
        help="SandboxConfig JSON file (default: built-in values)",
    )
    args = parser.parse_args(argv)
    if args.config is not None and not args.config.is_file():
        parser.error(f"config: '{args.config}' is not a file")
    return args


def _load_config(path: Path | None) -> SandboxConfig:
    """The config from the JSON file, or the defaults without one."""
    if path is None:
        return SandboxConfig()
    return SandboxConfig.from_json_file(path)


def _warn_missing_directories(config: SandboxConfig) -> None:
    """Warn about allowed directories that don't exist on this machine."""
    for directory in config.allowed_directories:
        if not Path(directory).is_dir():
            Display.notice(
                f"warning: '{directory}' does not exist, "
                "file access there will fail",
                warning=True,
            )


def _exit_on_sigterm(signum: int, frame: FrameType | None) -> None:
    """SIGTERM -> SystemExit, so `with Sandbox()` still closes the worker."""
    sys.exit(128 + signum)


def _enable_line_editing() -> None:
    """Arrow keys and history for input(), where readline exists."""
    try:
        import readline  # noqa: F401 (importing it is enought)
    except ImportError:
        pass  # not on this system, plain input() still works


def main(argv: list[str] | None = None) -> int:
    """Run the interactive sandbox; return the process exit code."""
    args = _parse(argv)
    try:
        config = _load_config(args.config)
    except SandboxConfigError as err:
        Display.error("CONFIG", str(err))
        return 1
    signal.signal(signal.SIGTERM, _exit_on_sigterm)
    _enable_line_editing()
    with Sandbox(config) as sbx:
        Display.notice(banner(config, sorted(sbx.tools)))
        _warn_missing_directories(config)
        return run_repl(sbx)
