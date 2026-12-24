# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///
"""AD-18, NFR-5: run the Quality Contract on one PR SHA and write one check-run body per result.

The Protected workflow `factory-quality.yml` runs this app in the PR head worktree, with the merge base as
a second worktree, then posts every body it writes. The app is the only I/O: it runs the test command and
each check command, reads both contracts and both test inventories, and fails closed with a plain reason
when a number, a base value or a test command is missing. A weakening is posted `neutral`, never
`failure`, so a risky PR stays reviewable (Story 5.6 grades it Silver).
"""

import argparse
import json
import os
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
RUNTIME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME))

from celestia.shared.domain.entities.config import QualityCheck
from celestia.shared.domain.rules.quality_contract import (
    CHECK_PREFIX,
    CONTRACT_CHECK,
    CONTRACT_PATH,
    FAILURE,
    GATE_CHECK,
    NEUTRAL,
    NO_TEST_COMMAND,
    SUCCESS,
    TESTS_CHECK,
    TIMED_OUT,
    WEAKENED_CHECK,
    CheckVerdict,
    check_run_body,
    contract_fault,
    contract_of,
    is_test_file,
    test_weakenings,
    verdict,
    weakenings,
)

# A check command is the product's own shell line and may build, so the cap is generous. A command that
# outlives it is a hung tool, not a slow one, and fails as "timed out" rather than holding the job open.
DEFAULT_CHECK_TIMEOUT_SECONDS = 1800

# `factory.toml` `test_command` names the tests run (D28). When it is not set, the manifest that names each
# stack's test command decides, in the stack preset order; `quality.toml` holds five checks and no test row.
FACTORY_SETTINGS_PATH = ".factory-runtime/config/factory.toml"
TEST_COMMANDS = (
    ("package.json", "npm test"),
    ("pyproject.toml", "uv run pytest"),
    ("go.mod", "go test ./..."),
)
# A tree the product did not write, or a test file copied from a dependency, is not part of the inventory.
SKIPPED_DIRECTORIES = frozenset(
    {
        ".git",
        ".factory-runtime",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".venv",
        "__pycache__",
        "build",
        "dist",
        "node_modules",
        "vendor",
        "venv",
    }
)


def main(argv: Sequence[str] | None = None, sink: TextIO | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the Quality Contract and write one check-run body each."
    )
    parser.add_argument("--worktree", type=Path, required=True, help="the PR head worktree")
    parser.add_argument("--base-worktree", type=Path, required=True, help="the merge base worktree")
    parser.add_argument("--sha", required=True, help="the PR head SHA the check runs land on")
    parser.add_argument("--out", type=Path, required=True, help="the folder the JSON bodies go to")
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_CHECK_TIMEOUT_SECONDS,
        help="seconds one check command may run before it fails as timed out",
    )
    args = parser.parse_args(argv)
    return run_contract(
        args.worktree, args.base_worktree, args.sha, args.out, sink or sys.stdout, args.timeout
    )


def run_contract(
    worktree: Path,
    base_worktree: Path,
    sha: str,
    out: Path,
    sink: TextIO,
    timeout: int = DEFAULT_CHECK_TIMEOUT_SECONDS,
) -> int:
    """Write one body per check run, print a summary, and return 1 when the gate failed."""
    document = _read_contract(worktree)
    fault = _contract_fault(document, worktree, sha)
    if fault is not None:
        return _fail(fault, sha, out, sink)
    head_checks = contract_of(document)
    base_checks = contract_of(_read_contract(base_worktree) or {})
    tests = _tests_verdict(worktree, timeout)
    check_verdicts = tuple(_check_verdict(check, worktree, base_worktree, timeout) for check in head_checks)
    findings = (
        *weakenings(base_checks, head_checks),
        *test_weakenings(_test_inventory(base_worktree), _test_inventory(worktree)),
    )
    carrier = CheckVerdict(
        WEAKENED_CHECK,
        NEUTRAL if findings else SUCCESS,
        "\n".join(finding.line() for finding in findings) or "no weakening",
    )
    gate = _gate_verdict((tests, *check_verdicts))
    _write_bodies((tests, *check_verdicts, gate, carrier), sha, out, sink)
    return 1 if gate.conclusion == FAILURE else 0


def _read_contract(worktree: Path) -> dict | None:
    """The parsed contract of one worktree; None when it is missing or is not TOML."""
    try:
        return tomllib.loads((worktree / CONTRACT_PATH).read_text(encoding="utf-8"))
    except OSError, tomllib.TOMLDecodeError:
        return None


def _contract_fault(document: dict | None, worktree: Path, sha: str) -> str | None:
    """Why this run cannot trust the contract, or None when it can.

    A contract that is missing, is not TOML, lists no check or carries a check table that is not a table
    fails closed, because a gate over no check passes. So does a `--sha` that is not the worktree's HEAD: the
    bodies would land on a commit the run never read.
    """
    if document is None:
        return f"{CONTRACT_PATH} is missing or is not TOML in {worktree}"
    fault = contract_fault(document)
    if fault is not None:
        return fault
    head = _head_sha(worktree)
    if head is None:
        return f"no git HEAD in {worktree}"
    if head != sha:
        return f"--sha {sha} is not the worktree HEAD {head}"
    return None


def _fail(fault: str, sha: str, out: Path, sink: TextIO) -> int:
    """One failing check run naming the fault and a failing gate, so the fault lands on the SHA."""
    contract = CheckVerdict(CONTRACT_CHECK, FAILURE, fault)
    gate = CheckVerdict(GATE_CHECK, FAILURE, f"failed: {CONTRACT_CHECK}")
    _write_bodies((contract, gate), sha, out, sink)
    return 1


