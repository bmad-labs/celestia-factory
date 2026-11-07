from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from celestia.modules.metering.models.requests.summarize_story_cost_request import (
    SummarizeStoryCostRequest,
)
from celestia.modules.metering.usecases.summarize_story_cost_usecase import (
    SummarizeStoryCostUseCase,
)
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.apis.transcript_api import SubagentUsage
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.story import BlueprintRef, Story
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

NOW = datetime(2026, 11, 7, 9, 0, tzinfo=UTC)
TODAY = NOW.astimezone().date().isoformat()
STORY = "7-1"
OTHER = "7-2"
LAB = "lab-1"
DEV = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
VALIDATOR = "7a2b3c4d-5e6f-4a7b-9c8d-0e1f2a3b4c5d"
REVIEW_LEAD = "8b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e"
SHA = "9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e"
DIFF = "--- a/src/a.py\n+++ b/src/a.py\n+one\n+two\n-removed\n+three\n"


@dataclass
class FakeGit:
    """The branch point, the changed paths and the diff text the change-size read asks for."""

    base: str | None = "base"
    paths: tuple = ("src/a.py", "src/b.py", "src/a.py")
    text: str = DIFF

    def merge_base(self, path, base, head):
        return self.base

    def changed_paths(self, path, base, head):
        return self.paths

    def diff(self, path, base, head, paths=()):
        return self.text


@dataclass
class FakeSnapshots:
    documents: dict = field(default_factory=dict)

    def read(self, name):
        return self.documents.get(name)

    def replace(self, name, document):
        self.documents[name] = dict(document)


@dataclass
class FakeTranscripts:
    """The reviewer subagents of the Review Lead session; `error` makes the read fail."""

    usages: tuple = ()
    error: Exception | None = None

    def subagents(self, transcript):
        if self.error is not None:
            raise self.error
        return self.usages


@dataclass
class FakePlan:
    kind: str = "feature"

    def story(self, story_id):
        return Story(
            id=story_id,
            unit="epic-7",
            title="Cost of every finished Story",
            kind=self.kind,
            depends_on=(),
            touches=("runtime/**",),
            blueprint_refs=(BlueprintRef("doc.md", "story-7-1", SHA),),
            order=1,
            spec_file=None,
        )


def _records(tmp_path):
    return JsonlRecordRepository(
        tmp_path / "factory", FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )


def _started(
    agent_id,
    session_id,
    story_id=None,
    model="claude-sonnet-5-5",
    window=500000,
    key=None,
    moment=None,
):
    fields = {
        "agent_id": agent_id,
        "session_id": session_id,
        "resumed": False,
        "display_name": agent_id,
        "cwd": f"/home/work/{agent_id}",
        "model": model,
        "effort": "high",
        "autocompact_window": window,
        "runtime_sha": SHA,
        "transcript": f"/home/claude/projects/x/{session_id}.jsonl",
    }
    if story_id is not None:
        fields["story_id"] = story_id
    return Record.create(
        "runner",
        "session.started",
        key or f"runner:start:{session_id}",
        fields,
        moment or NOW - timedelta(hours=4),
    )


def _seed_sessions(records):
    records.append(f"labs/{LAB}/agents/{LAB}-dev/sessions.jsonl", _started(f"{LAB}-dev", DEV, story_id=STORY))
    records.append(
        f"labs/{LAB}/agents/{LAB}-validator/sessions.jsonl", _started(f"{LAB}-validator", VALIDATOR)
    )
    records.append("agents/review-lead/sessions.jsonl", _started("review-lead", REVIEW_LEAD))


def _seed_move(records, story_id, state, lab_id=LAB, sha=SHA, agent="lab-1-dev", moment=NOW):
    records.append(
        f"runs/{story_id}/state.jsonl",
        Record.create(
            agent,
            "run.state-changed",
            f"seed:{story_id}:{state}:{int(moment.timestamp())}",
            {"story_id": story_id, "from": None, "to": state, "lab_id": lab_id, "sha": sha},
            moment,
        ),
    )


