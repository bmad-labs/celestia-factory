import json
from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.reading.models.requests.session_log_request import SessionLogRequest
from celestia.modules.reading.usecases.fakes import FakeRecords, FakeTranscripts
from celestia.modules.reading.usecases.read_session_log_usecase import ReadSessionLogUseCase
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
STORY = "7-4"
DEV_SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
VALIDATOR_SESSION = "7a2b3c4d-5e6f-4a7b-9c8d-0e1f2a3b4c5d"
OD_SESSION = "0b1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
OD = "agents/operations-director/sessions.jsonl"
DEV = "labs/lab-1/agents/lab-1-dev/sessions.jsonl"


def _session(agent_id: str, session_id: str, minutes: int) -> Record:
    return Record.create(
        "runner",
        "session.started",
        f"runner:start:{session_id}",
        {
            "agent_id": agent_id,
            "session_id": session_id,
            "resumed": False,
            "display_name": agent_id,
            "cwd": f"/Users/tannt/.celestia/shop/work/{agent_id}",
            "model": "claude-sonnet-5-5",
            "effort": "high",
            "autocompact_window": 500000,
            "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
            "transcript": f"/tmp/claude/projects/x/{session_id}.jsonl",
        },
        NOW + timedelta(minutes=minutes),
    )


def _move(to: str, minutes: int) -> Record:
    return Record.create(
        "delivery-manager",
        "run.state-changed",
        f"delivery-manager:run:{STORY}:{to}",
        {"story_id": STORY, "from": None, "to": to},
        NOW + timedelta(minutes=minutes),
    )


def _entry(kind: str, **fields) -> dict:
    return {"type": kind, "timestamp": NOW.isoformat(), **fields}


def _records(*, dev_sessions: int = 2) -> FakeRecords:
    sessions = [_session("lab-1-dev", DEV_SESSION, 0)]
    if dev_sessions > 1:
        sessions.append(_session("lab-1-dev", VALIDATOR_SESSION, 5))
    return FakeRecords(
        {
            OD: [_session("operations-director", OD_SESSION, 0)],
            DEV: sessions,
            f"runs/{STORY}/state.jsonl": [_move("claimed", 0), _move("merged", 180)],
        }
    )


def _target(tmp_path, transcripts: FakeTranscripts, records: FakeRecords | None = None):
    return ReadSessionLogUseCase(records or _records(), transcripts, FactoryHome(tmp_path))


def test_should_write_one_slice_file_per_session_when_the_story_is_sliced(tmp_path):
    # Arrange
    transcripts = FakeTranscripts(
        {
            DEV_SESSION: [_entry("user"), _entry("assistant")],
            VALIDATOR_SESSION: [_entry("user")],
        }
    )
    target = _target(tmp_path, transcripts)

    # Act
    presenter = target.execute(SessionLogRequest("lab-1-dev", story_id=STORY))

    # Assert
    assert [slice_file.session_id for slice_file in presenter.slices] == [DEV_SESSION, VALIDATOR_SESSION]
    assert [slice_file.entries for slice_file in presenter.slices] == [2, 1]
    assert all(slice_file.path.endswith(".jsonl") for slice_file in presenter.slices)


def test_should_write_the_slice_outside_every_repository_when_the_log_is_read(tmp_path):
    # Arrange
    target = ReadSessionLogUseCase(
        _records(dev_sessions=1),
        FakeTranscripts({DEV_SESSION: [_entry("user")]}),
        FactoryHome(tmp_path),
    )
    expected = tmp_path / "slices" / STORY
    expected_file = expected / f"lab-1-dev-{STORY}-0.jsonl"

    # Act
    presenter = target.execute(SessionLogRequest("lab-1-dev", story_id=STORY))

    # Assert
    assert presenter.slices[0].path == str(expected_file)
    assert expected_file.is_file()
    assert not expected_file.is_relative_to(tmp_path / "gate" / "state")
    assert json.loads(expected_file.read_text().splitlines()[0])["type"] == "user"


def test_should_never_write_a_slice_into_an_agent_worktree_when_the_log_is_read(tmp_path):
    # Arrange
    worktree = tmp_path / "work" / "operations-director"
    worktree.mkdir(parents=True)
    target = _target(tmp_path, FakeTranscripts({DEV_SESSION: [_entry("user")]}))

    # Act
    target.execute(SessionLogRequest("lab-1-dev", story_id=STORY))

    # Assert
    assert list(worktree.rglob("*.jsonl")) == []


