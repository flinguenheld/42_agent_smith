*This project has been created as part of the 42 curriculum by [rapoggi](https://github.com/cali-pso), [flinguen](https://www.linguenheld.net/)*

## 42_agent_smith

Autonomous reasoning, code generation, and execution.

### Usage

#### Requirements

- [uv](https://docs.astral.sh/uv/) — the **standalone** install:

```sh
    curl -LsSf https://astral.sh/uv/install.sh | sh
```

#### Installation

```sh
git clone https://github.com/flinguenheld/42_agent_smith
cd 42_agent_smith
```

Check the environment:

```sh
uv run python --version            # → Python 3.10
uv run python -m agent_mbpp --help # → usage of the MBPP agent
```

#### API keys

Create a free key on the provider's site (sign in, then *Create API key*;
copy it at once, it is often shown only once):

| Provider   | Create a key                                   | `.env` variable      | `--provider-url`                                          |
|------------|------------------------------------------------|----------------------|-----------------------------------------------------------|
| Gemini     | https://aistudio.google.com/apikey             | `GEMINI_API_KEY`     | `https://generativelanguage.googleapis.com/v1beta/openai` |
| Groq       | https://console.groq.com/keys                  | `GROQ_API_KEY`       | `https://api.groq.com/openai/v1`                          |
| OpenRouter | https://openrouter.ai/settings/keys            | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1`                            |
| Mistral    | https://console.mistral.ai/api-keys            | `MISTRAL_API_KEY`    | `https://api.mistral.ai/v1`                               |

Add them to a `.env` file at the root of the repository, one line per
provider. Several keys for the same provider are separated by commas: when
one hits its rate limit, the agent switches to the next one.

```sh
GEMINI_API_KEY=key1,key2,...
GROQ_API_KEY=key1
```

All accepted variable names are listed in `Provider`
(`src/agent_smith/data.py`).

> `.env` is in `.gitignore`: never commit your keys.

#### Make rules

```sh
make install         # create .venv (Python 3.10.0) and install dependencies
make install_goinfre # same, but .venv is a symlink to ~/goinfre/.cache_agent_smith/venv
make run_gemini      # solve one MBPP task with Gemini (see MBPP below)
make lint            # check code style (flake8) and types (mypy)
make clean           # remove caches (__pycache__, .mypy_cache, .ruff_cache)
make fclean          # clean + remove the virtual environment
```

> On 42 computers, `~/goinfre` is local to each machine and may be wiped:
> if `uv` fails because `.venv` points to nothing, just run `make install_goinfre` again.

#### MBPP

Solve one MBPP task and write its `solution.json`:

```sh
uv run python -m agent_mbpp --task-file FILE --output FILE \
    [--model-name NAME] [--provider-url URL] [--debug LEVEL]
```

```text
-h, --help          show this help message and exit
--task-file FILE    task JSON dumped by the moulinette
--output FILE       where to write solution.json (the folder must exist)
--model-name NAME   default: gemini-3.5-flash
--provider-url URL  base URL, default: https://generativelanguage.googleapis.com/v1beta/openai
--debug LEVEL       off (default), on or full
```

Shortcut with Gemini (`TASK` and `OUTPUT` are optional):

```sh
make run_gemini TASK=mbpp_test/task_3_is_not_prime.json OUTPUT=mbpp_test/solution.json
```

Example tasks are in `mbpp_test/` (same format as the moulinette's dump).

#### Test like the evaluation

The evaluator runs the exam scripts on a folder with this layout.
We copy it outside the repo, so the moulinette is never in our code:

```text
agent_smith_eval/
├─ exams/        exams.zip (exam scripts, from the intra)
├─ moulinette/   moulinette.zip (the grader, from the intra)
├─ student ──►   link to this repo
└─ .env    ──►   link to this repo's .env
```

Setup (once):

```sh
mkdir ~/goinfre/agent_smith_eval && cd ~/goinfre/agent_smith_eval
unzip PATH/exams.zip && unzip PATH/moulinette.zip
ln -s PATH/42_agent_smith student && ln -s PATH/42_agent_smith/.env .env
chmod +x exams/*.sh && (cd moulinette && uv sync)
```

Run an exam (MBPP: 5 random tasks, pass at 4/5):

```sh
./exams/exam_mbpp.sh --student-path ./student --moulinette-path ./moulinette --env-file .env
```

Without `--model-name` / `--provider-url`, the agent uses its default
model, like on evaluation day.

#### Documentation

[subject](./docs/subject.md)
[how a run works (MBPP)](./docs/how_a_run_works.md)
[how the SWE-bench agent works](./docs/how_swebench_works.md)
[benchmarks](./docs/benchmarks.md)
[benchmark report](./BENCHMARK_REPORT.md)
[glossary](./docs/glossary.md)
[gitbook Théaud Moga](https://tmoga.gitbook.io/doc-agent-smith)