def _head_sha(worktree: Path) -> str | None:
    """The commit the worktree is at, which `--sha` must equal; None when git cannot name one."""
    completed = subprocess.run(
        ("git", "-C", str(worktree), "rev-parse", "HEAD"),
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.stdout.strip() or None


def _tests_verdict(worktree: Path, timeout: int) -> CheckVerdict:
    """The `factory-quality/tests` run, from the stack's test command or the "no test command" failure."""
    try:
        command = _test_command(worktree)
    except (ValueError, TypeError) as error:
        return CheckVerdict(TESTS_CHECK, FAILURE, str(error))
    if command is None:
        return CheckVerdict(TESTS_CHECK, FAILURE, NO_TEST_COMMAND)
    exit_code, stdout, stderr = _run(command, worktree, timeout)
    if exit_code is None:
        return CheckVerdict(TESTS_CHECK, FAILURE, TIMED_OUT)
    return verdict(
        QualityCheck(name="tests", command=command, rule="zero"), stdout, exit_code, error_output=stderr
    )


def _test_command(worktree: Path) -> str | None:
    """`test_command` from `factory.toml`, else the stack's command sniffed by manifest; else none."""
    configured = _configured_test_command(worktree)
    if configured is not None:
        return configured
    return next((command for manifest, command in TEST_COMMANDS if (worktree / manifest).is_file()), None)


def _configured_test_command(worktree: Path) -> str | None:
    """A blank or absent setting is not set, so the manifest sniff of an older install still runs.

    A file that is present but unreadable, or a value that is not a string, raises: running the sniffed
    command instead would pass a check the product configured otherwise.
    """
    path = worktree / FACTORY_SETTINGS_PATH
    if not path.is_file():
        return None
    try:
        settings = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError, UnicodeDecodeError, tomllib.TOMLDecodeError:
        raise ValueError(f"{FACTORY_SETTINGS_PATH} is not readable TOML") from None
    command = settings.get("test_command", "")
    if not isinstance(command, str):
        raise TypeError(f"{FACTORY_SETTINGS_PATH} test_command is not a string")
    return command.strip() or None


def _check_verdict(check: QualityCheck, worktree: Path, base_worktree: Path, timeout: int) -> CheckVerdict:
    """One check's run in the head worktree, plus the base run a `no-new` check compares against."""
    if check.command is None:
        return verdict(check, "", 0)
    exit_code, stdout, stderr = _run(check.command, worktree, timeout)
    if exit_code is None:
        return CheckVerdict(f"{CHECK_PREFIX}{check.name}", FAILURE, TIMED_OUT)
    if check.rule != "no-new":
        return verdict(check, stdout, exit_code, error_output=stderr)
    # The base run happens in the base worktree, or a `no-new` check would compare head with head.
    base_exit_code, base_stdout, _ = _run(check.command, base_worktree, timeout)
    return verdict(
        check, stdout, exit_code, None if base_exit_code is None else base_stdout, error_output=stderr
    )


def _run(command: str, cwd: Path, timeout: int) -> tuple[int | None, str, str]:
    """Run one contract command in `cwd` and return its exit code, stdout and stderr.

    The command is the product's own shell line, so a shell runs it as the CI step would. The two streams
    stay apart: every number producer prints its measured value on stdout, while `go vet` names its
    failure on stderr. A None exit code means the command did not finish inside `timeout` seconds.
    """
    try:
        completed = subprocess.run(
            command, cwd=cwd, shell=True, capture_output=True, text=True, check=False, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return None, "", ""
    return completed.returncode, completed.stdout, completed.stderr


def _test_inventory(worktree: Path) -> dict[str, str]:
    """Every test file under one worktree, keyed by its posix path, so the two worktrees compare by path."""
    inventory = {}
    for folder, directories, files in os.walk(worktree):
        directories[:] = sorted(name for name in directories if name not in SKIPPED_DIRECTORIES)
        for name in sorted(files):
            path = Path(folder, name)
            if is_test_file(name):
                inventory[path.relative_to(worktree).as_posix()] = path.read_text(
                    encoding="utf-8", errors="replace"
                )
    return inventory


def _gate_verdict(verdicts: Sequence[CheckVerdict]) -> CheckVerdict:
    """`factory-quality`: the one run that gates, so a failed check makes the PR not Gold."""
    failed = [check_verdict.name for check_verdict in verdicts if check_verdict.conclusion == FAILURE]
    reason = f"failed: {', '.join(failed)}" if failed else "every check passed"
    return CheckVerdict(GATE_CHECK, FAILURE if failed else SUCCESS, reason)


def _write_bodies(verdicts: Sequence[CheckVerdict], sha: str, out: Path, sink: TextIO) -> None:
    """Write one JSON body per check run and print one summary block per run."""
    out.mkdir(parents=True, exist_ok=True)
    for check_verdict in verdicts:
        path = out / f"{check_verdict.name.replace('/', '-')}.json"
        path.write_text(json.dumps(check_run_body(check_verdict, sha), indent=2) + "\n", encoding="utf-8")
        print(f"{check_verdict.name}: {check_verdict.conclusion}", file=sink)
        for line in check_verdict.reason.splitlines():
            print(f"  {line}", file=sink)


if __name__ == "__main__":
    sys.exit(main())
