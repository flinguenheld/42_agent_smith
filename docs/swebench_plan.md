# SWE-bench — The plan (Sprint 3)

## The goal

The goal is an agent that reads a SWE-bench task, fixes a real bug in a real
repository inside Docker, and writes `solution.json` with a git patch.

It is the same loop as MBPP. What changes is **the task, the tools and the
place where the code lives** (a Docker container, not a string).

```text
python -m agent_swebench --task-file task.json --output solution.json ...
        │
        ▼
  SWEBenchTaskInput ── docker_image, problem_statement, eval_script
        │
        ▼
  Docker container  ── pull + run, ALWAYS cleaned up (even on SIGTERM)
        │
        ▼
  mcp_tools_swebench.py ── the 9 mandatory tools
        │
        ▼
  Agent loop (same as MBPP) ── Thought → Code → Observation
        │
        ▼
  final_answer(get_patch())  ──►  solution.json (benchmark="swebench")
```

Limits (subject VI.1.2): **30 iterations, 300,000 input tokens, 10,000
output tokens, 900 s.** The timeout kills the process (`SIGTERM`, then
`SIGKILL`), so the container cleanup must run in a signal handler.

---

## What we already have

| Part                             | Status                                   |
| -------------------------------- | ---------------------------------------- |
| `LLMClient`, key rotation        | reusable as is                           |
| `Sandbox`, `MCPConnection`       | reusable as is                           |
| `StepMetrics`, `SolutionOutput`  | reusable as is                           |
| `scripts/bench.sh`               | reusable: `AGENT=agent_swebench`         |
| `Agent`                          | MBPP-only: takes an `MBPPTaskInput`      |
| prompt, `BENCHMARK`, limits      | MBPP-only (`prompt.py`, `data.py`)       |

---

## The key choice: where the tools work on the repo

The subject allows two designs:

- (a) the sandbox runs **inside** the container;
- (b) the sandbox runs **on the host**, and the tools bridge into Docker.

**Decision: (b).** Our sandbox already runs on the host.

One constraint decides the rest: the moulinette tests the tools **alone**,
giving them only the `TESTBED_PATH` variable (the repo root). So the file
tools must work on **a folder path**, in plain Python, not through
`docker exec`.

```text
 host                                   container
 ─────────────────────────────          ─────────────────────
 /tmp/<id>/testbed  ◄── bind mount ──►  /testbed
    ▲                                      ▲
    │ read / edit / search / get_patch     │ run_tests, run_command
    │ (plain Python, TESTBED_PATH)         │ (docker exec)
 mcp_tools_swebench.py (on host) ──────────┘
```

1. Copy `/testbed` out of the image once (`docker cp`), then mount it back
   into the container.
2. The file tools work on the host folder: simple, fast, and exactly what
   the moulinette tests.
3. Only `run_tests` and `run_command` use `docker exec`: they need the
   repo's Python environment.

**Why not run the MCP server inside the container?** Our server uses
`mcp` / FastMCP (Python ≥ 3.10). SWE-bench images often have older Python
versions.

---

## The 9 tools (subject V.5)

| Tool                                              | Works on       |
| ------------------------------------------------- | -------------- |
| `read_file(filepath, start_line, end_line)`       | host folder    |
| `edit_file(filepath, old_str, new_str)`           | host folder    |
| `list_files(directory, pattern)`                  | host folder    |
| `search_code(pattern, file_pattern)`              | host folder    |
| `search_function_or_class_definition_in_code(name)` | host folder  |
| `find_references(name, filepath, line)`           | host folder    |
| `get_patch()`                                     | host folder (`git -c core.fileMode=false diff`) |
| `run_tests()`                                     | container      |
| `run_command(command, workdir)`                   | container      |

Output formats:

- `read_file`: `<line_number>: <line_content>` (like `cat -n`)
- search tools: `/absolute/path.py:<line_number> <line_content>`

---

## Steps (one small step each)

- [x] 1. `SWEBenchTaskInput` in `models.py`
- [x] 2. `Container`: start, stop, cleanup on signal
- [x] 3. The 9 tools, one by one, in `tools/swebench/`
- [x] 4. `mcp_tools_swebench.py` at the repo root
- [x] 5. Make `Agent` task-agnostic (task message, benchmark name, limits)
- [x] 6. `agent_swebench/__main__.py` and the SWE-bench prompt
- [x] 7. First real run on `sympy__sympy-14711` (the simplest task)
- [x] 8. `make bench` with `AGENT=agent_swebench`, then `BENCHMARK_REPORT.md`
  - [x] 8a. 3 tasks in `swebench_test/` (exam pool, simplest, 2 repos),
    images pulled
  - [x] 8b. `bench.sh` works with `agent_swebench` (tested)
  - [x] 8c. `make bench_swebench`
  - [x] 8d. `BENCHMARK_REPORT.md` skeleton (subject V.7)
  - Running the bench and filling the report: later

---

## Open questions

- Who takes which part? The team plan says D3 (tools, Docker) is done
  together.
- We need the moulinette locally to dump SWE-bench tasks
  (`moulinette_eval dump swebench`).
