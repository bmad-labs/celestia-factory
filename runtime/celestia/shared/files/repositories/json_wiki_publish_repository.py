import json
import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from celestia.shared.domain.types.wiki_publish import WikiPublishPending, WikiPublishState
from celestia.shared.files.repositories.factory_files import replace_file

logger = logging.getLogger(__name__)


class JsonWikiPublishRepository:
    """`registry/wiki-publish.json`, runner-only and never committed: the Factory Wiki publish state."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> WikiPublishState:
        """The saved state; a file that does not read answers an empty state, so the next trigger publishes."""
        try:
            document = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return WikiPublishState()
        except (OSError, ValueError) as error:
            logger.warning("%s did not read, the Wiki is published again: %r", self._path, error)
            return WikiPublishState()
        if not isinstance(document, Mapping):
            return WikiPublishState()
        digest, day = document.get("digest"), document.get("day")
        return WikiPublishState(
            digest=digest if isinstance(digest, str) else None,
            pending=_pending(document.get("pending")),
            day=day if isinstance(day, str) else None,
        )

    def save(self, state: WikiPublishState) -> None:
        content = json.dumps(_document(state), indent=2) + "\n"
        replace_file(self._path, content.encode("utf-8"))


def _pending(document: Any) -> WikiPublishPending | None:
    """The pending entry; a half-written one counts as none, so the next trigger cuts a fresh publish."""
    if not isinstance(document, Mapping):
        return None
    day, digest, key = document.get("day"), document.get("digest"), document.get("key")
    if not (isinstance(day, str) and isinstance(digest, str) and isinstance(key, str)):
        return None
    return WikiPublishPending(day, digest, key)


def _document(state: WikiPublishState) -> dict[str, Any]:
    document: dict[str, Any] = {"digest": state.digest}
    if state.day is not None:
        document["day"] = state.day
    if state.pending is not None:
        document["pending"] = {
            "day": state.pending.day,
            "digest": state.pending.digest,
            "key": state.pending.key,
        }
    return document
