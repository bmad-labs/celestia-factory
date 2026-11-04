import logging

from celestia.modules.delivery.usecases.fakes import NOW, FakeRecords, FakeWorktreeGit
from celestia.modules.delivery.usecases.refresh_worktrees_usecase import RefreshWorktreesUseCase
from celestia.shared.domain.entities.record import Record
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

HEAD = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
MOVED = "7c1d3e5f9a0b1c2d3e4f5061728394a5b6c7d8e9"
WRITTEN = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
LABS_LOG = "labs.jsonl"


class FakeSnapshots:
    """One snapshot in memory, with every `replace` counted so a quiet pass shows no write."""

    def __init__(self, document=None):
        self.document = document
        self.writes = []

    def read(self, name):
        return self.document

    def replace(self, name, document):
        self.writes.append(document)
        self.document = dict(document)


def _worktree(root, lab="lab-1", story="1-2"):
    """A worktree folder that holds a `.git` link, as git leaves one."""
    path = root / "work" / lab / f"story-{story}"
    path.mkdir(parents=True)
    (path / ".git").write_text("gitdir: ../..\n", encoding="utf-8")
    return path


def _entry(path, head=HEAD, dirty=False, **extra):
    return {
        "path": str(path),
        "kind": "story",
        "owner": "lab-1-dev",
        "lab_id": "lab-1",
        "story_id": "1-2",
        "branch": "story/1-2-login-lockout",
        "head": head,
        "dirty": dirty,
        **extra,
    }


def test_should_read_the_new_head_and_dirty_when_a_dev_agent_writes_a_file(tmp_path):
    # Arrange
    worktree = _worktree(tmp_path)
    git = FakeWorktreeGit(heads={worktree: MOVED}, changes={worktree: ["src/app.py"]})
    snapshots = FakeSnapshots({"updated_at": "2026-11-02T09:12:00Z", "worktrees": [_entry(worktree)]})
    target = RefreshWorktreesUseCase(git, snapshots, FakeRecords(), lambda: NOW)

    # Act
    target.execute()

    # Assert
    assert snapshots.writes == [
        {
            "updated_at": WRITTEN,
            "worktrees": [_entry(worktree, head=MOVED, dirty=True)],
        }
    ]


def test_should_drop_the_entry_when_its_folder_holds_no_git(tmp_path):
    # Arrange
    gone = tmp_path / "work" / "lab-1" / "story-1-2"
    gone.mkdir(parents=True)
    git = FakeWorktreeGit()
    snapshots = FakeSnapshots({"updated_at": "2026-11-02T09:12:00Z", "worktrees": [_entry(gone)]})
    target = RefreshWorktreesUseCase(git, snapshots, FakeRecords(), lambda: NOW)

    # Act
    target.execute()

    # Assert
    assert snapshots.writes == [{"updated_at": WRITTEN, "worktrees": []}]


def test_should_write_nothing_when_the_entry_did_not_change(tmp_path):
    # Arrange
    worktree = _worktree(tmp_path)
    git = FakeWorktreeGit(heads={worktree: HEAD}, changes={worktree: []})
    snapshots = FakeSnapshots({"updated_at": "2026-11-02T09:12:00Z", "worktrees": [_entry(worktree)]})
    target = RefreshWorktreesUseCase(git, snapshots, FakeRecords(), lambda: NOW)

    # Act
    target.execute()

    # Assert
    assert snapshots.writes == []


def test_should_keep_the_entry_and_log_a_warning_when_git_refuses_the_read(tmp_path, caplog):
    # Arrange
    worktree = _worktree(tmp_path)
    git = FakeWorktreeGit(failures={"ref_sha": [FactoryError(ErrorCode.UNKNOWN, "git refused")]})
    snapshots = FakeSnapshots({"updated_at": "2026-11-02T09:12:00Z", "worktrees": [_entry(worktree)]})
    target = RefreshWorktreesUseCase(git, snapshots, FakeRecords(), lambda: NOW)

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute()

    # Assert
    assert snapshots.writes == []
    assert "git did not read" in caplog.text


