from pathlib import Path

from celestia.shared.domain.types.factory_home import FactoryHome


def test_should_put_factory_root_inside_state_worktree_when_paths_are_read():
    # Arrange
    target = FactoryHome(Path("/h"))

    # Act
    result = (target.state_worktree, target.factory_root, target.write_journal, target.socket)

    # Assert
    assert result == (
        Path("/h/gate/state"),
        Path("/h/gate/state/.factory"),
        Path("/h/registry/write-journal.txt"),
        Path("/h/registry/runner.sock"),
    )


def test_should_report_socket_path_does_not_fit_when_home_is_longer_than_the_unix_limit():
    # Arrange
    homes = [
        FactoryHome(Path("/Users/u/.celestia/acme-shop")),
        FactoryHome(Path("/Users/u/.celestia/" + "a" * 80)),
    ]

    # Act
    result = [home.socket_path_fits for home in homes]

    # Assert
    assert result == [True, False]


def test_should_place_work_and_claude_tools_paths_when_paths_are_read():
    # Arrange
    target = FactoryHome(Path("/Users/u/.celestia/acme-shop"))

    # Act
    result = (target.work, target.claude_tools)

    # Assert
    assert result == (
        Path("/Users/u/.celestia/acme-shop/work"),
        Path("/Users/u/.celestia/tools/claude"),
    )


def test_should_place_one_bell_per_agent_under_the_registry_when_paths_are_read():
    # Arrange
    target = FactoryHome(Path("/h"))

    # Act
    result = (target.doorbells, target.doorbell("review-lead"))

    # Assert
    assert result == (
        Path("/h/registry/doorbell"),
        Path("/h/registry/doorbell/review-lead.bell"),
    )


def test_should_place_session_paths_inside_home_when_paths_are_read():
    # Arrange
    target = FactoryHome(Path("/h"))

    # Act
    result = (target.claude_config, target.settings, target.bin, target.gh_config, target.session_lock("s1"))

    # Assert
    assert result == (
        Path("/h/claude"),
        Path("/h/settings"),
        Path("/h/bin"),
        Path("/h/gh"),
        Path("/h/registry/locks/s1.lock"),
    )


def test_should_place_the_app_secrets_under_one_secrets_folder_when_paths_are_read():
    # Arrange
    target = FactoryHome(Path("/h"))

    # Act
    result = (target.secrets, target.app_token_file, target.app_env_file)

    # Assert
    assert result == (
        Path("/h/secrets"),
        Path("/h/secrets/app-token"),
        Path("/h/secrets/app.env"),
    )
