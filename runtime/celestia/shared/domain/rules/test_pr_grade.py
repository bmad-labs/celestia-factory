"""Story 5.6: `pr_grade` answers Gold, Silver or Bronze from the evidence at one SHA (FR-33, AD-16).

Every row of the spec's I/O matrix is one case here: Gold, Silver, a failed check, a Protected path, no
verdict, no gate at all, the neutral weakening carrier, a failed Scenario, a Scenario that never ran, two
failing checks named in order, Bronze keeping no flag, and one determinism check that shuffles its input.
"""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.pr_grade import BRONZE, GOLD, SILVER, pr_grade, user_approves
from celestia.shared.domain.rules.quality_contract import GATE_CHECK, TESTS_CHECK, WEAKENED_CHECK
from celestia.shared.domain.rules.review_verdict import APPROVE
from celestia.shared.domain.rules.risk_flags import ALWAYS_REVIEW, RiskFlag
from celestia.shared.domain.types.github_objects import CheckRun

SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
OTHER_SHA = "9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e"
NOW = datetime(2026, 11, 5, 9, 0, tzinfo=UTC)
GATE = CheckRun(GATE_CHECK, "completed", "success")
TESTS = CheckRun(TESTS_CHECK, "completed", "success")
WEAKENED = CheckRun(WEAKENED_CHECK, "completed", "neutral")
FLAG = RiskFlag(ALWAYS_REVIEW, "src/payments/refund.py")


def _holdout(scenario_id: str, result: str, sha: str = SHA) -> Record:
    return Record.create(
        "lab-1-validator",
        "holdout.result",
        f"lab-1-validator:holdout:{scenario_id}:{sha}:{result}",
        {"target": "story", "scenario_id": scenario_id, "sha": sha, "result": result, "story_id": "5-6"},
        NOW,
    )


def test_should_answer_gold_when_every_result_at_the_sha_is_green_and_no_flag_is_raised():
    # Arrange
    checks = (GATE, TESTS, WEAKENED)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == GOLD
    assert target.failed_checks == ()
    assert target.risk_flags == ()


def test_should_answer_silver_naming_each_flag_when_every_check_passes_and_one_flag_stands():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (FLAG,), ())

    # Assert
    assert target.grade == SILVER
    assert target.failed_checks == ()
    assert target.risk_flags == (FLAG,)


def test_should_answer_bronze_naming_the_check_when_one_check_failed():
    # Arrange
    checks = (GATE, CheckRun(TESTS_CHECK, "completed", "failure"))
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == (TESTS_CHECK,)


def test_should_answer_bronze_naming_the_gate_when_no_check_ran():
    # Arrange
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade((), holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == (GATE_CHECK,)


def test_should_answer_bronze_naming_protected_paths_when_a_changed_path_is_outside_the_row():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), (".github/workflows/ci.yml",))

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == ("protected-paths",)


def test_should_answer_bronze_naming_the_review_when_no_verdict_exists():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, "", (), ())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == ("review",)


def test_should_answer_bronze_naming_the_review_when_the_verdict_is_send_back():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, "send-back", (), ())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == ("review",)


def test_should_pass_the_neutral_carrier_when_its_name_is_the_weakening_check():
    # Arrange
    checks = (GATE, WEAKENED)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == GOLD


def test_should_answer_bronze_when_a_neutral_check_is_not_the_carrier():
    # Arrange
    checks = (GATE, CheckRun(TESTS_CHECK, "completed", "neutral"))
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == (TESTS_CHECK,)


def test_should_answer_bronze_naming_holdouts_when_a_scenario_failed_at_the_sha():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "fail"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == ("holdouts",)


def test_should_answer_bronze_naming_holdouts_when_no_scenario_ran_at_the_sha():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass", sha=OTHER_SHA),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == ("holdouts",)


