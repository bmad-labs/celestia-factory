import io
import os
import threading

import pytest

from celestia.shared.domain.rules.agent_commands import COMMANDS, METHODS
from celestia.shared.transports.cli.agent_command import (
    InputError,
    help_text,
    object_on_stdin,
    params_from,
    wants_help,
)

RECORDS_TAIL = METHODS["agent.records.tail"]
CHANNEL_POST = METHODS["agent.channel.post"]


class SilentStream:
    """An open stream with no data, like the socket Claude Code gives a command that holds `<`."""

    def __init__(self, stream):
        self._stream = stream
        self.read_calls = 0

    def isatty(self):
        return self._stream.isatty()

    def fileno(self):
        return self._stream.fileno()

    def read(self, *arguments):
        self.read_calls += 1
        raise AssertionError("a call with flags must not read stdin")


def _call_within_two_seconds(call):
    """Run `call` in a daemon thread and fail when it has not answered within 2 seconds."""
    outcome = {}

    def run():
        try:
            outcome["value"] = call()
        except (InputError, AssertionError) as error:  # the test reports the call's own failure
            outcome["error"] = error

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(2)
    assert not worker.is_alive(), "the call did not answer within 2 seconds"
    return outcome


def test_should_print_the_description_the_schema_and_the_errors_when_help_names_a_command():
    # Arrange
    command = RECORDS_TAIL

    # Act
    text = help_text(command)

    # Assert
    assert text.startswith("celestia records tail — agent.records.tail")
    assert "Read the last records of one record file." in text
    assert '"record"' in text
    assert "CF102" in text
    assert "--agent-id  string" in text


@pytest.mark.parametrize("command", COMMANDS)
def test_should_print_every_command_contract_when_help_runs_for_it(command):
    # Arrange
    name = command.command

    # Act
    text = help_text(command)

    # Assert
    assert name in text
    assert command.description in text
    assert "Input schema:" in text
    assert all(code in text for code, _ in command.errors)


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["records", "tail", "--help"], True),
        (["records", "tail", "-h"], True),
        (["records", "tail", "--record", "diary"], False),
    ],
)
def test_should_want_help_only_when_the_flag_follows_the_command_words(argv, expected):
    # Arrange
    words = argv

    # Act
    asked = wants_help(RECORDS_TAIL, words)

    # Assert
    assert asked is expected


def test_should_send_the_typed_flags_as_params_when_stdin_is_empty():
    # Arrange
    argv = ["records", "tail", "--record", "diary", "--agent-id", "lab-1-dev", "--n", "5"]

    # Act
    params = params_from(RECORDS_TAIL, argv, io.StringIO(""))

    # Assert
    assert params == {"record": "diary", "agent_id": "lab-1-dev", "n": 5}


def test_should_answer_with_flags_and_never_read_stdin_when_the_shell_gives_an_open_silent_socket():
    # Arrange
    read_fd, write_fd = os.pipe()  # the write end stays open: no data, no EOF, the shell's socket
    stream = os.fdopen(read_fd, "r")
    source = SilentStream(stream)
    argv = ["records", "tail", "--record", "diary"]

    try:
        # Act
        params = params_from(RECORDS_TAIL, argv, source)
    finally:
        stream.close()
        os.close(write_fd)

    # Assert
    assert params == {"record": "diary"}
    assert source.read_calls == 0


def test_should_send_the_stdin_object_when_the_call_has_no_flag():
    # Arrange
    argv = ["records", "tail"]
    stdin = io.StringIO('{"record": "memory", "n": 2}')

    # Act
    params = params_from(RECORDS_TAIL, argv, stdin)

    # Assert
    assert params == {"record": "memory", "n": 2}


def test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given():
    # Arrange
    argv = ["records", "tail", "--record", "diary", "--n", "5"]
    stdin = io.StringIO('{"record": "memory", "n": 2}')

    # Act
    params = params_from(RECORDS_TAIL, argv, stdin)

    # Assert
    assert params == {"record": "diary", "n": 5}


def test_should_return_no_object_when_stdin_is_open_and_holds_no_data():
    # Arrange
    read_fd, write_fd = os.pipe()  # the write end stays open: no data, no EOF, the shell's socket
    stream = os.fdopen(read_fd, "r")
    source = SilentStream(stream)

    try:
        # Act
        document = object_on_stdin(source, "records tail")
    finally:
        stream.close()
        os.close(write_fd)

    # Assert
    assert document is None
    assert source.read_calls == 0


def test_should_return_no_object_when_stdin_is_empty():
    # Arrange
    source = io.StringIO("")

    # Act
    document = object_on_stdin(source, "records tail")

    # Assert
    assert document is None


def test_should_return_no_object_when_stdin_is_closed():
    # Arrange
    source = io.StringIO("{}")
    source.close()

    # Act
    document = object_on_stdin(source, "records tail")

    # Assert
    assert document is None


def test_should_parse_the_object_when_stdin_is_a_regular_file(tmp_path):
    # Arrange
    path = tmp_path / "input.json"
    path.write_text('{"record": "diary"}', encoding="utf-8")

    # Act
    with path.open(encoding="utf-8") as source:
        params = params_from(RECORDS_TAIL, ["records", "tail"], source)

    # Assert
    assert params == {"record": "diary"}


