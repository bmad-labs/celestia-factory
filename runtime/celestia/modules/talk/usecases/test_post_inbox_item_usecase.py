from datetime import UTC, datetime

import pytest

from celestia.modules.talk.models.requests.post_inbox_item_request import PostInboxItemRequest
from celestia.modules.talk.usecases.post_inbox_item_usecase import PostInboxItemUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


class FakeJournal:
    def note(self, path):
        pass


def _repository(factory_root):
    return JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: NOW)


def _request(**changes):
    fields = {
        "sender": "runner",
        "request_id": "runner:notice:pause:2026-11-02T09:00",
        "to": "lab-1-dev",
        "item": "notice",
        "ref": "control.json",
        "summary": "The Factory is pausing: finish your current step, then wait.",
    }
    return PostInboxItemRequest(**(fields | changes))


def test_should_write_one_item_to_the_owner_inbox_when_the_sender_posts(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    target = PostInboxItemUseCase(records, lambda: NOW)

    # Act
    result = target.execute(_request())

    # Assert
    [appended] = records.records(inbox_log("lab-1-dev"))
    assert (appended.kind, appended.agent) == ("inbox.item", "runner")
    assert appended.fields == {
        "to": "lab-1-dev",
        "item": "notice",
        "ref": "control.json",
        "summary": "The Factory is pausing: finish your current step, then wait.",
    }
    assert result.to_data() == {"id": appended.id}


def test_should_write_one_item_when_the_same_request_id_repeats_with_the_same_fields(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    target = PostInboxItemUseCase(records, lambda: NOW)
    first = target.execute(_request())

    # Act
    again = target.execute(_request())

    # Assert
    assert again.id == first.id
    assert len(records.records(inbox_log("lab-1-dev"))) == 1


def test_should_refuse_with_cf104_when_the_request_id_repeats_with_other_fields(tmp_path):
    # Arrange
    records = _repository(tmp_path)
    target = PostInboxItemUseCase(records, lambda: NOW)
    target.execute(_request())

    # Act
    act = lambda: target.execute(_request(summary="Another line"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"item": "commute"}, "inbox.item item: 'commute' is not one of"),
        ({"summary": ""}, "summary"),
        ({"to": ""}, "to"),
    ],
    ids=["unknown-item", "empty-summary", "empty-to"],
)
def test_should_refuse_with_cf101_and_write_nothing_when_the_item_breaks_its_schema(
    tmp_path, change, expected
):
    # Arrange
    records = _repository(tmp_path)
    target = PostInboxItemUseCase(records, lambda: NOW)

    # Act
    act = lambda: target.execute(_request(**change))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert expected in raised.value.message
    assert records.records(inbox_log("lab-1-dev")) == []
