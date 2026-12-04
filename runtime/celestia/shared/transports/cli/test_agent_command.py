import io
import json
import os
import threading
import time

import pytest

from celestia.shared.domain.rules.agent_commands import COMMANDS, METHODS
from celestia.shared.transports.cli import agent_command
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


class FlagStream:
    """A stream a flags call must never touch: any method call fails the test."""

    def __init__(self, stream):
        self._stream = stream

    def isatty(self):
        raise AssertionError("a call with flags must not touch stdin")

    def fileno(self):
        raise AssertionError("a call with flags must not touch stdin")

    def read(self, *arguments):
        raise AssertionError("a call with flags must not read stdin")


class Descriptor:
    """A stream over a bare descriptor, for a descriptor that `open()` refuses."""

    def __init__(self, descriptor):
        self._descriptor = descriptor

    def isatty(self):
        return False

    def fileno(self):
        return self._descriptor


def _with_writer(payload):
    """The read end of a pipe a daemon thread fills with `payload`, and that thread."""
    read_fd, write_fd = os.pipe()

    def run():
        with os.fdopen(write_fd, "wb") as target:
            target.write(payload)

    writer = threading.Thread(target=run, daemon=True)
    writer.start()
    return read_fd, writer


def _with_paused_writer(chunks, pause):
    """The read end of a pipe a daemon thread fills chunk by chunk, pausing between them."""
    read_fd, write_fd = os.pipe()

    def run():
        with os.fdopen(write_fd, "wb") as target:
            for index, chunk in enumerate(chunks):
                target.write(chunk)
                target.flush()
                if index < len(chunks) - 1:
                    time.sleep(pause)

    writer = threading.Thread(target=run, daemon=True)
    writer.start()
    return read_fd, writer


def _padded_object(size):
    """One valid input object padded with spaces to exactly `size` bytes."""
    body = b'{"record": "diary"}'
    return body + b" " * (size - len(body))


def _answered_within(call, seconds):
    """Run `call` in a daemon thread and fail when it has not answered within `seconds`."""
    outcome = {}

    def run():
        try:
            outcome["value"] = call()
        except (InputError, AssertionError) as error:  # the test reports the call's own failure
            outcome["error"] = error

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(seconds)
    assert not worker.is_alive(), f"the call did not answer within {seconds} seconds"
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


def test_should_leave_the_pipe_unread_when_the_call_has_flags():
    # Arrange
    read_fd, write_fd = os.pipe()
    payload = b'{"record": "memory", "n": 2}'
    os.write(write_fd, payload)
    os.close(write_fd)
    stream = os.fdopen(read_fd, "rb", buffering=0)

    try:
        # Act
        params = params_from(RECORDS_TAIL, ["records", "tail", "--record", "diary"], stream)
        remaining = os.read(read_fd, len(payload) + 1)
    finally:
        stream.close()

    # Assert
    assert params == {"record": "diary"}
    assert remaining == payload


def test_should_read_the_object_when_the_pipe_writer_writes_after_the_reader_opens():
    # Arrange
    read_fd, write_fd = os.pipe()
    stream = os.fdopen(read_fd, "r")

    def write_late():
        time.sleep(0.05)
        with os.fdopen(write_fd, "wb") as target:
            target.write(b'{"record": "diary"}')

    writer = threading.Thread(target=write_late, daemon=True)
    writer.start()
    try:
        # Act
        params = params_from(RECORDS_TAIL, ["records", "tail"], stream)
    finally:
        stream.close()
        writer.join(2)

    # Assert
    assert params == {"record": "diary"}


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


def test_should_parse_the_object_when_the_pipe_carries_more_than_one_pipe_buffer():
    # Arrange
    payload = json.dumps({"record": "diary", "agent_id": "x" * (100 * 1024)}).encode("utf-8")
    read_fd, writer = _with_writer(payload)

    # Act
    with os.fdopen(read_fd, "r") as source:
        params = params_from(RECORDS_TAIL, ["records", "tail"], source)
    writer.join(2)

    # Assert
    assert params["record"] == "diary"
    assert len(params["agent_id"]) == 100 * 1024


def test_should_parse_the_object_when_the_writer_pauses_before_the_second_half():
    # Arrange
    payload = json.dumps({"record": "diary", "agent_id": "x" * (100 * 1024)}).encode("utf-8")
    half = len(payload) // 2
    read_fd, writer = _with_paused_writer([payload[:half], payload[half:]], 0.15)

    # Act
    with os.fdopen(read_fd, "r") as source:
        params = params_from(RECORDS_TAIL, ["records", "tail"], source)
    writer.join(2)

    # Assert
    assert params["record"] == "diary"
    assert len(params["agent_id"]) == 100 * 1024


def test_should_parse_the_object_when_the_pipe_carries_the_stdin_limit():
    # Arrange
    payload = _padded_object(1024 * 1024)
    read_fd, writer = _with_writer(payload)

    # Act
    with os.fdopen(read_fd, "r") as source:
        params = params_from(RECORDS_TAIL, ["records", "tail"], source)
    writer.join(2)

    # Assert
    assert params == {"record": "diary"}


