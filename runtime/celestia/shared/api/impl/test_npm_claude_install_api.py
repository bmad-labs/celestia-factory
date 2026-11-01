import logging
import shutil
import subprocess
from pathlib import Path

import pytest

from celestia.shared.api.impl.npm_claude_install_api import NpmClaudeInstallApi
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PIN = "2.1.308"


class FakeRun:
    """Records each argv; answers a version for `--version` and npm with `code` and `stderr`."""

    def __init__(self, version=f"{PIN} (Claude Code)", code=0, stderr=""):
        self.version = version
        self.code = code
        self.stderr = stderr
        self.argvs: list[list[str]] = []
        self.envs: list[dict | None] = []

    def __call__(self, argv, **kwargs):
        self.argvs.append(list(argv))
        self.envs.append(kwargs.get("env"))
        if "--version" in argv:
            return subprocess.CompletedProcess(argv, 0, f"{self.version}\n", "")
        return subprocess.CompletedProcess(argv, self.code, "", self.stderr)


def _npm_prefix(argv: list[str]) -> Path:
    return Path(argv[argv.index("--prefix") + 1])


def test_should_install_the_pin_under_its_own_folder_and_link_the_real_binary_when_none_is_installed(
    tmp_path,
):
    # Arrange
    tools = tmp_path / "tools"
    tools.mkdir()
    argvs: list[list[str]] = []
    run = _npm_creates(tools, argvs=argvs)

    target = NpmClaudeInstallApi(tools, run)

    # Act
    binary = target.install(PIN)

    # Assert
    assert binary == str(tools / PIN / "claude")
    real = Path(binary)
    assert real.is_file()
    assert not real.is_symlink()
    assert argvs[0] == [
        "npm",
        "install",
        "-g",
        "--prefix",
        str(tools / f".{PIN}.tmp"),
        f"@anthropic-ai/claude-code@{PIN}",
    ]
    assert not (tools / f".{PIN}.tmp").exists()


def test_should_report_installed_only_when_the_folder_holds_a_real_file_that_answers_the_pin(tmp_path):
    # Arrange
    tools = tmp_path / "tools"
    tools.mkdir()
    homebrew = tmp_path / "homebrew" / "claude"
    homebrew.parent.mkdir()
    homebrew.write_text("the user's install\n")
    (tools / PIN).mkdir()
    (tools / PIN / "claude").symlink_to(homebrew)
    target = NpmClaudeInstallApi(tools, FakeRun())

    # Act
    linked = target.installed(PIN)

    # Assert
    assert linked is False


def test_should_report_installed_when_the_real_file_answers_the_pin(tmp_path):
    # Arrange
    tools = tmp_path / "tools"
    (tools / PIN).mkdir(parents=True)
    (tools / PIN / "claude").write_text("binary\n")
    target = NpmClaudeInstallApi(tools, FakeRun())

    # Act
    result = target.installed(PIN)

    # Assert
    assert result is True


def test_should_refuse_with_cf605_and_remove_the_temp_folder_when_npm_fails(tmp_path):
    # Arrange
    tools = tmp_path / "tools"
    tools.mkdir()
    target = NpmClaudeInstallApi(tools, FakeRun(code=1, stderr="E404 not found"))

    # Act
    act = lambda: target.install(PIN)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CLAUDE_VERSION_MISMATCH
    assert "E404 not found" in raised.value.message
    assert not (tools / f".{PIN}.tmp").exists()


def test_should_refuse_with_cf605_when_the_installed_binary_answers_another_version(tmp_path):
    # Arrange
    tools = tmp_path / "tools"
    tools.mkdir()
    target = NpmClaudeInstallApi(tools, _npm_creates(tools, version="2.1.300 (Claude Code)"))

    # Act
    act = lambda: target.install(PIN)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CLAUDE_VERSION_MISMATCH
    assert "does not answer 2.1.308" in raised.value.message
    assert not (tools / PIN).exists()


