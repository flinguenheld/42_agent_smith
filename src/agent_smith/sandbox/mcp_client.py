"""MCP client of the sandbox: one live session with one MCP server.

    with MCPConnection.stdio("python mcp_tools_mbpp.py") as mcp:
        mcp.specs()                     # the tools, discovered
        mcp.call("run_tests", {...})    # one tool call -> text

Why there is a thread and an event loop in here
----------------------------------------------
The `mcp` library is asinc: its functions are coroutines (`async def`),
and a coroutine only runs inside an asyncio *event loop*. The rest of the
sandbox (host, REPL, agent) is ordinary blocking code: it calls a function
and waits for the result.

The session with the server must stay open for the whole run (start the
(MCP client) server, handshake and list the tools only once). So the event
loop must keep running for the whole run too. If the main thread ran it, the
main thread could do nothing else. Hence:

    main thread (sandbox, REPL, agent)      background thread
    ──────────────────────────────────      ─────────────────────────────
    open()  ── run_coroutine_threadsafe ──► loop.run_forever()
            ◄── _ready future ────────────    _run(): start server,
                                               handshake, list tools,
                                               then sleep until close()
    call()  ── run_coroutine_threadsafe ──►   session.call_tool(...)
            ◄── concurrent Future ─────────   (runs between _run's naps)
    close() ── call_soon_threadsafe ──────►   _stop.set(): _run wakes,
                                               closes session + server

Rule followed everywhere below: asynxcio objects (the loop, Event, Task,
session) are only touched from the loop's thread. The main thread talks
to the loop through exactly two doors, both thread-safe:
    - run_coroutine_threadsafe(coro, loop): run a coroutine there, get
        concurrent.futures.Future to wait on for its result;
    - loop.call_soon_threadsafe(fn): run a plain function there, no result.
"""

from __future__ import annotations

import asyncio
import builtins
import keyword
import os
import shlex
import tempfile
import inspect
import threading
from collections.abc import AsyncIterator, Callable
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeout
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Coroutine, TextIO, TypeVar, cast

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import McpError
from mcp.types import (
    CONNECTION_CLOSED,
    CallToolResult,
    GetPromptResult,
    ListPromptsResult,
    ListResourcesResult,
    ReadResourceResult,
)
from pydantic import AnyUrl, ValidationError

from agent_smith.data import (
    CONTAINER_ENV,
    EVAL_SCRIPT_ENV,
    MCP_STARTUP_TIMEOUT,
    TESTBED_PATH_ENV,
    TOOL_TIMEOUT_SECONDS,
)
from agent_smith.sandbox.host import ToolHandler

# What ClientSession needs: a stream to read the server's messages from,
# and one to write ours to. Both transports give such a pair.
Streams = tuple[Any, Any]
# A transport: given the file for the server's logs, an `async with` that
# opens the pair of streams (and closes it, with the server if ours).
StreamOpener = Callable[[TextIO], AbstractAsyncContextManager[Streams]]

T = TypeVar("T")  # Simply a placeholder for what the coroutine returns

HELPER_NAMES = (
    "list_resources",
    "read_resources",
    "list_prompts",
    "get_prompt",
)
_RESERVED_NAMES = frozenset(dir(builtins)) | {"final_answer", *HELPER_NAMES}
NO_RESOURCES = "(no resources)"
NO_PROMPTS = "(no prompts)"


class MCPError(Exception):
    """The server could not be reached, or a tool call failed."""


@dataclass(frozen=True)
class ToolSpec:
    """One tool, as the server describes it (tools/list)."""

    name: str
    description: str
    parameters: list[str]  # in order: for positional calls, later
    schema: dict[str, Any]  # JSON Schema: types, required... (manual)


