"""AD-21, FR-9: the facts a review may stand on, and the one refusal that stops a weak review.

The gate is `CF304` on a `validating → reviewing` move. It passes only when CI is green at the SHA under
review, the App Validator took that same SHA and recorded at least one Holdout Scenario result on it, and
no Scenario failed. `skipped` does not pass this gate: a Story reviews on what the Validator proved, not
on a gate GitHub chose not to run. The packet it hands the Review Lead holds one line per check and one
line per Scenario: ids and results, never Scenario text, a Lab Diary or a Lab note (AD-10).
"""

from collections.abc import Iterable

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.types.github_objects import CheckRun

GATE_CHECK = "factory-quality"
NO_SCENARIO = "(no Holdout Scenario ran at this SHA)"
HOLDOUT_RESULT = "holdout.result"
COMPLETED = "completed"
PASS = "pass"
# What this gate reads as green: a skipped run proves nothing, so it is not a pass here.
REVIEW_PASSING = ("success", "neutral")
SHORT_SHA = 7


def review_refusal(
    checks: Iterable[CheckRun], holdouts: Iterable[Record], sha: str, validated_sha: str | None
) -> str | None:
    """The detail `CF304` names, or None when this SHA is ready for review.

    The SHA question comes first: a review of another commit is not a review of this PR, and a run whose
    App Validator recorded no SHA cannot prove it looked at anything.
    """
    short = _short(sha)
    if validated_sha is None:
        return "the App Validator validated no SHA for this Story; take it to `validating` with the PR SHA"
    if validated_sha != sha:
        return f"the App Validator validated `{_short(validated_sha)}`, not `{short}`; review the SHA it validated"
    checked = tuple(checks)
    if not checked:
        return f"no check ran at `{short}`"
    if not _all_review_checks_passed(checked):
        return f"{GATE_CHECK} is not green at `{short}`: {_not_passing(checked)}"
    results = holdout_results(holdouts, sha)
    if not results:
        return f"no Holdout Scenario ran at `{short}`; the App Validator proved nothing about this Story"
    failed = sorted(scenario for scenario, result in results.items() if result != PASS)
    if failed:
        return f"Holdout Scenario {', '.join(failed)} failed at `{short}`"
    return None


def _all_review_checks_passed(checks: Iterable[CheckRun]) -> bool:
    """True when every check finished green; `skipped` is not green for a review."""
    return all(run.status == COMPLETED and run.conclusion in REVIEW_PASSING for run in checks)


def review_packet(sha: str, checks: Iterable[CheckRun], holdouts: Iterable[Record]) -> str:
    """The review input: every check of `sha` and every Scenario result at it, in name and id order."""
    short = _short(sha)
    lines = [f"## CI at {short}"]
    lines += [_check_line(run) for run in sorted(checks, key=lambda run: run.name)]
    lines += ["", f"## Holdout Scenarios at {short}"]
    results = holdout_results(holdouts, sha)
    if results:
        lines += [f"{scenario}: {results[scenario]}" for scenario in sorted(results)]
    else:
        lines.append(NO_SCENARIO)
    return "\n".join(lines)


def _not_passing(checks: Iterable[CheckRun]) -> str:
    """Each check that did not finish or did not pass, with the fact that stopped the gate."""
    return ", ".join(
        _check_line(run) for run in checks if run.status != COMPLETED or run.conclusion not in REVIEW_PASSING
    )


def _check_line(run: CheckRun) -> str:
    """`<name>: <conclusion>`, or `<name>: <status>` while the check has not finished."""
    if run.status != COMPLETED:
        return f"{run.name}: {run.status}"
    return f"{run.name}: {run.conclusion or run.status}"


def holdout_results(holdouts: Iterable[Record], sha: str) -> dict[str, str]:
    """The last result of each Scenario at `sha`; a result for another SHA is not this review's.

    A rerun after `fail → claimed → building` appends a second record for the same id, and the last one
    wins, because that is what the Validator proved in the end.
    """
    results: dict[str, str] = {}
    for record in holdouts:
        if record.kind != HOLDOUT_RESULT or record.fields.get("sha") != sha:
            continue
        scenario, result = record.fields.get("scenario_id"), record.fields.get("result")
        if isinstance(scenario, str) and isinstance(result, str):
            results[scenario] = result
    return results


def _short(sha: str) -> str:
    return sha[:SHORT_SHA]
