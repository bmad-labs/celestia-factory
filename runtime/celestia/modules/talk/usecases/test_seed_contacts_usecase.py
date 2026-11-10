from copy import deepcopy
from datetime import UTC, datetime

from celestia.modules.talk.usecases.fakes import FakeConfig, FakeSnapshots
from celestia.modules.talk.usecases.seed_contacts_usecase import CONTACTS, SeedContactsUseCase
from celestia.shared.domain.enums.role import SHARED_ROLES
from celestia.shared.domain.rules.runner_wrote import runner_wrote
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
STARTED = [role.value for role in SHARED_ROLES]


def _target(config, documents=None):
    snapshots = FakeSnapshots(documents)
    return SeedContactsUseCase(snapshots, FakeConfig(config), lambda: NOW), snapshots


def test_should_write_one_may_message_list_per_started_role_when_the_file_is_absent(config):
    # Arrange
    target, snapshots = _target(config)

    # Act
    presenter = target.execute()

    # Assert
    assert snapshots.replaced == [CONTACTS]
    assert presenter.to_data() == {"path": CONTACTS}
    assert snapshots.documents[CONTACTS] == {
        "updated_at": "2026-11-02T09:00:00Z",
        "updated_by": "runner",
        "may_message": {
            "architect": ["po", "delivery-manager", "review-lead", "operations-director"],
            "delivery-manager": ["po", "architect", "review-lead", "operations-director"],
            "operations-director": ["po", "architect", "delivery-manager", "review-lead"],
            "po": ["architect", "delivery-manager", "review-lead", "operations-director"],
            "review-lead": ["po", "architect", "delivery-manager", "operations-director"],
        },
    }


def test_should_hold_its_own_entry_and_its_contacts_when_a_started_agent_reads_the_seeded_file(config):
    # Arrange
    target, snapshots = _target(config)
    target.execute()

    # Act
    lists = snapshots.documents[CONTACTS]["may_message"]

    # Assert
    for agent in STARTED:
        assert agent in lists
        assert lists[agent]
        assert agent not in lists[agent]
        assert set(lists[agent]) <= set(STARTED)


def test_should_keep_a_delivery_manager_list_when_a_role_already_has_one(config):
    # Arrange
    documents = {
        CONTACTS: {
            "updated_at": "2026-11-01T08:00:00Z",
            "updated_by": "delivery-manager",
            "may_message": {
                "delivery-manager": ["review-lead"],
                "lab-1-dev": ["lab-1-validator"],
            },
        }
    }
    target, snapshots = _target(config, documents)

    # Act
    target.execute()

    # Assert
    written = snapshots.documents[CONTACTS]
    assert written["updated_by"] == "runner"
    assert written["may_message"]["delivery-manager"] == ["review-lead"]
    assert written["may_message"]["lab-1-dev"] == ["lab-1-validator"]
    assert sorted(set(written["may_message"]) - {"delivery-manager", "lab-1-dev"}) == sorted(
        set(STARTED) - {"delivery-manager"}
    )


def test_should_write_no_change_when_every_started_role_has_a_list(config):
    # Arrange
    documents = {
        CONTACTS: {
            "updated_at": "2026-11-01T08:00:00Z",
            "updated_by": "delivery-manager",
            "may_message": {"po": ["architect"], "architect": ["po"]}
            | {agent: [other for other in STARTED if other != agent] for agent in STARTED[2:]},
        }
    }
    target, snapshots = _target(config, documents)
    before = deepcopy(snapshots.documents[CONTACTS])

    # Act
    presenter = target.execute()

    # Assert
    assert presenter is None
    assert snapshots.replaced == []
    assert snapshots.documents[CONTACTS] == before


def test_should_seed_a_role_when_its_list_is_a_string(config):
    # Arrange
    documents = {
        CONTACTS: {
            "updated_at": "2026-11-01T08:00:00Z",
            "updated_by": "delivery-manager",
            "may_message": {
                "po": "architect",
                "delivery-manager": ["review-lead"],
                "lab-1-dev": ["lab-1-validator"],
            },
        }
    }
    target, snapshots = _target(config, documents)

    # Act
    target.execute()

    # Assert
    written = snapshots.documents[CONTACTS]["may_message"]
    assert written["po"] == ["architect", "delivery-manager", "review-lead", "operations-director"]
    assert written["delivery-manager"] == ["review-lead"]
    assert written["lab-1-dev"] == ["lab-1-validator"]


