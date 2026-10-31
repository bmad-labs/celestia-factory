import fcntl
import json
import os
import stat
from datetime import timedelta

import pytest

from celestia.shared.api.impl.spool_file_api import SpoolFileApi
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REPORT = {"method": "hook.alert", "params": {"rule": "gh-write"}}
OTHER = {"method": "hook.alert", "params": {"rule": "protected-path"}}


def _lines(path):
    return path.read_text(encoding="utf-8").splitlines()


def test_should_create_the_file_private_when_the_first_report_is_appended(tmp_path):
    # Arrange
    path = tmp_path / "spool" / "hooks.jsonl"
    target = SpoolFileApi(path)

    # Act
    target.append(REPORT)

    # Assert
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert _lines(path) == ['{"method":"hook.alert","params":{"rule":"gh-write"}}']


def test_should_append_one_line_per_report_in_order_when_two_are_appended(tmp_path):
    # Arrange
    path = tmp_path / "hooks.jsonl"
    target = SpoolFileApi(path)

    # Act
    target.append(REPORT)
    target.append(OTHER)

    # Assert
    assert [json.loads(line) for line in _lines(path)] == [REPORT, OTHER]


def test_should_return_every_report_and_empty_the_file_when_drained(tmp_path):
    # Arrange
    path = tmp_path / "hooks.jsonl"
    target = SpoolFileApi(path)
    target.append(REPORT)
    target.append(OTHER)

    # Act
    reports = target.drain()

    # Assert
    assert reports == [REPORT, OTHER]
    assert path.read_bytes() == b""


def test_should_answer_no_report_when_the_file_does_not_exist(tmp_path):
    # Arrange
    target = SpoolFileApi(tmp_path / "hooks.jsonl")

    # Act
    reports = target.drain()

    # Assert
    assert reports == []
    assert not (tmp_path / "hooks.jsonl").exists()


def test_should_keep_a_line_still_being_written_when_drained(tmp_path):
    # Arrange
    path = tmp_path / "hooks.jsonl"
    target = SpoolFileApi(path)
    target.append(REPORT)
    with path.open("ab") as file:
        file.write(b'{"method": "hook.alert", "params": {"rule": "gh-')

    # Act
    reports = target.drain()

    # Assert
    assert reports == [REPORT]
    assert path.read_bytes() == b'{"method": "hook.alert", "params": {"rule": "gh-'


def test_should_drop_a_complete_line_that_is_not_json_when_drained(tmp_path):
    # Arrange
    path = tmp_path / "hooks.jsonl"
    path.write_bytes(b"not json\n")
    target = SpoolFileApi(path)

    # Act
    reports = target.drain()

    # Assert
    assert reports == []
    assert path.read_bytes() == b""


def test_should_raise_cf301_when_another_process_holds_the_lock(tmp_path):
    # Arrange
    path = tmp_path / "hooks.jsonl"
    path.write_bytes(b"")
    held = os.open(path, os.O_RDWR)
    fcntl.flock(held, fcntl.LOCK_EX)
    target = SpoolFileApi(path, lock_wait=timedelta(milliseconds=50))

    # Act
    act = lambda: target.append(REPORT)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.LOCK_TIMEOUT
    os.close(held)
