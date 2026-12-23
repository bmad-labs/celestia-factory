import io
import json
import subprocess
from pathlib import Path

import pytest

from celestia.apps import quality_app

# A `package.json` whose test script passes, so the app sniffs `npm test` without a real test suite.
PACKAGE_JSON = '{"name": "scratch", "version": "1.0.0", "scripts": {"test": "true"}}'
PASSING_CHECKS = {
    "lint": {"command": "true", "rule": "zero"},
    "types": {"command": "true", "rule": "zero"},
    "coverage-changed-lines": {"command": "echo 85", "rule": "min", "threshold": 80},
    "duplication": {"command": "cat duplication.txt", "rule": "no-new"},
    "architecture": {"command": "true", "rule": "zero"},
}
ALL_CHECK_RUNS = {
    "factory-quality-tests",
    "factory-quality-lint",
    "factory-quality-types",
    "factory-quality-coverage-changed-lines",
    "factory-quality-duplication",
    "factory-quality-architecture",
    "factory-quality",
    "quality-weakened",
}


def _quality_toml(checks):
    """A `quality.toml` written as the preset writes it: one `[checks.<name>]` table per check."""
    lines = []
    for name, check in checks.items():
        lines += [
            f"[checks.{name}]",
            f'command = "{check["command"]}"',
            f'rule = "{check["rule"]}"',
        ]
        if "threshold" in check:
            lines.append(f"threshold = {check['threshold']}")
        lines.append("")
    return "\n".join(lines)


def _write_tree(root: Path, checks, extra=None) -> Path:
    """A worktree with the contract, the passing test script and one duplication reading."""
    files = {
        "package.json": PACKAGE_JSON,
        "duplication.txt": "3\n",
        ".factory-runtime/config/quality.toml": _quality_toml(checks),
        **(extra or {}),
    }
    for relative, text in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def _git(tree: Path, *arguments: str) -> str:
    """One git call in a scratch tree, with the identity a CI checkout has."""
    completed = subprocess.run(
        ("git", "-c", "user.name=Factory", "-c", "user.email=factory@example.com", *arguments),
        cwd=tree,
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout


def _commit(tree: Path) -> Path:
    """Commit the tree, so `--sha` can be the worktree HEAD the workflow's checkout gives."""
    _git(tree, "init", "-b", "main")
    _git(tree, "add", "-A")
    _git(tree, "commit", "--no-gpg-sign", "-m", "tree")
    return tree


def _head(tree: Path) -> str:
    return _git(tree, "rev-parse", "HEAD").strip()


def _trees(tmp_path, head_checks=None, base_checks=None, head_extra=None, base_extra=None):
    head = _commit(_write_tree(tmp_path / "head", head_checks or PASSING_CHECKS, head_extra))
    base = _commit(_write_tree(tmp_path / "base", base_checks or PASSING_CHECKS, base_extra))
    return head, base


def _run(worktree: Path, base_worktree: Path, out: Path, sha=None, timeout=None):
    sink = io.StringIO()
    arguments = [
        "--worktree",
        str(worktree),
        "--base-worktree",
        str(base_worktree),
        "--sha",
        sha or _head(worktree),
        "--out",
        str(out),
    ]
    if timeout is not None:
        arguments += ["--timeout", str(timeout)]
    exit_code = quality_app.main(arguments, sink=sink)
    return exit_code, sink.getvalue()


def _bodies(out: Path):
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(out.glob("*.json"))}


def test_should_write_one_body_per_check_run_when_every_check_passes(tmp_path):
    # Arrange
    head, base = _trees(tmp_path)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 0
    assert set(bodies) == ALL_CHECK_RUNS
    assert {body["head_sha"] for body in bodies.values()} == {_head(head)}
    assert {body["conclusion"] for body in bodies.values()} == {"success"}
    assert bodies["factory-quality"]["output"]["title"] == "every check passed"


def test_should_fail_the_gate_when_a_check_has_no_command(tmp_path):
    # Arrange
    head_checks = {**PASSING_CHECKS, "types": {"command": "", "rule": "zero"}}
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-types"]["conclusion"] == "failure"
    assert bodies["factory-quality-types"]["output"]["title"] == "not set"
    assert bodies["factory-quality"]["conclusion"] == "failure"
    assert bodies["factory-quality"]["output"]["title"] == "failed: factory-quality/types"


