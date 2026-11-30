from __future__ import annotations


class KeyRing:
    """The API keys of one provider, used in turn when one hits a limit."""

    def __init__(self, keys: list[str]) -> None:
        self._keys = keys
        self._index = 0

    @property
    def current(self) -> str:
        """Return the key to use for the next request."""
        return self._keys[self._index]

    def rotate(self) -> None:
        """Switch to the next key; after the last one, back to the first."""
        self._index = (self._index + 1) % len(self._keys)
