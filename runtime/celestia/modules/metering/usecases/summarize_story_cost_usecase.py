import logging
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from celestia.modules.metering.models.requests.summarize_story_cost_request import (
    SummarizeStoryCostRequest,
)
from celestia.modules.metering.models.responses.cost_presenter import CostPresenter
from celestia.modules.metering.usecases.cost_inputs import (
    SHARED_OVERHEAD_ROLES,
    SessionStart,
    first_started,
    newest_starts,
    session_starts,
    story_sessions,
)
from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.apis.transcript_api import TranscriptApi
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.meter import moment_of
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.change_size import ChangeSize, change_size
from celestia.shared.domain.rules.cost_windows import session_cost
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.review_split import open_reviews, review_share, story_of_prompt
from celestia.shared.domain.rules.shared_overhead import StoryMove, active_on_day, split_overhead
from celestia.utils.factory_error import FactoryError

BUDGET = "budget.json"
COST = "cost"
COST_READING = "cost.reading"
COST_SUMMARY = "cost.summary"
RUN_STATES = "runs/*/state.jsonl"
RUNNER = "runner"
MERGED = "merged"
SHORT_SHA = 12
PLACES = 4
SHARED_ROLES = frozenset(role.value for role in SHARED_OVERHEAD_ROLES)

logger = logging.getLogger(__name__)


