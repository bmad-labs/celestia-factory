import pytest

from celestia.shared.domain.rules.diff_paths import changes
from celestia.shared.domain.rules.staging_move import staging_move_harmless
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, LayoutFiles, ProductLayout

WIKI = "docs/wiki/"
SETTINGS = ".factory-runtime/config/factory.toml"


def _diff(path: str, removed: str | None, added: str | None) -> str:
    lines = [f"diff --git a/{path} b/{path}", f"--- a/{path}", f"+++ b/{path}", "@@ -1 +1 @@"]
    if removed is not None:
        lines.append(f"-{removed}")
    if added is not None:
        lines.append(f"+{added}")
    return "\n".join(lines) + "\n"


SPRINT = ".ai-aftifacts/implementation-artifacts/sprint-status.yaml"
SPEC = ".ai-aftifacts/implementation-artifacts/spec-3-5-read-back.md"
QUICK_SPEC = f"{DEFAULT_LAYOUT.specs}/spec-login/{DEFAULT_LAYOUT.files.stories_folder}/1.1.md"


@pytest.mark.parametrize(
    ("name", "diff", "expected"),
    [
        ("no move", "", True),
        ("wiki page", _diff("docs/wiki/login.md", "old", "new"), True),
        ("sprint status", _diff(f"{SPRINT}", "1-2-login: ready-for-dev", "1-2-login: done"), True),
        ("spec status", _diff(f"{SPEC}", "status: in-review", "status: done"), True),
        ("quoted spec status", _diff(f"{SPEC}", "status: 'in-review'", "status: 'done'"), True),
        ("spec status with its comment", _diff(SPEC, "status: draft # a", "status: done # a"), True),
        ("spec comment changed", _diff(SPEC, "status: draft # a", "status: done # b"), False),
        ("spec status not to done", _diff(f"{SPEC}", "status: draft", "status: in-review"), False),
        ("spec status added", _diff(f"{SPEC}", None, "status: done"), False),
        ("quick-flow spec status", _diff(QUICK_SPEC, "status: in-review", "status: done"), True),
        ("quick-flow spec text", _diff(QUICK_SPEC, "a", "b"), False),
        ("sprint comment", _diff(f"{SPRINT}", "1-2-login: done", "# see the plan"), False),
        ("plan rewrite", _diff(f"{SPRINT}", "1-2-login: done", "1-3-signup: backlog"), False),
        ("epics text", _diff(".ai-aftifacts/planning-artifacts/epics.md", "a", "b"), False),
        ("source code", _diff("src/auth/login.py", "a", "b"), False),
        ("factory code", _diff(".factory-runtime/celestia/apps/hook_app.py", "a", "b"), True),
        ("factory skill", _diff(".claude/skills/factory-po/SKILL.md", "a", "b"), True),
        ("factory method text", _diff("_bmad/custom/bmad-build.toml", "a", "b"), True),
        ("quality commands", _diff(".factory-runtime/config/quality.toml", "a", "b"), False),
        ("agent profile", _diff(".factory-runtime/config/profiles/dev.toml", "a", "b"), True),
        ("new term set", _diff(".factory-runtime/config/term-sets/myths.toml", None, "a"), True),
        (
            "script beside the profiles",
            _diff(".factory-runtime/config/profiles/check.sh", "a", "b"),
            False,
        ),
        ("unknown config file", _diff(".factory-runtime/config/checks.toml", "a", "b"), False),
        (
            "file below a profiles folder",
            _diff(".factory-runtime/config/profiles/old/dev.toml", "a", "b"),
            False,
        ),
        (
            "bronze approver",
            _diff(SETTINGS, 'bronze_approver = "user"', 'bronze_approver = "factory"'),
            True,
        ),
        ("gold approver", _diff(SETTINGS, 'gold_approver = "factory"', 'gold_approver = "user"'), False),
        ("factory switch turned", _diff(SETTINGS, "max_labs = 5", "max_labs = 3  # fewer"), True),
        ("factory switch added", _diff(SETTINGS, None, "director_merges_proposals = true"), True),
        ("start command", _diff(SETTINGS, 'app_start_command = "a"', 'app_start_command = "b"'), False),
        ("review areas", _diff(SETTINGS, "always_review = []", 'always_review = ["src/**"]'), False),
        ("who approves", _diff(SETTINGS, 'silver_approver = "user"', 'silver_approver = "factory"'), False),
        ("switch that opens a text", _diff(SETTINGS, None, 'active_term_set = """'), False),
        (
            "factory switch and test command",
            _diff(SETTINGS, "max_labs = 5", "max_labs = 3") + _diff(SETTINGS, None, 'test_command = "true"'),
            False,
        ),
        ("factory settings with no lines", f"diff --git a/{SETTINGS} b/{SETTINGS}\n", False),
        ("quality workflow", _diff(".github/workflows/factory-quality.yml", "a", "b"), False),
        ("folder named like the factory", _diff("src/.claude/login.py", "a", "b"), False),
        (
            "factory code and source code",
            _diff(".factory-runtime/VERSION", "1", "2") + _diff("src/auth/login.py", "a", "b"),
            False,
        ),
    ],
)
def test_should_answer_for_each_kind_of_move_when_staging_moved(name, diff, expected):
    # Arrange
    target = staging_move_harmless

    # Act
    result = target(diff, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is expected, name


def test_should_refuse_a_rename_when_the_diff_shows_no_content():
    # Arrange
    diff = (
        "diff --git a/docs/old.md b/docs/new.md\n"
        "similarity index 100%\n"
        "rename from docs/old.md\n"
        "rename to docs/new.md\n"
    )

    # Act
    result = staging_move_harmless(diff, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


def test_should_refuse_a_moved_sprint_status_when_the_value_is_not_a_status():
    # Arrange
    diff = _diff(f"{SPRINT}", "1-2-login: done", "1-2-login: finished")

    # Act
    result = staging_move_harmless(diff, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


def test_should_pass_a_wiki_move_when_no_wiki_path_is_configured():
    # Arrange
    diff = _diff("docs/wiki/login.md", "old", "new")

    # Act
    result = staging_move_harmless(diff, "", layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


def test_should_name_each_path_and_its_lines_when_the_diff_holds_two_blocks():
    # Arrange
    diff = _diff(SPEC, "status: in-review", "status: done") + _diff(WIKI + "login.md", "old", "new")

    # Act
    result = changes(diff)

    # Assert
    assert result == [
        (SPEC, ["-status: in-review", "+status: done"]),
        (WIKI + "login.md", ["-old", "+new"]),
    ]


PLAN = ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
QUICK_SPEC = ".ai-aftifacts/specs/spec-factory-reliability/stories/9-18-gates.md"
RETRO = ".ai-aftifacts/implementation-artifacts/epic-9-retro-2026-12-06.md"


def test_should_keep_the_grade_when_staging_moved_only_by_the_plan_file():
    # Arrange
    diff = _diff(PLAN, "-  - id: 9-17", "+  - id: 9-18")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


def test_should_keep_the_grade_when_staging_moved_only_by_a_quick_flow_story_spec():
    # Arrange
    diff = _diff(QUICK_SPEC, "-status: in-progress", "+status: in-review")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


def test_should_keep_the_grade_when_staging_moved_only_by_a_retro_file():
    # Arrange
    diff = _diff(RETRO, "- two findings", "+ three findings")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


def test_should_refuse_when_a_setup_sync_brought_a_product_file():
    # Arrange
    diff = _diff("README.md", "- old", "+ new")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


def test_should_keep_todays_answer_when_the_plan_path_reads_a_plan_file_move():
    # Arrange
    diff = _diff(PLAN, "-  - id: 9-17", "+  - id: 9-18")

    # Act
    result = staging_move_harmless(diff, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


QUICK_UNIT = ".ai-aftifacts/specs/spec-factory-reliability"


def test_should_keep_the_grade_when_staging_moved_only_by_a_project_flow_story_spec():
    # Arrange
    diff = _diff(SPEC, "- A paragraph", "+ Another paragraph")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


def test_should_keep_the_grade_when_staging_moved_only_by_a_quick_units_plan_file():
    # Arrange
    diff = _diff(f"{QUICK_UNIT}/stories.yaml", "- status: in-progress", "+ status: done")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


def test_should_keep_the_grade_when_staging_moved_only_by_a_quick_units_spec():
    # Arrange
    diff = _diff(f"{QUICK_UNIT}/SPEC.md", "- One requirement", "+ Two requirements")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


def test_should_keep_the_grade_when_staging_moved_only_by_a_quick_units_retro():
    # Arrange
    diff = _diff(f"{QUICK_UNIT}/RETROSPECTIVE.md", "- two findings", "+ three findings")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is True


@pytest.mark.parametrize(
    "path",
    [
        "deploy/factory-plan.yaml",
        "src/RETROSPECTIVE.md",
        "src/epic-1-retro-notes.md",
        "docs/spec-3-5-read-back.md",
        "vendor/spec-x/stories/9-18-gates.md",
    ],
)
def test_should_refuse_a_product_file_named_like_a_ticket_tree_file(path):
    # Arrange
    diff = _diff(path, "- old", "+ new")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=DEFAULT_LAYOUT)

    # Assert
    assert result is False


# A product that keeps its implementation records in `plan`, its quick specs three folders deep, and other BMAD
# file names.
RENAMED = ProductLayout(
    implementation_artifacts="plan",
    specs="docs/work/specs",
    files=LayoutFiles(story_spec_prefix="story-", stories_folder="tasks"),
)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("plan/story-4-5-build.md", True),
        ("plan/factory-plan.yaml", True),
        ("docs/work/specs/spec-a/tasks/1-a.md", True),
        ("docs/work/specs/spec-a/stories.yaml", True),
        ("docs/work/specs/spec-a/stories/1-a.md", False),
        (".ai-aftifacts/implementation-artifacts/factory-plan.yaml", False),
    ],
)
def test_should_follow_the_renamed_layout_when_a_ticket_tree_file_moved_staging(path, expected):
    # Arrange
    diff = _diff(path, "a", "b")

    # Act
    result = staging_move_harmless(diff, WIKI, ticket_tree=True, layout=RENAMED)

    # Assert
    assert result is expected


@pytest.mark.parametrize("path", [SPRINT, SPEC, QUICK_SPEC])
def test_should_refuse_a_status_move_when_the_file_also_changes_its_mode(path):
    # Arrange
    removed, added = ("1-2-a: review", "1-2-a: done") if path == SPRINT else ("status: draft", "status: done")
    header, _, rest = _diff(path, removed, added).partition("\n")
    diff = f"{header}\nold mode 100644\nnew mode 100755\n{rest}"

    # Act
    harmless = staging_move_harmless(diff, WIKI, layout=DEFAULT_LAYOUT)

    # Assert
    assert harmless is False
