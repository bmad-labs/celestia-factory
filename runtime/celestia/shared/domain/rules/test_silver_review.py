"""Story 5.8: the one PR comment a Silver grade posts (FR-33, AC 1).

The body is the User's 30-second read: the grade, one numbered line per flag with its path, the changed
lines at that path quoted from the graded diff, and the two answers the User has.
"""

import pytest

from celestia.shared.domain.rules.risk_flags import RiskFlag
from celestia.shared.domain.rules.silver_review import (
    QUOTE_CHARS,
    QUOTE_LINE_CHARS,
    QUOTE_LINES,
    escalation_context,
    quoted,
    quoted_paths,
    review_comment,
)

ALWAYS = RiskFlag("always-review", "src/auth/login.py")
DEPENDENCY = RiskFlag("unplanned-dependency", "package.json")
FINDING = RiskFlag("breaking-api", "src/api/routes.py")
DIFF = "".join(f"+ line {number}\n" for number in range(1, QUOTE_LINES + 3))


def test_should_name_the_grade_and_the_pr_on_the_first_line_when_the_grade_is_silver():
    # Arrange
    target = review_comment

    # Act
    body = target(52, (ALWAYS,), {})

    # Assert
    assert body.splitlines()[0] == "**Silver** — PR #52 needs your review."


def test_should_name_every_flag_with_its_path_when_three_flags_raised():
    # Arrange
    target = review_comment

    # Act
    body = target(52, (ALWAYS, DEPENDENCY, FINDING), {})

    # Assert
    assert [line for line in body.splitlines() if line[:2] in ("1.", "2.", "3.")] == [
        "1. `always-review` at `src/auth/login.py`",
        "2. `unplanned-dependency` at `package.json`",
        "3. `breaking-api` at `src/api/routes.py`",
    ]


def test_should_name_the_one_flag_and_its_quote_when_a_single_flag_raised():
    # Arrange
    target = review_comment

    # Act
    body = target(52, (ALWAYS,), {ALWAYS.path: "+ LOCKED = True"})

    # Assert
    assert "1. `always-review` at `src/auth/login.py`" in body
    assert "```diff\n+ LOCKED = True\n```" in body


def test_should_keep_the_flag_line_without_a_fence_when_the_flag_names_no_path():
    # Arrange
    target = review_comment

    # Act
    body = target(52, (RiskFlag("holds-no-path", ""),), {"": "+ NO = True"})

    # Assert
    assert body.splitlines()[2] == "1. `holds-no-path`"
    assert "```" not in body


def test_should_leave_the_fence_out_when_the_diff_holds_no_added_or_removed_line():
    # Arrange
    target = review_comment

    # Act
    body = target(52, (ALWAYS,), {ALWAYS.path: ""})

    # Assert
    assert "```" not in body


def test_should_cut_the_quote_at_the_line_limit_when_the_diff_is_longer():
    # Arrange
    target = quoted

    # Act
    text = target(DIFF)

    # Assert
    assert text.splitlines()[-2:] == [f"+ line {QUOTE_LINES}", "…"]
    assert len(text.splitlines()) == QUOTE_LINES + 1


def test_should_cut_one_minified_line_at_the_line_bound_when_it_is_300_kilobytes():
    # Arrange
    target = quoted
    diff = "+" + "x" * 300_000 + "\n"

    # Act
    text = target(diff)

    # Assert
    assert len(text) == QUOTE_LINE_CHARS
    assert text.endswith("…") and "\n" not in text


def test_should_cut_the_joined_quote_at_the_total_bound_when_twelve_lines_are_long():
    # Arrange
    target = quoted
    diff = "".join("+" + "y" * 150 + "\n" for _ in range(QUOTE_LINES))

    # Act
    text = target(diff)

    # Assert
    assert len(text) == QUOTE_CHARS
    assert text.endswith("…")


def test_should_cap_the_pr_comment_when_forty_four_flags_quote_full_diffs():
    # Arrange
    target = review_comment
    flags = tuple(RiskFlag("always-review", f"src/area_{index}.py") for index in range(44))
    quotes = {flag.path: "+" + "z" * QUOTE_CHARS for flag in flags}

    # Act
    body = target(52, flags, quotes)

    # Assert
    assert len(body) == 65_000
    assert body.endswith("…")


def test_should_cut_the_context_at_a_flag_boundary_when_thirteen_flags_overflow():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("always-review", f"src/area_{index}.py") for index in range(13))
    quotes = {flag.path: "+" + "z" * QUOTE_CHARS for flag in flags}
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"

    # Act
    context = target(52, sha, flags, quotes)

    # Assert
    assert len(context) <= 20_000
    assert len(context) > 19_000
    assert context.endswith("… and 1 more")
    assert context.count("```diff") * 2 == context.count("```")
    assert "Read the area's logic" in context


def test_should_keep_the_hunk_header_and_the_added_line_when_the_diff_holds_them():
    # Arrange
    target = quoted
    diff = (
        "diff --git a/src/auth/login.py b/src/auth/login.py\n"
        "--- a/src/auth/login.py\n"
        "+++ b/src/auth/login.py\n"
        "@@ -1,2 +1,2 @@\n"
        "-LOCKED = False\n"
        "+LOCKED = True\n"
    )

    # Act
    text = target(diff)

    # Assert
    assert text == "@@ -1,2 +1,2 @@\n-LOCKED = False\n+LOCKED = True"


def test_should_answer_empty_text_when_the_diff_holds_no_added_or_removed_line():
    # Arrange
    target = quoted
    diff = "diff --git a/README.md b/README.md\n--- a/README.md\n+++ b/README.md\n"

    # Act
    text = target(diff)

    # Assert
    assert text == ""


