from celestia.modules.delivery.commands.announce_retro_command import AnnounceRetroCommand
from celestia.modules.delivery.commands.handlers.announce_retro_handler import AnnounceRetroHandler

COMMAND = AnnounceRetroCommand("6-2", "merged")


class StubAnnounce:
    """The use case as the handler sees it: it records each command it is given."""

    def __init__(self, error: Exception | None = None) -> None:
        self.commands = []
        self.error = error

    def execute(self, command):
        self.commands.append(command)
        if self.error is not None:
            raise self.error


def test_should_run_the_use_case_when_the_retro_command_arrives():
    # Arrange
    announce = StubAnnounce()
    target = AnnounceRetroHandler(announce)

    # Act
    target.execute(COMMAND)

    # Assert
    assert announce.commands == [COMMAND]


def test_should_answer_the_retro_command_type_when_the_bus_registers_the_handler():
    # Arrange
    target = AnnounceRetroHandler

    # Act
    command_type = target.command_type

    # Assert
    assert command_type is AnnounceRetroCommand
