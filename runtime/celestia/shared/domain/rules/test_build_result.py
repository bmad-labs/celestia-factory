"""Story 4.5: the files decide `in-review` or `blocked` (AD-6 `:236-239`, `epics.md:1316-1319`).

One row per case, so a new case cannot pass by borrowing another row's answer.
"""

from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.build_result import (
    BLOCKED,
    IN_REVIEW,
    BuildOutcome,
    baseline_revision,
    build_outcome,
    has_result,
    pr_wait_outcome,
    repeats_earlier_attempt,
    result_for_head,
)
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT

STORY = "4-5"
BASELINE = "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567"
HEAD = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
LATER = "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"
NOW = datetime(2026, 11, 3, 8, 0, tzinfo=UTC)
SPECS = (".ai-aftifacts/implementation-artifacts/spec-4-5-build.md",)
CHANGED = (".ai-aftifacts/implementation-artifacts/spec-4-5-build.md", "runtime/celestia/app.py")


def _move(to, sha=None):
    fields = {"story_id": STORY, "from": None, "to": to}
    if sha is not None:
        fields["sha"] = sha
    return Record.create("delivery-manager", "run.state-changed", f"seed:{to}:{sha}", fields, NOW)


def _result(status="in-review", request_id="runner:build:4-5:3f9a1c2b7d4e", head=HEAD):
    fields = {"status": status}
    if head is not None:
        fields["head"] = head
    return Record.create("runner", "run.build-result", request_id, fields, NOW)


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (
            {"spec_status": "in-review", "head": HEAD, "baseline": BASELINE, "changed": CHANGED},
            BuildOutcome(IN_REVIEW),
        ),
        (
            {"spec_status": "in-review", "head": None, "baseline": BASELINE, "changed": CHANGED},
            BuildOutcome(BLOCKED, "the worktree has no HEAD: no commit to read"),
        ),
        (
            {
                "spec_status": None,
                "head": HEAD,
                "baseline": BASELINE,
                "changed": CHANGED,
                "spec_paths": (),
            },
            BuildOutcome(BLOCKED, "Story 4-5 has no spec at HEAD 3f9a1c2b7d4e: the build wrote none"),
        ),
        (
            {"spec_status": "in-review", "head": HEAD, "baseline": None, "changed": CHANGED},
            BuildOutcome(BLOCKED, "the claim recorded no revision: no commit to compare"),
        ),
        (
            {"spec_status": "in-review", "head": BASELINE, "baseline": BASELINE, "changed": CHANGED},
            BuildOutcome(IN_REVIEW),
        ),
        (
            {"spec_status": "blocked", "head": BASELINE, "baseline": BASELINE, "changed": CHANGED},
            BuildOutcome(BLOCKED, "status stayed blocked: no flip to in-review"),
        ),
        (
            {"spec_status": "in-progress", "head": BASELINE, "baseline": BASELINE, "changed": CHANGED},
            None,
        ),
        (
            {"spec_status": "in-progress", "head": HEAD, "baseline": BASELINE, "changed": CHANGED},
            None,
        ),
        (
            {"spec_status": "draft", "head": HEAD, "baseline": BASELINE, "changed": CHANGED},
            None,
        ),
        (
            {"spec_status": "ready-for-dev", "head": HEAD, "baseline": BASELINE, "changed": CHANGED},
            None,
        ),
        (
            {"spec_status": None, "head": HEAD, "baseline": BASELINE, "changed": CHANGED},
            BuildOutcome(BLOCKED, "status stayed unreadable: no flip to in-review"),
        ),
        (
            {
                "spec_status": "in-review",
                "head": HEAD,
                "baseline": BASELINE,
                "changed": CHANGED,
                "spec_paths": (
                    ".ai-aftifacts/implementation-artifacts/spec-4-5-build.md",
                    ".ai-aftifacts/implementation-artifacts/spec-4-5-second.md",
                ),
            },
            BuildOutcome(
                BLOCKED,
                "Story 4-5 has more than one spec file, "
                ".ai-aftifacts/implementation-artifacts/spec-4-5-build.md, "
                ".ai-aftifacts/implementation-artifacts/spec-4-5-second.md; keep one",
            ),
        ),
        (
            {
                "spec_status": "in-review",
                "head": HEAD,
                "baseline": BASELINE,
                "changed": (".ai-aftifacts/implementation-artifacts/sprint-status.yaml",),
            },
            BuildOutcome(
                BLOCKED,
                "the branch changes the Ticket Tree file "
                ".ai-aftifacts/implementation-artifacts/sprint-status.yaml; "
                "a Story PR carries only its own spec",
            ),
        ),
        (
            {
                "spec_status": "in-review",
                "head": HEAD,
                "baseline": BASELINE,
                "changed": (".ai-aftifacts/implementation-artifacts/epic-4-context.md",),
            },
            BuildOutcome(
                BLOCKED,
                "the branch changes the Ticket Tree file "
                ".ai-aftifacts/implementation-artifacts/epic-4-context.md; "
                "a Story PR carries only its own spec",
            ),
        ),
        (
            {
                "spec_status": "in-review",
                "head": HEAD,
                "baseline": BASELINE,
                "changed": (".ai-aftifacts/implementation-artifacts/factory-plan.yaml",),
            },
            BuildOutcome(
                BLOCKED,
                "the branch changes the Ticket Tree file "
                ".ai-aftifacts/implementation-artifacts/factory-plan.yaml; "
                "a Story PR carries only its own spec",
            ),
        ),
        (
            {
                "spec_status": "in-review",
                "head": HEAD,
                "baseline": BASELINE,
                "changed": (".ai-aftifacts/planning-artifacts/epics.md",),
            },
            BuildOutcome(
                BLOCKED,
                "the branch changes the Ticket Tree file "
                ".ai-aftifacts/planning-artifacts/epics.md; "
                "a Story PR carries only its own spec",
            ),
        ),
        (
            {
                "spec_status": "in-review",
                "head": HEAD,
                "baseline": BASELINE,
                "changed": (".ai-aftifacts/implementation-artifacts/bmad-build-auto-result-1.md",),
            },
            BuildOutcome(
                BLOCKED,
                "the branch commits the run evidence "
                ".ai-aftifacts/implementation-artifacts/bmad-build-auto-result-1.md; "
                "evidence never enters a Story PR",
            ),
        ),
        (
            {
                "spec_status": "in-review",
                "head": HEAD,
                "baseline": BASELINE,
                "changed": (".ai-aftifacts/implementation-artifacts/intent-gap.patch",),
            },
            BuildOutcome(
                BLOCKED,
                "the branch commits the run evidence "
                ".ai-aftifacts/implementation-artifacts/intent-gap.patch; "
                "evidence never enters a Story PR",
            ),
        ),
    ],
)
def test_should_answer_the_row_outcome_when_the_facts_are_read(facts, expected):
    # Arrange
    given = {"spec_paths": SPECS, "dev_live": False, "layout": DEFAULT_LAYOUT} | facts

    # Act
    outcome = build_outcome(story_id=STORY, **given)

    # Assert
    assert outcome == expected


