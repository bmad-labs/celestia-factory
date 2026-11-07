from datetime import UTC, datetime, timedelta

from celestia.modules.metering.models.requests.record_run_cost_request import RecordRunCostRequest
from celestia.modules.metering.usecases.fakes import FakeMeters
from celestia.modules.metering.usecases.record_run_cost_usecase import RecordRunCostUseCase
from celestia.modules.observing.usecases.fakes import FakeHealth
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.meter import MeterReading
from celestia.shared.domain.entities.record import Record
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

NOW = datetime(2026, 11, 7, 9, 0, tzinfo=UTC)
STORY = "7-1"
LAB = "lab-1"
DEV = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
VALIDATOR = "7a2b3c4d-5e6f-4a7b-9c8d-0e1f2a3b4c5d"
REVIEW_LEAD = "8b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e"
SLUG = "-Users-uat-work-lab-1"
SHA = "9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e"
STARTS = (
    (f"labs/{LAB}/agents/{LAB}-dev/sessions.jsonl", f"{LAB}-dev", DEV, STORY),
    (f"labs/{LAB}/agents/{LAB}-validator/sessions.jsonl", f"{LAB}-validator", VALIDATOR, None),
    ("agents/review-lead/sessions.jsonl", "review-lead", REVIEW_LEAD, None),
)


def _records(tmp_path):
    return JsonlRecordRepository(
        tmp_path / "factory", FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )


def _started(agent_id, session_id, story_id=None, transcript="/home/claude/projects/x/s.jsonl"):
    fields = {
        "agent_id": agent_id,
        "session_id": session_id,
        "resumed": False,
        "display_name": f"Name {agent_id}",
        "cwd": f"/home/work/{agent_id}",
        "model": "claude-sonnet-5-5",
        "effort": "high",
        "autocompact_window": 500000,
        "runtime_sha": SHA,
        "transcript": transcript,
    }
    if story_id is not None:
        fields["story_id"] = story_id
    return Record.create("runner", "session.started", f"runner:start:{session_id}", fields, NOW)


def _seed(records, starts=STARTS):
    for path, agent_id, session_id, story_id in starts:
        records.append(path, _started(agent_id, session_id, story_id))


def _seed_run(records, state="building", lab_id=LAB):
    records.append(
        f"runs/{STORY}/state.jsonl",
        Record.create(
            "lab-1-dev",
            "run.state-changed",
            f"seed:{STORY}:{state}",
            {"story_id": STORY, "from": None, "to": state, "lab_id": lab_id},
            NOW,
        ),
    )


def _reading(session_id, cost_usd, cache_write=None, recache=None):
    return MeterReading(
        session_id=session_id,
        cost_usd=cost_usd,
        written_at=NOW,
        cache_write_tokens=cache_write,
        recache_tokens_if_cold=recache,
    )


def _request(request_id="dev:run:7-1:building:1", state="building"):
    return RecordRunCostRequest(STORY, state, request_id)


def _cost_records(records):
    return records.records(f"runs/{STORY}/cost.jsonl")


