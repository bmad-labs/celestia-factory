import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from celestia.modules.control.usecases.fakes import FakeSnapshots
from celestia.modules.delivery.commands.announce_retro_command import AnnounceRetroCommand
from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.delivery.usecases.blueprint_drift_report import sections_digest
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.help.usecases.fakes import escalation_body, machine_words
from celestia.modules.metering.commands.record_run_cost_command import RecordRunCostCommand
from celestia.modules.metering.commands.summarize_story_cost_command import SummarizeStoryCostCommand
from celestia.modules.observing.usecases.fakes import FakeHealth
from celestia.modules.publishing.usecases.fakes import (
    IDENTITY,
    FakeAppToken,
    FakeGit,
    push_rejected,
    token_refused,
)
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.constants.branches import STAGING_BRANCH
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.rules.blueprint_section import section_hash
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.github_objects import PullRequestState
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PLAN_PATH = DEFAULT_LAYOUT.plan_index

URL = "https://github.com/acme/shop.git"
GATE = Path("/home/.celestia/acme-shop/gate")
MERGE = GATE / "merge"
STAGING_REF = "refs/remotes/origin/staging"
MAIN_REF = "refs/remotes/origin/main"
NOW = datetime(2026, 11, 3, 9, 0, tzinfo=UTC)
PREVIOUS = "1" * 40
HEAD = "2" * 40
DESIGNS = (
    Path(__file__).resolve().parents[6]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "designs"
)


def _plan():
    """The real plan text rules, over no folder: only `entries(text)` is asked."""
    return YamlPlanRepository(GATE, PyYamlParser(), JsonschemaValidator())


def _target(
    git,
    records=None,
    snapshots=None,
    health=None,
    woken=None,
    app_token=None,
    origin_url=URL,
    gate=GATE,
    plan=None,
    escalations=None,
    github=None,
    main_branch=None,
    after_merged=None,
):
    """The handler over in-memory stores; `woken` notes each wake, `after_merged` each merge follow-up."""
    bus = CommandBus()
    woken = woken if woken is not None else []
    escalations = escalations if escalations is not None else []
    bus.register(WakeAgentCommand, woken.append)
    bus.register(OpenEscalationCommand, escalations.append)
    for command in (AnnounceRetroCommand, RecordRunCostCommand, SummarizeStoryCostCommand):
        bus.register(command, after_merged or (lambda command: None))
    return SyncStagingHandler(
        git,
        app_token or FakeAppToken(),
        origin_url,
        gate,
        records or FakeRecords(),
        snapshots or FakeSnapshots(),
        health or FakeHealth(),
        bus,
        plan or _plan(),
        lambda: NOW,
        github=github,
        main_branch=main_branch or MainBranch(),
    )


def test_should_clone_and_merge_main_from_main_when_origin_has_no_staging():
    # Arrange
    mock_git = FakeGit(refs={MAIN_REF: "m1", "HEAD": "m1"})
    target = _target(mock_git)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert mock_git.calls == [
        ("clone", URL, GATE, "token1"),
        ("fetch", GATE, "token1"),
        ("worktree_prune", GATE),
        ("worktree_add_detached", GATE, MERGE, "origin/main"),
        ("merge", MERGE, "origin/main", IDENTITY),
        ("push", "staging", "token1"),
        ("ls_tree", "HEAD"),
        ("file_at", "HEAD", ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"),
    ]


def test_should_reset_the_merge_worktree_and_push_nothing_when_staging_already_holds_main():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    target = _target(mock_git)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert mock_git.calls == [
        ("fetch", GATE, "token1"),
        ("reset_hard", MERGE, "origin/staging"),
        ("merge", MERGE, "origin/main", IDENTITY),
        ("ls_tree", "HEAD"),
        ("file_at", "HEAD", ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"),
    ]


def test_should_raise_cf609_naming_the_files_and_push_nothing_when_the_merge_conflicts():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = ["src/app.py", "README.md"]
    target = _target(mock_git)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STAGING_CONFLICT
    assert "a product file conflicts (src/app.py, README.md)" in raised.value.message
    assert not any(call[0] == "push" for call in mock_git.calls)


def test_should_open_one_escalation_when_a_product_file_conflicts():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = ["README.md"]
    escalations = []
    target = _target(mock_git, escalations=escalations)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STAGING_CONFLICT
    assert len(escalations) == 1
    assert not any(call[0] == "merge_keeping_ours" for call in mock_git.calls)


def test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = [SETUP_SPEC, "README.md"]
    escalations = []
    target = _target(mock_git, escalations=escalations)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STAGING_CONFLICT
    assert raised.value.message == (
        "main does not merge into staging: a product file conflicts (README.md); "
        f"{SETUP_SPEC} stays staging's; merge main into staging by hand, push staging, and start again"
    )
    assert len(escalations) == 1
    [ask] = escalations
    assert "- `README.md`" in ask.context
    assert f"the `staging` version is the right one:\n\n- `{SETUP_SPEC}`" in ask.context
    assert "Keep the `staging` version of each planning file" in ask.recommendation
    assert "- `main`: `m1`\n- `staging`: `s1`" in ask.details
    body = escalation_body(ask, datetime(2026, 11, 2, 9, 0, tzinfo=UTC))
    assert machine_words(body) == []
    assert "`m1`" not in body.partition("<details>")[0]
    assert "takes `main`'s product change" not in ask.context
    assert not any(call[0] == "merge_keeping_ours" for call in mock_git.calls)


def test_should_renew_the_token_once_when_github_refuses_the_push():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s2"})
    mock_git.failures["push"] = [token_refused()]
    mock_app_token = FakeAppToken()
    target = _target(mock_git, app_token=mock_app_token)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert [call for call in mock_git.calls if call[0] == "push"] == [
        ("push", "staging", "token1"),
        ("push", "staging", "token2"),
    ]


def test_should_add_the_merge_worktree_at_staging_when_the_gate_exists_and_merge_was_deleted():
    # Arrange
    mock_git = FakeGit(repositories={GATE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    target = _target(mock_git)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert mock_git.calls == [
        ("fetch", GATE, "token1"),
        ("worktree_prune", GATE),
        ("worktree_add_detached", GATE, MERGE, "origin/staging"),
        ("merge", MERGE, "origin/main", IDENTITY),
        ("ls_tree", "HEAD"),
        ("file_at", "HEAD", ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"),
    ]


def test_should_refuse_with_cf604_and_merge_nothing_when_origin_has_no_main():
    # Arrange
    mock_git = FakeGit(repositories={GATE}, refs={"refs/remotes/origin/master": "x1"})
    target = _target(mock_git)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert raised.value.message == "origin has no `main` branch; push `main` and start again"
    assert mock_git.calls == [("fetch", GATE, "token1")]


def test_should_fetch_merge_and_push_again_once_when_someone_pushed_staging_first():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s2"})
    mock_git.failures["push"] = [push_rejected()]
    target = _target(mock_git)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert mock_git.calls[-7:] == [
        ("push", "staging", "token1"),
        ("fetch", GATE, "token1"),
        ("reset_hard", MERGE, "origin/staging"),
        ("merge", MERGE, "origin/main", IDENTITY),
        ("push", "staging", "token1"),
        ("ls_tree", "HEAD"),
        ("file_at", "HEAD", ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"),
    ]


def test_should_raise_cf503_when_the_staging_push_is_rejected_twice():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s2"})
    mock_git.failures["push"] = [push_rejected(), push_rejected()]
    target = _target(mock_git)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PUSH_REJECTED
    assert [call[0] for call in mock_git.calls].count("push") == 2


@pytest.fixture
def origin(tmp_path):
    return make_origin(tmp_path)


def test_should_create_staging_from_main_on_origin_when_it_is_absent(tmp_path, origin):
    # Arrange
    target = _target(GitCliApi(), origin_url=str(origin), gate=tmp_path / "gate")

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert run_git("rev-parse", "staging", cwd=origin) == run_git("rev-parse", "main", cwd=origin)


def test_should_merge_main_into_staging_as_the_bot_when_both_moved(tmp_path, origin):
    # Arrange
    staging = push_change(origin, "staging", "story.txt", "built\n", tmp_path / "s")
    main = push_change(origin, "main", "intent.md", "new intent\n", tmp_path / "m")
    target = _target(GitCliApi(), origin_url=str(origin), gate=tmp_path / "gate")

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    parents = run_git("log", "-1", "--format=%P|%an", "staging", cwd=origin).strip()
    assert parents == f"{staging} {main}|celestia-factory[bot]"


def test_should_abort_and_leave_origin_staging_when_main_and_staging_change_one_line(tmp_path, origin):
    # Arrange
    staging = push_change(origin, "staging", "README.md", "staging\n", tmp_path / "s")
    push_change(origin, "main", "README.md", "main\n", tmp_path / "m")
    gate = tmp_path / "gate"
    target = _target(GitCliApi(), origin_url=str(origin), gate=gate)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STAGING_CONFLICT
    assert "README.md" in raised.value.message
    assert run_git("rev-parse", "staging", cwd=origin).strip() == staging
    assert run_git("status", "--porcelain", cwd=gate / "merge") == ""


def test_should_write_one_notice_and_wake_the_po_when_main_moved():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    records = FakeRecords()
    snapshots = FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}})
    woken = []
    target = _target(mock_git, records=records, snapshots=snapshots, woken=woken)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.paths[inbox_log("po")]
    assert item.request_id == f"runner:notice:main:{PREVIOUS}:{HEAD}"
    assert (item.agent, item.kind) == ("runner", "inbox.item")
    assert item.fields["to"] == "po"
    assert item.fields["item"] == "notice"
    assert item.fields["ref"] == HEAD
    assert PREVIOUS in item.fields["summary"] and HEAD in item.fields["summary"]
    assert woken == [WakeAgentCommand("po", "notice")]


def test_should_write_no_notice_and_wake_nobody_when_the_first_start_names_no_old_head():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    records = FakeRecords()
    snapshots = FakeSnapshots()
    woken = []
    target = _target(mock_git, records=records, snapshots=snapshots, woken=woken)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert records.paths.get(inbox_log("po"), []) == []
    assert woken == []


def test_should_write_a_second_notice_when_the_same_head_arrives_with_a_new_previous():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    records = FakeRecords()
    snapshots = FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}})
    target = _target(mock_git, records=records, snapshots=snapshots)
    target.execute(SyncStagingCommand())
    snapshots.documents["github-watch.json"]["main_sha"] = "3" * 40

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert [item.request_id for item in records.paths[inbox_log("po")]] == [
        f"runner:notice:main:{PREVIOUS}:{HEAD}",
        f"runner:notice:main:{'3' * 40}:{HEAD}",
    ]


