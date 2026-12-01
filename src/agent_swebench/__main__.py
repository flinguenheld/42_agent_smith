import signal
import sys
from types import FrameType

from pydantic import ValidationError

from agent_smith.agent import Agent, progress_bars
from agent_smith.agent.prompt import (
    SWEBENCH_SYSTEM_PROMPT,
    build_swebench_task_message,
    build_system_prompt,
)
from agent_smith.cli import CliArgs
from agent_smith.data import (
    CONTAINER_ENV,
    EVAL_SCRIPT_ENV,
    SWEBENCH_LIMITS,
    TESTBED_PATH_ENV,
)
from agent_smith.display import Display
from agent_smith.docker import Container, ContainerError
from agent_smith.llm.client import LLMClient
from agent_smith.llm.config import Config, ConfigError
from agent_smith.models import SolutionOutput, SWEBenchTaskInput
from agent_smith.sandbox import Sandbox, SandboxConfig
from agent_smith.sandbox.manual import build_manual
from agent_smith.sandbox.mcp_client import MCPConnection


def solve(args: CliArgs) -> SolutionOutput:
    """Load the task, start its container, run the agent, and return its
    solution. The container is removed on exit, even after an error."""

    task = SWEBenchTaskInput.model_validate_json(args.task_file.read_text())
    config = Config(args.provider_url, args.model_name)
    sandbox_config = SandboxConfig()

    with Container(task.docker_image) as container:
        # only the MCP server needs them: our own os.environ stays clean
        env = {
            TESTBED_PATH_ENV: str(container.testbed),
            CONTAINER_ENV: container.name,
            EVAL_SCRIPT_ENV: task.eval_script,
        }
        with MCPConnection.stdio("python mcp_tools_swebench.py", env) as mcp:
            system_prompt = build_system_prompt(
                build_manual(sandbox_config, mcp), SWEBENCH_SYSTEM_PROMPT
            )
            with Sandbox(sandbox_config, mcp.handlers()) as sandbox:
                agent = Agent(
                    LLMClient(config),
                    sandbox,
                    task.instance_id,
                    build_swebench_task_message(task),
                    system_prompt,
                    SWEBENCH_LIMITS,
                )

                with progress_bars(agent):
                    return agent.solve()


def _exit_on_sigterm(signum: int, frame: FrameType | None) -> None:
    """SIGTERM -> SystemExit, so `with Container()` still removes it.

    The 900 s timeout sends SIGTERM: without this, the container lives on.
    """
    sys.exit(128 + signum)


def main() -> int:
    """Entry point: python -m agent_swebench --task-file ... --output ...

    Run one SWE-bench task; return the process exit code.
    """

    signal.signal(signal.SIGTERM, _exit_on_sigterm)
    args = CliArgs.parse("agent_swebench")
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

    except ContainerError as err:
        Display.error("DOCKER", str(err))
        return 1

    args.output.write_text(solution.model_dump_json(indent=2))
    Display.debug(solution, "Solution")

    Display.debug("--- END ---")
    return 0


if __name__ == "__main__":
    sys.exit(main())
