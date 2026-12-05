from datetime import timedelta

import pytest

from celestia.shared.domain.types.iterm_tmux_settings import ItermTmuxSettings
from celestia.shared.transports.cli.iterm_view import (
    ALREADY_ATTACHED,
    OPENED,
    TABS_NOT_SET,
    TABS_UNSUPPORTED,
    open_iterm_on_start,
    open_view,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ATTACH = "tmux -L celestia -CC attach -d -t factory"
TABS_SET = ItermTmuxSettings(version="3.7.3", open_tmux_windows_in=2, auto_hide_client_session=True)
PAIR_OFF = ItermTmuxSettings(version="3.7.3", open_tmux_windows_in=1, auto_hide_client_session=False)


class FakeTmux:
    """The session runs once `up_after` has_session checks have failed.

    `client_on_open` models the control client that attaches a moment after a window opens; `attached_after`
    delays it by that many `view_attached` polls instead.
    """

    def __init__(
        self,
        up_after=0,
        attached=False,
        name_error=None,
        attached_after=None,
        attached_error=None,
        placeholder_error=None,
        client_on_open=True,
    ):
        self.up_after = up_after
        self.checks = 0
        self.attached = attached
        self.name_error = name_error
        self.attached_after = attached_after
        self.attached_error = attached_error
        self.placeholder_error = placeholder_error
        self.client_on_open = client_on_open
        self.client_checks = 0
        self.placeholders = []
        self.named = 0

    def has_session(self):
        self.checks += 1
        return self.checks > self.up_after

    def view_attached(self):
        self.client_checks += 1
        if self.attached_error is not None:
            raise self.attached_error
        if self.attached_after is not None:
            return self.client_checks > self.attached_after
        return self.attached

    def name_tabs_after_windows(self):
        self.named += 1
        if self.name_error is not None:
            raise self.name_error

    def open_placeholder(self, tab, text):
        if self.placeholder_error is not None:
            raise self.placeholder_error
        self.placeholders.append((tab, text))
        if self.client_on_open and self.attached_after is None:
            self.attached = True


class FakeIterm:
    def __init__(
        self,
        reason=None,
        settings=TABS_SET,
        error=None,
        window=False,
        open_error=None,
        window_error=None,
    ):
        self.reason = reason
        self.settings = settings
        self.error = error
        self.window = window
        self.open_error = open_error
        self.window_error = window_error
        self.commands = []
        self.settings_reads = 0
        self.window_checks = 0

    def tmux_settings(self):
        self.settings_reads += 1
        if self.error is not None:
            raise self.error
        return self.settings

    def window_open(self):
        self.window_checks += 1
        if self.window_error is not None:
            raise self.window_error
        return self.window

    def open_window(self, command):
        self.commands.append(command)
        if self.open_error is not None:
            raise self.open_error
        return self.reason


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def test_should_open_one_window_when_the_two_tab_settings_are_set():
    # Arrange
    mock_tmux = FakeTmux()
    mock_iterm = FakeIterm()
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == "Opened the Factory view in iTerm2 (Factory and Labs tabs)."
    assert result.failed is False
    assert mock_iterm.commands == [ATTACH]
    assert mock_iterm.settings_reads == 1
    # Criterion 1: the tabs carry the window names, so the pair is set once on the path that opens.
    assert mock_tmux.named == 1
    assert mock_tmux.placeholders == [
        ("Labs", "No Lab runs yet. The Delivery Manager opens one for each Story."),
    ]


def test_should_say_the_view_is_already_there_when_an_iterm2_window_and_a_factory_client_exist():
    # Arrange
    mock_tmux = FakeTmux(attached=True)
    mock_iterm = FakeIterm(settings=PAIR_OFF, window=True)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == f"{ALREADY_ATTACHED} {TABS_NOT_SET}"
    assert result.sentence.startswith(ALREADY_ATTACHED)
    assert result.sentence != "Opened the Factory view in iTerm2 (Factory and Labs tabs)."
    assert "iTerm2 → Settings → General → tmux" in result.sentence
    assert mock_iterm.commands == []
    assert mock_iterm.settings_reads == 1
    # S1: "nothing new was opened" is true, so no tmux window is written on this path.
    assert mock_tmux.placeholders == []
    # An attached session from before this version is relabelled too.
    assert mock_tmux.named == 1


def test_should_say_only_the_view_is_already_there_when_the_pair_is_set():
    # Arrange
    mock_tmux = FakeTmux(attached=True)
    mock_iterm = FakeIterm(window=True)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == ALREADY_ATTACHED
    assert "iTerm2 → Settings" not in result.sentence
    assert mock_tmux.placeholders == []


def test_should_open_a_window_when_iterm2_is_closed_and_a_stale_tmux_client_exists():
    # Arrange
    # A tmux control client survives a closed iTerm2; only iTerm2 itself can say the view is gone.
    mock_tmux = FakeTmux(attached=True)
    mock_iterm = FakeIterm(window=False)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == OPENED
    assert result.failed is False
    assert mock_iterm.window_checks == 1
    assert mock_iterm.commands == [ATTACH]


def test_should_open_a_window_when_iterm2_shows_a_user_window_and_no_factory_client():
    # Arrange
    # The common case: iTerm2 is open for the User's own shell, and no tmux client is attached.
    mock_tmux = FakeTmux(attached=False)
    mock_iterm = FakeIterm(window=True)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == OPENED
    assert mock_iterm.commands == [ATTACH]


def test_should_open_a_window_when_the_window_probe_cannot_answer():
    # Arrange
    # A denied System Events probe is unknown, not "no window": the view opens, never "already open".
    mock_tmux = FakeTmux(attached=True)
    mock_iterm = FakeIterm(window=None)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == OPENED
    assert result.sentence != ALREADY_ATTACHED
    assert mock_iterm.commands == [ATTACH]


def test_should_treat_a_stale_client_with_a_user_window_as_open_when_both_signals_are_true():
    # Arrange
    # Accepted limit: the two signals cannot tell a stale client in a User window from a real Factory
    # view. The case records the rarer pair as open rather than open a second window on every run.
    mock_tmux = FakeTmux(attached=True)
    mock_iterm = FakeIterm(window=True)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == ALREADY_ATTACHED
    assert mock_iterm.commands == []
    assert mock_tmux.placeholders == []


def test_should_wait_for_the_client_to_attach_before_it_answers_opened():
    # Arrange
    # The window exists before `sh -lc tmux -CC attach` has run; the open waits for the client.
    mock_tmux = FakeTmux(attached_after=2)
    mock_iterm = FakeIterm(window=False)
    clock = FakeClock()
    target = open_view

    # Act
    result = target(
        mock_tmux,
        mock_iterm,
        wait=timedelta(seconds=5),
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )

    # Assert
    assert result.sentence == OPENED
    assert mock_tmux.client_checks == 3
    assert clock.now == pytest.approx(0.5)
    assert mock_iterm.commands == [ATTACH]


def test_should_not_open_a_second_window_when_a_second_open_runs_after_the_client_attaches():
    # Arrange
    mock_tmux = FakeTmux(attached_after=2)
    mock_iterm = FakeIterm(window=False)
    clock = FakeClock()

    # Act
    first = open_view(
        mock_tmux,
        mock_iterm,
        wait=timedelta(seconds=5),
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )
    mock_iterm.window = True
    second = open_view(
        mock_tmux,
        mock_iterm,
        wait=timedelta(seconds=5),
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )

    # Assert
    assert first.sentence == OPENED
    assert second.sentence == ALREADY_ATTACHED
    assert mock_iterm.commands == [ATTACH]


def test_should_answer_cf613_when_the_window_check_raises():
    # Arrange
    mock_iterm = FakeIterm(window_error=FactoryError(ErrorCode.UNKNOWN, "the view check did not answer"))
    target = open_view

    # Act
    result = target(FakeTmux(), mock_iterm)

    # Assert
    assert result.failed is True
    assert result.sentence == (f"Open the Factory view with: {ATTACH} (the view check did not answer).")


def test_should_answer_cf613_when_the_tmux_client_check_raises():
    # Arrange
    mock_tmux = FakeTmux(attached_error=FactoryError(ErrorCode.UNKNOWN, "tmux list-clients did not run"))
    mock_iterm = FakeIterm(window=True)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.failed is True
    assert result.sentence == (f"Open the Factory view with: {ATTACH} (tmux list-clients did not run).")
    assert mock_iterm.commands == []


def test_should_answer_cf613_when_the_placeholder_cannot_open():
    # Arrange
    mock_tmux = FakeTmux(placeholder_error=FactoryError(ErrorCode.UNKNOWN, "tmux new-window did not run"))
    mock_iterm = FakeIterm(window=False)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.failed is True
    assert result.sentence == (f"Open the Factory view with: {ATTACH} (tmux new-window did not run).")
    assert mock_iterm.commands == []


def test_should_print_both_setting_paths_when_the_pair_is_not_set():
    # Arrange
    mock_tmux = FakeTmux()
    mock_iterm = FakeIterm(settings=PAIR_OFF)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == f"Opened the Factory view in iTerm2, but {TABS_NOT_SET}"
    assert result.sentence.startswith("Opened the Factory view in iTerm2, but iTerm2 will not show")
    assert "iTerm2 → Settings → General → tmux" in result.sentence
    assert "'Open tmux windows as tabs in the attaching window'" in result.sentence
    assert "'Automatically bury the tmux client session after connecting'" in result.sentence
    assert "'When attaching, restore windows as: Tabs in the attaching window'" in result.sentence
    assert result.sentence.endswith("Quit iTerm2 and open it again, then run: celestia open.")
    # R6: the command that would detach the view just opened is not printed again.
    assert ATTACH not in result.sentence
    assert mock_iterm.commands == [ATTACH]
    assert len(mock_tmux.placeholders) == 1


def test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting():
    # Arrange
    mock_tmux = FakeTmux()
    mock_iterm = FakeIterm(
        settings=ItermTmuxSettings(version="3.5.10", open_tmux_windows_in=1, auto_hide_client_session=None)
    )
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == (
        f"Opened the Factory view in iTerm2. {TABS_UNSUPPORTED.format(version='3.5.10')}"
    )
    assert "This iTerm2 is 3.5.10" in result.sentence
    assert "Update iTerm2 to 3.6 or later" in result.sentence
    assert result.sentence.endswith("Quit iTerm2 and open it again, then run: celestia open.")
    assert ATTACH not in result.sentence
    assert mock_iterm.commands == [ATTACH]


def test_should_print_the_reason_and_no_advice_when_an_old_iterm2_cannot_open():
    # Arrange
    mock_tmux = FakeTmux()
    mock_iterm = FakeIterm(
        "iTerm2 is not installed",
        settings=ItermTmuxSettings(version="3.5.10", open_tmux_windows_in=1, auto_hide_client_session=None),
    )
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == f"Open the Factory view with: {ATTACH} (iTerm2 is not installed)."
    # The app is missing, not the automation refused: the design keeps the attach command and exit 0.
    assert result.failed is False
    assert "Update iTerm2" not in result.sentence
    assert "Quit iTerm2" not in result.sentence


def test_should_print_both_setting_paths_when_the_version_cannot_be_read():
    # Arrange
    mock_tmux = FakeTmux()
    mock_iterm = FakeIterm(
        settings=ItermTmuxSettings(version=None, open_tmux_windows_in=1, auto_hide_client_session=None)
    )
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == f"Opened the Factory view in iTerm2, but {TABS_NOT_SET}"


@pytest.mark.parametrize(
    "error",
    [
        OSError("defaults did not run"),
        FactoryError(ErrorCode.UNKNOWN, "the read failed"),
    ],
    ids=["os-error", "factory-error"],
)
def test_should_still_open_the_view_when_the_settings_read_raises(error):
    # Arrange
    mock_tmux = FakeTmux()
    mock_iterm = FakeIterm(error=error)
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence.startswith("Opened the Factory view in iTerm2, but iTerm2 will not show")
    assert "iTerm2 → Settings → General → tmux" in result.sentence
    assert mock_iterm.commands == [ATTACH]


def test_should_raise_a_programming_error_from_the_settings_read():
    # Arrange
    mock_tmux = FakeTmux()
    mock_iterm = FakeIterm(error=RuntimeError("a bug, not an iTerm2 answer"))
    target = open_view

    # Act
    act = lambda: target(mock_tmux, mock_iterm)

    # Assert
    with pytest.raises(RuntimeError, match="a bug"):
        act()
    assert mock_iterm.commands == []


def test_should_wait_for_the_session_then_open_when_it_comes_up_within_the_wait():
    # Arrange
    mock_tmux = FakeTmux(up_after=3)
    mock_iterm = FakeIterm()
    clock = FakeClock()
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm, monotonic=clock.monotonic, sleep=clock.sleep)

    # Assert
    assert result.sentence.startswith("Opened")
    assert mock_tmux.checks == 4
    assert clock.now == pytest.approx(0.75)


