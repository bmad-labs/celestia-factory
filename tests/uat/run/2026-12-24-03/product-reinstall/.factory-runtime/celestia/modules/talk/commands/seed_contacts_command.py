from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class SeedContactsCommand(Command):
    """`control.start` seeds `contacts.json` before the first Agent turn (FR-41)."""
