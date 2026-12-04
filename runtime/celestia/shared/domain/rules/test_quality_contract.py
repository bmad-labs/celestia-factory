import json

import pytest

from celestia.shared.domain.rules import quality_contract
from celestia.shared.domain.rules.quality_contract import (
    FAILURE,
    GATE_CHECK,
    SUCCESS,
    WEAKENED_CHECK,
    CheckSpec,
    CheckVerdict,
    Weakening,
    check_run_body,
    contract_of,
    last_number,
    verdict,
    weakenings,
)

# A captured `diff-cover coverage.xml` tail. The percentage is the last number the tool prints, and the
# tool exits 1 below its own `--fail-under` while still printing it.
DIFF_COVER_TAIL = """-------------
Diff Coverage
Diff: origin/main...HEAD, staged and unstaged changes
-------------
src/celestia/apps/quality_app.py (50.0%): Missing lines 12-13
-------------
Total:   85.7%
-------------
"""
# A captured `jscpd --reporters json` report, trimmed to the fields the preset reads.
JSCPD_REPORT = """{
  "statistics": {
    "detectionDate": "2026-11-04T10:00:00.000Z",
    "formats": {"typescript": {"lines": 235, "clones": 1, "percentage": 3.4}},
    "total": {"lines": 235, "clones": 1, "duplicatedLines": 8, "percentage": 3.4}
  },
  "duplicates": []
}"""
# What `jq -r '.statistics.total.percentage' report/jscpd-report.json` prints.
JSCPD_JQ_LINE = "3.4"


def _check(name="lint", command="true", rule="zero", threshold=None):
    return CheckSpec(name=name, command=command, rule=rule, threshold=threshold)


def _document(*checks):
    """A parsed `quality.toml` with one `[checks.<name>]` table per check."""
    return {
        "checks": {
            check.name: {
                "command": check.command or "",
                "rule": check.rule,
                **({"threshold": check.threshold} if check.threshold is not None else {}),
            }
            for check in checks
        }
    }


FIVE_CHECKS = (
    _check("lint", "npm run lint", "zero"),
    _check("types", "npm run typecheck", "zero"),
    _check("coverage-changed-lines", "npm run coverage:changed", "min", 80),
    _check("duplication", "npx jscpd src --reporters json; jq -r .", "no-new"),
    _check("architecture", "npx depcruise src", "zero"),
)


def test_should_name_the_four_check_runs_the_pr_grade_reads_when_a_verdict_is_named():
    # Arrange
    checks = (_check("tests", "npm test", "zero"), _check("lint"))

    # Act
    names = tuple(verdict(check, "", 0).name for check in checks) + (GATE_CHECK, WEAKENED_CHECK)

    # Assert
    assert names == ("factory-quality/tests", "factory-quality/lint", "factory-quality", "quality-weakened")


def test_should_read_every_check_in_file_order_when_the_contract_is_parsed():
    # Arrange
    document = _document(*FIVE_CHECKS)

    # Act
    checks = contract_of(document)

    # Assert
    assert checks == FIVE_CHECKS


def test_should_treat_a_blank_command_as_not_set_when_the_contract_is_parsed():
    # Arrange
    document = _document(_check("lint", "", "zero"))

    # Act
    checks = contract_of(document)

    # Assert
    assert checks == (_check("lint", None, "zero"),)


def test_should_read_no_check_when_the_document_carries_no_checks_table():
    # Arrange
    document = {}

    # Act
    checks = contract_of(document)

    # Assert
    assert checks == ()


@pytest.mark.parametrize(
    ("document", "expected"),
    [
        (_document(*FIVE_CHECKS), None),
        ({}, "contract lists no check"),
        ({"checks": []}, "contract lists no check"),
        ({"checks": {"lint": "npm run lint"}}, "check lint is not a table"),
    ],
    ids=["a-contract", "no-checks-key", "checks-is-a-list", "a-table-is-not-a-table"],
)
def test_should_name_the_fault_when_a_document_is_not_a_contract(document, expected):
    # Arrange
    target = quality_contract.contract_fault

    # Act
    fault = target(document)

    # Assert
    assert fault == expected


