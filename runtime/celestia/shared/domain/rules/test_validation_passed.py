from datetime import UTC, datetime

from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.validation_passed import validation_passed

NOW = datetime(2026, 12, 6, 2, 35, tzinfo=UTC)
STORY = "todo-cli.setup-readme"
LAB = "lab-1"
SHA = "42452415a1b2c3d4e5f60718293a4b5c6d7e8f90"
OTHER_SHA = "0f1e2d3c4b5a69788796a5b4c3d2e1f009182736"
VALIDATOR_ID = f"{LAB}-validator"


def _run(state=RunState.VALIDATING, sha=SHA, validated_sha=SHA):
    return Run(STORY, state, LAB, sha=sha, validated_sha=validated_sha)


def _result(sha=SHA, result="pass", scenario="HS-01", criterion=None):
    fields = {"story_id": STORY, "sha": sha, "result": result}
    if criterion is None:
        fields["scenario_id"] = scenario
    else:
        fields["criterion"] = criterion
    return Record.create("lab-1-validator", "holdout.result", f"holdout:{sha}:{fields}", fields, NOW)


def _validator(status=SessionStatus.IDLE):
    return make_session(
        VALIDATOR_ID, Role.VALIDATOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", 48211, status=status
    )


def test_should_pass_when_every_result_at_the_validated_sha_passes_and_the_validator_is_idle():
    # Arrange
    target = validation_passed
    run = _run()
    holdouts = [_result(), _result(scenario="HS-02")]

    # Act
    answer = target(run, holdouts, _validator())

    # Assert
    assert answer is True


def test_should_not_pass_when_one_result_at_the_sha_fails():
    # Arrange
    target = validation_passed
    holdouts = [_result(), _result(scenario="HS-02", result="fail")]

    # Act
    answer = target(_run(), holdouts, _validator())

    # Assert
    assert answer is False


def test_should_not_pass_when_the_validator_is_busy():
    # Arrange
    target = validation_passed

    # Act
    answer = target(_run(), [_result()], _validator(SessionStatus.BUSY))

    # Assert
    assert answer is False


def test_should_pass_when_the_dm_moved_the_run_after_the_validation_passed():
    # Arrange: the announce must not need the run to stay `validating` (R1-15-1).
    target = validation_passed

    # Act
    answer = target(_run(state=RunState.PARKED), [_result()], _validator())

    # Assert
    assert answer is True


def test_should_not_pass_when_the_run_never_recorded_a_validated_sha():
    # Arrange
    target = validation_passed

    # Act
    answer = target(_run(validated_sha=None), [_result()], _validator())

    # Assert
    assert answer is False


def test_should_pass_on_the_recorded_results_when_no_record_names_how_many_a_validation_owes():
    # Arrange: the accepted limit: a Validator that stopped after two of five checks is `idle` and the
    # runner cannot know the expected count (spec 9.15, Implementation Note 5).
    target = validation_passed
    holdouts = [_result(), _result(scenario="HS-02")]

    # Act
    answer = target(_run(), holdouts, _validator())

    # Assert
    assert answer is True


def test_should_not_pass_when_no_result_names_the_validated_sha():
    # Arrange
    target = validation_passed
    holdouts = [_result(sha=OTHER_SHA)]

    # Act
    answer = target(_run(), holdouts, _validator())

    # Assert
    assert answer is False


def test_should_keep_a_scenario_and_a_criterion_with_one_id_apart_when_only_one_fails():
    # Arrange: a failing criterion must not hide behind a passing Scenario of the same id.
    target = validation_passed
    holdouts = [_result(scenario="AC-1"), _result(criterion="AC-1", result="fail")]

    # Act
    answer = target(_run(), holdouts, _validator())

    # Assert
    assert answer is False
