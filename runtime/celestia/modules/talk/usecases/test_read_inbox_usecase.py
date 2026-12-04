import fcntl
import json
from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.talk.models.requests.read_inbox_request import ReadInboxRequest
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
LOG = inbox_log("lab-1-dev")


class FakeJournal:
    def note(self, path):
        pass


def _repository(factory_root, lock_wait=timedelta(seconds=1)):
    return JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: NOW, lock_wait)


def _item(repository, name, summary="Sucrose answered your question.", detail=None):
    fields = {
        "to": "lab-1-dev",
        "item": "help-reply",
        "ref": "0199a6f0-0100-7000-8000-000000000100",
        "summary": summary,
    }
    if detail is not None:
        fields["detail"] = detail
    request_id = f"lab-1-validator:inbox:{name}"
    return repository.append(LOG, Record.create("lab-1-validator", "inbox.item", request_id, fields, NOW))


def test_should_return_both_items_and_ack_them_once_when_two_wait(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    first, second = _item(records, "help-1"), _item(records, "help-2")
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    assert [(item.id, item.item) for item in result.items] == [
        (first.id, "help-reply"),
        (second.id, "help-reply"),
    ]
    assert result.message == "Done"
    acked = records.records(LOG)[-1]
    assert (acked.kind, acked.request_id) == ("inbox.acked", f"lab-1-dev:inbox-ack:{first.id}:2")
    assert acked.fields["items"] == [first.id, second.id]


def test_should_answer_nothing_waiting_and_write_no_ack_when_every_item_was_taken(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _item(records, "help-1")
    target = ReadInboxUseCase(records, lambda: NOW)
    target.execute(ReadInboxRequest("lab-1-dev"))
    lines = len((tmp_path / LOG).read_text().splitlines())

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    assert (result.items, result.message) == ((), "Nothing waiting")
    assert len((tmp_path / LOG).read_text().splitlines()) == lines


def test_should_reuse_the_ack_request_id_when_the_first_ack_was_lost(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    item = _item(records, "help-1")
    ReadInboxUseCase(records, lambda: NOW).execute(ReadInboxRequest("lab-1-dev"))
    log = tmp_path / LOG
    kept = [line for line in log.read_text().splitlines() if '"kind":"inbox.acked"' not in line]
    log.write_text("\n".join(kept) + "\n")
    target = ReadInboxUseCase(_repository(tmp_path), lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    assert [found.id for found in result.items] == [item.id]
    acked = [json.loads(line) for line in log.read_text().splitlines()]
    assert [line["request_id"] for line in acked if line["kind"] == "inbox.acked"] == [
        f"lab-1-dev:inbox-ack:{item.id}:1"
    ]


def test_should_ack_a_grown_set_under_its_own_id_when_the_first_ack_was_lost(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    first = _item(records, "help-1")
    ReadInboxUseCase(records, lambda: NOW).execute(ReadInboxRequest("lab-1-dev"))
    log = tmp_path / LOG
    kept = [line for line in log.read_text().splitlines() if '"kind":"inbox.acked"' not in line]
    log.write_text("\n".join(kept) + "\n")
    second = _item(records, "help-2")
    target = ReadInboxUseCase(_repository(tmp_path), lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    assert [found.id for found in result.items] == [first.id, second.id]
    acked = [json.loads(line) for line in log.read_text().splitlines()]
    assert [line["request_id"] for line in acked if line["kind"] == "inbox.acked"] == [
        f"lab-1-dev:inbox-ack:{first.id}:2"
    ]


def test_should_ack_only_what_waits_when_an_earlier_read_took_one_item(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    first, second = _item(records, "help-1"), _item(records, "help-2")
    records.append(
        LOG,
        Record.create("lab-1-dev", "inbox.acked", "lab-1-dev:inbox-ack:earlier", {"items": [first.id]}, NOW),
    )
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    assert [item.id for item in result.items] == [second.id]


def test_should_answer_the_users_words_in_text_when_a_reply_item_waits(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    words = "yes, approve the merge"
    fields = {
        "to": "lab-1-dev",
        "item": "user-reply",
        "ref": "https://github.com/acme/shop/issues/44#issuecomment-9",
        "summary": "The User replied on Escalation issue 44.",
        "text": words,
    }
    records.append(LOG, Record.create("runner", "inbox.item", "runner:user-reply:9", fields, NOW))
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    [item] = result.items
    assert (item.text, item.ref) == (words, fields["ref"])
    assert item.to_data()["text"] == words


def test_should_leave_text_out_of_the_answer_when_the_item_holds_no_words(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _item(records, "help-1")
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    [item] = result.items
    assert item.text is None
    assert "text" not in item.to_data()


def test_should_refuse_with_cf301_when_the_inbox_file_stays_locked(tmp_path):
    # Arrange
    records = _repository(tmp_path, lock_wait=timedelta(milliseconds=10))
    _item(records, "help-1")
    lock = tmp_path / LOG
    holder = lock.open("ab")
    fcntl.flock(holder, fcntl.LOCK_EX)
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    act = lambda: target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.LOCK_TIMEOUT
    holder.close()


def test_should_return_the_detail_when_a_dm_item_carries_one(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    detail = "3 tests failed\nE   assert 1 == 2"
    _item(records, "review-blocked", detail=detail)
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    [item] = result.to_data()["items"]
    assert (item["item"], item["detail"]) == ("help-reply", detail)


def test_should_leave_the_detail_out_when_the_item_holds_none(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    _item(records, "help-1")
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev"))

    # Assert
    [item] = result.to_data()["items"]
    assert "detail" not in item
