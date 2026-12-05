import fcntl
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.constants.timings import RECORD_LOCK_WAIT
from celestia.shared.domain.entities.record import Record
from celestia.shared.files.repositories import jsonl_record_repository
from celestia.shared.files.repositories.jsonl_record_repository import (
    ROLLOVER_SIZE_BYTES,
    JsonlRecordRepository,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, 0, tzinfo=UTC)
SESSIONS = "agents/lab-1-dev/sessions.jsonl"
DECISIONS = "decisions.jsonl"
SESSION_FIELDS = {
    "agent_id": "lab-1-dev",
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "resumed": False,
    "display_name": "Albedo",
    "cwd": "/Users/tannt/.celestia/tannt-shop/work/lab-1/story-1-2",
    "model": "claude-sonnet-5-5",
    "effort": "high",
    "autocompact_window": 500000,
    "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
    "transcript": "/Users/tannt/.celestia/tannt-shop/claude/projects/x/6f1c2d3e.jsonl",
    "story_id": "1-2",
}
REQUEST_ID = "runner:session:6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5:start"
LAB_FIELDS = {
    "lab_id": "lab-1",
    "work_unit": "epic-1",
    "term_set": "teyvat",
    "lab_name": "Liyue",
    "dev_name": "Keqing",
    "validator_name": "Ganyu",
    "port_base": 4100,
}


def _session_started(request_id=REQUEST_ID, **changes):
    return Record.create("runner", "session.started", request_id, {**SESSION_FIELDS, **changes}, NOW)


class FakeWriteJournal:
    """Records each noted path and, when given the `.factory/` root, the file's content at that moment."""

    def __init__(self, factory_root=None):
        self.factory_root = factory_root
        self.noted = []
        self.content_at_note = []

    def note(self, path):
        self.noted.append(path)
        if self.factory_root is not None:
            file_path = self.factory_root / path
            self.content_at_note.append(file_path.read_text() if file_path.exists() else None)


def _repository(factory_root, lock_wait=timedelta(seconds=1), journal=None):
    return JsonlRecordRepository(
        factory_root, journal or FakeWriteJournal(), JsonschemaValidator(), lambda: NOW, lock_wait
    )


def _lines(path):
    return path.read_text(encoding="utf-8").splitlines()


def _write_state(factory_root, path):
    """A state log on disk, written whole: `log_paths` reads the folder tree, not the records."""
    file_path = factory_root / path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text("{}\n", encoding="utf-8")


