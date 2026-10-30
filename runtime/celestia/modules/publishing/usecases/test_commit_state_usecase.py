import logging
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.publishing.usecases.commit_state_usecase import CommitStateUseCase
from celestia.modules.publishing.usecases.fakes import (
    IDENTITY,
    REMOTE_REF,
    FakeGit,
    FakeRejectedChanges,
    FakeWriteJournal,
    push_rejected,
    token_refused,
)
from celestia.shared.domain.types.file_change import FileChange
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, 0, tzinfo=UTC)
STATE = Path("/home/.celestia/acme-shop/gate/state")
RUNS = FileChange(".factory/runs/1-5/state.jsonl", tracked=True, deleted=False)
CONTROL = FileChange(".factory/control.json", tracked=True, deleted=False)
JOURNAL = {"runs/1-5/state.jsonl", "control.json"}
STAMP = "20261102T090000000000Z"


def _target(git, app_token, journal, vanished=()):
    rejected_changes = FakeRejectedChanges(git, vanished)
    return CommitStateUseCase(git, app_token, journal, rejected_changes, STATE, lambda: NOW)


def test_should_commit_as_the_bot_push_and_clear_the_journal_when_the_runner_wrote_records(mock_app_token):
    # Arrange
    mock_git = FakeGit(refs={"HEAD": "c0", REMOTE_REF: "c0"}, changes=[RUNS, CONTROL])
    journal = FakeWriteJournal(JOURNAL)
    target = _target(mock_git, mock_app_token, journal)

    # Act
    result = target.execute()

    # Assert
    assert (result.commit, result.pushed, result.rejected) == ("c1", True, ())
    assert mock_git.calls == [
        ("commit_all", "state: 2026-11-02T09:00:00+00:00", IDENTITY),
        ("push", "factory/state", "token1"),
    ]
    assert mock_git.commits == [[RUNS, CONTROL]]
    assert journal.paths() == frozenset()


def test_should_archive_and_restore_strays_and_commit_the_rest_when_others_changed_files(
    mock_app_token, caplog
):
    # Arrange
    new_stray = FileChange(".factory/evil.json", tracked=False, deleted=False)
    edited_stray = FileChange(".factory/budget.json", tracked=True, deleted=False)
    deleted_stray = FileChange(".factory/contacts.json", tracked=True, deleted=True)
    mock_git = FakeGit(
        refs={"HEAD": "c0", REMOTE_REF: "c0"}, changes=[RUNS, new_stray, edited_stray, deleted_stray]
    )
    target = _target(mock_git, mock_app_token, FakeWriteJournal(JOURNAL))

    # Act
    with caplog.at_level(logging.WARNING):
        result = target.execute()

    # Assert
    assert result.rejected == (".factory/evil.json", ".factory/budget.json", ".factory/contacts.json")
    assert [call for call in mock_git.calls if call[0] == "restore"] == [
        ("restore", ".factory/budget.json"),
        ("restore", ".factory/contacts.json"),
    ]
    assert mock_git.commits == [
        [
            RUNS,
            FileChange(f".factory/archive/rejected/{STAMP}/.factory/evil.json", tracked=False, deleted=False),
            FileChange(
                f".factory/archive/rejected/{STAMP}/.factory/budget.json", tracked=False, deleted=False
            ),
        ]
    ]
    assert [record.getMessage().rpartition(" (")[2] for record in caplog.records] == [
        f"kept as .factory/archive/rejected/{STAMP}/.factory/evil.json)",
        f"kept as .factory/archive/rejected/{STAMP}/.factory/budget.json)",
        "restored)",
    ]


def test_should_restore_and_commit_nothing_when_the_only_change_is_a_stray_deletion(mock_app_token):
    # Arrange
    deleted_stray = FileChange(".factory/contacts.json", tracked=True, deleted=True)
    mock_git = FakeGit(refs={"HEAD": "c0", REMOTE_REF: "c0"}, changes=[deleted_stray])
    target = _target(mock_git, mock_app_token, FakeWriteJournal())

    # Act
    result = target.execute()

    # Assert
    assert (result.commit, result.pushed) == (None, False)
    assert mock_git.calls == [("restore", ".factory/contacts.json")]


