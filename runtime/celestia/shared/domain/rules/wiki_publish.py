"""AD-4, D17: what a Wiki publish PR carries, and the digest that says a publish is due.

The published Factory Wiki is a copy, so the one rule that keeps a Wiki publish PR honest is the path
prefix: every path it changes is under `factory_wiki_path`. A path outside it is refused `CF412`, and the
message names it, because its remedy is to keep that change out of the publish — not to widen the prefix.
"""

import hashlib
from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath

# The head branch of every Wiki publish PR (AD-7, AD-23).
WIKI_BRANCH_PREFIX = "wiki/"
# The key's separator: a page name cannot hold it, so two `(name, text)` pairs never join alike.
_SEPARATOR = "\x1f"


def wiki_publish_only(paths: Sequence[str], prefix: str) -> str | None:
    """`None` when every path is under `prefix`, else the first path that is not.

    `prefix` is the configured `factory_wiki_path`; its trailing slash is optional. An empty prefix
    matches nothing, so nothing is published without a configured path.
    """
    root = prefix.strip("/")
    return next((path for path in paths if not _under(path, root)), None)


def wiki_branch(day: str) -> str:
    """`wiki/<date>`: one publish branch per local day (AD-7)."""
    return f"{WIKI_BRANCH_PREFIX}{day}"


def wiki_key(day: str, sha: str) -> str:
    """`wiki:<date>:<sha>`: the outside-action key a cut publish is found by on the next trigger (AD-16)."""
    return f"wiki:{day}:{sha}"


def wiki_digest(pages: Mapping[str, str]) -> str:
    """A content digest over every published page, its name and its text.

    The name is in the digest, so moving a page changes it; the page order is not, so a directory read
    that answers in another order does not. This is the one fact the publish gate compares.
    """
    digest = hashlib.sha256()
    for name in sorted(pages):
        digest.update(f"{name}{_SEPARATOR}{pages[name]}{_SEPARATOR}".encode())
    return digest.hexdigest()


def _under(path: str, root: str) -> bool:
    if not root:
        return False
    return PurePosixPath(path).full_match(f"{root}/**")
