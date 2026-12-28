"""Story 5.8: the words of the question a Silver grade asks (FR-33, AC 1).

The context is the User's 30-second read: why the PR waits, one numbered line per flag with its path, and the
changed lines at that path quoted from the graded diff.
"""

import re
from dataclasses import replace

import pytest

from celestia.shared.domain.rules.risk_flags import RiskFlag
from celestia.shared.domain.rules.silver_review import (
    CONTEXT_QUOTE_CHARS,
    QUOTE_CHARS,
    QUOTE_LINE_CHARS,
    QUOTE_LINES,
    SETUP_EFFECTS,
    SETUP_OPTIONS,
    SETUP_STEPS,
    ask_reasons,
    escalation_context,
    quoted,
    quoted_paths,
)
from celestia.shared.domain.types.change_explanation import ChangeExplanation

ALWAYS = RiskFlag("always-review", "src/auth/login.py")
DEPENDENCY = RiskFlag("unplanned-dependency", "package.json")
FINDING = RiskFlag("breaking-api", "src/api/routes.py")
EXPLANATION = ChangeExplanation(
    headline="A locked person can sign in again after 15 minutes.",
    before=("5 wrong passwords", "It stays locked"),
    after=("5 wrong passwords", "It opens after 15 minutes"),
    changes=(("The lock ends after 15 minutes", "The old lock never ended"),),
    watch_out="Tested with a simulated clock only.",
)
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


def test_should_cut_the_context_at_a_flag_boundary_when_thirteen_flags_overflow():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("always-review", f"src/area_{index}.py") for index in range(13))
    quotes = {flag.path: "+" + "z" * QUOTE_CHARS for flag in flags}

    # Act
    context = target(flags, quotes)

    # Assert
    assert len(context) <= 20_000
    assert len(context) > 18_000
    assert context.endswith("… and 2 more\n\n</details>")
    assert context.count("```diff") * 2 == context.count("```")
    assert "Read the changed lines" in context


def test_should_keep_the_marker_inside_the_cap_when_the_last_block_just_fits():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("always-review", f"src/area_{index}.py") for index in range(14))
    quotes = {flag.path: "+" + "z" * 1394 for flag in flags}

    # Act
    context = target(flags, quotes)

    # Assert
    assert len(context) <= 20_000
    assert context.endswith("… and 2 more\n\n</details>")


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


def test_should_quote_each_flags_code_and_recommend_a_next_step_when_a_silver_escalation_opens():
    # Arrange
    target = escalation_context
    quotes = {
        ALWAYS.path: "+ LOCKED = True",
        DEPENDENCY.path: '+ {"left-pad": "1.3.0"}',
        FINDING.path: "+ route('/refund')",
    }

    # Act
    context = target((ALWAYS, DEPENDENCY, FINDING), quotes)

    # Assert
    assert context.startswith("The reviewer wrote no summary of this change.")
    assert "All automatic checks passed and the reviewer approved the code" in context
    assert "silver" not in context.casefold()
    assert "1. `src/auth/login.py`: you asked to see every change of this file" in context
    assert "+ LOCKED = True" in context
    assert "Read the changed lines" in context
    assert "2. `package.json`: a new package that the plan does not name" in context
    assert "Read this flag's changed lines before you approve." in context
    assert "3. `src/api/routes.py`: the reviewer left an open remark" in context
    assert "check the code that calls it" in context
    assert "Read every flag; approve only when its risk is acceptable" not in context


def test_should_name_the_migration_check_when_the_flag_is_a_breaking_schema():
    # Arrange
    target = escalation_context
    flag = RiskFlag("breaking-schema", "db/migrations/0001_add.sql")

    # Act
    context = target((flag,), {})

    # Assert
    assert (
        "1. `db/migrations/0001_add.sql`: the reviewer left an open remark about this change of the stored data"
        in context
    )
    assert "migration and every caller" in context


def test_should_leave_the_fence_out_when_the_escalation_has_no_code_for_a_flag():
    # Arrange
    target = escalation_context

    # Act
    context = target((ALWAYS,), {})

    # Assert
    assert "1. `src/auth/login.py`: you asked to see every change of this file" in context
    assert "```" not in context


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


def test_should_name_the_packages_in_the_recommendation_when_dependencies_are_unplanned():
    # Arrange
    target = escalation_context
    flags = (
        RiskFlag("unplanned-dependency", "pyproject.toml", "ruff 0.17.3"),
        RiskFlag("unplanned-dependency", "pyproject.toml", "mypy 1.19.0"),
    )
    quotes = {"pyproject.toml": '+ ruff = "0.17.3"\n+ mypy = "1.19.0"'}

    # Act
    context = target(flags, quotes)

    # Assert
    assert "Approve if ruff 0.17.3 is a package you want in this product" in context
    assert "Approve if mypy 1.19.0 is a package you want in this product" in context