@pytest.mark.parametrize(
    ("check", "output", "exit_code", "base_output", "expected"),
    [
        (_check(), "", 0, None, CheckVerdict("factory-quality/lint", SUCCESS, "exit 0")),
        (
            _check(),
            "src/a.ts\n  3 problems (3 errors)\n",
            1,
            None,
            CheckVerdict("factory-quality/lint", FAILURE, "3 problems (3 errors)"),
        ),
        (_check("lint", None, "zero"), "", 0, None, CheckVerdict("factory-quality/lint", FAILURE, "not set")),
        (
            _check("coverage-changed-lines", "diff-cover coverage.xml", "min", 80),
            DIFF_COVER_TAIL,
            1,
            None,
            CheckVerdict("factory-quality/coverage-changed-lines", SUCCESS, "85.7 >= 80"),
        ),
        (
            _check("coverage-changed-lines", "diff-cover coverage.xml", "min", 90),
            DIFF_COVER_TAIL,
            0,
            None,
            CheckVerdict("factory-quality/coverage-changed-lines", FAILURE, "85.7 < 90"),
        ),
        (
            _check("coverage-changed-lines", "diff-cover coverage.xml", "min", 80),
            "Diff Coverage\nno lines to cover\n",
            0,
            None,
            CheckVerdict("factory-quality/coverage-changed-lines", FAILURE, "no result"),
        ),
        (
            _check("duplication", "jq -r . report/jscpd-report.json", "max", 5),
            JSCPD_JQ_LINE,
            0,
            None,
            CheckVerdict("factory-quality/duplication", SUCCESS, "3.4 <= 5"),
        ),
        (
            _check("duplication", "jq -r . report/jscpd-report.json", "max", 2),
            JSCPD_JQ_LINE,
            0,
            None,
            CheckVerdict("factory-quality/duplication", FAILURE, "3.4 > 2"),
        ),
        (
            _check("duplication", "npx jscpd src --reporters json", "no-new"),
            JSCPD_JQ_LINE,
            0,
            "2.9",
            CheckVerdict("factory-quality/duplication", FAILURE, "3.4 > base 2.9"),
        ),
        (
            _check("duplication", "npx jscpd src --reporters json", "no-new"),
            JSCPD_JQ_LINE,
            0,
            None,
            CheckVerdict("factory-quality/duplication", FAILURE, "no base result"),
        ),
        (
            _check("duplication", "npx jscpd src --reporters json", "no-new"),
            "",
            0,
            "2.9",
            CheckVerdict("factory-quality/duplication", FAILURE, "no result"),
        ),
        (
            _check("coverage-changed-lines", "diff-cover coverage.xml", "min", None),
            DIFF_COVER_TAIL,
            0,
            None,
            CheckVerdict("factory-quality/coverage-changed-lines", FAILURE, "no threshold"),
        ),
        (
            _check("coverage-changed-lines", "echo 95; exit 1", "min", 80),
            "95\n",
            1,
            None,
            CheckVerdict("factory-quality/coverage-changed-lines", FAILURE, "exit 1"),
        ),
        (
            _check("duplication", "cat duplication.txt", "no-new"),
            "5\n",
            2,
            "3\n",
            CheckVerdict("factory-quality/duplication", FAILURE, "exit 2"),
        ),
        (
            _check("coverage-changed-lines", "diff-cover coverage.xml", "min", 80),
            "no xml here\n",
            2,
            None,
            CheckVerdict("factory-quality/coverage-changed-lines", FAILURE, "exit 2"),
        ),
    ],
    ids=[
        "pass-zero",
        "cli-fails",
        "not-set",
        "pass-min-above-threshold",
        "fail-min-below-threshold",
        "no-number",
        "pass-max-below-threshold",
        "fail-max-above-threshold",
        "no-new-worse-than-base",
        "no-base",
        "no-number-no-new",
        "no-threshold",
        "fail-min-on-non-zero-exit",
        "fail-no-new-on-non-zero-exit",
        "fail-exempt-tool-with-no-number",
    ],
)
def test_should_answer_one_check_run_when_a_command_ran(check, output, exit_code, base_output, expected):
    # Arrange
    target = verdict

    # Act
    result = target(check, output, exit_code, base_output)

    # Assert
    assert result == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (DIFF_COVER_TAIL, 85.7),
        (JSCPD_JQ_LINE, 3.4),
        ("total 12 clones\npercentage 0\n", 0.0),
        ("no numbers here\n", None),
        ("", None),
    ],
    ids=["diff-cover-tail", "jscpd-jq-line", "zero", "no-number", "empty"],
)
def test_should_read_the_last_number_when_the_command_printed_output(text, expected):
    # Arrange
    target = last_number

    # Act
    result = target(text)

    # Assert
    assert result == expected


def test_should_read_the_jscpd_percentage_when_the_report_is_reduced_to_one_number():
    # Arrange
    report = json.loads(JSCPD_REPORT)

    # Act
    line = f"{report['statistics']['total']['percentage']}"

    # Assert
    assert last_number(line) == 3.4