def test_should_name_two_failing_checks_in_order_when_the_input_order_is_reversed():
    # Arrange
    checks = (
        CheckRun(TESTS_CHECK, "completed", "failure"),
        CheckRun(GATE_CHECK, "completed", "failure"),
    )
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.failed_checks == (GATE_CHECK, TESTS_CHECK)


def test_should_keep_no_flag_when_the_grade_is_bronze():
    # Arrange
    checks = (GATE, CheckRun(TESTS_CHECK, "completed", "failure"))
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (FLAG,), ())

    # Assert
    assert target.grade == BRONZE
    assert target.risk_flags == ()


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 0, 1), (1, 2, 0)])
def test_should_answer_the_same_grade_when_the_checks_and_flags_are_shuffled(order):
    # Arrange
    checks = [GATE, TESTS, WEAKENED]
    flags = [RiskFlag(ALWAYS_REVIEW, "src/b.py"), RiskFlag(ALWAYS_REVIEW, "src/a.py")]
    holdouts = (_holdout("HS-01", "pass"),)
    shuffled_checks = [checks[index] for index in order]
    shuffled_flags = [flags[index % len(flags)] for index in order]

    # Act
    target = pr_grade(shuffled_checks, holdouts, SHA, APPROVE, shuffled_flags, ())

    # Assert
    assert target == pr_grade(checks, holdouts, SHA, APPROVE, flags, ())
    assert [flag.path for flag in target.risk_flags] == ["src/a.py", "src/b.py"]


def test_should_answer_bronze_naming_the_gate_when_only_the_other_checks_are_green():
    # Arrange
    checks = (TESTS, WEAKENED)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == (GATE_CHECK,)


def test_should_answer_gold_when_the_gate_and_every_other_check_are_green():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == GOLD


def test_should_answer_bronze_naming_the_review_when_the_diff_is_empty():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), (), changed_paths=())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == ("review",)


def test_should_answer_gold_when_the_diff_has_a_path():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), (), changed_paths=("src/app.py",))

    # Assert
    assert target.grade == GOLD


def test_should_answer_bronze_when_one_of_two_gate_runs_is_red():
    # Arrange
    checks = (
        CheckRun(GATE_CHECK, "completed", "success"),
        CheckRun(GATE_CHECK, "completed", "failure"),
        TESTS,
    )
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == (GATE_CHECK,)


def test_should_answer_gold_when_no_story_drifted():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), (), drifted=())

    # Assert
    assert target.grade == GOLD


def test_should_answer_bronze_naming_stale_blueprint_when_a_section_drifted():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)
    drifted = ("docs/prd.md#login",)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), (), drifted=drifted)

    # Assert
    assert target.grade == BRONZE
    assert target.failed_checks == ("stale-blueprint",)
    assert target.risk_flags == ()


def test_should_answer_bronze_naming_the_conflict_when_the_blueprint_review_names_one():
    # Arrange
    checks = (GATE, TESTS)
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), (), blueprint_conflict=True)

    # Assert
    assert (target.grade, target.failed_checks) == (BRONZE, ("blueprint-conflict",))


def test_should_pass_a_retried_check_when_its_newer_attempt_is_green():
    # Arrange
    checks = (
        GATE,
        CheckRun(TESTS_CHECK, "completed", "failure", 41),
        CheckRun(TESTS_CHECK, "completed", "success", 42),
    )
    holdouts = (_holdout("HS-01", "pass"),)

    # Act
    target = pr_grade(checks, holdouts, SHA, APPROVE, (), ())

    # Assert
    assert (target.grade, target.failed_checks) == (GOLD, ())


@pytest.mark.parametrize("grade", [GOLD, SILVER, BRONZE])
def test_should_read_the_key_of_the_grade_when_it_asks_who_approves(grade):
    # Arrange
    keys = {f"{name}_approver": "factory" for name in (GOLD, SILVER, BRONZE)}
    settings = SimpleNamespace(**keys | {f"{grade}_approver": "user"})

    # Act
    waiting = [name for name in (GOLD, SILVER, BRONZE) if user_approves(name, settings)]

    # Assert
    assert waiting == [grade]