def test_should_post_the_carrier_neutral_and_leave_the_gate_alone_when_a_threshold_is_loosened(tmp_path):
    # Arrange
    head_checks = {
        **PASSING_CHECKS,
        "coverage-changed-lines": {"command": "echo 85", "rule": "min", "threshold": 60},
    }
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 0
    assert bodies["quality-weakened"]["conclusion"] == "neutral"
    assert bodies["quality-weakened"]["output"]["summary"] == (
        "loosened-quality: coverage-changed-lines 80 -> 60"
    )
    assert bodies["factory-quality"]["conclusion"] == "success"


def test_should_post_the_carrier_neutral_when_the_head_shrinks_a_test_file(tmp_path):
    # Arrange
    head_extra = {"tests/test_a.py": "def test_one():\n    pass\n"}
    base_extra = {"tests/test_a.py": "def test_one():\n    pass\n\ndef test_two():\n    pass\n"}
    head, base = _trees(tmp_path, head_extra=head_extra, base_extra=base_extra)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 0
    assert bodies["quality-weakened"]["conclusion"] == "neutral"
    assert bodies["quality-weakened"]["output"]["summary"] == "weakened-test: tests/test_a.py 2 -> 1 cases"
    assert bodies["factory-quality"]["conclusion"] == "success"


def test_should_fail_the_tests_run_when_no_manifest_names_a_test_command(tmp_path):
    # Arrange
    head = tmp_path / "head"
    base = tmp_path / "base"
    for tree in (head, base):
        (tree / ".factory-runtime" / "config").mkdir(parents=True)
        (tree / ".factory-runtime" / "config" / "quality.toml").write_text(
            _quality_toml(PASSING_CHECKS), encoding="utf-8"
        )
        (tree / "duplication.txt").write_text("3\n", encoding="utf-8")
        _commit(tree)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-tests"]["conclusion"] == "failure"
    assert bodies["factory-quality-tests"]["output"]["title"] == "no test command"
    assert bodies["factory-quality"]["conclusion"] == "failure"


def _trees_without_manifest(tmp_path, factory_toml=None):
    """Head and base with the contract and no root manifest; `factory_toml` is written when given."""
    head = tmp_path / "head"
    base = tmp_path / "base"
    for tree in (head, base):
        (tree / ".factory-runtime" / "config").mkdir(parents=True)
        (tree / ".factory-runtime" / "config" / "quality.toml").write_text(
            _quality_toml(PASSING_CHECKS), encoding="utf-8"
        )
        if factory_toml is not None:
            (tree / ".factory-runtime" / "config" / "factory.toml").write_text(factory_toml, encoding="utf-8")
        (tree / "duplication.txt").write_text("3\n", encoding="utf-8")
        _commit(tree)
    return head, base


def test_should_run_the_configured_test_command_when_factory_toml_sets_it(tmp_path):
    # Arrange
    head, base = _trees_without_manifest(tmp_path, 'test_command = "echo firmware tests passed"\n')
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 0
    assert bodies["factory-quality-tests"]["conclusion"] == "success"
    assert bodies["factory-quality"]["conclusion"] == "success"


def test_should_fail_the_configured_tests_run_when_the_test_command_fails(tmp_path):
    # Arrange
    head, base = _trees_without_manifest(tmp_path, 'test_command = "exit 4"\n')
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-tests"]["conclusion"] == "failure"


def test_should_sniff_the_manifest_when_the_test_command_is_blank(tmp_path):
    # Arrange
    head, base = _trees_without_manifest(tmp_path, 'test_command = "  "\n')
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-tests"]["output"]["title"] == "no test command"


def test_should_run_the_configured_test_command_over_the_manifest_when_both_exist(tmp_path):
    # Arrange
    head, base = _trees_without_manifest(tmp_path, 'test_command = "exit 5"\n')
    for tree in (head, base):
        (tree / "package.json").write_text('{"scripts": {"test": "exit 0"}}', encoding="utf-8")
        _commit(tree)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-tests"]["conclusion"] == "failure"