def test_should_write_no_notice_and_wake_nobody_when_the_head_did_not_move():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    records = FakeRecords()
    snapshots = FakeSnapshots({"github-watch.json": {"main_sha": HEAD}})
    woken = []
    target = _target(mock_git, records=records, snapshots=snapshots, woken=woken)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert records.paths.get(inbox_log("po"), []) == []
    assert woken == []


def test_should_open_the_sync_problem_with_the_merge_message_when_the_merge_conflicts():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = ["src/app.py"]
    health = FakeHealth()
    target = _target(mock_git, health=health)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    problem = health.open["sync:main-staging"]
    assert problem.message == f"CF609 {raised.value.message}"
    assert "src/app.py" in problem.message


def test_should_remove_the_sync_problem_when_the_next_merge_is_clean():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = ["src/app.py"]
    health = FakeHealth()
    target = _target(mock_git, health=health)
    with pytest.raises(FactoryError):
        target.execute(SyncStagingCommand())
    mock_git.conflicts = []

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert health.problems() == []


class MovingMainGit(FakeGit):
    """A User merge lands on `main` right after the sync pushes `staging`, as it can in a real run."""

    def push(self, worktree, branch, token):
        super().push(worktree, branch, token)
        self.refs[MAIN_REF] = "m3"


def test_should_name_the_merged_head_when_main_moves_during_the_sync():
    # Arrange
    mock_git = MovingMainGit(
        repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s2"}
    )
    records = FakeRecords()
    target = _target(
        mock_git, records=records, snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}})
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.paths[inbox_log("po")]
    assert "m1" in item.fields["summary"]
    assert "m3" not in item.fields["summary"]


def test_should_open_the_sync_problem_when_the_fetch_is_refused():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.failures["fetch"] = [FactoryError(ErrorCode.CONFIG_MISSING, "the network is down")]
    health = FakeHealth()
    target = _target(mock_git, health=health)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert health.open["sync:main-staging"].message.startswith("CF604 ")


def test_should_notify_the_po_when_a_refused_sync_heals_on_the_same_head():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = ["src/app.py"]
    records = FakeRecords()
    woken = []
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": HEAD}}),
        health=FakeHealth(),
        woken=woken,
    )
    with pytest.raises(FactoryError):
        target.execute(SyncStagingCommand())
    mock_git.conflicts = []

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.paths[inbox_log("po")]
    assert item.request_id == f"runner:notice:main:{HEAD}:{HEAD}"
    assert item.fields["summary"] == (
        f"main and staging now agree at {HEAD} after a refused sync. Re-check the planned Stories."
    )
    assert woken == [WakeAgentCommand("po", "notice")]


def test_should_write_no_notice_when_a_clean_sync_follows_the_healed_one():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = ["src/app.py"]
    records = FakeRecords()
    woken = []
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": HEAD}}),
        health=FakeHealth(),
        woken=woken,
    )
    with pytest.raises(FactoryError):
        target.execute(SyncStagingCommand())
    mock_git.conflicts = []
    target.execute(SyncStagingCommand())

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert len(records.paths[inbox_log("po")]) == 1
    assert len(woken) == 1


def _real_records(tmp_path) -> JsonlRecordRepository:
    """The real `inbox.jsonl` store, which checks every record against the bundled schema."""
    journal = FileWriteJournal(tmp_path / "write-journal.txt")
    return JsonlRecordRepository(tmp_path / "factory", journal, JsonschemaValidator(), lambda: NOW)


def test_should_write_an_inbox_item_the_design_schema_accepts_when_main_moved(tmp_path):
    # Arrange
    records = _real_records(tmp_path)
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    target = _target(
        mock_git, records=records, snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}})
    )
    schema, registry = _inbox_schema()

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [record] = records.records(inbox_log("po"))
    Draft202012Validator(schema, registry=registry).validate(record.to_dict())
    assert record.fields["item"] == "notice"


def test_should_leave_the_sync_problem_in_the_health_file_when_the_merge_conflicts(tmp_path):
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = ["src/app.py"]
    health = JsonHealthProblemRepository(tmp_path / "health.json", lambda: NOW)
    target = _target(mock_git, health=health)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    [problem] = health.problems()
    assert problem.key == "sync:main-staging"
    assert problem.message == f"CF609 {raised.value.message}"


def test_should_write_one_notice_and_wake_once_when_the_same_head_syncs_twice(tmp_path):
    # Arrange
    records = _real_records(tmp_path)
    woken = []
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"})
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}}),
        woken=woken,
    )

    # Act
    target.execute(SyncStagingCommand())
    target.execute(SyncStagingCommand())

    # Assert
    assert len(records.records(inbox_log("po"))) == 1
    assert woken == [WakeAgentCommand("po", "notice")]


def _inbox_schema() -> tuple[dict, Registry]:
    """`inbox.item.schema.json` with every file it links to, each under one stable URI."""
    folder = DESIGNS / "02-factory-records"

    def load(path: Path, name: str, holder: str) -> dict:
        document = json.loads(path.read_text(encoding="utf-8"))
        document["$id"] = f"https://factory.local/{holder}/{name}"
        return document

    inbox = load(folder / "inbox.item.schema.json", "inbox.item.schema.json", "02-factory-records")
    related = [
        load(folder / "_envelope.schema.json", "_envelope.schema.json", "02-factory-records"),
        load(folder / "P_INBOX_ITEM.schema.json", "P_INBOX_ITEM.schema.json", "02-factory-records"),
        load(DESIGNS / "06-data-modeling" / "_common.schema.json", "_common.schema.json", "06-data-modeling"),
    ]
    registry = Registry().with_resources(
        [(document["$id"], Resource.from_contents(document)) for document in [inbox, *related]]
    )
    return inbox, registry


DOC = ".ai-aftifacts/planning-artifacts/prds/prd.md"
SPEC = ".ai-aftifacts/implementation-artifacts/spec-3-1-login.md"
PLAN = ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
DOC_TEXT = "## Login\n\nOnly one rule.\n"


def _story_block(story_id: str, refs: list[tuple[str, str, str]], depends_on=()) -> str:
    needs = ", ".join(depends_on)
    lines = [
        f"  - id: {story_id}",
        "    unit: epic-3",
        "    title: A Story",
        "    kind: feature",
        f"    depends_on: [{needs}]",
        "    touches:",
        "      - src/**",
        "    blueprint_refs:",
    ]
    for doc, anchor, sha in refs:
        lines += [
            f"      - doc: {doc}",
            f"        anchor: {anchor}",
            f"        sha256: {sha}",
        ]
    return "\n".join(lines) + "\n"