def test_should_say_the_licence_is_not_in_the_lock_file_when_the_lock_has_none():
    # Arrange
    target = escalation_context
    flag = RiskFlag("unplanned-dependency", "pyproject.toml", "ruff 0.17.3")

    # Act
    context = target((flag,), {})

    # Assert
    assert "(licence: the lock file names no licence)" in context
    assert "otherwise send it back and say which to drop" in context


def test_should_name_the_licence_in_the_recommendation_when_the_flag_has_one():
    # Arrange
    target = escalation_context
    flag = RiskFlag("unplanned-dependency", "package-lock.json", "is-even 1.0.0", "MIT")

    # Act
    context = target((flag,), {})

    # Assert
    assert "(licence: MIT)" in context


def test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("unplanned-dependency", "uv.lock", subject) for subject in ISSUE_138)
    quotes = {"uv.lock": UV_LOCK_QUOTE}

    # Act
    context = target(flags, quotes)

    # Assert
    assert context.count("```diff") == 1
    assert len([line for line in context.splitlines() if re.match(r"^\d+\. ", line)]) == 20
    assert len(context) < 9260


def test_should_number_the_next_step_against_the_printed_list_when_a_path_repeats_after_another():
    # Arrange
    target = escalation_context
    flags = (
        RiskFlag("always-review", "pyproject.toml"),
        RiskFlag("always-review", "src/other.py"),
        RiskFlag("breaking-api", "pyproject.toml"),
    )

    # Act
    context = target(flags, {})

    # Assert
    assert "**1**: Read the changed lines" in context
    assert "**2**: Read the reviewer's remark" in context
    assert "**3**: Read the changed lines" in context


def test_should_read_the_later_path_when_the_first_quote_is_larger_than_the_context():
    # Arrange
    target = escalation_context
    flags = (
        RiskFlag("always-review", "src/first.py"),
        RiskFlag("always-review", "src/second.py"),
    )
    quotes = {"src/first.py": "+" + "x" * 25_000, "src/second.py": "+ second"}

    # Act
    context = target(flags, quotes)

    # Assert
    assert len(context) <= 20_000
    assert "1. `src/first.py`: you asked to see every change of this file" in context
    assert "2. `src/second.py`: you asked to see every change of this file" in context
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
    context = target(flags, quotes)

    # Assert
    assert "1. `src/a.py`: you asked to see every change of this file" in context
    assert "102. `tests/test_x.py`: a test checks less than before" in context
    assert context.endswith("… and 100 more\n\n</details>")
    assert len(context) <= 20_000


def test_should_keep_one_fence_when_five_hundred_flags_hold_a_quote_past_the_context_limit():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("always-review", "src/first.py") for _ in range(500)) + (
        RiskFlag("always-review", "src/second.py"),
    )
    quotes = {"src/first.py": "+" + "x" * 25_000, "src/second.py": "+ second"}

    # Act
    context = target(flags, quotes)

    # Assert
    assert len(context) <= 20_000
    assert context.count("```diff") >= 1
    assert "1. `src/first.py`: you asked to see every change of this file" in context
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
    context = target(flags, quotes)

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

    # Act
    kept = target((flag,), {"src/a.py": at_limit})
    cut = target((flag,), {"src/a.py": over})

    # Assert
    assert at_limit in kept
    block = cut.split("```diff\n", 1)[1].split("\n```", 1)[0]
    assert len(block) <= CONTEXT_QUOTE_CHARS
    assert block.endswith("…")


def test_should_print_one_recommendation_line_when_flags_share_it():
    # Arrange
    target = escalation_context
    flags = tuple(RiskFlag("always-review", "src/auth/login.py") for _ in range(3))

    # Act
    context = target(flags, {})

    # Assert
    assert context.count("Read the changed lines") == 1
    assert "**1, 2, 3**: " in context


def test_should_count_the_flags_left_out_when_the_context_cap_cuts_a_group():
    # Arrange
    target = escalation_context
    flags = tuple(
        RiskFlag("unplanned-dependency", "uv.lock", f"package-{index} 1.0.0") for index in range(200)
    )
    quotes = {"uv.lock": "+" + "z" * 1500}

    # Act
    context = target(flags, quotes)

    # Assert
    kept = len([line for line in context.splitlines() if re.match(r"^\d+\. ", line)])
    marker = re.search(r"… and (\d+) more", context)
    assert marker is not None
    assert kept + int(marker.group(1)) == 200
    assert context.count("```diff") == 1
    assert len(context) <= 20_000


def test_should_keep_the_flag_line_without_a_fence_when_the_flag_names_no_path():
    # Arrange
    target = escalation_context

    # Act
    context = target((RiskFlag("holds-no-path", ""),), {"": "+ NO = True"})

    # Assert
    assert "\n1. The change needs a human look\n" in context
    assert "```diff" not in context


def test_should_promise_no_merge_by_the_factory_when_the_words_are_for_a_setup_pr():
    # Arrange
    target = (*SETUP_STEPS, *SETUP_OPTIONS, *SETUP_EFFECTS)

    # Act
    words = " ".join(target)

    # Assert
    assert "The Factory merges" not in words
    assert "you press **Merge**" in words


