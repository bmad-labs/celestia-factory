"""AD-6, AD-16 step 2: the one `done` commit the runner pushes on top of the graded SHA.

The commit holds two status lines and nothing else: the Story spec's frontmatter `status:` line, and, in
the project flow, that Story's `sprint-status.yaml` line plus its Epic's line when this Story is the
Epic's last. The runner builds the commit itself, so `done_diff_only` is not a guess about someone else's
work: it proves the commit it just made holds no third change -- a `last_updated:` touch, an Epic line
moved too early, or a source file the approve worktree carried.

Every rule here is pure text and a unified diff; `ExecuteRequestUseCase` does the reads, the commit and the
push.
"""

import re

from celestia.shared.domain.rules.diff_paths import changes
from celestia.shared.domain.rules.story_spec import STATUS_LINE, frontmatter_lines

DONE = "done"
# AD-6, `git.md:31`: the `done` commit's message and the trailer that names who wrote it.
MESSAGE = "{story_id}: done"
TRAILER = (("Factory-Agent", "runner"),)
_SPRINT_LINE = re.compile(
    r"^(?P<lead>\s*)(?P<key>[A-Za-z0-9_.-]+):\s*(?P<value>[a-z-]+)(?P<tail>\s*(?:#.*)?)$"
)
# A block the diff cannot show as added and removed lines: a rename, a mode change, a new file or a binary.
_UNREADABLE = (
    "rename from ",
    "rename to ",
    "old mode ",
    "new mode ",
    "new file mode ",
    "deleted file mode ",
    "Binary files ",
    "GIT binary patch",
)


def spec_status_done(text: str) -> str | None:
    """`text` with its frontmatter `status:` line moved to `done`, quote and comment kept.

    None when the frontmatter holds no such line or already says `done`; the caller tells those two apart
    with `story_spec.spec_status`.
    """
    lines = text.split("\n")
    for index, line in _frontmatter_window(text, lines):
        match = STATUS_LINE.match(line)
        if match is None:
            continue
        if match.group(2) == DONE:
            return None
        lines[index] = f"status: {match.group(1)}{DONE}{match.group(1)}{match.group('tail')}"
        return "\n".join(lines)
    return None


def sprint_has_story(text: str, story_id: str) -> bool:
    """True when `development_status` holds a line for this Story; a quick-flow Story has none."""
    return any(
        (match := _SPRINT_LINE.match(line)) and match.group("key").startswith(f"{story_id}-")
        for line in text.split("\n")
    )


def sprint_status_done(text: str, story_id: str) -> tuple[str, tuple[str, ...]] | None:
    """`text` with this Story's `development_status` line, and its Epic's line when it is the last.

    Returns the edited text and the keys the edit moved. A key already `done` is left alone, and None says
    no key needs a change: a quick-flow Story, whose id holds a dot, has no such line at all.
    """
    lines = text.split("\n")
    keyed = [(index, match) for index, line in enumerate(lines) if (match := _SPRINT_LINE.match(line))]
    values = {match.group("key"): match.group("value") for _, match in keyed}
    story_key = next((key for key in values if key.startswith(f"{story_id}-")), None)
    if story_key is None:
        return None
    changed = [] if values[story_key] == DONE else [story_key]
    epic_key = _epic_key(story_id)
    if _epic_done(values, epic_key, story_id):
        changed.append(epic_key)
    if not changed:
        return None
    for index, match in keyed:
        if match.group("key") in changed:
            lines[index] = f"{match.group('lead')}{match.group('key')}: {DONE}{match.group('tail')}"
    return "\n".join(lines), tuple(changed)


def done_diff_only(diff_text: str, spec_path: str, keys: tuple[str, ...], sprint_status: str) -> bool:
    """True when the diff moves only `spec_path`'s `status:` line and `keys` of `sprint_status`, the
    layout's `sprint-status.yaml`.

    A block whose content the diff cannot show -- a rename, a mode change, a new or deleted file, a binary
    -- is refused, and so is an empty diff: the runner merges what it can read.
    """
    return _status_only(diff_text, spec_path, keys, sprint_status)


def status_lines_only(diff_text: str, spec_path: str, sprint_status: str) -> bool:
    """True when every block is a status move: `spec_path` to `done`, or sprint keys already `done`.

    This is the same proof without a caller-supplied key list, so a merge that replays its own `done`
    commit can recognise it from the diff alone.
    """
    return _status_only(diff_text, spec_path, None, sprint_status)


def _status_only(diff_text: str, spec_path: str, keys: tuple[str, ...] | None, sprint_status: str) -> bool:
    if any(line.startswith(_UNREADABLE) for line in diff_text.splitlines()):
        return False
    blocks = changes(diff_text)
    return bool(blocks) and all(_moved(path, lines, spec_path, keys, sprint_status) for path, lines in blocks)


def _frontmatter_window(text: str, lines: list[str]) -> list[tuple[int, str]]:
    """The frontmatter's lines with their index in `lines`, so the edit touches that block alone."""
    block = frontmatter_lines(text)
    start = next(
        (index for index in range(len(lines) - len(block) + 1) if lines[index : index + len(block)] == block),
        None,
    )
    return [] if start is None else [(start + offset, line) for offset, line in enumerate(block)]


def _epic_key(story_id: str) -> str:
    """`epic-<n>`: the Epic's own status line, `n` being the Story id before its first `-`."""
    return f"epic-{story_id.split('-', 1)[0]}"


def _epic_done(values: dict[str, str], epic_key: str, story_id: str) -> bool:
    """True when every other Story of the Epic is `done` and the Epic's line still is not."""
    if values.get(epic_key, DONE) == DONE:
        return False
    prefix = f"{story_id.split('-', 1)[0]}-"
    own = f"{story_id}-"
    return all(
        value == DONE for key, value in values.items() if key.startswith(prefix) and not key.startswith(own)
    )


def _moved(
    path: str, lines: list[str], spec_path: str, keys: tuple[str, ...] | None, sprint_status: str
) -> bool:
    """One block: a `status:` line moved to `done` in the spec, or the named sprint keys moved to it."""
    added = [line[1:] for line in lines if line.startswith("+")]
    removed = [line[1:] for line in lines if line.startswith("-")]
    if not added or len(added) != len(removed):
        return False
    if path == spec_path:
        return all(_status(line) == DONE for line in added) and all(
            _status(line) is not None for line in removed
        )
    if path == sprint_status:
        return _sprint_moved(added, removed, keys)
    return False


def _status(line: str) -> str | None:
    """The `status:` value one diff line holds, or None when it holds no such line."""
    match = STATUS_LINE.match(line)
    return None if match is None else match.group(2)


def _sprint_moved(added: list[str], removed: list[str], keys: tuple[str, ...] | None) -> bool:
    """True when the added sprint lines are named keys, set to `done`, each one already present.

    `keys` None takes any key the removed side held: the self-check a replay of the runner's own commit
    makes, where no request carries the list.
    """
    allowed = {match.group("key") for line in removed if (match := _SPRINT_LINE.match(line))}
    moved = [
        (match.group("key"), match.group("value")) for line in added if (match := _SPRINT_LINE.match(line))
    ]
    if len(moved) != len(added) or not moved:
        return False
    if not all(value == DONE for _, value in moved):
        return False
    named = allowed if keys is None else set(keys) & allowed
    return {key for key, _ in moved} <= named
