import re
from pathlib import Path

from celestia.utils.error_codes import EXIT_CODES, ErrorCode, Status

ERROR_CODES_DOCUMENT = (
    Path(__file__).resolve().parents[3]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "designs/01-project-structure/error-codes.md"
)
_CODE_ROW = re.compile(r"^\| (\w+) \| (CF\d{3}) \| `(\w+)` \| (.+?) \| .+ \|$")
_STATUS_ROW = re.compile(r"^\| `(\w+)` \| .+ \| .+ \| (\d) \|$")


def _document_lines() -> list[str]:
    return ERROR_CODES_DOCUMENT.read_text(encoding="utf-8").splitlines()


def test_should_match_every_row_of_the_design_when_codes_are_listed():
    # Arrange
    documented = {
        (match[3], match[2], match[1], match[4])
        for line in _document_lines()
        if (match := _CODE_ROW.match(line))
    }
    target = ErrorCode

    # Act
    listed = {(code.name, code.code, str(code.status), code.message) for code in target}

    # Assert
    assert listed == documented


def test_should_match_the_design_status_mapping_when_exit_codes_are_listed():
    # Arrange
    documented = {match[1]: int(match[2]) for line in _document_lines() if (match := _STATUS_ROW.match(line))}
    target = EXIT_CODES

    # Act
    listed = {str(status): exit_code for status, exit_code in target.items()}

    # Assert
    assert listed == documented


def test_should_give_exit_code_three_when_code_is_refused():
    # Arrange
    target = ErrorCode.TOOL_CHECK_FAILED

    # Act
    exit_code = target.exit_code

    # Assert
    assert target.status is Status.REFUSED
    assert exit_code == 3
