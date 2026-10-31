from dataclasses import dataclass


@dataclass(frozen=True)
class WriteMeterReadingRequest:
    """The status-line document Claude Code wrote on stdin, as text (AD-13)."""

    text: str

    @classmethod
    def from_text(cls, text: str) -> WriteMeterReadingRequest:
        return cls(text)
