import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.delivery.models.requests.grade_readiness_request import GradeReadinessRequest
from celestia.modules.delivery.usecases.fakes import (
    BLUEPRINT,
    BLUEPRINT_FILES,
    GOLD_UNPROVEN,
    HOLDOUTS,
    NOW,
    READY_FILES,
    STAGING_SHA,
    FakeBus,
    FakeRecords,
    FakeStagingGitHub,
    make_grade_readiness,
    make_staging_readiness,
    merged_state,
    ready_tree,
    staging_result,
)
from celestia.modules.delivery.usecases.grade_readiness_usecase import (
    READINESS_LOG,
    GradeReadinessUseCase,
)
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.fakes import install_config
from celestia.shared.config.load_config import load_config
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH, STAGING_BRANCH
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.inbox import NOTICE, inbox_log, notice, summary
from celestia.shared.domain.types.github_objects import CheckRun
from celestia.shared.domain.types.product_layout import BlueprintGlobs, ProductLayout
from celestia.shared.files.repositories.file_blueprint_repository import FileBlueprintRepository
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.schema_files import bundled_schema
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def _readiness_id(trigger: str, fields: dict) -> str:
    """The content-hashed id the use case writes for one grade."""
    digest = hashlib.sha256(
        json.dumps(dict(fields), sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:12]
    return f"runner:readiness:{trigger}:{STAGING_SHA[:12]}:{digest}"


OTHER_BLUEPRINT = "docs/blueprint"
OTHER_BLUEPRINT_FILES = tuple(name.replace(BLUEPRINT, OTHER_BLUEPRINT) for name in BLUEPRINT_FILES)
GREEN = (CheckRun("factory-quality", "completed", "success"),)
FAILED = (CheckRun("factory-quality", "completed", "failure"),)
RUNNING = (CheckRun("factory-quality", "in_progress", None),)
DM = "delivery-manager"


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
    assert record.request_id == _readiness_id("start", record.fields)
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
    assert record.request_id == _readiness_id("merge", record.fields)
    assert record.fields["trigger"] == "merge"
    assert (record.fields["previous"], record.fields["merge_pr"]) == ("gold", 42)


def test_should_use_the_same_request_id_when_the_same_sha_is_graded_at_start_twice(tmp_path):
    # Arrange
    target, records = make_grade_readiness(ready_tree(tmp_path))

    # Act
    target.execute(GradeReadinessRequest("start"))
    target.execute(GradeReadinessRequest("start"))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert record.request_id == _readiness_id("start", record.fields)


def test_should_write_two_grades_when_a_check_flips_at_the_same_sha(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)

    # Act
    target.execute(GradeReadinessRequest("start"))
    github.checks = FAILED
    target.execute(GradeReadinessRequest("start"))

    # Assert
    [first, second] = records.paths[READINESS_LOG]
    assert first.request_id != second.request_id
    assert (first.fields["sha"], second.fields["sha"]) == (STAGING_SHA, STAGING_SHA)
    assert "ci-green" not in first.fields["failed_checks"]
    assert "ci-green" in second.fields["failed_checks"]

    # Act the same content again
    target.execute(GradeReadinessRequest("start"))

    # Assert
    assert records.paths[READINESS_LOG] == [first, second]
    assert second.request_id == _readiness_id("start", second.fields)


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


def _seed_grade(
    records: FakeRecords,
    grade: str,
    *,
    request_id: str = "runner:readiness:start:prior",
    trigger: str = "start",
    previous: str | None = None,
    merge_pr: int | None = None,
    sha: str = "1" * 40,
    now=NOW,
):
    """A `grade.readiness` the loop reads as `previous`."""
    fields = {
        "sha": sha,
        "grade": grade,
        "trigger": trigger,
        "failed_checks": [] if grade == "gold" else ["ci-green"],
    }
    if previous is not None:
        fields["previous"] = previous
    if merge_pr is not None:
        fields["merge_pr"] = merge_pr
    return records.append(
        READINESS_LOG,
        Record.create("runner", "grade.readiness", request_id, fields, now),
    )


def _seed_drop(records: FakeRecords, previous: str, grade: str, *, sha: str = "2" * 40):
    """A merge grade below its own `previous`, the drop a later rise answers."""
    return _seed_grade(
        records,
        grade,
        request_id=f"runner:readiness:merge:{sha[:12]}",
        trigger="merge",
        previous=previous,
        merge_pr=42,
        sha=sha,
    )


def _assert_records_valid(records: FakeRecords) -> None:
    """Every readiness record written through the fake must still match the bundled schema."""
    schema = bundled_schema("02-factory-records/grade.readiness.schema.json")
    validator = JsonschemaValidator()
    for record in records.paths[READINESS_LOG]:
        assert validator.first_violation(record.to_dict(), schema) is None


def _loop_tree(tmp_path, files=READY_FILES):
    return ready_tree(tmp_path / "staging", files=files)


def _seed_notice(records: FakeRecords, sha: str) -> None:
    """The DM notice the drop wrote; `fix_story_id` is named only for a drop that asked for a fix."""
    records.append(
        inbox_log(DM),
        notice(DM, f"runner:readiness-drop:{sha[:12]}", "record", summary("dropped"), NOW),
    )


def _move_tip(git, github, sha: str) -> None:
    """Move `origin/staging`, the gate's `HEAD` and the fake PR to a new tip."""
    git.refs[REMOTE_STAGING_BRANCH] = sha
    git.refs["HEAD"] = sha
    github.head = sha


def test_should_write_gold_when_staging_is_settled_and_ci_and_holdouts_pass(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    presenter = target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields == {
        "sha": STAGING_SHA,
        "grade": "gold",
        "trigger": "merge",
        "previous": "silver",
        "merge_pr": 42,
        "failed_checks": [],
    }
    assert presenter.grade == "gold"
    assert github.checked == [STAGING_SHA]
    assert [call[0] for call in git.calls[:2]] == ["fetch", "reset_hard"]
    assert git.calls[1][2] == REMOTE_STAGING_BRANCH


def test_should_write_silver_and_name_ci_green_when_a_check_run_failed(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=FAILED)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert (record.fields["grade"], record.fields["failed_checks"]) == ("silver", ["ci-green"])


def test_should_wake_the_dm_with_a_notice_when_a_settled_grade_drops(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    staging_result(records, "HS-01", "pass")
    staging_result(records, "HS-02", "fail")

    # Act
    target.execute_loop()

    # Assert
    [item] = records.paths[inbox_log(DM)]
    assert item.kind == "inbox.item"
    assert item.fields["item"] == NOTICE
    assert item.fields["to"] == DM
    assert "Readiness dropped from gold to silver" in item.fields["summary"]
    assert "PR 42" in item.fields["summary"]
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_name_the_fix_story_when_a_settled_drop_comes_back_up(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02", "fail")
    target.execute_loop()
    second = "4" * 40
    _move_tip(git, github, second)
    merged_state(records, "12-7", 42)
    staging_result(records, "HS-01", sha=second)
    staging_result(records, "HS-02", sha=second)

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    _assert_records_valid(records)
    assert (record.fields["grade"], record.fields["fix_story_id"]) == ("gold", "12-7")
    assert records.paths[inbox_log(DM)]


def test_should_name_no_fix_story_when_the_drop_never_asked_for_one(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at="2026-11-02T08:00:00Z")
    target, records, git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")
    target.execute_loop()
    second = "5" * 40
    _move_tip(git, github, second)
    github.checks = GREEN
    github.merged_at = "2026-11-02T08:45:00Z"
    merged_state(records, "12-8", 42)
    staging_result(records, "HS-01", sha=second)
    staging_result(records, "HS-02", sha=second)

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "gold"
    assert "fix_story_id" not in record.fields
    assert inbox_log(DM) not in records.paths


def test_should_write_nothing_when_the_tip_has_no_pr(tmp_path):
    # Arrange
    github = FakeStagingGitHub(pull=None)
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)

    # Act
    presenter = target.execute_loop()

    # Assert
    assert presenter is None
    assert records.paths.get(READINESS_LOG) is None
    assert bus.commands == []
    assert github.checked == []


def test_should_write_nothing_before_the_window_when_the_inputs_are_not_settled(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at="2026-11-02T08:45:00Z")
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")

    # Act
    presenter = target.execute_loop()

    # Assert
    assert presenter is None
    assert [record.fields["grade"] for record in records.paths[READINESS_LOG]] == ["silver"]
    assert bus.commands == []


def test_should_write_with_what_exists_and_not_wake_when_the_window_is_over(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at="2026-11-02T08:00:00Z")
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert (record.fields["grade"], record.fields["failed_checks"]) == ("silver", ["ci-green"])
    assert "factory-quality not complete" in caplog.text
    assert bus.commands == []


def test_should_write_one_record_when_the_same_tip_is_graded_twice(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()
    target.execute_loop()

    # Assert
    [start, merge] = records.paths[READINESS_LOG]
    assert start.request_id == "runner:readiness:start:prior"
    assert merge.request_id == _readiness_id("merge", merge.fields)
    assert len(github.looked_up) == 1


def test_should_pass_the_holdout_check_when_the_blueprint_has_no_holdout_file(tmp_path):
    # Arrange
    files = tuple(name for name in READY_FILES if name not in HOLDOUTS)
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path, files=files), github)
    _seed_grade(records, "silver")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "gold"
    assert record.fields["failed_checks"] == []


def test_should_force_a_grade_and_name_the_missing_holdout_when_the_window_is_over(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN, merged_at="2026-11-02T08:00:00Z")
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert (record.fields["grade"], record.fields["failed_checks"]) == (
        "silver",
        ["holdouts-on-staging"],
    )
    assert "no result for HS-02" in caplog.text
    assert bus.commands == []


def test_should_write_nothing_when_no_earlier_grade_can_fill_previous(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    with caplog.at_level("WARNING"):
        presenter = target.execute_loop()

    # Assert
    assert presenter is None
    assert records.paths.get(READINESS_LOG) is None
    assert "no earlier grade.readiness record" in caplog.text


def test_should_use_the_newest_grade_as_previous_when_two_records_exist(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver", request_id="runner:readiness:start:first")
    _seed_grade(
        records,
        "bronze",
        request_id="runner:readiness:start:second",
        sha="3" * 40,
    )
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["previous"] == "bronze"


def test_should_name_the_newest_merged_record_and_skip_one_without_a_story_when_the_grade_rises(
    tmp_path,
):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_drop(records, "gold", "silver")
    _seed_notice(records, "2" * 40)
    merged_state(records, "12-9", 41, now=datetime(2026, 11, 2, 8, 30, tzinfo=UTC))
    merged_state(records, "12-10", 42, now=datetime(2026, 11, 2, 8, 5, tzinfo=UTC))
    merged_state(records, "12-11", 42, now=datetime(2026, 11, 2, 8, 10, tzinfo=UTC))
    records.append(
        "runs/12-12/state.jsonl",
        Record.create(
            "runner",
            "run.state-changed",
            "runner:merged-state:42:crash",
            {"from": "merging", "to": "merged", "pr": 42, "sha": STAGING_SHA},
            datetime(2026, 11, 2, 8, 20, tzinfo=UTC),
        ),
    )
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    _assert_records_valid(records)
    assert record.fields["fix_story_id"] == "12-11"


def test_should_name_no_fix_story_when_a_start_grade_is_not_a_drop(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    merged_state(records, "12-13", 42)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "gold"
    assert "fix_story_id" not in record.fields


def test_should_name_no_fix_story_when_the_grade_stops_below_the_drop(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_drop(records, "gold", "bronze")
    merged_state(records, "12-14", 42)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02", "fail")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "silver"
    assert "fix_story_id" not in record.fields


def test_should_force_the_grade_and_warn_when_the_merge_time_is_missing(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at=None)
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    assert len(records.paths[READINESS_LOG]) == 2
    record = records.paths[READINESS_LOG][-1]
    assert record.request_id == f"{_readiness_id('merge', record.fields)}:forced"
    assert (record.fields["grade"], record.fields["failed_checks"]) == ("silver", ["ci-green"])
    assert "no usable merged_at anchor" in caplog.text
    assert bus.commands == []


def test_should_log_the_lost_notice_and_keep_the_grade_when_the_drop_item_cannot_be_written(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    records.failures[inbox_log(DM)] = [FactoryError(ErrorCode.LOCK_TIMEOUT, "CF301: no lock")]
    staging_result(records, "HS-01")
    staging_result(records, "HS-02", "fail")

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "silver"
    assert bus.commands == []
    assert "readiness drop notice" in caplog.text and "was lost" in caplog.text


def test_should_grade_the_origin_staging_tip_when_the_gate_head_is_older(tmp_path):
    # Arrange
    old = "9" * 40
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github, gate_head=old)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["sha"] == STAGING_SHA
    assert github.looked_up == [STAGING_SHA]
    assert github.checked == [STAGING_SHA]


def test_should_ask_for_the_staging_base_when_the_readiness_grade_reads_the_pull(tmp_path):
    # Arrange
    class _BaseRecordingGitHub(FakeStagingGitHub):
        def pull_for_commit(self, sha, base=None):
            self.looked_up.append(sha)
            self.bases.append(base)
            return self.pull

    github = _BaseRecordingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    assert github.looked_up == [STAGING_SHA]
    assert github.bases == [STAGING_BRANCH]


def test_should_treat_an_offset_less_merge_time_as_utc(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at="2026-11-02T08:00:00")
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "silver"
    assert "unreadable merged_at" not in caplog.text


def test_should_force_the_grade_when_the_merge_time_is_in_the_future(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at="2026-11-02T10:00:00Z")
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "silver"
    assert "future merged_at" in caplog.text


def test_should_write_gold_at_start_when_the_wired_checks_and_holdouts_pass(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    presenter = target.execute(GradeReadinessRequest("start"))

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert presenter.grade == "gold"
    assert record.request_id == _readiness_id("start", record.fields)
    assert record.fields["failed_checks"] == []


def test_should_name_no_fix_story_again_after_the_first_rise_consumed_the_drop(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02", "fail")
    target.execute_loop()
    second = "4" * 40
    _move_tip(git, github, second)
    merged_state(records, "12-7", 42)
    staging_result(records, "HS-01", sha=second)
    staging_result(records, "HS-02", sha=second)
    target.execute_loop()
    third = "6" * 40
    _move_tip(git, github, third)
    merged_state(records, "12-15", 43)
    staging_result(records, "HS-01", sha=third)
    staging_result(records, "HS-02", sha=third)

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["sha"] == third
    assert "fix_story_id" not in record.fields


def test_should_name_no_fix_story_when_the_reaching_grade_was_forced(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at="2026-11-02T08:00:00Z")
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_drop(records, "silver", "bronze")
    _seed_notice(records, "2" * 40)
    merged_state(records, "12-16", 42)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "silver"
    assert "fix_story_id" not in record.fields


def test_should_name_no_fix_story_when_the_drop_is_the_current_tip(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(
        records,
        "silver",
        request_id="runner:readiness:merge:earlier-shape",
        trigger="merge",
        previous="gold",
        sha=STAGING_SHA,
    )
    _seed_notice(records, STAGING_SHA)
    merged_state(records, "12-17", 42)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "gold"
    assert "fix_story_id" not in record.fields


def test_should_warn_and_write_nothing_when_the_gate_has_no_origin_remote(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, git, _bus = make_staging_readiness(_loop_tree(tmp_path), github, remote=None)
    _seed_grade(records, "silver")

    # Act
    with caplog.at_level("WARNING"):
        presenter = target.execute_loop()

    # Assert
    assert presenter is None
    assert records.paths[READINESS_LOG][-1].fields["grade"] == "silver"
    assert "has no `origin` remote" in caplog.text
    assert ("fetch",) not in {call[:1] for call in git.calls}


def test_should_write_records_that_match_the_bundled_readiness_schema(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")
    target.execute(GradeReadinessRequest("start"))
    second = "7" * 40
    _move_tip(_git, github, second)
    staging_result(records, "HS-01", sha=second)
    staging_result(records, "HS-02", "fail", sha=second)
    target.execute_loop()
    third = "8" * 40
    _move_tip(_git, github, third)
    merged_state(records, "5-9", 42)
    staging_result(records, "HS-01", sha=third)
    staging_result(records, "HS-02", sha=third)
    target.execute_loop()
    schema = bundled_schema("02-factory-records/grade.readiness.schema.json")
    target_validator = JsonschemaValidator()

    # Act
    violations = [
        target_validator.first_violation(record.to_dict(), schema) for record in records.paths[READINESS_LOG]
    ]

    # Assert
    assert violations == [None, None, None]
    assert [record.fields["trigger"] for record in records.paths[READINESS_LOG]] == [
        "start",
        "merge",
        "merge",
    ]


def test_should_name_the_fix_story_when_the_records_come_from_the_real_repository(tmp_path):
    # Arrange
    tree = _loop_tree(tmp_path)
    records = JsonlRecordRepository(
        tmp_path / "factory", FileWriteJournal(tmp_path / "journal"), JsonschemaValidator()
    )
    github = FakeStagingGitHub(checks=GREEN)
    git = FakeGit(
        repositories={tree.parent, tree},
        refs={"HEAD": STAGING_SHA, REMOTE_STAGING_BRANCH: STAGING_SHA},
        reset_moves_head=True,
        remotes={tree.parent: "https://github.com/acme/shop"},
    )
    target = GradeReadinessUseCase(
        records,
        FileBlueprintRepository(),
        git,
        tree,
        github=github,
        app_token=FakeAppToken(),
        bus=FakeBus(),
        now=lambda: NOW,
    )
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")
    target.execute(GradeReadinessRequest("start"))
    second = "4" * 40
    _move_tip(git, github, second)
    staging_result(records, "HS-01", sha=second)
    staging_result(records, "HS-02", "fail", sha=second)
    target.execute_loop()
    third = "6" * 40
    _move_tip(git, github, third)
    merged_state(records, "5-9", 42)
    staging_result(records, "HS-01", sha=third)
    staging_result(records, "HS-02", sha=third)

    # Act
    target.execute_loop()

    # Assert
    records_written = records.records(READINESS_LOG)
    assert [record.fields["trigger"] for record in records_written] == ["start", "merge", "merge"]
    assert records_written[-1].fields["grade"] == "gold"
    assert records_written[-1].fields["fix_story_id"] == "5-9"


def test_should_write_the_merge_grade_when_a_start_record_already_latched_the_tip(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    target.execute(GradeReadinessRequest("start"))
    github.checks = GREEN
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    assert [record.fields["trigger"] for record in records.paths[READINESS_LOG]] == ["start", "merge"]
    assert records.paths[READINESS_LOG][-1].fields["grade"] == "gold"


def test_should_answer_the_tree_checks_when_github_refuses_the_start_checks(tmp_path, caplog):
    # Arrange
    files = tuple(name for name in READY_FILES if name not in HOLDOUTS)
    github = FakeStagingGitHub(checks_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "CF501: timeout"))
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path, files=files), github)

    # Act
    with caplog.at_level("WARNING"):
        presenter = target.execute(GradeReadinessRequest("start"))

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert presenter.grade == "silver"
    assert record.fields["failed_checks"] == ["ci-green"]
    assert "GitHub did not answer the check runs" in caplog.text


def test_should_ignore_a_later_start_grade_when_consuming_a_drop(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_drop(records, "gold", "silver")
    _seed_notice(records, "2" * 40)
    _seed_grade(
        records,
        "gold",
        request_id="runner:readiness:start:later",
        trigger="start",
        sha="3" * 40,
    )
    merged_state(records, "12-18", 42)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    _assert_records_valid(records)
    assert records.paths[READINESS_LOG][-1].fields["fix_story_id"] == "12-18"


def test_should_name_the_first_drops_fix_after_a_second_drop_is_consumed(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_drop(records, "gold", "silver")
    _seed_notice(records, "2" * 40)
    second = "4" * 40
    _seed_grade(
        records,
        "bronze",
        request_id=f"runner:readiness:merge:{second[:12]}",
        trigger="merge",
        previous="silver",
        merge_pr=43,
        sha=second,
    )
    _seed_notice(records, second)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02", "fail")
    target.execute_loop()
    third = "6" * 40
    _move_tip(git, github, third)
    merged_state(records, "12-19", 42)
    staging_result(records, "HS-01", sha=third)
    staging_result(records, "HS-02", sha=third)

    # Act
    target.execute_loop()

    # Assert
    _assert_records_valid(records)
    assert records.paths[READINESS_LOG][-1].fields["fix_story_id"] == "12-19"


def test_should_force_the_grade_and_warn_when_the_pr_read_fails(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(
        checks=RUNNING,
        read_error=FactoryError(ErrorCode.GITHUB_REJECTED, "CF502: HTTP 404"),
    )
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert record.fields["grade"] == "silver"
    assert "did not answer the merge time" in caplog.text
    assert bus.commands == []


def test_should_not_write_a_start_grade_when_a_merge_grade_names_the_tip(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_drop(records, "gold", "silver", sha=STAGING_SHA)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    presenter = target.execute(GradeReadinessRequest("start"))

    # Assert
    assert len(records.paths[READINESS_LOG]) == 1
    assert presenter.grade == "silver"


def test_should_write_the_lost_drop_notice_before_the_latch_returns(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02", "fail")
    records.failures[inbox_log(DM)] = [FactoryError(ErrorCode.LOCK_TIMEOUT, "CF301: no lock")]
    target.execute_loop()

    # Act
    presenter = target.execute_loop()

    # Assert
    assert presenter is None
    [item] = records.paths[inbox_log(DM)]
    assert item.fields["ref"] == records.paths[READINESS_LOG][-1].id
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_write_gold_when_only_a_neutral_carrier_joins_the_gate(tmp_path):
    # Arrange
    github = FakeStagingGitHub(
        checks=(
            CheckRun("factory-quality", "completed", "success", 1),
            CheckRun("quality-weakened", "completed", "neutral", 2),
        )
    )
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert (record.fields["grade"], record.fields["failed_checks"]) == ("gold", [])


def test_should_break_a_time_tie_by_log_path_when_naming_the_fix_story(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_drop(records, "gold", "silver")
    _seed_notice(records, "2" * 40)
    tied = datetime(2026, 11, 2, 8, 10, tzinfo=UTC)
    merged_state(records, "12-20", 42, now=tied)
    merged_state(records, "12-21", 42, now=tied)
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    _assert_records_valid(records)
    assert records.paths[READINESS_LOG][-1].fields["fix_story_id"] == "12-21"


def test_should_append_the_settled_grade_after_a_forced_one(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at="2026-11-02T08:00:00Z")
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")
    target.execute_loop()
    github.checks = GREEN

    # Act
    target.execute_loop()

    # Assert
    [start, forced, settled] = records.paths[READINESS_LOG]
    assert start.request_id == "runner:readiness:start:prior"
    assert forced.request_id == f"{_readiness_id('merge', forced.fields)}:forced"
    assert settled.request_id == _readiness_id("merge", settled.fields)
    assert records.paths[READINESS_LOG][-1].fields["grade"] == "gold"


def test_should_write_nothing_when_a_settled_grade_already_names_the_tip(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")
    target.execute_loop()

    # Act
    target.execute_loop()

    # Assert
    assert len(records.paths[READINESS_LOG]) == 2


def test_should_retry_a_lost_drop_notice_after_a_restart(tmp_path):
    # Arrange
    tree = _loop_tree(tmp_path)
    records = FakeRecords()
    git = FakeGit(
        repositories={tree.parent, tree},
        refs={"HEAD": STAGING_SHA, REMOTE_STAGING_BRANCH: STAGING_SHA},
        reset_moves_head=True,
        remotes={tree.parent: "https://github.com/acme/shop"},
    )
    github = FakeStagingGitHub(checks=GREEN)
    bus = FakeBus()
    first = GradeReadinessUseCase(
        records,
        FileBlueprintRepository(),
        git,
        tree,
        github=github,
        app_token=FakeAppToken(),
        bus=bus,
        now=lambda: NOW,
    )
    _seed_grade(records, "gold")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02", "fail")
    records.failures[inbox_log(DM)] = [FactoryError(ErrorCode.LOCK_TIMEOUT, "CF301")]
    first.execute_loop()

    # Act
    restarted = GradeReadinessUseCase(
        records,
        FileBlueprintRepository(),
        git,
        tree,
        github=github,
        app_token=FakeAppToken(),
        bus=bus,
        now=lambda: NOW,
    )
    restarted.execute_loop()

    # Assert
    assert len(records.paths[inbox_log(DM)]) == 1
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_return_none_when_github_refuses_the_pull_read(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(pull_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "CF501: timeout"))
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")

    # Act
    with caplog.at_level("WARNING"):
        presenter = target.execute_loop()

    # Assert
    assert presenter is None
    assert len(records.paths[READINESS_LOG]) == 1
    assert "did not answer the pull request" in caplog.text


def test_should_create_the_readiness_worktree_without_touching_merge(tmp_path):
    # Arrange
    tree = _loop_tree(tmp_path)
    github = FakeStagingGitHub(checks=GREEN)
    target, records, git, _bus = make_staging_readiness(tree, github, existing_tree=False)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    adds = [call for call in git.calls if call[0] == "worktree_add_detached"]
    assert adds == [("worktree_add_detached", tree.parent, tree, REMOTE_STAGING_BRANCH)]
    assert ("reset_hard", tree, REMOTE_STAGING_BRANCH) in git.calls
    assert not any(call[0] == "reset_hard" and call[1] == tree.parent / "merge" for call in git.calls)


def test_should_match_a_string_pr_number_when_naming_the_fix_story(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_drop(records, "gold", "silver")
    _seed_notice(records, "2" * 40)
    records.append(
        "runs/12-22/state.jsonl",
        Record.create(
            "runner",
            "run.state-changed",
            "runner:merged-state:42:string",
            {"story_id": "5-9", "from": "merging", "to": "merged", "pr": "42", "sha": STAGING_SHA},
            NOW,
        ),
    )
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    _assert_records_valid(records)
    assert records.paths[READINESS_LOG][-1].fields["fix_story_id"] == "5-9"


def test_should_report_a_drop_when_a_forced_silver_becomes_a_settled_silver(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at="2026-11-02T08:00:00Z")
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    target.execute_loop()
    github.checks = GREEN
    staging_result(records, "HS-01")
    staging_result(records, "HS-02", "fail")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert (record.fields["previous"], record.fields["grade"]) == ("gold", "silver")
    [item] = records.paths[inbox_log(DM)]
    assert item.fields["item"] == NOTICE
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_not_report_a_drop_when_a_forced_silver_becomes_settled_gold(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=RUNNING, merged_at="2026-11-02T08:00:00Z")
    target, records, _git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    target.execute_loop()
    github.checks = GREEN
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    record = records.paths[READINESS_LOG][-1]
    assert (record.fields["previous"], record.fields["grade"]) == ("gold", "gold")
    assert inbox_log(DM) not in records.paths
    assert bus.commands == []


def test_should_move_a_stale_readiness_folder_aside_before_adding_the_worktree(tmp_path):
    # Arrange
    tree = _loop_tree(tmp_path)
    (tree / "stale.txt").write_text("old\n", encoding="utf-8")
    github = FakeStagingGitHub(checks=GREEN)
    target, records, git, _bus = make_staging_readiness(tree, github, existing_tree=False)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    target.execute_loop()

    # Assert
    stale = tree.with_name(tree.name + ".stale")
    assert (stale / "stale.txt").read_text(encoding="utf-8") == "old\n"
    assert ("worktree_add_detached", tree.parent, tree, REMOTE_STAGING_BRANCH) in git.calls


def test_should_grade_without_checks_when_the_loop_check_read_fails(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(
        checks_error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "CF501: timeout"),
        merged_at="2026-11-02T08:00:00Z",
    )
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "silver")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02")

    # Act
    with caplog.at_level("WARNING"):
        presenter = target.execute_loop()

    # Assert
    assert presenter.grade == "silver"
    assert records.paths[READINESS_LOG][-1].fields["failed_checks"] == ["ci-green"]
    assert "github did not answer the check runs" in caplog.text.lower()


def test_should_name_the_worktree_when_it_cannot_be_created_at_start(tmp_path):
    # Arrange
    tree = _loop_tree(tmp_path)
    target = GradeReadinessUseCase(
        FakeRecords(),
        FileBlueprintRepository(),
        FakeGit(repositories=set()),
        tree,
        github=FakeStagingGitHub(),
        app_token=FakeAppToken(),
        bus=FakeBus(),
        now=lambda: NOW,
    )

    # Act
    act = lambda: target.execute(GradeReadinessRequest("start"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert raised.value.message == "the readiness worktree cannot be created; see the log"


def test_should_warn_and_write_nothing_when_the_stale_folder_cannot_be_moved(tmp_path, monkeypatch, caplog):
    # Arrange
    tree = _loop_tree(tmp_path)
    github = FakeStagingGitHub(checks=GREEN)
    target, _records, _git, _bus = make_staging_readiness(tree, github, existing_tree=False)

    def refuse(self, target_path):
        raise OSError("read-only")

    monkeypatch.setattr(Path, "rename", refuse)

    # Act
    with caplog.at_level("WARNING"):
        presenter = target.execute_loop()

    # Assert
    assert presenter is None
    assert "cannot move the stale" in caplog.text


def test_should_not_read_github_again_when_a_forced_tip_still_misses_a_holdout(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN, merged_at="2026-11-02T08:00:00Z")
    target, records, _git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    target.execute_loop()
    before = (list(github.looked_up), list(github.checked))

    # Act
    presenter = target.execute_loop()

    # Assert
    assert presenter is None
    assert (github.looked_up, github.checked) == before


def test_should_skip_a_drop_notice_when_the_drop_is_not_in_history(tmp_path, caplog):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN)
    target, records, git, bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_drop(records, "gold", "silver")
    git.merge_bases[("2" * 40, STAGING_SHA)] = None

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    assert inbox_log(DM) not in records.paths
    assert bus.commands == []
    assert "is not in" in caplog.text


def test_should_name_the_drop_and_rise_merges_on_their_own_records(tmp_path):
    # Arrange
    github = FakeStagingGitHub(checks=GREEN, pull=42)
    target, records, git, _bus = make_staging_readiness(_loop_tree(tmp_path), github)
    _seed_grade(records, "gold")
    staging_result(records, "HS-01")
    staging_result(records, "HS-02", "fail")
    target.execute_loop()
    second = "4" * 40
    _move_tip(git, github, second)
    github.pull = 43
    merged_state(records, "5-9", 43)
    staging_result(records, "HS-01", sha=second)
    staging_result(records, "HS-02", sha=second)

    # Act
    target.execute_loop()

    # Assert
    drop, rise = records.paths[READINESS_LOG][-2:]
    assert (drop.fields["merge_pr"], drop.fields["grade"]) == (42, "silver")
    _assert_records_valid(records)
    assert (rise.fields["merge_pr"], rise.fields["fix_story_id"]) == (43, "5-9")


def test_should_pass_the_blueprint_check_when_the_layout_moves_the_folders_and_the_design(tmp_path):
    # Arrange
    layout = ProductLayout(
        planning_artifacts=".ai-artifacts/planning-artifacts",
        blueprint=BlueprintGlobs(design=("docs/designs/**",)),
    )
    planning = layout.planning_artifacts
    files = (
        "README.md",
        ".gitignore",
        f"{planning}/intent/i.md",
        f"{planning}/prds/p.md",
        f"{planning}/architecture/a.md",
        "docs/designs/d.md",
        ".github/workflows/ci.yml",
        ".github/pull_request_template.md",
    )
    records = FakeRecords()
    tree = ready_tree(tmp_path, files=files)
    target = GradeReadinessUseCase(
        records, FileBlueprintRepository(), FakeGit(refs={"HEAD": STAGING_SHA}), tree, layout=layout
    )

    # Act
    target.execute(GradeReadinessRequest("start"))

    # Assert
    [record] = records.paths[READINESS_LOG]
    assert record.fields["failed_checks"] == GOLD_UNPROVEN
