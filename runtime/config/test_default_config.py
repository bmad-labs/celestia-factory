import json
import re
import tomllib
from dataclasses import asdict, fields
from pathlib import Path

import pytest
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG = REPO_ROOT / "runtime" / "config"
PRESETS = REPO_ROOT / "installer" / "presets"
PLANNING = REPO_ROOT / ".ai-aftifacts" / "planning-artifacts"
DESIGNS = PLANNING / "architecture" / "architecture-celestia-factory-2026-10-29" / "designs"
PRD = PLANNING / "prds" / "prd-celestia-factory-2026-10-29" / "prd.md"

# The 6 User keys and the stack settings app_start_command and test_command ship as "" (D28).
EMPTY_KEYS = [
    "budget_usd_per_day",
    "user_priorities_path",
    "user_github_login",
    "github_app_id",
    "github_installation_id",
    "board_project_number",
    "app_start_command",
    "test_command",
]
OPTIONAL_DEFAULTS = {
    "max_labs": 5,
    "active_term_set": "teyvat",
    "always_review": [],
    "board_owner": "",
    "app_env_keys": [],
    "claude_code_version": "2.1.308",
    "factory_wiki_path": "docs/wiki/",
    "main_branch": "main",
    "open_iterm_on_start": True,
    "login_timeout_min": 10,
    "open_browser": True,
    "warn_on_battery": True,
    "director_merges_proposals": True,
    "gold_approver": "factory",
    "silver_approver": "user",
    "bronze_approver": "user",
    "allow_main_merge": False,
    "allow_production_deploy": False,
    "layout": {
        "planning_artifacts": DEFAULT_LAYOUT.planning_artifacts,
        "implementation_artifacts": DEFAULT_LAYOUT.implementation_artifacts,
        "specs": DEFAULT_LAYOUT.specs,
        "holdouts": "",
        "blueprint": {part.name: [] for part in fields(BlueprintGlobs)},
        "files": asdict(DEFAULT_LAYOUT.files),
    },
}
# configuration.md Profile table column → Role skill names.
PROFILE_COLUMNS = {
    "PO, Architect, Operations Director": ["po", "architect", "operations-director"],
    "Review Lead": ["review-lead"],
    "Delivery Manager": ["delivery-manager"],
    "Dev Agent": ["dev"],
    "App Validator": ["validator"],
}
MODEL_IDS = {"Opus 5.6": "claude-opus-5-6", "Sonnet 5.6": "claude-sonnet-5-6"}
# PRD §3.1 table row → Term Set names key.
TERM_ROWS = {
    "Factory": "factory",
    "Operations Director": "operations-director",
    "Review Lead": "review-lead",
    "Delivery Manager": "delivery-manager",
    "PO Agent": "po",
    "Architect Agent": "architect",
    "User": "user",
    "Lab": "lab",
    "Factory Wiki": "factory-wiki",
}
QUALITY_CHECKS = ["lint", "types", "coverage-changed-lines", "duplication", "architecture"]


def _load(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _table_rows(markdown: str, header_start: str) -> list[list[str]]:
    """Cells of the Markdown table whose header row starts with header_start, header row included."""
    lines = markdown.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"| {header_start}"))
    rows = []
    for line in lines[start:]:
        if not line.startswith("|"):
            break
        if not re.fullmatch(r"\|[-| ]+\|", line):
            rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows


def _cell_value(cell: str) -> str | int | float:
    if cell in MODEL_IDS:
        return MODEL_IDS[cell]
    text = cell.strip("`")
    for number in (int, float):
        try:
            return number(text)
        except ValueError:
            pass
    return text


def _expected_profiles() -> dict[str, dict]:
    header, *rows = _table_rows(
        (DESIGNS / "01-project-structure" / "configuration.md").read_text(encoding="utf-8"),
        "Key | Type | PO,",
    )
    profiles: dict[str, dict] = {role: {} for roles in PROFILE_COLUMNS.values() for role in roles}
    for key_cell, _type, *values in rows:
        key = key_cell.strip("`")
        for column, value in zip(header[2:], values, strict=True):
            for role in PROFILE_COLUMNS[column]:
                if value.startswith("absent"):
                    continue
                profiles[role][key] = _cell_value(value)
    return profiles


