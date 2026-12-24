"""AD-16 step 3: what a move of `staging` since the PR's branch point may hold and still be harmless.

A Story PR's base is its grade; a Plan PR has none, so its base is the commit it branched from. The rule
keeps its meaning: the `done` commits of other Stories and a Wiki publish move `staging` without making a
merge stale. A Story PR also takes the Ticket Tree commits of RD-12. Anything else does, and the PR goes
back to its author (AD-6).
"""

import re
from pathlib import PurePosixPath

from celestia.shared.domain.rules.diff_paths import changes
from celestia.shared.domain.types.product_layout import ProductLayout, join

# BMAD 6.12.4: one Story's, or one Epic's, `sprint-status.yaml` line.
_SPRINT_LINE = re.compile(r"^\s*(?P<key>[A-Za-z0-9_.-]+):\s*[a-z-]+\s*$")
# A Story spec's frontmatter status line, the other half of a `done` commit.
_SPEC_LINE = re.compile(r"^\s*status:\s*[a-z-]+\s*$")
DONE = "done"


def staging_move_harmless(
    diff_text: str, wiki_path: str, ticket_tree: bool = False, *, layout: ProductLayout
) -> bool:
    """The boolean face of `staging_move_offender`: True when that rule names no offender.

    Production reads the offender, to name the path in `CF402`; the boolean answer stays the rule's other
    entry point, and the tests read it.
    """
    return staging_move_offender(diff_text, wiki_path, ticket_tree, layout=layout) is None


def staging_move_offender(
    diff_text: str, wiki_path: str, ticket_tree: bool = False, *, layout: ProductLayout
) -> str | None:
    """The first changed path that is not harmless for this PR kind, or None.

    A path whose content the diff cannot show — a rename, a mode change, a binary file — is not harmless:
    the runner merges what it can read. `ticket_tree` is the Story path's wider rule (RD-12).
    """
    wiki = wiki_path.strip().strip("/")
    for path, lines in changes(diff_text):
        if not _harmless(path, lines, wiki, ticket_tree, layout):
            return path
    return None


def _harmless(path: str, lines: list[str], wiki: str, ticket_tree: bool, layout: ProductLayout) -> bool:
    if wiki and (path == wiki or path.startswith(f"{wiki}/")):
        return True
    name = path.rpartition("/")[2]
    if name == layout.files.sprint_status:
        return _only_done(lines, _SPRINT_LINE)
    if ticket_tree and _ticket_tree_file(path, layout):
        return True
    if "/" in path and name.startswith(layout.files.story_spec_prefix) and name.endswith(".md"):
        return _only_done(lines, _SPEC_LINE)
    return False


def _ticket_tree_file(path: str, layout: ProductLayout) -> bool:
    """True for RD-12's harmless paths: the plan file, a Story spec of either flow, a retro file.

    The path is matched whole, so a product file that happens to be named `factory-plan.yaml` or
    `RETROSPECTIVE.md` is not harmless (BH F6).
    """
    files = layout.files
    unit = join(layout.specs, "*")
    globs = (
        layout.plan_index,
        layout.project_spec,
        f"{unit}/{files.stories_folder}/*.md",
        f"{unit}/{files.stories}",
        f"{unit}/{files.spec}",
        join(layout.implementation_artifacts, files.epic_retro),
        f"{unit}/{files.retrospective}",
    )
    candidate = PurePosixPath(path)
    return any(candidate.full_match(glob) for glob in globs)


def _only_done(lines: list[str], pattern: re.Pattern[str]) -> bool:
    """True when the change moves existing lines to `done` and touches nothing else."""
    added: list[re.Match[str]] = []
    removed: list[re.Match[str]] = []
    for line in lines:
        match = pattern.match(line[1:])
        if match is None:
            return False
        (added if line[0] == "+" else removed).append(match)
    if not added:
        return False
    return _all_done(added) and _same_keys(added, removed)


def _all_done(matches: list[re.Match[str]]) -> bool:
    return all(match.group(0).rsplit(":", 1)[-1].strip() == DONE for match in matches)


def _same_keys(added: list[re.Match[str]], removed: list[re.Match[str]]) -> bool:
    """A spec line has no key; a sprint line must name a Story the removed side already had."""
    keys = {match.group("key") for match in added if "key" in match.groupdict()}
    if not keys:
        return True
    return keys <= {match.group("key") for match in removed if "key" in match.groupdict()}