def _plan_text(stories: list[tuple[str, list[tuple[str, str, str]]]]) -> str:
    body = "".join(_story_block(story_id, refs) for story_id, refs in stories)
    return (
        "version: 1\n"
        "work_units:\n"
        "  - id: epic-3\n"
        "    flow: project\n"
        "    path: .ai-aftifacts/planning-artifacts/epics.md\n"
        "    reason: Several Stories share one design.\n"
        "stories:\n" + body
    )


def _spec(status: str) -> str:
    return f"---\nstatus: '{status}'\n---\n\n# A Story\n"


def _tip_git(files: dict[str, str]) -> FakeGit:
    """A merge that already holds `files` at `HEAD`, with the tip the DM item keys on."""
    return FakeGit(
        repositories={GATE, MERGE},
        refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"},
        files={f"HEAD:{path}": text for path, text in files.items()},
    )


def test_should_list_the_story_when_its_recorded_section_hash_differs_at_the_synced_tip():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    health = FakeHealth()
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert health.open["blueprint:drift"].message == f"3-1 {DOC}#login"


def test_should_list_the_story_when_the_referenced_section_is_gone_from_the_synced_tip():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "signup", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    health = FakeHealth()
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert f"3-1 {DOC}#signup" in health.open["blueprint:drift"].message


def test_should_close_the_drift_problem_when_every_recorded_hash_matches_the_synced_tip():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", section_hash(DOC_TEXT, "login"))])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    health = FakeHealth()
    health.add("blueprint:drift", "3-1 stale", NOW)
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert health.problems() == []


def test_should_name_the_affected_stories_in_the_po_notice_when_the_sync_finds_drift():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = FakeRecords()
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}}),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = [entry for entry in records.paths[inbox_log("po")] if entry.fields["item"] == "notice"]
    assert "3-1" in item.fields["summary"]


def test_should_keep_the_po_notice_text_when_the_sync_finds_no_drift():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", section_hash(DOC_TEXT, "login"))])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = FakeRecords()
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}}),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.paths[inbox_log("po")]
    assert item.fields["summary"] == f"main moved from {PREVIOUS} to {HEAD}. Re-check the planned Stories."


def test_should_write_no_drift_and_still_succeed_when_the_plan_at_the_tip_does_not_parse():
    # Arrange
    mock_git = _tip_git({PLAN: "version: [", DOC: DOC_TEXT, SPEC: _spec("done")})
    health = FakeHealth()
    health.add("blueprint:drift", "3-1 stale", NOW)
    records = FakeRecords()
    target = _target(mock_git, records=records, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert health.open["blueprint:drift"].message == "3-1 stale"
    assert records.paths.get(inbox_log("delivery-manager"), []) == []


def test_should_report_one_drift_per_story_when_two_stories_share_a_document():
    # Arrange
    plan = _plan_text(
        [
            ("3-1", [(DOC, "login", "a" * 64)]),
            ("3-2", [(DOC, "signup", "b" * 64)]),
        ]
    )
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    health = FakeHealth()
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    message = health.open["blueprint:drift"].message
    assert message == f"3-1 {DOC}#login; 3-2 {DOC}#signup"


def test_should_wake_the_delivery_manager_when_an_affected_story_is_done():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = FakeRecords()
    woken = []
    target = _target(mock_git, records=records, woken=woken)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.paths[inbox_log("delivery-manager")]
    assert item.request_id.startswith("runner:blueprint-drift:3-1:")
    assert item.fields["ref"] == DOC
    assert woken == [WakeAgentCommand("delivery-manager", "notice")]


def test_should_not_wake_the_delivery_manager_when_an_affected_story_is_not_done():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("in-progress")})
    records = FakeRecords()
    woken = []
    target = _target(mock_git, records=records, woken=woken)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert records.paths.get(inbox_log("delivery-manager"), []) == []
    assert woken == []


def test_should_write_one_dm_item_when_the_sync_repeats_at_the_same_tip(tmp_path):
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = _real_records(tmp_path)
    woken = []
    target = _target(mock_git, records=records, woken=woken)

    # Act
    target.execute(SyncStagingCommand())
    target.execute(SyncStagingCommand())

    # Assert
    assert len(records.records(inbox_log("delivery-manager"))) == 1
    assert woken == [WakeAgentCommand("delivery-manager", "notice")]


def test_should_not_wake_anyone_when_no_story_drifted():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", section_hash(DOC_TEXT, "login"))])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = FakeRecords()
    woken = []
    target = _target(mock_git, records=records, woken=woken)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert records.paths.get(inbox_log("delivery-manager"), []) == []
    assert woken == []


def test_should_tell_the_delivery_manager_to_ask_the_po_for_a_recheck_story():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = FakeRecords()
    target = _target(mock_git, records=records)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.paths[inbox_log("delivery-manager")]
    summary_text = item.fields["summary"]
    assert "3-1" in summary_text
    assert f"{DOC}#login" in summary_text
    assert "PO" in summary_text and "re-check" in summary_text


SPEC_TWO = ".ai-aftifacts/implementation-artifacts/spec-3-2-second.md"


def test_should_write_no_drift_when_the_plan_at_the_tip_is_empty():
    # Arrange
    mock_git = _tip_git({PLAN: "", DOC: DOC_TEXT, SPEC: _spec("done")})
    health = FakeHealth()
    health.add("blueprint:drift", "3-1 stale", NOW)
    records = FakeRecords()
    target = _target(mock_git, records=records, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert health.open["blueprint:drift"].message == "3-1 stale"
    assert records.paths.get(inbox_log("delivery-manager"), []) == []


class BrokenSpecGit(FakeGit):
    """A git the test makes fail on one file read, as a torn worktree does."""

    def __init__(self, broken, **kwargs):
        super().__init__(**kwargs)
        self.broken = broken

    def file_at(self, path, ref, file):
        if file == self.broken:
            self._call("file_at", ref, file)
            raise OSError(f"{file} did not read")
        return super().file_at(path, ref, file)


def test_should_still_wake_the_delivery_manager_for_the_other_stories_when_one_spec_does_not_read():
    # Arrange
    plan = _plan_text(
        [
            ("3-1", [(DOC, "login", "a" * 64)]),
            ("3-2", [(DOC, "login", "b" * 64)]),
        ]
    )
    files = {
        PLAN: plan,
        DOC: DOC_TEXT,
        SPEC: _spec("done"),
        SPEC_TWO: _spec("done"),
    }
    mock_git = BrokenSpecGit(
        SPEC_TWO,
        repositories={GATE, MERGE},
        refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"},
        files={f"HEAD:{path}": text for path, text in files.items()},
    )
    records = FakeRecords()
    target = _target(mock_git, records=records)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.paths[inbox_log("delivery-manager")]
    assert item.request_id.startswith("runner:blueprint-drift:3-1:")
    assert "3-1" in item.fields["summary"]


def test_should_write_one_dm_item_when_the_drift_survives_a_later_main_move(tmp_path):
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = _real_records(tmp_path)
    woken = []
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}}),
        woken=woken,
    )

    # Act
    target.execute(SyncStagingCommand())
    mock_git.refs[MAIN_REF] = "m2"
    target.execute(SyncStagingCommand())

    # Assert
    assert len(records.records(inbox_log("delivery-manager"))) == 1
    assert len([command for command in woken if command.agent_id == "delivery-manager"]) == 1


def test_should_name_every_drifted_section_in_the_dm_item():
    # Arrange
    plan = _plan_text(
        [
            ("3-1", [(DOC, "login", "a" * 64), (DOC, "signup", "b" * 64)]),
        ]
    )
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = FakeRecords()
    target = _target(mock_git, records=records)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.paths[inbox_log("delivery-manager")]
    assert f"{DOC}#login" in item.fields["summary"]
    assert f"{DOC}#signup" in item.fields["summary"]


def test_should_write_one_po_notice_when_the_same_sync_runs_twice_with_the_same_drift(tmp_path):
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = _real_records(tmp_path)
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}}),
    )

    # Act
    target.execute(SyncStagingCommand())
    target.execute(SyncStagingCommand())

    # Assert
    [notice_item] = [entry for entry in records.records(inbox_log("po")) if entry.fields["item"] == "notice"]
    assert notice_item.request_id == (
        f"runner:notice:main:{PREVIOUS}:{HEAD}:{sections_digest((f'{DOC}#login',))}"
    )


