import pytest

from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.shared.domain.enums.login_state import LoginState
from celestia.shared.transports.cli.login_command import (
    AUTH_START_FOR_URL,
    auth_before_runner,
    auth_summary,
    login_summary,
    open_browser,
    open_url,
)
from celestia.utils.error_codes import ErrorCode, Status
from celestia.utils.response import Response

URL = "https://claude.com/cai/oauth/authorize?state=example"


def test_should_read_open_browser_false_when_the_setting_says_so(tmp_path):
    # Arrange
    (tmp_path / "factory.toml").write_text("open_browser = false\n", encoding="utf-8")
    target = open_browser

    # Act
    answer = target(tmp_path)

    # Assert
    assert answer is False


@pytest.mark.parametrize("content", [None, "max_labs = 5\n"], ids=["missing-file", "key-unset"])
def test_should_open_a_browser_by_default_when_the_setting_is_absent(tmp_path, content):
    # Arrange
    if content is not None:
        (tmp_path / "factory.toml").write_text(content, encoding="utf-8")
    target = open_browser

    # Act
    answer = target(tmp_path)

    # Assert
    assert answer is True


def test_should_open_the_url_with_the_macos_open_command(tmp_path):
    # Arrange
    run = FakeRun(lambda argv: (0, "", ""))
    target = open_url

    # Act
    result = target(URL, run)

    # Assert
    assert result is True
    assert run.argvs == [["open", URL]]


def test_should_answer_false_and_not_fail_the_command_when_the_browser_cannot_open(tmp_path):
    # Arrange
    run = FakeRun(lambda argv: OSError("no browser"))
    target = open_url

    # Act
    result = target(URL, run)

    # Assert
    assert result is False
    assert run.argvs == [["open", URL]]


def test_should_answer_false_when_open_exits_nonzero(tmp_path):
    # Arrange
    run = FakeRun(lambda argv: (1, "", "open failed"))
    target = open_url

    # Act
    result = target(URL, run)

    # Assert
    assert result is False
    assert run.argvs == [["open", URL]]


def test_should_name_the_method_when_claude_code_is_logged_in():
    # Arrange
    response = Response.ok(ErrorCode.OK.message, {"state": "verified", "method": "oauth"})
    target = auth_summary

    # Act
    summary = target(response)

    # Assert
    assert summary == "Claude Code is logged in (oauth)."


def test_should_name_the_pending_url_when_a_login_waits():
    # Arrange
    response = Response.ok("A login waits.", {"state": "pending", "url": URL, "method": "none"})
    target = auth_summary

    # Act
    summary = target(response)

    # Assert
    assert summary == f"Claude Code is not logged in. A login waits: {URL}"


def test_should_say_logged_in_when_the_cli_read_is_signed_in():
    # Arrange
    target = auth_before_runner

    # Act
    summary = target(LoginState.VERIFIED)

    # Assert
    assert summary == "Claude Code is logged in."


def test_should_name_celestia_start_with_no_url_or_code_when_the_cli_read_is_signed_out():
    # Arrange
    target = auth_before_runner

    # Act
    summary = target(LoginState.NONE)

    # Assert
    assert summary == AUTH_START_FOR_URL
    assert "celestia start" in summary
    assert "http" not in summary
    assert "--code" not in summary


def test_should_keep_the_refusal_message_when_a_login_call_is_refused():
    # Arrange
    response = Response.failure(ErrorCode.LOGIN_REQUIRED, "No login waits; run `celestia login` first")
    target = login_summary

    # Act
    summary = target(response, "code")

    # Assert
    assert summary == "No login waits; run `celestia login` first"
    assert response.status is Status.REFUSED