@pytest.mark.parametrize(
    ("factory_toml", "title"),
    [
        ("test_command = [\n", ".factory-runtime/config/factory.toml is not readable TOML"),
        ("test_command = 5\n", ".factory-runtime/config/factory.toml test_command is not a string"),
    ],
)
def test_should_fail_the_tests_run_when_factory_toml_is_unreadable_or_mistyped(tmp_path, factory_toml, title):
    # Arrange
    head, base = _trees_without_manifest(tmp_path, factory_toml)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-tests"]["output"]["title"] == title


def test_should_name_the_last_output_line_when_a_zero_check_fails(tmp_path):
    # Arrange
    head_checks = {**PASSING_CHECKS, "lint": {"command": "echo boom; exit 3", "rule": "zero"}}
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-lint"]["conclusion"] == "failure"
    assert bodies["factory-quality-lint"]["output"]["title"] == "boom"


def test_should_fail_a_measured_check_when_its_command_exits_non_zero(tmp_path):
    # Arrange
    head_checks = {
        **PASSING_CHECKS,
        "coverage-changed-lines": {"command": "echo 95; exit 1", "rule": "min", "threshold": 80},
    }
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-coverage-changed-lines"]["conclusion"] == "failure"
    assert bodies["factory-quality-coverage-changed-lines"]["output"]["title"] == "exit 1"


def test_should_fail_a_no_new_check_when_the_head_reading_rose_over_the_base(tmp_path):
    # Arrange
    head, base = _trees(
        tmp_path, head_extra={"duplication.txt": "5\n"}, base_extra={"duplication.txt": "3\n"}
    )
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-duplication"]["conclusion"] == "failure"
    assert bodies["factory-quality-duplication"]["output"]["title"] == "5 > base 3"
    assert bodies["factory-quality"]["conclusion"] == "failure"


def test_should_fail_the_contract_run_when_a_check_times_out(tmp_path):
    # Arrange
    head_checks = {**PASSING_CHECKS, "lint": {"command": "sleep 5", "rule": "zero"}}
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out, timeout=1)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-lint"]["conclusion"] == "failure"
    assert bodies["factory-quality-lint"]["output"]["title"] == "timed out"
    assert bodies["factory-quality"]["conclusion"] == "failure"


def test_should_post_a_failing_contract_run_when_the_head_contract_is_missing(tmp_path):
    # Arrange
    head, base = _trees(tmp_path)
    (head / ".factory-runtime" / "config" / "quality.toml").unlink()
    _commit(head)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert set(bodies) == {"factory-quality-contract", "factory-quality"}
    assert bodies["factory-quality-contract"]["conclusion"] == "failure"
    assert (
        ".factory-runtime/config/quality.toml is missing"
        in bodies["factory-quality-contract"]["output"]["title"]
    )
    assert bodies["factory-quality"]["conclusion"] == "failure"


def test_should_post_a_failing_contract_run_when_the_contract_lists_no_check(tmp_path):
    # Arrange
    head, base = _trees(tmp_path, head_extra={".factory-runtime/config/quality.toml": ""})
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-contract"]["output"]["title"] == "contract lists no check"
    assert bodies["factory-quality"]["conclusion"] == "failure"


def test_should_post_a_failing_contract_run_when_a_check_table_is_not_a_table(tmp_path):
    # Arrange
    contract = '[checks]\nlint = "npm run lint"\n'
    head, base = _trees(tmp_path, head_extra={".factory-runtime/config/quality.toml": contract})
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-contract"]["output"]["title"] == "check lint is not a table"
    assert bodies["factory-quality"]["conclusion"] == "failure"


def test_should_post_a_failing_contract_run_when_the_sha_is_not_the_worktree_head(tmp_path):
    # Arrange
    head, base = _trees(tmp_path)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out, sha="a" * 40)

    # Assert
    bodies = _bodies(out)
    assert exit_code == 1
    assert bodies["factory-quality-contract"]["conclusion"] == "failure"
    assert (
        bodies["factory-quality-contract"]["output"]["title"]
        == f"--sha {'a' * 40} is not the worktree HEAD {_head(head)}"
    )
    assert bodies["factory-quality"]["conclusion"] == "failure"


