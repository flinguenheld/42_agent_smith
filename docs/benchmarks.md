# Benchmarks

Why we run benchmarks, and how. The results go to
[BENCHMARK_REPORT.md](../BENCHMARK_REPORT.md).

---

## Why

The agent is only as good as its model. A benchmark answers: **which
model do we put in the final pipeline?**

Solve rate is not enough (subject V.7). We also compare:

- **cost**: input and output tokens;
- **speed**: wall-clock time, time per request;
- **reliability**: retries, rate limits, provider errors;
- **discipline**: does the agent submit as soon as the tests pass?

---

## MBPP vs SWE-bench

|                  | MBPP                    | SWE-bench                        |
| ---------------- | ----------------------- | -------------------------------- |
| Entry point      | `agent_mbpp`            | `agent_swebench`                 |
| Tasks            | `mbpp_test/task_*.json` | `swebench_test/task_*.json`      |
| Make target      | `make bench`            | `make bench_swebench`            |
| Results          | `bench/<date>/` (ignored by git) | `bench/swebench_<date>/` (kept) |
| Report required  | no                      | yes: `BENCHMARK_REPORT.md`       |

The SWE-bench results are kept in git because the subject wants the
`solution.json` files behind the report in the repo.

---

## How a bench run works

```text
 make bench_swebench
      │
      ▼
 scripts/bench.sh ── for each model × task ──► python -m agent_swebench
      │                                              │
      ▼                                              ▼
 one line per run:              bench/swebench_<date>/<model>/<task>.json
 ✅ solved  ❌ failed                                  + <task>.log
 ⚠️ api error                                         │
                                                      ▼
                                       BENCHMARK_REPORT.md (filled by hand)
```

- The models are the `MODELS` list at the top of `scripts/bench.sh`
  (comment out a line to skip one).
- One failed run doesn't stop the others (no `set -e`).

---

## How to read a result

| Line          | Meaning                                                  |
| ------------- | -------------------------------------------------------- |
| ✅ solved      | the agent called `final_answer` (`"success": true`)      |
| ❌ failed      | a limit was reached without a final answer               |
| ⚠️ api error   | the **provider** failed (429, 503, timeout), not the model |

⚠️ "Solved" means "submitted", not "correct". To know if a patch really
fixes the bug, check it with the moulinette:

```sh
cd moulinette && uv run moulinette_eval validate …
```

Where each metric is in a `solution.json`:

| Metric                 | Field                                     |
| ---------------------- | ----------------------------------------- |
| iterations, tokens     | `iterations`, `total_input_tokens`, `total_output_tokens` |
| wall-clock time        | `total_time_seconds`                      |
| time per request       | `steps[].request_time_ms`                 |
| retries                | `steps[].retries`                         |
| what the agent did     | `steps[].llm_output`, `steps[].sandbox_output` |

---

## Before a run

- **Pull the images first** (about 4 GB each): otherwise the download
  eats the 900 s.
  `docker pull <docker_image of each task>`
- **Check the quotas**: free tiers have per-minute and daily limits. A
  SWE-bench request holds 10–17k tokens, so Groq's free tier answers
  `HTTP 429`. More providers means more quotas.
- **A new task**: dump it from the moulinette into `swebench_test/`.
  `uv run moulinette_eval dump swebench --task-id ID --output …`