@pytest.mark.parametrize(
    ("base", "head", "expected"),
    [
        (FIVE_CHECKS, FIVE_CHECKS, ()),
        (
            FIVE_CHECKS,
            tuple(
                _check("coverage-changed-lines", "npm run coverage:changed", "min", 60)
                if check.name == "coverage-changed-lines"
                else check
                for check in FIVE_CHECKS
            ),
            (Weakening("loosened-quality", "coverage-changed-lines", "coverage-changed-lines 80 -> 60"),),
        ),
        (
            FIVE_CHECKS,
            tuple(
                _check("coverage-changed-lines", "npm run coverage:changed", "min", 90)
                if check.name == "coverage-changed-lines"
                else check
                for check in FIVE_CHECKS
            ),
            (),
        ),
        (
            FIVE_CHECKS,
            FIVE_CHECKS[:-1],
            (Weakening("loosened-quality", "architecture", "architecture removed"),),
        ),
        (
            FIVE_CHECKS,
            (_check("lint", "npm run lint -- --fix", "zero"), *FIVE_CHECKS[1:]),
            (Weakening("loosened-quality", "lint", "lint command changed"),),
        ),
        (
            FIVE_CHECKS,
            (_check("lint", "npm run lint", "max", 5), *FIVE_CHECKS[1:]),
            (Weakening("loosened-quality", "lint", "lint rule changed"),),
        ),
        (
            (_check("lint", "npm run lint", "max", 5),),
            (_check("lint", "npm run lint", "max", 3),),
            (),
        ),
        (
            (_check("lint", "npm run lint", "max", 5),),
            (_check("lint", "npm run lint", "max", 50),),
            (Weakening("loosened-quality", "lint", "lint 5 -> 50"),),
        ),
        (
            FIVE_CHECKS,
            tuple(
                _check("coverage-changed-lines", "npm run coverage:changed", "min")
                if check.name == "coverage-changed-lines"
                else check
                for check in FIVE_CHECKS
            ),
            (
                Weakening(
                    "loosened-quality", "coverage-changed-lines", "coverage-changed-lines 80 -> no threshold"
                ),
            ),
        ),
        (
            FIVE_CHECKS,
            (_check("lint", "npm run lint -- --fix", "max", 5), *FIVE_CHECKS[1:]),
            (
                Weakening("loosened-quality", "lint", "lint command changed"),
                Weakening("loosened-quality", "lint", "lint rule changed"),
            ),
        ),
        (
            (),
            FIVE_CHECKS,
            (),
        ),
    ],
    ids=[
        "pass",
        "loosened-min",
        "tightened-min",
        "removed-check",
        "changed-command",
        "changed-rule",
        "tightened-max",
        "loosened-max",
        "removed-threshold",
        "every-changed-kind",
        "no-base-contract",
    ],
)
def test_should_name_every_loosened_check_when_the_two_contracts_are_compared(base, head, expected):
    # Arrange
    target = weakenings

    # Act
    result = target(base, head)

    # Assert
    assert result == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("def test_one():\n    pass\n\ndef test_two():\n    pass\n", 2),
        ("describe('a', () => {\n  it('works', () => {});\n  test('also', () => {});\n});\n", 2),
        ("func TestOne(t *testing.T) {}\nfunc TestTwo(t *testing.T) {}\n", 2),
        ("def helper():\n    pass\n", 0),
    ],
    ids=["pytest", "jest", "go", "no-case"],
)
def test_should_count_test_cases_by_text_when_a_file_is_read(text, expected):
    # Arrange
    target = quality_contract.test_cases

    # Act
    result = target(text)

    # Assert
    assert result == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "pytestmark = pytest.mark.skip\n\ndef test_one():\n    pass\n",
            quality_contract.TestSignals(1, 0, 0, 1, False),
        ),
        (
            "@pytest.mark.parametrize(('a',), [pytest.param(1), pytest.param(2)])\ndef test_one(a):\n    pass\n",
            quality_contract.TestSignals(1, 2, 0, 0, False),
        ),
        (
            "@pytest.mark.parametrize(('a',), [])\ndef test_one(a):\n    pass\n",
            quality_contract.TestSignals(1, 0, 0, 0, True),
        ),
        (
            'func TestOne(t *testing.T) {\n\tt.Run("a", func(t *testing.T) {})\n}\n',
            quality_contract.TestSignals(1, 0, 1, 0, False),
        ),
        (
            "@pytest.mark.skipif(True, reason='x')\ndef test_one():\n    pass\n",
            quality_contract.TestSignals(1, 0, 0, 0, False),
        ),
    ],
    ids=["skip-marker", "parametrized-cases", "emptied-parametrize", "go-subtest", "skipif-is-not-a-skip"],
)
def test_should_count_every_weakening_signal_when_a_test_file_is_read(text, expected):
    # Arrange
    target = quality_contract.test_signals

    # Act
    signals = target(text)

    # Assert
    assert signals == expected


