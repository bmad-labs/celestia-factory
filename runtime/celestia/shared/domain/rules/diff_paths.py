"""One reader for `git diff -U0`: the path each block lands on, and its added and removed lines.

Two checks read a unified diff -- `staging_move_harmless` over a move of `staging`, and `done_diff_only`
over the commit the runner just made -- so both use this parser and neither can drift from the other.
"""

# A block the diff cannot show as added and removed lines: a rename, a mode change, a new file or a binary.
UNREADABLE = (
    "rename from ",
    "rename to ",
    "old mode ",
    "new mode ",
    "new file mode ",
    "deleted file mode ",
    "Binary files ",
    "GIT binary patch",
)


def changes(diff_text: str) -> list[tuple[str, list[str]]]:
    """One entry per file the diff touches: the path it lands on, and its `+`/`-` lines as written."""
    blocks: list[tuple[str, list[str]]] = []
    old_path = ""
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            blocks.append((_header_path(line), []))
            old_path = ""
        elif line.startswith("--- "):
            old_path = _path(line[4:]) or ""
        elif line.startswith("+++ "):
            name = _path(line[4:]) or old_path
            if not blocks or blocks[-1][0] != name:
                blocks.append((name, []))
        elif line.startswith(("+", "-")) and blocks:
            blocks[-1][1].append(line)
    return blocks


def unreadable_paths(diff_text: str) -> frozenset[str]:
    """The paths whose block holds a change that its `+`/`-` lines do not show."""
    path = ""
    found = set()
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            path = _header_path(line)
        elif line.startswith(UNREADABLE):
            found.add(path)
    return frozenset(found)


def _header_path(line: str) -> str:
    """`diff --git a/x b/x`: the new path, which the `+++` line repeats or corrects.

    A header that does not split (a path holding ` b/`) answers nothing, and the block is refused.
    """
    return line.partition(" b/")[2]


def _path(header: str) -> str | None:
    """The path of a `---`/`+++` header; `/dev/null` names none."""
    name: str = header.split("\t", 1)[0].strip()
    if name == "/dev/null":
        return None
    return name.removeprefix("a/").removeprefix("b/")
