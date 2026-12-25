from pathlib import Path

import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.session_environment import session_environment
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT

HOME = Path("/Users/u/.celestia/acme-shop")


@pytest.mark.parametrize(
    "name",
    [
        "GITHUB_TOKEN",
        "AWS_SECRET_ACCESS_KEY",
        "DB_PASSWORD",
        "PGPASSWORD",
        "GPG_PASSPHRASE",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "SSH_PRIVATE_KEY_PATH",
        "OPENAI_API_KEY",
        "ANTHROPIC_APIKEY",
        "MY_ACCESSKEY",
        "SSH_AUTH_SOCK",
        "npm_config_authtoken",
        "PWD",
        "OLDPWD",
        "SHLVL",
        "_",
        "TMUX",
        "TMUX_PANE",
        "TERM",
        "TERM_PROGRAM",
        "TERM_PROGRAM_VERSION",
        "COLORTERM",
    ],
)
def test_should_drop_the_variable_when_its_name_looks_like_a_secret_or_shell_state(name):
    # Arrange
    login = {name: "value", "EDITOR": "vim"}

    # Act
    result = session_environment(login, HOME, "po", Role.PO, HOME / "work" / "po", DEFAULT_LAYOUT)

    # Assert
    assert name not in result
    assert result["EDITOR"] == "vim"


@pytest.mark.parametrize("name", ["LITELLM_KEY", "ACME_SIGNING", "UNKNOWN_SETTING", "HOMEBREW_GITHUB_X"])
def test_should_drop_the_variable_when_its_name_is_not_a_known_one(name):
    # Arrange
    login = {name: "value", "EDITOR": "vim"}

    # Act
    result = session_environment(login, HOME, "po", Role.PO, HOME / "work" / "po", DEFAULT_LAYOUT)

    # Assert
    assert name not in result
    assert result["EDITOR"] == "vim"


@pytest.mark.parametrize(
    "name", ["HOME", "LC_ALL", "JAVA_HOME", "https_proxy", "NODE_EXTRA_CA_CERTS", "NVM_DIR"]
)
def test_should_keep_the_variable_when_a_tool_of_an_agent_needs_it(name):
    # Arrange
    login = {name: "value"}

    # Act
    result = session_environment(login, HOME, "po", Role.PO, HOME / "work" / "po", DEFAULT_LAYOUT)

    # Assert
    assert result[name] == "value"


@pytest.mark.parametrize("name", ["LC_API_KEY", "LC_TOKEN"])
def test_should_drop_the_variable_when_a_locale_name_looks_like_a_secret(name):
    # Arrange
    login = {name: "value"}

    # Act
    result = session_environment(login, HOME, "po", Role.PO, HOME / "work" / "po", DEFAULT_LAYOUT)

    # Assert
    assert name not in result


def test_should_set_factory_variables_over_the_login_env_and_put_bin_first_on_path_when_built():
    # Arrange
    login = {
        "PATH": "/opt/homebrew/bin:/usr/bin",
        "CLAUDE_CONFIG_DIR": "/Users/u/.claude",
        "LANG": "en_US.UTF-8",
    }
    worktree = HOME / "work" / "review-lead"

    # Act
    result = session_environment(login, HOME, "review-lead", Role.REVIEW_LEAD, worktree, DEFAULT_LAYOUT)

    # Assert
    assert result == {
        "LANG": "en_US.UTF-8",
        "CLAUDE_CONFIG_DIR": f"{HOME}/claude",
        "CLAUDE_CODE_RETRY_WATCHDOG": "1",
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1",
        "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "0",
        "DISABLE_UPDATES": "1",
        "DISABLE_AUTOUPDATER": "1",
        "FACTORY_AGENT_ID": "review-lead",
        "FACTORY_ROLE": "review-lead",
        "FACTORY_HOME": str(HOME),
        "FACTORY_WORKTREE": str(worktree),
        "GH_CONFIG_DIR": f"{HOME}/gh",
        "PATH": f"{HOME}/bin:/opt/homebrew/bin:/usr/bin",
        **DEFAULT_LAYOUT.environment(),
    }


def test_should_put_the_feedback_survey_off_in_the_agent_environment_when_a_role_session_starts():
    # Arrange
    login = {}

    # Act
    result = session_environment(login, HOME, "po", Role.PO, HOME / "work" / "po", DEFAULT_LAYOUT)

    # Assert
    assert result["CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY"] == "1"


def test_should_put_only_bin_on_path_when_the_login_env_has_no_path():
    # Arrange
    login = {}

    # Act
    result = session_environment(login, HOME, "po", Role.PO, HOME / "work" / "po", DEFAULT_LAYOUT)

    # Assert
    assert result["PATH"] == f"{HOME}/bin"


@pytest.mark.parametrize(
    ("agent_id", "role"),
    [
        ("po", Role.PO),
        ("architect", Role.ARCHITECT),
        ("delivery-manager", Role.DELIVERY_MANAGER),
        ("review-lead", Role.REVIEW_LEAD),
        ("operations-director", Role.OPERATIONS_DIRECTOR),
        ("dev", Role.DEV),
        ("validator", Role.VALIDATOR),
        ("lab-2-dev", Role.DEV),
        ("lab-2-validator", Role.VALIDATOR),
    ],
)
def test_should_name_the_worktree_when_any_role_environment_is_built(agent_id, role):
    # Arrange
    worktree = HOME / "work" / agent_id

    # Act
    result = session_environment({}, HOME, agent_id, role, worktree, DEFAULT_LAYOUT)

    # Assert
    assert result["FACTORY_WORKTREE"] == str(worktree)


def test_should_add_the_lab_values_when_the_session_is_an_app_validator():
    # Arrange
    login = {}

    # Act
    result = session_environment(
        login, HOME, "lab-2-validator", Role.VALIDATOR, HOME / "work" / "lab-2-validator", DEFAULT_LAYOUT
    )

    # Assert
    assert (
        result["FACTORY_LAB_PORT_BASE"],
        result["FACTORY_LAB_DB"],
        result["FACTORY_LAB_PROJECT"],
    ) == ("4200", "lab-2", "lab-2")


def test_should_add_no_lab_value_when_the_session_is_a_dev_agent():
    # Arrange
    login = {}

    # Act
    result = session_environment(
        login, HOME, "lab-2-dev", Role.DEV, HOME / "work" / "lab-2-dev", DEFAULT_LAYOUT
    )

    # Assert
    assert [name for name in result if name.startswith("FACTORY_LAB_")] == []


def test_should_add_no_lab_value_when_the_session_is_a_shared_agent():
    # Arrange
    login = {}

    # Act
    result = session_environment(
        login,
        HOME,
        "delivery-manager",
        Role.DELIVERY_MANAGER,
        HOME / "work" / "delivery-manager",
        DEFAULT_LAYOUT,
    )

    # Assert
    assert [name for name in result if name.startswith("FACTORY_LAB_")] == []


def test_should_add_no_lab_value_when_a_validator_id_names_no_lab():
    # Arrange
    login = {}

    # Act
    result = session_environment(
        login, HOME, "validator", Role.VALIDATOR, HOME / "work" / "validator", DEFAULT_LAYOUT
    )

    # Assert
    assert [name for name in result if name.startswith("FACTORY_LAB_")] == []
