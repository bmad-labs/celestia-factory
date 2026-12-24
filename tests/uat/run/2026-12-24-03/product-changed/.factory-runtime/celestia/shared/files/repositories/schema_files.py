"""The JSON Schemas shipped under `schemas/`, bundled so one document validates alone."""

import json
import posixpath
from pathlib import Path
from typing import Any

SCHEMAS = Path(__file__).resolve().parent / "schemas"


def bundled_schema(relative: str) -> dict[str, Any]:
    """The schema at `relative` with every file it links to embedded, so one document validates alone."""
    linked: dict[str, dict[str, Any]] = {}
    pending = [relative]
    while pending:
        path = pending.pop()
        if path in linked:
            continue
        linked[path] = _load(path)
        pending.extend(_linked_files(linked[path], path))
    schema = linked.pop(relative)
    # A root schema may declare its own `$defs`; only the linked files are new entries.
    schema["$defs"] = {**linked, **schema.get("$defs", {})}
    return schema


def _load(relative: str) -> dict[str, Any]:
    path = SCHEMAS / relative
    schema = json.loads(path.read_text(encoding="utf-8"))
    # An absolute id lets the relative `$ref`s of the design files resolve inside one bundle.
    schema["$id"] = path.as_uri()
    return schema


def _linked_files(node: Any, relative: str) -> list[str]:
    """Paths, relative to the schemas folder, of the other files that `$ref`s in `node` point to."""
    if isinstance(node, list):
        return [linked for item in node for linked in _linked_files(item, relative)]
    if not isinstance(node, dict):
        return []
    linked = [linked for value in node.values() for linked in _linked_files(value, relative)]
    reference = node.get("$ref")
    if isinstance(reference, str) and not reference.startswith("#"):
        linked.append(
            posixpath.normpath(posixpath.join(posixpath.dirname(relative), reference.split("#")[0]))
        )
    return linked
