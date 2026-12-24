"""The Plan PR and approval sections are the procedure the PO follows before the plan merges (Story 3.5)."""

from celestia.shared.domain.rules.github_writes import PR_BASES
from celestia.shared.domain.rules.plan_pr_only import plan_pr_only
from celestia.shared.domain.rules.read_back import read_back
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.po_skill_section import SKILL, section, with_layout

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
    "draft",
    "assigned to the User",
    "`**The question**`",
    "`celestia inbox`",
    "`AskUserQuestion` is refused `CF208`",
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


def test_should_open_the_draft_question_before_the_user_answers_when_the_po_reads_the_plan_section():
    # Arrange
    skill = SKILL.read_text(encoding="utf-8")
    plan_pr = _prose("### The Plan PR")
    approval = _prose(APPROVAL)
    next_unit = _prose("### The next unit's plan")

    # Act
    asked = approval.index("Ask first")
    opened = approval.index("open its Plan PR as `### The Plan PR` says")
    answered = approval.index("Wait for the answer on the PR")
    recorded = approval.index("`celestia decision record`")
    delivery = approval.index("tell the Delivery Manager at once")
    merged = approval.index("`celestia request merge`")

    # Assert
    assert asked < opened < answered < recorded < delivery < merged
    assert "Ask the split question in the draft Plan PR" in skill
    assert "Open this PR to ask" in plan_pr
    assert "A PR that stays inside a work unit the User already approved" in plan_pr
    assert "the record's `user_words` must match the answer" in plan_pr
    assert "every work unit and Story" in approval
    assert "Its head is the commit the record covers" in approval
    assert "open its draft Plan PR with the split question" in next_unit
    assert "whose read-back and question the record covers after the answer" in next_unit


def test_should_name_the_draft_fields_and_the_question_when_the_po_reads_the_plan_pr_section():
    # Arrange
    plan_pr = _prose("### The Plan PR")
    approval = _prose(APPROVAL)
    expected = [
        "`draft: true`",
        "`user_github_login`",
        "`**The question**`",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in plan_pr]
    reads_text = "`user-reply` item whose `text` holds the User's words" in approval

    # Assert
    assert missing == []
    assert reads_text is True


def test_should_call_the_copy_on_the_pr_a_correction_when_the_record_lands():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "The copy on the PR is for the User to correct, not an approval gate",
        "A correction arrives as a `user-reply`, and you record it again at the new head",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_hold_the_merge_request_when_the_users_answer_says_to_wait():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "Unless the User's answer says to wait",
        'A "not yet", "I read the PR first" or "let me look" in `user_words` stands',
        "keep the PR open, send no merge request, and post one `celestia comment` on the PR saying you wait for the User's word",
        (
            "When the User then says go and the head has not moved, the record already covers that PR, "
            "head and unit — the hold lives in the words, not in a field — so send the merge request at "
            "that head and write no second record"
        ),
        "When the head moved, commit and push, record the answer at the new head",
        "no record covers it, so a new `request_id` is right",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]
    hold = approval.index("Unless the User's answer says to wait")
    delivery = approval.index("tell the Delivery Manager at once")
    merged = approval.index("`celestia request merge`")

    # Assert
    assert missing == []
    assert hold < delivery < merged


def test_should_send_the_merge_request_at_the_recorded_head_when_the_hold_lifts():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        (
            "the record already covers that PR, head and unit — the hold lives in the words, not in a "
            "field — so send the merge request at that head and write no second record"
        ),
        "When the head moved, commit and push, record the answer at the new head",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]
    records_again = "when the words changed" in approval

    # Assert
    assert missing == []
    assert records_again is False


def test_should_ask_in_a_draft_plan_pr_and_never_in_a_pane_when_the_user_has_not_answered():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "a draft whose read-back is the summary",
        "assigned to the User",
        "record nothing",
        "until the User answers in plain words",
        "`AskUserQuestion` is refused `CF208`",
        "`celestia status` counts open Escalations",
        "you cannot open one",
        "a question in your pane reaches nobody",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]
    old_rule = "Open no Plan PR" in approval

    # Assert
    assert missing == []
    assert old_rule is False


def test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "a merge at the new head refuses `CF401`, because no record covers it",
        "a merge at the old head refuses `CF101`",
        "`CF101` means the SHA you named is not the PR's current head",
        "that 40-character SHA and the unit, and say it is the PR's current head",
        (
            "When the PR head moves after the record, a merge at the new head refuses `CF401`, because no "
            "record covers it, and a merge at the old head refuses `CF101`, because the PR is not there."
        ),
        "Never reuse the old record for a new commit.",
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


