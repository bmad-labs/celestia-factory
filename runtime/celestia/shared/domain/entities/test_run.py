from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import (
    LAB_LOOP_MOVES,
    NOT_OWNER,
    REVIEW_CYCLE_MOVES,
    RUN_STATE_MOVES,
    STATE_MOVE_INVALID,
    Run,
    RunMoveRefused,
)
from celestia.shared.domain.enums.run_state import RUNNING_STATES, RunState

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DM = "delivery-manager"
DEV = "dev"
STORY = "1-2"
LAB = "lab-1"


def _state_record(record_id, fields):
    return Record.create(DM, "run.state-changed", record_id, {"story_id": STORY, **fields}, NOW)


DM_ROLE = "delivery-manager"

# Every row of the canon Status transitions table (`designs/README.md:161-179`), copied by hand: a row
# deleted from `RUN_STATE_MOVES` must fail this test, so the table cannot shrink unnoticed. A tuple names
# every writer the row allows; `claimed → building` names the Dev Agent and the runner (AD-6 `:236`).
CANON_MOVES = [
    (None, RunState.CLAIMED, (DM_ROLE,)),
    (RunState.CLAIMED, RunState.BUILDING, ("dev", "runner")),
    (RunState.BUILDING, RunState.VALIDATING, ("validator",)),
    (RunState.BUILDING, RunState.PARKED, (DM_ROLE,)),
    (RunState.BUILDING, RunState.CLAIMED, (DM_ROLE,)),
    (RunState.VALIDATING, RunState.REVIEWING, ("review-lead",)),
    (RunState.VALIDATING, RunState.CLAIMED, (DM_ROLE,)),
    (RunState.REVIEWING, RunState.GRADING, ("runner",)),
    (RunState.REVIEWING, RunState.CLAIMED, (DM_ROLE,)),
    (RunState.GRADING, RunState.MERGING, ("runner",)),
    (RunState.GRADING, RunState.CLAIMED, (DM_ROLE,)),
    (RunState.GRADING, RunState.PARKED, (DM_ROLE,)),
    (RunState.PARKED, RunState.CLAIMED, (DM_ROLE,)),
    (RunState.PARKED, RunState.MERGING, ("runner",)),
    (RunState.MERGING, RunState.MERGED, ("runner",)),
    (RunState.CLAIMED, RunState.MERGED, ("runner",)),
    (RunState.BUILDING, RunState.MERGED, ("runner",)),
    (RunState.VALIDATING, RunState.MERGED, ("runner",)),
    (RunState.REVIEWING, RunState.MERGED, ("runner",)),
    (RunState.GRADING, RunState.MERGED, ("runner",)),
    (RunState.PARKED, RunState.MERGED, ("runner",)),
    (RunState.MERGING, RunState.CLAIMED, (DM_ROLE,)),
    (RunState.CLAIMED, RunState.PARKED, (DM_ROLE, "runner")),
    (RunState.VALIDATING, RunState.PARKED, (DM_ROLE,)),
    (RunState.REVIEWING, RunState.PARKED, (DM_ROLE,)),
]


def test_should_allow_the_runner_to_park_a_claimed_run():
    # Arrange
    target = Run(STORY, RunState.CLAIMED, LAB)

    # Act
    moved = target.move(RunState.PARKED, "runner")

    # Assert
    assert moved.state is RunState.PARKED


def test_should_hold_every_canon_move_when_the_table_is_read():
    # Arrange
    canon = {(before, to): frozenset(writers) for before, to, writers in CANON_MOVES}

    # Act
    answer = dict(RUN_STATE_MOVES)

    # Assert
    assert answer == canon


@pytest.mark.parametrize(
    ("before", "to", "writer"),
    [(before, to, writer) for before, to, writers in CANON_MOVES for writer in writers],
)
def test_should_take_the_move_when_the_canon_table_names_it_and_the_writer_owns_it(before, to, writer):
    # Arrange
    target = Run(STORY, before, LAB)

    # Act
    moved = target.move(to, writer)

    # Assert
    assert moved.state is to