def test_should_print_attach_command_without_iterm2_when_the_session_never_comes_up():
    # Arrange
    mock_tmux = FakeTmux(up_after=10_000)
    mock_iterm = FakeIterm()
    clock = FakeClock()
    target = open_view

    # Act
    result = target(
        mock_tmux,
        mock_iterm,
        wait=timedelta(seconds=10),
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )

    # Assert
    assert result.sentence == (
        f"Open the Factory view with: {ATTACH} (the tmux session factory is not running)."
    )
    assert result.failed is False
    assert mock_iterm.commands == []
    assert mock_tmux.named == 0
    assert clock.now == pytest.approx(10)


def test_should_open_the_view_when_the_tab_title_option_is_refused():
    # Arrange
    mock_tmux = FakeTmux(name_error=FactoryError(ErrorCode.UNKNOWN, "tmux set-option failed"))
    mock_iterm = FakeIterm()
    target = open_view

    # Act
    result = target(mock_tmux, mock_iterm)

    # Assert
    assert result.sentence == "Opened the Factory view in iTerm2 (Factory and Labs tabs)."
    assert mock_tmux.named == 1
    assert mock_iterm.commands == [ATTACH]


def test_should_print_attach_command_and_reason_when_iterm2_cannot_open():
    # Arrange
    mock_iterm = FakeIterm("iTerm2 is not installed")
    target = open_view

    # Act
    result = target(FakeTmux(), mock_iterm)

    # Assert
    assert result.sentence == f"Open the Factory view with: {ATTACH} (iTerm2 is not installed)."
    assert result.failed is False


def test_should_answer_cf613_with_one_sentence_when_the_view_cannot_open():
    # Arrange
    # The script ran and iTerm2 refused it; the cause is short and names no AppleScript.
    refused = FactoryError(ErrorCode.VIEW_FAILED, "iTerm2 refused the command")
    mock_iterm = FakeIterm(open_error=refused)
    target = open_view

    # Act
    result = target(FakeTmux(), mock_iterm)

    # Assert
    assert result.failed is True
    assert result.sentence == f"Open the Factory view with: {ATTACH} (iTerm2 refused the command)."
    assert "\n" not in result.sentence
    assert "tell application" not in result.sentence
    assert "syntax error" not in result.sentence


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
