from dataclasses import dataclass

import pytest

from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class Ping(Command):
    text: str


@dataclass(frozen=True)
class Other(Command):
    pass


def test_should_run_the_registered_handler_and_return_its_result_when_a_command_is_executed():
    # Arrange
    target = CommandBus()
    target.register(Ping, lambda command: command.text.upper())

    # Act
    result = target.execute(Ping("hi"))

    # Assert
    assert result == "HI"


def test_should_raise_lookup_error_when_the_command_has_no_handler():
    # Arrange
    target = CommandBus()
    target.register(Ping, lambda command: None)

    # Act
    act = lambda: target.execute(Other())

    # Assert
    with pytest.raises(LookupError):
        act()


def test_should_refuse_a_second_handler_when_the_command_type_is_registered():
    # Arrange
    target = CommandBus()
    target.register(Ping, lambda command: None)

    # Act
    act = lambda: target.register(Ping, lambda command: None)

    # Assert
    with pytest.raises(ValueError):
        act()
