"""One hook exchange: the JSON object on stdin, the answer on stdout, and a raise as the deny answer.

Claude Code runs a hook script per event and reads its answer (05-claude-code-integration/hooks.md). A
deny hook that crashes still denies (AD-9), so a raise becomes the answer that refuses the call.
"""

import json
import sys
from collections.abc import Callable
from typing import Any, Protocol, TextIO


class HookAnswer(Protocol):
    """One hook answer: an exit code, the stdout JSON, and the stderr text (hook-io.schema.json)."""

    exit_code: int
    stdout: dict[str, Any] | None
    stderr: str | None


def answer(
    decide: Callable[[dict[str, Any]], HookAnswer],
    refuse: Callable[[], HookAnswer],
    source: TextIO | None = None,
    sink: TextIO | None = None,
) -> int:
    """Read one hook input, write `decide`'s answer, and return its exit code; a raise becomes `refuse`."""
    try:
        decision = decide(_hook_input(source or sys.stdin))
    except Exception:  # noqa: BLE001 -- any failure of a deny hook denies (AD-9)
        decision = refuse()
    if decision.stdout is not None:
        sink = sink or sys.stdout
        sink.write(json.dumps(decision.stdout) + "\n")
        sink.flush()
    if decision.stderr:
        print(decision.stderr, file=sys.stderr)
    return decision.exit_code


def _hook_input(source: TextIO) -> dict[str, Any]:
    document = json.loads(source.read())
    if not isinstance(document, dict):
        raise TypeError("a hook input is one JSON object")
    return document