def test_should_parse_the_object_when_the_pipe_carries_one_byte_less_than_the_stdin_limit():
    # Arrange
    payload = _padded_object(1024 * 1024 - 1)
    read_fd, writer = _with_writer(payload)

    # Act
    with os.fdopen(read_fd, "r") as source:
        params = params_from(RECORDS_TAIL, ["records", "tail"], source)
    writer.join(2)

    # Assert
    assert params == {"record": "diary"}


def test_should_refuse_a_pipe_input_larger_than_the_stdin_limit():
    # Arrange
    payload = _padded_object(1024 * 1024 + 1)
    read_fd, writer = _with_writer(payload)
    source = os.fdopen(read_fd, "r")

    try:
        # Act
        act = lambda: object_on_stdin(source, "records tail")

        # Assert
        with pytest.raises(InputError) as raised:
            act()
        assert raised.value.args[0] == (
            "The records tail input is larger than the stdin limit of 1048576 bytes"
        )
    finally:
        source.close()
        writer.join(2)


def test_should_parse_a_regular_file_at_the_stdin_limit(tmp_path):
    # Arrange
    path = tmp_path / "input.json"
    path.write_bytes(_padded_object(1024 * 1024))

    # Act
    with path.open(encoding="utf-8") as source:
        params = params_from(RECORDS_TAIL, ["records", "tail"], source)

    # Assert
    assert params == {"record": "diary"}


def test_should_refuse_a_regular_file_larger_than_the_stdin_limit(tmp_path):
    # Arrange
    path = tmp_path / "input.json"
    path.write_bytes(_padded_object(2 * 1024 * 1024))

    # Act
    with path.open(encoding="utf-8") as source:
        act = lambda: object_on_stdin(source, "records tail")

        # Assert
        with pytest.raises(InputError) as raised:
            act()
    assert raised.value.args[0] == ("The records tail input is larger than the stdin limit of 1048576 bytes")


def test_should_end_the_drain_when_the_total_wait_expires(monkeypatch):
    # Arrange
    monkeypatch.setattr(agent_command, "STDIN_TOTAL_WAIT", 0.05)
    stop = threading.Event()
    read_fd, write_fd = os.pipe()

    def drip():
        try:
            while not stop.is_set():
                os.write(write_fd, b"x")
                time.sleep(0.01)
        except OSError:
            pass

    writer = threading.Thread(target=drip, daemon=True)
    writer.start()
    stream = os.fdopen(read_fd, "r")

    try:
        # Act
        outcome = _answered_within(lambda: object_on_stdin(stream, "records tail"), 1)
    finally:
        stop.set()
        writer.join(2)
        stream.close()
        os.close(write_fd)

    # Assert
    assert isinstance(outcome.get("error"), InputError)
    assert outcome["error"].args[0] == "The records tail input ended before the object was complete"


def test_should_decode_a_pipe_with_the_stream_encoding():
    # Arrange
    payload = '{"record": "diary", "agent_id": "café"}'.encode("latin-1")
    read_fd, writer = _with_writer(payload)

    # Act
    with os.fdopen(read_fd, "r", encoding="latin-1") as source:
        params = params_from(RECORDS_TAIL, ["records", "tail"], source)
    writer.join(2)

    # Assert
    assert params == {"record": "diary", "agent_id": "café"}


def test_should_return_no_object_when_stdin_is_a_directory(tmp_path):
    # Arrange
    descriptor = os.open(tmp_path, os.O_RDONLY)
    source = Descriptor(descriptor)

    try:
        # Act
        document = object_on_stdin(source, "records tail")
    finally:
        os.close(descriptor)

    # Assert
    assert document is None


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
        assert raised.value.args[0] == "The records tail input ended before the object was complete"
    finally:
        stream.close()
        os.close(write_fd)


def test_should_refuse_a_complete_stream_as_not_json_when_no_flag_is_given():
    # Arrange
    source = io.StringIO("not json")

    # Act
    act = lambda: object_on_stdin(source, "records tail")

    # Assert
    with pytest.raises(InputError) as raised:
        act()
    assert raised.value.args[0] == "The records tail input is not JSON"
    assert "ended before the object was complete" not in raised.value.args[0]


def test_should_answer_within_two_seconds_when_a_call_has_flags_and_an_open_silent_socket():
    # Arrange
    read_fd, write_fd = os.pipe()
    stream = os.fdopen(read_fd, "r")
    source = FlagStream(stream)

    try:
        # Act
        outcome = _answered_within(
            lambda: params_from(RECORDS_TAIL, ["records", "tail", "--record", "diary"], source), 2
        )
    finally:
        stream.close()
        os.close(write_fd)

    # Assert
    assert outcome["value"] == {"record": "diary"}


def test_should_refuse_within_two_seconds_when_an_open_socket_holds_half_an_object():
    # Arrange
    read_fd, write_fd = os.pipe()
    os.write(write_fd, b'{"record"')
    stream = os.fdopen(read_fd, "r")

    try:
        # Act
        outcome = _answered_within(lambda: object_on_stdin(stream, "records tail"), 2)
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
