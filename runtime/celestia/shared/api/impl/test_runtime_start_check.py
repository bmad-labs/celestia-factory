import shutil
import subprocess
from pathlib import Path

import pytest

from celestia.shared.api.impl.runtime_start_check import RuntimeStartCheck
from celestia.shared.config.fakes import install_config, set_key
from celestia.utils.factory_error import FactoryError

RUNTIME = Path(__file__).resolve().parents[4]
PROGRAM = "celestia/apps/runner_app.py"


def _tree(tmp_path, text):
    program = tmp_path / PROGRAM
    program.parent.mkdir(parents=True)
    program.write_text(text)
    return tmp_path


def _real_tree(tmp_path):
    """This runtime with a filled `config/`, as a product holds it."""
    tree = tmp_path / "tree"
    shutil.copytree(RUNTIME, tree, ignore=shutil.ignore_patterns("__pycache__", "test_*"))
    shutil.rmtree(tree / "config")
    install_config(tree / "config", "node")
    return tree


def test_should_pass_the_real_runtime_and_leave_no_cache_in_it_when_it_starts(tmp_path):
    # Arrange
    tree = _real_tree(tmp_path)
    target = RuntimeStartCheck(shutil.which("uv"))

    # Act
    target(tree)

    # Assert
    assert list(tree.rglob("__pycache__")) == []


def test_should_refuse_with_the_last_error_line_when_a_module_does_not_load(tmp_path):
    # Arrange
    tree = _real_tree(tmp_path)
    (tree / "celestia" / "apps" / "hook_app.py").write_text("import a_module_that_is_not_there\n")
    target = RuntimeStartCheck(shutil.which("uv"))

    # Act
    act = lambda: target(tree)

    # Assert
    with pytest.raises(FactoryError, match="does not start.*a_module_that_is_not_there"):
        act()


def test_should_refuse_the_tree_when_its_config_is_not_valid(tmp_path):
    # Arrange
    tree = _real_tree(tmp_path)
    set_key(tree / "config", "max_labs", '"five"')
    target = RuntimeStartCheck(shutil.which("uv"))

    # Act
    act = lambda: target(tree)

    # Assert
    with pytest.raises(FactoryError, match="max_labs"):
        act()


def test_should_pass_a_tree_from_before_the_check_when_its_runner_knows_no_flag(tmp_path):
    # Arrange
    calls = []
    target = RuntimeStartCheck("uv", run=lambda *a, **k: calls.append(a))

    # Act
    target(_tree(tmp_path, "print('old')"))

    # Assert
    assert calls == []


def test_should_refuse_when_the_check_hangs(tmp_path):
    # Arrange
    def run(command, **options):
        raise subprocess.TimeoutExpired(command, options["timeout"])

    target = RuntimeStartCheck("uv", run=run)
    tree = _tree(tmp_path, 'add_argument("--check")')

    # Act
    act = lambda: target(tree)

    # Assert
    with pytest.raises(FactoryError, match="timed out"):
        act()
