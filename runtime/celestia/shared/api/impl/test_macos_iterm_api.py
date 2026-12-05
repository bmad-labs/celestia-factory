import inspect
import plistlib
import subprocess
from pathlib import Path

import pytest

from celestia.shared.api.impl.macos_iterm_api import MacosItermApi
from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.shared.domain.types.iterm_tmux_settings import ItermTmuxSettings
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ATTACH = "tmux -L celestia -CC attach -d -t factory"
OPEN_SCRIPT = f'tell application "iTerm2" to create window with default profile command "sh -lc \'{ATTACH}\'"'
DEFAULTS_ARGV = ["defaults", "export", "com.googlecode.iterm2", "-"]


def test_should_look_for_the_app_where_macos_installs_it_when_no_app_is_passed():
    # Arrange
    target = MacosItermApi

    # Act
    default = inspect.signature(target).parameters["app"].default

    # Assert
    assert default == Path("/Applications/iTerm.app")


@pytest.fixture
def iterm_app(tmp_path):
    app = tmp_path / "iTerm.app"
    app.mkdir()
    return app


def test_should_run_osascript_on_a_file_and_return_no_script_text(iterm_app, tmp_path):
    # Arrange
    scripts = []

    def answer(argv):
        scripts.append(Path(argv[1]).read_text())
        return (0, "", "")

    mock_run = FakeRun(answer)
    target = MacosItermApi(iterm_app, mock_run, script_folder=tmp_path)

    # Act
    result = target.open_window(ATTACH)

    # Assert
    assert result is None
    assert len(mock_run.argvs) == 1
    assert mock_run.argvs[0][0] == "osascript"
    assert mock_run.argvs[0][1] != "-e"
    # D11: the tell block is a file, so a quote in the attach line cannot change the script.
    assert scripts == [OPEN_SCRIPT]
    assert not Path(mock_run.argvs[0][1]).exists()
    assert mock_run.calls[0][1]["timeout"] == 60


def test_should_remove_the_script_file_when_osascript_refuses(iterm_app, tmp_path):
    # Arrange
    written = []
    mock_run = FakeRun(lambda argv: written.append(Path(argv[1])) or (1, "", "syntax error"))
    target = MacosItermApi(iterm_app, mock_run, script_folder=tmp_path)

    # Act
    act = lambda: target.open_window(ATTACH)

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert written and not written[0].exists()


def test_should_run_the_command_through_a_login_shell_when_the_window_opens(iterm_app, tmp_path):
    # Arrange
    scripts = []
    mock_run = FakeRun(lambda argv: scripts.append(Path(argv[1]).read_text()) or (0, "", ""))
    target = MacosItermApi(iterm_app, mock_run, script_folder=tmp_path)

    # Act
    target.open_window(ATTACH)

    # Assert
    assert 'command "sh -lc ' in scripts[0]
    assert "sh -lc tmux" not in scripts[0]


def test_should_answer_not_installed_without_osascript_when_the_app_is_missing(tmp_path):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = MacosItermApi(tmp_path / "iTerm.app", mock_run, script_folder=tmp_path)

    # Act
    result = target.open_window(ATTACH)

    # Assert
    assert result == "iTerm2 is not installed"
    assert mock_run.calls == []


@pytest.mark.parametrize(
    ("answer", "cause"),
    [
        (
            (1, "", "36:120: execution error: Not authorized to send Apple events to iTerm2. (-1743)\n"),
            "iTerm2 refused the command",
        ),
        ((1, "", ""), "iTerm2 refused the command"),
        (subprocess.TimeoutExpired("osascript", 60), "osascript did not answer within 60 s"),
        (FileNotFoundError("osascript"), "osascript did not run"),
    ],
    ids=["refused", "silent-failure", "timeout", "missing"],
)
def test_should_raise_cf613_with_a_short_cause_when_osascript_fails(iterm_app, tmp_path, answer, cause):
    # Arrange
    target = MacosItermApi(iterm_app, FakeRun(lambda argv: answer), script_folder=tmp_path)

    # Act
    act = lambda: target.open_window(ATTACH)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.VIEW_FAILED
    assert raised.value.message == cause
    assert "tell application" not in cause


