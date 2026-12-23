"""Story 5.7: the `done` commit's two status lines, and the diff that proves no third change (AD-6, AD-16).

The spec edit keeps the quote and the trailing comment, and touches the frontmatter's line alone. The
sprint edit moves this Story's line, and its Epic's line only when no other Story of that Epic is open.
`done_diff_only` is the gate: a `last_updated:` touch, a second Story's line, a product file, a rename or
a mode change is refused.
"""

import pytest

from celestia.shared.domain.rules.done_commit import (
    done_diff_only,
    spec_status_done,
    sprint_has_story,
    sprint_status_done,
    status_lines_only,
)
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, LayoutFiles, ProductLayout

SPEC = ".ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs.md"
SPRINT = DEFAULT_LAYOUT.sprint_status
STORY = "5-7"


def _diff(path: str, removed: str | None, added: str | None) -> str:
    lines = [f"diff --git a/{path} b/{path}", f"--- a/{path}", f"+++ b/{path}", "@@ -1 +1 @@"]
    if removed is not None:
        lines.append(f"-{removed}")
    if added is not None:
        lines.append(f"+{added}")
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize(
    ("name", "text", "expected"),
    [
        ("quoted", "---\nstatus: 'in-review'\n---\nbody\n", "---\nstatus: 'done'\n---\nbody\n"),
        ("double quoted", '---\nstatus: "in-review"\n---\n', '---\nstatus: "done"\n---\n'),
        ("unquoted", "---\nstatus: in-review\n---\n", "---\nstatus: done\n---\n"),
        (
            "comment kept",
            "---\nstatus: 'in-review'  # the review ended\n---\n",
            "---\nstatus: 'done'  # the review ended\n---\n",
        ),
    ],
)
def test_should_move_the_frontmatter_status_to_done_when_the_line_says_another_value(name, text, expected):
    # Arrange
    given = text

    # Act
    answer = spec_status_done(given)

    # Assert
    assert answer == expected, name


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("already done", "---\nstatus: 'done'\n---\n"),
        ("no status line", "---\ntitle: '5.7'\n---\n"),
        ("no frontmatter", "body\nstatus: in-review\n"),
        ("empty", ""),
    ],
)
def test_should_answer_none_when_the_frontmatter_has_no_status_line_to_move(name, text):
    # Arrange
    given = text

    # Act
    answer = spec_status_done(given)

    # Assert
    assert answer is None, name


def test_should_leave_a_status_line_below_the_frontmatter_when_the_frontmatter_moves():
    # Arrange
    text = "---\nstatus: 'in-review'\n---\nstatus: in-review\n"

    # Act
    answer = spec_status_done(text)

    # Assert
    assert answer == "---\nstatus: 'done'\n---\nstatus: in-review\n"


SPRINT_BASE = (
    "last_updated: 11-05-2026 12:10\n"
    "development_status:\n"
    "  epic-5: in-progress\n"
    "  5-6-pr-grade: done\n"
    "  5-7-gold-prs: in-review  # the DM's story\n"
    "  5-8-silver-prs: backlog\n"
    "  epic-5-retrospective: optional\n"
)


def test_should_move_the_story_line_when_another_story_of_the_epic_is_open():
    # Arrange
    text = SPRINT_BASE

    # Act
    edited, keys = sprint_status_done(text, STORY)

    # Assert
    assert keys == ("5-7-gold-prs",)
    assert "  5-7-gold-prs: done  # the DM's story\n" in edited
    assert "  5-7-gold-prs: done  # the DM's story\n  " in edited
    assert "  epic-5: in-progress\n" in edited
    assert "last_updated: 11-05-2026 12:10\n" in edited


def test_should_move_the_epic_line_when_this_is_its_last_story():
    # Arrange
    text = (
        "development_status:\n"
        "  epic-5: in-progress\n"
        "  5-6-pr-grade: done\n"
        "  5-7-gold-prs: in-review\n"
        "  epic-5-retrospective: optional\n"
    )

    # Act
    edited, keys = sprint_status_done(text, STORY)

    # Assert
    assert keys == ("5-7-gold-prs", "epic-5")
    assert "  epic-5: done\n" in edited
    assert "  epic-5-retrospective: optional\n" in edited


def test_should_leave_the_epic_line_when_one_other_story_of_the_epic_is_unfinished():
    # Arrange
    text = "development_status:\n  epic-5: in-progress\n  5-8-silver-prs: in-progress\n  5-7-x: in-review\n"

    # Act
    edited, keys = sprint_status_done(text, STORY)

    # Assert
    assert keys == ("5-7-x",)
    assert "  epic-5: in-progress\n" in edited


def test_should_answer_none_when_the_quick_flow_has_no_story_line():
    # Arrange
    text = "development_status:\n  epic-5: in-progress\n"

    # Act
    answer = sprint_status_done(text, "add-login.1")

    # Assert
    assert answer is None


def test_should_answer_none_when_every_line_already_says_done():
    # Arrange
    text = "development_status:\n  epic-5: done\n  5-7-x: done\n"

    # Act
    answer = sprint_status_done(text, STORY)

    # Assert
    assert answer is None


def test_should_keep_the_last_line_without_a_newline_when_the_story_line_moves():
    # Arrange
    text = "development_status:\n  epic-5: in-progress\n  5-6-z: in-progress\n  5-7-x: in-review"

    # Act
    edited, keys = sprint_status_done(text, STORY)

    # Assert
    assert (keys, edited.endswith("5-7-x: done")) == (("5-7-x",), True)


