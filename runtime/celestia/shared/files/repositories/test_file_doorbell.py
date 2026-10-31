import pytest

from celestia.shared.files.repositories.file_doorbell import FileDoorbell
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

FIRST = "[factory-wake id=w-1] New work is waiting. Run `celestia inbox`. Do not reply to this message."
SECOND = "[factory-wake id=w-2] New work is waiting. Run `celestia inbox`. Do not reply to this message."


def test_should_append_one_line_per_ring_when_the_bell_is_rung(tmp_path):
    # Arrange
    target = FileDoorbell(tmp_path / "doorbell")

    # Act
    target.ring("review-lead", FIRST)
    target.ring("review-lead", SECOND)

    # Assert
    assert (tmp_path / "doorbell" / "review-lead.bell").read_text().splitlines() == [FIRST, SECOND]


def test_should_keep_one_bell_per_agent_when_two_agents_are_rung(tmp_path):
    # Arrange
    target = FileDoorbell(tmp_path)

    # Act
    target.ring("po", FIRST)
    target.ring("architect", SECOND)

    # Assert
    assert target.last_line("po") == FIRST
    assert target.last_line("architect") == SECOND


def test_should_answer_no_line_when_the_agent_has_no_bell(tmp_path):
    # Arrange
    target = FileDoorbell(tmp_path)

    # Act
    result = target.last_line("po")

    # Assert
    assert result is None


def test_should_answer_no_line_when_the_bell_holds_no_text(tmp_path):
    # Arrange
    target = FileDoorbell(tmp_path)
    (tmp_path / "po.bell").write_text("\n\n")

    # Act
    result = target.last_line("po")

    # Assert
    assert result is None


def test_should_answer_no_line_when_the_bell_cannot_be_read(tmp_path):
    # Arrange
    target = FileDoorbell(tmp_path)
    (tmp_path / "po.bell").mkdir()

    # Act
    result = target.last_line("po")

    # Assert
    assert result is None


def test_should_answer_no_line_when_the_bell_is_not_utf8(tmp_path):
    # Arrange
    target = FileDoorbell(tmp_path)
    (tmp_path / "po.bell").write_bytes(b"\xff\xfe not a bell")

    # Act
    result = target.last_line("po")

    # Assert
    assert result is None


@pytest.mark.parametrize("agent_id", ["", "../po", ".hidden"])
def test_should_refuse_with_cf101_when_the_agent_id_is_not_one(tmp_path, agent_id):
    # Arrange
    target = FileDoorbell(tmp_path)

    # Act
    act = lambda: target.ring(agent_id, FIRST)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