def _expected_term_sets() -> dict[str, dict]:
    prd = PRD.read_text(encoding="utf-8")
    _header, *rows = _table_rows(prd, "Role / term |")
    term_sets: dict[str, dict] = {"teyvat": {"names": {}}, "enterprise": {"names": {}}}
    for term, teyvat, enterprise in rows:
        term_sets["teyvat"]["names"][TERM_ROWS[term]] = teyvat
        term_sets["enterprise"]["names"][TERM_ROWS[term]] = enterprise
    for name, term_set in term_sets.items():
        match = re.search(rf'^- \*\*{name.capitalize()}:\*\* "(.+)"$', prd, re.MULTILINE)
        term_set["lab_naming_prompt"] = match.group(1)
    return term_sets


DEFAULT_FILES = sorted(CONFIG.rglob("*.toml")) + sorted(PRESETS.glob("*/quality.toml"))


@pytest.mark.parametrize("path", DEFAULT_FILES, ids=lambda path: str(path.relative_to(REPO_ROOT)))
def test_should_parse_as_toml_when_a_default_file_ships(path):
    # Arrange
    target = _load

    # Act
    parsed = target(path)

    # Assert
    assert parsed


def test_should_hold_user_keys_and_app_start_command_empty_and_others_at_their_default_when_factory_toml_ships():
    # Arrange
    path = CONFIG / "factory.toml"

    # Act
    target = _load(path)

    # Assert
    assert {key: target[key] for key in EMPTY_KEYS} == dict.fromkeys(EMPTY_KEYS, "")
    assert {key: value for key, value in target.items() if key not in EMPTY_KEYS} == OPTIONAL_DEFAULTS


@pytest.mark.parametrize("role", [role for roles in PROFILE_COLUMNS.values() for role in roles])
def test_should_match_the_configuration_table_when_a_profile_ships(role):
    # Arrange
    expected = _expected_profiles()[role]

    # Act
    target = _load(CONFIG / "profiles" / f"{role}.toml")

    # Assert
    assert target == expected


def test_should_ship_one_profile_per_role_when_profiles_are_listed():
    # Arrange
    roles = {role for roles in PROFILE_COLUMNS.values() for role in roles}

    # Act
    target = {path.stem for path in (CONFIG / "profiles").glob("*.toml")}

    # Assert
    assert target == roles


TERM_SETS = sorted(path.stem for path in (CONFIG / "term-sets").glob("*.toml"))


@pytest.mark.parametrize("name", TERM_SETS)
def test_should_match_prd_names_and_ask_for_pronouns_when_a_term_set_ships(name):
    # Arrange
    expected = _expected_term_sets()[name]

    # Act
    target = _load(CONFIG / "term-sets" / f"{name}.toml")

    # Assert
    assert target["name"] == name
    assert target["lab_naming_prompt"].startswith(expected["lab_naming_prompt"])
    assert "Return each member's name with its pronouns (for example" in target["lab_naming_prompt"]
    assert {fixed_id: entry["name"] for fixed_id, entry in target["names"].items()} == expected["names"]
    assert all(entry.get("pronouns") for entry in target["names"].values())
    if name == "teyvat":
        assert '`{ name = "<character>", pronouns = "she/her" }`' in target["lab_naming_prompt"]


STACKS = ["node", "python", "go", "other"]


@pytest.mark.parametrize("preset", STACKS)
def test_should_hold_five_checks_that_follow_the_quality_schema_when_a_preset_ships(preset):
    # Arrange
    schema = json.loads((DESIGNS / "06-data-modeling" / "quality.schema.json").read_text(encoding="utf-8"))
    check_schema = schema["properties"]["checks"]["additionalProperties"]
    allowed_keys = set(check_schema["properties"])
    allowed_rules = check_schema["properties"]["rule"]["enum"]

    # Act
    target = _load(PRESETS / preset / "quality.toml")

    # Assert
    assert set(target) == {"checks"}
    assert list(target["checks"]) == QUALITY_CHECKS
    for check in target["checks"].values():
        assert set(check) <= allowed_keys
        assert check["rule"] in allowed_rules
        assert isinstance(check["command"], str)
        assert (check["command"] == "") == (preset == "other")
        if check["rule"] in ("min", "max"):
            assert isinstance(check["threshold"], int | float)


# The exact tail of each measured command: the tool, the flag that makes it print one number, and the file
# that number is read from. A `min`, `max` or `no-new` check reads the last number on stdout (AD-18), so a
# command that ends anywhere else measures nothing.
MEASURED_TAILS = {
    ("node", "coverage-changed-lines"): "npm run coverage:changed",
    ("node", "duplication"): "jq -r '.statistics.total.percentage' report/jscpd-report.json",
    ("python", "coverage-changed-lines"): "uv run diff-cover coverage.xml",
    ("python", "duplication"): (
        "jq -r '.statistics.total.percentage' report/jscpd-report.json 2>/dev/null || echo 0"
    ),
    ("go", "coverage-changed-lines"): "diff-cover coverage.xml",
    ("go", "duplication"): (
        "jq -r '.statistics.total.percentage' report/jscpd-report.json 2>/dev/null || echo 0"
    ),
}


