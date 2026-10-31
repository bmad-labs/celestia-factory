import json

from celestia.shared.files.repositories.user_claude_settings_repository import (
    UserClaudeSettingsRepository,
)


def test_should_answer_no_provider_when_the_user_settings_file_is_missing(tmp_path):
    # Arrange
    target = UserClaudeSettingsRepository(tmp_path / ".claude" / "settings.json")

    # Act
    provider = target.provider()

    # Assert
    assert (provider.inherited, provider.models) == (False, {})


def test_should_answer_no_provider_when_the_user_settings_file_is_not_json(tmp_path):
    # Arrange
    path = tmp_path / "settings.json"
    path.write_text("{not json")
    target = UserClaudeSettingsRepository(path)

    # Act
    provider = target.provider()

    # Assert
    assert provider.inherited is False


def test_should_answer_no_provider_when_the_user_settings_file_is_not_one_object(tmp_path):
    # Arrange
    path = tmp_path / "settings.json"
    path.write_text("[]")
    target = UserClaudeSettingsRepository(path)

    # Act
    provider = target.provider()

    # Assert
    assert provider.inherited is False


def test_should_report_the_provider_the_user_settings_name(tmp_path):
    # Arrange
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "env": {
                    "ANTHROPIC_BASE_URL": "http://localhost:4000",
                    "ANTHROPIC_API_KEY": "sk-uat",
                    "ANTHROPIC_DEFAULT_OPUS_MODEL": "copilot-opus-5.5",
                }
            }
        )
    )
    target = UserClaudeSettingsRepository(path)

    # Act
    provider = target.provider()

    # Assert
    assert (provider.base_url, provider.key_name, provider.models) == (
        "http://localhost:4000",
        "ANTHROPIC_API_KEY",
        {"opus": "copilot-opus-5.5"},
    )
    assert target.path == path
