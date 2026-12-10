"""Story 9.18: the guard reads the scratchpad root Claude Code uses, not the one `TMPDIR` names."""

import os
from pathlib import Path

from celestia.shared.domain.rules.protected_path import is_own_scratchpad
from celestia.shared.transports.hooks import scratchpad

SESSION = "b44ce126-d1a5-4465-898a-43a8c562a7ea"


def test_should_read_claude_code_tmpdir_when_the_scratchpad_root_is_read(monkeypatch, tmp_path):
    # Arrange
    monkeypatch.setenv("TMPDIR", str(tmp_path / "decoy"))
    monkeypatch.setenv("CLAUDE_CODE_TMPDIR", str(tmp_path / "claude"))

    # Act
    result = scratchpad.root()

    # Assert
    assert result == (tmp_path / "claude").resolve() / f"claude-{os.getuid()}"


def test_should_ignore_tmpdir_when_claude_code_tmpdir_is_unset(monkeypatch, tmp_path):
    # Arrange
    monkeypatch.delenv("CLAUDE_CODE_TMPDIR", raising=False)
    monkeypatch.setenv("TMPDIR", str(tmp_path / "decoy"))

    # Act
    result = scratchpad.root()

    # Assert
    assert result == Path("/tmp").resolve() / f"claude-{os.getuid()}"


def test_should_allow_the_sessions_scratchpad_when_tmpdir_names_another_folder(monkeypatch, tmp_path):
    # Arrange
    monkeypatch.delenv("CLAUDE_CODE_TMPDIR", raising=False)
    monkeypatch.setenv("TMPDIR", str(tmp_path / "decoy"))
    cwd = Path("/Users/admin/.celestia/bmad-labs/work/operations-director")
    slug = "".join(character if character.isalnum() else "-" for character in str(cwd))
    path = scratchpad.root() / slug / SESSION / "scratchpad" / "report.md"

    # Act
    result = is_own_scratchpad(path, cwd, SESSION, scratchpad.root())

    # Assert
    assert result is True
