import copy
import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.control.models.requests.get_status_request import GetStatusRequest
from celestia.modules.control.usecases.fakes import (
    FakeConfig,
    FakeHealth,
    FakeRecords,
    FakeRegistry,
    FakeSnapshots,
)
from celestia.modules.control.usecases.get_status_usecase import GetStatusUseCase
from celestia.modules.sessions.usecases.fakes import FakeStops
from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import (
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.escalation import ESCALATION_LOG
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REPO = Path(__file__).resolve().parents[5]
DESIGNS = (
    REPO
    / ".ai-aftifacts"
    / "planning-artifacts"
    / "architecture"
    / "architecture-celestia-factory-2026-10-29"
    / "designs"
)
API = DESIGNS / "03-ingress-api" / "_api.json"
COMMON = DESIGNS / "06-data-modeling" / "_common.schema.json"

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
BUDGET_92 = {
    "day": "2026-11-02",
    "budget_usd": 100.0,
    "spent_usd": 92.0,
    "by_role": {"dev": 92.0},
    "guard": "claims-stopped",
    "updated_at": "2026-11-02T09:12:35Z",
}


def _target(
    sessions=(),
    documents=None,
    problems=(),
    shutdown=None,
    records=None,
    config=None,
    config_error=None,
    runtime_sha=None,
):
    health = FakeHealth()
    health.open = {problem.key: problem for problem in problems}
    return GetStatusUseCase(
        health,
        FakeStops(shutdown),
        FakeRegistry(sessions),
        FakeSnapshots(documents),
        FakeRecords(records),
        FakeConfig(
            config or SimpleNamespace(term_set=TermSet("teyvat", "Name this Domain.", {})),
            error=config_error,
        ),
        runtime_sha,
    )


def test_should_answer_running_with_no_agent_when_the_registry_is_empty():
    # Arrange
    target = _target()

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.to_data() == {
        "state": "running",
        "summary": (
            "Running. No Agent runs yet.\nBudget used today: 0 %. No health problem.\nNo question for you."
        ),
        "agents": [],
        "budget_used": 0.0,
        "open_escalations": 0,
        "guard": "normal",
        "health_problems": [],
        "runtime_sha": None,
        "ended": [],
    }


def test_should_count_each_agent_state_when_the_registry_has_sessions():
    # Arrange
    target = _target(
        [
            make_session("po", Role.PO, "s-po", 1, display_name="Nahida", status=SessionStatus.BUSY),
            make_session("architect", Role.ARCHITECT, "s-ar", 2, display_name="Zhongli"),
            make_session(
                "review-lead",
                Role.REVIEW_LEAD,
                "s-rl",
                3,
                display_name="Neuvillette",
                status=SessionStatus.BLOCKED,
            ),
        ],
        documents={"control.json": {"paused": False, "holds": ["architect"]}},
    )

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.summary.splitlines() == [
        "Running. 1 working, 1 blocked, 1 held.",
        "Budget used today: 0 %. No health problem.",
        "Neuvillette is blocked. Look in its tab. No question for you.",
    ]
    assert [(agent.agent_id, agent.status, agent.hold) for agent in result.agents] == [
        ("po", "busy", False),
        ("architect", "starting", True),
        ("review-lead", "blocked", False),
    ]


def test_should_say_paused_with_the_budget_and_the_guard_when_a_pause_is_recorded():
    # Arrange
    target = _target(documents={"control.json": {"paused": True}, "budget.json": BUDGET_92})

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.to_data()["state"] == "paused"
    assert result.to_data()["budget_used"] == 0.92
    assert result.to_data()["guard"] == "claims-stopped"
    assert result.summary.splitlines() == [
        "Paused. No Agent runs yet.",
        "Budget used today: 92 %. Guard on: claims stopped. No health problem.",
        "No question for you.",
    ]


def test_should_name_the_reason_when_the_pause_came_from_a_rate_limit():
    # Arrange
    reason = "The plan rate limit was reached; the Factory waits for the reset."
    target = _target(documents={"control.json": {"paused": True, "pause_reason": reason}})

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.summary.splitlines()[0] == f"Paused. No Agent runs yet. {reason}"
    assert len(result.summary.splitlines()) == 3


def test_should_keep_the_plain_pause_when_the_reason_is_the_users_own_pause():
    # Arrange
    target = _target(documents={"control.json": {"paused": True, "pause_reason": "User asked"}})

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.summary.splitlines()[0] == "Paused. No Agent runs yet."


def test_should_name_every_open_health_problem_when_the_health_file_has_some():
    # Arrange
    target = _target(
        problems=[
            HealthProblem("config", "factory.toml is missing.", NOW),
            HealthProblem("claude-agents", "claude agents --json failed twice in a row.", NOW),
        ]
    )

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.health_problems == (
        "factory.toml is missing.",
        "claude agents --json failed twice in a row.",
    )
    assert result.summary.splitlines()[1].endswith("2 health problems.")


def test_should_still_count_a_hold_when_its_agent_has_no_session():
    # Arrange
    target = _target(documents={"control.json": {"paused": False, "holds": ["po"]}})

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.summary.splitlines()[0] == "Running. 1 held."
    assert [(agent.agent_id, agent.display_name, agent.status, agent.hold) for agent in result.agents] == [
        ("po", "po", "down", True)
    ]


def test_should_answer_running_stopping_when_a_stop_is_in_progress():
    # Arrange
    target = _target(shutdown=Shutdown(stopping=True, started_at=NOW))

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.state == "running"
    assert result.summary.splitlines()[0] == "Stopping. Each Agent saves its work first."


@pytest.mark.parametrize("mode", [ShutdownMode.SESSION, ShutdownMode.RESTART])
def test_should_answer_running_when_the_record_is_not_a_factory_stop(mode):
    # Arrange
    stop = Shutdown(stopping=True, started_at=NOW, mode=mode)
    target = _target(shutdown=stop)

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert (result.state, result.summary.splitlines()[0]) == ("running", "Running. No Agent runs yet.")


def test_should_answer_stopped_when_the_stop_ended():
    # Arrange
    target = _target(shutdown=Shutdown(stopping=False, started_at=NOW, finished_at=NOW))

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.state == "stopped"
    assert result.summary.splitlines()[0] == "Stopped. No Agent runs."


def test_should_list_each_ended_agent_with_its_reason_when_the_stop_is_finished():
    # Arrange
    step = SessionShutdown("po", ShutdownPhase.DONE, NOW, term_at=NOW, end_reason="stop")
    target = _target(
        shutdown=Shutdown(stopping=False, started_at=NOW, finished_at=NOW, sessions=(step,)),
        config=_names({"po": "Nahida"}),
    )

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    data = result.to_data()
    assert data["ended"] == [{"agent_id": "po", "reason": "stop", "at": "2026-11-02T09:00:00Z"}]
    assert {"agent_id": "po", "display_name": "Nahida", "status": "down"} == {
        key: data["agents"][0][key] for key in ("agent_id", "display_name", "status")
    }


def test_should_list_five_ended_agents_with_their_own_reason_when_the_stop_is_finished():
    # Arrange
    steps = tuple(
        SessionShutdown(agent_id, ShutdownPhase.DONE, NOW, term_at=NOW, end_reason=reason)
        for agent_id, reason in (
            ("po", "stop"),
            ("architect", "epic-restart"),
            ("delivery-manager", "stop"),
            ("review-lead", "stop"),
            ("operations-director", "crash"),
        )
    )
    target = _target(
        shutdown=Shutdown(stopping=False, started_at=NOW, finished_at=NOW, sessions=steps),
        config=_names({step.agent_id: f"Name {index}" for index, step in enumerate(steps)}),
    )

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    data = result.to_data()
    assert [entry["agent_id"] for entry in data["ended"]] == [
        "po",
        "architect",
        "delivery-manager",
        "review-lead",
        "operations-director",
    ]
    assert [entry["reason"] for entry in data["ended"]] == [
        "stop",
        "epic-restart",
        "stop",
        "stop",
        "crash",
    ]
    assert [agent["display_name"] for agent in data["agents"]] == [
        "Name 0",
        "Name 1",
        "Name 2",
        "Name 3",
        "Name 4",
    ]


def test_should_list_no_ended_agent_when_a_done_step_was_never_terminated():
    # Arrange
    step = SessionShutdown("po", ShutdownPhase.DONE, NOW)
    target = _target(
        shutdown=Shutdown(stopping=False, started_at=NOW, finished_at=NOW, sessions=(step,)),
        config=_names({"po": "Nahida"}),
    )

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.to_data()["ended"] == []
    assert [agent.agent_id for agent in result.agents] == []


def test_should_name_the_fixed_id_when_the_term_set_cannot_read_for_ended_agents():
    # Arrange
    step = SessionShutdown("po", ShutdownPhase.DONE, NOW, term_at=NOW, end_reason="stop")
    target = _target(
        shutdown=Shutdown(stopping=False, started_at=NOW, finished_at=NOW, sessions=(step,)),
        config_error=FactoryError(ErrorCode.CONFIG_INVALID, "term-sets/teyvat.toml: names.po: bad"),
    )

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.to_data()["ended"] == [{"agent_id": "po", "reason": "stop", "at": "2026-11-02T09:00:00Z"}]
    assert [agent.display_name for agent in result.agents] == ["po"]


def test_should_list_a_held_ended_agent_once_with_its_display_name():
    # Arrange
    step = SessionShutdown("po", ShutdownPhase.DONE, NOW, term_at=NOW, end_reason="stop")
    target = _target(
        documents={"control.json": {"paused": False, "holds": ["po"]}},
        shutdown=Shutdown(stopping=False, started_at=NOW, finished_at=NOW, sessions=(step,)),
        config=_names({"po": "Nahida"}),
    )

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    [agent] = [view for view in result.agents if view.agent_id == "po"]
    assert (agent.agent_id, agent.display_name, agent.hold, str(agent.state)) == (
        "po",
        "Nahida",
        True,
        "held",
    )
    assert result.to_data()["ended"] == [{"agent_id": "po", "reason": "stop", "at": "2026-11-02T09:00:00Z"}]


@pytest.mark.parametrize("mode", [ShutdownMode.RESTART, ShutdownMode.SESSION])
def test_should_list_no_ended_agent_when_the_record_is_not_a_factory_stop(mode):
    # Arrange
    step = SessionShutdown("po", ShutdownPhase.DONE, NOW, term_at=NOW, end_reason="epic-restart")
    target = _target(
        shutdown=Shutdown(stopping=False, started_at=NOW, finished_at=NOW, sessions=(step,), mode=mode)
    )

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.to_data()["ended"] == []


def test_should_validate_the_status_data_against_the_published_schema():
    # Arrange
    step = SessionShutdown("po", ShutdownPhase.DONE, NOW, term_at=NOW, end_reason="stop")
    target = _target(
        shutdown=Shutdown(stopping=False, started_at=NOW, finished_at=NOW, sessions=(step,)),
        config=_names({"po": "Nahida"}),
    )
    schema, validator = _status_output_schema()

    # Act
    result = target.execute(GetStatusRequest())
    errors = list(validator.iter_errors(result.to_data()))

    # Assert
    assert schema["properties"]["ended"]["items"]["required"] == ["agent_id", "reason", "at"]
    assert errors == []


def _names(names: dict[str, str]) -> SimpleNamespace:
    return SimpleNamespace(term_set=TermSet("teyvat", "Name this Domain.", names))


def _status_output_schema():
    """The `control.status` `output` from the design package, with its `common:` refs resolved."""
    if not API.exists():
        pytest.skip("the design package is not in this checkout")
    api = json.loads(API.read_text(encoding="utf-8"))
    output = next(entry for entry in api if entry["name"] == "control.status")["output"]
    common = json.loads(COMMON.read_text(encoding="utf-8"))["$defs"]

    def resolve(node):
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("common:"):
                return copy.deepcopy(common[ref.split(":", 1)[1]])
            return {key: resolve(value) for key, value in node.items()}
        if isinstance(node, list):
            return [resolve(value) for value in node]
        return node

    from jsonschema import Draft202012Validator

    resolved = resolve(output)
    return resolved, Draft202012Validator(resolved)


def test_should_show_nothing_spent_when_the_budget_file_is_broken():
    # Arrange
    target = _target(documents={"budget.json": {"day": 3}})

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert (result.budget_used, result.guard) == (0.0, "normal")


def test_should_answer_each_agents_plain_state_when_the_status_is_read_as_data():
    # Arrange
    target = _target(
        [
            make_session("po", Role.PO, "s-po", 1, status=SessionStatus.BUSY),
            make_session("architect", Role.ARCHITECT, "s-ar", 2),
        ],
        documents={"control.json": {"paused": False, "holds": ["architect"]}},
    )

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert [entry["state"] for entry in result.to_data()["agents"]] == ["working", "held"]


def _escalation(request_id: str) -> Record:
    fields = {
        "issue": 57,
        "escalation_kind": "rescue",
        "question": "Should a locked account unlock by itself?",
        "context": "PR 42 failed review 5 times.",
        "options": ["Unlock", "Admin unlocks only"],
        "recommendation": "Unlock",
        "default": "Wait",
        "default_safe": True,
        "deadline": "2026-11-03T09:00:00Z",
    }
    return Record.create("delivery-manager", "escalation.opened", request_id, fields, NOW)


def test_should_count_the_question_when_an_escalation_waits():
    # Arrange
    target = _target(records={ESCALATION_LOG: [_escalation("delivery-manager:escalation:1")]})

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.to_data()["open_escalations"] == 1
    assert result.to_data()["summary"].endswith("1 question for you.")


def test_should_count_no_question_when_the_escalation_was_answered():
    # Arrange
    opened = _escalation("delivery-manager:escalation:1")
    answered = Record.create(
        "delivery-manager",
        "escalation.answered",
        "delivery-manager:answer:1",
        {"escalation_id": opened.id, "decision_id": "0199a6f0-0300-7000-8000-000000000300"},
        NOW,
    )
    target = _target(records={ESCALATION_LOG: [opened, answered]})

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.to_data()["open_escalations"] == 0
    assert result.to_data()["summary"].endswith("No question for you.")


def test_should_name_the_runtime_the_runner_started_from_when_it_runs_a_deploy():
    # Arrange
    sha = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"
    target = _target(runtime_sha=sha)

    # Act
    result = target.execute(GetStatusRequest())

    # Assert
    assert result.to_data()["runtime_sha"] == sha
