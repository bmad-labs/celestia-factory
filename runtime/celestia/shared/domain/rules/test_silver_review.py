"""Story 5.8: the one PR comment a Silver grade posts (FR-33, AC 1).

The body is the User's 30-second read: the grade, one numbered line per flag with its path, the changed
lines at that path quoted from the graded diff, and the two answers the User has.
"""

import re

import pytest

from celestia.shared.domain.rules.risk_flags import RiskFlag
from celestia.shared.domain.rules.silver_review import (
    CONTEXT_QUOTE_CHARS,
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
# Issue #138's flags, in the order the record holds them (2026-12-08-01, J7).
ISSUE_138 = (
    "ast-serialize 0.13.1",
    "chardet 7.7.0",
    "click 8.5.1",
    "colorama 0.4.6",
    "coverage 7.18.0",
    "grimp 3.20",
    "iniconfig 2.3.1",
    "jinja2 3.1.6",
    "librt 0.17.0",
    "markdown-it-py 4.3.0",
    "markupsafe 3.0.4",
    "mdurl 0.1.2",
    "mypy-extensions 1.2.0",
    "packaging 26.4",
    "pathspec 1.1.1",
    "pluggy 1.7.0",
    "pygments 2.21.0",
    "rich 15.0.0",
    "todo 0.1.0",
    "typing-extensions 4.16.0",
)
UV_LOCK_QUOTE = "@@ -0,0 +1,662 @@\n" + "".join(f"+line {number}\n" for number in range(1, 12)) + "…"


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
    assert len(body) <= 65_000
    assert body.splitlines()[-1].startswith("**Approve** it and I merge it as it is.")
    assert body.count("```diff") * 2 == body.count("```")
    assert re.search(r"… and \d+ more", body) is not None


def test_should_close_the_fence_and_keep_the_answer_last_when_two_thousand_flags_fill_the_comment():
    # Arrange
    target = review_comment
    flags = tuple(
        RiskFlag("unplanned-dependency", "uv.lock", f"package-{index:04d} 1.0.0") for index in range(2000)
    )
    quotes = {"uv.lock": "+" + "z" * QUOTE_CHARS}

    # Act
    body = target(52, flags, quotes)

    # Assert
    assert len(body) <= 65_000
    assert body.splitlines()[-1].startswith("**Approve** it and I merge it as it is.")
    assert body.count("```diff") == 1
    assert body.count("```") == 2
    marker = re.search(r"… and (\d+) more", body)
    assert marker is not None
    assert body.index("… and") < body.index("```diff")
    kept = len([line for line in body.splitlines() if re.match(r"^\d+\. ", line)])
    assert kept + int(marker.group(1)) == 2000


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


def test_should_keep_the_marker_inside_the_cap_when_the_last_block_just_fits():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("always-review", f"src/area_{index}.py") for index in range(14))
    quotes = {flag.path: "+" + "z" * 1392 for flag in flags}

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", flags, quotes)

    # Assert
    assert len(context) <= 20_000
    assert context.endswith("… and 2 more")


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


def test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("unplanned-dependency", "uv.lock", subject) for subject in ISSUE_138)
    quotes = {"uv.lock": UV_LOCK_QUOTE}
    sha = "71982beecf80" + "0" * 28

    # Act
    context = target(137, sha, flags, quotes)

    # Assert
    assert context.count("```diff") == 1
    assert len([line for line in context.splitlines() if re.match(r"^\d+\. ", line)]) == 20
    assert len(context) < 9260


def test_should_print_each_path_quote_once_when_two_paths_hold_flags():
    # Arrange
    target = review_comment
    flags = (
        RiskFlag("always-review", "src/auth/login.py"),
        RiskFlag("breaking-api", "src/api/routes.py"),
        RiskFlag("always-review", "src/auth/login.py"),
    )
    quotes = {"src/auth/login.py": "+ LOCKED = True", "src/api/routes.py": "+ route('/refund')"}

    # Act
    body = target(52, flags, quotes)

    # Assert
    assert body.count("```diff") == 2
    for quote in quotes.values():
        assert body.count(quote) == 1
    assert [number for number in "123" if f"{number}. `" in body] == ["1", "2", "3"]


def test_should_number_the_next_step_against_the_printed_list_when_a_path_repeats_after_another():
    # Arrange
    target = escalation_context
    flags = (
        RiskFlag("always-review", "pyproject.toml"),
        RiskFlag("always-review", "src/other.py"),
        RiskFlag("breaking-api", "pyproject.toml"),
    )

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", flags, {})

    # Assert
    assert "**1**: Read the area's logic" in context
    assert "**2**: Check every caller" in context
    assert "**3**: Read the area's logic" in context


def test_should_number_every_flag_in_print_order_when_flags_are_grouped_by_path():
    # Arrange
    target = review_comment
    flags = (
        RiskFlag("always-review", "src/auth/login.py"),
        RiskFlag("breaking-api", "src/api/routes.py"),
        RiskFlag("breaking-schema", "src/auth/login.py"),
    )

    # Act
    body = target(52, flags, {})

    # Assert
    numbered = [line.split(".")[0] for line in body.splitlines() if re.match(r"^\d+\. ", line)]
    assert numbered == ["1", "2", "3"]


