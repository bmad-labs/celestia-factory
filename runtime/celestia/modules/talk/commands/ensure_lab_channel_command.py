from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class EnsureLabChannelCommand(Command):
    """`lab-create` writes the Lab's `general` Channel header when it is absent (D24)."""

    lab_id: str
