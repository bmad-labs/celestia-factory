import json
from pathlib import Path

import pytest

from celestia.shared.files.repositories.file_claude_config_repository import FileClaudeConfigRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def test_should_add_the_trusted_folder_and_keep_other_keys_when_a_folder_is_trusted(tmp_path):
    # Arrange
    config = tmp_path / "claude"
    config.mkdir()
    (config / ".claude.json").write_text(json.dumps({"theme": "dark", "projects": {"/a": {"x": 1}}}))
    target = FileClaudeConfigRepository(config, tmp_path / "user-skills")

    # Act
    target.trust([Path("/w/po")])

    # Assert
    assert json.loads((config / ".claude.json").read_text()) == {
        "theme": "dark",
        "projects": {"/a": {"x": 1}, "/w/po": {"hasTrustDialogAccepted": True}},
        "hasCompletedOnboarding": True,
    }


def test_should_create_the_config_file_when_the_first_folder_is_trusted(tmp_path):
    # Arrange
    config = tmp_path / "claude"
    target = FileClaudeConfigRepository(config, tmp_path / "user-skills")

    # Act
    target.trust([Path("/w/po")])

    # Assert
    assert json.loads((config / ".claude.json").read_text()) == {
        "projects": {"/w/po": {"hasTrustDialogAccepted": True}},
        "hasCompletedOnboarding": True,
    }


def test_should_leave_the_file_untouched_when_the_folder_is_already_trusted(tmp_path):
    # Arrange
    config = tmp_path / "claude"
    config.mkdir()
    text = '{"projects": {"/w/po": {"hasTrustDialogAccepted": true}}, "hasCompletedOnboarding": true}'
    (config / ".claude.json").write_text(text)
    target = FileClaudeConfigRepository(config, tmp_path / "user-skills")

    # Act
    target.trust([Path("/w/po")])

    # Assert
    assert (config / ".claude.json").read_text() == text


def test_should_mark_the_config_as_past_its_first_run_when_every_folder_is_trusted(tmp_path):
    # Arrange
    config = tmp_path / "claude"
    config.mkdir()
    (config / ".claude.json").write_text('{"projects": {"/w/po": {"hasTrustDialogAccepted": true}}}')
    target = FileClaudeConfigRepository(config, tmp_path / "user-skills")

    # Act
    target.trust([Path("/w/po")])

    # Assert
    assert json.loads((config / ".claude.json").read_text())["hasCompletedOnboarding"] is True


def test_should_link_the_user_skills_folder_when_no_link_exists(tmp_path):
    # Arrange
    config = tmp_path / "claude"
    user_skills = tmp_path / "home" / ".claude" / "skills"
    target = FileClaudeConfigRepository(config, user_skills)

    # Act
    target.link_user_skills()

    # Assert
    assert (config / "skills").readlink() == user_skills


def test_should_keep_what_is_there_when_skills_already_exists(tmp_path):
    # Arrange
    config = tmp_path / "claude"
    (config / "skills").mkdir(parents=True)
    target = FileClaudeConfigRepository(config, tmp_path / "user-skills")

    # Act
    target.link_user_skills()

    # Assert
    assert not (config / "skills").is_symlink()


def test_should_trust_every_folder_in_one_write_when_several_are_new(tmp_path):
    # Arrange
    config = tmp_path / "claude"
    target = FileClaudeConfigRepository(config, tmp_path / "user-skills")

    # Act
    target.trust([Path("/w/po"), Path("/w/architect")])

    # Assert
    assert json.loads((config / ".claude.json").read_text())["projects"] == {
        "/w/po": {"hasTrustDialogAccepted": True},
        "/w/architect": {"hasTrustDialogAccepted": True},
    }


@pytest.mark.parametrize(("text", "message"), [("{", "is not JSON"), ("[]", "is not a JSON object")])
def test_should_raise_cf999_naming_the_file_when_the_config_is_not_a_json_object(tmp_path, text, message):
    # Arrange
    config = tmp_path / "claude"
    config.mkdir()
    (config / ".claude.json").write_text(text)
    target = FileClaudeConfigRepository(config, tmp_path / "user-skills")

    # Act
    act = lambda: target.trust([Path("/w/po")])

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code == ErrorCode.UNKNOWN
    assert raised.value.message == f"{config / '.claude.json'} {message}; fix or remove it"


def test_should_read_again_when_the_first_read_finds_a_half_written_file(tmp_path, monkeypatch):
    # Arrange
    config = tmp_path / "claude"
    config.mkdir()
    path = config / ".claude.json"
    path.write_text('{"theme": "dark"}')
    reads = iter(['{"the', '{"theme": "dark"}'])
    monkeypatch.setattr(Path, "read_text", lambda self, encoding=None: next(reads))
    target = FileClaudeConfigRepository(config, tmp_path / "user-skills")

    # Act
    target.trust([Path("/w/po")])

    # Assert
    monkeypatch.undo()
    assert json.loads(path.read_text()) == {
        "theme": "dark",
        "projects": {"/w/po": {"hasTrustDialogAccepted": True}},
        "hasCompletedOnboarding": True,
    }


def test_should_find_the_transcript_only_when_its_file_exists(tmp_path):
    # Arrange
    config = tmp_path / "claude"
    folder = Path("/w/po")
    transcript = config / "projects" / "-w-po" / "s-1.jsonl"
    transcript.parent.mkdir(parents=True)
    transcript.write_text("{}\n")
    target = FileClaudeConfigRepository(config, tmp_path / "user-skills")

    # Act
    result = [target.has_transcript(folder, "s-1"), target.has_transcript(folder, "s-2")]

    # Assert
    assert result == [True, False]
