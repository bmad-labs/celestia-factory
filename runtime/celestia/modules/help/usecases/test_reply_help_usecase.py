from datetime import UTC, datetime

import pytest

from celestia.modules.clocks.models.requests.advance_help_clocks_request import AdvanceHelpClocksRequest
from celestia.modules.clocks.usecases.advance_help_clocks_usecase import AdvanceHelpClocksUseCase
from celestia.modules.help.models.requests.open_help_request import OpenHelpRequest
from celestia.modules.help.models.requests.reply_help_request import ReplyHelpRequest
from celestia.modules.help.usecases.fakes import FakeClock, repository
from celestia.modules.help.usecases.open_help_usecase import OpenHelpUseCase
from celestia.modules.help.usecases.reply_help_usecase import ReplyHelpUseCase
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.enums.help_step import HelpStep
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.help_ladder import HELP_LOG, open_record, requests_from
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
VALIDATOR = Caller("lab-1-validator", Role.VALIDATOR, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _bus(log):
    bus = CommandBus()
    bus.register(WakeAgentCommand, lambda command: log.append(command.agent_id))
    return bus


def _opened(records, caller=DEV, request_id="lab-1-dev:help:0001", **changes):
    params = {
        "request_id": request_id,
        "blocked": "The e2e test cannot log in.",
        "tried": "Seeded users; all get 401.",
        "looked": ["architecture §5: no seed user named"],
        "options": ["Create a seed user"],
        "recommendation": "Use the validator's seed user.",
    }
    use_case = OpenHelpUseCase(records, CommandBus(), lambda: NOW)
    return use_case.execute(OpenHelpRequest.from_params(params | changes, caller)).help_id


def _reply(**changes):
    params = {
        "request_id": "lab-1-validator:reply:0001",
        "help_id": "0199a6f0-0100-7000-8000-000000000100",
        "reply": "answer",
        "text": "Use the validator's seed user.",
    }
    return params | changes


def test_should_close_the_request_as_answered_and_ring_the_requester_when_a_helper_answers(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _opened(records)
    woken = []
    target = ReplyHelpUseCase(records, _bus(woken), lambda: None, lambda: NOW)

    # Act
    result = target.execute(ReplyHelpRequest.from_params(_reply(help_id=help_id), VALIDATOR))

    # Assert
    [request] = requests_from(records.records(HELP_LOG))
    assert request.status == "answered"
    [reply] = request.replies
    assert reply.fields == {
        "help_id": help_id,
        "reply": "answer",
        "text": "Use the validator's seed user.",
    }
    assert result.to_data() == {"record_id": reply.id}
    [item] = records.records(inbox_log("lab-1-dev"))
    assert item.fields["item"] == "help-reply"
    assert item.fields["ref"] == help_id
    assert item.agent == "lab-1-validator"
    assert woken == ["lab-1-dev"]


def test_should_keep_the_request_open_and_extend_its_clock_when_a_helper_asks_for_minutes(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _opened(records)
    target = ReplyHelpUseCase(records, _bus([]), lambda: None, lambda: NOW)

    # Act
    target.execute(
        ReplyHelpRequest.from_params(
            _reply(help_id=help_id, reply="wait", text="Checking with the Architect.", wait_minutes=10),
            VALIDATOR,
        )
    )

    # Assert
    [request] = requests_from(records.records(HELP_LOG))
    assert request.is_open
    assert request.deadline_length.total_seconds() == 600
    assert request.wait_reply.fields["wait_minutes"] == 10


def test_should_refuse_an_unknown_help_request_when_no_record_has_that_id(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    target = ReplyHelpUseCase(records, _bus([]), lambda: None, lambda: NOW)

    # Act
    act = lambda: target.execute(ReplyHelpRequest.from_params(_reply(), VALIDATOR))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_refuse_an_agent_that_is_not_a_helper_when_it_answers(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _opened(records)
    target = ReplyHelpUseCase(records, _bus([]), lambda: None, lambda: NOW)

    # Act
    act = lambda: target.execute(ReplyHelpRequest.from_params(_reply(help_id=help_id), PO))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED


def test_should_refuse_a_second_answer_when_the_request_already_closed(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _opened(records)
    target = ReplyHelpUseCase(records, _bus([]), lambda: None, lambda: NOW)
    target.execute(ReplyHelpRequest.from_params(_reply(help_id=help_id), VALIDATOR))

    # Act
    act = lambda: target.execute(
        ReplyHelpRequest.from_params(
            _reply(request_id="lab-1-validator:reply:0002", help_id=help_id), VALIDATOR
        )
    )

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID


def test_should_deliver_a_second_helpers_answer_when_another_helper_answered_first(tmp_path):
    # Arrange: the live handoff, where the Lab partner answered and deferred to the Delivery Manager.
    records = repository(tmp_path, NOW)
    opened = open_record(
        DEV.agent_id,
        HelpStep.LAB,
        (VALIDATOR.agent_id, DM.agent_id),
        {
            "blocked": "The e2e test cannot log in.",
            "tried": "Seeded users; all get 401.",
            "looked": ["architecture §5: no seed user named"],
            "options": ["Create a seed user"],
            "recommendation": "Use the validator's seed user.",
        },
        NOW,
        "lab-1-dev:help:0001",
    )
    records.append(HELP_LOG, opened)
    woken = []
    target = ReplyHelpUseCase(records, _bus(woken), lambda: None, lambda: NOW)
    target.execute(
        ReplyHelpRequest.from_params(
            _reply(request_id="lab-1-validator:reply:0001", help_id=opened.id), VALIDATOR
        )
    )

    # Act
    answer = target.execute(
        ReplyHelpRequest.from_params(
            _reply(request_id="delivery-manager:reply:0001", help_id=opened.id, text="Take option B."), DM
        )
    )

    # Assert
    [request] = requests_from(records.records(HELP_LOG))
    assert request.status == "answered"
    assert [reply.agent for reply in request.replies] == [VALIDATOR.agent_id, DM.agent_id]
    assert len(records.records(inbox_log(DEV.agent_id))) == 2
    assert woken == [DEV.agent_id, DEV.agent_id]
    assert answer.to_data()["record_id"]


def test_should_refuse_a_second_answer_from_the_same_helper_when_it_already_answered(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _opened(records)
    target = ReplyHelpUseCase(records, _bus([]), lambda: None, lambda: NOW)
    target.execute(ReplyHelpRequest.from_params(_reply(help_id=help_id), VALIDATOR))

    # Act
    act = lambda: target.execute(
        ReplyHelpRequest.from_params(
            _reply(request_id="lab-1-validator:reply:0002", help_id=help_id), VALIDATOR
        )
    )

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STATE_MOVE_INVALID


def test_should_answer_the_first_reply_again_when_the_same_request_id_retries(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _opened(records)
    woken = []
    target = ReplyHelpUseCase(records, _bus(woken), lambda: None, lambda: NOW)
    request = ReplyHelpRequest.from_params(_reply(help_id=help_id), VALIDATOR)

    # Act
    first = target.execute(request)
    again = target.execute(request)

    # Assert
    assert again.to_data() == first.to_data()
    assert len(requests_from(records.records(HELP_LOG))[0].replies) == 1
    assert len(records.records(inbox_log("lab-1-dev"))) == 1
    assert woken == ["lab-1-dev"]


def test_should_refuse_a_reused_request_id_with_other_words_when_the_reply_retries(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _opened(records)
    target = ReplyHelpUseCase(records, _bus([]), lambda: None, lambda: NOW)
    target.execute(ReplyHelpRequest.from_params(_reply(help_id=help_id), VALIDATOR))

    # Act
    act = lambda: target.execute(
        ReplyHelpRequest.from_params(_reply(help_id=help_id, text="Other words"), VALIDATOR)
    )

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED


def test_should_let_a_routing_agent_answer_when_the_dm_routed_a_higher_step(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    reviewer = Caller("review-lead", Role.REVIEW_LEAD, None)
    help_id = _opened(records, reviewer, request_id="review-lead:help:0001")
    target = ReplyHelpUseCase(records, _bus([]), lambda: None, lambda: NOW)
    params = {
        "request_id": "architect:reply:0001",
        "help_id": help_id,
        "reply": "answer",
        "text": "Use one shared fixture.",
    }

    # Act
    result = target.execute(ReplyHelpRequest.from_params(params, Caller("architect", Role.ARCHITECT, None)))

    # Assert
    assert result.record_id
    assert requests_from(records.records(HELP_LOG))[0].status == "answered"


def _clock_run(records, bus):
    """The step clock at the time of the request, so only a `cannot-help` reply can move a step."""
    clocks = AdvanceHelpClocksUseCase(records, bus, FakeClock(NOW))
    return lambda: clocks.execute(AdvanceHelpClocksRequest())


def test_should_ask_the_delivery_manager_at_once_when_the_lab_mate_cannot_help(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _opened(records)
    woken = []
    bus = _bus(woken)
    target = ReplyHelpUseCase(records, bus, _clock_run(records, bus), lambda: NOW)
    request = ReplyHelpRequest.from_params(
        _reply(help_id=help_id, reply="cannot-help", text="I cannot create a user."), VALIDATOR
    )

    # Act
    first = target.execute(request)
    again = target.execute(request)

    # Assert
    lab, manager = requests_from(records.records(HELP_LOG))
    assert (lab.status, lab.moved_up.fields["reason"]) == ("moved-up", "cannot-help")
    assert (manager.step, manager.helpers, manager.parent_id) == (
        HelpStep.DELIVERY_MANAGER,
        ("delivery-manager",),
        help_id,
    )
    assert manager.is_open
    assert woken == ["lab-1-dev", "delivery-manager"]
    [told] = records.records(inbox_log("lab-1-dev"))
    assert "cannot help; your Help Request moved up" in told.fields["summary"]
    assert first.to_data() == again.to_data()


def test_should_tell_the_delivery_manager_to_ask_the_user_when_no_one_can_help_at_higher(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    opened = records.append(
        HELP_LOG,
        open_record(
            "lab-1-dev",
            HelpStep.HIGHER,
            ("delivery-manager",),
            {"blocked": "b", "tried": "t", "looked": ["l"], "options": ["o"], "recommendation": "r"},
            NOW,
            "lab-1-dev:help:0009",
        ),
    )
    bus = _bus([])
    target = ReplyHelpUseCase(records, bus, _clock_run(records, bus), lambda: NOW)

    # Act
    target.execute(ReplyHelpRequest.from_params(_reply(help_id=opened.id, reply="cannot-help"), PO))

    # Assert
    [request] = requests_from(records.records(HELP_LOG))
    [notice] = records.records(inbox_log("delivery-manager"))
    assert request.status == "moved-up"
    assert "ask the User as one Escalation" in notice.fields["summary"]


def test_should_keep_the_reply_and_let_the_loop_move_the_request_when_the_move_fails(tmp_path):
    # Arrange
    records = repository(tmp_path, NOW)
    help_id = _opened(records)

    def broken():
        raise FactoryError(ErrorCode.UNKNOWN, "the record file stayed locked")

    target = ReplyHelpUseCase(records, _bus([]), broken, lambda: NOW)
    request = ReplyHelpRequest.from_params(_reply(help_id=help_id, reply="cannot-help"), VALIDATOR)

    # Act
    target.execute(request)
    waiting = requests_from(records.records(HELP_LOG))[0].status
    _clock_run(records, _bus([]))()

    # Assert
    assert waiting == "open"
    assert [found.status for found in requests_from(records.records(HELP_LOG))] == ["moved-up", "open"]
