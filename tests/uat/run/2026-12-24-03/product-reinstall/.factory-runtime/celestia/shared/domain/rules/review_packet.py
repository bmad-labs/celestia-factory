"""AD-21, FR-9: the facts a review may stand on, and the one refusal that stops a weak review.

The gate is `CF304` on a `validating → reviewing` move. It passes only when CI is green at the SHA under
review, the App Validator took that same SHA and recorded at least one proven fact on it, and no fact
failed. A Story no Holdout Scenario covers proves its acceptance criteria instead, and either kind of
record counts. `skipped` does not pass this gate: a Story reviews on what the Validator proved, not on a
gate GitHub chose not to run. The packet it hands the Review Lead holds one line per check and one line
per Scenario or criterion: ids and results, never Scenario text, a Lab Diary or a Lab note (AD-10).

CI here is the Factory's own checks. The jobs of the repo's workflows are in the packet but not in the gate:
one can be red for a cause outside the Story, so the reviewer judges them.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.types.github_objects import CheckRun

GATE_CHECK = "factory-quality"
NO_SCENARIO = "(no Holdout Scenario or criterion result ran at this SHA)"
NO_REPO_CHECK = "(no job of the repo's own workflows ran at this SHA)"
HOLDOUT_RESULT = "holdout.result"
COMPLETED = "completed"
PASS = "pass"
# What this gate reads as green: a skipped run proves nothing, so it is not a pass here.
REVIEW_PASSING = ("success", "neutral")
SHORT_SHA = 7
# `CF304` is one sentence a reader acts on; six red checks must not grow it past the DM item's own cap.
REFUSAL_LIMIT = 4000
# One check line keeps its head and its tail: a 64 KB single-line summary must still name the check and
# carry the output at both ends, while the whole refusal stays inside REFUSAL_LIMIT.
LINE_HEAD_CHARS = 200
LINE_TAIL_CHARS = 800


@dataclass(frozen=True)
class HoldoutOutcome:
    """One proven fact at a SHA: its id, whether that id is a criterion, and its result."""

    key: str
    criterion: bool
    result: str


def review_refusal(
    checks: Iterable[CheckRun], holdouts: Iterable[Record], sha: str, validated_sha: str | None
) -> str | None:
    """The detail `CF304` names, cut at the item's own limit, or None when this SHA is ready for review."""
    refusal = _refusal(checks, holdouts, sha, validated_sha)
    return None if refusal is None else refusal[:REFUSAL_LIMIT]


def _refusal(
    checks: Iterable[CheckRun], holdouts: Iterable[Record], sha: str, validated_sha: str | None
) -> str | None:
    """The whole refusal, before the cap.

    The SHA question comes first: a review of another commit is not a review of this PR, and a run whose
    App Validator recorded no SHA cannot prove it looked at anything. A failed fact is named as the
    Scenario or the criterion it was, so the Validator knows what to run again.
    """
    short = _short(sha)
    if validated_sha is None:
        return "the App Validator validated no SHA for this Story; take it to `validating` with the PR SHA"
    if validated_sha != sha:
        return f"the App Validator validated `{_short(validated_sha)}`, not `{short}`; review the SHA it validated"
    checked = newest_checks(checks)
    if not checked:
        return f"no check ran at `{short}`"
    if not _all_review_checks_passed(checked):
        prefix = f"{GATE_CHECK} is not green at `{short}`: "
        return prefix + _not_passing(checked, REFUSAL_LIMIT - len(prefix))
    results = holdout_results(holdouts, sha)
    if not results:
        return (
            f"no Holdout or criterion result ran at `{short}`; record the Holdout or criterion result "
            "your Story needs"
        )
    failed = sorted(key for key, outcome in results.items() if outcome.result != PASS)
    if failed:
        named = ", ".join(_holdout_name(results[key]) for key in failed)
        return f"{named} failed at `{short}`"
    return None


def newest_checks(checks: Iterable[CheckRun]) -> tuple[CheckRun, ...]:
    """One run per check name: the newest attempt, by the highest GitHub id; a missing id is oldest.

    GitHub lists a superseded attempt beside its retry, so an old red run must not block a green one.
    """
    newest: dict[str, CheckRun] = {}
    for run in checks:
        current = newest.get(run.name)
        if current is None or _attempt(run) >= _attempt(current):
            newest[run.name] = run
    return tuple(newest.values())


def _attempt(run: CheckRun) -> int:
    return run.id if run.id is not None else -1


def _all_review_checks_passed(checks: Iterable[CheckRun]) -> bool:
    """True when every check finished green; `skipped` is not green for a review."""
    return all(run.status == COMPLETED and run.conclusion in REVIEW_PASSING for run in checks)