def test_should_escape_quotes_and_backslashes_when_the_command_holds_them(iterm_app, tmp_path):
    # Arrange
    scripts = []
    mock_run = FakeRun(lambda argv: scripts.append(Path(argv[1]).read_text()) or (0, "", ""))
    target = MacosItermApi(iterm_app, mock_run, script_folder=tmp_path)

    # Act
    target.open_window('echo "a\\b"')

    # Assert
    assert scripts[0].endswith('command "sh -lc \'echo \\"a\\\\b\\"\'"')


def test_should_answer_true_when_the_iterm2_process_runs_a_window(iterm_app, tmp_path):
    # Arrange
    scripts = []
    mock_run = FakeRun(lambda argv: scripts.append(Path(argv[1]).read_text()) or (0, "true\n", ""))
    target = MacosItermApi(iterm_app, mock_run, script_folder=tmp_path)

    # Act
    result = target.window_open()
    again = target.window_open()

    # Assert
    assert (result, again) == (True, True)
    # The first probe may wait for the System Events grant; later probes use the short bound.
    assert mock_run.calls[0][1]["timeout"] == 60
    assert mock_run.calls[1][1]["timeout"] == 2
    # System Events reads the running process: `tell application "iTerm2"` would launch the app.
    assert 'exists process "iTerm2"' in scripts[0]
    assert 'tell application "iTerm2"' not in scripts[0]


def test_should_write_the_script_under_the_celestia_folder_when_no_folder_is_passed(
    iterm_app, tmp_path, monkeypatch
):
    # Arrange
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    target.open_window(ATTACH)

    # Assert
    # D11 puts the file under `~/.celestia`, the parent of every Factory home, not in the shared `/tmp`.
    assert Path(mock_run.argvs[0][1]).parent == tmp_path / ".celestia"


def test_should_raise_cf613_when_the_script_cannot_be_written(iterm_app, tmp_path):
    # Arrange
    blocked = tmp_path / "blocked"
    blocked.write_text("not a folder")
    target = MacosItermApi(iterm_app, FakeRun(lambda argv: (0, "", "")), script_folder=blocked)

    # Act
    act = lambda: target.open_window(ATTACH)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.VIEW_FAILED
    assert raised.value.message == f"the view script could not be written in {blocked}"


def test_should_answer_false_when_the_iterm2_process_runs_no_window(iterm_app, tmp_path):
    # Arrange
    target = MacosItermApi(iterm_app, FakeRun(lambda argv: (0, "false\n", "")), script_folder=tmp_path)

    # Act
    result = target.window_open()

    # Assert
    assert result is False


def test_should_answer_false_without_osascript_when_the_app_is_missing(tmp_path):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "true\n", ""))
    target = MacosItermApi(tmp_path / "iTerm.app", mock_run, script_folder=tmp_path)

    # Act
    result = target.window_open()

    # Assert
    assert result is False
    assert mock_run.calls == []


def test_should_answer_unknown_when_the_window_probe_fails(iterm_app, tmp_path):
    # Arrange
    target = MacosItermApi(iterm_app, FakeRun(lambda argv: (1, "", "refused")), script_folder=tmp_path)

    # Act
    result = target.window_open()

    # Assert
    # A refused probe is not "no window"; the caller must open rather than answer "already open".
    assert result is None


def test_should_answer_unknown_when_the_window_probe_times_out(iterm_app, tmp_path):
    # Arrange
    timeout = subprocess.TimeoutExpired("osascript", 60)
    target = MacosItermApi(iterm_app, FakeRun(lambda argv: timeout), script_folder=tmp_path)

    # Act
    result = target.window_open()

    # Assert
    assert result is None


def _plutil_argv(app):
    return [
        "plutil",
        "-extract",
        "CFBundleShortVersionString",
        "raw",
        "-o",
        "-",
        str(app / "Contents" / "Info.plist"),
    ]


def _answering(plist_answer, version_answer):
    return FakeRun(lambda argv: plist_answer if argv[0] == "defaults" else version_answer)


