import sys

from pydantic import ValidationError

from agent_smith.agent import Agent, progress_bars
from agent_smith.cli import CliArgs
from agent_smith.display import Display
from agent_smith.llm.client import LLMClient
from agent_smith.llm.config import Config, ConfigError
from agent_smith.models import MBPPTaskInput, SolutionOutput
from agent_smith.sandbox import Sandbox
from agent_smith.sandbox.mcp_client import MCPConnection
from agent_smith.agent.prompt import (
    build_system_prompt,
    build_task_message,
)
from agent_smith.sandbox import SandboxConfig
from agent_smith.sandbox.manual import build_manual


def solve(args: CliArgs) -> SolutionOutput:
    """Load the task, run the agent, and return its solution."""

    task = MBPPTaskInput.model_validate_json(args.task_file.read_text())
    config = Config(args.provider_url, args.model_name)
    sandbox_config = SandboxConfig()

    with MCPConnection.stdio("python mcp_tools_mbpp.py") as mcp:
        system_prompt = build_system_prompt(build_manual(sandbox_config, mcp))
        with Sandbox(sandbox_config, mcp.handlers()) as sandbox:
            agent = Agent(
                LLMClient(config),
                sandbox,
                str(task.task_id),
                build_task_message(task),
                system_prompt,
            )

            with progress_bars(agent):
                return agent.solve()


def main() -> int:
    """Entry point: python -m agent_mbpp --task-file ... --output ...

    Run one MBPP task; return the process exit code.
    """

    args = CliArgs.parse("agent_mbpp")
    Display.set_debug_level(args.debug)
    Display.debug(f"--- {Display.level.name} ---")
    try:
        solution = solve(args)

    except (OSError, ValidationError) as err:
        Display.error("TASK FILE", str(err))
        return 1

    except ConfigError as err:
        Display.error("CONFIG", str(err))
        return 1

    args.output.write_text(solution.model_dump_json(indent=2))
    Display.debug(solution, "Solution")

    Display.debug("--- END ---")
    return 0


if __name__ == "__main__":
    sys.exit(main())
