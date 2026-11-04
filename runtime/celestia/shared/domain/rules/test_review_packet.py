"""Story 5.2: the `reviewing` gate and the packet the Review Lead reviews (FR-9, AD-21, `CF304`).

Every row of the spec's I/O matrix is one case here: the ready SHA, a red check, a check that has not
finished, no check at all, a weakened carrier, another SHA, no validated SHA, a failed Scenario, a rerun
and no Scenario. The exact packet lines are asserted as one text, because the Review Lead reads them.
"""

from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.review_packet import (
    NO_SCENARIO,
    review_packet,
    review_refusal,
)
from celestia.shared.domain.types.github_objects import CheckRun

SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
OTHER_SHA = "9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e"
NOW = datetime(2026, 11, 4, 9, 0, tzinfo=UTC)
GATE = CheckRun("factory-quality", "completed", "success")
TESTS = CheckRun("factory-quality/tests", "completed", "success")
WEAKENED = CheckRun("quality-weakened", "completed", "neutral")


def _holdout(scenario_id: str, result: str, sha: str = SHA) -> Record:
    return Record.create(
        "lab-1-validator",
        "holdout.result",
        f"lab-1-validator:holdout:{scenario_id}:{sha}:{result}",
        {"target": "story", "scenario_id": scenario_id, "sha": sha, "result": result, "story_id": "4-2"},
        NOW,
    )


@pytest.mark.parametrize(
    ("checks", "holdouts", "validated_sha", "expected"),
    [
        ((GATE, TESTS), (_holdout("HS-07", "pass"),), SHA, None),
        (
            (GATE, CheckRun("factory-quality/tests", "completed", "failure")),
            (),
            SHA,
            "factory-quality is not green at `3f9a1c2`: factory-quality/tests: failure",
        ),
        (
            (GATE, CheckRun("factory-quality/tests", "in_progress", None)),
            (),
            SHA,
            "factory-quality is not green at `3f9a1c2`: factory-quality/tests: in_progress",
        ),
        ((), (), SHA, "no check ran at `3f9a1c2`"),
        (
            (GATE, CheckRun("quality-weakened", "completed", "neutral")),
            (_holdout("HS-07", "pass"),),
            SHA,
            None,
        ),
        (
            (GATE, CheckRun("factory-quality/tests", "completed", "skipped")),
            (_holdout("HS-07", "pass"),),
            SHA,
            "factory-quality is not green at `3f9a1c2`: factory-quality/tests: skipped",
        ),
        (
            (GATE,),
            (),
            "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b",
            "the App Validator validated `c41f7a9`, not `3f9a1c2`; review the SHA it validated",
        ),
        (
            (GATE,),
            (),
            None,
            "the App Validator validated no SHA for this Story; take it to `validating` with the PR SHA",
        ),
        ((GATE,), (_holdout("HS-07", "fail"),), SHA, "Holdout Scenario HS-07 failed at `3f9a1c2`"),
        (
            (GATE,),
            (_holdout("HS-07", "fail"), _holdout("HS-07", "pass")),
            SHA,
            None,
        ),
        (
            (GATE,),
            (),
            SHA,
            "no Holdout Scenario ran at `3f9a1c2`; the App Validator proved nothing about this Story",
        ),
        (
            (GATE,),
            (_holdout("HS-07", "fail", OTHER_SHA),),
            SHA,
            "no Holdout Scenario ran at `3f9a1c2`; the App Validator proved nothing about this Story",
        ),
    ],
    ids=[
        "ready",
        "ci-red",
        "ci-unfinished",
        "ci-absent",
        "weakened",
        "ci-skipped",
        "other-sha",
        "no-validation",
        "holdout-failed",
        "holdout-rerun",
        "no-holdouts",
        "other-sha-holdout",
    ],
)
def test_should_answer_the_gate_when_the_sha_is_reviewed(checks, holdouts, validated_sha, expected):
    # Arrange
    target = review_refusal

    # Act
    refusal = target(checks, holdouts, SHA, validated_sha)

    # Assert
    assert refusal == expected


def test_should_name_every_failing_check_when_two_checks_fail():
    # Arrange
    checks = (
        CheckRun("factory-quality/lint", "completed", "failure"),
        GATE,
        CheckRun("factory-quality/types", "completed", "failure"),
    )
    target = review_refusal

    # Act
    refusal = target(checks, (), SHA, SHA)

    # Assert
    assert refusal == (
        "factory-quality is not green at `3f9a1c2`: "
        "factory-quality/lint: failure, factory-quality/types: failure"
    )


def test_should_write_the_whole_packet_when_the_sha_is_ready():
    # Arrange
    checks = (CheckRun("quality-weakened", "completed", "neutral"), GATE, TESTS)
    holdouts = (_holdout("HS-07", "pass"),)
    target = review_packet

    # Act
    packet = target(SHA, checks, holdouts)

    # Assert
    assert packet == (
        "## CI at 3f9a1c2\n"
        "factory-quality: success\n"
        "factory-quality/tests: success\n"
        "quality-weakened: neutral\n"
        "\n"
        "## Holdout Scenarios at 3f9a1c2\n"
        "HS-07: pass"
    )


def test_should_write_the_status_of_a_check_that_did_not_finish_when_the_packet_is_built():
    # Arrange
    checks = (GATE, CheckRun("factory-quality/tests", "in_progress", None))
    target = review_packet

    # Act
    packet = target(SHA, checks, ())

    # Assert
    assert packet.splitlines()[2] == "factory-quality/tests: in_progress"


def test_should_write_the_last_result_of_a_scenario_when_the_validator_reran_it():
    # Arrange
    holdouts = (_holdout("HS-07", "fail"), _holdout("HS-07", "pass"))
    target = review_packet

    # Act
    packet = target(SHA, (GATE,), holdouts)

    # Assert
    assert packet.splitlines()[-1] == "HS-07: pass"


def test_should_write_that_no_scenario_ran_when_the_story_has_no_holdout_at_the_sha():
    # Arrange
    holdouts = (_holdout("HS-07", "pass", OTHER_SHA),)
    target = review_packet

    # Act
    packet = target(SHA, (GATE,), holdouts)

    # Assert
    assert packet.splitlines()[-1] == NO_SCENARIO