def _seed_reading(records, state, entries, moment=NOW):
    key = f"runner:cost:{state}:{int(moment.timestamp())}"
    records.append(
        f"runs/{STORY}/cost.jsonl",
        Record.create(
            "runner",
            "cost.reading",
            key,
            {"story_id": STORY, "state": state, "readings": entries},
            moment,
        ),
    )


def _entries(dev, validator, review_lead):
    return [
        {"session_id": DEV, "agent_id": f"{LAB}-dev", "cost_usd": dev},
        {"session_id": VALIDATOR, "agent_id": f"{LAB}-validator", "cost_usd": validator},
        {"session_id": REVIEW_LEAD, "agent_id": "review-lead", "cost_usd": review_lead},
    ]


def _target(records, tmp_path, *, snapshots=None, git=None, plan=None, transcripts=None):
    return SummarizeStoryCostUseCase(
        records,
        snapshots or FakeSnapshots(),
        git or FakeGit(),
        tmp_path / "gate",
        plan or FakePlan(),
        transcripts or FakeTranscripts(),
        lambda: NOW,
    )


def _summary(records):
    return [record for record in records.records(f"runs/{STORY}/cost.jsonl") if record.kind == "cost.summary"]


def _world(tmp_path, *, snapshots=None, git=None, plan=None, transcripts=None):
    records = _records(tmp_path)
    _seed_sessions(records)
    _seed_move(records, STORY, "building", moment=NOW - timedelta(hours=3))
    _seed_move(records, STORY, "merged", moment=NOW - timedelta(hours=2))
    _seed_reading(records, "building", _entries(0.0, 0.0, 10.0), NOW - timedelta(hours=2))
    _seed_reading(records, "merged", _entries(2.0, 1.5, 11.0), NOW - timedelta(hours=1))
    return (
        records,
        _target(records, tmp_path, snapshots=snapshots, git=git, plan=plan, transcripts=transcripts),
    )


def test_should_write_one_cost_summary_when_the_story_merges(tmp_path):
    # Arrange
    records, target = _world(tmp_path)

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert (summary.fields["story_id"], summary.request_id) == (STORY, f"runner:cost-summary:{STORY}")


def test_should_sum_each_role_and_the_overhead_into_the_total_when_the_summary_is_written(tmp_path):
    # Arrange
    snapshots = FakeSnapshots(
        {
            "budget.json": {
                "day": TODAY,
                "budget_usd": 100.0,
                "spent_usd": 0.0,
                "by_role": {},
                "guard": "normal",
                "updated_at": "2026-11-07T09:00:00Z",
                "history": {TODAY: {"delivery-manager": 4.0, "po": 2.0, "dev": 30.0}},
            }
        }
    )
    records, target = _world(tmp_path, snapshots=snapshots)
    _seed_move(records, OTHER, "building", lab_id="lab-2", agent="lab-2-dev", moment=NOW - timedelta(hours=1))

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["by_role"] == {"dev": 2.0, "review-lead": 1.0, "validator": 1.5}
    assert summary.fields["shared_overhead_usd"] == 3.0
    assert summary.fields["total_usd"] == 7.5