def test_should_keep_the_old_version_in_place_when_a_new_pin_installs_beside_it(tmp_path):
    # Arrange
    tools = tmp_path / "tools"
    tools.mkdir()
    old = tools / "2.1.300"
    old.mkdir()
    (old / "claude").write_text("old binary\n")
    target = NpmClaudeInstallApi(tools, _npm_creates(tools))

    # Act
    target.install(PIN)

    # Assert
    assert (old / "claude").read_text() == "old binary\n"
    assert (tools / PIN / "claude").is_file()


def test_should_refuse_with_cf605_when_npm_installs_no_binary(tmp_path):
    # Arrange
    tools = tmp_path / "tools"
    tools.mkdir()

    def run(argv, **kwargs):
        if "--version" in argv:
            return subprocess.CompletedProcess(argv, 1, "", "")
        prefix = _npm_prefix(argv)
        (prefix / "bin").mkdir(parents=True, exist_ok=True)
        return subprocess.CompletedProcess(argv, 0, "", "")

    target = NpmClaudeInstallApi(tools, run)

    # Act
    act = lambda: target.install(PIN)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert "optional dependencies" in raised.value.message


def test_should_keep_the_pin_and_the_one_before_it_when_it_prunes(tmp_path):
    # Arrange
    tools = tmp_path / "tools"
    tools.mkdir()
    oldest = tools / "2.1.290"
    oldest.mkdir()
    (oldest / "claude").write_text("oldest binary\n")
    previous = tools / "2.1.300"
    previous.mkdir()
    (previous / "claude").write_text("previous binary\n")
    target = NpmClaudeInstallApi(tools, _npm_creates(tools))
    target.install(PIN)

    # Act
    target.prune(PIN)

    # Assert
    assert not oldest.exists()
    assert (previous / "claude").read_text() == "previous binary\n"
    assert (tools / PIN / "claude").is_file()


def test_should_keep_the_pin_and_log_a_warning_when_an_older_install_will_not_go(
    tmp_path, monkeypatch, caplog
):
    # Arrange
    tools = tmp_path / "tools"
    tools.mkdir()
    oldest = tools / "2.1.290"
    oldest.mkdir()
    (oldest / "claude").write_text("oldest binary\n")
    previous = tools / "2.1.300"
    previous.mkdir()
    (previous / "claude").write_text("previous binary\n")
    target = NpmClaudeInstallApi(tools, _npm_creates(tools))
    target.install(PIN)
    real_rmtree = shutil.rmtree

    def refuse(folder, *arguments, **options):
        if Path(folder) == oldest:
            raise OSError("the folder is busy")
        return real_rmtree(folder, *arguments, **options)

    monkeypatch.setattr(shutil, "rmtree", refuse)

    # Act
    with caplog.at_level(logging.WARNING):
        target.prune(PIN)

    # Assert
    assert oldest.is_dir()
    assert (previous / "claude").read_text() == "previous binary\n"
    assert (tools / PIN / "claude").is_file()
    assert "could not remove the Claude Code install" in caplog.text


def _npm_creates(tools: Path, version: str = f"{PIN} (Claude Code)", argvs: list | None = None):
    """A fake npm that writes the layout the real install produced on 2026-11-01: `bin/claude` links
    `lib/node_modules/@anthropic-ai/claude-code/bin/claude.exe`."""

    def run(argv, **kwargs):
        if argvs is not None:
            argvs.append(list(argv))
        if "--version" in argv:
            return subprocess.CompletedProcess(argv, 0, f"{version}\n", "")
        prefix = _npm_prefix(argv)
        real = prefix / "lib" / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
        real.parent.mkdir(parents=True, exist_ok=True)
        real.write_text("binary\n")
        (prefix / "bin").mkdir(parents=True, exist_ok=True)
        (prefix / "bin" / "claude").symlink_to(real)
        return subprocess.CompletedProcess(argv, 0, "", "")

    return run