def test_should_open_one_plan_pr_per_work_unit_when_the_answer_agrees_to_one_unit():
    # Arrange
    plan_pr = _prose("### The Plan PR")
    approval = _prose(APPROVAL)
    expected = [
        "One work unit, one Plan PR, one record",
        "a unit is not planned until the answer names it",
        "each unit's PR is opened and merged on its own",
        (
            "run steps 3 to 6 for the unit the User agreed to — record the answer at its head, then ask "
            "the Delivery Manager to merge — and only then open the draft Plan PR that asks for the rest"
        ),
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]
    one_unit_per_pr = (
        "A Plan PR holds one work unit" in plan_pr
        and "the merge closes the PR, so the next unit takes its own PR" in plan_pr
    )

    # Assert
    assert missing == []
    assert one_unit_per_pr is True


def test_should_leave_the_refused_units_stories_out_of_the_plan_when_the_answer_refuses_a_unit():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "An answer that refuses, drops or changes a unit is not an approval of that unit",
        "a unit the answer refused is not committed and does not enter any PR",
        "the next answer must name it again before it is planned",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_reask_the_unit_question_after_the_boot_reads_when_no_record_names_the_unit():
    # Arrange
    skill = SKILL.read_text(encoding="utf-8")
    boot = _prose("## Boot")
    expected = [
        "`celestia records tail --record decisions --n 20`",
        "look for one `decision.recorded` that names that work unit and that question, at any head",
        "When it already asks the question, post nothing",
        "When no open Plan PR asks it, open the draft Plan PR that carries the question",
        "Do the split work the answer needs only after the User answers",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in boot]
    after_the_reads = boot.index("Re-open a split question") > boot.index("Answer your interview questions")
    before_the_split = skill.index("Re-open a split question") < skill.index("## Plan")

    # Assert
    assert missing == []
    assert after_the_reads is True
    assert before_the_split is True


def test_should_write_the_question_in_a_story_note_when_the_po_waits():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "`celestia handover write` with a `--request-id` for the note",
        "`--scope story`, `--work-unit` and `--story-id` (the unit and its first Story)",
        "a `text` that names the work unit and the question",
        "Never use `checkpoint` here",
        "that is the note the runner compacts on",
        "Write it before you wait",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_name_the_comment_fields_when_the_plan_pr_already_exists():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "When `celestia pr open` answers a PR that already exists",
        "`celestia comment`, its `request_id`, `target: pr`",
        "`number` (the PR), `question: true` and `text` (your summary and your gaps)",
        "state in the `text` that the body is from the earlier attempt",
        "The runner's two parts stay in the body: a comment cannot carry them, and you do not write them",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in approval]

    # Assert
    assert missing == []


def test_should_reuse_the_request_id_when_the_same_answer_is_retried_at_the_same_head():
    # Arrange
    approval = _prose(APPROVAL)
    expected = [
        "A retry of the same answer at the same head reuses that `request_id` and writes nothing new",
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
        with_layout(line.removeprefix("- ").strip("`"))
        for line in plan_section.splitlines()
        if line.startswith("- `$CELESTIA_")
    ]

    # Act
    refused = [
        path for path in documented if plan_pr_only((path.replace("**", "x"),), DEFAULT_LAYOUT) is not None
    ]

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


def test_should_put_no_gaps_heading_above_the_question_when_a_plan_pr_body_is_built():
    # Arrange
    po_body = "**The question**\n\nShip the reset flow?\n\n**Gaps I found**\n\nNone."

    # Act
    body = read_back("One small requirement.", po_body, (), (), False)

    # Assert
    assert "**Gaps**" not in body
    assert body.index("**The question**") < body.index("**Gaps I found**")


def test_should_name_the_unit_path_and_the_bmad_spec_source_before_the_po_asks():
    # Arrange
    skill = " ".join(SKILL.read_text(encoding="utf-8").split())
    plan_pr = _prose("### The Plan PR")
    approval = _prose(APPROVAL)
    path = ".ai-aftifacts/specs/spec-reset/SPEC.md"

    # Act
    spec_rule = skill.index("Commit `$CELESTIA_FILE_SPEC` before the Plan PR opens")
    intro = skill[skill.index("Ask the split question") : skill.index("Pick one flow")]
    asked = intro.index("its `path`, where `bmad-spec` comes from")
    stories = intro.index("and every Story")
    opened = intro.index("open one draft Plan PR")
    body = read_back("One small requirement.", "No gap is open.", (), (path,), False)
    without_spec = read_back("One small requirement.", "No gap is open.", (), (), True)

    # Assert
    assert spec_rule < skill.rindex(APPROVAL)
    assert opened < asked < stories
    assert "its `path` and where `bmad-spec` comes from" in plan_pr
    assert "Correct the plan" in plan_pr
    assert "do not ask the User again" in plan_pr
    assert "commit them before you run `celestia pr open`" not in plan_pr
    assert "commit and push them before you run `celestia pr open`" in plan_pr
    assert "It reads the pushed head" in plan_pr
    assert (
        "Commit and push every file the plan names, `$CELESTIA_FILE_SPEC` included, before the PR opens"
        in approval
    )
    assert f"**The spec**\n\n- `{path}`" in body
    assert "BMAD is not installed in this repo" in body
    assert body.index("No gap is open.") < body.index("**The spec**") < body.index("**Always review**")
    assert "**The spec**" not in without_spec
