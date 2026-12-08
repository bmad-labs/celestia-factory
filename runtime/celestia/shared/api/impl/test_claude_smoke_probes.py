import json

from celestia.shared.api.impl.claude_smoke_probes import SmokeFolders, prepare, waiting_settings
from celestia.shared.domain.rules.claude_provider import ClaudeProvider


def test_should_write_the_users_api_key_helper_when_the_provider_names_one(tmp_path):
    # Arrange
    folders = SmokeFolders(tmp_path)
    provider = ClaudeProvider(key_helper="/usr/local/bin/get-key")

    # Act
    prepare(folders, provider, tmp_path / "user-settings.json")

    # Assert
    settings = json.loads(folders.settings.read_text(encoding="utf-8"))
    assert settings["apiKeyHelper"] == "/usr/local/bin/get-key"
    assert not (folders.home / "bin" / "claude-key").exists()


def test_should_register_the_permission_request_probe_when_the_smoke_settings_are_built(tmp_path):
    # Arrange
    folders = SmokeFolders(tmp_path)

    # Act
    prepare(folders, ClaudeProvider(), tmp_path / "user-settings.json")

    # Assert
    settings = json.loads(folders.settings.read_text(encoding="utf-8"))
    [entry] = settings["hooks"]["PermissionRequest"]
    [hook] = entry["hooks"]
    assert hook["command"].endswith(f"permission-request {folders.hooks} {folders.bell}")
    assert hook["timeout"] == 5


def test_should_keep_accept_edits_when_the_waiting_settings_are_written(tmp_path):
    # Arrange
    folders = SmokeFolders(tmp_path)
    prepare(folders, ClaudeProvider(), tmp_path / "user-settings.json")

    # Act
    waiting = json.loads(waiting_settings(folders.settings).read_text(encoding="utf-8"))

    # Assert
    assert waiting["permissions"]["defaultMode"] == "acceptEdits"
    assert (
        waiting["hooks"]["PermissionRequest"]
        == json.loads(folders.settings.read_text(encoding="utf-8"))["hooks"]["PermissionRequest"]
    )
