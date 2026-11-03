"""The story spec files BMAD writes: find them by prefix, and read the text the rules judge.

`shared/domain/rules/story_spec.py` holds the pure rule; this module is the file read it needs.
"""

from pathlib import Path

from celestia.shared.domain.rules.story_spec import (
    PROJECT_FLOW,
    PROJECT_SPECS,
    QUICK_FLOW,
    QUICK_SPECS,
    spec_folder,
    spec_pattern,
    spec_status,
)


def spec_matches(root: Path, flow: str, story_id: str, unit_id: str) -> tuple[Path, ...]:
    """Every story spec a Story of this flow can have under `root`, in path order."""
    folder = root / spec_folder(flow, unit_id)
    return tuple(sorted(folder.glob(spec_pattern(flow, story_id)))) if folder.is_dir() else ()


def spec_any_flow(root: Path, story_id: str) -> tuple[Path, ...]:
    """Every story spec this Story id can have under `root`, in either flow, in path order.

    A caller with no plan cannot name the Story's flow or its work unit, and a quick-flow spec sits in
    its unit's `stories/` folder while a project-flow one sits in the implementation records.
    """
    patterns = [f"{PROJECT_SPECS}/{spec_pattern(PROJECT_FLOW, story_id)}"]
    if "." in story_id:
        patterns.append(f"{QUICK_SPECS}/*/stories/{spec_pattern(QUICK_FLOW, story_id)}")
    return tuple(sorted(path for pattern in patterns for path in root.glob(pattern)))


def read_spec_status(spec: Path | None) -> str | None:
    """The `status:` line of the spec's frontmatter; None when it is absent or cannot be read."""
    if spec is None:
        return None
    try:
        text = spec.read_text(encoding="utf-8")
    except OSError, UnicodeDecodeError:
        return None
    return spec_status(text)
