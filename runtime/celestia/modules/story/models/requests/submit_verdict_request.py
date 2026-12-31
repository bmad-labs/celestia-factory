import re
from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller, user_text
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.review_verdict import APPROVE, SEND_BACK, Finding
from celestia.shared.domain.rules.user_message import raw_id_problem
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.change_explanation import ChangeExplanation
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

VERDICTS = (APPROVE, SEND_BACK)
SEVERITIES = ("blocking", "should-fix", "suggestion")
SHA = re.compile(r"[0-9a-f]{40}")


@dataclass(frozen=True)
class SubmitVerdictRequest:
    """`agent.review.verdict`: one PR SHA's verdict, its summary line and every finding (AD-21)."""

    agent_id: str
    role: Role
    request_id: str
    story_id: str | None
    pr: int
    sha: str
    verdict: str
    summary: str
    findings: tuple[Finding, ...]
    explanation: ChangeExplanation | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> SubmitVerdictRequest:
        call = bound_caller(caller)
        _named(params, "summary")
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=_named(params, "request_id"),
            story_id=_optional(params, "story_id"),
            pr=_count(params.get("pr")),
            sha=_commit(params.get("sha")),
            verdict=_verdict(params.get("verdict")),
            summary=user_text(params, "summary"),
            findings=_findings(params.get("findings")),
            explanation=_explanation(params.get("explanation")),
        )


def _optional(params: dict[str, Any], name: str) -> str | None:
    """A field only one PR kind names: a `plan/*` PR has no Story id and is keyed by `pr` and `sha`."""
    value = params.get(name)
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: {name} is empty; leave it out or name one")
    return value


def _named(params: dict[str, Any], name: str) -> str:
    """A field the call cannot stand without; a missing one is bad input, not a crash."""
    value = params.get(name)
    if not isinstance(value, str) or not value:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: a verdict names its {name}")
    return value


def _count(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise FactoryError(ErrorCode.INPUT_INVALID, "pr: a verdict names the pull request number")
    return value


def _commit(value: Any) -> str:
    """The full 40-hex SHA, as the design schema and GitHub's `commit_id` require."""
    if not isinstance(value, str) or SHA.fullmatch(value) is None:
        raise FactoryError(ErrorCode.INPUT_INVALID, "sha: a verdict names the full 40-hex commit SHA")
    return value


def _verdict(value: Any) -> str:
    if value not in VERDICTS:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"verdict: {value!r} is not approve or send-back")
    return value


def _explanation(value: Any) -> ChangeExplanation | None:
    """What the PR changes, for the User; the runner checked its shape against the contract of the call."""
    if value is None:
        return None
    explanation = ChangeExplanation.from_document(value)
    problem = next(filter(None, map(raw_id_problem, explanation.texts())), None)
    if problem is not None:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"explanation: {problem}")
    return explanation


def _findings(value: Any) -> tuple[Finding, ...]:
    """Every finding in report order; `n` is the position, so the caller never numbers them itself."""
    if not isinstance(value, list):
        raise FactoryError(ErrorCode.INPUT_INVALID, "findings: a verdict carries a list of findings")
    return tuple(_finding(entry, number) for number, entry in enumerate(value, start=1))


def _finding(entry: Any, number: int) -> Finding:
    if not isinstance(entry, dict):
        raise FactoryError(ErrorCode.INPUT_INVALID, f"findings: finding {number} is not an object")
    path, line = _place(entry, number)
    return Finding(
        severity=_severity(entry.get("severity"), number),
        cites=_cited(entry.get("cites"), number),
        text=_said(entry.get("text"), number),
        path=path,
        line=line,
        breaking=_breaking(entry.get("breaking", False), number),
    )


def _place(entry: dict[str, Any], number: int) -> tuple[str | None, int | None]:
    """A finding's file and line: a line without a path is refused, because no line has a home."""
    path = entry.get("path")
    if path is not None and (not isinstance(path, str) or not path):
        raise FactoryError(ErrorCode.INPUT_INVALID, f"path: finding {number} names no file")
    line = entry.get("line")
    if line is not None and (not isinstance(line, int) or isinstance(line, bool) or line < 1):
        raise FactoryError(ErrorCode.INPUT_INVALID, f"line: finding {number} names no line number")
    if path is None and line is not None:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"path: finding {number} names a line but no path")
    return path, line


def _severity(value: Any, number: int) -> str:
    if value not in SEVERITIES:
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            f"severity: finding {number} names no severity of {', '.join(SEVERITIES)}",
        )
    return value


def _breaking(value: Any, number: int) -> bool:
    if not isinstance(value, bool):
        raise FactoryError(ErrorCode.INPUT_INVALID, f"breaking: finding {number} says neither true nor false")
    return value


def _cited(value: Any, number: int) -> str:
    """The citation is checked for its words by the rule; the call needs it to be a string at all."""
    if not isinstance(value, str):
        raise FactoryError(ErrorCode.INPUT_INVALID, f"cites: finding {number} names no citation")
    return _shown(value, "cites", number)


def _said(value: Any, number: int) -> str:
    if not isinstance(value, str) or not value:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"text: finding {number} says nothing")
    return _shown(value, "text", number)


def _shown(value: str, name: str, number: int) -> str:
    """A finding's words as the User reads them on the PR, with no raw record id."""
    problem = raw_id_problem(value)
    if problem is not None:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: finding {number}: {problem}")
    return value
