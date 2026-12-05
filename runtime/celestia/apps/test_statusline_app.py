import io
import json

from celestia.apps import statusline_app
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository

SESSION_ID = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
STATUS_LINE = {
    "session_id": SESSION_ID,
    "model": {"id": "claude-sonnet-5-5"},
    "cost": {"total_cost_usd": 3.41},
    "context_window": {"used_percentage": 22},
    "rate_limits": {"five_hour": {"used_percentage": 37.5, "resets_at": 1793635200}},
}
LINE = "Albedo · Dev Agent · claude-sonnet-5-5 high · 0 sub · $3.41 · ctx 22 · 5h 37.5"


def _home(tmp_path):
    home = FactoryHome(tmp_path / "home")
    home.registry.mkdir(parents=True)
    JsonRegistryRepository(home.sessions_file).save(
        make_session(
            agent_id="lab-1-dev", role=Role.DEV, session_id=SESSION_ID, pid=48211, display_name="Albedo"
        )
    )
    transcript = home.claude_config / "projects" / "-w" / f"{SESSION_ID}.jsonl"
    transcript.parent.mkdir(parents=True)
    session_log = home.factory_root / "labs" / "lab-1" / "agents" / "lab-1-dev" / "sessions.jsonl"
    session_log.parent.mkdir(parents=True)
    session_log.write_text(
        json.dumps(
            {
                "id": "0198c0de-0000-7000-8000-000000000001",
                "time": "2026-11-02T09:00:00.000Z",
                "agent": "runner",
                "kind": "session.started",
                "request_id": f"runner:session:{SESSION_ID}:start",
                "agent_id": "lab-1-dev",
                "session_id": SESSION_ID,
                "resumed": False,
                "display_name": "Albedo",
                "cwd": "/w/lab-1",
                "model": "claude-sonnet-5-5",
                "effort": "high",
                "autocompact_window": 500000,
                "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
                "transcript": str(transcript),
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return home


def _run(home, text):
    sink = io.StringIO()
    statusline_app.main(
        environment={"FACTORY_HOME": str(home.root)},
        source=io.StringIO(text),
        sink=sink,
    )
    return sink.getvalue()


def test_should_print_the_line_and_write_the_reading_when_the_status_line_document_arrives(tmp_path):
    # Arrange
    home = _home(tmp_path)

    # Act
    printed = _run(home, json.dumps(STATUS_LINE))

    # Assert
    assert printed == f"{LINE}\n"
    document = json.loads((home.meter / f"{SESSION_ID}.json").read_text(encoding="utf-8"))
    assert (document["session_id"], document["cost_usd"]) == (SESSION_ID, 3.41)
    assert document["five_hour"]["used_pct"] == 37.5
    assert document["context_used_pct"] == 22.0


def test_should_print_one_sub_when_the_transcript_holds_a_subagent_start_without_its_result(tmp_path):
    # Arrange
    home = _home(tmp_path)
    transcript = home.claude_config / "projects" / "-w" / f"{SESSION_ID}.jsonl"
    transcript.write_text(
        json.dumps(
            {
                "type": "assistant",
                "message": {"content": [{"type": "tool_use", "id": "t-1", "name": "Agent"}]},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    # Act
    printed = _run(home, json.dumps(STATUS_LINE))

    # Assert
    assert printed == f"{LINE.replace('0 sub', '1 sub')}\n"


def test_should_print_a_dash_and_write_nothing_when_the_input_is_not_json(tmp_path):
    # Arrange
    home = _home(tmp_path)

    # Act
    printed = _run(home, "hello")

    # Assert
    assert printed == "—\n"
    assert not home.meter.exists() or list(home.meter.iterdir()) == []


def test_should_print_a_dash_and_exit_zero_when_the_factory_home_is_missing(tmp_path):
    # Arrange
    sink = io.StringIO()

    # Act
    statusline_app.main(environment={}, source=io.StringIO(json.dumps(STATUS_LINE)), sink=sink)

    # Assert
    assert sink.getvalue() == "—\n"


def test_should_replace_the_reading_with_one_file_when_two_refreshes_arrive(tmp_path):
    # Arrange
    home = _home(tmp_path)
    _run(home, json.dumps(STATUS_LINE))

    # Act
    _run(home, json.dumps(STATUS_LINE | {"cost": {"total_cost_usd": 4.0}}))

    # Assert
    assert sorted(path.name for path in home.meter.iterdir()) == [f"{SESSION_ID}.json"]
    document = json.loads((home.meter / f"{SESSION_ID}.json").read_text(encoding="utf-8"))
    assert document["cost_usd"] == 4.0
