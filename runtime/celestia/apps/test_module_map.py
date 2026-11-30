import re
from pathlib import Path

MODULE_MAP = (
    Path(__file__).resolve().parents[3]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "designs/01-project-structure/README.md"
)
_HEADING = "## Module map"
_ROW = re.compile(r"^\| `(\w+)` \| (\w+) \| ([^|]+?) \| (.+) \|$")


def _module_map_rows() -> list[re.Match[str]]:
    """Every row of the design's module map, as its four cells."""
    rows: list[re.Match[str]] = []
    section = False
    for line in MODULE_MAP.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line == _HEADING
            continue
        if section and (match := _ROW.match(line)):
            rows.append(match)
    return rows


def test_should_list_auth_as_a_runner_and_cli_module_when_the_module_map_is_read():
    # Arrange
    target = _module_map_rows

    # Act
    rows = [match for match in target() if match[1] == "auth"]

    # Assert
    assert len(rows) == 1
    assert rows[0][3] == "runner, CLI"
    assert "auth.status" in rows[0][4]