class SummarizeStoryCostUseCase:
    """AD-13, FR-23: the one `cost.summary` of a merged Story, keyed by the Story.

    The summary is what the Operations Director compares: cost per Role, the shared overhead the Story's
    days carried, the total, the rounds it used, the Profile of each Role, the size of the change and the
    Story kind. A Story whose readings do not exist writes nothing, and a read that fails logs rather
    than refuses a merge that already landed.
    """

    def __init__(
        self,
        records: RecordRepository,
        snapshots: SnapshotRepository,
        git: GitApi,
        gate: Path,
        plan: PlanRepository,
        transcripts: TranscriptApi,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._snapshots = snapshots
        self._git = git
        self._gate = gate
        self._plan = plan
        self._transcripts = transcripts
        self._now = now

    def execute(self, request: SummarizeStoryCostRequest) -> CostPresenter:
        path = record_source(COST, story_id=request.story_id) or ""
        request_id = f"runner:cost-summary:{request.story_id}"
        earlier = self._records.find_by_request_id(path, request_id)
        if earlier is not None:
            return CostPresenter(
                request.story_id, MERGED, earlier.id, len(earlier.fields.get("by_role") or ())
            )
        readings = [record for record in self._records.records(path) if record.kind == COST_READING]
        if not readings:
            logger.warning("%s: no cost reading; no cost summary this merge", request.story_id)
            return CostPresenter(request.story_id, MERGED)
        story = self._story(request.story_id)
        if story is None:
            return CostPresenter(request.story_id, MERGED)
        logs = self._logs()
        moves = self._moves(logs)
        all_starts = session_starts(self._records)
        starts = newest_starts(all_starts)
        run = self._run(logs, request.story_id)
        by_role = self._by_role(request.story_id, readings, starts, first_started(all_starts), moves, logs)
        overhead = self._overhead(request.story_id, moves)
        size = self._size(run.sha)
        fields = {
            "story_id": request.story_id,
            "total_usd": round(sum(by_role.values()) + overhead, PLACES),
            "by_role": by_role,
            "shared_overhead_usd": overhead,
            "lab_loops": run.lab_loop,
            "review_cycles": run.review_cycle,
            "profiles": self._profiles(starts, by_role, request.story_id, run.lab_id),
            "changed_lines": size.lines,
            "changed_files": size.files,
            "story_kind": story.kind,
        }
        record = self._records.append(
            path, Record.create(RUNNER, COST_SUMMARY, request_id, fields, self._now())
        )
        return CostPresenter(request.story_id, MERGED, record.id, len(readings))

    def _by_role(
        self,
        story_id: str,
        readings: Sequence[Record],
        starts: Sequence[SessionStart],
        started: Mapping[str, datetime],
        moves: Mapping[str, Sequence[StoryMove]],
        logs: Mapping[str, Sequence[Record]],
    ) -> dict[str, float]:
        """Each Role's cost of this Story; the Review Lead's steps are split as its reviews overlap."""
        sequences, moments = self._sequences(readings)
        known = {start.session_id: start for start in starts}
        story_first = min(
            (moment for seen in moments.values() for moment in seen),
            default=None,
        )
        by_role: dict[str, float] = {}
        review_steps: list[tuple[Sequence[float], Sequence[datetime]]] = []
        for session_id, values in sequences.items():
            start = known.get(session_id)
            if start is None or start.role is None:
                continue
            if start.role is Role.REVIEW_LEAD:
                review_steps.append((values, moments.get(session_id, ())))
                continue
            cost = session_cost(values, starts_at_zero=self._from_zero(started.get(session_id), story_first))
            by_role[start.role.value] = round(by_role.get(start.role.value, 0.0) + cost, PLACES)
        if review_steps:
            share = self._review_cost(story_id, review_steps, starts, moves, logs)
            if share:
                by_role[Role.REVIEW_LEAD.value] = round(
                    by_role.get(Role.REVIEW_LEAD.value, 0.0) + share, PLACES
                )
        return dict(sorted(by_role.items()))

    def _review_cost(
        self,
        story_id: str,
        steps: Sequence[tuple[Sequence[float], Sequence[datetime]]],
        starts: Sequence[SessionStart],
        moves: Mapping[str, Sequence[StoryMove]],
        logs: Mapping[str, Sequence[Record]],
    ) -> float:
        """Each Review Lead step, split only by the Stories whose review was open across it.

        A step with no open review is the Story's own: the Review Lead worked on the Story whose move
        took that reading. A step another Story's review covers belongs to that Story, never to this one.
        """
        tokens = self._reviewer_tokens(starts, moves, logs)
        total = 0.0
        for values, seen in steps:
            if len(seen) != len(values):
                total += sum(max(0.0, values[index] - values[index - 1]) for index in range(1, len(values)))
                continue
            for index in range(1, len(values)):
                delta = values[index] - values[index - 1]
                if delta > 0:
                    total += self._step_share(story_id, delta, seen[index - 1], seen[index], tokens, moves)
        return round(total, PLACES)

    def _step_share(
        self,
        story_id: str,
        delta_usd: float,
        begins: datetime,
        ends: datetime,
        tokens: Mapping[str, int],
        moves: Mapping[str, Sequence[StoryMove]],
    ) -> float:
        """The Story's part of one step: whole when no review was open, else its split share."""
        overlaps = open_reviews(moves, (begins, ends))
        if not overlaps:
            return delta_usd
        if story_id not in overlaps:
            return 0.0
        return review_share(delta_usd, story_id, tokens, overlaps)

    def _sequences(
        self, readings: Sequence[Record]
    ) -> tuple[dict[str, list[float]], dict[str, list[datetime]]]:
        """Each session's cumulative readings and the moments they were taken, in log order."""
        sequences: dict[str, list[float]] = {}
        moments: dict[str, list[datetime]] = {}
        for record in readings:
            moment = moment_of(record.time)
            for entry in record.fields.get("readings") or ():
                session_id = entry.get("session_id")
                cost_usd = entry.get("cost_usd")
                if not isinstance(session_id, str) or isinstance(cost_usd, bool):
                    continue
                if not isinstance(cost_usd, int | float):
                    continue
                sequences.setdefault(session_id, []).append(float(cost_usd))
                if moment is not None:
                    moments.setdefault(session_id, []).append(moment)
        return sequences, moments

    def _from_zero(self, first: datetime | None, story_first: datetime | None) -> bool:
        """True when the session began after the Story's first reading, so it cost $0 before it.

        The compare is against the Story's own first reading, not the session's: a session first read
        mid-Story began at $0 then. A resumed session keeps its id and its counter, so its first start
        is the one that decides, and it is never a new one.
        """
        if first is None or story_first is None:
            return False
        return first > story_first

    def _reviewer_tokens(
        self,
        starts: Sequence[SessionStart],
        moves: Mapping[str, Sequence[StoryMove]],
        logs: Mapping[str, Sequence[Record]],
    ) -> dict[str, int]:
        """The input tokens each Story's reviewer subagent read; empty when a transcript is unreadable."""
        shas = {story_id: run.sha[:SHORT_SHA] for story_id in moves if (run := self._run(logs, story_id)).sha}
        tokens: dict[str, int] = {}
        for start in starts:
            if start.role is not Role.REVIEW_LEAD or start.transcript is None:
                continue
            try:
                usages = self._transcripts.subagents(start.transcript)
            except OSError as error:
                logger.warning("the review transcript %s did not read: %r", start.transcript, error)
                return {}
            for usage in usages:
                story_id = story_of_prompt(usage.prompt, tuple(moves), shas)
                if story_id is not None:
                    tokens[story_id] = tokens.get(story_id, 0) + usage.input_tokens
        return tokens

    def _overhead(self, story_id: str, moves: Mapping[str, Sequence[StoryMove]]) -> float:
        """The Story's share of each active day's shared-Agent cost, from `budget.json.history`.

        A closed day reads its final entry and the Stories that were active across the whole day. Today's
        share is frozen at the summary's own `now`: the Stories running at midnight plus those with a move
        so far, against the day total written so far. Two summaries of one day read one entry each, so
        their shares add up to that day's total instead of each taking the whole of it.
        """
        budget = self._budget()
        history = budget.history if budget is not None else {}
        if not history:
            return 0.0
        now = self._now()
        today = now.astimezone().date().isoformat()
        share = 0.0
        for day in self._days(moves.get(story_id, ()), history, now):
            start = _day_start(day)
            end = now if day == today else start + timedelta(days=1)
            total = _shared_total(history[day])
            share += split_overhead(total, active_on_day(moves, start, end)).get(story_id, 0.0)
        return round(share, PLACES)

    def _days(
        self,
        moves: Sequence[StoryMove],
        history: Mapping[str, Mapping[str, float]],
        now: datetime,
    ) -> list[str]:
        """Each local date this Story was active and `budget.json` kept a day for."""
        if not moves:
            return []
        first = min(move.moment for move in moves).astimezone().date()
        last = max(max(move.moment for move in moves), now).astimezone().date()
        return [
            day.isoformat()
            for day in (first + timedelta(days=offset) for offset in range((last - first).days + 1))
            if day.isoformat() in history
        ]

    def _profiles(
        self,
        starts: Sequence[SessionStart],
        by_role: Mapping[str, float],
        story_id: str,
        lab_id: str | None,
    ) -> dict[str, str]:
        """The Profile each Role that worked on this Story last launched with.

        Another Lab's Dev Agent, or a Review Lead session from another Story's review, is not this
        Story's Profile: only its own sessions answer.
        """
        mine = story_sessions(starts, story_id, lab_id)
        profiles = {}
        for role in by_role:
            latest = next(
                (
                    start
                    for start in reversed(mine)
                    if start.role is not None and start.role.value == role and start.model
                ),
                None,
            )
            if latest is not None:
                profiles[role] = latest.profile()
        return profiles

    def _size(self, sha: str | None) -> ChangeSize:
        """The change the Story brought, from the commit its branch grew from; a failed read is 0."""
        if not sha:
            return ChangeSize(0, 0)
        try:
            base = self._git.merge_base(self._gate, REMOTE_STAGING_BRANCH, sha) or REMOTE_STAGING_BRANCH
            paths = self._git.changed_paths(self._gate, base, sha)
            return change_size(self._git.diff(self._gate, base, sha), paths)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the change size did not read: %r", sha, error)
            return ChangeSize(0, 0)

    def _logs(self) -> dict[str, list[Record]]:
        """Every Story's run-state records, keyed by Story id."""
        logs: dict[str, list[Record]] = {}
        try:
            paths = self._records.log_paths(RUN_STATES)
        except (FactoryError, OSError) as error:
            logger.warning("the run state logs did not list: %r", error)
            return logs
        for path in paths:
            story_id = path.split("/")[1]
            try:
                logs[story_id] = self._records.records(path)
            except (FactoryError, OSError) as error:
                logger.warning("%s did not read: %r", path, error)
        return logs

    def _moves(self, logs: Mapping[str, Sequence[Record]]) -> dict[str, list[StoryMove]]:
        """Each Story's run-state changes with their moments, for the day and overlap rules."""
        moves: dict[str, list[StoryMove]] = {}
        for story_id, records in logs.items():
            moves[story_id] = [
                StoryMove(moment, str(record.fields.get("to")))
                for record in records
                if (moment := moment_of(record.time)) is not None
            ]
        return moves

    def _run(self, logs: Mapping[str, Sequence[Record]], story_id: str) -> Run:
        return Run.from_records(logs.get(story_id, ()))

    def _story(self, story_id: str) -> Story | None:
        try:
            return self._plan.story(story_id)
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("%s: the plan did not answer its kind; no cost summary: %r", story_id, error)
            return None

    def _budget(self) -> Budget | None:
        try:
            return Budget.from_document(self._snapshots.read(BUDGET))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read; no overhead share: %r", BUDGET, error)
            return None


def _shared_total(by_role: Mapping[str, float]) -> float:
    """The day's shared-Agent cost: the four Roles that work for every Story at once."""
    return round(sum(spent for role, spent in by_role.items() if role in SHARED_ROLES), PLACES)


def _day_start(day: str) -> datetime:
    """Local midnight of a `budget.json` day, which is the meter pass's own day boundary."""
    return datetime.combine(date.fromisoformat(day), time.min).astimezone()