def test_should_write_a_second_po_notice_when_a_retry_finds_drift_the_first_run_missed(tmp_path):
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    mock_git.failures["file_at"] = [OSError("the plan did not read")]
    records = _real_records(tmp_path)
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}}),
    )

    # Act
    target.execute(SyncStagingCommand())
    target.execute(SyncStagingCommand())

    # Assert
    [first, second] = [
        entry for entry in records.records(inbox_log("po")) if entry.fields["item"] == "notice"
    ]
    assert first.request_id == f"runner:notice:main:{PREVIOUS}:{HEAD}"
    assert second.request_id.endswith(f":{sections_digest((f'{DOC}#login',))}")


def test_should_write_the_drift_problem_to_the_health_file_on_a_real_sync(tmp_path):
    # Arrange
    origin = make_origin(tmp_path)
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    push_change(origin, "main", PLAN, plan, tmp_path / "sync-plan")
    push_change(origin, "main", DOC, DOC_TEXT, tmp_path / "sync-doc")
    push_change(origin, "main", SPEC, _spec("done"), tmp_path / "sync-spec")
    health = JsonHealthProblemRepository(tmp_path / "health.json", lambda: NOW)
    target = _target(GitCliApi(), origin_url=str(origin), gate=tmp_path / "gate", health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [problem] = health.problems()
    assert problem.key == "blueprint:drift"
    assert f"3-1 {DOC}#login" in problem.message


def test_should_write_one_dm_item_when_the_refs_reorder_without_a_new_change(tmp_path):
    # Arrange
    first = _plan_text([("3-1", [(DOC, "login", "a" * 64), (DOC, "signup", "b" * 64)])])
    second = _plan_text([("3-1", [(DOC, "signup", "b" * 64), (DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: first, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = _real_records(tmp_path)
    woken = []
    target = _target(mock_git, records=records, woken=woken)
    target.execute(SyncStagingCommand())

    # Act
    mock_git.files[f"HEAD:{PLAN}"] = second
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.records(inbox_log("delivery-manager"))
    assert f"{DOC}#login" in item.fields["summary"]
    assert f"{DOC}#signup" in item.fields["summary"]
    assert len([command for command in woken if command.agent_id == "delivery-manager"]) == 1


def test_should_write_a_second_dm_item_when_the_same_section_drifts_again(tmp_path):
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = _real_records(tmp_path)
    woken = []
    target = _target(mock_git, records=records, woken=woken)
    target.execute(SyncStagingCommand())

    # Act
    mock_git.files[f"HEAD:{DOC}"] = "## Login\n\nThe Blueprint changed again.\n"
    target.execute(SyncStagingCommand())

    # Assert
    assert len(records.records(inbox_log("delivery-manager"))) == 2
    assert len([command for command in woken if command.agent_id == "delivery-manager"]) == 2


def test_should_treat_a_document_missing_from_the_tree_as_drift():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: plan, SPEC: _spec("done")})
    health = FakeHealth()
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert f"3-1 {DOC}#login" in health.open["blueprint:drift"].message


def test_should_write_no_drift_when_a_present_document_cannot_be_read():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = BrokenSpecGit(
        DOC,
        repositories={GATE, MERGE},
        refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"},
        files={
            f"HEAD:{path}": text for path, text in {PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")}.items()
        },
    )
    health = FakeHealth()
    health.add("blueprint:drift", "3-1 stale", NOW)
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert health.open["blueprint:drift"].message == "3-1 stale"


def test_should_write_no_drift_when_a_present_plan_cannot_be_read():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = BrokenSpecGit(
        PLAN,
        repositories={GATE, MERGE},
        refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"},
        files={
            f"HEAD:{path}": text for path, text in {PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")}.items()
        },
    )
    health = FakeHealth()
    health.add("blueprint:drift", "3-1 stale", NOW)
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert health.open["blueprint:drift"].message == "3-1 stale"


def test_should_keep_the_plain_po_notice_id_when_the_sync_finds_no_drift():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", section_hash(DOC_TEXT, "login"))])])
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = FakeRecords()
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}}),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    [item] = records.paths[inbox_log("po")]
    assert item.request_id == f"runner:notice:main:{PREVIOUS}:{HEAD}"


class ListedUnreadableGit(FakeGit):
    """A tree that lists one path while its read answers None, as `git show` does on failure."""

    def __init__(self, unreadable, **kwargs):
        super().__init__(**kwargs)
        self.unreadable = unreadable

    def file_at(self, path, ref, file):
        if file == self.unreadable:
            self._call("file_at", ref, file)
            return None
        return super().file_at(path, ref, file)


def test_should_write_no_drift_when_the_plan_is_listed_but_unreadable():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = ListedUnreadableGit(
        PLAN,
        repositories={GATE, MERGE},
        refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"},
        files={
            f"HEAD:{path}": text for path, text in {PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")}.items()
        },
    )
    health = FakeHealth()
    health.add("blueprint:drift", "3-1 stale", NOW)
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert health.open["blueprint:drift"].message == "3-1 stale"
    assert "blueprint:drift:unreadable" in health.open


def test_should_write_no_drift_when_a_listed_document_is_unreadable():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = ListedUnreadableGit(
        DOC,
        repositories={GATE, MERGE},
        refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"},
        files={
            f"HEAD:{path}": text for path, text in {PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")}.items()
        },
    )
    health = FakeHealth()
    health.add("blueprint:drift", "3-1 stale", NOW)
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert health.open["blueprint:drift"].message == "3-1 stale"
    assert "blueprint:drift:unreadable" in health.open


def test_should_open_one_unreadable_key_when_the_plan_cannot_be_read_and_close_it_on_the_next_clean_sync():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    mock_git = BrokenSpecGit(
        PLAN,
        repositories={GATE, MERGE},
        refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"},
        files={
            f"HEAD:{path}": text for path, text in {PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done")}.items()
        },
    )
    health = FakeHealth()
    target = _target(mock_git, health=health)
    target.execute(SyncStagingCommand())

    # Act
    mock_git.broken = "nothing"
    target.execute(SyncStagingCommand())

    # Assert
    assert "blueprint:drift:unreadable" not in health.open


def test_should_write_no_dm_item_when_a_drifted_story_has_two_spec_files():
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    second = ".ai-aftifacts/implementation-artifacts/spec-3-1-second.md"
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done"), second: _spec("done")})
    records = FakeRecords()
    target = _target(mock_git, records=records)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert records.paths.get(inbox_log("delivery-manager"), []) == []


def test_should_warn_with_both_paths_when_a_story_has_two_spec_files(caplog):
    # Arrange
    plan = _plan_text([("3-1", [(DOC, "login", "a" * 64)])])
    second = ".ai-aftifacts/implementation-artifacts/spec-3-1-second.md"
    mock_git = _tip_git({PLAN: plan, DOC: DOC_TEXT, SPEC: _spec("done"), second: _spec("done")})
    target = _target(mock_git)

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(SyncStagingCommand())

    # Assert
    assert SPEC in caplog.text and second in caplog.text and "3-1" in caplog.text


def test_should_close_the_unreadable_key_when_the_plan_is_absent():
    # Arrange
    mock_git = FakeGit(
        repositories={GATE, MERGE},
        refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"},
    )
    health = FakeHealth()
    health.add("blueprint:drift:unreadable", "the plan did not read", NOW)
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "blueprint:drift:unreadable" not in health.open


def test_should_close_the_drift_when_the_plan_is_absent():
    # Arrange
    mock_git = FakeGit(
        repositories={GATE, MERGE},
        refs={MAIN_REF: HEAD, STAGING_REF: "s1", "HEAD": "s1"},
    )
    health = FakeHealth()
    health.add("blueprint:drift", "3-1 stale", NOW)
    target = _target(mock_git, health=health)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "blueprint:drift" not in health.open


def test_should_answer_the_same_notice_id_when_the_drifted_sections_reorder(tmp_path):
    # Arrange
    first = _plan_text([("3-1", [(DOC, "login", "a" * 64), (DOC, "signup", "b" * 64)])])
    second = _plan_text([("3-1", [(DOC, "signup", "b" * 64), (DOC, "login", "a" * 64)])])
    mock_git = _tip_git({PLAN: first, DOC: DOC_TEXT, SPEC: _spec("done")})
    records = _real_records(tmp_path)
    target = _target(
        mock_git,
        records=records,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": PREVIOUS}}),
    )
    target.execute(SyncStagingCommand())

    # Act
    mock_git.files[f"HEAD:{PLAN}"] = second
    target.execute(SyncStagingCommand())

    # Assert
    [item] = [entry for entry in records.records(inbox_log("po")) if entry.fields["item"] == "notice"]
    assert item.request_id == f"runner:notice:main:{PREVIOUS}:{HEAD}:c77e2454533d"


SETUP_PLAN = f"""\
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
stories:
  - id: 4-2
    unit: epic-4
    title: Set the stack commands
    kind: setup
    depends_on: []
    touches: ["config/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: fr-1
        sha256: {"a" * 64}
"""
SETUP_SPEC = ".ai-aftifacts/implementation-artifacts/spec-4-2-set-the-stack-commands.md"
SETUP_SPRINT = ".ai-aftifacts/implementation-artifacts/sprint-status.yaml"
TWO_SETUP_PLAN = (
    SETUP_PLAN
    + """\
  - id: 4-3
    unit: epic-4
    title: Set another stack command
    kind: setup
    depends_on: []
    touches: ["config/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: fr-1
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
"""
)


def _setup_spec(status="ready-for-dev"):
    return f"---\ntitle: Set the stack commands\nstatus: {status}\n---\n\n# Set the stack commands\n"


def _sprint(status="ready-for-dev"):
    return f"development_status:\n  4-2-set-the-stack-commands: {status}\n  4-1-create-and-close-named-labs: done\n"


class RecordingGit(GitCliApi):
    """The real git API with each push's branch recorded, so a two-push sync is visible."""

    def __init__(self):
        super().__init__()
        self.pushes = []

    def push(self, worktree, branch, token):
        self.pushes.append(branch)
        super().push(worktree, branch, token)


def _setup_origin(
    tmp_path,
    *,
    spec_status="ready-for-dev",
    sprint_text=None,
    subject="4-2: Set the stack commands (#7)",
    plan=SETUP_PLAN,
    pr_spec=None,
    pr_extra=None,
    merge_commit=False,
):
    """An origin where `staging` holds the setup Story and `main` holds its merged PR."""
    origin = make_origin(tmp_path)
    first = run_git("rev-parse", "main", cwd=origin).strip()
    push_change(origin, "staging", PLAN_PATH, plan, tmp_path / "plan")
    push_change(origin, "staging", SETUP_SPEC, _setup_spec(spec_status), tmp_path / "spec")
    if sprint_text is not None:
        push_change(origin, "staging", SETUP_SPRINT, sprint_text, tmp_path / "sprint")
    scratch = tmp_path / "pr"
    run_git("clone", "--quiet", str(origin), str(scratch))
    run_git("checkout", "--quiet", "-b", "setup/stack", "origin/main", cwd=scratch)
    (scratch / "config").mkdir()
    (scratch / "config" / "stack.toml").write_text("python\n")
    if pr_spec is not None:
        (scratch / SETUP_SPEC).parent.mkdir(parents=True)
        (scratch / SETUP_SPEC).write_text(pr_spec)
    for path, text in (pr_extra or {}).items():
        (scratch / path).parent.mkdir(parents=True, exist_ok=True)
        (scratch / path).write_text(text)
    run_git("add", "--all", cwd=scratch)
    run_git("commit", "--quiet", "-m", subject, cwd=scratch)
    run_git("push", "--quiet", "origin", "setup/stack", cwd=scratch)
    run_git("checkout", "--quiet", "main", cwd=scratch)
    if merge_commit:
        run_git("merge", "--quiet", "--no-ff", "-m", subject, "setup/stack", cwd=scratch)
    else:
        run_git("merge", "--quiet", "--squash", "setup/stack", cwd=scratch)
        run_git("commit", "--quiet", "-m", subject, cwd=scratch)
    run_git("push", "--quiet", "origin", "main", cwd=scratch)
    return origin, first


def test_should_open_one_sync_conflict_escalation_naming_the_paths_when_main_does_not_merge():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = ["src/app.py", "README.md"]
    escalations = []
    target = _target(mock_git, escalations=escalations)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError):
        act()
    [ask] = escalations
    assert ask.escalation_kind is EscalationKind.DECISION
    assert (ask.agent_id, ask.role.value) == ("delivery-manager", "delivery-manager")
    assert "- `src/app.py`\n- `README.md`" in ask.context
    assert "sync-staging" in ask.details
    first_id = ask.request_id
    with pytest.raises(FactoryError):
        target.execute(SyncStagingCommand())
    assert [other.request_id for other in escalations] == [first_id, first_id]


def test_should_write_the_setup_storys_status_only_done_when_main_holds_its_merged_pr(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint())
    gate = tmp_path / "gate"
    git = RecordingGit()
    target = _target(
        git,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert "4-2-set-the-stack-commands: done" in run_git("show", f"staging:{SETUP_SPRINT}", cwd=origin)
    assert run_git("log", "-1", "--format=%s", "staging", cwd=origin).strip() == "4-2: done"
    assert git.pushes == ["staging"]


def test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict(tmp_path):
    # Arrange
    origin, first = _setup_origin(
        tmp_path,
        sprint_text=_sprint(),
        pr_spec=_setup_spec() + "\n## Implementation Notes\n\nWrite the .gitignore.\n",
        pr_extra={".gitignore": "*.pyc\n"},
    )
    gate = tmp_path / "gate"
    git = RecordingGit()
    escalations = []
    target = _target(
        git,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
        escalations=escalations,
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    staging_spec = run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert "## Implementation Notes" not in staging_spec
    assert "status: done" in staging_spec
    assert run_git("show", "staging:.gitignore", cwd=origin) == "*.pyc\n"
    assert run_git("log", "-1", "--format=%s", "staging", cwd=origin).strip() == "4-2: done"
    assert SETUP_SPEC in run_git("log", "-1", "--format=%s", "staging~1", cwd=origin)
    assert escalations == []


def test_should_merge_and_write_done_when_the_only_conflict_is_a_non_ascii_ticket_tree_path(tmp_path):
    # Arrange
    non_ascii = ".ai-aftifacts/specs/spec-todo-cli/stories/café-setup.md"
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint(), pr_extra={non_ascii: "main side\n"})
    push_change(origin, "staging", non_ascii, "staging side\n", tmp_path / "staging-non-ascii")
    gate = tmp_path / "gate"
    git = RecordingGit()
    escalations = []
    target = _target(
        git,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
        escalations=escalations,
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert run_git("show", f"staging:{non_ascii}", cwd=origin) == "staging side\n"
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert escalations == []


def test_should_refuse_cf609_when_the_ticket_tree_merge_leaves_a_conflict():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = [SETUP_SPEC]
    mock_git.kept_conflicts = [SETUP_SPEC]
    escalations = []
    target = _target(mock_git, escalations=escalations)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STAGING_CONFLICT
    assert len(escalations) == 1
    assert SETUP_SPEC in escalations[0].context
    assert "Ticket Tree paths could not be settled" in raised.value.message
    assert SETUP_SPEC in raised.value.message
    assert not any(call[0] in ("push", "commit_all") for call in mock_git.calls)


def test_should_write_no_done_when_main_moved_without_the_setup_storys_merged_pr(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, subject="9-9: Another Story (#8)")
    gate = tmp_path / "gate"
    target = _target(
        RecordingGit(),
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: ready-for-dev" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert run_git("log", "-1", "--format=%s", "staging", cwd=origin).strip() != "4-2: done"


def test_should_write_no_done_when_the_setup_storys_spec_already_says_done(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, spec_status="done", sprint_text=_sprint("done"))
    gate = tmp_path / "gate"
    git = RecordingGit()
    target = _target(
        git,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert run_git("log", "-1", "--format=%s", "staging", cwd=origin).strip() != "4-2: done"
    assert git.pushes == ["staging"]


QUICK_PLAN = f"""\
version: 1
work_units:
  - id: spec-checkout
    flow: quick
    path: .ai-aftifacts/specs/spec-checkout/SPEC.md
    reason: One small requirement.
stories:
  - id: checkout.1
    unit: spec-checkout
    title: Set the stack commands
    kind: setup
    depends_on: []
    touches: ["config/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: fr-1
        sha256: {"a" * 64}
"""
QUICK_SPEC = ".ai-aftifacts/specs/spec-checkout/stories/1-set-the-stack-commands.md"


def _quick_spec(status="ready-for-dev"):
    return f"---\ntitle: Set the stack commands\nstatus: {status}\n---\n\n# Set the stack commands\n"


def _setup_record(branch="setup/stack", story_id="4-2", pr=None):
    entry = {
        "path": f"/home/work/lab-1/story-{story_id}",
        "kind": "setup",
        "story_id": story_id,
        "branch": branch,
        "head": "0" * 40,
        "dirty": False,
    }
    if pr is not None:
        entry["pr"] = pr
    return {"worktrees": [entry]}


def _merge_setup_to_main(origin, tmp_path, *, subject="4-2: Set the stack commands (#7)"):
    """Squash-merge one setup commit into `main`, as the User does."""
    scratch = tmp_path / "setup-pr"
    run_git("clone", "--quiet", str(origin), str(scratch))
    run_git("checkout", "--quiet", "-b", "setup/stack", "origin/main", cwd=scratch)
    (scratch / "config").mkdir()
    (scratch / "config" / "stack.toml").write_text("python\n")
    run_git("add", "config/stack.toml", cwd=scratch)
    run_git("commit", "--quiet", "-m", subject, cwd=scratch)
    run_git("push", "--quiet", "origin", "setup/stack", cwd=scratch)
    run_git("checkout", "--quiet", "main", cwd=scratch)
    run_git("merge", "--quiet", "--squash", "setup/stack", cwd=scratch)
    run_git("commit", "--quiet", "-m", subject, cwd=scratch)
    run_git("push", "--quiet", "origin", "main", cwd=scratch)


def test_should_write_the_setup_done_on_the_retry_after_a_refused_sync(tmp_path):
    # Arrange
    origin = make_origin(tmp_path)
    push_change(origin, "staging", PLAN_PATH, SETUP_PLAN, tmp_path / "plan")
    push_change(origin, "staging", SETUP_SPEC, _setup_spec(), tmp_path / "spec")
    push_change(origin, "staging", SETUP_SPRINT, _sprint(), tmp_path / "sprint")
    push_change(origin, "staging", "config/stack.toml", "staging\n", tmp_path / "conflict")
    start = run_git("rev-parse", "main", cwd=origin).strip()
    _merge_setup_to_main(origin, tmp_path)
    main_now = run_git("rev-parse", "main", cwd=origin).strip()
    gate = tmp_path / "gate"
    first = _target(
        RecordingGit(),
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": main_now}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )
    with pytest.raises(FactoryError) as refused:
        first.execute(SyncStagingCommand())
    assert refused.value.error_code is ErrorCode.STAGING_CONFLICT
    hand = tmp_path / "hand"
    run_git("clone", "--quiet", str(origin), str(hand))
    run_git("checkout", "--quiet", "staging", cwd=hand)
    run_git("merge", "--quiet", "--no-edit", "-X", "ours", "origin/main", cwd=hand)
    run_git("push", "--quiet", "origin", "staging", cwd=hand)
    gate2 = tmp_path / "gate2"
    git = RecordingGit()
    records = FakeRecords()
    _seed_setup_run(records, start)
    retry = _target(
        git,
        records=records,
        origin_url=str(origin),
        gate=gate2,
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": main_now}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(gate2 / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(),
    )

    # Act
    retry.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert run_git("log", "-1", "--format=%s", "staging", cwd=origin).strip() == "4-2: done"
    assert git.pushes == ["staging"]


def test_should_write_a_quick_flow_setup_storys_spec_done_when_sprint_holds_no_line(tmp_path):
    # Arrange
    origin = make_origin(tmp_path)
    push_change(origin, "staging", PLAN_PATH, QUICK_PLAN, tmp_path / "plan")
    push_change(origin, "staging", QUICK_SPEC, _quick_spec(), tmp_path / "spec")
    sprint = "development_status:\n  4-1-other: done\n"
    push_change(origin, "staging", SETUP_SPRINT, sprint, tmp_path / "sprint")
    _merge_setup_to_main(origin, tmp_path, subject="checkout.1: Set the stack commands (#9)")
    gate = tmp_path / "gate"
    target = _target(
        RecordingGit(),
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": run_git("rev-parse", "main", cwd=origin).strip()}}
        ),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{QUICK_SPEC}", cwd=origin)
    assert run_git("show", f"staging:{SETUP_SPRINT}", cwd=origin) == sprint


def test_should_refuse_a_done_commit_that_touches_a_third_file(tmp_path):
    # Arrange
    origin = make_origin(tmp_path)
    push_change(origin, "staging", PLAN_PATH, SETUP_PLAN, tmp_path / "plan")
    push_change(origin, "staging", SETUP_SPEC, _setup_spec(), tmp_path / "spec")
    gate = tmp_path / "gate"
    git = RecordingGit()
    git.clone(str(origin), gate, "token")
    git.fetch(gate, "token")
    git.worktree_add_detached(gate, gate / "merge", "origin/staging")
    (gate / "merge" / "stray.txt").write_text("not a status line\n")
    target = _target(
        git,
        origin_url=str(origin),
        gate=gate,
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    act = lambda: target._done_on(gate / "merge", "4-2")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.DONE_DIFF_INVALID
    assert git.pushes == []


def test_should_use_a_distinct_escalation_id_when_another_main_head_is_refused():
    # Arrange
    escalations = []
    first_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    first_git.conflicts = ["src/app.py"]
    second_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m2", STAGING_REF: "s1", "HEAD": "s1"})
    second_git.conflicts = ["src/app.py"]
    first = _target(first_git, escalations=escalations)
    second = _target(second_git, escalations=escalations)

    # Act
    with pytest.raises(FactoryError):
        first.execute(SyncStagingCommand())
    with pytest.raises(FactoryError):
        second.execute(SyncStagingCommand())

    # Assert
    assert [ask.request_id for ask in escalations] == [
        "runner:sync-staging:m1:s1",
        "runner:sync-staging:m2:s1",
    ]


class BrokenSubjects(RecordingGit):
    """The real git API whose history read fails, so the sync must merge without writing a `done`."""

    def commit_subjects(self, path, base, head):
        raise FactoryError(ErrorCode.UNKNOWN, "git log failed")


def test_should_merge_without_a_done_when_the_main_history_does_not_read(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint())
    gate = tmp_path / "gate"
    git = BrokenSubjects()
    target = _target(
        git,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: ready-for-dev" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert "config/stack.toml" in run_git("ls-tree", "-r", "--name-only", "staging", cwd=origin)
    assert git.pushes == ["staging"]


def _seed_setup_run(records, sha, *, story_id="4-2", state="validating"):
    """The setup Story's run at `state`, as the Lab left it before the User merged its PR."""
    records.append(
        f"runs/{story_id}/state.jsonl",
        Record.create(
            "delivery-manager",
            "run.state-changed",
            f"seed:{story_id}",
            {"story_id": story_id, "from": None, "to": state, "lab_id": "lab-1", "sha": sha},
            NOW,
        ),
    )


def _seed_setup_push(records, *, story_id="4-2", branch="setup/stack", sha="0" * 40, at=NOW):
    """The Dev's `branch.pushed` for the setup Story, which names the branch and SHA it pushed."""
    records.append(
        "pushes.jsonl",
        Record.create(
            "lab-1-dev",
            "branch.pushed",
            f"push:{story_id}:{branch}:{sha[:7]}",
            {"story_id": story_id, "branch": branch, "sha": sha},
            at,
        ),
    )


def _sync_with_records(tmp_path, origin, first, records, *, snapshots=None, github=None, after_merged=None):
    gate = tmp_path / "gate"
    return _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=gate,
        snapshots=snapshots or FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
        github=github,
        after_merged=after_merged,
    )


@pytest.mark.parametrize("error", [None, FactoryError(ErrorCode.UNKNOWN, "down"), ValueError("a bug")])
def test_should_send_every_follow_up_once_when_the_sync_ends_a_setup_story(tmp_path, error):
    # Arrange
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint())
    records = FakeRecords()
    _seed_setup_run(records, first)
    sent = []

    def follow_up(command):
        sent.append(command)
        if error is not None:
            raise error

    target = _sync_with_records(tmp_path, origin, first, records, after_merged=follow_up)

    # Act
    target.execute(SyncStagingCommand())
    target.execute(SyncStagingCommand())

    # Assert
    [moved] = [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]
    assert sent == [
        AnnounceRetroCommand("4-2", "merged"),
        RecordRunCostCommand("4-2", "merged", moved.request_id),
        SummarizeStoryCostCommand("4-2"),
    ]


def test_should_write_the_merged_run_state_when_the_sync_writes_a_setup_done(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint())
    records = FakeRecords()
    _seed_setup_run(records, first)
    target = _sync_with_records(tmp_path, origin, first, records)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    records_written = records.records("runs/4-2/state.jsonl")
    run = Run.from_records(records_written)
    assert run.state is RunState.MERGED
    [moved] = [record for record in records_written if record.fields.get("to") == "merged"]
    assert moved.agent == "runner"
    assert moved.fields["sha"] == run_git("rev-parse", "staging", cwd=origin).strip()


def test_should_write_no_second_merged_record_when_the_same_sync_runs_again(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint())
    records = FakeRecords()
    _seed_setup_run(records, first)
    target = _sync_with_records(tmp_path, origin, first, records)

    # Act
    target.execute(SyncStagingCommand())
    target.execute(SyncStagingCommand())

    # Assert
    merged = [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]
    assert len(merged) == 1


def test_should_write_no_merged_record_when_the_push_fails(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint())
    records = FakeRecords()
    _seed_setup_run(records, first)

    class RefusingPush(RecordingGit):
        def push(self, worktree, branch, token):
            raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the remote is down")

    gate = tmp_path / "gate"
    target = _target(
        RefusingPush(),
        records=records,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError):
        act()
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.VALIDATING


def test_should_move_a_parked_setup_story_to_merged_when_its_pr_merged_to_main(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint())
    records = FakeRecords()
    _seed_setup_run(records, first, state="parked")
    target = _sync_with_records(tmp_path, origin, first, records)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.MERGED


def test_should_write_nothing_when_an_untouched_setup_branch_stays_at_main(tmp_path):
    # Arrange: the setup branch has no commit of its own, and `main` then moves for another reason.
    origin = make_origin(tmp_path)
    first = run_git("rev-parse", "main", cwd=origin).strip()
    push_change(origin, "staging", PLAN_PATH, SETUP_PLAN, tmp_path / "plan")
    push_change(origin, "staging", SETUP_SPEC, _setup_spec(), tmp_path / "spec")
    scratch = tmp_path / "untouched"
    run_git("clone", "--quiet", str(origin), str(scratch))
    run_git("checkout", "--quiet", "-b", "setup/stack", "origin/main", cwd=scratch)
    run_git("push", "--quiet", "origin", "setup/stack", cwd=scratch)
    push_change(origin, "main", "other.txt", "another Story\n", tmp_path / "unrelated")
    records = FakeRecords()
    _seed_setup_run(records, first)
    gate = tmp_path / "gate"
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: ready-for-dev" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert "other.txt" in run_git("ls-tree", "-r", "--name-only", "staging", cwd=origin)
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.VALIDATING


def test_should_write_the_merged_run_state_when_the_setup_spec_already_says_done(tmp_path):
    # Arrange: R14's pair — an earlier sync wrote `done`, the run stayed at `validating`.
    origin, first = _setup_origin(tmp_path, spec_status="done", sprint_text=_sprint("done"))
    records = FakeRecords()
    _seed_setup_run(records, first)
    target = _sync_with_records(tmp_path, origin, first, records)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.MERGED


def test_should_write_the_lost_merged_state_on_the_next_sync(tmp_path):
    # Arrange: the first sync writes `done` and pushes, then its merged append fails.
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint())
    records = FakeRecords()
    _seed_setup_run(records, first)
    records.failures["runs/4-2/state.jsonl"] = [
        FactoryError(ErrorCode.LOCK_TIMEOUT, "the state log did not open")
    ]
    snapshots = FakeSnapshots({"github-watch.json": {"main_sha": first}})
    target = _sync_with_records(tmp_path, origin, first, records, snapshots=snapshots)

    # Act
    target.execute(SyncStagingCommand())
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.VALIDATING
    target.execute(SyncStagingCommand())
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.MERGED
    merged = [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]
    assert len(merged) == 1


def test_should_write_the_setup_done_when_the_squash_subject_has_no_colon(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, subject="4-2 Set the stack commands (#7)", sprint_text=_sprint())
    gate = tmp_path / "gate"
    target = _target(
        RecordingGit(),
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)


def test_should_write_the_setup_done_when_the_plan_title_changed_after_the_pr(tmp_path):
    # Arrange
    edited = SETUP_PLAN.replace(
        "    title: Set the stack commands", "    title: Set the stack runner commands"
    )
    origin, first = _setup_origin(
        tmp_path, subject="Set the stack commands (#7)", plan=edited, sprint_text=_sprint()
    )
    gate = tmp_path / "gate"
    records = FakeRecords()
    _seed_setup_run(records, first)
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)


def test_should_write_no_done_when_an_old_subject_names_the_story_but_its_pr_never_merged(tmp_path):
    # Arrange
    origin = make_origin(tmp_path)
    scratch = tmp_path / "old"
    run_git("clone", "--quiet", str(origin), str(scratch))
    (scratch / "old.txt").write_text("old\n")
    run_git("add", "old.txt", cwd=scratch)
    run_git("commit", "--quiet", "-m", "4-2: Old title (#1)", cwd=scratch)
    run_git("push", "--quiet", "origin", "main", cwd=scratch)
    push_change(origin, "staging", PLAN_PATH, SETUP_PLAN, tmp_path / "plan")
    push_change(origin, "staging", SETUP_SPEC, _setup_spec(), tmp_path / "spec")
    push_change(origin, "setup/stack", "config/stack.toml", "python\n", tmp_path / "branch")
    gate = tmp_path / "gate"
    target = _target(
        RecordingGit(),
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots(
            {
                "github-watch.json": {"main_sha": run_git("rev-parse", "main", cwd=origin).strip()},
                "worktrees.json": _setup_record(),
            }
        ),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: ready-for-dev" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)


def test_should_merge_and_write_done_when_worktrees_json_is_malformed(tmp_path, caplog):
    # Arrange
    origin, _ = _setup_origin(tmp_path, sprint_text=_sprint())
    gate = tmp_path / "gate"
    git = RecordingGit()
    target = _target(
        git,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots({}, error=ValueError("torn")),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    warnings = [record for record in caplog.records if "worktrees.json" in record.getMessage()]
    assert len(warnings) == 1


class FakeMergedPull:
    """GitHub's answer after a merge whose head branch GitHub then deleted.

    It answers a PR only for the base it merged into, so a reader that asks the wrong base sees none.
    """

    def __init__(
        self,
        branch="setup/stack",
        base="main",
        merged_at="2026-11-03T09:00:00Z",
        head_sha="0" * 40,
    ):
        self.branch = branch
        self.base = base
        self.merged_at = merged_at
        self.head_sha = head_sha
        self.asked = []
        self.bases = []

    def pull_for_commit(self, sha, base=STAGING_BRANCH):
        self.asked.append(sha)
        self.bases.append(base)
        return 7 if base == self.base else None

    def merged_pulls_for_commit(self, sha, base=STAGING_BRANCH):
        self.asked.append(sha)
        self.bases.append(base)
        return (7,) if base == self.base else ()

    def read_pr(self, number):
        return PullRequestState(
            number,
            "https://github.com/acme/shop/pull/7",
            self.head_sha,
            self.branch,
            self.base,
            "closed",
            self.merged_at,
            "4-2: Set the stack commands (#7)",
        )


def test_should_write_the_setup_done_when_the_merged_branch_was_deleted(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, sprint_text=_sprint())
    run = Record.create(
        "delivery-manager",
        "run.state-changed",
        "seed:4-2",
        {"story_id": "4-2", "from": None, "to": "claimed", "lab_id": "lab-1", "sha": first},
        NOW,
    )
    records = FakeRecords()
    records.append("runs/4-2/state.jsonl", run)
    gate = tmp_path / "gate"
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=gate,
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(gate / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(),
    )
    scratch = tmp_path / "delete"
    run_git("clone", "--quiet", str(origin), str(scratch))
    run_git("checkout", "--quiet", "staging", cwd=scratch)
    run_git("merge", "--quiet", "--no-edit", "origin/main", cwd=scratch)
    run_git("push", "--quiet", "origin", "staging", cwd=scratch)
    run_git("push", "--quiet", "origin", "--delete", "setup/stack", cwd=scratch)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    [moved] = [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]
    assert moved.fields["pr"] == 7


def test_should_write_one_done_and_merged_when_a_setup_pr_merged_into_main_with_a_merge_commit(tmp_path):
    # Arrange
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    github = FakeMergedPull()
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=github,
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    done = [
        line
        for line in run_git("log", "--format=%s", "staging", cwd=origin).splitlines()
        if line == "4-2: done"
    ]
    assert len(done) == 1
    [moved] = [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]
    assert moved.fields["pr"] == 7
    assert github.bases == ["main"]


def test_should_write_one_done_and_merged_when_a_setup_pr_merged_into_the_configured_branch(tmp_path):
    # Arrange: the merge sits on `idea/x` only; `main` stays at the commit before it.
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    run_git("branch", "idea/x", "main", cwd=origin)
    run_git("update-ref", "refs/heads/main", first, cwd=origin)
    records = FakeRecords()
    _seed_setup_run(records, first)
    github = FakeMergedPull(base="idea/x")
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=github,
        main_branch=MainBranch("idea/x"),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    done = [
        line
        for line in run_git("log", "--format=%s", "staging", cwd=origin).splitlines()
        if line == "4-2: done"
    ]
    assert len(done) == 1
    [moved] = [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]
    assert moved.fields["pr"] == 7
    assert github.bases == ["idea/x"]
    assert run_git("rev-parse", "main", cwd=origin).strip() == first


def test_should_find_the_merged_setup_pr_when_only_the_push_record_names_its_branch(tmp_path):
    # Arrange
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    _seed_setup_push(records)
    github = FakeMergedPull()
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=github,
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.MERGED
    assert github.bases == ["main"]


def test_should_take_the_merged_pr_when_its_head_branch_was_renamed_after_the_push(tmp_path):
    # Arrange
    pushed = "a" * 40
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    _seed_setup_push(records, branch="setup/stack", sha=pushed)
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(branch="setup/renamed", head_sha=pushed),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.MERGED


def test_should_take_the_merged_pr_when_a_newer_push_names_another_branch(tmp_path):
    # Arrange
    pushed = "a" * 40
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    _seed_setup_push(records, branch="setup/stack", sha=pushed, at=NOW)
    _seed_setup_push(
        records,
        branch="setup/other",
        sha="b" * 40,
        at=datetime(2026, 11, 3, 10, 0, tzinfo=UTC),
    )
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(branch="setup/stack", head_sha=pushed),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.MERGED


def test_should_take_the_merged_pr_when_the_worktree_record_is_stale(tmp_path):
    # Arrange
    pushed = "a" * 40
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    _seed_setup_push(records, branch="setup/real", sha=pushed)
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots(
            {
                "github-watch.json": {"main_sha": first},
                "worktrees.json": _setup_record(branch="setup/stale"),
            }
        ),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(branch="setup/real", head_sha=pushed),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.MERGED


def test_should_not_take_another_setup_storys_merged_pr(tmp_path):
    # Arrange
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    _seed_setup_push(records, branch="setup/stack", sha="a" * 40)
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(branch="setup/another", head_sha="c" * 40),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: ready-for-dev" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert not [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]


def test_should_close_neither_story_when_two_stories_record_one_sha(tmp_path):
    # Arrange
    shared = "a" * 40
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
        plan=TWO_SETUP_PLAN,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    _seed_setup_run(records, first, story_id="4-3")
    _seed_setup_push(records, branch="setup/stack", sha=shared)
    _seed_setup_push(records, story_id="4-3", branch="setup/another", sha=shared)
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(branch="setup/foreign", head_sha=shared),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    for story_id in ("4-2", "4-3"):
        assert not [
            record
            for record in records.records(f"runs/{story_id}/state.jsonl")
            if record.fields.get("to") == "merged"
        ]


def test_should_check_every_merged_pull_when_one_names_the_story(tmp_path):
    # Arrange
    class _TwoPulls:
        def __init__(self):
            self.read = []

        def merged_pulls_for_commit(self, sha, base=STAGING_BRANCH):
            return (8, 7)

        def pull_for_commit(self, sha, base=STAGING_BRANCH):
            return 8

        def read_pr(self, number):
            self.read.append(number)
            head = "setup/foreign" if number == 8 else "setup/stack"
            return PullRequestState(
                number,
                f"https://github.com/acme/shop/pull/{number}",
                "0" * 40,
                head,
                "main",
                "closed",
                "2026-11-03T09:00:00Z",
                "Set the stack commands",
            )

    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    github = _TwoPulls()
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=github,
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert 7 in github.read


def test_should_close_on_the_recorded_pr_when_no_branch_or_sha_matches(tmp_path):
    # Arrange
    class _OwnNumber:
        def merged_pulls_for_commit(self, sha, base=STAGING_BRANCH):
            return ()

        def pull_for_commit(self, sha, base=STAGING_BRANCH):
            return 7

        def read_pr(self, number):
            return PullRequestState(
                number,
                "https://github.com/acme/shop/pull/7",
                "b" * 40,
                "setup/renamed",
                "main",
                "closed",
                "2026-11-03T09:00:00Z",
                "Set the stack commands",
            )

    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    _seed_setup_push(records, branch="setup/stack", sha="a" * 40)
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots(
            {
                "github-watch.json": {"main_sha": first},
                "worktrees.json": _setup_record(pr=7),
            }
        ),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=_OwnNumber(),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: done" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    run = Run.from_records(records.records("runs/4-2/state.jsonl"))
    assert run.state is RunState.MERGED


def test_should_not_take_a_merged_pr_whose_head_is_not_a_setup_branch(tmp_path):
    # Arrange
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(branch="story/4-2"),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: ready-for-dev" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert not [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]


def test_should_not_take_a_closed_unmerged_pr_as_the_setup_merge(tmp_path):
    # Arrange
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(merged_at=None),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: ready-for-dev" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert not [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]


def test_should_skip_the_merged_pr_probe_when_worktrees_json_did_not_read(tmp_path):
    # Arrange
    class _UnreadableWorktrees(FakeSnapshots):
        def read(self, name):
            if name == "worktrees.json":
                raise OSError("torn")
            return super().read(name)

    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    _seed_setup_push(records)
    github = FakeMergedPull()
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=_UnreadableWorktrees({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=github,
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: ready-for-dev" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert github.asked == []


def test_should_skip_the_merged_pr_probe_when_the_run_is_already_merged(tmp_path):
    # Arrange
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first, state="merged")
    _seed_setup_push(records)
    github = FakeMergedPull()
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots({"github-watch.json": {"main_sha": first}}),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=github,
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert github.asked == []


def test_should_not_take_a_merged_pr_into_staging_for_a_setup_story(tmp_path):
    # Arrange
    origin, first = _setup_origin(
        tmp_path,
        subject="Set the stack commands (#7)",
        sprint_text=_sprint(),
        merge_commit=True,
    )
    records = FakeRecords()
    _seed_setup_run(records, first)
    target = _target(
        RecordingGit(),
        records=records,
        origin_url=str(origin),
        gate=tmp_path / "gate",
        snapshots=FakeSnapshots(
            {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
        ),
        plan=YamlPlanRepository(tmp_path / "gate" / "merge", PyYamlParser(), JsonschemaValidator()),
        github=FakeMergedPull(base="staging"),
    )

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert "status: ready-for-dev" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert not [
        record for record in records.records("runs/4-2/state.jsonl") if record.fields.get("to") == "merged"
    ]


FEATURE_PLAN = SETUP_PLAN.replace("kind: setup", "kind: feature")


@pytest.mark.parametrize(("state", "status"), [("merged", "done"), ("parked", "in-review")])
def test_should_write_the_done_only_for_a_merged_run_when_the_user_merged_a_story_pr_by_hand(
    tmp_path, state, status
):
    # Arrange: the spec on `staging` still says `in-review`, because the hand merge carried no `done`.
    origin, first = _setup_origin(
        tmp_path, plan=FEATURE_PLAN, spec_status="in-review", sprint_text=_sprint("in-review")
    )
    records = FakeRecords()
    _seed_setup_run(records, first, state=state)
    target = _sync_with_records(tmp_path, origin, first, records)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert f"status: {status}" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
    assert f"4-2-set-the-stack-commands: {status}" in run_git("show", f"staging:{SETUP_SPRINT}", cwd=origin)


def test_should_write_one_done_commit_when_the_sync_after_a_hand_merge_runs_twice(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, plan=FEATURE_PLAN, spec_status="in-review")
    records = FakeRecords()
    _seed_setup_run(records, first, state="merged")
    target = _sync_with_records(tmp_path, origin, first, records)

    # Act
    target.execute(SyncStagingCommand())
    target.execute(SyncStagingCommand())

    # Assert
    assert run_git("log", "--format=%s", "staging", cwd=origin).splitlines().count("4-2: done") == 1


class _UnreadableRuns(FakeRecords):
    def records(self, path):
        if path.startswith("runs/"):
            raise OSError("the run does not read")
        return super().records(path)


def test_should_still_merge_main_when_the_run_of_one_story_does_not_read(tmp_path):
    # Arrange
    origin, first = _setup_origin(tmp_path, plan=FEATURE_PLAN, spec_status="in-review")
    target = _sync_with_records(tmp_path, origin, first, _UnreadableRuns())

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert run_git("show", "staging:config/stack.toml", cwd=origin) == "python\n"
    assert "status: in-review" in run_git("show", f"staging:{SETUP_SPEC}", cwd=origin)
