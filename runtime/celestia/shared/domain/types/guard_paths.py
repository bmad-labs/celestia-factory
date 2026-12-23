from typing import NamedTuple

from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout


class GuardPaths(NamedTuple):
    """`user_priorities_path` and `factory_wiki_path`, refused to every Role whatever it writes (AD-9), and
    the `[layout]` the Protected globs and the holdout tripwire read (AD-9, AD-10)."""

    priorities: str
    wiki: str
    layout: ProductLayout = DEFAULT_LAYOUT