def server_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Environment of a stdio server.

    The SDK only passes HOME, PATH, SHELL, and TERM by default: forward
    the variables our tools need, plus `extra`.
    """
    env = get_default_environment()
    for name in (TESTBED_PATH_ENV, CONTAINER_ENV, EVAL_SCRIPT_ENV):
        if name in os.environ:
            env[name] = os.environ[name]
    env.update(extra or {})
    return env


def name_problem(name: str) -> str | None:
    """Why a tool name can't become a sandbox function; None if it can.

    An unknown server may name a tool anything: "read-file", "open"...
    """
    if not name.isidentifier() or keyword.iskeyword(name):
        return "not a valid Python name"
    if name.startswith("__") and name.endswith("__"):
        return "dunder names are reserved"
    if name in _RESERVED_NAMES:
        return "would hide a builtin or final_answer"
    return None


def signature_of(spec: ToolSpec) -> inspect.Signature:
    """A Python signature for a tool, from its schema's parameters.

    Stops at the first name Python can't use (a keyword, "max-depth"):
    from there on, the parameters can only be given by keyword.
    """
    params = []
    for name in spec.parameters:
        if not name.isidentifier() or keyword.iskeyword(name):
            break
        params.append(
            inspect.Parameter(name, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        )
    return inspect.Signature(params)


def root_cause(exc: BaseException) -> str:
    """The real error inside the SDK's exception groups, as "Type: text".

    anyio wraps errors in groups ("unhandled errors in a TaskGroup"):
    follow .exceptions down to the first error that's not a group.
    """
    while getattr(exc, "exceptions", None):
        exc = exc.exceptions[0]  # type: ignore[attr-defined]
    return f"{type(exc).__name__}: {exc}"


def resources_text(result: ListResourcesResult) -> str:
    """One line per resource: uri, name and description."""
    lines = [
        f"{res.uri}  {res.name}: {res.description or ''}".rstrip(": ")
        for res in result.resources
    ]
    return "\n".join(lines) or NO_RESOURCES


def contents_text(result: ReadResourceResult) -> str:
    """A resource's text; a short note for binary parts."""
    parts = []
    for part in result.contents:
        text = getattr(part, "text", None)
        if text is None:
            size = len(getattr(part, "blob", ""))
            text = f"[binary content, {part.mimeType}, {size} base64 chars]"
        parts.append(text)
    return "\n".join(parts)


def prompts_text(result: ListPromptsResult) -> str:
    """One line per prompt: name(arguments, optional ones with ?)."""
    lines = []
    for prompt in result.prompts:
        args = ", ".join(
            arg.name + ("" if arg.required else "?")
            for arg in prompt.arguments or []
        )
        line = f"{prompt.name}({args})  {prompt.description or ''}"
        lines.append(line.rstrip())
    return "\n".join(lines) or NO_PROMPTS


def messages_text(result: GetPromptResult) -> str:
    """A filled-in prompt: one "role: text" block per message."""
    blocks = []
    for message in result.messages:
        text = getattr(message.content, "text", None)
        blocks.append(f"{message.role}: {text or f'[{message.content.type}]'}")
    return "\n\n".join(blocks)


def result_text(result: CallToolResult) -> str:
    """The text of a tool result; a short note for non-text blocks.

    MCP results are a list of blocks (text, image, resource...): an
    unknown server may send anything, so never crash on a block type.
    """
    parts = []
    for block in result.content:
        text = getattr(block, "text", None)
        parts.append(text if text is not None else f"[{block.type} content]")
    return "\n".join(parts)


