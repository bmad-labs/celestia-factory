from pathlib import Path

import pytest

from celestia.modules.delivery.models.requests.grade_readiness_request import GradeReadinessRequest
from celestia.modules.delivery.usecases.fakes import (
    BLUEPRINT,
    BLUEPRINT_FILES,
    GOLD_UNPROVEN,
    READY_FILES,
    STAGING_SHA,
    FakeRecords,
    make_grade_readiness,
    ready_tree,
)
from celestia.modules.delivery.usecases.grade_readiness_usecase import (
    READINESS_LOG,
    GradeReadinessUseCase,
)
from celestia.modules.publishing.usecases.fakes import FakeGit
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.fakes import install_config
from celestia.shared.config.load_config import load_config
from celestia.shared.files.repositories.file_blueprint_repository import FileBlueprintRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

OTHER_BLUEPRINT = "docs/blueprint"
OTHER_BLUEPRINT_FILES = tuple(name.replace(BLUEPRINT, OTHER_BLUEPRINT) for name in BLUEPRINT_FILES)


def _other_stack(tmp_path: Path):
    """The `other` preset: `app_start_command` is `""` in the file, so it is not set (D28)."""
    return load_config(install_config(tmp_path / "other-config", "other"), JsonschemaValidator())


def test_should_write_silver_with_the_gold_checks_failed_when_the_repo_is_ready(tmp_path):
    # Arrange
    target, records = make_grade_readiness(ready_tree(tmp_path))

    # Act
    presenter = target.execute(GradeReadinessRequest("start"))

    # Assert
    [(path, record)] = records.appended
    assert (path, record.kind, record.agent) == (READINESS_LOG, "grade.readiness", "runner")
    assert record.request_id == f"runner:readiness:start:{STAGING_SHA[:12]}"
    assert record.fields == {
        "sha": STAGING_SHA,
        "grade": "silver",
        "trigger": "start",
        "failed_checks": GOLD_UNPROVEN,
    }
    assert record.time == "2026-11-02T09:00:00.000Z"
    assert (presenter.grade, presenter.failed_checks, presenter.record_id) == (
        "silver",
        tuple(GOLD_UNPROVEN),
        record.id,
    )


def test_should_name_the_silver_checks_when_the_ci_workflow_and_pr_template_are_absent(tmp_path):
    # Arrange
    files = tuple(name for name in READY_FILES if ".github/" not in name)
    target, records = make_grade_readiness(ready_tree(tmp_path, files=files))

    # Act
    target.execute(GradeReadinessRequest("start"))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert record.fields["grade"] == "bronze"
    assert record.fields["failed_checks"] == [
        "ci-workflow",
        "pr-template",
        *GOLD_UNPROVEN,
    ]


def test_should_pass_app_start_from_the_graded_tree_when_the_deployed_config_sets_no_command(tmp_path):
    # Arrange
    deployed = _other_stack(tmp_path)
    target, records = make_grade_readiness(ready_tree(tmp_path / "staging", app_start="npm run dev"))

    # Act
    target.execute(GradeReadinessRequest("start"))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert deployed.factory.app_start_command is None
    assert record.fields["failed_checks"] == GOLD_UNPROVEN


def test_should_fail_app_start_from_the_graded_tree_when_the_deployed_config_sets_the_command(
    config, tmp_path
):
    # Arrange
    target, records = make_grade_readiness(ready_tree(tmp_path / "staging", app_start=""))

    # Act
    target.execute(GradeReadinessRequest("start"))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert config.factory.app_start_command is not None
    assert record.fields["failed_checks"] == ["app-start", *GOLD_UNPROVEN]


def test_should_read_the_blueprint_at_the_path_the_start_names_when_it_is_not_the_canon_one(tmp_path):
    # Arrange
    files = (
        "README.md",
        ".gitignore",
        *OTHER_BLUEPRINT_FILES,
        ".github/workflows/ci.yml",
        ".github/pull_request_template.md",
    )
    target, records = make_grade_readiness(ready_tree(tmp_path, files=files))

    # Act
    target.execute(GradeReadinessRequest("start", Path(OTHER_BLUEPRINT)))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert record.fields["failed_checks"] == GOLD_UNPROVEN


def test_should_grade_bronze_and_name_every_bronze_check_when_the_repo_is_empty(tmp_path):
    # Arrange
    target, records = make_grade_readiness(tmp_path)

    # Act
    target.execute(GradeReadinessRequest("start"))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert record.fields["grade"] == "bronze"
    assert record.fields["failed_checks"] == [
        "readme",
        "gitignore",
        "blueprint",
        "ci-workflow",
        "pr-template",
        "app-start",
        *GOLD_UNPROVEN,
    ]


def test_should_write_the_previous_grade_and_the_merge_pr_when_the_trigger_is_a_merge(tmp_path):
    # Arrange
    target, records = make_grade_readiness(ready_tree(tmp_path))

    # Act
    target.execute(GradeReadinessRequest("merge", previous="gold", merge_pr=42))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert record.request_id == f"runner:readiness:merge:{STAGING_SHA[:12]}"
    assert record.fields["trigger"] == "merge"
    assert (record.fields["previous"], record.fields["merge_pr"]) == ("gold", 42)


def test_should_use_the_same_request_id_when_the_same_sha_is_graded_at_start_twice(tmp_path):
    # Arrange
    target, records = make_grade_readiness(ready_tree(tmp_path))

    # Act
    target.execute(GradeReadinessRequest("start"))
    target.execute(GradeReadinessRequest("start"))

    # Assert
    assert [record.request_id for record in records.paths[READINESS_LOG]] == [
        f"runner:readiness:start:{STAGING_SHA[:12]}"
    ] * 2


def test_should_refuse_cf604_and_write_nothing_when_staging_has_no_commit(tmp_path):
    # Arrange
    records = FakeRecords()
    target = GradeReadinessUseCase(records, FileBlueprintRepository(), FakeGit(), tmp_path)

    # Act
    act = lambda: target.execute(GradeReadinessRequest("start"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert records.appended == []
