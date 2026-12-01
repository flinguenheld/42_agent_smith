"""The texts we send to the LLM: system prompt and fixed messages.

This module only holds wording. The loop in agent.py decides when each
text is sent and builds the messages list.
"""

from agent_smith.models import MBPPTaskInput, SWEBenchTaskInput

SYSTEM_PROMPT = '''\
You are an expert Python programmer. You solve one coding task by
writing code that is executed for you.

At each step, answer in this exact format:
Thought: <short reasoning>
```python
<code>
```<end_code>

Rules:
- Write exactly one ```python block per answer.
- Use print() to see values. The output is sent back to you as
  "Observation:". Never write an Observation yourself.
- Test your solution before you submit it.

{manual}

Example:
Thought: I'll write the function, then test it.
```python
code = """
def add(a, b):
    return a + b
"""
print(run_tests(code, ["assert add(1, 2) == 3"]))
```<end_code>'''

SWEBENCH_SYSTEM_PROMPT = '''\
You are an expert Python developer. You fix one GitHub issue in a
repository by writing code that is executed for you.

At each step, answer in this exact format:
Thought: <short reasoning>
```python
<code>
```<end_code>

Rules:
- Write exactly one ```python block per answer.
- Use print() to see tool results. The output is sent back to you as
  "Observation:". Never write an Observation yourself.
- Find the bug, fix it with edit_file, then check with run_tests().
- Run the tests only with run_tests(): it knows the right command.
  Never guess one (pytest may not be installed).
- Use run_command() only for small checks, e.g. "python -c '...'".
- When the tests pass, call final_answer(get_patch()).

{manual}

Example:
Thought: I'll find where the function is defined.
```python
print(search_function_or_class_definition_in_code("Matrix"))
```<end_code>'''

NO_CODE_MESSAGE = (
    "No valid code block found. Answer with one ```python block, "
    "then <end_code>."
)


def build_task_message(task: MBPPTaskInput) -> str:
    """Turn an MBPP task into the first user message."""

    tests = "\n".join(task.test_list)
    return (
        f"Task: {task.task_definition}\n"
        f"Signature: {task.function_definition}\n"
        f"Tests:\n{tests}"
    )


def build_swebench_task_message(task: SWEBenchTaskInput) -> str:
    """Turn a SWE-bench task into the first user message."""

    hints = f"\nHints:\n{task.hints_text}" if task.hints_text else ""
    return (
        f"Repository: {task.repo}\n"
        f"Issue:\n{task.problem_statement}{hints}"
    )


def build_system_prompt(manual: str, template: str = SYSTEM_PROMPT) -> str:
    """Returns the system prompt (MBPP by default) with the generated
    sandbox manual."""
    return template.format(manual=manual)