@pytest.mark.parametrize("preset", ["node", "python", "go"])
def test_should_end_every_measured_command_in_its_number_producer_when_a_preset_ships(preset):
    # Arrange
    checks = _load(PRESETS / preset / "quality.toml")["checks"]

    # Act
    measured = {name: check["command"] for name, check in checks.items() if check["rule"] != "zero"}
    tails = {name: re.split(r"&&|;", command)[-1].strip() for name, command in measured.items()}

    # Assert
    assert tails == {name: tail for (stack, name), tail in MEASURED_TAILS.items() if stack == preset}


# A `npx jscpd .` run scans every folder, so tool folders and their duplicates count against the product
# (R15: a clean product read 6.77 %). The preset passes the ignore list instead, so a product needs no file.
# The installer writes the BMAD output folder over `__OUTPUT_FOLDER__`.
JSCPD_IGNORED_FOLDERS = {
    "**/.venv/**",
    "**/venv/**",
    "**/.claude/**",
    "**/.factory-runtime/**",
    "**/_bmad/**",
    "**/__OUTPUT_FOLDER__/**",
    "**/node_modules/**",
    "**/vendor/**",
    "**/__pycache__/**",
    "**/dist/**",
    "**/build/**",
    "report/**",
    "**/.git/**",
}


def _jscpd_ignore_globs(command: str) -> set[str]:
    """The globs after `--ignore` in a preset's jscpd command."""
    scanner = command.split(";")[0]
    value = scanner.split("--ignore", 1)[1].split()[0]
    return set(value.strip('"').split(","))


def test_should_ignore_tool_folders_when_the_python_preset_runs_jscpd():
    # Arrange
    command = _load(PRESETS / "python" / "quality.toml")["checks"]["duplication"]["command"]

    # Act
    globs = _jscpd_ignore_globs(command)

    # Assert
    assert globs == JSCPD_IGNORED_FOLDERS


def test_should_ignore_tool_folders_when_the_go_preset_runs_jscpd():
    # Arrange
    command = _load(PRESETS / "go" / "quality.toml")["checks"]["duplication"]["command"]

    # Act
    globs = _jscpd_ignore_globs(command)

    # Assert
    assert globs == JSCPD_IGNORED_FOLDERS


def test_should_scan_src_only_when_the_node_preset_runs_jscpd():
    # Arrange
    command = _load(PRESETS / "node" / "quality.toml")["checks"]["duplication"]["command"]

    # Act
    scanner = command.split(";")[0]

    # Assert
    assert scanner.split()[:3] == ["npx", "jscpd", "src"]
    assert "--ignore" not in scanner


@pytest.mark.parametrize("preset", ["python", "go"])
def test_should_read_zero_when_the_report_is_missing_when_a_preset_runs_jscpd(preset):
    # Arrange
    command = _load(PRESETS / preset / "quality.toml")["checks"]["duplication"]["command"]

    # Act
    tail = re.split(r";", command)[-1].strip()

    # Assert
    assert tail.endswith("2>/dev/null || echo 0")


@pytest.mark.parametrize("preset", ["python", "go"])
def test_should_ignore_only_the_root_report_folder_when_a_preset_ships(preset):
    # Arrange
    command = _load(PRESETS / preset / "quality.toml")["checks"]["duplication"]["command"]

    # Act
    globs = _jscpd_ignore_globs(command)

    # Assert
    assert "report/**" in globs
    assert [glob for glob in globs if glob.endswith("/report/**")] == []


def test_should_set_app_start_command_for_each_stack_when_stacks_json_ships():
    # Arrange
    path = PRESETS / "stacks.json"

    # Act
    target = json.loads(path.read_text(encoding="utf-8"))

    # Assert
    assert list(target) == STACKS
    assert {stack: preset["app_start_command"] for stack, preset in target.items()} == {
        "node": "npm run dev",
        "python": "uv run main.py",
        "go": "go run .",
        "other": "",
    }


def test_should_set_test_command_for_each_stack_when_stacks_json_ships():
    # Arrange
    path = PRESETS / "stacks.json"

    # Act
    target = json.loads(path.read_text(encoding="utf-8"))

    # Assert
    assert {stack: preset["test_command"] for stack, preset in target.items()} == {
        "node": "npm test",
        "python": "uv run pytest",
        "go": "go test ./...",
        "other": "",
    }
