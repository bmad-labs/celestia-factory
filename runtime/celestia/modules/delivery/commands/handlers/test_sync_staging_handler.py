import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.observing.usecases.fakes import FakeHealth, FakeSnapshots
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
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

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


def _target(
    git, records=None, snapshots=None, health=None, woken=None, app_token=None, origin_url=URL, gate=GATE
):
    """The handler over in-memory stores; `woken` notes each wake it sends."""
    bus = CommandBus()
    woken = woken if woken is not None else []
    bus.register(WakeAgentCommand, woken.append)
    return SyncStagingHandler(
        git,
        app_token or FakeAppToken(),
        origin_url,
        gate,
        records or FakeRecords(),
        snapshots or FakeSnapshots(),
        health or FakeHealth(),
        bus,
        lambda: NOW,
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
    assert "both changed src/app.py, README.md" in raised.value.message
    assert not any(call[0] == "push" for call in mock_git.calls)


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
    assert mock_git.calls[-5:] == [
        ("push", "staging", "token1"),
        ("fetch", GATE, "token1"),
        ("reset_hard", MERGE, "origin/staging"),
        ("merge", MERGE, "origin/main", IDENTITY),
        ("push", "staging", "token1"),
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
    snapshots = FakeSnapshots({"main_sha": PREVIOUS})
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
    snapshots = FakeSnapshots({"main_sha": PREVIOUS})
    target = _target(mock_git, records=records, snapshots=snapshots)
    target.execute(SyncStagingCommand())
    snapshots.document["main_sha"] = "3" * 40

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
    snapshots = FakeSnapshots({"main_sha": HEAD})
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
    target = _target(mock_git, records=records, snapshots=FakeSnapshots({"main_sha": PREVIOUS}))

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
        snapshots=FakeSnapshots({"main_sha": HEAD}),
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
        snapshots=FakeSnapshots({"main_sha": HEAD}),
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
    target = _target(mock_git, records=records, snapshots=FakeSnapshots({"main_sha": PREVIOUS}))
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
    target = _target(mock_git, records=records, snapshots=FakeSnapshots({"main_sha": PREVIOUS}), woken=woken)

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
