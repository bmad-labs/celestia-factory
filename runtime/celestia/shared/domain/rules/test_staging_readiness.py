from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.staging_readiness import (
    all_results_present,
    checks_settled,
    ci_green,
    expected_scenarios,
    holdouts_pass,
    newest_runs,
    scenario_ids,
    staging_results,
    unsettled_reason,
)
from celestia.shared.domain.types.github_objects import CheckRun

SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
OTHER_SHA = "0" * 40
NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
GREEN = (CheckRun("factory-quality", "completed", "success"),)
RUNNING = (CheckRun("factory-quality", "in_progress", None),)
FAILED = (CheckRun("factory-quality", "completed", "failure"),)
CANCELLED = CheckRun("factory-quality", "completed", "cancelled")
NEUTRAL = CheckRun("quality-weakened", "completed", "neutral", 4)


def _result(scenario: str, result: str = "pass", *, sha: str = SHA, target: str = "staging") -> Record:
    fields = {"target": target, "scenario_id": scenario, "sha": sha, "result": result}
    if target == "story":
        fields["story_id"] = "5-9"
    return Record.create("lab-1-validator", "holdout.result", f"req:{scenario}", fields, NOW)


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (["holdouts/HS-01.md", "holdouts/HS-02.md"], ("HS-01", "HS-02")),
        (["holdouts/deep/HS-02.md", "holdouts/HS-01.md"], ("HS-01", "HS-02")),
        (["holdouts/HS-01.md", "holdouts/HS-01.txt"], ("HS-01",)),
        (["holdouts/HS 01.md", "holdouts/HS-02.md"], ("HS-02",)),
        (["prds/prd.md", "holdouts/HS-03.md"], ("HS-03",)),
        ([], ()),
        (["holdouts-notes/HS-01.md"], ()),
        (["holdouts/README.md", "holdouts/HS-01.md", "holdouts/deep/readme.md"], ("HS-01",)),
    ],
    ids=[
        "two-scenarios",
        "nested-and-sorted",
        "one-stem-once",
        "an-invalid-stem",
        "only-the-holdouts-folder",
        "no-holdout-file",
        "a-folder-that-only-starts-the-same",
        "a-readme-is-no-scenario",
    ],
)
def test_should_name_the_holdout_file_stems_when_the_blueprint_paths_are_read(files, expected):
    # Arrange
    target = expected_scenarios

    # Act
    scenarios = target(files, "holdouts")

    # Assert
    assert scenarios == expected


def test_should_keep_only_this_sha_and_target_when_the_results_are_collected():
    # Arrange
    target = staging_results
    records = [
        _result("HS-01", "pass"),
        _result("HS-02", "fail"),
        _result("HS-03", "pass", sha=OTHER_SHA),
        _result("HS-04", "pass", target="story"),
    ]

    # Act
    results = target(records, SHA)

    # Assert
    assert results == {"HS-01": "pass", "HS-02": "fail"}


@pytest.mark.parametrize(
    ("expected", "results", "present"),
    [
        (("HS-01",), {"HS-01": "fail"}, True),
        (("HS-01", "HS-02"), {"HS-01": "pass"}, False),
        ((), {}, True),
    ],
    ids=["one-present", "one-missing", "nothing-expected"],
)
def test_should_answer_whether_every_expected_result_is_in_when_the_sha_is_known(expected, results, present):
    # Arrange
    target = all_results_present

    # Act
    answer = target(expected, results)

    # Assert
    assert answer is present


@pytest.mark.parametrize(
    ("expected", "results", "passing"),
    [
        (("HS-01",), {"HS-01": "pass"}, True),
        (("HS-01",), {"HS-01": "fail"}, False),
        (("HS-01", "HS-02"), {"HS-01": "pass", "HS-02": "fail"}, False),
        ((), {}, True),
    ],
    ids=["one-pass", "one-fail", "one-fails", "nothing-expected"],
)
def test_should_answer_whether_every_expected_holdout_passed_when_the_results_are_read(
    expected, results, passing
):
    # Arrange
    target = holdouts_pass

    # Act
    answer = target(expected, results)

    # Assert
    assert answer is passing


@pytest.mark.parametrize(
    ("checks", "names"),
    [
        ((GREEN[0], CheckRun("factory-quality", "completed", "success")), ("factory-quality",)),
        ((GREEN[0], CheckRun("lint", "completed", "success")), ("factory-quality", "lint")),
        ((), ()),
    ],
    ids=["one-name", "two-names", "no-run"],
)
def test_should_keep_one_run_per_name_when_the_checks_are_read(checks, names):
    # Arrange
    target = newest_runs

    # Act
    runs = target(checks)

    # Assert
    assert tuple(run.name for run in runs) == names


def test_should_keep_the_highest_id_when_the_runs_of_one_name_arrive_out_of_order():
    # Arrange
    target = newest_runs
    runs = (
        CheckRun("factory-quality", "completed", "cancelled", 3),
        CheckRun("factory-quality", "completed", "success", 1),
        CheckRun("factory-quality", "completed", "success", 2),
    )

    # Act
    newest = target(runs)

    # Assert
    assert [(run.id, run.conclusion) for run in newest] == [(3, "cancelled")]


def test_should_not_be_green_when_the_newest_attempt_of_one_name_was_cancelled():
    # Arrange
    target = ci_green
    runs = (
        CheckRun("factory-quality", "completed", "cancelled", 3),
        CheckRun("factory-quality", "completed", "success", 1),
        CheckRun("factory-quality", "completed", "success", 2),
    )

    # Act
    answer = target(runs)

    # Assert
    assert answer is False