@pytest.mark.parametrize(
    ("base", "head", "expected"),
    [
        ({"tests/test_a.py": "def test_one(): pass\n"}, {"tests/test_a.py": "def test_one(): pass\n"}, ()),
        (
            {"tests/test_a.py": "def test_one(): pass\n", "tests/test_b.py": "def test_two(): pass\n"},
            {"tests/test_a.py": "def test_one(): pass\n"},
            (Weakening("weakened-test", "tests/test_b.py", "tests/test_b.py removed"),),
        ),
        (
            {"tests/test_a.py": "def test_one(): pass\ndef test_two(): pass\n"},
            {"tests/test_a.py": "def test_one(): pass\n"},
            (Weakening("weakened-test", "tests/test_a.py", "tests/test_a.py 2 -> 1 cases"),),
        ),
        (
            {"tests/test_a.py": "def test_one(): pass\n"},
            {"tests/test_a.py": "def test_one(): pass\ndef test_two(): pass\n"},
            (),
        ),
        (
            {"tests/test_a.py": "def test_one(): pass\n"},
            {"tests/test_a.py": "pytestmark = pytest.mark.skip\ndef test_one(): pass\n"},
            (Weakening("weakened-test", "tests/test_a.py", "tests/test_a.py new skip marker"),),
        ),
        (
            {
                "tests/test_a.py": (
                    "@pytest.mark.parametrize(('a',), [pytest.param(1), pytest.param(2)])\n"
                    "def test_one(a): pass\n"
                )
            },
            {
                "tests/test_a.py": (
                    "@pytest.mark.parametrize(('a',), [pytest.param(1)])\ndef test_one(a): pass\n"
                )
            },
            (Weakening("weakened-test", "tests/test_a.py", "tests/test_a.py 2 -> 1 parametrized cases"),),
        ),
        (
            {
                "tests/test_a.py": (
                    "@pytest.mark.parametrize(('a',), [pytest.param(1)])\ndef test_one(a): pass\n"
                )
            },
            {"tests/test_a.py": "@pytest.mark.parametrize(('a',), [])\ndef test_one(a): pass\n"},
            (
                Weakening("weakened-test", "tests/test_a.py", "tests/test_a.py 1 -> 0 parametrized cases"),
                Weakening("weakened-test", "tests/test_a.py", "tests/test_a.py parametrize list emptied"),
            ),
        ),
        (
            {"a_test.go": 'func TestA(t *testing.T) {\n\tt.Run("a", func(t *testing.T) {})\n}\n'},
            {"a_test.go": "func TestA(t *testing.T) {\n}\n"},
            (Weakening("weakened-test", "a_test.go", "a_test.go 1 -> 0 subtests"),),
        ),
    ],
    ids=[
        "unchanged",
        "removed-test",
        "fewer-cases",
        "more-cases",
        "new-skip-marker",
        "deleted-parametrize-case",
        "emptied-parametrize",
        "removed-subtest",
    ],
)
def test_should_name_every_weakened_test_when_the_two_inventories_are_compared(base, head, expected):
    # Arrange
    target = quality_contract.test_weakenings

    # Act
    result = target(base, head)

    # Assert
    assert result == expected


def test_should_flag_every_weakening_when_it_is_read_as_a_risk():
    # Arrange
    weakening = Weakening("weakened-test", "tests/test_a.py", "tests/test_a.py removed")

    # Act
    line = weakening.line()

    # Assert
    assert weakening.grade_flag is True
    assert line == "weakened-test: tests/test_a.py removed"


def test_should_post_on_the_head_sha_with_a_completed_status_when_a_body_is_written():
    # Arrange
    check_verdict = CheckVerdict("factory-quality/lint", FAILURE, "not set")

    # Act
    body = check_run_body(check_verdict, "a" * 40)

    # Assert
    assert body == {
        "name": "factory-quality/lint",
        "head_sha": "a" * 40,
        "status": "completed",
        "conclusion": "failure",
        "output": {"title": "not set", "summary": "not set"},
    }


@pytest.mark.parametrize(
    "name",
    [
        "test_payments.py",
        "payments_test.py",
        "payments_test.go",
        "payments.test.ts",
        "payments.spec.jsx",
    ],
)
def test_should_answer_true_when_the_name_is_a_test_file(name):
    # Arrange
    candidate = name

    # Act
    target = quality_contract.is_test_file(candidate)

    # Assert
    assert target is True


@pytest.mark.parametrize("name", ["payments.py", "testimony.py", "contest.go", "payments.ts"])
def test_should_answer_false_when_the_name_is_not_a_test_file(name):
    # Arrange
    candidate = name

    # Act
    target = quality_contract.is_test_file(candidate)

    # Assert
    assert target is False


def test_should_cap_the_summary_at_the_last_ten_lines_when_a_check_fails():
    # Arrange
    output = "".join(f"line {number}\n" for number in range(1, 15))
    target = verdict

    # Act
    result = target(_check(), output, 1)
    body = check_run_body(result, "a" * 40)

    # Assert
    assert body["output"]["title"] == "line 14"
    assert body["output"]["summary"].splitlines() == [f"line {number}" for number in range(5, 15)]