def test_should_write_no_result_when_the_spec_reads_done_and_the_dev_is_live():
    # Arrange
    given = {
        "spec_status": "done",
        "head": HEAD,
        "baseline": BASELINE,
        "changed": CHANGED,
        "spec_paths": SPECS,
        "story_id": STORY,
        "dev_live": True,
        "layout": DEFAULT_LAYOUT,
    }

    # Act
    outcome = build_outcome(**given)

    # Assert
    assert outcome is None


def test_should_write_no_result_when_no_spec_is_committed_and_the_dev_is_live():
    # Arrange
    given = {
        "spec_status": None,
        "head": HEAD,
        "baseline": BASELINE,
        "changed": (),
        "spec_paths": (),
        "story_id": STORY,
        "dev_live": True,
        "layout": DEFAULT_LAYOUT,
    }

    # Act
    outcome = build_outcome(**given)

    # Assert
    assert outcome is None


def test_should_write_blocked_when_the_spec_reads_done_and_no_dev_is_live():
    # Arrange
    given = {
        "spec_status": "done",
        "head": HEAD,
        "baseline": BASELINE,
        "changed": CHANGED,
        "spec_paths": SPECS,
        "story_id": STORY,
        "dev_live": False,
        "layout": DEFAULT_LAYOUT,
    }

    # Act
    outcome = build_outcome(**given)

    # Assert
    assert outcome == BuildOutcome(BLOCKED, "status stayed done: no flip to in-review")


def test_should_read_the_claim_sha_when_a_later_move_names_its_own():
    # Arrange
    records = [_move("claimed", BASELINE), _move("building"), _move("validating", LATER)]

    # Act
    answer = baseline_revision(records)

    # Assert
    assert answer == BASELINE


def test_should_answer_no_baseline_when_no_move_claimed_the_story():
    # Arrange
    records = [_move("building")]

    # Act
    answer = baseline_revision(records)

    # Assert
    assert answer is None


def test_should_answer_the_next_claim_when_a_story_is_claimed_twice():
    # Arrange
    records = [_move("claimed", BASELINE), _move("building"), _move("claimed", LATER)]

    # Act
    answer = baseline_revision(records)

    # Assert
    assert answer == LATER


@pytest.mark.parametrize(
    ("records", "head", "expected"),
    [
        ([_move("claimed", BASELINE), _result()], HEAD, True),
        ([_move("claimed", BASELINE), _move("building"), _result()], HEAD, True),
        ([_move("claimed", BASELINE), _move("building")], HEAD, False),
        ([_move("claimed", BASELINE), _result(), _move("building"), _move("claimed", LATER)], HEAD, False),
        ([_result()], HEAD, False),
        # A commit after the read moves HEAD past the result, so that commit is not inspected yet.
        ([_move("claimed", BASELINE), _move("building"), _result()], LATER, False),
        # A tree the pass cannot read keeps the result it finds: no HEAD names no commit to call stale.
        ([_move("claimed", BASELINE), _move("building"), _result()], None, True),
        ([_move("claimed", BASELINE), _move("building"), _result(head=None)], None, True),
    ],
)
def test_should_answer_whether_this_attempt_has_a_result_when_the_log_is_read(records, head, expected):
    # Arrange
    given = records

    # Act
    answer = has_result(given, head)

    # Assert
    assert answer is expected