@pytest.mark.parametrize(
    ("before", "to", "writer", "code"),
    [
        (RunState.MERGED, RunState.CLAIMED, DM, STATE_MOVE_INVALID),
        (RunState.CLAIMED, RunState.CLAIMED, DM, STATE_MOVE_INVALID),
        (RunState.PARKED, RunState.BUILDING, "dev", STATE_MOVE_INVALID),
        (RunState.MERGED, RunState.BUILDING, "dev", STATE_MOVE_INVALID),
        (None, RunState.BUILDING, DM, STATE_MOVE_INVALID),
        # AD-11: only the DM writes `claimed`, only the Dev Agent and the runner write `building`, and the
        # runner grades.
        (None, RunState.CLAIMED, "dev", NOT_OWNER),
        (RunState.CLAIMED, RunState.BUILDING, DM, NOT_OWNER),
        (RunState.REVIEWING, RunState.GRADING, "review-lead", NOT_OWNER),
        (RunState.MERGING, RunState.MERGED, DM, NOT_OWNER),
    ],
)
def test_should_refuse_the_move_when_the_canon_table_lacks_it_or_another_writer_owns_it(
    before, to, writer, code
):
    # Arrange
    target = Run(STORY, before)

    # Act
    act = lambda: target.move(to, writer)

    # Assert
    with pytest.raises(RunMoveRefused) as refused:
        act()
    assert refused.value.code == code


@pytest.mark.parametrize(
    ("before", "to", "writer", "loops", "reviews", "lab_loop", "review_cycle"),
    [
        (None, RunState.CLAIMED, DM, 0, 0, 0, 0),
        (RunState.CLAIMED, RunState.BUILDING, DEV, 1, 0, 1, 0),
        (RunState.BUILDING, RunState.CLAIMED, DM, 1, 0, 2, 0),
        (RunState.VALIDATING, RunState.CLAIMED, DM, 0, 2, 1, 2),
        (RunState.REVIEWING, RunState.CLAIMED, DM, 0, 1, 0, 2),
        (RunState.GRADING, RunState.CLAIMED, DM, 0, 4, 0, 5),
        (RunState.PARKED, RunState.CLAIMED, DM, 3, 1, 3, 1),
        (RunState.MERGING, RunState.CLAIMED, DM, 0, 0, 0, 0),
    ],
)
def test_should_count_the_loop_when_the_move_is_one_lab_loop_or_one_review_cycle(
    before, to, writer, loops, reviews, lab_loop, review_cycle
):
    # Arrange
    target = Run(STORY, before, LAB, lab_loop=loops, review_cycle=reviews)

    # Act
    moved = target.move(to, writer)

    # Assert
    assert moved.cycles() == (lab_loop, review_cycle)
    assert (before, to) in LAB_LOOP_MOVES or moved.lab_loop == loops
    assert (before, to) in REVIEW_CYCLE_MOVES or moved.review_cycle == reviews


def test_should_allow_the_runner_to_move_a_validating_run_to_merged():
    # Arrange
    target = Run(STORY, RunState.VALIDATING, LAB)

    # Act
    moved = target.move(RunState.MERGED, "runner")

    # Assert
    assert moved.state is RunState.MERGED


def test_should_refuse_a_dev_move_to_merged():
    # Arrange
    target = Run(STORY, RunState.VALIDATING, LAB)

    # Act
    act = lambda: target.move(RunState.MERGED, "dev")

    # Assert
    with pytest.raises(RunMoveRefused) as refused:
        act()
    assert refused.value.code == NOT_OWNER


def test_should_allow_the_runner_to_move_a_claimed_run_to_building():
    # Arrange
    target = Run(STORY, RunState.CLAIMED, LAB)

    # Act
    moved = target.move(RunState.BUILDING, "runner")

    # Assert
    assert (moved.state, moved.lab_loop) == (RunState.BUILDING, 0)


def test_should_read_the_last_state_the_lab_and_both_counters_when_the_log_is_read():
    # Arrange
    records = [
        _state_record(
            "r1",
            {"from": None, "to": "claimed", "lab_id": LAB, "lab_loop": 0, "review_cycle": 0, "pr": 42},
        ),
        _state_record("r2", {"from": "claimed", "to": "building"}),
        _state_record("r3", {"from": "building", "to": "claimed", "lab_loop": 1}),
    ]

    # Act
    run = Run.from_records(records)

    # Assert
    assert (run.story_id, run.state, run.lab_id) == (STORY, RunState.CLAIMED, LAB)
    assert run.cycles() == (1, 0)
    assert run.pr == 42


def test_should_read_the_claim_sha_when_the_log_records_one():
    # Arrange
    records = [
        _state_record("r1", {"from": None, "to": "claimed", "lab_id": LAB, "sha": "9f2c1b7e"}),
        _state_record("r2", {"from": "claimed", "to": "building"}),
    ]

    # Act
    run = Run.from_records(records)

    # Assert
    assert (run.state, run.sha) == (RunState.BUILDING, "9f2c1b7e")