def test_should_write_nothing_when_the_file_was_never_written(tmp_path):
    # Arrange
    git = FakeWorktreeGit()
    snapshots = FakeSnapshots(None)
    target = RefreshWorktreesUseCase(git, snapshots, FakeRecords(), lambda: NOW)

    # Act
    target.execute()

    # Assert
    assert snapshots.writes == []


def test_should_replace_the_entry_of_the_same_path_when_a_worktree_is_recorded(tmp_path):
    # Arrange
    worktree = _worktree(tmp_path)
    other = _worktree(tmp_path, lab="lab-2", story="2-1")
    snapshots = FakeSnapshots(
        {
            "updated_at": WRITTEN,
            "worktrees": [_entry(worktree, head=HEAD), _entry(other)],
        }
    )
    target = RefreshWorktreesUseCase(FakeWorktreeGit(), snapshots, FakeRecords(), lambda: NOW)
    recorded = _entry(worktree, head=MOVED, dirty=True)

    # Act
    target.record(recorded)

    # Assert
    assert snapshots.writes == [
        {
            "updated_at": WRITTEN,
            "worktrees": [recorded, _entry(other)],
        }
    ]


def test_should_keep_the_fields_a_caller_omits_when_the_same_path_is_recorded(tmp_path):
    # Arrange
    worktree = _worktree(tmp_path)
    snapshots = FakeSnapshots(
        {"updated_at": WRITTEN, "worktrees": [_entry(worktree, head=HEAD, dirty=False)]}
    )
    target = RefreshWorktreesUseCase(FakeWorktreeGit(), snapshots, FakeRecords(), lambda: NOW)

    # Act
    target.record({"path": str(worktree), "dirty": True})

    # Assert
    assert snapshots.writes == [
        {"updated_at": WRITTEN, "worktrees": [_entry(worktree, head=HEAD, dirty=True)]}
    ]


def test_should_keep_the_entry_when_git_cannot_resolve_head(tmp_path):
    # Arrange
    worktree = _worktree(tmp_path)
    git = FakeWorktreeGit(changes={worktree: []})
    snapshots = FakeSnapshots({"updated_at": WRITTEN, "worktrees": [_entry(worktree)]})
    target = RefreshWorktreesUseCase(git, snapshots, FakeRecords(), lambda: NOW)

    # Act
    target.execute()

    # Assert
    assert snapshots.writes == []


def test_should_drop_only_the_entry_of_a_closed_lab(tmp_path):
    # Arrange
    closed = _worktree(tmp_path, lab="lab-1")
    open_ = _worktree(tmp_path, lab="lab-2", story="2-1")
    records = FakeRecords()
    _lab_record(records, "lab.created", "lab-1")
    _lab_record(records, "lab.created", "lab-2")
    _lab_record(records, "lab.destroyed", "lab-1")
    snapshots = FakeSnapshots(
        {
            "updated_at": WRITTEN,
            "worktrees": [
                _entry(closed),
                _entry(
                    open_,
                    owner="lab-2-dev",
                    lab_id="lab-2",
                    story_id="2-1",
                    branch="story/2-1-login-lockout",
                ),
            ],
        }
    )
    target = RefreshWorktreesUseCase(FakeWorktreeGit(), snapshots, records, lambda: NOW)

    # Act
    target.execute()

    # Assert
    assert snapshots.writes == [
        {
            "updated_at": WRITTEN,
            "worktrees": [
                _entry(
                    open_,
                    owner="lab-2-dev",
                    lab_id="lab-2",
                    story_id="2-1",
                    branch="story/2-1-login-lockout",
                )
            ],
        }
    ]


def _lab_record(records, kind, lab_id):
    return records.append(
        LABS_LOG, Record.create("runner", kind, f"runner:{kind}:{lab_id}", {"lab_id": lab_id}, NOW)
    )
