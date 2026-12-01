# Benchmark Report — SWE-bench

Which model is best for our agent? Solve rate, but also cost, speed,
reliability and discipline (subject V.7).

**How to run it:**

```sh
make bench_swebench   # every model of scripts/bench.sh × swebench_test/
```

Results go to `bench/swebench_<date>/<model>/<task>.json`. These
`solution.json` files are kept in git: they back every number below.

---

## 1. Setup

**Tasks** (`swebench_test/`):

| Task                   | Repo   | Why                                    |
| ---------------------- | ------ | -------------------------------------- |
| `sympy__sympy-14711`   | sympy  | exam pool; one-line fix                |
| `sympy__sympy-13480`   | sympy  | exam pool; one-line fix                |
| `django__django-11066` | django | exam pool; one-line fix; a second repo |

All three come from the moulinette's `EXAM_POOL`: the exam picks its 3
tasks there.

**Models** (`MODELS` in `scripts/bench.sh`):

| Provider   | Model                                    |
| ---------- | ---------------------------------------- |
| Groq       | `openai/gpt-oss-120b`                    |
| Groq       | `qwen/qwen3.8-27b`                       |
| Gemini     | `gemini-3.5-flash`                       |
| Gemini     | `gemini-3.5-flash-lite`                  |
| OpenRouter | `nvidia/nemotron-3-ultra-550b-a55b:free` |
| OpenRouter | `google/gemma-4-31b-it:free`             |

Limits: 30 iterations, 300,000 input tokens, 10,000 output tokens, 900 s.

---

## 2. Results

To fill: one row per model × task, from `solution.json`.

| Model | Task | Pass | Iterations | Input tokens | Output tokens | Time (s) |
| ----- | ---- | ---- | ---------- | ------------ | ------------- | -------- |
|       |      |      |            |              |               |          |

---

## 3. Provider reliability

To fill: from the `steps` of each `solution.json` (`request_time_ms`,
`retries`) and the `api error` lines of the bench output.

| Model | Avg. time / request (ms) | Retries | Availability |
| ----- | ------------------------ | ------- | ------------ |
|       |                          |         |              |

---

## 4. Intermediary metrics

To fill, by reading the `steps` (no tool needed):

- **Exploration efficiency:** the step where the agent first reads or
  edits the file of the final patch.
- **Submission discipline:** iterations between "tests first pass" and
  `final_answer` (zero is ideal).

| Model | Task | First read of the patched file | Pass → submit |
| ----- | ---- | ------------------------------ | ------------- |
|       |      |                                |               |

---

## 5. Ablation

To fill: one model, the same 3 tasks, before and after one change.

Candidate: the prompt rules "run the tests only with `run_tests()`"
(`agent/prompt.py`). Without them, the first run spent 12 of 18 steps
guessing a test command (`pytest: command not found`).

| Version           | Solved | Iterations (avg.) | Input tokens (avg.) |
| ----------------- | ------ | ----------------- | ------------------- |
| without the rules |        |                   |                     |
| with the rules    |        |                   |                     |

---

## 6. Conclusions

To fill: the model(s) we keep for the final pipeline, the ones we drop,
and why, based on the tables above.

First note (2026-12-01): on the free tier, both Groq models failed every
task with `HTTP 429` (rate limit). A SWE-bench request holds 10–17k tokens
of context, more than Groq's free tier allows per minute.
