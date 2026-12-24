"""`agent-commands.md` "Size": a records answer stays under 25,000 tokens, paged by `n` or `limit`.

The runner counts no tokens: a tokenizer is a dependency the runner does not need, and Claude Code's
own count is not available to it. The estimate below is the documented ceiling instead.
"""

import json
from collections.abc import Iterable, Mapping
from typing import Any

from celestia.shared.domain.entities.record import ENVELOPE_FIELDS, Record

OUTPUT_TOKEN_CAP = 25_000
# JSON records are denser than prose: UUIDs, field names and punctuation take more tokens per
# character than the usual four, so three characters per token never reports fewer tokens than a
# tokenizer would and the cap holds. A record of 3,000 characters counts as 1,000 tokens.
CHARACTERS_PER_TOKEN = 3
# Neither `n` nor `limit` has a default in `_api.json`; 20 is the count the restore message of D23
# reads ("the last 20 Diary entries"), and an Agent that wants more passes its own page.
DEFAULT_PAGE_SIZE = 20


def estimate_tokens(records: Iterable[Record]) -> int:
    """The tokens a page of records costs, by the documented character estimate."""
    characters = sum(
        len(json.dumps(record.to_dict(), ensure_ascii=False, separators=(",", ":"))) for record in records
    )
    return -(-characters // CHARACTERS_PER_TOKEN)


def fit_text(text: str) -> tuple[str, bool]:
    """The head of a snapshot file that fits the cap, and whether the cap cut it.

    A snapshot has no page: `agent.records.show --path` answers the start of the file, and the Agent
    reads a record for the rest. The cut counts characters the way `estimate_tokens` does.
    """
    limit = OUTPUT_TOKEN_CAP * CHARACTERS_PER_TOKEN
    if len(text) <= limit:
        return text, False
    return text[:limit], True


def fit(newest_first: Iterable[Record]) -> tuple[list[Record], bool]:
    """The newest records of a page that fit the cap, and whether the cap cut the page.

    The page is newest first, so the cap drops the oldest records of it: the Agent asked for the
    newest work, and a cut always leaves the newest record in. Each record is measured alone, so the
    brackets and commas between them are not counted; the headroom of the estimate covers them. A page
    of one record that alone is over the cap is returned whole, because a record is bounded by its own
    schema.
    """
    requested = list(newest_first)
    sizes = [estimate_tokens([record]) for record in requested]
    kept = len(requested)
    total = sum(sizes)
    while kept > 1 and total > OUTPUT_TOKEN_CAP:
        kept -= 1
        total -= sizes[kept]
    return requested[:kept], kept < len(requested)


def matches(record: Record, query: str) -> bool:
    """True when a payload value of the record holds `query`, case folded.

    The envelope is not searched: `kind` and ids would match a query about the record itself and
    drown the answer the Agent asked for.
    """
    wanted = query.casefold()
    return any(wanted in text.casefold() for text in _texts(record.fields) if text)


def _texts(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for name, item in value.items():
            if name not in ENVELOPE_FIELDS:
                yield from _texts(item)
    elif isinstance(value, Iterable) and not isinstance(value, bytes):
        for item in value:
            yield from _texts(item)
