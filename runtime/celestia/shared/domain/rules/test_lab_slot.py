from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.lab_slot import (
    lab_name_free,
    lab_story_held,
    live_labs,
    next_lab_id,
    port_base,
    used_names,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def _created(lab_id, lab="Liyue", dev="Keqing", validator="Ganyu"):
    fields = {
        "lab_id": lab_id,
        "work_unit": "epic-1",
        "term_set": "teyvat",
        "lab_name": lab,
        "dev_name": dev,
        "validator_name": validator,
        "port_base": 4000,
    }
    return Record.create("runner", "lab.created", f"runner:lab-create:{lab_id}", fields, NOW)


def _destroyed(lab_id):
    fields = {"lab_id": lab_id, "work_unit": "epic-1"}
    return Record.create("runner", "lab.destroyed", f"runner:lab-destroy:{lab_id}", fields, NOW)


def _state(lab_id=None, to="claimed", story_id="1-2"):
    fields = {"story_id": story_id, "from": None, "to": to}
    if lab_id is not None:
        fields["lab_id"] = lab_id
    return Record.create("delivery-manager", "run.state-changed", f"dm:run:{story_id}:{to}", fields, NOW)


@pytest.mark.parametrize(
    ("records", "expected"),
    [
        ([], ()),
        ([_created("lab-1")], ("lab-1",)),
        ([_created("lab-1"), _destroyed("lab-1")], ()),
        ([_created("lab-1"), _destroyed("lab-1"), _created("lab-2")], ("lab-2",)),
        ([_created("lab-2"), _created("lab-1")], ("lab-2", "lab-1")),
    ],
    ids=["no-lab", "one-open", "one-closed", "closed-then-open", "kept-in-order"],
)
def test_should_answer_the_labs_that_did_not_close_when_the_history_is_read(records, expected):
    # Act
    labs = live_labs(records)

    # Assert
    assert labs == expected


@pytest.mark.parametrize(
    ("records", "expected"),
    [
        ([], "lab-1"),
        ([_created("lab-1")], "lab-2"),
        ([_created("lab-1"), _destroyed("lab-1")], "lab-2"),
        ([_created("lab-3")], "lab-4"),
        ([_created("lab-1"), _created("lab-3")], "lab-4"),
    ],
    ids=["no-lab", "one-lab", "one-closed", "out-of-order-history", "highest-wins"],
)
def test_should_answer_one_past_every_slot_when_the_next_id_is_asked_for(records, expected):
    # Act
    lab_id = next_lab_id(records)

    # Assert
    assert lab_id == expected


@pytest.mark.parametrize(("lab_id", "expected"), [("lab-1", 4100), ("lab-2", 4200), ("lab-12", 5200)])
def test_should_answer_four_thousand_plus_one_hundred_times_n_when_the_port_base_is_asked_for(
    lab_id, expected
):
    # Act
    base = port_base(lab_id)

    # Assert
    assert base == expected


@pytest.mark.parametrize(
    ("records", "expected"),
    [
        ([], ()),
        ([_created("lab-1", "Liyue", "Keqing", "Ganyu")], ("Liyue", "Keqing", "Ganyu")),
        (
            [_created("lab-1", "Liyue", "Keqing", "Ganyu"), _created("lab-2", "Inazuma", "Ayaka", "Sara")],
            ("Liyue", "Keqing", "Ganyu", "Inazuma", "Ayaka", "Sara"),
        ),
        ([_created("lab-1"), _destroyed("lab-1")], ("Liyue", "Keqing", "Ganyu")),
    ],
    ids=["no-lab", "one-lab", "two-labs", "a-destroy-names-no-name"],
)
def test_should_answer_every_generated_name_when_the_history_is_read(records, expected):
    # Act
    names = used_names(records)

    # Assert
    assert names == expected


@pytest.mark.parametrize(
    ("name", "used", "expected"),
    [
        ("Liyue", (), True),
        ("Liyue", ("Liyue",), False),
        ("liyue", ("LiYue",), False),
        ("Liyue ", ("Liyue",), False),
        (" Liyue", ("  Liyue ",), False),
        ("A\u0301ria", ("\u00c1ria",), False),
        ("Liyue\u200b", ("Liyue",), False),
        ("\u200eLiyue", ("Liyue",), False),
        ("Ganyu", ("Liyue", "Keqing"), True),
    ],
    ids=[
        "no-name-used",
        "same-name",
        "other-case",
        "trailing-space",
        "both-spaced",
        "decomposed-against-composed",
        "zero-width-space",
        "right-to-left-mark",
        "another-name",
    ],
)
def test_should_answer_whether_a_name_is_free_when_it_is_compared_case_folded(name, used, expected):
    # Act
    free = lab_name_free(name, used)

    # Assert
    assert free is expected


@pytest.mark.parametrize(
    ("logs", "expected"),
    [
        ([], False),
        ([[_state("lab-1", "claimed")]], True),
        ([[_state("lab-1", "parked")]], True),
        ([[_state("lab-2", "claimed")]], False),
        ([[_state("lab-1", "claimed"), _state(None, "building")]], True),
        ([[_state("lab-1", "merging"), _state(None, "merged")]], False),
        ([[_state(None, "claimed")]], False),
        (
            [
                [_state("lab-1", "merged")],
                [_state("lab-2", "parked")],
            ],
            False,
        ),
        (
            [
                [_state("lab-1", "merged")],
                [_state("lab-1", "parked")],
            ],
            True,
        ),
    ],
    ids=[
        "no-story",
        "claimed",
        "parked",
        "another-lab",
        "a-later-move-names-no-lab",
        "merged",
        "a-run-that-names-no-lab",
        "only-the-second-story-holds-another-lab",
        "a-later-story-holds-this-lab",
    ],
)
def test_should_answer_whether_a_story_still_holds_the_lab_when_the_run_states_are_read(logs, expected):
    # Act
    held = lab_story_held(logs, "lab-1")

    # Assert
    assert held is expected


def test_should_refuse_a_name_a_shared_agent_or_a_lab_id_would_lose_to():
    # Arrange
    reserved = ("Nahida", "delivery-manager", "lab-1")

    # Act
    shadowing = lab_name_free("nahida", (), reserved)
    free = lab_name_free("Liyue", (), reserved)

    # Assert
    assert (shadowing, free) == (False, True)
