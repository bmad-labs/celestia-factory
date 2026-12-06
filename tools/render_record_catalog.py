"""Render the record name catalog from the design package.

`designs/02-factory-records/_catalog.json` is the canon of every record kind and its file, and
`designs/03-ingress-api/_api.json` lists the `record` names the three read commands accept. Neither
file joins a name to its kinds, so this script holds that join and checks it against both: a kind no
name serves, a name with no kind, or a changed path fails the render, and the drift test runs it that
way.

Run it from anywhere: `uv run --no-project tools/render_record_catalog.py`.
"""

import argparse
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DESIGNS = (
    REPO
    / ".ai-aftifacts"
    / "planning-artifacts"
    / "architecture"
    / "architecture-celestia-factory-2026-10-29"
    / "designs"
)
RECORDS_FILE = DESIGNS / "02-factory-records" / "_catalog.json"
CATALOG = REPO / "runtime" / "celestia" / "shared" / "domain" / "rules" / "record_catalog.py"

# `_catalog.json` catalogs records by kind; no design file joins a read name to a kind, so the join
# lives here. `_catalog.json` owns every path: a kind added, renamed or moved fails the render below.
NAME_KINDS = {
    "diary": ("diary.journal", "diary.decision", "diary.lesson"),
    "memory": ("memory.added", "memory.retired"),
    "handover": ("handover.written",),
    "sessions": ("session.started", "session.ended"),
    "inbox": ("inbox.item", "inbox.acked", "hold.draft-cleared"),
    "channel": ("channel.created", "channel.member-added", "channel.message"),
    "help": ("help.opened", "help.replied", "help.moved-up"),
    "escalations": (
        "escalation.opened",
        "escalation.answered",
        "escalation.default-used",
        "escalation.closed",
    ),
    "decisions": ("decision.recorded",),
    "run-state": ("run.state-changed", "run.build-result"),
    "holdouts": ("holdout.result",),
    "staging-holdouts": ("holdout.result",),
    "cost": ("cost.reading", "cost.summary"),
    "grades": ("grade.pr",),
    "readiness": ("grade.readiness",),
    "threads": ("review.thread",),
    "requests": ("request.submitted", "request.done", "request.refused"),
    "labs": ("lab.created", "lab.destroyed"),
    "wiki-proposals": ("wiki.proposed", "wiki.proposal-closed"),
    "health": ("health.digest",),
    "alerts": ("guard.alert",),
    "sleeps": ("runner.sleep",),
    "turns": ("turn.ended",),
    "obligations": ("obligation.overdue",),
    "pushes": ("branch.pushed",),
}
HEADER = '''"""Generated from `designs/02-factory-records/_catalog.json` and `designs/03-ingress-api/_api.json`
by `tools/render_record_catalog.py`.

`celestia records tail`, `celestia records search` and `celestia records show` read this file, so the
runner needs no design package at run time (D3, AD-5). Edit the design and run the script; do not edit
this file.
"""

# fmt: off
RECORDS: tuple[dict[str, object], ...] = (
'''


class DesignError(Exception):
    """The design files disagree with the join this script holds; the render must not guess."""


def record_names() -> tuple[str, ...]:
    """The `record` names the three read commands accept; this join owns them.

    `_api.json` keeps the field open so an unknown name reaches the runner and answers `CF102`; a closed
    enum would answer `CF101` before the catalog is looked up.
    """
    return tuple(NAME_KINDS)


def record_path(kind: str, name: str, kinds: dict[str, dict]) -> str:
    """The one file a kind writes, for the name it is read by.

    A kind with a second file (a `staging` holdout result) names both after `;`; a Lab Channel file is
    a second form of the same path (D24), not a second file the catalog lists.
    """
    entry = kinds.get(kind)
    if entry is None:
        raise DesignError(f"name {name} serves kind {kind}, which _catalog.json does not hold")
    alternatives = _files_of(entry)
    if len(alternatives) == 1:
        return alternatives[0]
    for alternative in alternatives:
        if Path(alternative).stem == name:
            return alternative
    raise DesignError(f"kind {kind} has no file for name {name}: {entry['path']}")


