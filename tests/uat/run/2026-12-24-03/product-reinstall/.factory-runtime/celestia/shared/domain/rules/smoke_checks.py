"""The pure decisions of the Claude Code smoke test (AD-22, R18, R61).

The transport and the runner only collect observations; these rules say what counts as proof, which
check failed first, and what may be written to the evidence file (DQ-2, DQ-3).
"""

import itertools
import json
import re
from collections.abc import Iterable, Mapping
from typing import Any

from celestia.shared.domain.rules.session_environment import SECRET_NAME
from celestia.shared.domain.types.smoke_check import SmokeResult

REDACTED = "<redacted>"
# The key Claude Code reads before it trusts a folder, and the one the smoke test writes (DQ-2).
PRE_TRUST_KEY = "hasTrustDialogAccepted"
# A value of one of these shapes is a credential, whatever its key is called.
TOKEN_VALUE = re.compile(
    r"^(sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,}"
    r"|xox[abps]-[A-Za-z0-9-]{8,}|[A-Za-z0-9+/=_-]{120,})$"
)


def redact(document: Any) -> Any:
    """The same document with every secret-looking key and value replaced (D9: nothing leaks).

    A hook input carries no secret today, but a field name the smoke test does not know is exactly what
    DQ-3 is about, so the whole input is written and every value is judged by its name and its shape.
    """
    if isinstance(document, Mapping):
        return {
            str(key): REDACTED if _is_secret_key(str(key)) else redact(value)
            for key, value in document.items()
        }
    if isinstance(document, list | tuple):
        return [redact(value) for value in document]
    if isinstance(document, str) and TOKEN_VALUE.match(document):
        return REDACTED
    return document


def field_names(document: Any) -> list[str]:
    """The field names of a hook input, so DQ-3 is answered without writing the values."""
    if not isinstance(document, Mapping):
        return []
    names: list[str] = []
    for key, value in document.items():
        names.append(str(key))
        if isinstance(value, Mapping):
            names.extend(f"{key}.{name}" for name in value)
    return sorted(names)


def first_failure(results: Iterable[SmokeResult]) -> SmokeResult | None:
    return next((result for result in results if not result.passed), None)


def failure_message(pin: str, result: SmokeResult) -> str:
    """The `CF606` message: it names the check, so the User knows what broke on the new version."""
    return (
        f"The Claude Code {pin} smoke test failed at {result.check.id} ({result.check.title}): "
        f"{result.detail}. The Agents stay on the version they run."
    )


def status_line_costs(lines: Iterable[str]) -> list[float]:
    """The `cost.total_cost_usd` of every status-line reading, in the order they arrived."""
    costs: list[float] = []
    for line in lines:
        try:
            document = json.loads(line)
        except ValueError:
            continue
        cost = _cost(document)
        if cost is not None:
            costs.append(cost)
    return costs


def cost_is_cumulative(costs: Iterable[float]) -> bool:
    """Two readings of one session: the cost grows and never restarts (AD-13, R5)."""
    readings = list(costs)
    if len(readings) < 2:
        return False
    return readings[-1] > 0 and all(later >= earlier for earlier, later in itertools.pairwise(readings))


def user_turns(lines: Iterable[str], text: str) -> int:
    """How many transcript lines are a user turn that carries `text`.

    A wake is proved by the line reaching the model as a user turn, not by the write to the socket.
    """
    turns = 0
    for line in lines:
        try:
            document = json.loads(line)
        except ValueError:
            continue
        if not isinstance(document, Mapping) or document.get("type") != "user":
            continue
        if text in _content_text(document.get("message")):
            turns += 1
    return turns


def pre_trust_key_name(cwd: str) -> str:
    """The full key the smoke test writes, as DQ-2 states it."""
    return f'projects["{cwd}"].{PRE_TRUST_KEY}'


def _is_secret_key(name: str) -> bool:
    return bool(SECRET_NAME.search(name))


def _cost(document: Any) -> float | None:
    if not isinstance(document, Mapping):
        return None
    cost = document.get("cost")
    if not isinstance(cost, Mapping):
        return None
    total = cost.get("total_cost_usd")
    return float(total) if isinstance(total, int | float) and not isinstance(total, bool) else None


def _content_text(message: Any) -> str:
    if not isinstance(message, Mapping):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            str(block.get("text", ""))
            for block in content
            if isinstance(block, Mapping) and block.get("type") == "text"
        )
    return ""
