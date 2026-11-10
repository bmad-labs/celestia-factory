from typing import ClassVar

from celestia.modules.talk.commands.seed_contacts_command import SeedContactsCommand
from celestia.modules.talk.usecases.seed_contacts_usecase import SeedContactsUseCase


class SeedContactsHandler:
    """The first start seeds a list for every started Role; a list that exists is never replaced."""

    command_type: ClassVar[type[SeedContactsCommand]] = SeedContactsCommand

    def __init__(self, seed_contacts: SeedContactsUseCase) -> None:
        self._seed_contacts = seed_contacts

    def execute(self, command: SeedContactsCommand) -> None:
        self._seed_contacts.execute()