def test_should_read_the_later_path_when_the_first_quote_is_larger_than_the_context():
    # Arrange
    target = escalation_context
    flags = (
        RiskFlag("always-review", "src/first.py"),
        RiskFlag("always-review", "src/second.py"),
    )
    quotes = {"src/first.py": "+" + "x" * 25_000, "src/second.py": "+ second"}

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", flags, quotes)

    # Assert
    assert len(context) <= 20_000
    assert "1. `always-review` at `src/first.py`" in context
    assert "2. `always-review` at `src/second.py`" in context
    assert context.count("```diff") == 2
    assert context.count("```") == 4


def test_should_read_the_later_path_when_a_middle_group_is_larger_than_the_context():
    # Arrange
    target = escalation_context
    middle = tuple(
        RiskFlag("unplanned-dependency", "uv.lock", f"pkg-{index:04d} 1.0.0") for index in range(100)
    )
    flags = (RiskFlag("always-review", "src/a.py"), *middle, RiskFlag("weakened-test", "tests/test_x.py"))
    quotes = {"src/a.py": "+a", "uv.lock": "+" + "z" * 1400, "tests/test_x.py": "+c"}

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", flags, quotes)

    # Assert
    assert "1. `always-review` at `src/a.py`" in context
    assert "102. `weakened-test` at `tests/test_x.py`" in context
    assert context.endswith("… and 100 more")
    assert len(context) <= 20_000


def test_should_keep_one_fence_when_five_hundred_flags_hold_a_quote_past_the_context_limit():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("always-review", "src/first.py") for _ in range(500)) + (
        RiskFlag("always-review", "src/second.py"),
    )
    quotes = {"src/first.py": "+" + "x" * 25_000, "src/second.py": "+ second"}

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", flags, quotes)

    # Assert
    assert len(context) <= 20_000
    assert context.count("```diff") >= 1
    assert "1. `always-review` at `src/first.py`" in context
    assert re.search(r"… and \d+ more", context) is not None


def test_should_end_a_multi_line_quote_on_a_whole_line_when_it_is_one_character_past_the_limit():
    # Arrange
    target = escalation_context
    # 104 + 109 + 1 characters in 20 lines and 19 newlines: CONTEXT_QUOTE_CHARS + 1 in total, with the
    # last newline at index CONTEXT_QUOTE_CHARS - 1.
    lines = tuple("+line " + "y" * 98 for _ in range(18)) + ("+" + "y" * 108, "x")
    flags = (RiskFlag("always-review", "src/first.py"), RiskFlag("always-review", "src/second.py"))
    quotes = {"src/first.py": "\n".join(lines), "src/second.py": "+ second"}

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", flags, quotes)

    # Assert
    quoted = context.split("```diff\n", 1)[1].split("\n```", 1)[0].splitlines()
    assert quoted[-1] == "…"
    assert all(line in lines for line in quoted[:-1])
    assert len("\n".join(quoted)) <= CONTEXT_QUOTE_CHARS


def test_should_keep_a_quote_at_the_context_limit_and_cut_one_character_longer():
    # Arrange
    target = escalation_context
    flag = RiskFlag("always-review", "src/a.py")
    at_limit = "+" + "x" * (CONTEXT_QUOTE_CHARS - 1)
    over = at_limit + "y"
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"

    # Act
    kept = target(52, sha, (flag,), {"src/a.py": at_limit})
    cut = target(52, sha, (flag,), {"src/a.py": over})

    # Assert
    assert at_limit in kept
    block = cut.split("```diff\n", 1)[1].split("\n```", 1)[0]
    assert len(block) <= CONTEXT_QUOTE_CHARS
    assert block.endswith("…")


def test_should_keep_the_answer_last_when_the_flags_share_a_path():
    # Arrange
    target = review_comment
    flags = tuple(RiskFlag("always-review", "src/auth/login.py") for _ in range(3))

    # Act
    body = target(52, flags, {"src/auth/login.py": "+ LOCKED = True"})

    # Assert
    assert body.splitlines()[-1].startswith("**Approve** it and I merge it as it is.")


def test_should_print_one_recommendation_line_when_flags_share_it():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("always-review", "src/auth/login.py") for _ in range(3))

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", flags, {})

    # Assert
    assert context.count("Read the area's logic") == 1
    assert "**1, 2, 3**: " in context


def test_should_count_the_flags_left_out_when_the_context_cap_cuts_a_group():
    # Arrange
    target = escalation_context
    flags = tuple(
        RiskFlag("unplanned-dependency", "uv.lock", f"package-{index} 1.0.0") for index in range(200)
    )
    quotes = {"uv.lock": "+" + "z" * 1500}

    # Act
    context = target(52, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", flags, quotes)

    # Assert
    kept = len([line for line in context.splitlines() if re.match(r"^\d+\. ", line)])
    marker = re.search(r"… and (\d+) more", context)
    assert marker is not None
    assert kept + int(marker.group(1)) == 200
    assert context.count("```diff") == 1
    assert len(context) <= 20_000
