from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.control.control_controller import ControlController
from celestia.modules.control.usecases.fakes import (
    FakeBlueprints,
    FakeBus,
    FakeClaude,
    FakeClaudeConfig,
    FakeConfig,
    FakeDeployRuntime,
    FakeHealth,
    FakeLoadAppEnv,
    FakeLocks,
    FakePermissions,
    FakePower,
    FakePrepareClaudeCode,
    FakeRegistry,
    FakeSkills,
    FakeSnapshots,
)
from celestia.modules.control.usecases.get_status_usecase import GetStatusUseCase
from celestia.modules.control.usecases.pause_factory_usecase import PauseFactoryUseCase
from celestia.modules.control.usecases.resume_factory_usecase import ResumeFactoryUseCase
from celestia.modules.control.usecases.set_hold_usecase import SetHoldUseCase
from celestia.modules.control.usecases.start_factory_usecase import StartFactoryUseCase
from celestia.modules.control.usecases.stop_factory_usecase import StopFactoryUseCase
from celestia.modules.control.usecases.watch_power_usecase import WatchPowerUseCase
from celestia.modules.github_writes.usecases.fakes import FakeGitHub
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.usecases.fakes import FakeRecords, FakeStops, FakeTmux
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

USER = Caller()
SINCE = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


BLUEPRINT = ["intent/i.md", "prds/p.md", "architecture/a.md", "design/d.md", "SPEC.md", "holdouts/h.md"]
RELATIVE = Path(".ai-aftifacts/planning-artifacts")


@pytest.fixture
def controller(config):
    def build(*problems):
        health = FakeHealth()
        health.open = {problem.key: problem for problem in problems}
        power, snapshots, registry = FakePower(), FakeSnapshots(), FakeRegistry()
        records, bus, stops = FakeRecords(), FakeBus(), FakeStops()
        start = StartFactoryUseCase(
            FakeBlueprints(
                {
                    Path("/bp"): BLUEPRINT,
                    Path("/product") / RELATIVE: BLUEPRINT,
                    FactoryHome(Path("/home")).work / "staging" / RELATIVE: BLUEPRINT,
                }
            ),
            FakeConfig(config),
            FakeClaude(),
            bus,
            FakeGit(),
            FakePermissions(),
            FakeAppToken(),
            FakeGitHub(),
            "https://github.com/acme/shop.git",
            FactoryHome(Path("/home")),
            health,
            registry,
            FakeLocks(),
            FakeClaudeConfig(),
            FakeDeployRuntime(),
            FakePrepareClaudeCode(),
            FakeLoadAppEnv(),
            power,
            stops,
            records,
            FakeSkills(),
        )
        watch_power = WatchPowerUseCase(power, snapshots, health, FakeConfig(config))
        return ControlController(
            start,
            GetStatusUseCase(health, stops, registry, snapshots, records, FakeConfig(config), None),
            watch_power,
            PauseFactoryUseCase(power, snapshots, registry, records, bus, health),
            ResumeFactoryUseCase(power, snapshots, registry, records, bus, health),
            StopFactoryUseCase(stops, registry, records, bus, health),
            SetHoldUseCase(snapshots, registry, FakeConfig(config), health, FakeTmux(), records, stops),
            FakeDeployRuntime(),
        )

    return build


def test_should_answer_running_with_no_agent_when_status_is_asked(controller):
    # Arrange
    target = controller()

    # Act
    result = target.status(USER, {})

    # Assert
    assert result.to_dict() == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {
            "state": "running",
            "summary": (
                "Running. No Agent runs yet.\n"
                "Budget used today: 0 %. No health problem.\n"
                "No question for you."
            ),
            "agents": [],
            "budget_used": 0.0,
            "open_escalations": 0,
            "guard": "normal",
            "health_problems": [],
            "runtime_sha": None,
            "ended": [],
        },
    }


def test_should_count_open_health_problems_when_status_is_asked(controller):
    # Arrange
    problem = HealthProblem("config", "factory.toml: required settings are empty: budget_usd_per_day", SINCE)
    target = controller(problem)

    # Act
    result = target.status(USER, {})

    # Assert
    assert result.data["summary"].splitlines()[1] == "Budget used today: 0 %. 1 health problem."
    assert result.data["health_problems"] == ["factory.toml: required settings are empty: budget_usd_per_day"]


def test_should_name_blueprint_when_start_is_called(controller):
    # Arrange
    target = controller()

    # Act
    result = target.start(USER, {"blueprint_path": "/bp", "blueprint_relative_path": RELATIVE.as_posix()})

    # Assert
    assert result.data["summary"].startswith("Started on /bp.")


def test_should_answer_paused_and_running_when_pause_and_resume_are_called(controller):
    # Arrange
    target = controller()

    # Act
    paused = target.pause(USER, {})
    running = target.resume(USER, {})

    # Assert
    assert (paused.data["state"], running.data["state"]) == ("paused", "running")


def test_should_answer_stopped_at_once_when_stop_has_no_session(controller):
    # Arrange
    target = controller()

    # Act
    result = target.stop(USER, {})

    # Assert
    assert result.data["summary"].startswith("Stopped.")


def test_should_raise_cf102_when_hold_names_no_agent(controller):
    # Arrange
    target = controller()

    # Act
    act = lambda: target.hold(USER, {"agent_id": "nobody", "hold": True})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RECORD_UNKNOWN


@pytest.mark.parametrize(
    ("method", "params"),
    [
        ("start", {}),
        ("start", {"blueprint_relative_path": "bp"}),
        ("start", {"product_path": "/product", "blueprint_relative_path": "bp"}),
        ("start", {"product_path": "product"}),
        ("start", {"product_path": ""}),
        ("start", {"blueprint_path": ""}),
        ("start", {"blueprint_path": 3}),
        ("start", {"blueprint_path": "/bp", "extra": 1}),
        ("start", {"blueprint_path": "bp"}),
        ("status", {"extra": 1}),
        ("pause", {"extra": 1}),
        ("resume", {"extra": 1}),
        ("stop", {"extra": 1}),
        ("hold", {"agent_id": "", "hold": True}),
        ("hold", {"agent_id": "po", "hold": "yes"}),
        ("hold", {"agent_id": "po", "hold": True, "extra": 1}),
    ],
)
def test_should_raise_cf101_when_params_do_not_match_the_schema(controller, method, params):
    # Arrange
    target = controller()

    # Act
    act = lambda: getattr(target, method)(USER, params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID


def test_should_refuse_cf302_when_hold_names_neither_action(controller):
    # Arrange
    target = controller()

    # Act
    act = lambda: target.hold(USER, {"agent_id": "po"})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID


def test_should_start_on_the_product_root_when_start_names_no_blueprint(controller):
    # Arrange
    target = controller()

    # Act
    result = target.start(USER, {"product_path": "/product"})

    # Assert
    assert result.data["summary"].startswith("Started on /product.")
