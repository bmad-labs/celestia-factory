from datetime import UTC, datetime

import pytest

from celestia.modules.story.models.requests.holdout_result_request import HoldoutResultRequest
from celestia.modules.story.usecases import record_holdout_result_usecase
from celestia.modules.story.usecases.record_holdout_result_usecase import RecordHoldoutResultUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
VALIDATOR = Caller("lab-1-validator", Role.VALIDATOR, "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d")
SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
STORY_LOG = "runs/4-7/holdouts.jsonl"
STAGING_LOG = "grades/staging-holdouts.jsonl"
STATE_LOG = "runs/4-7/state.jsonl"


def _store(tmp_path) -> JsonlRecordRepository:
    return JsonlRecordRepository(
        tmp_path / "factory", FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )


def _validating_run(tmp_path, lab_id="lab-1") -> None:
    """Story 4-7's run as the Validator's take leaves it: `building → validating` by `lab_id`."""
    _store(tmp_path).append(
        STATE_LOG,
        Record.create(
            "lab-1-validator",
            "run.state-changed",
            "lab-1-validator:run:4-7:validating:1",
            {
                "story_id": "4-7",
                "from": "building",
                "to": "validating",
                "lab_id": lab_id,
                "lab_loop": 0,
                "review_cycle": 0,
                "sha": SHA,
            },
            NOW,
        ),
    )


def _target(tmp_path) -> RecordHoldoutResultUseCase:
    return RecordHoldoutResultUseCase(_store(tmp_path), lambda: NOW)


def _move(tmp_path, before, after, lab_loop=0) -> None:
    """One later move of the same run, as the canon table's writer leaves it."""
    _store(tmp_path).append(
        STATE_LOG,
        Record.create(
            "delivery-manager",
            "run.state-changed",
            f"seed:run:4-7:{before}:{after}:{lab_loop}",
            {
                "story_id": "4-7",
                "from": before,
                "to": after,
                "lab_id": "lab-1",
                "sha": SHA,
                "lab_loop": lab_loop,
                "review_cycle": 0,
            },
            NOW,
        ),
    )


def _request(**changes) -> HoldoutResultRequest:
    params = {
        "request_id": "lab-1-validator:holdout:4-7:HS-07:3f9a1c2b7d4e",
        "target": "story",
        "story_id": "4-7",
        "scenario_id": "HS-07",
        "sha": SHA,
        "result": "pass",
    }
    params.update(changes)
    return HoldoutResultRequest.from_params(params, VALIDATOR)


def _records(tmp_path, path):
    return _store(tmp_path).records(path)


def test_should_write_one_story_result_when_the_validator_records_a_scenario(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)

    # Act
    presented = target.execute(_request())

    # Assert
    [record] = _records(tmp_path, STORY_LOG)
    assert presented.to_data() == {"record_id": record.id}
    assert record.fields == {
        "story_id": "4-7",
        "target": "story",
        "scenario_id": "HS-07",
        "sha": SHA,
        "result": "pass",
    }


def test_should_stamp_the_bound_validator_and_the_request_id_when_a_result_is_recorded(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)

    # Act
    target.execute(_request())

    # Assert
    [record] = _records(tmp_path, STORY_LOG)
    assert (record.agent, record.kind, record.request_id) == (
        "lab-1-validator",
        "holdout.result",
        "lab-1-validator:holdout:4-7:HS-07:3f9a1c2b7d4e",
    )


def test_should_write_to_the_grades_file_without_a_story_when_the_target_is_staging(tmp_path):
    # Arrange
    target = _target(tmp_path)
    staging = _request(
        request_id="lab-1-validator:holdout:staging:HS-07:3f9a1c2b7d4e",
        target="staging",
        story_id=None,
        result="fail",
    )

    # Act
    target.execute(staging)

    # Assert
    [record] = _records(tmp_path, STAGING_LOG)
    assert record.fields == {
        "target": "staging",
        "scenario_id": "HS-07",
        "sha": SHA,
        "result": "fail",
    }
    assert _records(tmp_path, STORY_LOG) == []


def test_should_refuse_cf101_when_a_staging_result_names_a_story():
    # Arrange
    params = {
        "request_id": "lab-1-validator:holdout:staging:HS-07:3f9a1c2b7d4e",
        "target": "staging",
        "story_id": "4-7",
        "scenario_id": "HS-07",
        "sha": SHA,
        "result": "pass",
    }

    # Act
    act = lambda: HoldoutResultRequest.from_params(params, VALIDATOR)

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "story_id" in refused.value.message) == (
        ErrorCode.INPUT_INVALID,
        True,
    )


