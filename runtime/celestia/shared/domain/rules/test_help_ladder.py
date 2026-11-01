from datetime import UTC, datetime

from celestia.shared.domain.entities.help_request import HelpRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.help_step import HelpStep
from celestia.shared.domain.rules.help_ladder import (
    CANNOT_HELP,
    HELP_LOG,
    helpers_for,
    lab_general_channel,
    lab_partner,
    may_answer,
    moved_up_record,
    next_open_record,
    next_step,
    open_record,
    request_of,
    requests_from,
    start_step,
    step_item,
    summary,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
FIRST = "0199a6f0-0100-7000-8000-000000000100"


def _opened(agent="lab-1-dev", helpers=("lab-1-validator",), step="lab", parent=None):
    fields = {
        "step": step,
        "helpers": list(helpers),
        "blocked": "The e2e test cannot log in.",
        "tried": "Seeded users; all get 401.",
        "looked": ["architecture §5: no seed user named"],
        "options": ["Create a seed user"],
        "recommendation": "Use the validator's seed user.",
    }
    if parent is not None:
        fields["parent_id"] = parent
    return Record.create(agent, "help.opened", f"{agent}:help:0001", fields, NOW)


def test_should_put_a_lab_agent_at_the_lab_and_a_po_at_the_delivery_manager_when_the_step_is_chosen():
    # Arrange
    target = start_step

    # Act
    steps = [target("lab-1-dev"), target("lab-2-validator"), target("po"), target("architect")]

    # Assert
    assert steps == [
        HelpStep.LAB,
        HelpStep.LAB,
        HelpStep.DELIVERY_MANAGER,
        HelpStep.DELIVERY_MANAGER,
    ]


def test_should_put_the_delivery_manager_review_lead_and_operations_director_at_higher():
    # Arrange
    target = start_step

    # Act
    steps = [target("delivery-manager"), target("review-lead"), target("operations-director")]

    # Assert
    assert steps == [HelpStep.HIGHER, HelpStep.HIGHER, HelpStep.HIGHER]


def test_should_move_lab_to_the_dm_and_dm_to_higher_and_higher_back_to_the_dm():
    # Arrange
    target = next_step

    # Act
    steps = [target(HelpStep.LAB), target(HelpStep.DELIVERY_MANAGER), target(HelpStep.HIGHER)]

    # Assert
    assert steps == [HelpStep.DELIVERY_MANAGER, HelpStep.HIGHER, HelpStep.DELIVERY_MANAGER]


def test_should_ask_the_lab_channel_members_but_not_the_requester_when_the_step_is_lab():
    # Arrange
    target = helpers_for

    # Act
    helpers = target(HelpStep.LAB, "lab-1-dev", ("lab-1-dev", "lab-1-validator"))

    # Assert
    assert helpers == ("lab-1-validator",)


def test_should_ask_the_delivery_manager_when_the_step_is_the_dm_or_higher():
    # Arrange
    target = helpers_for

    # Act
    helpers = [target(HelpStep.DELIVERY_MANAGER, "po"), target(HelpStep.HIGHER, "lab-1-dev")]

    # Assert
    assert helpers == [("delivery-manager",), ("delivery-manager",)]


def test_should_let_a_routing_agent_answer_at_higher_but_not_at_the_dm_step():
    # Arrange
    higher = HelpRequest.of(_opened(step="higher", helpers=("delivery-manager",)))
    dm_step = HelpRequest.of(_opened(agent="po", step="delivery-manager", helpers=("delivery-manager",)))

    # Act
    answers = [
        may_answer(higher, "delivery-manager"),
        may_answer(higher, "architect"),
        may_answer(dm_step, "architect"),
        may_answer(higher, "lab-1-dev"),
    ]

    # Assert
    assert answers == [True, True, False, False]


def test_should_group_replies_and_the_move_when_the_log_is_read():
    # Arrange
    opened = _opened()
    reply = Record.create(
        "lab-1-validator",
        "help.replied",
        "lab-1-validator:reply:1",
        {"help_id": opened.id, "reply": "wait", "text": "on it", "wait_minutes": 10},
        NOW,
    )
    moved = Record.create(
        "runner",
        "help.moved-up",
        "runner:help-move:0100",
        {"help_id": opened.id, "reason": "timeout"},
        NOW,
    )
    other = Record.create("runner", "runner.sleep", "runner:sleep:1", {"from": "a", "to": "b"}, NOW)

    # Act
    [target] = requests_from([opened, reply, moved, other])

    # Assert
    assert target.id == opened.id
    assert target.replies == (reply,)
    assert target.moved_up == moved
    assert request_of([opened], opened.id).id == target.id


def test_should_keep_the_asking_agent_as_the_requester_when_the_runner_opened_the_next_step():
    # Arrange
    first = _opened()
    next_request = next_open_record(
        HelpRequest.of(first), HelpStep.DELIVERY_MANAGER, ("delivery-manager",), NOW
    )

    # Act
    requests = requests_from([first, next_request])

    # Assert
    assert [request.requester for request in requests] == ["lab-1-dev", "lab-1-dev"]


def test_should_link_the_next_step_to_the_first_request_when_the_step_moves():
    # Arrange
    first = HelpRequest.of(_opened())
    next_step_request = HelpRequest.of(
        _opened(step="delivery-manager", helpers=("delivery-manager",), parent=FIRST)
    )

    # Act
    opened = next_open_record(next_step_request, HelpStep.HIGHER, ("delivery-manager",), NOW)

    # Assert
    assert opened.kind == "help.opened"
    assert opened.agent == "runner"
    assert opened.request_id == f"runner:help-step:{next_step_request.id}"
    assert opened.fields["step"] == "higher"
    assert opened.fields["helpers"] == ["delivery-manager"]
    assert opened.fields["parent_id"] == FIRST
    assert opened.fields["blocked"] == first.blocked


def test_should_close_the_step_with_its_reason_and_the_new_request_when_it_moves_up():
    # Arrange
    target = HelpRequest.of(_opened())

    # Act
    moved = moved_up_record(target, CANNOT_HELP, "lab-1-dev", FIRST, NOW, "lab-1-dev:help-move:0100")

    # Assert
    assert moved.kind == "help.moved-up"
    assert moved.agent == "lab-1-dev"
    assert moved.request_id == "lab-1-dev:help-move:0100"
    assert moved.fields == {"help_id": target.id, "reason": "cannot-help", "next_help_id": FIRST}


def test_should_point_the_helper_item_at_the_request_when_the_step_opens():
    # Arrange
    target = step_item

    # Act
    item = target("lab-1-dev", "lab-1-validator", FIRST, "help waits", NOW)

    # Assert
    assert item.kind == "inbox.item"
    assert item.agent == "lab-1-dev"
    assert item.request_id == f"lab-1-dev:help-item:{FIRST}:lab-1-validator"
    assert item.fields == {
        "to": "lab-1-validator",
        "item": "help",
        "ref": FIRST,
        "summary": "help waits",
    }


def test_should_collapse_and_cut_a_summary_when_the_words_are_long():
    # Arrange
    target = summary

    # Act
    line = target("a  b\nc " + "x" * 300)

    # Assert
    assert line.startswith("a b c ")
    assert len(line) == 200


def test_should_name_the_lab_channel_and_the_other_agent_when_the_caller_is_a_lab_agent():
    # Arrange
    target = lab_general_channel

    # Act
    channel, partner, shared = target("lab-3-dev"), lab_partner("lab-3-dev"), target("po")

    # Assert
    assert channel == "lab-3-general"
    assert partner == "lab-3-validator"
    assert shared is None


def test_should_keep_the_five_fields_and_no_parent_when_the_first_request_opens():
    # Arrange
    fields = {
        "blocked": "b",
        "tried": "t",
        "looked": ["l"],
        "options": ["o"],
        "recommendation": "r",
    }

    # Act
    opened = open_record("po", HelpStep.DELIVERY_MANAGER, ("delivery-manager",), fields, NOW, "po:help:1")

    # Assert
    assert opened.agent == "po"
    assert opened.request_id == "po:help:1"
    assert opened.fields == {"step": "delivery-manager", "helpers": ["delivery-manager"], **fields}
    assert HELP_LOG == "help/requests.jsonl"