def test_should_write_one_line_with_envelope_and_fields_when_a_valid_record_is_appended(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    record = _session_started()

    # Act
    returned = target.append(SESSIONS, record)

    # Assert
    lines = _lines(tmp_path / SESSIONS)
    assert returned == record
    assert len(lines) == 1
    assert json.loads(lines[0]) == {
        "id": record.id,
        "time": "2026-11-02T09:00:00.000Z",
        "agent": "runner",
        "kind": "session.started",
        "request_id": REQUEST_ID,
        **SESSION_FIELDS,
    }


def test_should_open_with_o_append_lock_write_then_fsync_when_a_record_is_appended(tmp_path, monkeypatch):
    # Arrange
    (tmp_path / SESSIONS).parent.mkdir(parents=True)
    (tmp_path / SESSIONS).touch()
    calls = []
    real_open, real_flock, real_write, real_fsync = os.open, fcntl.flock, os.write, os.fsync
    monkeypatch.setattr(
        os, "open", lambda path, flags, *rest: calls.append(("open", flags)) or real_open(path, flags, *rest)
    )
    monkeypatch.setattr(
        fcntl, "flock", lambda fd, operation: calls.append(("flock", operation)) or real_flock(fd, operation)
    )
    monkeypatch.setattr(
        os,
        "write",
        lambda fd, data: calls.append(("write", bytes(data).count(b"\n"))) or real_write(fd, data),
    )
    monkeypatch.setattr(os, "fsync", lambda fd: calls.append(("fsync", None)) or real_fsync(fd))
    target = _repository(tmp_path)

    # Act
    target.append(SESSIONS, _session_started())

    # Assert
    assert [name for name, _ in calls] == ["open", "flock", "write", "fsync"]
    assert calls[0][1] & os.O_APPEND
    assert calls[1][1] == fcntl.LOCK_EX | fcntl.LOCK_NB
    assert calls[2][1] == 1


@pytest.mark.parametrize(
    ("record", "message"),
    [
        (_session_started(model=""), "session.started model: '' should be non-empty"),
        (_session_started(surprise=1), "('surprise' was unexpected)"),
        (
            Record.create("runner", "foo.bar", REQUEST_ID, {}, NOW),
            "foo.bar is not a known record kind",
        ),
    ],
)
def test_should_refuse_with_cf101_and_write_nothing_when_the_record_breaks_its_schema(
    tmp_path, record, message
):
    # Arrange
    target = _repository(tmp_path)

    # Act
    act = lambda: target.append(SESSIONS, record)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert message in raised.value.message
    assert not (tmp_path / SESSIONS).exists()


def test_should_refuse_a_split_decision_with_no_plan_sha_when_the_schema_requires_one(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    fields = {
        "subject": "split",
        "question": "Approve the Epic 9 plan?",
        "user_words": "yes",
        "where": "https://github.com/acme/shop/pull/11",
        "pr": 11,
        "work_unit": "epic-9",
        "copy_url": "https://github.com/acme/shop/pull/11#issuecomment-2002",
    }
    record = Record.create("po", "decision.recorded", "po:decision:plan-11", fields, NOW)

    # Act
    act = lambda: target.append(DECISIONS, record)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "decision.recorded record: 'sha' is a required property" in raised.value.message
    assert not (tmp_path / DECISIONS).exists()


@pytest.mark.parametrize(
    "path",
    ["../x.jsonl", "/tmp/x.jsonl", "sessions.json", "archive/sessions.jsonl", "Archive/sessions.jsonl"],
)
def test_should_refuse_with_cf101_when_the_path_leaves_the_log_files(tmp_path, path):
    # Arrange
    target = _repository(tmp_path / ".factory")

    # Act
    act = lambda: target.append(path, _session_started())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert not (tmp_path / "x.jsonl").exists()


def test_should_return_the_first_record_and_write_nothing_when_a_request_id_repeats_with_the_same_fields(
    tmp_path,
):
    # Arrange
    target = _repository(tmp_path)
    first = target.append(SESSIONS, _session_started())
    repeat = _session_started()

    # Act
    returned = target.append(SESSIONS, repeat)

    # Assert
    assert returned == first
    assert returned.id != repeat.id
    assert len(_lines(tmp_path / SESSIONS)) == 1


def test_should_refuse_with_cf104_when_a_request_id_repeats_with_other_fields(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    target.append(SESSIONS, _session_started())

    # Act
    act = lambda: target.append(SESSIONS, _session_started(display_name="Klee"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert len(_lines(tmp_path / SESSIONS)) == 1


def test_should_find_an_earlier_request_id_when_a_new_repository_reads_the_files(tmp_path):
    # Arrange
    _repository(tmp_path).append(SESSIONS, _session_started())
    target = _repository(tmp_path)

    # Act
    found = target.find_by_request_id(SESSIONS, REQUEST_ID)

    # Assert
    assert found is not None
    assert found.fields["display_name"] == "Albedo"


def _fill_over_rollover_size(file_path):
    line = json.dumps(_session_started(request_id="runner:filler:0000000").to_dict()) + "\n"
    copies = ROLLOVER_SIZE_BYTES // len(line) + 1
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(
        "".join(line.replace("filler:0000000", f"filler:{number:07d}") for number in range(copies)),
        encoding="utf-8",
    )
    return copies


def test_should_move_the_log_to_archive_and_start_a_new_file_when_it_is_over_5_mb(tmp_path):
    # Arrange
    copies = _fill_over_rollover_size(tmp_path / SESSIONS)
    target = _repository(tmp_path)
    record = _session_started()

    # Act
    target.append(SESSIONS, record)

    # Assert
    archived = list((tmp_path / "archive/agents/lab-1-dev/sessions").iterdir())
    assert [path.name for path in archived] == ["20261102T090000000000Z.jsonl"]
    assert len(_lines(archived[0])) == copies
    assert [json.loads(line)["id"] for line in _lines(tmp_path / SESSIONS)] == [record.id]


def test_should_read_across_the_archive_and_the_new_file_when_tail_follows_a_rollover(tmp_path):
    # Arrange
    copies = _fill_over_rollover_size(tmp_path / SESSIONS)
    target = _repository(tmp_path)
    target.append(SESSIONS, _session_started())

    # Act
    tail = target.tail(SESSIONS, 3)

    # Assert
    assert [record.request_id for record in tail] == [
        f"runner:filler:{copies - 2:07d}",
        f"runner:filler:{copies - 1:07d}",
        REQUEST_ID,
    ]


def test_should_read_every_record_oldest_first_across_the_archive_when_records_is_asked(tmp_path):
    # Arrange
    copies = _fill_over_rollover_size(tmp_path / SESSIONS)
    target = _repository(tmp_path)
    target.append(SESSIONS, _session_started())

    # Act
    found = target.records(SESSIONS)

    # Assert
    assert len(found) == copies + 1
    assert found[0].request_id == "runner:filler:0000000"
    assert found[-1].request_id == REQUEST_ID


def test_should_read_no_record_when_the_log_was_never_written(tmp_path):
    # Arrange
    target = _repository(tmp_path)

    # Act
    found = target.records(SESSIONS)

    # Assert
    assert found == []


def test_should_answer_every_story_state_log_and_no_archive_when_the_run_paths_are_asked(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    _write_state(tmp_path, "runs/1-2/state.jsonl")
    _write_state(tmp_path, "runs/1-10/state.jsonl")
    _write_state(tmp_path, "runs/1-2/holdouts.jsonl")
    _write_state(tmp_path, "archive/runs/2026-11-01/1-2/state.jsonl")

    # Act
    paths = target.log_paths("runs/*/state.jsonl")

    # Assert
    assert paths == ("runs/1-10/state.jsonl", "runs/1-2/state.jsonl")


def test_should_answer_the_log_its_archive_holds_when_the_live_file_is_gone(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    archived = tmp_path / "archive" / "runs" / "1-2" / "state" / "20261101T090000000000Z.jsonl"
    archived.parent.mkdir(parents=True)
    archived.write_text("{}\n", encoding="utf-8")

    # Act
    paths = target.log_paths("runs/*/state.jsonl")

    # Assert
    assert paths == ("runs/1-2/state.jsonl",)


def test_should_read_the_archived_records_when_the_log_it_names_has_no_live_file(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    record = Record.create("runner", "lab.created", "runner:lab-create:lab-1", LAB_FIELDS, NOW)
    archived = tmp_path / "archive" / "labs" / "20261101T090000000000Z.jsonl"
    archived.parent.mkdir(parents=True)
    archived.write_text(
        json.dumps(
            {
                "id": record.id,
                "time": record.time,
                "agent": record.agent,
                "kind": record.kind,
                "request_id": record.request_id,
                **LAB_FIELDS,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    # Act
    [path] = target.log_paths("labs.jsonl")
    found = target.records(path)

    # Assert
    assert (path, [saved.request_id for saved in found]) == ("labs.jsonl", ["runner:lab-create:lab-1"])


def test_should_answer_no_path_when_the_factory_folder_was_never_written(tmp_path):
    # Arrange
    target = _repository(tmp_path / "missing")

    # Act
    paths = target.log_paths("runs/*/state.jsonl")

    # Assert
    assert paths == ()


def test_should_keep_a_request_id_when_its_record_was_rolled_to_the_archive(tmp_path):
    # Arrange
    _fill_over_rollover_size(tmp_path / SESSIONS)
    target = _repository(tmp_path)
    target.append(SESSIONS, _session_started())

    # Act
    act = lambda: target.append(SESSIONS, _session_started(request_id="runner:filler:0000001", model="m"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED


def test_should_fail_with_cf301_then_write_once_on_retry_when_the_lock_is_busy(tmp_path):
    # Arrange
    target = _repository(tmp_path, lock_wait=timedelta(milliseconds=50))
    (tmp_path / SESSIONS).parent.mkdir(parents=True)
    holder = os.open(tmp_path / SESSIONS, os.O_WRONLY | os.O_CREAT, 0o644)
    fcntl.flock(holder, fcntl.LOCK_EX)
    act = lambda: target.append(SESSIONS, _session_started())

    # Act
    with pytest.raises(FactoryError) as raised:
        act()
    os.close(holder)
    act()
    act()

    # Assert
    assert raised.value.error_code is ErrorCode.LOCK_TIMEOUT
    assert len(_lines(tmp_path / SESSIONS)) == 1


def test_should_write_to_the_new_file_when_the_log_rolled_over_while_waiting_for_the_lock(
    tmp_path, monkeypatch
):
    # Arrange
    log = tmp_path / SESSIONS
    log.parent.mkdir(parents=True)
    holder = os.open(log, os.O_WRONLY | os.O_CREAT, 0o644)
    fcntl.flock(holder, fcntl.LOCK_EX)
    opened = threading.Event()
    real_open = os.open
    monkeypatch.setattr(
        jsonl_record_repository.os,
        "open",
        lambda path, *rest: (real_open(path, *rest), opened.set())[0],
    )
    target = _repository(tmp_path, lock_wait=timedelta(seconds=5))
    record = _session_started()

    # Act
    with ThreadPoolExecutor(max_workers=1) as pool:
        writer = pool.submit(target.append, SESSIONS, record)
        opened.wait(5)
        os.rename(log, tmp_path / "rolled.jsonl")
        os.close(holder)
        # result() re-raises an error from the writer thread and fails when it still runs.
        writer.result(timeout=5)

    # Assert
    assert writer.done()
    assert (tmp_path / "rolled.jsonl").read_text(encoding="utf-8") == ""
    assert [json.loads(line)["id"] for line in _lines(log)] == [record.id]


def test_should_return_the_archived_record_and_write_nothing_when_a_fresh_repository_repeats_it(tmp_path):
    # Arrange
    _fill_over_rollover_size(tmp_path / SESSIONS)
    _repository(tmp_path).append(SESSIONS, _session_started())
    target = _repository(tmp_path)
    repeat = _session_started(request_id="runner:filler:0000001")

    # Act
    returned = target.append(SESSIONS, repeat)

    # Assert
    assert returned.request_id == "runner:filler:0000001"
    assert returned.id != repeat.id
    assert len(_lines(tmp_path / SESSIONS)) == 1


def test_should_return_the_stored_record_and_write_nothing_when_a_fresh_repository_repeats_a_write(tmp_path):
    # Arrange
    stored = _repository(tmp_path).append(SESSIONS, _session_started())
    target = _repository(tmp_path)

    # Act
    returned = target.append(SESSIONS, _session_started())

    # Assert
    assert returned.id == stored.id
    assert returned.same_content(stored)
    assert len(_lines(tmp_path / SESSIONS)) == 1


def test_should_wait_record_lock_wait_when_no_lock_wait_is_given(tmp_path, monkeypatch):
    # Arrange
    waits = []
    monkeypatch.setattr(jsonl_record_repository, "_lock", lambda descriptor, deadline: waits.append(deadline))
    target = JsonlRecordRepository(tmp_path, FakeWriteJournal(), JsonschemaValidator())
    started = jsonl_record_repository.time.monotonic()

    # Act
    act = lambda: target.append(SESSIONS, _session_started())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert waits[0] - started == pytest.approx(RECORD_LOCK_WAIT.total_seconds(), abs=0.5)


def test_should_start_a_new_line_and_skip_the_torn_one_when_a_crash_cut_the_last_line(tmp_path):
    # Arrange
    first = _repository(tmp_path).append(SESSIONS, _session_started(request_id="runner:session:first"))
    with (tmp_path / SESSIONS).open("ab") as log:
        log.write(b'{"id":"torn","ki')
    target = _repository(tmp_path)
    record = _session_started()

    # Act
    target.append(SESSIONS, record)
    tail = target.tail(SESSIONS, 5)

    # Assert
    lines = _lines(tmp_path / SESSIONS)
    assert lines[1] == '{"id":"torn","ki'
    assert json.loads(lines[2])["id"] == record.id
    assert [found.id for found in tail] == [first.id, record.id]


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_should_refuse_with_cf101_and_write_nothing_when_a_field_is_not_a_json_number(tmp_path, value):
    # Arrange
    target = _repository(tmp_path)
    reading = {"session_id": SESSION_FIELDS["session_id"], "agent_id": "lab-1-dev", "cost_usd": value}
    fields = {"story_id": "1-2", "state": "validating", "readings": [reading]}
    record = Record.create("runner", "cost.reading", "runner:cost:1-2:validating:1", fields, NOW)

    # Act
    act = lambda: target.append("runs/1-2/cost.jsonl", record)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert "Out of range float values are not JSON compliant" in raised.value.message
    assert not (tmp_path / "runs/1-2/cost.jsonl").exists()


def test_should_note_the_path_in_the_write_journal_when_a_record_is_appended(tmp_path):
    # Arrange
    journal = FakeWriteJournal()
    target = _repository(tmp_path, journal=journal)

    # Act
    target.append(SESSIONS, _session_started())

    # Assert
    assert journal.noted == [SESSIONS]


def test_should_note_nothing_when_the_record_is_invalid(tmp_path):
    # Arrange
    journal = FakeWriteJournal()
    target = _repository(tmp_path, journal=journal)
    record = _session_started(model="")

    # Act
    act = lambda: target.append(SESSIONS, record)

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert journal.noted == []


def test_should_refuse_a_submitted_lab_create_with_one_pronoun_field_when_the_schema_is_read(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    record = Record.create(
        "delivery-manager",
        "request.submitted",
        "delivery-manager:request:lab-create:partial",
        {
            "action": "lab-create",
            "lab_id": "lab-1",
            "work_unit": "epic-1",
            "names": {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"},
            "dev_pronouns": "she/her",
        },
        NOW,
    )

    # Act
    with pytest.raises(FactoryError) as caught:
        target.append("requests.jsonl", record)

    # Assert
    assert caught.value.error_code is ErrorCode.INPUT_INVALID


def test_should_note_the_path_before_the_line_is_on_disk_when_a_record_is_appended(tmp_path):
    # Arrange
    journal = FakeWriteJournal(tmp_path)
    target = _repository(tmp_path, journal=journal)

    # Act
    target.append(SESSIONS, _session_started())

    # Assert
    assert journal.content_at_note == [""]
    assert len(_lines(tmp_path / SESSIONS)) == 1
