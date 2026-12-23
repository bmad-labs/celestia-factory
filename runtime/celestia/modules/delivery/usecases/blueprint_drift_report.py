"""AD-19: read the Blueprint drift at one commit, and keep `blueprint:drift` in step with it.

Both the `main` → `staging` sync and a merged Plan PR ask the same question, so they share one read
and one health write. An absent plan is not a tree with no drift: the read answers None and writes
nothing. A plan or document that is present but does not read raises `PLAN_INVALID`.
"""

import hashlib
import logging
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.rules.blueprint_drift import DRIFT_KEY, Drift, blueprint_drift, section_hashes
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)
UNREADABLE = "the plan at staging could not be read; request the grade again"
DRIFT_UNREADABLE = "blueprint:drift:unreadable"


def drift_at(git: GitApi, plan: PlanRepository, root: Path, ref: str, plan_index: str) -> tuple[Drift, ...]:
    """The drift at `ref`; an absent plan answers no drift, and a failed read raises.

    `plan_index` is the layout's `factory-plan.yaml` path.

    A document `ref` does not hold counts as drifted: the Story names a section a reader cannot find.
    A plan or document that is in the tree but does not read raises `PLAN_INVALID`, so the caller
    writes no drift that it cannot prove.
    """
    tree = git.ls_tree(root, ref)
    text = git.file_at(root, ref, plan_index)
    if text is None:
        if plan_index in tree:
            raise FactoryError(ErrorCode.PLAN_INVALID, UNREADABLE)
        logger.warning("%s at %s is absent; a repo with no plan has no drift", plan_index, ref)
        return ()
    if not text.strip():
        raise FactoryError(ErrorCode.PLAN_INVALID, UNREADABLE)
    stories = plan.entries(text)[1]
    refs = [ref_entry for story in stories for ref_entry in story.blueprint_refs]
    docs = {}
    for doc in dict.fromkeys(entry.doc for entry in refs):
        content = git.file_at(root, ref, doc)
        if content is not None:
            docs[doc] = content
        elif doc in tree:
            raise FactoryError(ErrorCode.PLAN_INVALID, f"{doc} at {ref} could not be read")
    return blueprint_drift(stories, section_hashes(docs, refs))


def read_drift(
    git: GitApi,
    plan: PlanRepository,
    health: HealthProblemRepository,
    root: Path,
    ref: str,
    now: datetime,
    plan_index: str,
) -> tuple[Drift, ...] | None:
    """`drift_at` with one owner for the unreadable key: a clean or absent read closes it.

    A read that raises opens `blueprint:drift:unreadable` and answers None; the last `blueprint:drift`
    stays as it was. An absent plan is not a fault: it closes the unreadable key and opens nothing.
    """
    try:
        drift = drift_at(git, plan, root, ref, plan_index)
    except (FactoryError, OSError) as error:
        logger.warning("the Blueprint drift at %s did not read: %r", ref, error)
        health.add(DRIFT_UNREADABLE, f"the Blueprint drift did not read: {error}", now)
        return None
    health.remove(DRIFT_UNREADABLE)
    return drift


def reconcile_drift(health: HealthProblemRepository, drift: tuple[Drift, ...], now: datetime) -> None:
    """One open `blueprint:drift` problem naming each affected Story, or none when nothing moved."""
    if not drift:
        health.remove(DRIFT_KEY)
        return
    message = "; ".join(f"{entry.story_id} {', '.join(entry.sections)}" for entry in drift)
    health.add(DRIFT_KEY, message, now)


def sections_digest(sections: Iterable[str]) -> str:
    """12 hex characters of the sorted section list, so one changed set has one identity."""
    text = "\n".join(sorted(sections))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