def test_should_flag_the_slice_when_it_crosses_a_compaction(tmp_path):
    # Arrange
    boundary = _entry("system", subtype="compact_boundary")
    target = _target(tmp_path, FakeTranscripts({DEV_SESSION: [boundary]}))

    # Act
    presenter = target.execute(SessionLogRequest("lab-1-dev", story_id=STORY))

    # Assert
    assert presenter.slices[0].compacted is True


def test_should_count_only_transcript_entries_when_a_slice_carries_a_subagent_marker(tmp_path):
    # Arrange
    entries = [
        _entry("assistant"),
        _entry("subagent", tool_use_id="toolu_1", file="agent-a1.jsonl"),
        _entry("user"),
    ]
    target = _target(tmp_path, FakeTranscripts({DEV_SESSION: entries}))

    # Act
    presenter = target.execute(SessionLogRequest("lab-1-dev", story_id=STORY))

    # Assert
    assert presenter.slices[0].entries == 2


def test_should_skip_a_session_whose_transcript_is_gone_when_another_is_kept(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeTranscripts({VALIDATOR_SESSION: [_entry("user")]}))

    # Act
    presenter = target.execute(SessionLogRequest("lab-1-dev", story_id=STORY))

    # Assert
    assert [slice_file.session_id for slice_file in presenter.slices] == [VALIDATOR_SESSION]


def test_should_refuse_cf102_when_no_transcript_is_kept_for_the_agent(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeTranscripts())

    # Act
    act = lambda: target.execute(SessionLogRequest("lab-1-dev", story_id=STORY))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN
    assert "30 days" in caught.value.message


def test_should_refuse_cf102_when_the_agent_has_no_session_record(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeTranscripts())

    # Act
    act = lambda: target.execute(SessionLogRequest("architect", story_id=STORY))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_refuse_cf102_when_the_story_has_no_run_state_window(tmp_path):
    # Arrange
    records = _records()
    records.files[f"runs/{STORY}/state.jsonl"] = []
    target = _target(tmp_path, FakeTranscripts({DEV_SESSION: [_entry("user")]}), records)

    # Act
    act = lambda: target.execute(SessionLogRequest("lab-1-dev", story_id=STORY))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_slice_one_session_when_a_session_id_is_named(tmp_path):
    # Arrange
    transcripts = FakeTranscripts({DEV_SESSION: [_entry("user")], VALIDATOR_SESSION: [_entry("user")]})
    target = _target(tmp_path, transcripts)

    # Act
    presenter = target.execute(SessionLogRequest("lab-1-dev", session_id=DEV_SESSION))

    # Assert
    assert (transcripts.sliced, len(presenter.slices)) == ([DEV_SESSION], 1)


def test_should_slice_the_whole_session_under_its_own_id_when_no_story_is_named(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeTranscripts({DEV_SESSION: [_entry("user")]}))
    expected = tmp_path / "slices" / DEV_SESSION

    # Act
    presenter = target.execute(SessionLogRequest("lab-1-dev"))

    # Assert
    assert presenter.slices[0].path == str(expected / f"lab-1-dev-{DEV_SESSION}-0.jsonl")


def test_should_write_an_empty_slice_when_every_turn_is_outside_the_windows(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeTranscripts({DEV_SESSION: []}))

    # Act
    presenter = target.execute(SessionLogRequest("lab-1-dev", story_id=STORY))

    # Assert
    assert (presenter.slices[0].entries, presenter.slices[0].compacted) == (0, False)


def test_should_refuse_cf102_when_the_named_session_is_not_recorded(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeTranscripts({DEV_SESSION: [_entry("user")]}))

    # Act
    act = lambda: target.execute(
        SessionLogRequest("lab-1-dev", session_id="9c3d4e5f-6a7b-4c8d-9e0f-1a2b3c4d5e6f")
    )

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_replace_the_slice_file_when_the_same_query_runs_again(tmp_path):
    # Arrange
    target = _target(tmp_path, FakeTranscripts({DEV_SESSION: [_entry("user")]}))
    request = SessionLogRequest("lab-1-dev", story_id=STORY)
    folder = tmp_path / "slices" / STORY
    folder.mkdir(parents=True)
    path = folder / f"lab-1-dev-{STORY}-0.jsonl"
    path.write_text("junk from an earlier read\n", encoding="utf-8")

    # Act
    target.execute(request)

    # Assert
    assert "junk" not in path.read_text()
