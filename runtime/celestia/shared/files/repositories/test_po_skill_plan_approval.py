"""The Plan PR and approval sections are the procedure the PO follows before the plan merges (Story 3.5)."""

from celestia.shared.domain.rules.github_writes import PR_BASES
from celestia.shared.domain.rules.plan_pr_only import plan_pr_only
from celestia.shared.files.repositories.po_skill_section import SKILL, section

PLAN_STEPS = [
    "`summary`",
    "`body`",
    "`factory.toml` (`always_review`)",
    "always-review areas",
    "`CF412`",
    "Story PR",
]

APPROVAL_STEPS = [
    "`user-reply`",
    "`celestia decision record`",
    "`subject: split`",
    "`new-epic`",
    "`pr`",
    "`sha`",
    "`work_unit`",
    "`celestia request merge`",
    "`request.refused`",
    "`CF401`",
    "`CF402`",
    "`CF104`",
    "`request_id`",
    "Record the answer again at",
    "Ask first",
    "Open no Plan PR",
    "in your own pane",
]

APPROVAL = "### The User's approval of the plan"


def _prose(heading: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(section(heading).split())


def test_should_name_the_three_body_parts_and_the_path_check_when_the_po_reads_the_plan_pr_section():
    # Arrange
    plan_section = section("### The Plan PR")

    # Act
    missing = [step for step in PLAN_STEPS if step not in plan_section]

    # Assert
    assert missing == []


def test_should_name_every_approval_step_when_the_po_reads_the_approval_section():
    # Arrange
    approval_section = _prose(APPROVAL)

    # Act
    missing = [step for step in APPROVAL_STEPS if step not in approval_section]

    # Assert
    assert missing == []


def test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section():
    # Arrange
    skill = SKILL.read_text(encoding="utf-8")
    plan_pr = _prose("### The Plan PR")
    approval = _prose(APPROVAL)
    next_unit = _prose("### The next unit's plan")

    # Act
    asked = approval.index("Ask first")
    opened = approval.index("open the Plan PR")
    recorded = approval.index("`celestia decision record`")
    merged = approval.index("`celestia request merge`")

    # Assert
    assert asked < opened < recorded < merged
    assert "Ask the split question before any Plan PR" in skill
    assert "only after it holds the answer it needs" in plan_pr
    assert "A PR that stays inside a work unit the User already approved" in plan_pr
    assert "the record's `user_words` must match it" in plan_pr
    assert "every work unit and Story" in approval
    assert "Its head is the commit the record covers" in approval
    assert "after the User answers" in next_unit
    assert "one Plan PR, opened after the User answers, whose read-back the record covers" in next_unit


def test_should_leave_the_question_in_the_pane_and_open_no_plan_pr_when_the_user_has_not_answered():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "in your own pane",
        "Open no Plan PR",
        "record nothing",
        "until the User answers",
        "and stop",
        "`celestia status` counts open Escalations",
        "you cannot open one",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "a merge at the new head refuses `CF401`, because no record covers it",
        "a merge at the old head refuses `CF101`",
        "`CF101` means the SHA you named is not the PR's current head",
        "that SHA and the unit, and say it is the PR's current head",
        "ask the User again",
        "Record the answer again at",
        "Write no second record at a head one already covers",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]
    refuses_cf412 = "`CF412`" in approval
    blames_cf402 = "or the head moved" in approval

    # Assert
    assert missing == []
    assert refuses_cf412 is False
    assert blames_cf402 is False


def test_should_plan_only_the_units_the_user_agreed_to_when_the_answer_refuses_one():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "Read the answer against the question, unit by unit",
        "An answer that refuses, drops or changes a unit is not an approval of that unit",
        "Plan only the units the User agreed to",
        "restate the rest in your pane and wait again",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_ask_the_question_again_when_a_boot_finds_it_unanswered_in_the_note():
    # Arrange
    boot = _prose("## Boot")
    expected = [
        "When the note records a split question",
        "`celestia records tail --record decision --n 5`",
        "if no record covers that unit at the head the note names",
        "ask the question again in your pane and stop before any other step",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in boot]

    # Assert
    assert missing == []


def test_should_post_the_new_read_back_when_the_plan_pr_already_exists():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "When `celestia pr open` answers a PR that already exists",
        "post the new read-back as a comment on that PR with `celestia comment`",
        "state in the comment that the body is from the earlier attempt",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_pass_the_full_forty_character_sha_when_the_po_records_the_answer():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "`git rev-parse HEAD` in your worktree",
        "Pass the full 40-character SHA, never the short form",
        "`sha` (that 40-character head)",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_use_a_new_request_id_when_the_record_moves_to_a_new_head():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "use a `request_id` that names this head",
        "`po:decision:<unit>:<first 7 characters of the head>`",
        "a new head takes a new one",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_hold_one_question_at_a_time_when_a_second_split_is_ready():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "One question at a time",
        "while one waits, a second split's question waits too",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_name_the_record_refusals_when_the_decision_call_fails():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "When `celestia decision record` refuses, read the answer first",
        "`CF101` means a field is missing or malformed",
        "`CF104` means that `request_id` was used with other input",
        "ask the User again when the answer no longer covers the plan",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_list_the_same_paths_as_the_rule_when_the_po_reads_the_plan_pr_section():
    # Arrange
    plan_section = section("### The Plan PR")
    documented = [
        line.removeprefix("- ").strip("`")
        for line in plan_section.splitlines()
        if line.startswith("- `.ai-aftifacts/")
    ]

    # Act
    refused = [path for path in documented if plan_pr_only((path.replace("**", "x"),)) is not None]

    # Assert
    assert refused == []
    assert documented


def test_should_take_the_plan_base_from_the_rule_when_the_skill_names_it():
    # Arrange
    plan_section = section("### The Plan PR")

    # Act
    names_staging = f"base to `{PR_BASES['plan']}`" in plan_section

    # Assert
    assert names_staging
