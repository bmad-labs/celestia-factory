from datetime import UTC, datetime

import pytest

from celestia.modules.talk.models.requests.set_contacts_request import SetContactsRequest
from celestia.modules.talk.usecases.fakes import FakeSnapshots
from celestia.modules.talk.usecases.set_contacts_usecase import SetContactsUseCase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")
PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
CONTACTS = {
    "lab-1-dev": ["lab-1-validator", "delivery-manager"],
    "lab-1-validator": ["lab-1-dev", "delivery-manager"],
}


def _target(documents=None):
    snapshots = FakeSnapshots(documents)
    return SetContactsUseCase(snapshots, lambda: NOW), snapshots


def _request(**changes):
    params = {"request_id": "delivery-manager:contacts:epic-1", "contacts": CONTACTS}
    return SetContactsRequest.from_params(params | changes, DM)


def test_should_replace_the_contacts_file_when_the_delivery_manager_sets_the_lists():
    # Arrange
    target, snapshots = _target()

    # Act
    presenter = target.execute(_request())

    # Assert
    assert snapshots.replaced == ["contacts.json"]
    assert presenter.to_data() == {"path": "contacts.json"}
    assert snapshots.documents["contacts.json"] == {
        "updated_at": "2026-11-02T09:00:00Z",
        "updated_by": "delivery-manager",
        "may_message": CONTACTS,
    }


def test_should_drop_an_old_list_when_the_new_ones_leave_its_agent_out():
    # Arrange
    target, snapshots = _target({"contacts.json": {"po": ["architect"]}})

    # Act
    target.execute(_request())

    # Assert
    assert "po" not in snapshots.documents["contacts.json"]["may_message"]


def test_should_refuse_another_role_when_it_sets_the_contacts():
    # Arrange
    target, snapshots = _target()
    request = SetContactsRequest.from_params({"request_id": "po:contacts:epic-1", "contacts": CONTACTS}, PO)

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert snapshots.replaced == []


def test_should_refuse_a_process_outside_a_session_when_it_sets_the_contacts():
    # Arrange
    params = {"request_id": "user:contacts:epic-1", "contacts": CONTACTS}

    # Act
    act = lambda: SetContactsRequest.from_params(params, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_answer_the_file_again_without_a_second_write_when_the_request_id_returns():
    # Arrange
    target, snapshots = _target()

    # Act
    first = target.execute(_request())
    second = target.execute(_request())

    # Assert
    assert first.to_data() == second.to_data()
    assert snapshots.replaced == ["contacts.json"]


def test_should_refuse_a_changed_list_when_the_request_id_returns():
    # Arrange
    target, snapshots = _target()
    target.execute(_request())

    # Act
    act = lambda: target.execute(_request(contacts={"po": ["architect"]}))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert snapshots.replaced == ["contacts.json"]