@pytest.mark.parametrize(
    ("fields", "sha"),
    [
        ({"from": None, "to": "claimed", "lab_id": LAB}, None),
        ({"from": None, "to": "claimed", "lab_id": LAB, "sha": ""}, None),
        ({"from": None, "to": "claimed", "lab_id": LAB, "sha": 5}, None),
    ],
)
def test_should_answer_no_sha_when_the_move_records_none(fields, sha):
    # Arrange
    records = [_state_record("r1", fields)]

    # Act
    run = Run.from_records(records)

    # Assert
    assert run.sha == sha


def test_should_take_the_last_sha_when_a_later_move_records_one():
    # Arrange
    records = [
        _state_record("r1", {"from": None, "to": "claimed", "lab_id": LAB, "sha": "9f2c1b7e"}),
        _state_record("r2", {"from": "building", "to": "validating", "sha": "3f9a1c2b"}),
    ]

    # Act
    run = Run.from_records(records)

    # Assert
    assert run.sha == "3f9a1c2b"


def test_should_keep_the_validating_sha_when_a_later_move_records_another():
    # Arrange
    records = [
        _state_record("r1", {"from": None, "to": "claimed", "lab_id": LAB, "sha": "9f2c1b7e"}),
        _state_record("r2", {"from": "building", "to": "validating", "sha": "3f9a1c2b"}),
        _state_record("r3", {"from": "validating", "to": "claimed", "sha": "c41f7a9d"}),
    ]

    # Act
    run = Run.from_records(records)

    # Assert
    assert (run.sha, run.validated_sha) == ("c41f7a9d", "3f9a1c2b")


def test_should_answer_no_validated_sha_when_the_last_validating_move_named_none():
    # Arrange
    records = [
        _state_record("r1", {"from": None, "to": "claimed", "lab_id": LAB, "sha": "9f2c1b7e"}),
        _state_record("r2", {"from": "building", "to": "validating"}),
    ]

    # Act
    run = Run.from_records(records)

    # Assert
    assert (run.sha, run.validated_sha) == ("9f2c1b7e", None)


def test_should_keep_the_lab_when_a_later_move_names_another_one():
    # Arrange
    records = [
        _state_record("r1", {"from": None, "to": "claimed", "lab_id": LAB}),
        _state_record("r2", {"from": "claimed", "to": "building"}),
        _state_record("r3", {"from": "building", "to": "claimed", "lab_id": "lab-2"}),
    ]

    # Act
    run = Run.from_records(records)

    # Assert
    assert run.lab_id == "lab-2"


def test_should_answer_no_run_when_the_log_holds_no_move():
    # Arrange
    records = [Record.create(DM, "run.build-result", "b1", {"story_id": STORY}, NOW)]

    # Act
    run = Run.from_records(records)

    # Assert
    assert (run.state, run.lab_id, run.cycles()) == (None, None, (0, 0))


@pytest.mark.parametrize(
    ("state", "running"),
    [
        (state, state in RUNNING_STATES)
        for state in (
            RunState.CLAIMED,
            RunState.BUILDING,
            RunState.VALIDATING,
            RunState.REVIEWING,
            RunState.GRADING,
            RunState.PARKED,
            RunState.MERGING,
            RunState.MERGED,
        )
    ],
)
def test_should_name_whether_the_story_runs_when_its_last_state_is_read(state, running):
    # Arrange
    target = Run(STORY, state, LAB)

    # Act
    answer = target.running()

    # Assert
    assert answer is running


@pytest.mark.parametrize(
    ("state", "lab_id", "asked", "held"),
    [
        (RunState.PARKED, "lab-2", "lab-1", True),
        (RunState.BUILDING, "lab-2", "lab-1", True),
        (RunState.PARKED, "lab-2", "lab-2", False),
        (RunState.MERGED, "lab-2", "lab-1", False),
        (None, None, "lab-1", False),
    ],
)
def test_should_name_whether_another_lab_holds_the_story_when_a_claim_names_one(state, lab_id, asked, held):
    # Arrange
    target = Run(STORY, state, lab_id)

    # Act
    answer = target.held_elsewhere(asked)

    # Assert
    assert answer is held


def test_should_keep_the_lab_a_claim_named_when_a_later_move_names_none():
    # Arrange
    target = Run(STORY, None)

    # Act
    claimed = target.move(RunState.CLAIMED, DM, LAB)
    built = claimed.move(RunState.BUILDING, DEV)

    # Assert
    assert (claimed.lab_id, built.lab_id) == (LAB, LAB)
