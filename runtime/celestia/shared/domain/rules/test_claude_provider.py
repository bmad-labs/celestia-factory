import pytest

from celestia.shared.domain.rules.claude_provider import ClaudeProvider


def test_should_read_the_endpoint_key_and_models_when_the_user_settings_name_them():
    # Arrange
    document = {
        "env": {
            "ANTHROPIC_BASE_URL": "http://localhost:4000",
            "ANTHROPIC_API_KEY": "sk-uat",
            "ANTHROPIC_DEFAULT_OPUS_MODEL": "copilot-opus-5.5",
            "ANTHROPIC_DEFAULT_SONNET_MODEL": "copilot-sonnet-5.5",
        }
    }

    # Act
    provider = ClaudeProvider.from_settings(document)

    # Assert
    assert (provider.base_url, provider.key_name) == ("http://localhost:4000", "ANTHROPIC_API_KEY")
    assert provider.models == {"opus": "copilot-opus-5.5", "sonnet": "copilot-sonnet-5.5"}
    assert provider.environment() == {"ANTHROPIC_BASE_URL": "http://localhost:4000"}
    assert provider.inherited is True


@pytest.mark.parametrize("document", [None, {}, {"env": "none"}, {"env": {"LANG": "C"}}])
def test_should_inherit_nothing_when_the_user_settings_hold_no_provider(document):
    # Arrange
    target = ClaudeProvider

    # Act
    provider = target.from_settings(document)

    # Assert
    assert (provider.inherited, provider.environment(), provider.models) == (False, {}, {})


def test_should_carry_the_key_helper_when_the_user_settings_name_one():
    # Arrange
    document = {"apiKeyHelper": "/usr/local/bin/get-key"}

    # Act
    provider = ClaudeProvider.from_settings(document)

    # Assert
    assert (provider.key_name, provider.key_helper, provider.inherited) == (
        None,
        "/usr/local/bin/get-key",
        True,
    )


@pytest.mark.parametrize("helper", [None, "", "   ", 7], ids=["missing", "blank", "spaces", "not-text"])
def test_should_carry_no_key_helper_when_the_user_settings_name_none(helper):
    # Arrange
    document = {} if helper is None else {"apiKeyHelper": helper}

    # Act
    provider = ClaudeProvider.from_settings(document)

    # Assert
    assert provider.key_helper is None


def test_should_prefer_the_auth_token_over_the_api_key_when_both_are_set():
    # Arrange
    document = {"env": {"ANTHROPIC_AUTH_TOKEN": "bearer", "ANTHROPIC_API_KEY": "key"}}

    # Act
    provider = ClaudeProvider.from_settings(document)

    # Assert
    assert provider.key_name == "ANTHROPIC_AUTH_TOKEN"


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("claude-opus-5-5", "copilot-opus-5.5"),
        ("claude-sonnet-5-5", "copilot-sonnet-5.5"),
        ("claude-haiku", "claude-haiku"),
        ("something-else", "something-else"),
    ],
    ids=["opus", "sonnet", "no-haiku-alias", "unknown"],
)
def test_should_map_a_profile_model_to_the_users_family_when_an_alias_exists(model, expected):
    # Arrange
    provider = ClaudeProvider(models={"opus": "copilot-opus-5.5", "sonnet": "copilot-sonnet-5.5"})

    # Act
    result = provider.model_for(model)

    # Assert
    assert result == expected


def test_should_ignore_a_family_alias_that_is_not_text():
    # Arrange
    document = {"env": {"ANTHROPIC_DEFAULT_OPUS_MODEL": "", "ANTHROPIC_DEFAULT_SONNET_MODEL": 7}}

    # Act
    provider = ClaudeProvider.from_settings(document)

    # Assert
    assert provider.models == {}