def test_should_fetch_rebase_and_push_again_when_the_push_is_rejected(mock_app_token):
    # Arrange
    mock_git = FakeGit(refs={"HEAD": "c0", REMOTE_REF: "c0"}, changes=[RUNS])
    mock_git.failures["push"] = [push_rejected()]
    target = _target(mock_git, mock_app_token, FakeWriteJournal(JOURNAL))

    # Act
    result = target.execute()

    # Assert
    assert result.pushed is True
    assert [call[0] for call in mock_git.calls] == ["commit_all", "push", "fetch", "rebase", "push"]
    assert ("rebase", "origin/factory/state", IDENTITY) in mock_git.calls


def test_should_raise_cf503_when_the_push_is_rejected_twice(mock_app_token):
    # Arrange
    mock_git = FakeGit(refs={"HEAD": "c0", REMOTE_REF: "c0"}, changes=[RUNS])
    mock_git.failures["push"] = [push_rejected(), push_rejected()]
    journal = FakeWriteJournal(JOURNAL)
    target = _target(mock_git, mock_app_token, journal)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PUSH_REJECTED
    assert journal.paths() == frozenset()


def test_should_renew_the_token_once_and_push_again_when_github_refuses_the_token(mock_app_token):
    # Arrange
    mock_git = FakeGit(refs={"HEAD": "c0", REMOTE_REF: "c0"}, changes=[RUNS])
    mock_git.failures["push"] = [token_refused()]
    target = _target(mock_git, mock_app_token, FakeWriteJournal(JOURNAL))

    # Act
    result = target.execute()

    # Assert
    assert result.pushed is True
    assert [call for call in mock_git.calls if call[0] == "push"] == [
        ("push", "factory/state", "token1"),
        ("push", "factory/state", "token2"),
    ]


def test_should_raise_cf502_when_github_refuses_the_renewed_token_too(mock_app_token):
    # Arrange
    mock_git = FakeGit(refs={"HEAD": "c0", REMOTE_REF: "c0"}, changes=[RUNS])
    mock_git.failures["push"] = [token_refused(), token_refused()]
    target = _target(mock_git, mock_app_token, FakeWriteJournal(JOURNAL))

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert mock_app_token.calls.count("renew") == 1


@pytest.mark.parametrize(("remote", "pushed"), [("c0", False), ("old", True)])
def test_should_push_only_when_head_is_ahead_of_origin_when_nothing_changed(mock_app_token, remote, pushed):
    # Arrange
    mock_git = FakeGit(refs={"HEAD": "c0", REMOTE_REF: remote})
    target = _target(mock_git, mock_app_token, FakeWriteJournal())

    # Act
    result = target.execute()

    # Assert
    assert (result.commit, result.pushed) == (None, pushed)
    assert [call[0] for call in mock_git.calls] == (["push"] if pushed else [])


def test_should_push_once_when_origin_has_no_state_branch_yet(mock_app_token):
    # Arrange
    mock_git = FakeGit(refs={"HEAD": "root"}, changes=[RUNS])
    target = _target(mock_git, mock_app_token, FakeWriteJournal(JOURNAL))

    # Act
    result = target.execute()

    # Assert
    assert result.pushed is True
    assert [call[0] for call in mock_git.calls].count("push") == 1


def test_should_log_and_go_on_when_a_stray_vanishes_before_it_is_kept(mock_app_token, caplog):
    # Arrange
    stray = FileChange(".factory/evil.json", tracked=False, deleted=False)
    mock_git = FakeGit(refs={"HEAD": "c0", REMOTE_REF: "c0"}, changes=[RUNS, stray])
    target = _target(mock_git, mock_app_token, FakeWriteJournal(JOURNAL), vanished={stray.path})

    # Act
    with caplog.at_level(logging.WARNING):
        result = target.execute()

    # Assert
    assert result.rejected == (".factory/evil.json",)
    assert "gone before it could be kept" in caplog.records[0].getMessage()


def test_should_not_reject_again_when_earlier_strays_wait_in_archive_rejected(mock_app_token):
    # Arrange
    kept = FileChange(f".factory/archive/rejected/{STAMP}/.factory/evil.json", tracked=False, deleted=False)
    mock_git = FakeGit(refs={"HEAD": "c0", REMOTE_REF: "c0"}, changes=[kept])
    target = _target(mock_git, mock_app_token, FakeWriteJournal())

    # Act
    result = target.execute()

    # Assert
    assert result.rejected == ()
    assert mock_git.commits == [[kept]]
