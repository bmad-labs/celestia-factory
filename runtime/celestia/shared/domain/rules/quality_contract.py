"""AD-18, NFR-5: the Quality Contract as one pure rule.

The contract is `.factory-runtime/config/quality.toml` (Protected; only the User loosens a threshold). One
check passes when its command exits 0 (`zero`) or prints a number that meets its threshold (`min`, `max`,
`no-new`). A weakening — a check removed, a command, rule or threshold loosened, a test file removed or
shrunk — is a risk flag for the PR Grade, never a failure, so a risky PR stays reviewable.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from celestia.shared.domain.entities.config import QualityCheck

CONTRACT_PATH = ".factory-runtime/config/quality.toml"
# The check-run names are the interface with the PR Grade: one run per check, one for the tests, one gate,
# and one carrier that holds every weakening finding. Story 5.6 reads the carrier by name.
CHECK_PREFIX = "factory-quality/"
GATE_CHECK = "factory-quality"
TESTS_CHECK = f"{CHECK_PREFIX}tests"
CONTRACT_CHECK = f"{CHECK_PREFIX}contract"
WEAKENED_CHECK = "quality-weakened"
# The check-run names the CI transport runs with `GITHUB_TOKEN`, which GitHub attributes to
# `github-actions`, not to the Factory App. A run whose name starts with one of these roots is still ours.
CHECK_NAME_ROOTS = (GATE_CHECK, WEAKENED_CHECK)

LOOSENED_QUALITY = "loosened-quality"
WEAKENED_TEST = "weakened-test"
SUCCESS = "success"
FAILURE = "failure"
NEUTRAL = "neutral"

NOT_SET = "not set"
NO_RESULT = "no result"
NO_BASE_RESULT = "no base result"
NO_THRESHOLD = "no threshold"
NO_TEST_COMMAND = "no test command"
TIMED_OUT = "timed out"

# A contract that lists no check, or a check table that is not a table, fails closed: a gate over no check
# would pass, so the fault itself is the failure.
EMPTY_CONTRACT = "contract lists no check"

# `diff-cover` exits 1 below its own `--fail-under` and still prints the true percentage, so its number is
# read despite a non-zero exit. Every other tool must exit 0 or its number is not a measurement.
NON_ZERO_TOOLS = ("diff-cover",)

# A failed command's output can be a 64 KB CI log. The check-run summary keeps the last lines a reader
# needs (CF304 and the DM item carry them), so both ends cap it to one readable answer.
CHECK_TAIL_LINES = 10
CHECK_TAIL_CHARS = 1000

# The contract's check is the entity the config loader already reads; the rule module adds no second model.
CheckSpec = QualityCheck

# The three stack conventions the presets ship. CI's test inventory and the PR Grade name the same files.
TEST_FILE_SUFFIXES = (
    ".test.js",
    ".test.jsx",
    ".test.ts",
    ".test.tsx",
    ".spec.js",
    ".spec.jsx",
    ".spec.ts",
    ".spec.tsx",
)

# A test case by text: a case that keeps its name and loses its assertions is not caught here (AD-21 gives
# that to the Review Lead).
_TEST_CASE = re.compile(r"^\s*(?:def test_|it\(|test\(|func Test)", re.MULTILINE)
# The cheap weakening signals a diff can show: a parametrize case, a Go subtest, a skip marker, and a
# parametrize list that a PR emptied.
_PARAMETRIZED_CASE = re.compile(r"\bpytest\.param\(")
_SUBTEST = re.compile(r"\bt\.Run\(", re.MULTILINE)
_SKIP_MARKER = re.compile(r"pytestmark\s*=|@pytest\.mark\.skip\b|@unittest\.skip\b|\.skip\(|t\.Skip\(")
_EMPTY_PARAMETRIZE = re.compile(r"parametrize\([^\n]*\[\s*\]\s*\)")
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


@dataclass(frozen=True)
class Weakening:
    """One finding that a PR made the contract or the tests weaker."""

    kind: str
    # The check name or the test path: what the finding is about, which a reader groups by.
    subject: str
    detail: str
    # Every weakening is a risk flag (AD-18); the carrier posts it neutral, so no PR becomes unreviewable.
    grade_flag: bool = True

    def line(self) -> str:
        """The one summary line a reader sees: `<kind>: <detail>`."""
        return f"{self.kind}: {self.detail}"


@dataclass(frozen=True)
class CheckVerdict:
    """One check run to post: its name, its conclusion, and the plain reason a reader sees.

    `tail` is the capped output of a failed command, carried as the run summary and read back by the
    PR Grade when it names a red check. It is not part of the verdict's identity, so a rule answer
    compares on name, conclusion and reason.
    """

    name: str
    conclusion: str
    reason: str
    tail: str = field(default="", compare=False, repr=False)


@dataclass(frozen=True)
class TestSignals:
    """The counts a diff can show for one test file; each one is a way a PR can shrink the suite."""

    cases: int
    parametrized: int
    subtests: int
    skips: int
    empty_parametrize: bool


def contract_fault(document: Mapping[str, object]) -> str | None:
    """Why a parsed `quality.toml` is not a contract, or None when it is one.

    A contract that lists no check, or a check table that is not a table, fails closed: the gate would
    otherwise pass over nothing.
    """
    checks = document.get("checks")
    if not isinstance(checks, Mapping) or not checks:
        return EMPTY_CONTRACT
    for name, table in checks.items():
        if not isinstance(table, Mapping):
            return f"check {name} is not a table"
    return None


def contract_of(document: Mapping[str, object]) -> tuple[CheckSpec, ...]:
    """The checks of one parsed `quality.toml`, in file order; a blank command is not set (D28).

    A check table that is not a table is skipped here; `contract_fault` is what fails the head contract for
    it, and the base contract has no gate of its own.
    """
    checks = document.get("checks")
    if not isinstance(checks, Mapping):
        return ()
    return tuple(
        CheckSpec(
            name=name,
            command=_text_or_none(check.get("command")),
            rule=str(check.get("rule", "")),
            threshold=_number_or_none(check.get("threshold")),
        )
        for name, check in checks.items()
        if isinstance(check, Mapping)
    )


def weakenings(base: Sequence[CheckSpec], head: Sequence[CheckSpec]) -> tuple[Weakening, ...]:
    """Every check the head contract removed or loosened, in base order.

    One finding per changed kind, so a check whose command and threshold both moved reports both. A
    tightened threshold raises nothing: a threshold has a direction, a command change does not, so any
    change to a command or a rule counts. A threshold that disappears is a loosening.
    """
    head_by_name = {check.name: check for check in head}
    found = []
    for check in base:
        current = head_by_name.get(check.name)
        if current is None:
            found.append(Weakening(LOOSENED_QUALITY, check.name, f"{check.name} removed"))
            continue
        if current.command != check.command:
            found.append(Weakening(LOOSENED_QUALITY, check.name, f"{check.name} command changed"))
        if current.rule != check.rule:
            found.append(Weakening(LOOSENED_QUALITY, check.name, f"{check.name} rule changed"))
        elif _loosened(check, current):
            found.append(
                Weakening(
                    LOOSENED_QUALITY,
                    check.name,
                    f"{check.name} {_threshold_text(check)} -> {_threshold_text(current)}",
                )
            )
    return tuple(found)


def test_signals(text: str) -> TestSignals:
    """The counts one test file shows by text; a case that keeps its name and loses its assertions is not
    caught here (AD-21 gives that to the Review Lead)."""
    return TestSignals(
        cases=len(_TEST_CASE.findall(text)),
        parametrized=len(_PARAMETRIZED_CASE.findall(text)),
        subtests=len(_SUBTEST.findall(text)),
        skips=len(_SKIP_MARKER.findall(text)),
        empty_parametrize=_EMPTY_PARAMETRIZE.search(text) is not None,
    )


def test_cases(text: str) -> int:
    """The test cases in one file, counted by text."""
    return test_signals(text).cases


def is_test_file(name: str) -> bool:
    """A test file by its name: the three stack conventions the presets ship."""
    return (
        (name.startswith("test_") and name.endswith(".py"))
        or name.endswith(("_test.py", "_test.go"))
        or name.endswith(TEST_FILE_SUFFIXES)
    )


def test_weakenings(base: Mapping[str, str], head: Mapping[str, str]) -> tuple[Weakening, ...]:
    """Every test file the head removed or shrank, in base path order.

    One finding per signal that got worse: fewer cases, fewer parametrize cases, fewer subtests, a new skip
    marker, or a parametrize list a PR emptied.
    """
    found = []
    for path, base_text in base.items():
        if path not in head:
            found.append(Weakening(WEAKENED_TEST, path, f"{path} removed"))
            continue
        found.extend(_test_signal_weakenings(path, test_signals(base_text), test_signals(head[path])))
    return tuple(found)


def _test_signal_weakenings(path: str, before: TestSignals, after: TestSignals) -> list[Weakening]:
    """The signals that got worse between two readings of one test file."""
    found = []
    if after.cases < before.cases:
        found.append(Weakening(WEAKENED_TEST, path, f"{path} {before.cases} -> {after.cases} cases"))
    if after.parametrized < before.parametrized:
        found.append(
            Weakening(
                WEAKENED_TEST,
                path,
                f"{path} {before.parametrized} -> {after.parametrized} parametrized cases",
            )
        )
    if after.subtests < before.subtests:
        found.append(Weakening(WEAKENED_TEST, path, f"{path} {before.subtests} -> {after.subtests} subtests"))
    if after.skips > before.skips:
        found.append(Weakening(WEAKENED_TEST, path, f"{path} new skip marker"))
    if after.empty_parametrize and not before.empty_parametrize:
        found.append(Weakening(WEAKENED_TEST, path, f"{path} parametrize list emptied"))
    return found


def last_number(text: str) -> float | None:
    """The last number the command printed: the value a `min`, `max` or `no-new` check compares."""
    numbers = _NUMBER.findall(text)
    return float(numbers[-1]) if numbers else None


def verdict(
    check: CheckSpec,
    output: str,
    exit_code: int,
    base_output: str | None = None,
    error_output: str = "",
) -> CheckVerdict:
    """The check run of one command run; a missing number, threshold or base value fails it.

    A measured check fails on a non-zero exit unless its tool prints the true number anyway (NON_ZERO_TOOLS):
    a command that failed did not measure anything, whatever it printed. The measured number is read from
    stdout only; a `zero` check's reason prefers stderr, where a linter such as `go vet` writes it, while
    the carried tail holds stdout and then stderr so no error line is lost.
    """
    name = f"{CHECK_PREFIX}{check.name}"
    if check.command is None:
        return CheckVerdict(name, FAILURE, NOT_SET)
    tail = _paired(output, error_output)
    if check.rule == "zero":
        # A tool's exit code is the whole answer, so the reason is the line it printed last.
        shown = error_output or output
        return (
            CheckVerdict(name, SUCCESS, "exit 0")
            if exit_code == 0
            else _failed(name, _last_line(shown), tail)
        )
    measured = last_number(output)
    if measured is None:
        return _failed(name, f"exit {exit_code}" if exit_code != 0 else NO_RESULT, tail)
    if exit_code != 0 and not tolerates_non_zero(check.command):
        return _failed(name, f"exit {exit_code}", tail)
    if check.rule == "no-new":
        base = last_number(base_output or "")
        if base is None:
            return _failed(name, NO_BASE_RESULT, tail)
        passed = measured <= base
        comparison = "<=" if passed else ">"
        reason = f"{measured:g} {comparison} base {base:g}"
        return CheckVerdict(name, SUCCESS, reason) if passed else _failed(name, reason, tail)
    if check.threshold is None:
        return _failed(name, NO_THRESHOLD, tail)
    if check.rule in ("min", "max"):
        passed = measured >= check.threshold if check.rule == "min" else measured <= check.threshold
        comparison = (">=" if passed else "<") if check.rule == "min" else ("<=" if passed else ">")
        reason = f"{measured:g} {comparison} {check.threshold:g}"
        return CheckVerdict(name, SUCCESS, reason) if passed else _failed(name, reason, tail)
    return _failed(name, f"unknown rule {check.rule}", tail)


def tolerates_non_zero(command: str | None) -> bool:
    """Whether a measured command prints its true number on a non-zero exit."""
    return command is not None and any(tool in command for tool in NON_ZERO_TOOLS)


def check_run_body(check_verdict: CheckVerdict, sha: str) -> dict[str, object]:
    """One `gh api repos/<r>/check-runs --method POST` body, on the PR head SHA.

    A `pull_request` run's own SHA is the merge commit, so only `head_sha` puts the run on the PR head.
    `title` is the one-line reason; `summary` is the capped output of a failed command, so a red check
    names its cause when the PR Grade reads the run back.
    """
    return {
        "name": check_verdict.name,
        "head_sha": sha,
        "status": "completed",
        "conclusion": check_verdict.conclusion,
        "output": {"title": check_verdict.reason, "summary": check_verdict.tail or check_verdict.reason},
    }


def _text_or_none(value: object) -> str | None:
    """A blank command is not set (D28)."""
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _number_or_none(value: object) -> float | None:
    """A threshold is a number; `bool` is an `int` in Python and never a threshold here."""
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return None


def _loosened(base: CheckSpec, head: CheckSpec) -> bool:
    """`min` moved down, `max` moved up, or a `min`/`max` threshold that disappeared."""
    if base.rule not in ("min", "max") or base.threshold is None:
        return False
    if head.threshold is None:
        return True
    if base.rule == "min":
        return head.threshold < base.threshold
    return head.threshold > base.threshold


def _threshold_text(check: CheckSpec) -> str:
    """A threshold as the finding line shows it, including the one that a PR deleted."""
    return f"{check.threshold:g}" if check.threshold is not None else "no threshold"


def _last_line(output: str) -> str:
    """The last non-blank line the command printed, which names a `zero` check's failure."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return lines[-1] if lines else "exit non-zero"


def capped_tail(output: str) -> str:
    """The last CHECK_TAIL_LINES non-blank lines of an output, cut to CHECK_TAIL_CHARS characters."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return "\n".join(lines[-CHECK_TAIL_LINES:])[-CHECK_TAIL_CHARS:]


def _paired(stdout: str, stderr: str) -> str:
    """Each stream capped on its own, stdout first, so stderr cannot push stdout's error out."""
    return "\n".join(part for part in (capped_tail(stdout), capped_tail(stderr)) if part)


def _failed(name: str, reason: str, tail: str) -> CheckVerdict:
    """A failed verdict with the already-capped output tail the grade reads as its summary."""
    return CheckVerdict(name, FAILURE, reason, tail=tail)
