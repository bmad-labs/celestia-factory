from datetime import UTC, datetime

from celestia.modules.talk.commands.handlers.seed_contacts_handler import SeedContactsHandler
from celestia.modules.talk.commands.seed_contacts_command import SeedContactsCommand
from celestia.modules.talk.usecases.fakes import FakeConfig, FakeSnapshots
from celestia.modules.talk.usecases.seed_contacts_usecase import CONTACTS, SeedContactsUseCase

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def test_should_seed_the_contacts_when_control_sends_the_command(config):
    # Arrange
    snapshots = FakeSnapshots()
    target = SeedContactsHandler(SeedContactsUseCase(snapshots, FakeConfig(config), lambda: NOW))

    # Act
    result = target.execute(SeedContactsCommand())

    # Assert
    assert result is None
    assert snapshots.replaced == [CONTACTS]