def test_should_not_be_green_when_a_superseded_success_hides_a_newer_failure():
    # Arrange
    target = ci_green
    runs = (
        CheckRun("factory-quality", "completed", "success", 1),
        CheckRun("factory-quality", "completed", "failure", 2),
    )

    # Act
    answer = target(runs)

    # Assert
    assert answer is False


def test_should_be_green_when_a_neutral_carrier_joins_every_green_run():
    # Arrange
    target = ci_green
    runs = (
        CheckRun("factory-quality", "completed", "success", 1),
        CheckRun("factory-quality/tests", "completed", "success", 2),
        NEUTRAL,
    )

    # Act
    answer = target(runs)

    # Assert
    assert answer is True


def test_should_not_be_green_when_one_run_was_cancelled():
    # Arrange
    target = ci_green
    runs = (
        CheckRun("factory-quality", "completed", "success", 1),
        CheckRun("factory-quality/tests", "completed", "cancelled", 2),
    )

    # Act
    answer = target(runs)

    # Assert
    assert answer is False


@pytest.mark.parametrize(
    ("checks", "settled"),
    [
        (GREEN, True),
        (RUNNING, False),
        ((), False),
        ((*GREEN, *RUNNING), False),
    ],
    ids=["one-finished", "one-running", "no-run", "one-of-two-running"],
)
def test_should_answer_whether_every_check_run_finished_when_the_runs_are_read(checks, settled):
    # Arrange
    target = checks_settled

    # Act
    answer = target(checks)

    # Assert
    assert answer is settled


@pytest.mark.parametrize(
    ("checks", "green"),
    [
        (GREEN, True),
        ((*GREEN, CheckRun("factory-quality/lint", "completed", "success")), True),
        (FAILED, False),
        ((*GREEN, *FAILED), False),
        (RUNNING, False),
        ((), False),
    ],
    ids=["one-success", "two-success", "one-failure", "one-of-two-failed", "still-running", "no-run"],
)
def test_should_answer_whether_ci_is_green_when_the_check_runs_are_read(checks, green):
    # Arrange
    target = ci_green

    # Act
    answer = target(checks)

    # Assert
    assert answer is green


@pytest.mark.parametrize(
    ("expected", "results", "checks", "reason"),
    [
        (("HS-01",), {"HS-01": "pass"}, GREEN, None),
        (
            ("HS-01", "HS-02"),
            {},
            GREEN,
            "no result for HS-01, HS-02",
        ),
        (("HS-01",), {"HS-01": "pass"}, RUNNING, "factory-quality not complete"),
        ((), {}, (), "factory-quality not posted"),
        (
            ("HS-01",),
            {},
            RUNNING,
            "no result for HS-01; factory-quality not complete",
        ),
    ],
    ids=["settled", "two-missing", "ci-running", "no-run", "both"],
)
def test_should_name_what_still_waits_when_the_inputs_are_not_settled(expected, results, checks, reason):
    # Arrange
    target = unsettled_reason

    # Act
    answer = target(expected, results, checks)

    # Assert
    assert answer == reason


def test_should_keep_a_gate_and_its_neutral_carrier_green():
    # Arrange
    target = ci_green
    runs = (
        CheckRun("factory-quality", "completed", "success", 1),
        CheckRun("quality-weakened", "completed", "neutral", 2),
    )

    # Act
    answer = target(runs)

    # Assert
    assert answer is True


def test_should_not_be_green_when_only_the_neutral_carrier_posted():
    # Arrange
    target = ci_green
    runs = (CheckRun("quality-weakened", "completed", "neutral", 1),)

    # Act
    answer = target(runs)

    # Assert
    assert answer is False


def test_should_keep_a_known_id_when_a_later_run_has_no_id():
    # Arrange
    target = newest_runs
    runs = (
        CheckRun("factory-quality", "completed", "success", 1),
        CheckRun("factory-quality", "completed", "failure", None),
    )

    # Act
    newest = target(runs)

    # Assert
    assert [(run.id, run.conclusion) for run in newest] == [(1, "success")]


def test_should_keep_the_last_unknown_run_when_no_run_has_an_id():
    # Arrange
    target = newest_runs
    runs = (
        CheckRun("factory-quality", "completed", "success", None),
        CheckRun("factory-quality", "completed", "failure", None),
    )

    # Act
    newest = target(runs)

    # Assert
    assert [(run.id, run.conclusion) for run in newest] == [(None, "failure")]


def test_should_name_the_skipped_stems_when_a_holdout_file_name_is_invalid():
    # Arrange
    target = scenario_ids
    files = ["holdouts/checkout works.md", "holdouts/HS-01.md", "holdouts/HS 02.md"]

    # Act
    valid, skipped = target(files, "holdouts")

    # Assert
    assert valid == ("HS-01",)
    assert skipped == ("HS 02", "checkout works")


def test_should_name_the_missing_gate_when_only_the_neutral_carrier_posted():
    # Arrange
    target = unsettled_reason
    checks = (CheckRun("quality-weakened", "completed", "neutral", 1),)

    # Act
    answer = target((), {}, checks)

    # Assert
    assert answer == "factory-quality not posted"


def test_should_name_the_stems_of_the_configured_folder_when_the_layout_moves_the_holdouts():
    # Arrange
    files = ["qa/scenarios/HS-01.md", "qa/scenarios/deep/HS-02.md", "qa/other/HS-03.md", "holdouts/HS-04.md"]

    # Act
    scenarios = expected_scenarios(files, "qa/scenarios")

    # Assert
    assert scenarios == ("HS-01", "HS-02")
