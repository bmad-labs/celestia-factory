"""The launcher of the launchd job, run by the real `/bin/sh` against a scratch Factory home (AD-1)."""

import os
import subprocess

import pytest

from celestia.shared.api.impl.macos_launchd_api import LAUNCHER

GOOD, NEW = "a" * 40, "b" * 40


def _home(tmp_path, good=GOOD, starts=None):
    home = tmp_path / "a home"
    (home / "registry").mkdir(parents=True)
    for sha in (GOOD, NEW):
        (home / "runtime" / sha / "celestia" / "apps").mkdir(parents=True)
    if good is not None:
        (home / "registry" / "runtime-good").write_text(f"{good}\n")
    if starts is not None:
        (home / "registry" / "runner-starts").write_text(starts)
    return home


def _start(tmp_path, home, sha=NEW, program=None):
    """What launchd does: the job's words, with a `uv` that prints the command it was given."""
    uv = tmp_path / "uv"
    uv.write_text('#!/bin/sh\nfor word in "$@"; do echo "$word"; done\n')
    os.chmod(uv, 0o755)
    program = program or str(home / "runtime" / sha / "celestia" / "apps" / "runner_app.py")
    command = [*LAUNCHER, str(uv), "run", "--no-project", program, "--home", str(home), "--repo", "acme/shop"]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.splitlines()


def _read(home, name):
    path = home / "registry" / name
    return path.read_text() if path.exists() else None


def test_should_run_the_program_as_given_and_count_the_start_when_the_tree_is_new(tmp_path):
    # Arrange
    home = _home(tmp_path, starts=f"{GOOD} 7\n")

    # Act
    words = _start(tmp_path, home)

    # Assert
    program = str(home / "runtime" / NEW / "celestia" / "apps" / "runner_app.py")
    assert words == ["run", "--no-project", program, "--home", str(home), "--repo", "acme/shop"]
    assert (_read(home, "runner-starts"), _read(home, "runtime-returned")) == (f"{NEW} 1\n", None)


def test_should_run_the_last_good_tree_when_the_new_one_started_three_times(tmp_path):
    # Arrange
    home = _home(tmp_path)

    # Act
    programs = [_start(tmp_path, home)[2] for _ in range(5)]

    # Assert
    assert [program.split("/")[-4][0] for program in programs] == ["b", "b", "b", "a", "a"]
    assert _read(home, "runtime-returned") == f"{NEW}\n"


@pytest.mark.parametrize("good", [None, NEW, "c" * 40])
def test_should_keep_trying_the_tree_when_no_other_good_tree_is_on_disk(tmp_path, good):
    # Arrange
    home = _home(tmp_path, good=good, starts=f"{NEW} 9\n")

    # Act
    words = _start(tmp_path, home)

    # Assert
    assert f"/{NEW}/" in words[2]
    assert _read(home, "runtime-returned") is None


@pytest.mark.parametrize("starts", ["", "\n", f"{NEW} many\n", f"{NEW}\n"])
def test_should_start_the_program_when_the_count_does_not_read(tmp_path, starts):
    # Arrange
    home = _home(tmp_path, starts=starts)

    # Act
    words = _start(tmp_path, home)

    # Assert
    assert f"/{NEW}/" in words[2]
    assert _read(home, "runner-starts") == f"{NEW} 1\n"


def test_should_run_a_checkout_as_given_and_write_nothing(tmp_path):
    # Arrange
    home = _home(tmp_path)
    program = str(tmp_path / "checkout" / "celestia" / "apps" / "runner_app.py")

    # Act
    words = _start(tmp_path, home, program=program)

    # Assert
    assert words[2] == program
    assert _read(home, "runner-starts") is None


def test_should_not_count_the_starts_when_the_tree_is_older_than_the_launcher(tmp_path):
    # Arrange
    home = _home(tmp_path)
    (home / "runtime" / NEW / "celestia" / "apps" / "runner_app.py").write_text("print('an old runner')\n")

    # Act
    programs = [_start(tmp_path, home)[2] for _ in range(5)]

    # Assert
    assert {program.split("/")[-4] for program in programs} == {NEW}
    assert (_read(home, "runner-starts"), _read(home, "runtime-returned")) == (None, None)


def test_should_count_the_starts_when_the_program_knows_the_launcher(tmp_path):
    # Arrange
    home = _home(tmp_path)
    (home / "runtime" / NEW / "celestia" / "apps" / "runner_app.py").write_text('add_argument("--check")\n')

    # Act
    programs = [_start(tmp_path, home)[2] for _ in range(4)]

    # Assert
    assert [program.split("/")[-4][0] for program in programs] == ["b", "b", "b", "a"]
