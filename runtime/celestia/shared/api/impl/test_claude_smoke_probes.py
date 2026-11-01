import json

from celestia.shared.api.impl.claude_smoke_probes import SmokeFolders, prepare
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