def review_packet(
    sha: str, checks: Iterable[CheckRun], holdouts: Iterable[Record], repo_checks: Iterable[CheckRun]
) -> str:
    """The review input: every check of `sha` and every Scenario result at it, in name and id order."""
    short = _short(sha)
    lines = [f"## CI at {short}"]
    lines += [_check_line(run) for run in sorted(newest_checks(checks), key=lambda run: run.name)]
    lines += ["", f"## Repo checks at {short} (the gate does not read them)"]
    repo_runs = sorted(newest_checks(repo_checks), key=lambda run: run.name)
    lines += [_repo_check_line(run) for run in repo_runs] or [NO_REPO_CHECK]
    lines += ["", f"## Holdout Scenarios at {short}"]
    results = holdout_results(holdouts, sha)
    if results:
        lines += [f"{_packet_name(results[key])}: {results[key].result}" for key in sorted(results)]
    else:
        lines.append(NO_SCENARIO)
    return "\n".join(lines)


def _not_passing(checks: Iterable[CheckRun], limit: int) -> str:
    """Each check that did not finish or did not pass, with the fact that stopped the gate.

    A failed check carries its summary and output tail, so the refusal names the cause instead of only
    the check's name. When the lines do not fit the one-sentence limit, the cut names how many checks
    were left out.
    """
    lines = [
        _failure_line(run)
        for run in checks
        if run.status != COMPLETED or run.conclusion not in REVIEW_PASSING
    ]
    for kept in range(len(lines), -1, -1):
        dropped = len(lines) - kept
        text = ", ".join(lines[:kept])
        marker = f"… and {dropped} more check{'s' if dropped != 1 else ''}" if dropped else ""
        candidate = f"{text} {marker}" if text and marker else (marker or text)
        if len(candidate) <= limit:
            return candidate
    return f"… and {len(lines)} more check{'s' if len(lines) != 1 else ''}"


def _failure_line(run: CheckRun) -> str:
    """`<name>: <conclusion> — <summary or tail>`, cut to its head and its tail when it is too long.

    The check name sits in the head, and the tail keeps the last output lines, so a single 64 KB line
    still says which check failed and what it printed.
    """
    line = _check_line(run)
    tail = (run.summary or "").strip()
    return _cut_line(f"{line} — {tail}" if tail else line)


def _cut_line(text: str) -> str:
    """The first LINE_HEAD_CHARS and the last LINE_TAIL_CHARS of one long line, with an ellipsis."""
    if len(text) <= LINE_HEAD_CHARS + LINE_TAIL_CHARS + 1:
        return text
    return f"{text[:LINE_HEAD_CHARS]}…{text[-LINE_TAIL_CHARS:]}"


def _check_line(run: CheckRun) -> str:
    """`<name>: <conclusion>`, or `<name>: <status>` while the check has not finished."""
    if run.status != COMPLETED:
        return f"{run.name}: {run.status}"
    return f"{run.name}: {run.conclusion or run.status}"


def _repo_check_line(run: CheckRun) -> str:
    """The check line; a skipped job says that it proves nothing, so nobody reads it as a pass."""
    line = _check_line(run)
    return f"{line} (did not run, proves nothing)" if run.conclusion == "skipped" else line


def holdout_results(holdouts: Iterable[Record], sha: str) -> dict[tuple[bool, str], HoldoutOutcome]:
    """The last result of each Scenario or criterion at `sha`; another SHA is not this review's.

    A record names exactly one of `scenario_id` and `criterion`; its id keys the answer and its kind
    decides how the packet and the refusal name it. The kind is part of the key, so a Scenario and a
    criterion that share an id stay apart instead of masking each other. A rerun after
    `fail → claimed → building` appends a second record for the same id, and the last one wins, because
    that is what the Validator proved in the end.
    """
    results: dict[tuple[bool, str], HoldoutOutcome] = {}
    for record in holdouts:
        if record.kind != HOLDOUT_RESULT or record.fields.get("sha") != sha:
            continue
        result = record.fields.get("result")
        if not isinstance(result, str):
            continue
        scenario, criterion = record.fields.get("scenario_id"), record.fields.get("criterion")
        if isinstance(scenario, str):
            results[(False, scenario)] = HoldoutOutcome(scenario, False, result)
        elif isinstance(criterion, str):
            results[(True, criterion)] = HoldoutOutcome(criterion, True, result)
    return results


def _packet_name(outcome: HoldoutOutcome) -> str:
    """The packet's label: a Scenario keeps its id; a criterion says that it is one."""
    return f"criterion {outcome.key}" if outcome.criterion else outcome.key


def _holdout_name(outcome: HoldoutOutcome) -> str:
    """The refusal's label for a failed fact: `Holdout Scenario X` or `Holdout criterion X`."""
    return f"Holdout criterion {outcome.key}" if outcome.criterion else f"Holdout Scenario {outcome.key}"


def _short(sha: str) -> str:
    return sha[:SHORT_SHA]