@pytest.mark.parametrize(
    ("outcome", "pr_at_head", "wait_min", "expected"),
    [
        (BuildOutcome(IN_REVIEW), True, 15, BuildOutcome(IN_REVIEW)),
        (
            BuildOutcome(BLOCKED, "the build wrote none"),
            False,
            15,
            BuildOutcome(BLOCKED, "the build wrote none"),
        ),
        (None, False, 15, None),
    ],
)
def test_should_pass_the_outcome_through_when_the_pr_is_not_the_question(
    outcome, pr_at_head, wait_min, expected
):
    # Arrange
    given = outcome

    # Act
    answer = pr_wait_outcome(given, pr_at_head, 0.0, wait_min, HEAD)

    # Assert
    assert answer == expected


@pytest.mark.parametrize(
    ("elapsed", "expected"),
    [
        (0, None),
        (14, None),
        (15, BuildOutcome(BLOCKED, f"no PR at {HEAD[:12]}")),
        (16, BuildOutcome(BLOCKED, f"no PR at {HEAD[:12]}")),
    ],
)
def test_should_answer_the_wait_state_when_an_in_review_head_has_no_pr(elapsed, expected):
    # Arrange
    waited = elapsed * 60

    # Act
    answer = pr_wait_outcome(BuildOutcome(IN_REVIEW), False, waited, 15, HEAD)

    # Assert
    assert answer == expected


def test_should_answer_no_wait_state_when_the_first_sighting_is_unknown():
    # Arrange
    outcome = BuildOutcome(IN_REVIEW)

    # Act
    answer = pr_wait_outcome(outcome, False, None, 15, HEAD)

    # Assert
    assert answer is None


def test_should_answer_the_recorded_result_when_this_attempt_names_the_head():
    # Arrange
    first = _result(request_id="runner:build:4-5:first")
    second = _result(request_id="runner:build:4-5:second")
    records = [_move("claimed", BASELINE), _move("building"), first, second]

    # Act
    answer = result_for_head(records, HEAD)

    # Assert
    assert answer == second


def test_should_answer_no_recorded_result_when_the_latest_attempt_names_another_head():
    # Arrange
    records = [
        _move("claimed", BASELINE),
        _move("building"),
        _result(),
        _move("claimed", LATER),
        _move("building"),
    ]

    # Act
    answer = result_for_head(records, HEAD)

    # Assert
    assert answer is None


SENT_BACK = [_move("claimed", BASELINE), _result(), _move("reviewing"), _move("claimed", LATER)]


@pytest.mark.parametrize(
    ("records", "head", "outcome", "expected"),
    [
        (SENT_BACK, HEAD, BuildOutcome(IN_REVIEW), True),
        (SENT_BACK, LATER, BuildOutcome(IN_REVIEW), False),
        (SENT_BACK, None, BuildOutcome(IN_REVIEW), False),
        (SENT_BACK, HEAD, BuildOutcome(BLOCKED, "status stayed blocked: no flip to in-review"), False),
        ([_move("claimed", BASELINE), _result()], HEAD, BuildOutcome(IN_REVIEW), False),
        ([*SENT_BACK, _result()], HEAD, BuildOutcome(IN_REVIEW), True),
        ([], HEAD, BuildOutcome(IN_REVIEW), False),
    ],
    ids=[
        "the-old-build",
        "a-new-commit",
        "no-head",
        "another-outcome",
        "this-attempts-own-result",
        "both-attempts",
        "no-records",
    ],
)
def test_should_answer_whether_an_earlier_attempt_reported_this_build_when_the_log_is_read(
    records, head, outcome, expected
):
    # Arrange
    target = repeats_earlier_attempt

    # Act
    answer = target(records, head, outcome)

    # Assert
    assert answer is expected


TWO_SPECS = (
    ".ai-aftifacts/implementation-artifacts/spec-4-5-build.md",
    ".ai-aftifacts/implementation-artifacts/spec-4-5-second.md",
)


@pytest.mark.parametrize("dev_live", [True, False])
def test_should_name_two_spec_files_before_the_flip_only_when_no_session_is_left(dev_live):
    # Arrange
    expected = (
        None if dev_live else f"Story 4-5 has more than one spec file, {', '.join(TWO_SPECS)}; keep one"
    )

    # Act
    outcome = build_outcome(
        story_id=STORY,
        spec_status="in-progress",
        head=HEAD,
        baseline=BASELINE,
        changed=CHANGED,
        spec_paths=TWO_SPECS,
        dev_live=dev_live,
        layout=DEFAULT_LAYOUT,
    )

    # Assert
    assert outcome == (None if expected is None else BuildOutcome(BLOCKED, expected))