def test_should_parse_the_object_when_a_pipe_carries_it_and_closes():
    # Arrange
    read_fd, write_fd = os.pipe()
    os.write(write_fd, b'{"record": "diary"}')
    os.close(write_fd)

    # Act
    with os.fdopen(read_fd, "r") as source:
        params = params_from(RECORDS_TAIL, ["records", "tail"], source)

    # Assert
    assert params == {"record": "diary"}


def test_should_refuse_a_prefix_when_an_open_socket_holds_half_an_object():
    # Arrange
    read_fd, write_fd = os.pipe()  # the write end stays open: the object is never finished
    os.write(write_fd, b'{"record"')
    stream = os.fdopen(read_fd, "r")

    try:
        # Act
        act = lambda: object_on_stdin(stream, "records tail")

        # Assert
        with pytest.raises(InputError) as raised:
            act()
        assert raised.value.args[0] == "The records tail input is not JSON"
    finally:
        stream.close()
        os.close(write_fd)


def test_should_answer_within_two_seconds_when_a_call_has_flags_and_an_open_silent_socket():
    # Arrange
    read_fd, write_fd = os.pipe()
    stream = os.fdopen(read_fd, "r")
    source = SilentStream(stream)

    try:
        # Act
        outcome = _call_within_two_seconds(
            lambda: params_from(RECORDS_TAIL, ["records", "tail", "--record", "diary"], source)
        )
    finally:
        stream.close()
        os.close(write_fd)

    # Assert
    assert outcome["value"] == {"record": "diary"}
    assert source.read_calls == 0


def test_should_refuse_within_two_seconds_when_an_open_socket_holds_half_an_object():
    # Arrange
    read_fd, write_fd = os.pipe()
    os.write(write_fd, b'{"record"')
    stream = os.fdopen(read_fd, "r")

    try:
        # Act
        outcome = _call_within_two_seconds(lambda: object_on_stdin(stream, "records tail"))
    finally:
        stream.close()
        os.close(write_fd)

    # Assert
    assert isinstance(outcome.get("error"), InputError)


def test_should_parse_a_json_list_flag_when_the_field_is_an_array():
    # Arrange
    argv = ["channel", "post", "--to", '["lab-1-dev"]', "--refs", '["docs/a.md"]']

    # Act
    params = params_from(CHANNEL_POST, argv, io.StringIO(""))

    # Assert
    assert params == {"to": ["lab-1-dev"], "refs": ["docs/a.md"]}


def test_should_take_a_value_after_the_equal_sign_when_the_flag_writes_it():
    # Arrange
    argv = ["records", "tail", "--record=diary"]

    # Act
    params = params_from(RECORDS_TAIL, argv, io.StringIO(""))

    # Assert
    assert params == {"record": "diary"}


def test_should_name_the_field_when_a_flag_is_not_in_the_schema():
    # Arrange
    argv = ["records", "tail", "--record-name", "diary"]

    # Act
    act = lambda: params_from(RECORDS_TAIL, argv, io.StringIO(""))

    # Assert
    with pytest.raises(InputError) as raised:
        act()
    assert "--record-name is not a field of celestia records tail" in raised.value.args[0]


def test_should_name_the_field_when_a_number_flag_holds_no_number():
    # Arrange
    argv = ["records", "tail", "--n", "five"]

    # Act
    act = lambda: params_from(RECORDS_TAIL, argv, io.StringIO(""))

    # Assert
    with pytest.raises(InputError) as raised:
        act()
    assert "--n must be a whole number" in raised.value.args[0]


def test_should_name_the_field_when_a_flag_has_no_value():
    # Arrange
    argv = ["records", "tail", "--record"]

    # Act
    act = lambda: params_from(RECORDS_TAIL, argv, io.StringIO(""))

    # Assert
    with pytest.raises(InputError) as raised:
        act()
    assert "--record needs a value" in raised.value.args[0]


def test_should_refuse_a_positional_word_when_the_command_takes_flags_only():
    # Arrange
    argv = ["records", "tail", "diary"]

    # Act
    act = lambda: params_from(RECORDS_TAIL, argv, io.StringIO(""))

    # Assert
    with pytest.raises(InputError) as raised:
        act()
    assert "diary is not a flag of celestia records tail" in raised.value.args[0]


def test_should_refuse_a_list_when_the_stdin_input_is_not_one_object():
    # Arrange
    source = io.StringIO("[1, 2]")

    # Act
    act = lambda: object_on_stdin(source, "records tail")

    # Assert
    with pytest.raises(InputError) as raised:
        act()
    assert raised.value.args[0] == "The records tail input must be one JSON object"


def test_should_read_nothing_when_stdin_is_a_terminal():
    # Arrange
    class Terminal(io.StringIO):
        def isatty(self):
            return True

        def read(self, *arguments):
            raise AssertionError("a terminal is not an input object")

    # Act
    params = object_on_stdin(Terminal(), "records tail")

    # Assert
    assert params is None