def test_should_read_both_tmux_tab_settings_when_iterm2_wrote_them(iterm_app):
    # Arrange
    preferences = plistlib.dumps({"OpenTmuxWindowsIn": 2, "AutoHideTmuxClientSession": True})
    mock_run = _answering((0, preferences.decode(), ""), (0, "3.7.3\n", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    result = target.tmux_settings()

    # Assert
    assert result == ItermTmuxSettings(version="3.7.3", open_tmux_windows_in=2, auto_hide_client_session=True)
    assert mock_run.argvs == [DEFAULTS_ARGV, _plutil_argv(iterm_app)]


def test_should_answer_no_settings_when_the_defaults_domain_does_not_exist(iterm_app):
    # Arrange
    missing = "The domain/default pair of (com.googlecode.iterm2, OpenTmuxWindowsIn) does not exist"
    mock_run = _answering((1, "", missing), (0, "3.7.3\n", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    result = target.tmux_settings()

    # Assert
    assert result == ItermTmuxSettings(
        version="3.7.3", open_tmux_windows_in=None, auto_hide_client_session=None
    )


def test_should_answer_no_settings_when_defaults_prints_no_plist(iterm_app):
    # Arrange
    mock_run = _answering((0, "not a plist", ""), (0, "3.7.3\n", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    result = target.tmux_settings()

    # Assert
    assert result == ItermTmuxSettings(
        version="3.7.3", open_tmux_windows_in=None, auto_hide_client_session=None
    )


@pytest.mark.parametrize(
    ("printed", "fault"),
    [
        ("<plist><dict><key>OpenTmuxWindowsIn", "a cut-off XML body (ExpatError)"),
        (
            '<plist version="1.0"><dict><key>OpenTmuxWindowsIn</key><integer>x</integer></dict></plist>',
            "a bad integer (ValueError)",
        ),
    ],
    ids=["truncated-xml", "bad-integer"],
)
def test_should_answer_no_settings_when_the_export_is_malformed(iterm_app, printed, fault):
    # Arrange
    mock_run = _answering((0, printed, ""), (0, "3.7.3\n", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    result = target.tmux_settings()

    # Assert
    assert result == ItermTmuxSettings(
        version="3.7.3", open_tmux_windows_in=None, auto_hide_client_session=None
    ), fault


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        (2, 2),
        ("2", 2),
        (" 2", 2),
        (2.0, 2),
        ("2.0", 2),
        (1, 1),
        (2.5, None),
        ("2.5", None),
        ("two", None),
        (True, None),
    ],
    ids=[
        "integer-2",
        "string-2",
        "padded-2",
        "float-2",
        "string-float-2",
        "integer-1",
        "fraction",
        "string-fraction",
        "text",
        "boolean",
    ],
)
def test_should_read_the_tmux_window_mode_in_either_spelling(iterm_app, written, expected):
    # Arrange
    preferences = plistlib.dumps({"OpenTmuxWindowsIn": written})
    mock_run = _answering((0, preferences.decode(), ""), (0, "3.7.3\n", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    result = target.tmux_settings()

    # Assert
    assert result.open_tmux_windows_in == expected


def test_should_answer_no_settings_when_defaults_cannot_run(iterm_app):
    # Arrange
    mock_run = _answering(OSError("defaults did not run"), (0, "3.7.3\n", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    result = target.tmux_settings()

    # Assert
    assert result == ItermTmuxSettings(
        version="3.7.3", open_tmux_windows_in=None, auto_hide_client_session=None
    )


def test_should_answer_no_version_when_plutil_cannot_run(iterm_app):
    # Arrange
    preferences = plistlib.dumps({"OpenTmuxWindowsIn": 2, "AutoHideTmuxClientSession": True})
    mock_run = _answering((0, preferences.decode(), ""), OSError("plutil did not run"))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    result = target.tmux_settings()

    # Assert
    assert result == ItermTmuxSettings(version=None, open_tmux_windows_in=2, auto_hide_client_session=True)


def test_should_read_the_version_from_the_app_bundle_when_plutil_answers(iterm_app):
    # Arrange
    preferences = plistlib.dumps({"OpenTmuxWindowsIn": 1})
    mock_run = _answering((0, preferences.decode(), ""), (0, "3.6.10\n", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    result = target.tmux_settings()

    # Assert
    assert result.version == "3.6.10"
    assert mock_run.argvs[-1] == [
        "plutil",
        "-extract",
        "CFBundleShortVersionString",
        "raw",
        "-o",
        "-",
        str(iterm_app / "Contents" / "Info.plist"),
    ]


def test_should_answer_no_version_without_plutil_when_the_app_is_missing(tmp_path):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = MacosItermApi(tmp_path / "iTerm.app", mock_run)

    # Act
    result = target.tmux_settings()

    # Assert
    assert result == ItermTmuxSettings(version=None, open_tmux_windows_in=None, auto_hide_client_session=None)
    assert mock_run.calls == []
