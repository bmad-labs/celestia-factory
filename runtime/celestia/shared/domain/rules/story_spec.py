"""BMAD's two story-spec layouts, and the `status:` line every Story status read comes from (AD-6).

A quick-flow Story spec is `<spec-slug>/stories/<id>-<slug>.md`; a project-flow one is
`spec-<epic>-<story>-<slug>.md` in the implementation records. BMAD picks the slug, so both are found by a
prefix. This module holds the rules over text; `shared/files/repositories/story_spec_files.py` reads the
files and hands the text in. The same rule reads the plan's `staging/` tree and a Story worktree: a plan
that has not caught up with a Lab run holds no spec for that Story, and its worktree does.
"""

import fnmatch
import re
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

QUICK_SPECS = ".ai-aftifacts/specs"
PROJECT_SPECS = ".ai-aftifacts/implementation-artifacts"
FRONTMATTER = "---"
PROJECT_FLOW = "project"
QUICK_FLOW = "quick"
# A UTF-8 BOM, or a blank line before the opening `---`, does not make the frontmatter unreadable.
BOM = "\ufeff"
# BMAD 6.12.4 writes one `status:` line in a story spec's frontmatter, with the value in single quotes
# (`status: 'done'`); an unquoted or double-quoted value is the same YAML string, and a trailing `#`
# comment is not part of it. `tail` keeps that comment, so a rewrite moves the value alone.
STATUS_LINE = re.compile(r"""^status:\s*(['"]?)([A-Za-z0-9._-]+)\1(?P<tail>\s*(?:#.*)?)$""")


def spec_folder(flow: str, unit_id: str) -> Path:
    """The folder a Story's spec lives in, relative to the tree's root."""
    if flow == QUICK_FLOW:
        return Path(QUICK_SPECS) / unit_id / "stories"
    return Path(PROJECT_SPECS)


def spec_pattern(flow: str, story_id: str) -> str:
    """The file-name pattern BMAD gives a Story's spec."""
    prefix = story_id.split(".", 1)[1] if flow == QUICK_FLOW else story_id
    return f"{prefix}-*.md" if flow == QUICK_FLOW else f"spec-{prefix}-*.md"


def quick_unit(story_id: str) -> str:
    """The work unit of a quick-flow Story: `spec-<spec-slug>` (AD-6, `designs/README.md:62`)."""
    return f"spec-{story_id.split('.', 1)[0]}"


def spec_hint(story_id: str) -> str:
    """The file pattern a Story's spec should match, relative to the tree's root.

    A caller with no plan cannot name the Story's flow, but the id does: a quick-flow id holds a dot.
    """
    if "." in story_id:
        folder = spec_folder(QUICK_FLOW, quick_unit(story_id)).as_posix()
        return f"{folder}/{spec_pattern(QUICK_FLOW, story_id)}"
    return f"{PROJECT_SPECS}/{spec_pattern(PROJECT_FLOW, story_id)}"


def spec_paths(found: Iterable[str], story_id: str) -> tuple[str, ...]:
    """This Story's spec paths among `found`, the file paths one commit holds, relative to its root.

    The commit is what the branch pushes, so a spec the worktree deleted or renamed away still counts,
    and a draft the Dev Agent never committed is not one the PR carries.
    """
    folders = _spec_name_patterns(story_id)
    matches = []
    for path in found:
        folder, _, name = path.rpartition("/")
        if any(folder == wanted and fnmatch.fnmatch(name, pattern) for wanted, pattern in folders):
            matches.append(path)
    return tuple(sorted(matches))


def _spec_name_patterns(story_id: str) -> tuple[tuple[str, str], ...]:
    """The folder and the file-name pattern of a spec for this Story, in the flow its id names."""
    wanted = [(PROJECT_SPECS, spec_pattern(PROJECT_FLOW, story_id))]
    if "." in story_id:
        folder = spec_folder(QUICK_FLOW, quick_unit(story_id)).as_posix()
        wanted.append((folder, spec_pattern(QUICK_FLOW, story_id)))
    return tuple(wanted)


def spec_slug(spec: Path, flow: str, story_id: str) -> str:
    """The slug BMAD wrote into a story spec's file name, after the Story's own prefix."""
    prefix = f"{story_id.split('.', 1)[1]}-" if flow == QUICK_FLOW else f"spec-{story_id}-"
    return spec.stem.removeprefix(prefix)


def spec_problem(matches: tuple[Path, ...], root: Path, story_id: str) -> str | None:
    """The one problem more than one spec for a Story makes, naming both files; None when one or none."""
    if len(matches) < 2:
        return None
    found = ", ".join(path.relative_to(root).as_posix() for path in matches)
    return f"Story {story_id} has more than one spec file, {found}; keep one"


def spec_status(text: str | None) -> str | None:
    """The `status:` line of the spec's frontmatter; None before BMAD writes the spec or the line."""
    if text is None:
        return None
    for line in frontmatter_lines(text):
        found = STATUS_LINE.match(line)
        if found is not None:
            return found.group(2)
    return None


def story_of_spec(path: str) -> str | None:
    """The Factory Story id a spec path names, in either flow; None for a path that is not a spec.

    A project-flow spec is `spec-<epic>-<story>-<slug>.md`; a quick-flow one is
    `<spec-slug>/stories/<n>-<slug>.md`, whose Story id is `<spec-slug>.<n>` (AD-6). The slug is BMAD's,
    so only the prefix is read.
    """
    parts = PurePosixPath(path).parts
    name = parts[-1] if parts else ""
    project = re.fullmatch(r"spec-(\d+-\d+)-.+\.md", name)
    if project is not None and parts[:2] == PurePosixPath(PROJECT_SPECS).parts and len(parts) == 3:
        return project.group(1)
    quick = re.fullmatch(r"(\d+)-.+\.md", name)
    if (
        quick is not None
        and len(parts) == 5
        and parts[:2] == PurePosixPath(QUICK_SPECS).parts
        and parts[3] == "stories"
        and parts[2].startswith("spec-")
    ):
        return f"{parts[2][len('spec-') :]}.{quick.group(1)}"
    return None


def frontmatter_lines(text: str) -> list[str]:
    """The lines between the leading `---` pair; none when the file opens with anything else."""
    lines = text.removeprefix(BOM).splitlines()
    start = next((index for index, line in enumerate(lines) if line.strip()), None)
    if start is None or lines[start].strip() != FRONTMATTER:
        return []
    for index, line in enumerate(lines[start + 1 :], start=start + 1):
        if line.strip() == FRONTMATTER:
            return lines[start + 1 : index]
    return []
