# How the SWE-bench agent works

What changes from MBPP when the agent fixes a real bug in a real repo.
The loop itself is the same: see [how_a_run_works.md](how_a_run_works.md).

```sh
uv run python -m agent_swebench --task-file task.json --output solution.json \
    --model-name NAME --provider-url URL
```

---

## Same loop, different world

|               | MBPP                         | SWE-bench                          |
| ------------- | ---------------------------- | ---------------------------------- |
| Task          | write one function           | fix one GitHub issue               |
| Code lives in | a string                     | a repo in a Docker container       |
| Tools         | `run_tests(code, tests)`     | the 9 tools (read, edit, search…)  |
| Answer        | the function's code          | a git patch (`get_patch()`)        |
| Limits        | 10 steps, 6k in, 1.5k out, 120 s | 30 steps, 300k in, 10k out, 900 s |

Both limits live in `data.py` (`MBPP_LIMITS`, `SWEBENCH_LIMITS`); `Agent`
takes them as a parameter, so it doesn't know which benchmark it runs.

---

## The nesting: what `solve()` opens

`agent_swebench/__main__.py` opens four things, one inside the other.
Each `with` closes what it opened, even after an error.

```text
 Container(image)              docker cp /testbed out of the image,
 │                             then run the image with it mounted back
 └─ MCPConnection              python mcp_tools_swebench.py
    │                          env: TESTBED_PATH, AGENT_SMITH_CONTAINER,
    │                               EVAL_SCRIPT
    └─ Sandbox                 runs the model's code, calls the tools
       └─ Agent.solve()        Thought → Code → Observation (≤ 30×)
```

The three variables are given **only to the MCP server**, so our own
`os.environ` stays clean.

---

## Who works where

```text
 host                                   container
 ─────────────────────────────          ─────────────────────
 /tmp/agent_smith_*/testbed ◄─ mount ─► /testbed
    ▲                                      ▲
    │ read / edit / search / get_patch     │ run_tests, run_command
    │ (plain Python, TESTBED_PATH)         │ (docker exec)
 mcp_tools_swebench.py (on host) ──────────┘
```

- **File tools** work on the host folder: the moulinette tests them alone,
  with only `TESTBED_PATH` set.
- **`run_tests` and `run_command`** need the repo's Python, so they run in
  the container with `docker exec`. They know they are in our agent
  because `AGENT_SMITH_CONTAINER` is set.

Why this design: see "The key choice" in
[swebench_plan.md](swebench_plan.md).

---

## One step, end to end

The model writes `print(run_tests())`. What happens:

```text
 LLM ──► "```python print(run_tests()) ```"
           │ extract
           ▼
 Sandbox ── runs the code; run_tests is a stub ──► MCP call
                                                     │
                                                     ▼
 mcp_tools_swebench.py ── docker exec … bash < EVAL_SCRIPT
                                                     │
 Sandbox ◄── result string ◄─────────────────────────┘
   │ print → stdout
   ▼
 "Observation: …" ──► next message to the LLM
```

---

## The answer: a patch

```text
 final_answer(get_patch())
        │
        ▼
 git -c core.fileMode=false diff   (on the host folder)
        │
        ▼
 solution.json  "solution": "<the diff>",  "success": true
```

`success` only means "the agent gave a final answer". Whether the patch
really fixes the bug is decided by the moulinette (`moulinette_eval
validate`), which applies it and runs the eval script.

---

## Cleanup, even on SIGTERM

The 900 s timeout kills the agent with `SIGTERM`. By default, Python dies
at once: the `with` blocks don't run and the container lives on.

```text
 SIGTERM ──► _exit_on_sigterm() ──► sys.exit(143) ──► SystemExit
                                                        │
             every `with` closes, innermost first ◄─────┘
             Container: docker rm -f, delete the temp folder
```

`SIGKILL` can't be caught: if it comes, the container stays. That's why
the agent must stop on its own, before the timeout.

---

## Pitfalls from the first runs

| Symptom                               | Cause                                  | Fix                                |
| ------------------------------------- | -------------------------------------- | ---------------------------------- |
| `Permission denied` in `/testbed`     | SELinux (Fedora) blocks the mount      | `-v …:/testbed:z` (no-op elsewhere) |
| `python` has no `sympy`               | `docker exec bash` skips `~/.bashrc`, where the image activates conda | `source ~/.bashrc` first |
| `run_tests()` shows only noise        | stdout cut, only stderr kept           | teammate's NOTE in `execution.py`  |
| `HTTP 429` on every Groq run          | 10–17k-token context > free-tier limit | another provider, or a paid key    |
