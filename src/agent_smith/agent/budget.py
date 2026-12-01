from agent_smith.data import MBPP_LIMITS


class TokenBudget:
    """Token limits of one task, and what was used so far."""

    def __init__(
        self,
        max_input: int = MBPP_LIMITS.max_input_tokens,
        max_output: int = MBPP_LIMITS.max_output_tokens,
        max_per_call: int = MBPP_LIMITS.max_tokens_per_call,
    ) -> None:
        self.max_input = max_input
        self.max_output = max_output
        self.max_per_call = max_per_call
        self.input_used = 0
        self.output_used = 0
        self.last_call_input = 0

    # ---------------------------------------------------------------- ADD ----
    def add(self, input_tokens: int, output_tokens: int) -> None:
        """Record the tokens of one API call."""

        self.input_used += input_tokens
        self.output_used += output_tokens
        self.last_call_input = input_tokens

    # ----------------------------------------------------------- HAS ROOM ----
    @property
    def has_room(self) -> bool:
        """Return True if the next call fits in both limits.

        The history only grows, so the next call costs at least as many
        input tokens as the last one.
        """

        next_input = self.input_used + self.last_call_input
        return (
            next_input <= self.max_input and self.output_used < self.max_output
        )

    # ----------------------------------------------------- MAX TOKEN NEXT ----
    @property
    def max_tokens_for_next_call(self) -> int:
        """Return the max_tokens to send: the output left, capped."""

        return min(self.max_per_call, self.max_output - self.output_used)
