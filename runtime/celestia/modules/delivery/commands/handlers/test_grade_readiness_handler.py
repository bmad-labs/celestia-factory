from celestia.modules.delivery.commands.grade_readiness_command import GradeReadinessCommand
from celestia.modules.delivery.commands.handlers.grade_readiness_handler import GradeReadinessHandler
from celestia.modules.delivery.usecases.fakes import STAGING_SHA, make_grade_readiness, ready_tree
from celestia.modules.delivery.usecases.grade_readiness_usecase import READINESS_LOG


def test_should_grade_at_start_when_control_sends_the_command(tmp_path):
    # Arrange
    use_case, records = make_grade_readiness(ready_tree(tmp_path))
    target = GradeReadinessHandler(use_case)

    # Act
    result = target.execute(GradeReadinessCommand("start"))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert (record.fields["trigger"], record.fields["sha"]) == ("start", STAGING_SHA)
    assert "previous" not in record.fields
    assert result.grade == "silver"


def test_should_grade_after_a_merge_when_delivery_sends_the_command(tmp_path):
    # Arrange
    use_case, records = make_grade_readiness(ready_tree(tmp_path))
    target = GradeReadinessHandler(use_case)

    # Act
    target.execute(GradeReadinessCommand("merge", previous="silver", merge_pr=42))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert (record.fields["trigger"], record.fields["previous"], record.fields["merge_pr"]) == (
        "merge",
        "silver",
        42,
    )
