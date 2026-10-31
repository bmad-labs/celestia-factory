from datetime import UTC, datetime, timedelta

from celestia.modules.reading.models.requests.search_records_request import SearchRecordsRequest
from celestia.modules.reading.usecases.fakes import FakeRecords
from celestia.modules.reading.usecases.search_records_usecase import SearchRecordsUseCase
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_read import OUTPUT_TOKEN_CAP
from celestia.shared.domain.types.caller import Caller

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
HELP = "help/requests.jsonl"
CALLER = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _entry(sequence: int, question: str, length: int = 0) -> Record:
    return Record.create(
        "lab-1-dev",
        "help.opened",
        f"lab-1-dev:help:{sequence:04d}",
        {"question": question + "x" * length},
        NOW + timedelta(minutes=sequence),
    )


def _request(**changes) -> SearchRecordsRequest:
    params = {"record": "help", "query": "seed user", **changes}
    return SearchRecordsRequest.from_params(params, CALLER)


def test_should_answer_the_newest_match_first_when_several_records_hold_the_text():
    # Arrange
    records = FakeRecords(
        {HELP: [_entry(1, "seed user one"), _entry(2, "unrelated"), _entry(3, "seed user three")]}
    )
    target = SearchRecordsUseCase(records)

    # Act
    presenter = target.execute(_request())

    # Assert
    assert [record.fields["question"] for record in presenter.records] == [
        "seed user three",
        "seed user one",
    ]


def test_should_say_no_match_when_no_record_holds_the_text():
    # Arrange
    records = FakeRecords({HELP: [_entry(1, "unrelated")]})
    target = SearchRecordsUseCase(records)

    # Act
    presenter = target.execute(_request())

    # Assert
    assert (presenter.records, presenter.message) == ((), "No match")


def test_should_name_the_cut_when_the_limit_holds_back_matches():
    # Arrange
    records = FakeRecords({HELP: [_entry(sequence, "seed user") for sequence in range(1, 6)]})
    target = SearchRecordsUseCase(records)

    # Act
    presenter = target.execute(_request(limit=2))

    # Assert
    assert (len(presenter.records), presenter.message) == (
        2,
        "2 of 5 matches, newest first; pass a larger limit for more",
    )


def test_should_name_the_cap_when_the_page_is_over_it():
    # Arrange
    records = FakeRecords({HELP: [_entry(sequence, "seed user", 30_000) for sequence in range(1, 6)]})
    target = SearchRecordsUseCase(records)

    # Act
    presenter = target.execute(_request(limit=5))

    # Assert
    assert len(presenter.records) < 5
    assert f"{OUTPUT_TOKEN_CAP:,}-token cap" in presenter.message


def test_should_search_only_the_named_file_when_the_channel_is_given():
    # Arrange
    channel = "labs/lab-1/channels/general.jsonl"
    records = FakeRecords({channel: [_entry(1, "seed user")]})
    target = SearchRecordsUseCase(records)

    # Act
    presenter = target.execute(_request(record="channel", channel="lab-1-general"))

    # Assert
    assert (records.queried, len(presenter.records)) == ([channel], 1)


def test_should_read_the_whole_log_when_the_text_is_in_an_archived_record():
    # Arrange
    # Story 1.4's store answers a log and its archives as one list, oldest first.
    records = FakeRecords({HELP: [_entry(1, "seed user from before the rollover"), _entry(2, "after")]})
    target = SearchRecordsUseCase(records)

    # Act
    presenter = target.execute(_request())

    # Assert
    assert [record.fields["question"] for record in presenter.records] == [
        "seed user from before the rollover"
    ]