def test_should_read_the_profile_of_each_role_when_the_summary_is_written(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_sessions(records)
    records.append(
        "agents/review-lead/sessions.jsonl",
        _started(
            "review-lead",
            REVIEW_LEAD,
            model="claude-opus-5-5",
            window=1000000,
            key="runner:start:review-lead:again",
        ),
    )
    _seed_move(records, STORY, "merged", moment=NOW - timedelta(hours=2))
    _seed_reading(records, "building", _entries(0.0, 0.0, 0.0), NOW - timedelta(hours=2))
    _seed_reading(records, "merged", _entries(0.0, 0.0, 1.0), NOW - timedelta(hours=1))
    target = _target(records, tmp_path)

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["profiles"] == {
        "dev": "claude-sonnet-5-5 / high / 500K",
        "validator": "claude-sonnet-5-5 / high / 500K",
        "review-lead": "claude-opus-5-5 / high / 1M",
    }


def test_should_count_added_and_removed_lines_when_the_summary_is_written(tmp_path):
    # Arrange
    records, target = _world(tmp_path, git=FakeGit(text=DIFF))

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["changed_lines"] == 4


def test_should_count_changed_files_when_the_summary_is_written(tmp_path):
    # Arrange
    records, target = _world(tmp_path, git=FakeGit(paths=("src/a.py", "src/b.py", "src/a.py")))

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["changed_files"] == 2


def test_should_name_the_plan_kind_when_the_summary_is_written(tmp_path):
    # Arrange
    records, target = _world(tmp_path, plan=FakePlan(kind="fix"))

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["story_kind"] == "fix"


def test_should_return_the_first_summary_when_the_merge_replays(tmp_path):
    # Arrange
    records, target = _world(tmp_path)
    first = target.execute(SummarizeStoryCostRequest(STORY))

    # Act
    second = target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    assert second.record_id == first.record_id
    assert len(_summary(records)) == 1


def test_should_split_the_review_lead_by_subagent_tokens_when_two_reviews_overlap(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_sessions(records)
    _seed_move(records, STORY, "reviewing", moment=NOW - timedelta(hours=3))
    _seed_move(
        records, OTHER, "reviewing", lab_id="lab-2", agent="lab-2-dev", moment=NOW - timedelta(hours=4)
    )
    _seed_reading(records, "reviewing", _entries(0.0, 0.0, 10.0), NOW - timedelta(hours=2))
    _seed_reading(records, "reviewing", _entries(0.0, 0.0, 16.0), NOW - timedelta(hours=1))
    transcripts = FakeTranscripts(
        (
            SubagentUsage(f"Review Story {STORY} at {SHA[:12]}", 3000),
            SubagentUsage(f"Review Story {OTHER} at {SHA[:12]}", 1000),
        )
    )
    target = _target(records, tmp_path, transcripts=transcripts)

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["by_role"]["review-lead"] == 4.5


def test_should_split_the_review_lead_equally_when_the_review_transcript_is_unreadable(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_sessions(records)
    _seed_move(records, STORY, "reviewing", moment=NOW - timedelta(hours=3))
    _seed_move(
        records, OTHER, "reviewing", lab_id="lab-2", agent="lab-2-dev", moment=NOW - timedelta(hours=4)
    )
    _seed_reading(records, "reviewing", _entries(0.0, 0.0, 10.0), NOW - timedelta(hours=2))
    _seed_reading(records, "reviewing", _entries(0.0, 0.0, 16.0), NOW - timedelta(hours=1))
    target = _target(records, tmp_path, transcripts=FakeTranscripts(error=OSError("cold file")))

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["by_role"]["review-lead"] == 3.0


def _entry(session_id, agent_id, cost_usd):
    return {"session_id": session_id, "agent_id": agent_id, "cost_usd": cost_usd}


def _seed_story_reading(records, story_id, state, entries, moment):
    records.append(
        f"runs/{story_id}/cost.jsonl",
        Record.create(
            "runner",
            "cost.reading",
            f"runner:cost:{story_id}:{state}:{int(moment.timestamp())}",
            {"story_id": story_id, "state": state, "readings": entries},
            moment,
        ),
    )


def test_should_count_a_new_session_from_zero_when_it_starts_after_the_storys_first_reading(tmp_path):
    # Arrange
    records = _records(tmp_path)
    later = "9c4d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e6f"
    records.append(f"labs/{LAB}/agents/{LAB}-dev/sessions.jsonl", _started(f"{LAB}-dev", DEV, story_id=STORY))
    records.append(
        f"labs/{LAB}/agents/{LAB}-validator/sessions.jsonl",
        _started(f"{LAB}-validator", later, moment=NOW - timedelta(minutes=150)),
    )
    _seed_move(records, STORY, "building", moment=NOW - timedelta(hours=4))
    _seed_story_reading(
        records, STORY, "building", [_entry(DEV, f"{LAB}-dev", 0.0)], NOW - timedelta(hours=3)
    )
    _seed_story_reading(
        records,
        STORY,
        "building",
        [_entry(DEV, f"{LAB}-dev", 1.0), _entry(later, f"{LAB}-validator", 2.0)],
        NOW - timedelta(hours=2),
    )
    _seed_story_reading(
        records,
        STORY,
        "validating",
        [_entry(DEV, f"{LAB}-dev", 2.0), _entry(later, f"{LAB}-validator", 3.0)],
        NOW - timedelta(hours=1),
    )
    target = _target(records, tmp_path)

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["by_role"] == {"dev": 2.0, "validator": 3.0}


def test_should_keep_the_counter_when_a_resume_wrote_a_second_start(tmp_path):
    # Arrange
    records = _records(tmp_path)
    records.append(f"labs/{LAB}/agents/{LAB}-dev/sessions.jsonl", _started(f"{LAB}-dev", DEV, story_id=STORY))
    records.append(
        f"labs/{LAB}/agents/{LAB}-dev/sessions.jsonl",
        _started(
            f"{LAB}-dev",
            DEV,
            story_id=STORY,
            key=f"runner:session:{DEV}:resume:remember",
            moment=NOW - timedelta(minutes=90),
        ),
    )
    _seed_move(records, STORY, "building", moment=NOW - timedelta(hours=3))
    _seed_story_reading(
        records, STORY, "building", [_entry(DEV, f"{LAB}-dev", 1.0)], NOW - timedelta(hours=2)
    )
    _seed_story_reading(
        records, STORY, "building", [_entry(DEV, f"{LAB}-dev", 5.0)], NOW - timedelta(hours=1)
    )
    target = _target(records, tmp_path)

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["by_role"] == {"dev": 4.0}


def _seed_review(records, other_moment, other_end=None):
    """Story 7-1 reviewing from before the first reading; the other Story until `other_end`."""
    _seed_move(records, STORY, "reviewing", moment=NOW - timedelta(hours=4))
    _seed_move(
        records,
        OTHER,
        "reviewing",
        lab_id="lab-2",
        agent="lab-2-dev",
        moment=other_moment,
    )
    if other_end is not None:
        _seed_move(records, OTHER, "merged", lab_id="lab-2", agent="lab-2-dev", moment=other_end)


def test_should_not_split_a_solo_review_step_after_an_overlapped_one(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_sessions(records)
    _seed_review(records, NOW - timedelta(hours=5), other_end=NOW - timedelta(hours=3))
    for hours, cost in ((4, 0.0), (3, 4.0), (2, 6.0)):
        _seed_story_reading(
            records,
            STORY,
            "reviewing",
            [_entry(REVIEW_LEAD, "review-lead", cost)],
            NOW - timedelta(hours=hours),
        )
    tokens = (
        SubagentUsage(f"Review Story {STORY} at {SHA[:12]}", 3000),
        SubagentUsage(f"Review Story {OTHER} at {SHA[:12]}", 1000),
    )
    target = _target(records, tmp_path, transcripts=FakeTranscripts(tokens))

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["by_role"]["review-lead"] == 5.0


def test_should_charge_a_review_step_whole_when_no_review_was_open(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_sessions(records)
    _seed_move(records, STORY, "building", moment=NOW - timedelta(hours=4))
    _seed_story_reading(
        records, STORY, "building", [_entry(REVIEW_LEAD, "review-lead", 0.0)], NOW - timedelta(hours=3)
    )
    _seed_story_reading(
        records, STORY, "building", [_entry(REVIEW_LEAD, "review-lead", 3.0)], NOW - timedelta(hours=1)
    )
    target = _target(records, tmp_path)

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["by_role"]["review-lead"] == 3.0


def test_should_charge_nothing_to_a_story_that_never_reviewed(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_sessions(records)
    _seed_move(records, STORY, "building", moment=NOW - timedelta(hours=4))
    _seed_move(
        records, OTHER, "reviewing", lab_id="lab-2", agent="lab-2-dev", moment=NOW - timedelta(hours=4)
    )
    _seed_story_reading(
        records, STORY, "building", [_entry(REVIEW_LEAD, "review-lead", 0.0)], NOW - timedelta(hours=3)
    )
    _seed_story_reading(
        records, STORY, "building", [_entry(REVIEW_LEAD, "review-lead", 4.0)], NOW - timedelta(hours=1)
    )
    tokens = (SubagentUsage(f"Review Story {OTHER} at {SHA[:12]}", 1000),)
    target = _target(records, tmp_path, transcripts=FakeTranscripts(tokens))

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert "review-lead" not in summary.fields["by_role"]


def test_should_name_this_storys_profile_when_another_lab_uses_another_model(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed_sessions(records)
    records.append(
        "labs/lab-2/agents/lab-2-dev/sessions.jsonl",
        _started(
            "lab-2-dev", "9c4d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e6f", story_id="7-2", model="claude-opus-5-5"
        ),
    )
    _seed_move(records, STORY, "building", moment=NOW - timedelta(hours=3))
    _seed_story_reading(
        records, STORY, "building", [_entry(DEV, f"{LAB}-dev", 0.0)], NOW - timedelta(hours=2)
    )
    _seed_story_reading(
        records, STORY, "building", [_entry(DEV, f"{LAB}-dev", 1.0)], NOW - timedelta(hours=1)
    )
    target = _target(records, tmp_path)

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    [summary] = _summary(records)
    assert summary.fields["profiles"]["dev"] == "claude-sonnet-5-5 / high / 500K"


def _two_story_world(tmp_path):
    records = _records(tmp_path)
    _seed_sessions(records)
    for story_id in (STORY, OTHER):
        _seed_move(
            records,
            story_id,
            "building",
            lab_id="lab-2" if story_id == OTHER else LAB,
            moment=NOW - timedelta(hours=3),
        )
        _seed_story_reading(
            records, story_id, "building", [_entry(DEV, f"{LAB}-dev", 0.0)], NOW - timedelta(hours=2)
        )
        _seed_story_reading(
            records, story_id, "building", [_entry(DEV, f"{LAB}-dev", 1.0)], NOW - timedelta(hours=1)
        )
    snapshots = FakeSnapshots(
        {
            "budget.json": {
                "day": TODAY,
                "budget_usd": 100.0,
                "spent_usd": 0.0,
                "by_role": {},
                "guard": "normal",
                "updated_at": "2026-11-07T09:00:00Z",
                "history": {TODAY: {"delivery-manager": 4.0}},
            }
        }
    )
    return records, _target(records, tmp_path, snapshots=snapshots)


def test_should_sum_the_two_shares_to_the_day_total_when_two_stories_merge_in_one_day(tmp_path):
    # Arrange
    records, target = _two_story_world(tmp_path)

    # Act
    target.execute(SummarizeStoryCostRequest(STORY))
    target.execute(SummarizeStoryCostRequest(OTHER))

    # Assert
    first, second = (_summary_of(records, story_id) for story_id in (STORY, OTHER))
    assert (first, second) == (2.0, 2.0)


def test_should_sum_the_two_shares_in_either_order_when_two_stories_merge_in_one_day(tmp_path):
    # Arrange
    records, target = _two_story_world(tmp_path)

    # Act
    target.execute(SummarizeStoryCostRequest(OTHER))
    target.execute(SummarizeStoryCostRequest(STORY))

    # Assert
    first, second = (_summary_of(records, story_id) for story_id in (OTHER, STORY))
    assert (first, second) == (2.0, 2.0)


def _summary_of(records, story_id):
    """The one summary's `shared_overhead_usd` for a Story."""
    [summary] = [
        record for record in records.records(f"runs/{story_id}/cost.jsonl") if record.kind == "cost.summary"
    ]
    return summary.fields["shared_overhead_usd"]
