import re
from dataclasses import dataclass, field

_VERSION_PATTERN = re.compile(r"(?<![\w.])(\d+(?:\.\d+)*)([a-z]?)(?![\w.])")


@dataclass(frozen=True, order=True)
class Version:
    """A dotted tool version with an optional letter suffix, as tmux uses (`3.6b`).

    Trailing zero parts are dropped before comparing, so `2.0` equals `2`; a bare
    number sorts before its letter releases (`3.6` < `3.6a` < `3.6b`).
    """

    numbers: tuple[int, ...]
    letter: str = ""
    text: str = field(default="", compare=False)

    @classmethod
    def parse(cls, text: str) -> Version | None:
        """Read the first version in a tool's version output, or None when there is none."""
        match = _VERSION_PATTERN.search(text)
        if match is None:
            return None
        numbers = [int(part) for part in match.group(1).split(".")]
        while len(numbers) > 1 and numbers[-1] == 0:
            numbers.pop()
        return cls(tuple(numbers), match.group(2), match.group(0))

    def __str__(self) -> str:
        return self.text
