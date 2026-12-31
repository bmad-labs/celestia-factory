"""AD-16 step 3: what a move of `staging` since the PR's branch point may hold and still be harmless.

A Story PR's base is its grade; a Plan PR has none, so its base is the commit it branched from. The rule
keeps its meaning: the `done` commits of other Stories and a Wiki publish move `staging` without making a
merge stale, and neither does a change of the Factory itself, because no product file uses it. A Story PR
also takes the Ticket Tree commits of RD-12. Anything else does, and the PR goes back to its author (AD-6).
"""

import re
from pathlib import PurePosixPath

from celestia.shared.domain.rules.diff_paths import changes, unreadable_paths
from celestia.shared.domain.rules.story_spec import STATUS_LINE
from celestia.shared.domain.types.product_layout import ProductLayout, join

# BMAD 6.12.4: one Story's, or one Epic's, `sprint-status.yaml` line.
_SPRINT_LINE = re.compile(r"^\s*(?P<key>[A-Za-z0-9_.-]+):\s*[a-z-]+\s*$")
DONE = "done"
# The Factory's own folders. The runner runs its deployed runtime, never the branch of a PR, so a change here
# proves nothing false about the tested product. `config/` holds the commands of the Quality Contract and the
# start of the app: a change there does, unless it moves only the switches below.
FACTORY_FOLDERS = (".factory-runtime/", ".claude/", "_bmad/custom/")
PRODUCT_CHECKS = ".factory-runtime/config/"
# The Agent Profiles and the Term Sets name no check, path or start command of the product. The two folders
# are named, not the two files that do, so a file the Quality Contract calls from `config/` still counts.
HARMLESS_CONFIG = (".factory-runtime/config/profiles", ".factory-runtime/config/term-sets")
FACTORY_SETTINGS = ".factory-runtime/config/factory.toml"
# The settings that name no check, path or start command of the product and no approval of a Story. The merge
# switch lets a safe Proposal merge without the User, and `bronze_approver` says who merges a bronze Blueprint
# Change. A setting that is not in this list counts as a change of the product's checks.
FACTORY_SWITCHES = (
    "active_term_set",
    "bronze_approver",
    "budget_usd_per_day",
    "claude_code_version",
    "director_merges_proposals",
    "login_timeout_min",
    "max_labs",
    "open_browser",
    "open_iterm_on_start",
    "warn_on_battery",
)
# One whole setting on one line: a value that opens a list, a table or a multi-line string does not match.
_SWITCH_LINE = re.compile(
    rf"^(?:{'|'.join(FACTORY_SWITCHES)})\s*=\s*(?:true|false|[0-9]+(?:\.[0-9]+)?|\"[^\"\\]*\")\s*(?:#.*)?$"
)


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
    unreadable = unreadable_paths(diff_text)
    for path, lines in changes(diff_text):
        if not _harmless(path, lines, path not in unreadable, wiki, ticket_tree, layout):
            return path
    return None


def _harmless(
    path: str, lines: list[str], readable: bool, wiki: str, ticket_tree: bool, layout: ProductLayout
) -> bool:
    if wiki and (path == wiki or path.startswith(f"{wiki}/")):
        return True
    if path.startswith(FACTORY_FOLDERS) and not path.startswith(PRODUCT_CHECKS):
        return True
    if path == FACTORY_SETTINGS:
        return readable and _switches_only(lines)
    folder, _, name = path.rpartition("/")
    if folder in HARMLESS_CONFIG and name.endswith(".toml"):
        return True
    if name == layout.files.sprint_status:
        return readable and _sprint_done(lines)
    if ticket_tree and _ticket_tree_file(path, layout):
        return True
    if _story_spec(path, layout):
        return readable and _spec_done(lines)
    return False


def _switches_only(lines: list[str]) -> bool:
    """True when every changed line of `factory.toml` is one Factory switch."""
    return bool(lines) and all(_SWITCH_LINE.match(line[1:]) for line in lines)


def _story_spec(path: str, layout: ProductLayout) -> bool:
    """True for a Story spec of either flow; a quick-flow one is named by its folder, not by a prefix."""
    folder, _, name = path.rpartition("/")
    if folder and name.startswith(layout.files.story_spec_prefix) and name.endswith(".md"):
        return True
    return PurePosixPath(path).full_match(f"{join(layout.specs, '*')}/{layout.files.stories_folder}/*.md")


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


def _spec_done(lines: list[str]) -> bool:
    """True when the change moves the spec's `status:` line to `done`, quoted or not, and nothing else."""
    if [line[0] for line in lines] != ["-", "+"]:
        return False
    old, new = (STATUS_LINE.match(line[1:]) for line in lines)
    return (
        old is not None
        and new is not None
        and old.group(2) != DONE
        and new.group(2) == DONE
        and old.group("tail") == new.group("tail")
    )


def _sprint_done(lines: list[str]) -> bool:
    """True when the change moves existing sprint lines to `done` and touches nothing else."""
    added: list[re.Match[str]] = []
    removed: list[re.Match[str]] = []
    for line in lines:
        match = _SPRINT_LINE.match(line[1:])
        if match is None:
            return False
        (added if line[0] == "+" else removed).append(match)
    if not added:
        return False
    return _all_done(added) and _same_keys(added, removed)


def _all_done(matches: list[re.Match[str]]) -> bool:
    return all(match.group(0).rsplit(":", 1)[-1].strip() == DONE for match in matches)


def _same_keys(added: list[re.Match[str]], removed: list[re.Match[str]]) -> bool:
    """Each added sprint line must name a Story the removed side already had."""
    return {match.group("key") for match in added} <= {match.group("key") for match in removed}
