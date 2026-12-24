"""Story 5.2: the `reviewing` gate and the packet the Review Lead reviews (FR-9, AD-21, `CF304`).

Every row of the spec's I/O matrix is one case here: the ready SHA, a red check, a check that has not
finished, no check at all, a weakened carrier, another SHA, no validated SHA, a failed Scenario, a rerun
and no Scenario. The exact packet lines are asserted as one text, because the Review Lead reads them.
"""

from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.review_packet import (
    REFUSAL_LIMIT,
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
            "no Holdout or criterion result ran at `3f9a1c2`; record the Holdout or criterion result your Story needs",
        ),
        (
            (GATE,),
            (_holdout("HS-07", "fail", OTHER_SHA),),
            SHA,
            "no Holdout or criterion result ran at `3f9a1c2`; record the Holdout or criterion result your Story needs",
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
    repo_checks = (
        CheckRun("unit", "completed", "failure"),
        CheckRun("design", "in_progress", None),
        CheckRun("nightly", "completed", "skipped"),
    )
    target = review_packet

    # Act
    packet = target(SHA, checks, holdouts, repo_checks)

    # Assert
    assert packet == (
        "## CI at 3f9a1c2\n"
        "factory-quality: success\n"
        "factory-quality/tests: success\n"
        "quality-weakened: neutral\n"
        "\n"
        "## Repo checks at 3f9a1c2 (the gate does not read them)\n"
        "design: in_progress\n"
        "nightly: skipped (did not run, proves nothing)\n"
        "unit: failure\n"
        "\n"
        "## Holdout Scenarios at 3f9a1c2\n"
        "HS-07: pass"
    )


def test_should_write_the_status_of_a_check_that_did_not_finish_when_the_packet_is_built():
    # Arrange
    checks = (GATE, CheckRun("factory-quality/tests", "in_progress", None))
    target = review_packet

    # Act
    packet = target(SHA, checks, (), ())

    # Assert
    assert packet.splitlines()[2] == "factory-quality/tests: in_progress"


def test_should_write_the_last_result_of_a_scenario_when_the_validator_reran_it():
    # Arrange
    holdouts = (_holdout("HS-07", "fail"), _holdout("HS-07", "pass"))
    target = review_packet

    # Act
    packet = target(SHA, (GATE,), holdouts, ())

    # Assert
    assert packet.splitlines()[-1] == "HS-07: pass"


def test_should_write_that_no_scenario_ran_when_the_story_has_no_holdout_at_the_sha():
    # Arrange
    holdouts = (_holdout("HS-07", "pass", OTHER_SHA),)
    target = review_packet

    # Act
    packet = target(SHA, (GATE,), holdouts, ())

    # Assert
    assert packet.splitlines()[-1] == "(no Holdout Scenario or criterion result ran at this SHA)"


def _criterion(criterion: str, result: str, sha: str = SHA) -> Record:
    return Record.create(
        "lab-1-validator",
        "holdout.result",
        f"lab-1-validator:holdout:{criterion}:{sha}:{result}",
        {"target": "story", "criterion": criterion, "sha": sha, "result": result, "story_id": "4-2"},
        NOW,
    )


def test_should_pass_the_review_gate_when_the_only_record_is_a_proven_criterion_at_sha():
    # Arrange
    target = review_refusal

    # Act
    refusal = target((GATE,), (_criterion("1-2-3", "pass"),), SHA, SHA)

    # Assert
    assert refusal is None


def test_should_name_the_failed_criterion_when_one_fails_at_sha():
    # Arrange
    target = review_refusal

    # Act
    refusal = target((GATE,), (_criterion("1-2-3", "fail"),), SHA, SHA)

    # Assert
    assert refusal == "Holdout criterion 1-2-3 failed at `3f9a1c2`"


def test_should_show_the_criterion_lines_when_the_packet_is_built():
    # Arrange
    target = review_packet

    # Act
    packet = target(SHA, (GATE,), (_criterion("1-2-3", "pass"), _holdout("HS-07", "pass")), ())

    # Assert
    assert packet.splitlines()[-2:] == ["HS-07: pass", "criterion 1-2-3: pass"]


def test_should_name_the_failing_checks_summary_and_tail_when_the_review_gate_refuses():
    # Arrange
    run = CheckRun(
        "factory-quality/tests",
        "completed",
        "failure",
        None,
        "3 tests failed\nE   assert 1 == 2",
    )
    target = review_refusal

    # Act
    refusal = target((GATE, run), (), SHA, SHA)

    # Assert
    assert refusal == (
        "factory-quality is not green at `3f9a1c2`: "
        "factory-quality/tests: failure — 3 tests failed\nE   assert 1 == 2"
    )


def test_should_keep_a_scenario_and_a_criterion_apart_when_their_ids_match():
    # Arrange
    holdouts = (_holdout("1-2-3", "fail"), _criterion("1-2-3", "pass"))
    target = review_refusal

    # Act
    refusal = target((GATE,), holdouts, SHA, SHA)

    # Assert
    assert refusal == "Holdout Scenario 1-2-3 failed at `3f9a1c2`"


def test_should_cap_the_refusal_when_the_check_summary_is_sixty_four_kilobytes():
    # Arrange
    summary = "".join(f"E   line {number} " + "x" * 190 + "\n" for number in range(1, 321))
    run = CheckRun("factory-quality/tests", "completed", "failure", None, summary)
    target = review_refusal

    # Act
    refusal = target((GATE, run), (), SHA, SHA)

    # Assert
    assert len(summary) >= 64_000
    assert len(refusal) <= REFUSAL_LIMIT
    assert "factory-quality/tests: failure" in refusal
    assert "E   line 1 " in refusal
    assert "E   line 320" in refusal


def test_should_read_only_the_newest_attempt_when_an_old_failure_has_a_green_retry():
    # Arrange
    checks = (
        CheckRun("factory-quality/tests", "completed", "failure", 41),
        CheckRun("factory-quality/tests", "completed", "success", 42),
        CheckRun("factory-quality", "completed", "success", 43),
    )
    target = review_refusal

    # Act
    refusal = target(checks, (_holdout("HS-07", "pass"),), SHA, SHA)

    # Assert
    assert refusal is None


def test_should_cap_the_whole_refusal_when_six_checks_fail():
    # Arrange
    summary = "".join(f"E   line {number} " + "x" * 190 + "\n" for number in range(1, 321))
    failing = tuple(
        CheckRun(f"factory-quality/check-{number}", "completed", "failure", number, summary)
        for number in range(1, 7)
    )
    checks = (CheckRun("factory-quality", "completed", "success", 99), *failing)
    target = review_refusal

    # Act
    refusal = target(checks, (), SHA, SHA)

    # Assert
    assert len(summary) >= 64_000
    assert len(refusal) <= REFUSAL_LIMIT
    assert "factory-quality/check-1" in refusal
    assert refusal.endswith("… and 3 more checks")


def test_should_read_the_newest_attempt_when_the_green_run_is_listed_first():
    # Arrange
    checks = (
        CheckRun("factory-quality/tests", "completed", "success", 42),
        CheckRun("factory-quality/tests", "completed", "failure", 41),
        CheckRun("factory-quality", "completed", "success", 43),
    )
    target = review_refusal

    # Act
    refusal = target(checks, (_holdout("HS-07", "pass"),), SHA, SHA)

    # Assert
    assert refusal is None


def test_should_keep_the_check_name_and_both_ends_when_the_summary_is_one_long_line():
    # Arrange
    summary = "HEAD-FRAGMENT " + "x" * 64_000 + " TAIL-FRAGMENT"
    run = CheckRun("factory-quality/tests", "completed", "failure", 41, summary)
    target = review_refusal

    # Act
    refusal = target((GATE, run), (), SHA, SHA)

    # Assert
    assert "factory-quality/tests: failure" in refusal
    assert "HEAD-FRAGMENT" in refusal
    assert "TAIL-FRAGMENT" in refusal


def test_should_say_that_no_repo_job_ran_when_the_repo_has_no_workflow():
    # Arrange
    target = review_packet

    # Act
    packet = target(SHA, (GATE,), (), ())

    # Assert
    assert "(no job of the repo's own workflows ran at this SHA)" in packet.splitlines()
