from datetime import timedelta

import pytest

from celestia.shared.transports.cli.iterm_view import open_iterm_on_start, open_view

ATTACH = "tmux -L celestia -CC attach -d -t factory"


class FakeTmux:
    """The session runs once `up_after` has_session checks have failed."""

    def __init__(self, up_after=0, attached=False):
        self.up_after = up_after
        self.checks = 0
        self.attached = attached
        self.placeholders = []

    def has_session(self):
        self.checks += 1
        return self.checks > self.up_after

    def view_attached(self):
        return self.attached

    def open_placeholder(self, tab, text):
        self.placeholders.append((tab, text))


class FakeIterm:
    def __init__(self, reason=None):
        self.reason = reason
        self.commands = []

    def open_window(self, command):
        self.commands.append(command)
        return self.reason


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def test_should_open_the_attach_command_in_iterm2_when_the_session_runs():
    # Arrange
    mock_tmux = FakeTmux()
    mock_iterm = FakeIterm()
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result == "Opened the Factory view in iTerm2 (Factory and Labs tabs)."
    assert mock_iterm.commands == [ATTACH]
    assert mock_tmux.placeholders == [
        ("Labs", "No Lab runs yet. The Delivery Manager opens one for each Story."),
    ]


def test_should_open_no_second_window_when_a_view_is_already_attached():
    # Arrange
    mock_tmux = FakeTmux(attached=True)
    mock_iterm = FakeIterm()
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result == "Opened the Factory view in iTerm2 (Factory and Labs tabs)."
    assert mock_iterm.commands == []
    assert mock_tmux.placeholders == []


def test_should_wait_for_the_session_then_open_when_it_comes_up_within_the_wait():
    # Arrange
    mock_tmux = FakeTmux(up_after=3)
    mock_iterm = FakeIterm()
    clock = FakeClock()
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm, monotonic=clock.monotonic, sleep=clock.sleep)

    # Assert
    assert result.startswith("Opened")
    assert mock_tmux.checks == 4
    assert clock.now == pytest.approx(0.75)


def test_should_print_attach_command_without_iterm2_when_the_session_never_comes_up():
    # Arrange
    mock_iterm = FakeIterm()
    clock = FakeClock()
    target = open_view

    # Act
    result = target(
        FakeTmux(up_after=10_000),
        mock_iterm,
        wait=timedelta(seconds=10),
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )

    # Assert
    assert result == f"Open the Factory view with: {ATTACH} (the tmux session factory is not running)."
    assert mock_iterm.commands == []
    assert clock.now == pytest.approx(10)


def test_should_print_attach_command_and_reason_when_iterm2_cannot_open():
    # Arrange
    mock_iterm = FakeIterm("iTerm2 is not installed")
    target = open_view

    # Act
    result = target(FakeTmux(), mock_iterm)

    # Assert
    assert result == f"Open the Factory view with: {ATTACH} (iTerm2 is not installed)."


@pytest.mark.parametrize(
    ("factory_toml", "expected"),
    [
        ("open_iterm_on_start = false\n", False),
        ("open_iterm_on_start = true\n", True),
        ("budget_usd_per_day = 20\n", True),
        ('open_iterm_on_start = "false"\n', True),
        ("not toml [", True),
        (None, True),
    ],
    ids=["off", "on", "unset", "not-a-boolean", "not-toml", "no-file"],
)
def test_should_read_the_open_on_start_switch_when_the_config_is_read(tmp_path, factory_toml, expected):
    # Arrange
    if factory_toml is not None:
        (tmp_path / "factory.toml").write_text(factory_toml)
    target = open_iterm_on_start

    # Act
    result = target(tmp_path)

    # Assert
    assert result is expected


def test_should_read_the_switch_as_on_when_the_config_is_not_utf8(tmp_path):
    # Arrange
    (tmp_path / "factory.toml").write_bytes(b"open_iterm_on_start = false\n\xff")
    target = open_iterm_on_start

    # Act
    result = target(tmp_path)

    # Assert
    assert result is True
