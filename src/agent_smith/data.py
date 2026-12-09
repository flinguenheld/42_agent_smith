from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum


# -------------------------------------------------------------- PROVIDERS ----
class Provider(Enum):
    """LLM API provider; the value is its variable name in .env."""

    COHERE = "COHERE_API_KEY"
    FIREWORKS = "FIREWORKS_API_KEY"
    GEMINI = "GEMINI_API_KEY"
    GROQ = "GROQ_API_KEY"
    MISTRAL = "MISTRAL_API_KEY"
    OPENROUTER = "OPENROUTER_API_KEY"
    PERPLEXITY = "PERPLEXITY_API_KEY"
    TOGETHER = "TOGETHER_API_KEY"


# API domain of each provider: add one line per new provider
PROVIDERS: dict[str, Provider] = {
    "api.cohere.ai": Provider.COHERE,
    "api.fireworks.ai": Provider.FIREWORKS,
    "generativelanguage.googleapis.com": Provider.GEMINI,
    "api.groq.com": Provider.GROQ,
    "api.mistral.ai": Provider.MISTRAL,
    "openrouter.ai": Provider.OPENROUTER,
    "api.perplexity.ai": Provider.PERPLEXITY,
    "api.together.xyz": Provider.TOGETHER,
}


# ------------------------------------------------------------------ DEBUG ----
class DebugLevel(IntEnum):
    """How much debug output to print; each level includes the lower ones."""

    OFF = 0  # nothing
    ON = 1  # each step, final SolutionOutput
    FULL = 2  # + long fields (llm_output, system_prompt)


CODE_THEME = "monokai"  # Pygments style for code in Display.debug


# ------------------------------------------------------------- LLM CLIENT ----
CHAT_PATH = "/chat/completions"  # added to the provider's base URL
API_TIMEOUT = 60.0  # seconds, one HTTP request
API_RETRY_MAX = 3
API_RETRY_DELAY = 1.0  # seconds, multiplied by the retry number
API_RETRY_STATUS = {429, 500, 502, 503, 504}
API_RATE_LIMIT_STATUS = 429  # this key is at its limit: try the next one
STOP_SEQUENCES = ["<end_code>", "Observation:"]
# Used when --model-name / --provider-url are missing: the exam scripts
# only forward them if the evaluator passes them (optional there)
DEFAULT_MODEL = "gemini-3.5-flash"
DEFAULT_PROVIDER_URL = (
    "https://generativelanguage.googleapis.com/v1beta/openai"
)


# ----------------------------------------------------------------- LIMITS ----
@dataclass(frozen=True)
class Limits:
    """One benchmark's name and limits (subject VI.1)."""

    benchmark: str
    max_iterations: int
    max_input_tokens: int  # cumulative over the whole task
    max_output_tokens: int  # cumulative over the whole task
    max_tokens_per_call: int  # so one reply can't use the whole budget
    timeout_seconds: float  # wall-clock, the whole task


MBPP_LIMITS = Limits("mbpp", 10, 6_000, 1_500, 500, 120.0)
SWEBENCH_LIMITS = Limits("swebench", 30, 300_000, 10_000, 1_000, 900.0)

# -------------------------------------------------------------- SWE-BENCH ----
TESTBED = "/testbed"  # the repo's path inside SWE-bench images
# TESTBED_PATH_ENV and CONTAINER_ENV: see MCP CLIENT below
EVAL_SCRIPT_ENV = "EVAL_SCRIPT"  # the task's eval_script, for run_tests
MAX_TOOL_LINES = 100  # list/search results: more would flood the context
MAX_TOOL_CHARS = 10_000  # command output: keep the end (errors, summary)
COMMAND_TIMEOUT = 300  # seconds for run_command / run_tests

