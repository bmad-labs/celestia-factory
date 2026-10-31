from typing import NamedTuple


class GuardPaths(NamedTuple):
    """`user_priorities_path` and `factory_wiki_path`: refused to every Role, whatever it writes (AD-9)."""

    priorities: str
    wiki: str