@pytest.mark.parametrize(
    ("subject", "line"),
    [
        ("ruff 0.17.3", "1. `pyproject.toml`: a new package that the plan does not name: ruff 0.17.3\n"),
        ("", "1. `pyproject.toml`: a new package that the plan does not name\n"),
    ],
)
def test_should_print_the_package_in_the_flag_line_when_the_flag_has_a_subject(subject, line):
    # Arrange
    target = escalation_context
    flag = RiskFlag("unplanned-dependency", "pyproject.toml", subject)

    # Act
    context = target((flag,), {"pyproject.toml": '+ ruff = "0.17.3"'})

    # Assert
    assert line in context


def test_should_show_the_change_and_its_reason_before_any_code_when_the_reviewer_explained_it():
    # Arrange
    target = escalation_context

    # Act
    context = target((ALWAYS,), {ALWAYS.path: "+ LOCKED = True"}, EXPLANATION)

    # Assert
    shown, _, closed = context.partition("<details>")
    order = [
        "**A locked person can sign in again after 15 minutes.**",
        "```mermaid",
        "It stays locked",
        "It opens after 15 minutes",
        "| The lock ends after 15 minutes | The old lock never ended |",
        "**Watch out:** Tested with a simulated clock only.",
        "**Why the Factory asks you**",
    ]
    assert [shown.index(part) for part in order] == sorted(shown.index(part) for part in order)
    assert "```diff" not in shown
    assert ALWAYS.path not in shown
    assert "+ LOCKED = True" in closed
    assert closed.endswith("</details>")


def test_should_leave_the_warning_out_when_the_reviewer_names_none():
    # Arrange
    target = escalation_context

    # Act
    context = target((ALWAYS,), {}, replace(EXPLANATION, watch_out=None))

    # Assert
    assert "Watch out" not in context


def test_should_explain_the_change_and_close_no_block_when_a_gold_pr_asks():
    # Arrange
    target = escalation_context

    # Act
    context = target((), {}, EXPLANATION)

    # Assert
    assert context.startswith("**A locked person can sign in again")
    assert "nothing in it needs a special look" in context
    assert "<details>" not in context


@pytest.mark.parametrize(
    ("flags", "line"),
    [
        (
            tuple(RiskFlag("always-review", f"design/{n}.md") for n in range(12)),
            "- You asked to see every change of some files, and this pull request changes such files (12 files).",
        ),
        ((ALWAYS, ALWAYS), "this pull request changes such files (1 file)."),
        (
            tuple(RiskFlag("unplanned-dependency", "uv.lock", subject) for subject in ISSUE_138),
            "`markdown-it-py 4.3.0` and 10 more. Approve only if you want them.",
        ),
        (
            (RiskFlag("unplanned-dependency", "uv.lock", "left-pad 1.3.0", "MIT"),),
            "does not name: `left-pad 1.3.0` (licence: MIT). Approve only if you want them.",
        ),
        (
            (RiskFlag("major-upgrade", "package.json", "httpx 0.26.0 → 1.0.0"),),
            "which can break the product: `httpx 0.26.0 → 1.0.0`.",
        ),
        (
            (RiskFlag("breaking-api", "src/a.py"),),
            "The reviewer left an open remark: the change can break other code that uses this part (1 file).",
        ),
        ((RiskFlag("weakened-test", "tests/a.py"),), "- A test checks less than before (1 file)."),
        ((RiskFlag("holds-no-path", ""),), "- The change needs a human look."),
    ],
)
def test_should_give_one_line_per_kind_of_risk_when_it_touches_many_files(flags, line):
    # Arrange
    target = ask_reasons

    # Act
    reasons = target(flags)

    # Assert
    assert line in reasons
    assert reasons.count("\n- ") == 1


def test_should_keep_the_context_inside_the_cap_when_the_explanation_is_as_long_as_it_may_be():
    # Arrange
    target = escalation_context
    longest = ChangeExplanation(
        "h" * 200, ("[" * 80,) * 5, ("]" * 80,) * 5, (("<" * 160, "|" * 160),) * 6, "w" * 300
    )
    flags = tuple(RiskFlag("always-review", f"src/area_{n}.py") for n in range(14))
    quotes = {flag.path: "+" + "z" * QUOTE_CHARS for flag in flags}

    # Act
    context = target(flags, quotes, longest)

    # Assert
    assert len(context) <= 20_000
    assert context.endswith("</details>")


def test_should_keep_the_whole_question_readable_when_the_words_hold_html_or_a_line_break():
    # Arrange
    words = replace(EXPLANATION, headline="The <title>\nof a book <!-- shows", watch_out="Not <b>tested")

    # Act
    context = escalation_context((ALWAYS,), {}, words)

    # Assert
    assert context.startswith("**The &lt;title> of a book &lt;!-- shows**\n")
    assert "**Watch out:** Not &lt;b>tested" in context
