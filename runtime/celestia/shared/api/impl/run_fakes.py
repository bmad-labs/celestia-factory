"""Test fake of `subprocess.run`: no real tool runs in a unit test."""

import subprocess
from collections.abc import Callable

type Answer = tuple[int, bytes | str, bytes | str] | BaseException


class FakeRun:
    """Records each call; answers with `respond(argv)`: (exit code, stdout, stderr), or an error to raise."""

    def __init__(self, respond: Callable[[list[str]], Answer]) -> None:
        self.respond = respond
        self.calls: list[tuple[list[str], dict]] = []

    @property
    def argvs(self) -> list[list[str]]:
        return [argv for argv, _ in self.calls]

    def __call__(
        self, argv, **options
    ) -> subprocess.CompletedProcess[bytes] | subprocess.CompletedProcess[str]:
        self.calls.append((list(argv), options))
        answer = self.respond(list(argv))
        if isinstance(answer, BaseException):
            raise answer
        return subprocess.CompletedProcess(argv, *answer)