def test_should_record_a_rerun_when_the_story_came_back_to_building_after_a_failed_validation(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    _move(tmp_path, "validating", "claimed", lab_loop=1)
    _move(tmp_path, "claimed", "building")
    target = _target(tmp_path)
    rerun = _request(request_id="lab-1-validator:holdout:4-7:HS-07:rerun", result="fail")

    # Act
    presented = target.execute(rerun)

    # Assert
    [record] = _records(tmp_path, STORY_LOG)
    assert (presented.to_data(), record.fields["result"]) == ({"record_id": record.id}, "fail")


def test_should_refuse_cf101_and_write_nothing_when_no_lab_holds_the_story(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "not held by a Lab" in refused.value.message) == (
        ErrorCode.INPUT_INVALID,
        True,
    )
    assert _records(tmp_path, STORY_LOG) == []


def test_should_refuse_cf101_and_write_nothing_when_another_lab_holds_the_story(tmp_path):
    # Arrange
    _validating_run(tmp_path, lab_id="lab-2")
    target = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, "lab-2" in refused.value.message) == (
        ErrorCode.INPUT_INVALID,
        True,
    )
    assert _records(tmp_path, STORY_LOG) == []


def test_should_refuse_cf102_when_the_catalog_holds_no_holdouts_file(tmp_path, monkeypatch):
    # Arrange
    _validating_run(tmp_path)
    monkeypatch.setattr(record_holdout_result_usecase, "record_source", lambda *args, **kwargs: None)
    target = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_answer_the_first_record_and_write_nothing_when_the_request_id_repeats(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)
    first = target.execute(_request())

    # Act
    again = target.execute(_request())

    # Assert
    assert again.to_data() == first.to_data()
    assert len(_records(tmp_path, STORY_LOG)) == 1


def test_should_answer_the_first_record_when_the_request_id_repeats_after_the_run_left_validating(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)
    first = target.execute(_request())
    _move(tmp_path, "validating", "claimed", lab_loop=1)

    # Act
    again = target.execute(_request())

    # Assert
    assert again.to_data() == first.to_data()
    assert len(_records(tmp_path, STORY_LOG)) == 1


def test_should_refuse_cf104_when_the_request_id_repeats_with_another_result(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)
    target.execute(_request())

    # Act
    act = lambda: target.execute(_request(result="fail"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, len(_records(tmp_path, STORY_LOG))) == (
        ErrorCode.REQUEST_ID_REUSED,
        1,
    )


def test_should_hold_no_scenario_text_when_a_result_is_recorded(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)

    # Act
    target.execute(_request())

    # Assert
    [record] = _records(tmp_path, STORY_LOG)
    assert set(record.fields) == {"story_id", "target", "scenario_id", "sha", "result"}


def test_should_record_a_criterion_result_when_the_story_has_no_holdout_scenario(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)
    request = _request(
        request_id="lab-1-validator:holdout:4-7:criterion:3f9a1c2b7d4e",
        scenario_id=None,
        criterion="1-2-3",
    )

    # Act
    target.execute(request)

    # Assert
    [record] = _records(tmp_path, STORY_LOG)
    assert record.fields == {
        "story_id": "4-7",
        "target": "story",
        "criterion": "1-2-3",
        "sha": SHA,
        "result": "pass",
    }


def test_should_refuse_cf101_when_a_result_names_both_a_scenario_and_a_criterion(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request(criterion="1-2-3"))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.INPUT_INVALID
    assert refused.value.message == "scenario_id and criterion: a result names exactly one of the two"
    assert _records(tmp_path, STORY_LOG) == []


def test_should_refuse_cf101_when_a_result_names_neither_a_scenario_nor_a_criterion(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)

    # Act
    act = lambda: target.execute(_request(scenario_id=None))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.INPUT_INVALID
    assert refused.value.message == "scenario_id and criterion: a result names exactly one of the two"


def test_should_refuse_cf101_when_a_staging_result_names_a_criterion(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    act = lambda: target.execute(
        _request(
            request_id="lab-1-validator:holdout:staging:criterion:3f9a1c2b7d4e",
            target="staging",
            story_id=None,
            scenario_id=None,
            criterion="1-2-3",
        )
    )

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.INPUT_INVALID
    assert refused.value.message == "criterion: a staging result names a Holdout Scenario, not a criterion"
    assert _records(tmp_path, STAGING_LOG) == []


def test_should_accept_a_criterion_result_when_the_target_is_story(tmp_path):
    # Arrange
    _validating_run(tmp_path)
    target = _target(tmp_path)
    request = _request(
        request_id="lab-1-validator:holdout:4-7:story-criterion:3f9a1c2b7d4e",
        scenario_id=None,
        criterion="1-2-3",
    )

    # Act
    target.execute(request)

    # Assert
    [record] = _records(tmp_path, STORY_LOG)
    assert (record.fields["criterion"], record.fields.get("scenario_id")) == ("1-2-3", None)