class MCPConnection:
    """A live session with one MCP server over stdio or streamable HTTP."""

    def __init__(self, open_streams: StreamOpener, where: str) -> None:
        self._open_streams = open_streams  # the transport: see stdio(), http()
        self._where = where
        self._new_state()

    def _new_state(self) -> None:
        """Everything one session needs."""
        self._errlog = cast(TextIO, tempfile.TemporaryFile("w+"))
        # ---- the async machinery ------------------------------
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever, daemon=True
        )
        self._ready: Future[None] = Future()
        self._session: ClientSession | None = None
        self._stop: asyncio.Event | None = None
        self._main: Future[None] | None = None
        self._specs: list[ToolSpec] = []
        self._skipped: list[str] = []
        self._has_resources = False
        self._has_prompts = False

    @classmethod
    def stdio(
        cls, command: str, env: dict[str, str] | None = None
    ) -> MCPConnection:
        """--mcp-stdio "python mcp_tools_mbpp.py": we start the server.

        Our process, our pipes: the server stops when the session ends.
        """
        program, *args = shlex.split(command)
        params = StdioServerParameters(
            command=program, args=args, env=server_env(env)
        )

        def open_streams(
            errlog: TextIO,
        ) -> AbstractAsyncContextManager[Streams]:
            return stdio_client(params, errlog=errlog)

        return cls(open_streams, f"Could not start the MCP server '{command}'")

    @classmethod
    def http(cls, url: str) -> MCPConnection:
        """--mcp-server http://127.0.0.1:8000/mcp: someone else's server

        We only open a session: the server keeps running after close().
        """

        @asynccontextmanager
        async def open_streams(errlog: TextIO) -> AsyncIterator[Streams]:
            # The HTTP client also yields a session-id getter: not needed.
            async with streamable_http_client(url) as (read, write, _):
                yield read, write

        return cls(open_streams, f"Could not connect to the MCP server at {url}")

    # ------------------------------------------------------------ lifecycle

    def __enter__(self) -> MCPConnection:
        self.open()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def open(self) -> None:
        """Start the server, handshake, list its tools. MCPError if not."""
        # 1. Start the loop in background thread.
        #      Loop sits in waiting_forever() waiting for work.
        self._thread.start()
        # 2. Hand it the long-lived coroutine _run().
        self._main = asyncio.run_coroutine_threadsafe(self._run(), self._loop)
        # 3. Block main thread until _run() says "ready" or fails/times out.
        try:
            self._ready.result(timeout=MCP_STARTUP_TIMEOUT)
        except FutureTimeout:
            self.close()
            raise MCPError(f"{self._where}: no answer after {MCP_STARTUP_TIMEOUT:.0f} s") from None
        except Exception as exc:
            log = self._log_tail()
            self.close()
            raise MCPError(
                f"{self._where}: {root_cause(exc)}"
                + (f"\n{log}" if log else "")
            ) from exc

    async def _run(self) -> None:
        """Open, discover, wait for close(), then leave; in one task.

        Runs on the loop's thread, for the whole session.
        """
        try:
            # Starts the (MCP client) server process
            async with self._open_streams(self._errlog) as (
                read,
                write,
            ):
                # The MCP session over i/o streams. Inside, it runs its own
                #   tasks that reads every message the (actual) server sends.
                async with ClientSession(read, write) as session:
                    # Each await frees the loop to focus/work elsewhere
                    init = await session.initialize()
                    self._has_resources = bool(init.capabilities.resources)
                    self._has_prompts = bool(init.capabilities.prompts)
                    self._keep_usable(await self._list_tools(session))
                    self._session = session
                    self._stop = asyncio.Event()
                    # Wake open()
                    self._ready.set_result(None)
                    # Sleep until close(), allow loop to work on calls.
                    await self._stop.wait()
        except BaseException as exc:
            # A failure before "ready": hand it to open(), still waiting.
            if not self._ready.done():
                self._ready.set_exception(exc)
            raise

    @staticmethod
    async def _list_tools(session: ClientSession) -> list[ToolSpec]:
        """tools/list -> one ToolSpec per tool."""
        listed = await session.list_tools()
        return [
            ToolSpec(
                name=tool.name,
                description=tool.description or "",
                # JSON Schema keeps param decla in order
                parameters=list(tool.inputSchema.get("properties", {})),
                schema=tool.inputSchema,
            )
            for tool in listed.tools
        ]

    def _keep_usable(self, specs: list[ToolSpec]) -> None:
        """Keep the tools whose name works in Python; note the others."""
        for spec in specs:
            problem = name_problem(spec.name)
            if problem:
                self._skipped.append(f"{spec.name}: {problem}")
            else:
                self._specs.append(spec)

    def close(self) -> None:
        """End the session; the server sees EOF and exits. Idempotent.

        Order matters: finish _run() first so `async with` blocks clean up,
        then stop the loop, then close it.
        """
        # 1. Wake _run(). Event.set() needs to run from loop's thread.
        if self._stop is not None:
            self._loop.call_soon_threadsafe(self._stop.set)
        # 2. Wait until _run() has really finished.
        if self._main is not None:
            try:
                self._main.result(timeout=MCP_STARTUP_TIMEOUT)
            except Exception:
                pass
            self._main = None
        # 3. Stop run_forever(), so the thread's function returns,
        #       then wait for the thread.
        if self._thread.is_alive():
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join()
        # 4. Free the loop's ressources
        if not self._loop.is_closed():
            self._loop.close()
        self._errlog.close()

    def _restart(self) -> None:
        """Close the broken session and open a new one."""
        self.close()
        self._new_state()
        self.open()

    # ------------------------------------------------------------------ calls
    def has_resources(self) -> bool:
        """True if the server said it offers resources."""
        return self._has_resources

    def has_prompts(self) -> bool:
        """True if the server said it offers prompts."""
        return self._has_prompts

    def specs(self) -> list[ToolSpec]:
        """The usable tools the server offered at connection time."""
        return list(self._specs)

    def skipped(self) -> list[str]:
        """Tools left out, as "name: reason" (the caller warns the user)."""
        return list(self._skipped)

    def handlers(self) -> dict[str, ToolHandler]:
        """{name: function} for Sandbox(config, tools): one per tool.

        Each function forwards its keyword arguments to the server; the
        host calls it when the worker sends a ToolCall.
        """
        tools = {spec.name: self._handler(spec) for spec in self._specs}
        return {**tools, **self._helpers()}

    def _helpers(self) -> dict[str, ToolHandler]:
        """The resource and prompt helpers the server's capabilites allow."""
        helpers: dict[str, ToolHandler] = {}
        if self._has_resources:
            helpers["list_resources"] = self.list_resources
            helpers["read_resource"] = self.read_resource
        if self._has_prompts:
            helpers["list_prompts"] = self.list_prompts
            helpers["get_prompt"] = self.get_prompt
        return helpers

    def _handler(self, spec: ToolSpec) -> ToolHandler:
        """A function that calls the tool `name` (one per tool)."""

        name = spec.name

        def handler(**kwargs: Any) -> str:
            return self.call(name, kwargs)

        handler.__name__ = name
        setattr(handler, "__signature__", signature_of(spec))
        return handler

    def call(self, name: str, kwargs: dict[str, Any]) -> str:
        """tools/call: the tool's text result. MCPError if it failed.

        Called from the main thread, like a normal function.
        """
        result = self._request(
            lambda session: session.call_tool(name, kwargs), f"'{name}'"
        )
        text = result_text(result)
        if result.isError:  # unknown tool, bad arguments, tool raised...
            raise MCPError(text or f"tool '{name}' failed")
        return text

    def list_resources(self) -> str:
        """The resources the server offers: one "uri  name: text" per line."""
        return resources_text(
            self._request(lambda s: s.list_resources(), "list_resources")
        )

    def read_resource(self, uri: str) -> str:
        """The content of one resource, by its uri."""
        try:
            url = AnyUrl(uri)  # the SDK wants a parsed URL, not a str
        except ValidationError:
            raise MCPError(f"read_resource: invalid uri {uri!r}") from None
        return contents_text(
            self._request(lambda s: s.read_resource(url), "read_resource")
        )

    def list_prompts(self) -> str:
        """The prompts the server offers: one "name(args)  text" per line."""
        return prompts_text(
            self._request(lambda s: s.list_prompts(), "list_prompts")
        )

    def get_prompt(self, name: str, **arguments: str) -> str:
        """A prompt filled in with its arguments, as text."""
        return messages_text(
            self._request(
                lambda s: s.get_prompt(name, arguments), "get_prompt"
            )
        )

    def _request(
        self,
        make: Callable[[ClientSession], Coroutine[Any, Any, T]],
        what: str,
    ) -> T:
        """Send one request to the server, with the error rules of step 4.

        make(session) builds the request's coroutine: built here, with the
        current session, in case a restart has replaced it.
        """
        if self._session is None:  # an earlier restart failed: try again
            self._restart()  # MCPError if the server is still unreachable
        session = self._session
        assert session is not None  # open() set it, or raised MCPError
        try:
            return self._wait(make(session))
        except MCPError:  # timeout: _wait already restarted the server
            raise
        except McpError as exc:
            if exc.error.code != CONNECTION_CLOSED:
                # The server is alive and answered with an error (unknown
                # resource or prompt, missing argument): no restart.
                raise MCPError(f"{what}: {exc.error.message}") from None
            broken: Exception = exc
        except Exception as exc:  # ClosedResourceError...: connection gone
            broken = exc
        self._restart()
        raise MCPError(
            f"the MCP server stopped during {what} "
            f"({type(broken).__name__}: {broken}); it was restarted"
        )

    def _wait(self, coroutine: Coroutine[Any, Any, T]) -> T:
        """Run coroutine on the session's loop; wait TOOL_TIMEOUT_SECONDS.

        The bridge between the two worlds, used for every call.
        """
        future = asyncio.run_coroutine_threadsafe(coroutine, self._loop)
        try:
            return future.result(timeout=TOOL_TIMEOUT_SECONDS)
        except FutureTimeout:
            future.cancel()
            self._restart()
            raise MCPError(
                f"no answer after {TOOL_TIMEOUT_SECONDS:.0f} s;"
                " the MCP server was restarted"
            ) from None

    def _log_tail(self, size: int = 2000) -> str:
        """End of what the server wrote on its stderr (to explain errors)."""
        self._errlog.flush()
        self._errlog.seek(0)
        return self._errlog.read()[-size:].strip()