def test_should_read_the_value_from_stdout_when_stderr_holds_a_number(tmp_path):
    # Arrange
    head_checks = {
        **PASSING_CHECKS,
        "coverage-changed-lines": {
            "command": "echo 85 >&2; echo 40",
            "rule": "min",
            "threshold": 30,
        },
    }
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    body = _bodies(out)["factory-quality-coverage-changed-lines"]
    assert (exit_code, body["conclusion"], body["output"]["title"]) == (
        0,
        "success",
        "40 >= 30",
    )


def test_should_fail_when_stdout_holds_no_number_and_stderr_does(tmp_path):
    # Arrange
    head_checks = {
        **PASSING_CHECKS,
        "coverage-changed-lines": {"command": "echo 85 >&2", "rule": "min", "threshold": 30},
    }
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    exit_code, _printed = _run(head, base, out)

    # Assert
    body = _bodies(out)["factory-quality-coverage-changed-lines"]
    assert (exit_code, body["conclusion"], body["output"]["title"]) == (1, "failure", "no result")


def test_should_name_the_stderr_line_when_a_zero_check_fails(tmp_path):
    # Arrange
    head_checks = {
        **PASSING_CHECKS,
        "lint": {"command": "echo ignored; echo 'vet: x.go:1: bad' >&2; exit 1", "rule": "zero"},
    }
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    _exit_code, _printed = _run(head, base, out)

    # Assert
    body = _bodies(out)["factory-quality-lint"]
    assert body["output"]["title"] == "vet: x.go:1: bad"


def test_should_carry_stdout_then_stderr_in_the_summary_when_a_measured_check_fails(tmp_path):
    # Arrange
    head_checks = {
        **PASSING_CHECKS,
        "coverage-changed-lines": {
            "command": "echo 5; echo 99 >&2; exit 1",
            "rule": "min",
            "threshold": 80,
        },
    }
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    _exit_code, _printed = _run(head, base, out)

    # Assert
    body = _bodies(out)["factory-quality-coverage-changed-lines"]
    assert (body["output"]["title"], body["output"]["summary"]) == ("exit 1", "5\n99")


def test_should_carry_stdout_then_stderr_in_the_summary_when_a_zero_check_fails(tmp_path):
    # Arrange
    head_checks = {
        **PASSING_CHECKS,
        "lint": {"command": "echo out-error; echo err-error >&2; exit 1", "rule": "zero"},
    }
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    _exit_code, _printed = _run(head, base, out)

    # Assert
    body = _bodies(out)["factory-quality-lint"]
    assert (body["output"]["title"], body["output"]["summary"]) == ("err-error", "out-error\nerr-error")


def test_should_attach_the_output_tail_when_a_measured_check_fails(tmp_path):
    # Arrange
    head_checks = {
        **PASSING_CHECKS,
        "coverage-changed-lines": {"command": "echo 40", "rule": "min", "threshold": 80},
    }
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    _exit_code, _printed = _run(head, base, out)

    # Assert
    body = _bodies(out)["factory-quality-coverage-changed-lines"]
    assert (body["output"]["title"], body["output"]["summary"]) == ("40 < 80", "40")


def test_should_keep_the_stdout_error_when_ten_stderr_lines_follow_it(tmp_path):
    # Arrange
    command = "echo stdout-error; for n in 1 2 3 4 5 6 7 8 9 10; do echo stderr-$n >&2; done; exit 1"
    head_checks = {
        **PASSING_CHECKS,
        "coverage-changed-lines": {"command": command, "rule": "min", "threshold": 80},
    }
    head, base = _trees(tmp_path, head_checks=head_checks)
    out = tmp_path / "out"

    # Act
    _exit_code, _printed = _run(head, base, out)

    # Assert
    summary = _bodies(out)["factory-quality-coverage-changed-lines"]["output"]["summary"]
    assert summary.splitlines()[0] == "stdout-error"
    assert summary.splitlines()[-1] == "stderr-10"
