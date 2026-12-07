"""AD-16 step 3: what a move of `staging` since the PR's branch point may hold and still be harmless.

A Story PR's base is its grade; a Plan PR has none, so its base is the commit it branched from. The rule
keeps its meaning: the `done` commits of other Stories and a Wiki publish move `staging` without making a
merge stale. A Story PR also takes the Ticket Tree commits of RD-12. Anything else does, and the PR goes
back to its author (AD-6).
"""

import re

from celestia.shared.domain.rules.build_result import PLAN_FILE
from celestia.shared.domain.rules.diff_paths import changes

# BMAD 6.12.4: one Story's, or one Epic's, `sprint-status.yaml` line.
_SPRINT_LINE = re.compile(r"^\s*(?P<key>[A-Za-z0-9_.-]+):\s*[a-z-]+\s*$")
# A Story spec's frontmatter status line, the other half of a `done` commit.
_SPEC_LINE = re.compile(r"^\s*status:\s*[a-z-]+\s*$")
_SPEC_FILE = re.compile(r"/spec-[^/]+\.md$")
# RD-12's harmless paths, matched exactly: a product file whose base name looks like one is not harmless.
_IMPLEMENTATION = ".ai-aftifacts/implementation-artifacts"
_QUICK = ".ai-aftifacts/specs"
_PLAN_PATH = f"{_IMPLEMENTATION}/{PLAN_FILE}"
_PROJECT_SPEC = re.compile(rf"^{re.escape(_IMPLEMENTATION)}/spec-[^/]+\.md$")
_QUICK_SPEC = re.compile(rf"^{re.escape(_QUICK)}/[^/]+/stories/[^/]+\.md$")
_QUICK_UNIT_FILE = re.compile(rf"^{re.escape(_QUICK)}/[^/]+/(stories\.yaml|SPEC\.md)$")
_PROJECT_RETRO = re.compile(rf"^{re.escape(_IMPLEMENTATION)}/epic-[^/]+-retro-[^/]+\.md$")
_QUICK_RETRO = re.compile(rf"^{re.escape(_QUICK)}/[^/]+/RETROSPECTIVE\.md$")
DONE = "done"


def staging_move_harmless(diff_text: str, wiki_path: str, ticket_tree: bool = False) -> bool:
    """The boolean face of `staging_move_offender`: True when that rule names no offender.

    Production reads the offender, to name the path in `CF402`; the boolean answer stays the rule's other
    entry point, and the tests read it.
    """
    return staging_move_offender(diff_text, wiki_path, ticket_tree) is None


def staging_move_offender(diff_text: str, wiki_path: str, ticket_tree: bool = False) -> str | None:
    """The first changed path that is not harmless for this PR kind, or None.

    A path whose content the diff cannot show — a rename, a mode change, a binary file — is not harmless:
    the runner merges what it can read. `ticket_tree` is the Story path's wider rule (RD-12).
    """
    wiki = wiki_path.strip().strip("/")
    for path, lines in changes(diff_text):
        if not _harmless(path, lines, wiki, ticket_tree):
            return path
    return None


def _harmless(path: str, lines: list[str], wiki: str, ticket_tree: bool) -> bool:
    if wiki and (path == wiki or path.startswith(f"{wiki}/")):
        return True
    if path.endswith("sprint-status.yaml"):
        return _only_done(lines, _SPRINT_LINE)
    if ticket_tree and _ticket_tree_file(path):
        return True
    if _SPEC_FILE.search(path):
        return _only_done(lines, _SPEC_LINE)
    return False


def _ticket_tree_file(path: str) -> bool:
    """True for RD-12's harmless paths: the plan file, a Story spec of either flow, a retro file.

    The path is matched whole, so a product file that happens to be named `factory-plan.yaml` or
    `RETROSPECTIVE.md` is not harmless (BH F6).
    """
    return bool(
        path == _PLAN_PATH
        or _PROJECT_SPEC.match(path)
        or _QUICK_SPEC.match(path)
        or _QUICK_UNIT_FILE.match(path)
        or _PROJECT_RETRO.match(path)
        or _QUICK_RETRO.match(path)
    )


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
