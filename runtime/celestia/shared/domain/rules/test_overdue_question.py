from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.obligation import Obligation
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.overdue_question import (
    DETAILS_CHARS,
    ITEM_WORDS,
    RUN_STATES,
    STEPS_SHOWN,
    LateStep,
    People,
    owner_question,
)

NOW = datetime(2026, 12, 6, 2, 51, tzinfo=UTC)
RECORD_ID = "01a24939-546a-76a7-8299-9057865b81a1"
DEV = "lab-1-dev"


def _row(key: str, item_kind: str | None = None) -> Obligation:
    return Obligation(key, DEV, RECORD_ID, NOW, NOW, item_kind=item_kind)


@pytest.mark.parametrize("state", [*RUN_STATES, "parked"])
def test_should_say_the_task_in_words_when_a_run_row_is_late(state):
    # Arrange
    late = [LateStep(_row(f"run:shop.1:{state}:{RECORD_ID}"))]

    # Act
    question = owner_question(DEV, late, People(()), None, None, 3, 30)

    # Assert
    shown = f"{question.work} {question.context} {question.question} {question.recommendation}"
    assert RECORD_ID not in shown
    assert DEV not in shown
    assert "shop.1" not in shown
    assert 1 <= question.current_step <= len(question.steps)
    assert RECORD_ID in question.details


@pytest.mark.parametrize("kind", ["message", "notice", *ITEM_WORDS])
def test_should_use_general_words_when_the_story_and_the_message_are_not_found(kind):
    # Arrange
    late = [LateStep(_row(f"item:{RECORD_ID}", kind))]

    # Act
    question = owner_question(DEV, late, People(()), None, None, 0, 0)

    # Assert
    assert "the dev agent" in question.context.lower()
    assert RECORD_ID not in question.context
    assert "None" not in question.context + question.work


def test_should_name_no_id_when_the_agent_is_in_no_registry():
    # Arrange
    target = People((make_session("po", Role.PO, "sid", 1, display_name="Zhongli"),))

    # Act
    names = [target.introduction("po"), target.name(DEV), target.name("someone-else")]

    # Assert
    assert names == ["Zhongli, the PO (plans the work),", "the Dev Agent", "an Agent"]


def test_should_stay_inside_the_field_limits_when_very_many_steps_are_late():
    # Arrange
    late = [LateStep(_row(f"item:{RECORD_ID}", "message"), "A title", DEV, "word " * 400)] * 200

    # Act
    question = owner_question(DEV, late, People(()), None, None, 3, 30)

    # Assert
    assert f"{200 - STEPS_SHOWN} more late steps." in question.context
    assert len(question.details) <= DETAILS_CHARS
    assert len(question.context) <= 20_000


def test_should_keep_ordinary_words_when_they_are_also_agent_ids():
    # Arrange
    sessions = (
        make_session("po", Role.PO, "sid", 1, display_name="Zhongli"),
        make_session("delivery-manager", Role.DELIVERY_MANAGER, "sid-2", 2, display_name="Nahida"),
    )
    target = People(sessions)

    # Act
    quote = target.quote("ask the architect or the po, then delivery-manager")

    # Assert
    assert quote == "ask the architect or the po, then Nahida"