@pytest.mark.parametrize("flag", [ALWAYS, DEPENDENCY, FINDING])
def test_should_quote_each_flags_path_when_the_grade_names_many_flags(flag):
    # Arrange
    target = review_comment
    quotes = {ALWAYS.path: "+ login", DEPENDENCY.path: '+ {"left-pad": "1"}', FINDING.path: "+ route"}

    # Act
    body = target(52, (ALWAYS, DEPENDENCY, FINDING), quotes)

    # Assert
    assert f"`{flag.path}`" in body
    assert quotes[flag.path] in body


def test_should_quote_each_flags_code_and_recommend_a_next_step_when_a_silver_escalation_opens():
    # Arrange
    target = escalation_context
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    quotes = {
        ALWAYS.path: "+ LOCKED = True",
        DEPENDENCY.path: '+ {"left-pad": "1.3.0"}',
        FINDING.path: "+ route('/refund')",
    }

    # Act
    context = target(52, sha, (ALWAYS, DEPENDENCY, FINDING), quotes)

    # Assert
    assert "3f9a1c2b" in context
    assert "1. `always-review` at `src/auth/login.py`" in context
    assert "+ LOCKED = True" in context
    assert "Read the area's logic" in context
    assert "2. `unplanned-dependency` at `package.json`" in context
    assert "Read this flag's changed lines before you approve." in context
    assert "3. `breaking-api` at `src/api/routes.py`" in context
    assert "Check every caller" in context
    assert "Read every flag; approve only when its risk is acceptable" not in context


def test_should_name_the_migration_check_when_the_flag_is_a_breaking_schema():
    # Arrange
    target = escalation_context
    flag = RiskFlag("breaking-schema", "db/migrations/0001_add.sql")

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", (flag,), {})

    # Assert
    assert "1. `breaking-schema` at `db/migrations/0001_add.sql`" in context
    assert "migration and every caller" in context


def test_should_leave_the_fence_out_when_the_escalation_has_no_code_for_a_flag():
    # Arrange
    target = escalation_context

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", (ALWAYS,), {})

    # Assert
    assert "1. `always-review` at `src/auth/login.py`" in context
    assert "```" not in context


def test_should_tell_the_user_what_they_can_do_when_the_ask_is_written():
    # Arrange
    target = review_comment

    # Act
    body = target(52, (ALWAYS,), {})

    # Assert
    assert body.splitlines()[-1].startswith("**Approve** it and I merge it as it is.")


def test_should_quote_only_the_paths_the_pr_changed_when_a_flag_names_another_path():
    # Arrange
    target = quoted_paths

    # Act
    paths = target((ALWAYS, DEPENDENCY), ("src/auth/login.py",))

    # Assert
    assert paths == ("src/auth/login.py",)


def test_should_name_each_changed_path_once_when_two_flags_share_it():
    # Arrange
    target = quoted_paths
    second = RiskFlag("breaking-api", "src/auth/login.py")

    # Act
    paths = target((ALWAYS, second), ("src/auth/login.py",))

    # Assert
    assert paths == ("src/auth/login.py",)


def test_should_leave_the_fence_out_when_the_flag_path_left_the_diff():
    # Arrange
    target = review_comment
    quotes = {path: "+ login" for path in quoted_paths((ALWAYS,), ("src/auth/login.py",))}
    outside = RiskFlag("always-review", "src/payments/refund.py")

    # Act
    body = target(52, (outside,), quotes)

    # Assert
    assert "1. `always-review` at `src/payments/refund.py`" in body
    assert "```" not in body


def test_should_print_the_package_in_the_flag_line_when_the_flag_has_a_subject():
    # Arrange
    target = review_comment
    flag = RiskFlag("unplanned-dependency", "pyproject.toml", "ruff 0.17.3")

    # Act
    body = target(52, (flag,), {})

    # Assert
    assert "1. `unplanned-dependency` at `pyproject.toml`: ruff 0.17.3" in body


def test_should_leave_the_flag_line_as_it_was_when_the_flag_has_no_subject():
    # Arrange
    target = review_comment

    # Act
    body = target(52, (DEPENDENCY,), {})

    # Assert
    assert "1. `unplanned-dependency` at `package.json`\n" in body


def test_should_name_the_packages_in_the_recommendation_when_dependencies_are_unplanned():
    # Arrange
    target = escalation_context
    flags = (
        RiskFlag("unplanned-dependency", "pyproject.toml", "ruff 0.17.3"),
        RiskFlag("unplanned-dependency", "pyproject.toml", "mypy 1.19.0"),
    )
    quotes = {"pyproject.toml": '+ ruff = "0.17.3"\n+ mypy = "1.19.0"'}

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", flags, quotes)

    # Assert
    assert "Approve if ruff 0.17.3 is a package you want in this product" in context
    assert "Approve if mypy 1.19.0 is a package you want in this product" in context


def test_should_say_the_licence_is_not_in_the_lock_file_when_the_lock_has_none():
    # Arrange
    target = escalation_context
    flag = RiskFlag("unplanned-dependency", "pyproject.toml", "ruff 0.17.3")

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", (flag,), {})

    # Assert
    assert "(licence: the lock file names no licence)" in context
    assert "otherwise send it back and say which to drop" in context


def test_should_name_the_licence_in_the_recommendation_when_the_flag_has_one():
    # Arrange
    target = escalation_context
    flag = RiskFlag("unplanned-dependency", "package-lock.json", "is-even 1.0.0", "MIT")

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", (flag,), {})

    # Assert
    assert "(licence: MIT)" in context
