from typing import Protocol


class WikiLintDayRepository(Protocol):
    """`registry/wiki-lint.json`: the local day the Wikis were last linted, runner-only.

    One lint per local day: a runner that starts after one already ran waits for the next day instead of
    writing the same notices again on every `loop` tick.
    """

    def day(self) -> str | None:
        """The day of the last lint, `YYYY-MM-DD`; None when no lint was recorded or the file does not read."""
        ...

    def save(self, day: str) -> None:
        """Record the day the lint just covered; a reader sees the old or the new day."""
        ...