def test_should_seed_a_role_when_its_list_is_a_number(config):
    # Arrange
    documents = {
        CONTACTS: {
            "updated_at": "2026-11-01T08:00:00Z",
            "updated_by": "delivery-manager",
            "may_message": {
                "po": 5,
                "delivery-manager": ["review-lead"],
                "lab-1-dev": ["lab-1-validator"],
            },
        }
    }
    target, snapshots = _target(config, documents)

    # Act
    target.execute()

    # Assert
    written = snapshots.documents[CONTACTS]["may_message"]
    assert written["po"] == ["architect", "delivery-manager", "review-lead", "operations-director"]
    assert written["delivery-manager"] == ["review-lead"]
    assert written["lab-1-dev"] == ["lab-1-validator"]


def test_should_keep_an_entry_the_seed_does_not_own_when_its_value_is_no_id_list(config):
    # Arrange
    documents = {
        CONTACTS: {
            "updated_at": "2026-11-01T08:00:00Z",
            "updated_by": "delivery-manager",
            "may_message": {
                "lab-1-dev": "lab-1-validator",
                "po": ["architect", "delivery-manager", "review-lead", "operations-director"],
            },
        }
    }
    target, snapshots = _target(config, documents)

    # Act
    target.execute()

    # Assert
    written = snapshots.documents[CONTACTS]["may_message"]
    assert written["lab-1-dev"] == "lab-1-validator"
    assert written["po"] == ["architect", "delivery-manager", "review-lead", "operations-director"]


def test_should_seed_a_role_when_its_list_holds_a_value_that_is_no_id(config):
    # Arrange
    documents = {
        CONTACTS: {
            "updated_at": "2026-11-01T08:00:00Z",
            "updated_by": "delivery-manager",
            "may_message": {
                "po": ["architect", 5],
                "lab-1-dev": ["lab-1-validator"],
            },
        }
    }
    target, snapshots = _target(config, documents)

    # Act
    target.execute()

    # Assert
    written = snapshots.documents[CONTACTS]["may_message"]
    assert written["po"] == ["architect", "delivery-manager", "review-lead", "operations-director"]
    assert written["lab-1-dev"] == ["lab-1-validator"]


def test_should_seed_every_role_when_the_may_message_body_is_no_map(config):
    # Arrange
    documents = {
        CONTACTS: {
            "updated_at": "2026-11-01T08:00:00Z",
            "updated_by": "delivery-manager",
            "may_message": [],
        }
    }
    target, snapshots = _target(config, documents)

    # Act
    target.execute()

    # Assert
    written = snapshots.documents[CONTACTS]["may_message"]
    assert sorted(written) == sorted(STARTED)
    assert all(len(members) == len(STARTED) - 1 for members in written.values())


def test_should_seed_every_role_when_the_may_message_body_is_a_list(config):
    # Arrange
    documents = {
        CONTACTS: {
            "updated_at": "2026-11-01T08:00:00Z",
            "updated_by": "delivery-manager",
            "may_message": ["po"],
        }
    }
    target, snapshots = _target(config, documents)

    # Act
    target.execute()

    # Assert
    written = snapshots.documents[CONTACTS]["may_message"]
    assert sorted(written) == sorted(STARTED)
    assert all(len(members) == len(STARTED) - 1 for members in written.values())


def test_should_seed_every_role_when_the_may_message_body_is_a_string(config):
    # Arrange
    documents = {
        CONTACTS: {
            "updated_at": "2026-11-01T08:00:00Z",
            "updated_by": "delivery-manager",
            "may_message": "po",
        }
    }
    target, snapshots = _target(config, documents)

    # Act
    target.execute()

    # Assert
    written = snapshots.documents[CONTACTS]["may_message"]
    assert sorted(written) == sorted(STARTED)
    assert all(len(members) == len(STARTED) - 1 for members in written.values())


def test_should_journal_the_contacts_file_when_the_seed_writes_it(config, tmp_path):
    # Arrange
    journal = FileWriteJournal(tmp_path / "registry" / "write-journal.txt")
    snapshots = JsonSnapshotRepository(tmp_path / "state" / ".factory", journal)
    target = SeedContactsUseCase(snapshots, FakeConfig(config), lambda: NOW)

    # Act
    target.execute()

    # Assert
    assert runner_wrote(".factory/contacts.json", journal.paths()) is True
    assert snapshots.read(CONTACTS)["may_message"]["po"] == [
        "architect",
        "delivery-manager",
        "review-lead",
        "operations-director",
    ]
