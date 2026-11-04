"""AD-16 step 3: what a move of `staging` since the PR's branch point may hold and still be harmless.

A Story PR's base is its grade; a Plan PR has none, so its base is the commit it branched from. The rule
keeps its meaning: the `done` commits of other Stories and a Wiki publish move `staging` without making a
merge stale. Anything else does, and the PR goes back to its author (AD-6).
"""

import re

from celestia.shared.domain.rules.diff_paths import changes

# BMAD 6.12.4: one Story's, or one Epic's, `sprint-status.yaml` line.
_SPRINT_LINE = re.compile(r"^\s*(?P<key>[A-Za-z0-9_.-]+):\s*[a-z-]+\s*$")
# A Story spec's frontmatter status line, the other half of a `done` commit.
_SPEC_LINE = re.compile(r"^\s*status:\s*[a-z-]+\s*$")
_SPEC_FILE = re.compile(r"/spec-[^/]+\.md$")
DONE = "done"


def staging_move_harmless(diff_text: str, wiki_path: str) -> bool:
    """True when every changed path is under `wiki_path`, or holds only `done` status lines.

    A path whose content the diff cannot show — a rename, a mode change, a binary file — is not harmless:
    the runner merges what it can read.
    """
    wiki = wiki_path.strip().strip("/")
    return all(_harmless(path, lines, wiki) for path, lines in changes(diff_text))


def _harmless(path: str, lines: list[str], wiki: str) -> bool:
    if wiki and (path == wiki or path.startswith(f"{wiki}/")):
        return True
    if path.endswith("sprint-status.yaml"):
        return _only_done(lines, _SPRINT_LINE)
    if _SPEC_FILE.search(path):
        return _only_done(lines, _SPEC_LINE)
    return False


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