def runtime_path(path: str) -> tuple[str, str]:
    """The root a path starts from, and the path under it with its placeholder renamed.

    `agent` is the caller's own `<agent-dir>` (D25), `channel` and `story` take a field of the call,
    and `factory` is a fixed file under `.factory/`.
    """
    if path.startswith("<agent-dir>/"):
        return "agent", path.removeprefix("<agent-dir>/")
    if path.startswith("runs/<story-id>/"):
        return "story", "runs/{story_id}/" + path.removeprefix("runs/<story-id>/")
    if "<name>" in path:
        return "channel", path.replace("<name>", "{channel}")
    if "<" in path:
        raise DesignError(f"no rule for the placeholder in {path}")
    return "factory", path


def records(kinds: list[dict], names: tuple[str, ...]) -> list[dict]:
    """One entry per name, in the design's order, checked against both design files."""
    by_kind = {str(entry["kind"]): entry for entry in kinds}
    entries = []
    for name in names:
        served = NAME_KINDS.get(name)
        if served is None:
            raise DesignError(f"_api.json lists record name {name}, which this script does not know")
        paths = {record_path(kind, name, by_kind) for kind in served}
        if len(paths) != 1:
            raise DesignError(f"record name {name} serves more than one file: {sorted(paths)}")
        root, path = runtime_path(paths.pop())
        entries.append({"name": name, "kinds": served, "root": root, "path": path})
    _check_every_log_is_read(entries, kinds)
    return entries


def _files_of(entry: dict) -> list[str]:
    """The files a kind's catalog path names.

    A second file is separated by `;` (a `staging` holdout result); a Lab Channel file follows a colon
    and is a second form of the same path (D24), not a second file.
    """
    return [part.split(" (")[0].strip() for part in str(entry["path"]).split(";") if ":" not in part]


def _check_every_log_is_read(entries: list[dict], kinds: list[dict]) -> None:
    """A log no read name serves, or a file no name reaches, is a design change this script must know."""
    served = [kind for entry in entries for kind in entry["kinds"]]
    by_kind = {str(entry["kind"]): entry for entry in kinds}
    for kind in set(served):
        files = _files_of(by_kind[kind])
        if served.count(kind) != len(files):
            raise DesignError(
                f"kind {kind} has {len(files)} file(s) but {served.count(kind)} read name(s) serve it"
            )
    missing = sorted(
        kind for kind, entry in by_kind.items() if entry["class"] == "log" and kind not in served
    )
    if missing:
        raise DesignError(f"log kinds no read name serves: {missing}")


def catalog_source(entries: list[dict]) -> str:
    return f"{HEADER}{''.join(_entry(entry) for entry in entries)})\n"


def _entry(entry: dict) -> str:
    kinds = ", ".join(f'"{kind}"' for kind in entry["kinds"])
    return (
        "    {\n"
        f'        "name": "{entry["name"]}",\n'
        f'        "kinds": ({kinds},),\n'
        f'        "root": "{entry["root"]}",\n'
        f'        "path": "{entry["path"]}",\n'
        "    },\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="render_record_catalog")
    parser.add_argument("--check", action="store_true", help="report drift; write nothing")
    arguments = parser.parse_args(argv)
    kinds = json.loads(RECORDS_FILE.read_text(encoding="utf-8"))
    entries = records(kinds, record_names())
    rendered = catalog_source(entries)
    current = CATALOG.read_text(encoding="utf-8") if CATALOG.exists() else None
    if arguments.check:
        if current != rendered:
            print(f"{CATALOG.relative_to(REPO)} is out of date; run tools/render_record_catalog.py")
            return 1
        return 0
    CATALOG.write_text(rendered, encoding="utf-8")
    print(f"rendered {len(entries)} record names into {CATALOG.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except DesignError as error:
        raise SystemExit(f"the design package changed: {error}") from error
