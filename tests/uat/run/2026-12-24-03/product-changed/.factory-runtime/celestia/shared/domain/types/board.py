"""The Projects v2 ids the board sync joins to the plan (D15)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BoardField:
    """One project field: its name, its id, and the option ids of a single-select field.

    A `TEXT` or `NUMBER` field has no options; the `Status` field of a new board has one per column.
    """

    name: str
    id: str
    options: dict[str, str]


@dataclass(frozen=True)
class BoardProject:
    """The board one sync writes: its project id and every field `gh project field-list` answered."""

    project_id: str
    fields: tuple[BoardField, ...]

    def field(self, name: str) -> BoardField | None:
        """The field with that name, or None when the board has none: the sync creates it then."""
        return next((entry for entry in self.fields if entry.name == name), None)