@pytest.mark.parametrize(
    ("name", "diff", "keys", "expected"),
    [
        ("spec only", _diff(SPEC, "status: 'in-review'", "status: 'done'"), ("5-7-gold-prs",), True),
        (
            "spec and story line",
            _diff(SPEC, "status: 'in-review'", "status: 'done'")
            + _diff(SPRINT, "  5-7-gold-prs: in-review", "  5-7-gold-prs: done"),
            ("5-7-gold-prs",),
            True,
        ),
        (
            "story and epic line",
            _diff(SPRINT, "  5-7-gold-prs: in-review", "  5-7-gold-prs: done")
            + _diff(SPRINT, "  epic-5: in-progress", "  epic-5: done"),
            ("5-7-gold-prs", "epic-5"),
            True,
        ),
        (
            "last_updated touched",
            _diff(SPEC, "status: 'in-review'", "status: 'done'")
            + _diff(SPRINT, "last_updated: 11-05-2026 12:10", "last_updated: 11-05-2026 12:11"),
            ("5-7-gold-prs",),
            False,
        ),
        (
            "product path",
            _diff(SPEC, "status: 'in-review'", "status: 'done'") + _diff("src/late.py", None, "LATE = True"),
            ("5-7-gold-prs",),
            False,
        ),
        (
            "a second story's line",
            _diff(SPRINT, "  5-8-silver-prs: backlog", "  5-8-silver-prs: done"),
            ("5-7-gold-prs",),
            False,
        ),
        (
            "an unasked epic line",
            _diff(SPRINT, "  epic-5: in-progress", "  epic-5: done"),
            ("5-7-gold-prs",),
            False,
        ),
        ("spec status not done", _diff(SPEC, "status: 'in-review'", "status: 'blocked'"), (), False),
        ("empty diff", "", ("5-7-gold-prs",), False),
    ],
)
def test_should_answer_whether_the_diff_moves_only_the_named_lines(name, diff, keys, expected):
    # Arrange
    given, wanted = diff, keys

    # Act
    answer = done_diff_only(given, SPEC, wanted, SPRINT)

    # Assert
    assert answer is expected, name


def test_should_refuse_a_rename_when_the_diff_shows_no_content():
    # Arrange
    diff = f"diff --git a/{SPEC} b/{SPEC}\nsimilarity index 100%\nrename from {SPEC}\nrename to {SPEC}\n"

    # Act
    answer = done_diff_only(diff, SPEC, (), SPRINT)

    # Assert
    assert answer is False


def test_should_refuse_a_mode_change_when_the_diff_shows_no_content():
    # Arrange
    diff = f"diff --git a/{SPEC} b/{SPEC}\nold mode 100644\nnew mode 100755\n"

    # Act
    answer = done_diff_only(diff, SPEC, (), SPRINT)

    # Assert
    assert answer is False


@pytest.mark.parametrize(
    ("text", "story_id", "expected"),
    [
        ("development_status:\n  5-7-gold: in-review\n", "5-7", True),
        ("development_status:\n  5-7-gold: done\n", "5-7", True),
        ("development_status:\n  epic-5: in-progress\n", "5-7", False),
        ("development_status:\n  5-70-other: done\n", "5-7", False),
    ],
)
def test_should_answer_whether_the_sprint_file_names_the_story(text, story_id, expected):
    # Arrange
    given, story = text, story_id

    # Act
    answer = sprint_has_story(given, story)

    # Assert
    assert answer is expected


def test_should_accept_any_done_key_when_the_diff_is_read_without_a_key_list():
    # Arrange
    diff = _diff(SPEC, "status: 'in-review'", "status: 'done'") + _diff(
        SPRINT, "  5-7-gold-prs: in-review", "  5-7-gold-prs: done"
    )

    # Act
    answer = status_lines_only(diff, SPEC, SPRINT)

    # Assert
    assert answer is True


def test_should_refuse_a_third_path_when_the_diff_is_read_without_a_key_list():
    # Arrange
    diff = _diff(SPEC, "status: 'in-review'", "status: 'done'") + _diff("src/stray.py", None, "STRAY = True")

    # Act
    answer = status_lines_only(diff, SPEC, SPRINT)

    # Assert
    assert answer is False


# A product that keeps its implementation records in `plan`, its quick specs three folders deep, and other BMAD
# file names.
RENAMED = ProductLayout(
    implementation_artifacts="plan",
    specs="docs/work/specs",
    files=LayoutFiles(story_spec_prefix="story-", stories_folder="tasks"),
)


def test_should_accept_the_renamed_sprint_status_when_the_layout_moves_the_records():
    # Arrange
    spec, sprint = "plan/story-5-7-gold-prs.md", RENAMED.sprint_status
    diff = _diff(spec, "status: 'in-review'", "status: 'done'") + _diff(
        sprint, "  5-7-gold-prs: review", "  5-7-gold-prs: done"
    )

    # Act
    answers = (
        done_diff_only(diff, spec, ("5-7-gold-prs",), sprint),
        done_diff_only(diff, spec, ("5-7-gold-prs",), SPRINT),
    )

    # Assert
    assert answers == (True, False)
