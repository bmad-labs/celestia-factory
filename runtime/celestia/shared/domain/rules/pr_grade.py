"""AD-16, FR-33: one PR Grade from results keyed by one SHA, so one input set has one answer.

Gold means nothing speaks against the merge: every check finished green, every Holdout Scenario passed at the SHA, the
Review Lead approved, no risk flag was raised, and every changed path is inside the Dev Agent's AD-23 row.
Silver names what to look at before the merge. `gold_approver` and `silver_approver` say who approves each of
them. Bronze of a Story PR sends it back to the Lab, because the SHA itself is not green. A `neutral` check passes only on the `quality-weakened` carrier: the other checks
gate, and a skipped or unfinished one proves nothing.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from celestia.shared.domain.entities.config import FactorySettings
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.quality_contract import GATE_CHECK, NEUTRAL, SUCCESS, WEAKENED_CHECK
from celestia.shared.domain.rules.review_packet import COMPLETED, holdout_results, newest_checks
from celestia.shared.domain.rules.review_verdict import APPROVE
from celestia.shared.domain.rules.risk_flags import RiskFlag
from celestia.shared.domain.types.github_objects import CheckRun

GOLD = "gold"
SILVER = "silver"
BRONZE = "bronze"
# A value of `gold_approver`, `silver_approver` and `bronze_approver`; the other one is `factory`.
USER = "user"

HOLDOUTS_FAILED = "holdouts"
REVIEW_NOT_APPROVED = "review"
PROTECTED_PATHS = "protected-paths"
STALE_BLUEPRINT = "stale-blueprint"
BLUEPRINT_CONFLICT = "blueprint-conflict"
PASS = "pass"


@dataclass(frozen=True)
class Grade:
    """One PR Grade: the name, and the Bronze checks or the Silver flags that produced it."""

    grade: str
    failed_checks: tuple[str, ...] = ()
    risk_flags: tuple[RiskFlag, ...] = ()


def pr_grade(
    checks: Iterable[CheckRun],
    holdouts: Iterable[Record],
    sha: str,
    verdict: str,
    flags: Iterable[RiskFlag],
    protected_paths: Iterable[str],
    changed_paths: Iterable[str] | None = None,
    drifted: tuple[str, ...] = (),
    blueprint_conflict: bool = False,
) -> Grade:
    """The grade of one SHA: Bronze on any failed evidence, else Silver on a flag, else Gold.

    Bronze keeps no risk flag and Silver keeps no failed check, so each grade carries one reason list.
    `changed_paths` is the PR's diff from its merge base; an empty one is Bronze, because there is nothing
    to review. `drifted` names the recorded Blueprint sections that moved, and any one makes Bronze.
    `blueprint_conflict` says that the Blueprint review at the SHA answers `conflicts`.
    """
    failed = _failed(
        checks, holdouts, sha, verdict, protected_paths, changed_paths, drifted, blueprint_conflict
    )
    if failed:
        return Grade(BRONZE, tuple(sorted(failed)))
    ranked = tuple(sorted(set(flags), key=lambda flag: (flag.flag, flag.path, flag.subject)))
    if ranked:
        return Grade(SILVER, risk_flags=ranked)
    return Grade(GOLD)


def user_approves(grade: str, settings: FactorySettings) -> bool:
    """Whether the User approves this grade. A Bronze Story PR never merges, so its callers ask nobody."""
    approvers = {
        GOLD: settings.gold_approver,
        SILVER: settings.silver_approver,
        BRONZE: settings.bronze_approver,
    }
    return approvers.get(grade) == USER


def _failed(
    checks: Iterable[CheckRun],
    holdouts: Iterable[Record],
    sha: str,
    verdict: str,
    protected_paths: Iterable[str],
    changed_paths: Iterable[str] | None,
    drifted: tuple[str, ...],
    blueprint_conflict: bool,
) -> list[str]:
    """Every Bronze cause, so one answer names all of them instead of hiding the second behind the first."""
    checked = newest_checks(checks)
    failed = [run.name for run in checked if run.name != GATE_CHECK and not _passed(run)]
    gates = tuple(run for run in checked if run.name == GATE_CHECK)
    # Every Factory `factory-quality` run must be green; only the newest attempt of each name counts.
    if not gates or any(not _passed(gate) for gate in gates):
        failed.append(GATE_CHECK)
    results = holdout_results(holdouts, sha)
    # Fail closed on no result: a Story whose Scenarios all went unrecorded proves nothing.
    all_passed = bool(results) and all(outcome.result == PASS for outcome in results.values())
    if not all_passed:
        failed.append(HOLDOUTS_FAILED)
    if verdict != APPROVE:
        failed.append(REVIEW_NOT_APPROVED)
    if changed_paths is not None and not tuple(changed_paths):
        failed.append(REVIEW_NOT_APPROVED)
    if tuple(protected_paths):
        failed.append(PROTECTED_PATHS)
    if drifted:
        failed.append(STALE_BLUEPRINT)
    if blueprint_conflict:
        failed.append(BLUEPRINT_CONFLICT)
    return failed


def _passed(run: CheckRun) -> bool:
    """Green means finished `success`; `neutral` passes only on the weakening carrier (AD-18)."""
    return run.status == COMPLETED and (
        run.conclusion == SUCCESS or (run.conclusion == NEUTRAL and run.name == WEAKENED_CHECK)
    )
