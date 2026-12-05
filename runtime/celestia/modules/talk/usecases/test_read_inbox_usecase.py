import fcntl
import json
from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.talk.models.requests.read_inbox_request import ReadInboxRequest
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
LOG = inbox_log("lab-1-dev")
REVIEW_LEAD = "review-lead"
REVIEW_LOG = inbox_log(REVIEW_LEAD)
RESUMED = "be58a1b2-c3d4-4e5f-8a9b-0c1d2e3f4a5b"
EARLIER = "96ba0c1d-2e3f-4a5b-8c6d-7e8f9a0b1c2d"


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


def _session_started(records, session_id, when):
    fields = {
        "agent_id": REVIEW_LEAD,
        "session_id": session_id,
        "resumed": False,
        "display_name": "Neuvillette",
        "cwd": "/home/.celestia/acme-shop/work/review-lead",
        "model": "claude-sonnet-5-5",
        "effort": "high",
        "autocompact_window": 500000,
        "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
        "transcript": f"/home/.celestia/acme-shop/claude/projects/x/{session_id}.jsonl",
    }
    path = record_source("sessions", agent_id=REVIEW_LEAD)
    records.append(
        path, Record.create("runner", "session.started", f"runner:session:{session_id}", fields, when)
    )


def _shutdown_notice(records, request_id, session_id, when, summary="The Factory is stopping."):
    fields = {
        "to": REVIEW_LEAD,
        "item": "notice",
        "ref": "control.json",
        "summary": summary,
    }
    if session_id is not None:
        fields["session_id"] = session_id
    records.append(REVIEW_LOG, Record.create("runner", "inbox.item", request_id, fields, when))


def _dispatch(records, when):
    fields = {
        "to": REVIEW_LEAD,
        "item": "story-dispatch",
        "ref": "runs/9-1/state.jsonl",
        "summary": "Story 9.1 waits for review.",
    }
    return records.append(
        REVIEW_LOG, Record.create("runner", "inbox.item", "runner:dispatch:9-1", fields, when)
    )


def test_should_hide_and_ack_a_shutdown_notice_older_than_the_callers_latest_start_when_the_session_resumes(
    tmp_path,
):
    # Arrange
    records = _repository(tmp_path)
    day = datetime(2026, 12, 3, tzinfo=UTC)
    _session_started(records, RESUMED, day.replace(hour=8, minute=20))
    _shutdown_notice(records, "runner:notice:stop:96ba", EARLIER, day.replace(hour=8, minute=19, second=56))
    _shutdown_notice(records, "runner:notice:stop:be58", RESUMED, day.replace(hour=8, minute=30))
    dispatch = _dispatch(records, day.replace(hour=8, minute=31))
    target = ReadInboxUseCase(records, lambda: NOW)
    old, newer = records.records(REVIEW_LOG)[:2]
    lines = len((tmp_path / REVIEW_LOG).read_text().splitlines())

    # Act
    result = target.execute(ReadInboxRequest(REVIEW_LEAD, session_id=RESUMED))

    # Assert
    assert (result.message, [item.id for item in result.items]) == ("Done", [newer.id, dispatch.id])
    acked = records.records(REVIEW_LOG)[-1]
    assert (acked.kind, acked.fields["items"]) == ("inbox.acked", [old.id, newer.id, dispatch.id])
    assert acked.request_id == f"{REVIEW_LEAD}:inbox-ack:{old.id}:3"
    assert len((tmp_path / REVIEW_LOG).read_text().splitlines()) == lines + 1
    again = target.execute(ReadInboxRequest(REVIEW_LEAD, session_id=RESUMED))
    assert (again.items, again.message) == ((), "Nothing waiting")


def test_should_hide_a_notice_when_the_same_session_id_starts_again_after_the_notice(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    day = datetime(2026, 12, 3, tzinfo=UTC)
    _shutdown_notice(records, "runner:notice:stop:be58", RESUMED, day.replace(hour=8, minute=10))
    _session_started(records, RESUMED, day.replace(hour=8, minute=20))
    hidden = records.records(REVIEW_LOG)[0]
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest(REVIEW_LEAD, session_id=RESUMED))

    # Assert
    assert (result.items, result.message) == ((), "Nothing waiting")
    assert records.records(REVIEW_LOG)[-1].fields["items"] == [hidden.id]


def test_should_return_a_notice_with_no_session_id_when_the_session_resumes(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    day = datetime(2026, 12, 3, tzinfo=UTC)
    _session_started(records, RESUMED, day.replace(hour=8, minute=20))
    _shutdown_notice(records, "runner:notice:pause:2026-12-03T08:10", None, day.replace(hour=8, minute=10))
    notice = records.records(REVIEW_LOG)[0]
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest(REVIEW_LEAD, session_id=RESUMED))

    # Assert
    assert [item.id for item in result.items] == [notice.id]


def test_should_return_a_notice_written_after_the_latest_start_when_the_session_ends(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    day = datetime(2026, 12, 3, tzinfo=UTC)
    _session_started(records, RESUMED, day.replace(hour=8, minute=20))
    _shutdown_notice(records, "runner:notice:stop:be58", RESUMED, day.replace(hour=8, minute=30))
    notice = records.records(REVIEW_LOG)[0]
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest(REVIEW_LEAD, session_id=RESUMED))

    # Assert
    assert [item.id for item in result.items] == [notice.id]


def test_should_return_an_older_non_notice_item_when_the_session_resumes(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    day = datetime(2026, 12, 3, tzinfo=UTC)
    dispatch = _dispatch(records, day.replace(hour=8, minute=15))
    _shutdown_notice(records, "runner:notice:stop:be58", RESUMED, day.replace(hour=8, minute=19))
    _session_started(records, RESUMED, day.replace(hour=8, minute=20))
    notice = records.records(REVIEW_LOG)[1]
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest(REVIEW_LEAD, session_id=RESUMED))

    # Assert
    assert [item.id for item in result.items] == [dispatch.id]
    ack = records.records(REVIEW_LOG)[-1]
    assert ack.fields["items"] == [dispatch.id, notice.id]


def test_should_show_the_item_when_the_session_log_does_not_read(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    item = _item(records, "help-1")
    path = record_source("sessions", agent_id="lab-1-dev")
    (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / path).write_text("123\n", encoding="utf-8")
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest("lab-1-dev", session_id=RESUMED))

    # Assert
    assert [found.id for found in result.items] == [item.id]
    assert records.records(LOG)[-1].kind == "inbox.acked"


def test_should_return_a_notice_when_the_session_has_no_start_record(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    day = datetime(2026, 12, 3, tzinfo=UTC)
    _shutdown_notice(records, "runner:notice:stop:96ba", EARLIER, day.replace(hour=8, minute=10))
    notice = records.records(REVIEW_LOG)[0]
    target = ReadInboxUseCase(records, lambda: NOW)

    # Act
    result = target.execute(ReadInboxRequest(REVIEW_LEAD, session_id=RESUMED))

    # Assert
    assert [item.id for item in result.items] == [notice.id]