def test_should_write_one_cost_reading_when_a_run_state_moves(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed(records)
    _seed_run(records)
    meters = FakeMeters([_reading(DEV, 3.41), _reading(VALIDATOR, 1.2), _reading(REVIEW_LEAD, 0.5)])
    target = RecordRunCostUseCase(meters, records, FakeHealth(), lambda: NOW)

    # Act
    presented = target.execute(_request())

    # Assert
    [record] = _cost_records(records)
    assert (record.kind, record.fields["story_id"], record.fields["state"]) == (
        "cost.reading",
        STORY,
        "building",
    )
    assert (presented.readings, record.request_id) == (3, "runner:cost:dev:run:7-1:building:1")


def test_should_name_the_dev_validator_and_review_lead_when_the_reading_is_taken(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed(records)
    _seed_run(records)
    meters = FakeMeters([_reading(DEV, 3.41), _reading(VALIDATOR, 1.2), _reading(REVIEW_LEAD, 0.5)])
    target = RecordRunCostUseCase(meters, records, FakeHealth(), lambda: NOW)

    # Act
    target.execute(_request())

    # Assert
    [record] = _cost_records(records)
    assert [entry["agent_id"] for entry in record.fields["readings"]] == [
        f"{LAB}-dev",
        f"{LAB}-validator",
        "review-lead",
    ]


def test_should_write_no_reading_when_no_session_has_a_meter_file(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed(records)
    _seed_run(records)
    target = RecordRunCostUseCase(FakeMeters([]), records, FakeHealth(), lambda: NOW)

    # Act
    presented = target.execute(_request())

    # Assert
    assert _cost_records(records) == []
    assert presented.record_id is None


def test_should_keep_cache_tokens_when_the_meter_reported_them(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed(records)
    _seed_run(records)
    meters = FakeMeters([_reading(DEV, 3.41, cache_write=1200, recache=900)])
    target = RecordRunCostUseCase(meters, records, FakeHealth(), lambda: NOW)

    # Act
    target.execute(_request())

    # Assert
    [record] = _cost_records(records)
    [entry] = record.fields["readings"]
    assert (entry["cache_write_tokens"], entry["recache_tokens_if_cold"]) == (1200, 900)


def test_should_omit_cache_tokens_when_the_status_line_reported_none(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed(records)
    _seed_run(records)
    meters = FakeMeters([_reading(DEV, 3.41)])
    target = RecordRunCostUseCase(meters, records, FakeHealth(), lambda: NOW)

    # Act
    target.execute(_request())

    # Assert
    [record] = _cost_records(records)
    [entry] = record.fields["readings"]
    assert "cache_write_tokens" not in entry
    assert "recache_tokens_if_cold" not in entry


def test_should_keep_the_first_reading_when_the_same_move_is_read_again(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed(records)
    _seed_run(records)
    meters = FakeMeters([_reading(DEV, 3.41)])
    target = RecordRunCostUseCase(meters, records, FakeHealth(), lambda: NOW)
    first = target.execute(_request())

    # Act
    second = target.execute(_request())

    # Assert
    assert second.record_id == first.record_id
    assert len(_cost_records(records)) == 1


def test_should_name_each_session_once_when_a_resume_wrote_a_second_start(tmp_path):
    # Arrange
    records = _records(tmp_path)
    _seed(records)
    records.append(
        f"labs/{LAB}/agents/{LAB}-dev/sessions.jsonl",
        Record.create(
            "runner",
            "session.started",
            f"runner:session:{DEV}:resume:remember",
            {
                "agent_id": f"{LAB}-dev",
                "session_id": DEV,
                "resumed": True,
                "display_name": f"Name {LAB}-dev",
                "cwd": f"/home/work/{LAB}-dev",
                "model": "claude-opus-5-5",
                "effort": "high",
                "autocompact_window": 1000000,
                "runtime_sha": SHA,
                "transcript": f"/home/claude/projects/x/{DEV}.jsonl",
                "story_id": STORY,
            },
            NOW + timedelta(minutes=30),
        ),
    )
    _seed_run(records)
    meters = FakeMeters([_reading(DEV, 3.41)])
    target = RecordRunCostUseCase(meters, records, FakeHealth(), lambda: NOW)

    # Act
    presented = target.execute(_request())

    # Assert
    [record] = _cost_records(records)
    assert (presented.readings, [entry["agent_id"] for entry in record.fields["readings"]]) == (
        1,
        [f"{LAB}-dev"],
    )


class BrokenRecords:
    """The record store with `append` failing while `error` is set; every other call passes through."""

    def __init__(self, records, error):
        self._records = records
        self.error = error

    def append(self, path, record):
        if self.error is not None:
            raise self.error
        return self._records.append(path, record)

    def __getattr__(self, name):
        return getattr(self._records, name)


def test_should_open_a_health_problem_when_the_reading_is_not_written(tmp_path):
    # Arrange
    stored = _records(tmp_path)
    _seed(stored)
    _seed_run(stored)
    records = BrokenRecords(stored, OSError("the disk is full"))
    health = FakeHealth()
    target = RecordRunCostUseCase(FakeMeters([_reading(DEV, 3.41)]), records, health, lambda: NOW)

    # Act
    presented = target.execute(_request())

    # Assert
    assert presented.record_id is None
    assert list(health.open) == [f"cost:{STORY}"]
    assert "the disk is full" in health.open[f"cost:{STORY}"].message


def test_should_close_the_health_problem_when_a_later_reading_is_written(tmp_path):
    # Arrange
    stored = _records(tmp_path)
    _seed(stored)
    _seed_run(stored)
    records = BrokenRecords(stored, OSError("the disk is full"))
    health = FakeHealth()
    target = RecordRunCostUseCase(FakeMeters([_reading(DEV, 3.41)]), records, health, lambda: NOW)
    target.execute(_request())
    records.error = None

    # Act
    target.execute(_request(request_id="lab-1-dev:run:7-1:building:2"))

    # Assert
    assert health.open == {}
    assert len(_cost_records(stored)) == 1
