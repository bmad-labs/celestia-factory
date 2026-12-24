from typing import Any, Protocol


class SpoolApi(Protocol):
    """`spool/hooks.jsonl`: hook reports that the runner could not record while it was down (D13)."""

    def append(self, report: dict[str, Any]) -> None:
        """Append one report as one JSON line, under the file's lock."""
        ...

    def drain(self) -> list[dict[str, Any]]:
        """Every report written so far, in order; the file keeps only lines still being written."""
        ...
