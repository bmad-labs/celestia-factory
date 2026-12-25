"""FR-32, D2 to D4: whether the inputs of a `staging` readiness grade are settled.

The Gold checks read two outside facts: the CI check runs of the graded SHA and the App Validator's
`holdout.result` records for that SHA. A grade waits until both are complete, because an early read would
report a drop that no merge caused. After `READINESS_SETTLE_WINDOW` the caller grades what exists; these
rules also name what was missing, for that warning.

Expected Holdout Scenario ids are the file-name stems under the layout's holdouts folder, without the
folder's own README. Names only: AD-10 forbids reading the file text here.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import PurePosixPath

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.quality_contract import GATE_CHECK
from celestia.shared.domain.types.github_objects import CheckRun

HOLDOUT_RESULT = "holdout.result"
STAGING_TARGET = "staging"
PASS = "pass"
COMPLETED = "completed"
SUCCESS = "success"
# AD-18: a weakening is a risk flag, never a gate. `quality_app.py` posts its carrier `neutral`, so a
# neutral run joins `success` in green; every other conclusion keeps Gold out.
GREEN_CONCLUSIONS = (SUCCESS, "neutral")
# The schema's scenarioId pattern; a file name with a space cannot be a scenario id, so it is skipped.
SCENARIO_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
# A README explains the folder. It holds no scenario, so no run can ever record a result for it.
README = "readme"


def scenario_ids(files: Iterable[str], folder: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The valid scenario ids and the stems the schema cannot hold, both sorted and unique.

    `files` and `folder`, the layout's holdouts folder, are relative to one root. An empty valid set is
    allowed: a repo with no Holdout Scenario passes the check (D4).
    """
    holdouts = PurePosixPath(folder)
    stems = (
        PurePosixPath(path).stem for path in files if PurePosixPath(path).parent.is_relative_to(holdouts)
    )
    names = tuple(stem for stem in stems if stem.lower() != README)
    valid = tuple(dict.fromkeys(sorted(name for name in names if SCENARIO_ID.fullmatch(name))))
    skipped = tuple(dict.fromkeys(sorted(name for name in names if not SCENARIO_ID.fullmatch(name))))
    return valid, skipped


def expected_scenarios(files: Iterable[str], folder: str) -> tuple[str, ...]:
    """The valid scenario ids only; `scenario_ids` also answers the skipped stems."""
    return scenario_ids(files, folder)[0]


def staging_results(records: Iterable[Record], sha: str) -> dict[str, str]:
    """The result of every `staging` run of this SHA, by scenario id; the newest record wins."""
    results: dict[str, str] = {}
    for record in records:
        if record.kind != HOLDOUT_RESULT:
            continue
        if record.fields.get("target") != STAGING_TARGET or record.fields.get("sha") != sha:
            continue
        scenario = record.fields.get("scenario_id")
        result = record.fields.get("result")
        if isinstance(scenario, str) and isinstance(result, str):
            results[scenario] = result
    return results


def all_results_present(expected: Sequence[str], results: Mapping[str, str]) -> bool:
    """Every expected scenario has one result for the SHA; extra results are ignored."""
    return all(scenario in results for scenario in expected)


def holdouts_pass(expected: Sequence[str], results: Mapping[str, str]) -> bool:
    """Every expected scenario has a result and every one of those passed; an empty set passes."""
    return all_results_present(expected, results) and all(results[scenario] == PASS for scenario in expected)


def newest_runs(checks: Sequence[CheckRun]) -> tuple[CheckRun, ...]:
    """One run per name: a known id beats an unknown one, and the highest known id is newest.

    GitHub guarantees no order and keeps a superseded run. An older answer without an id cannot displace
    a run whose id GitHub named; among runs with no id, the last listed wins because nothing else orders them.
    """
    latest: dict[str, CheckRun] = {}
    for run in checks:
        current = latest.get(run.name)
        if current is None or _is_newer(run, current):
            latest[run.name] = run
    return tuple(latest.values())


def _is_newer(candidate: CheckRun, current: CheckRun) -> bool:
    """Whether a candidate run replaces the one kept: a known id beats an unknown one."""
    if candidate.id is None:
        return current.id is None
    return current.id is None or candidate.id >= current.id


def checks_settled(checks: Sequence[CheckRun]) -> bool:
    """At least one run exists and every newest run has finished; a run still running is not a failure."""
    return bool(checks) and all(run.status == COMPLETED for run in newest_runs(checks))


def ci_green(checks: Sequence[CheckRun]) -> bool:
    """D3, AD-18: the gate ran; every newest run finished and every conclusion is `success` or `neutral`.

    The `quality-weakened` carrier is neutral, so it never makes a PR unreviewable; it also cannot stand
    alone: a repo whose gate never posted is not green.
    """
    newest = newest_runs(checks)
    return (
        checks_settled(checks)
        and any(run.name == GATE_CHECK for run in newest)
        and all(run.conclusion in GREEN_CONCLUSIONS for run in newest)
    )


def unsettled_reason(
    expected: Sequence[str], results: Mapping[str, str], checks: Sequence[CheckRun]
) -> str | None:
    """What still waits, in one line for the settle-window warning; None when both facts are complete."""
    missing = [scenario for scenario in expected if scenario not in results]
    reasons: list[str] = []
    if missing:
        reasons.append(f"no result for {', '.join(missing)}")
    newest = newest_runs(checks or ())
    if not any(run.name == GATE_CHECK for run in newest):
        reasons.append(f"{GATE_CHECK} not posted")
    else:
        running = [run.name for run in newest if run.status != COMPLETED]
        if running:
            reasons.append(f"{', '.join(running)} not complete")
    return "; ".join(reasons) or None