# ----------------------------------------------------------------- SANDBOX ---
# Builtins replaced by a stub that raises ForbiddenOperation
BLOCKED_BUILTINS = frozenset({
    "eval",
    "exec",
    "compile",  # run code the policy never checked
    "globals",
    "locals",
    "vars",  # reach namespaces and __builtins__
    "input",
    "breakpoint",
    "help",  # read stdin, start a debugger
    "exit",
    "quit",  # would stop the agent loop (SystemExit)
})
# Builtins removed without a stub: not callable, or dangerous to name
HIDDEN_BUILTINS = frozenset({
    "__loader__",
    "__spec__",  # BuiltinImporter: loads posix, sys...
    "copyright",
    "credits",
    "license",  # interactive-shell helpers
})
# Dunder attributes user code may still use
SAFE_DUNDERS = frozenset({"__init__", "__name__", "__doc__"})
# Not dunders, but they lead to frames, code objects or globals
FORBIDDEN_ATTRS = frozenset({
    "gi_frame",
    "gi_code",
    "gi_yieldfrom",  # generators
    "cr_frame",
    "cr_code",
    "cr_await",
    "cr_origin",  # coroutines
    "ag_frame",
    "ag_code",
    "ag_await",  # async generators
    "f_back",
    "f_builtins",
    "f_code",
    "f_globals",
    "f_locals",  # frames
    "f_trace",
    "tb_frame",
    "tb_next",  # frames, tracebacks
})

DENIED_MODULE_ATTRS: dict[str, frozenset[str]] = {
    "operator": frozenset({"attrgetter", "methodcaller"}),
    "string": frozenset({"Formatter"}),
}

MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_OPEN_FILES = 64

# Audit hook (PEP 578): events refused whatever code asks for them
AUDIT_DENIED_EVENTS = (  # prefixes: "os.exec" covers os.execv, os.execve...
    "os.system",  # processes
    "os.exec",
    "os.posix_spawn",
    "os.spawn",
    "os.fork",
    "os.forkpty",
    "os.kill",
    "os.killpg",
    "subprocess.",
    "pty.",
    "socket.",  # network: urllib, http, ftplib... all go through socket
    "ctypes.",  # native code would bypass the hook
    "sys.settrace",
    "sys.setprofile",
    "sys._current_frames",
    "sys.addaudithook",  # no second hook that could hide events
    "code.__new__",
    "function.__new__",  # hand-made code objects
    "gc.get_",  # gc.get_objects(): every object in the process
)
AUDIT_READ_EVENTS = frozenset({"os.listdir", "os.scandir"})
AUDIT_WRITE_EVENTS = frozenset({
    "os.remove",
    "os.rename",
    "os.mkdir",
    "os.rmdir",
    "os.chmod",
    "os.chown",
    "os.link",
    "os.symlink",
    "os.utime",
    "os.truncate",
    "shutil.rmtree",
})
# Filenames the sandbox gives to the code it compiles: "<sandbox-3>" for the
# 3rd run (in tracebacks), "<sandbox-policy>" for the hook's own parse
SANDBOX_FILENAME_PREFIX = "<sandbox-"
OUTPUT_CHUNK_CHARS = 64 * 1024

# -------------------------------------------------------------- SANDBOX REPL

REPL_PROMPT = ">>> "
REPL_CONTINUE = "... "
REPL_EXIT = frozenset({"exit", "exit()"})

# ------------------------------------------------------------ MCP CLIENT ----
MCP_STARTUP_TIMEOUT = 20.0  # seconds: start the server + handshake + lists
TOOL_TIMEOUT_SECONDS = 120.0  # seconds: one tool call, then MCPError
TESTBED_PATH_ENV = "TESTBED_PATH"  # set by the moulinette (subject V.4)
CONTAINER_ENV = "AGENT_SMITH_CONTAINER"  # set by our agent: work in Docker

# ------------------------------------------------------------ MCP SERVER ----
MCP_HTTP_HOST = "127.0.0.1"
MCP_HTTP_PORT = 8000