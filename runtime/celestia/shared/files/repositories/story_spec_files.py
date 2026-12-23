"""The story spec files BMAD writes: find them by prefix, and read the text the rules judge.

`shared/domain/rules/story_spec.py` holds the pure rule; this module is the file read it needs.
"""

from pathlib import Path

from celestia.shared.domain.rules.story_spec import spec_folder, spec_pattern, spec_status
from celestia.shared.domain.types.product_layout import ProductLayout


def spec_matches(
    root: Path, flow: str, story_id: str, unit_id: str, layout: ProductLayout
) -> tuple[Path, ...]:
    """Every story spec a Story of this flow can have under `root`, in path order."""
    folder = root / spec_folder(flow, unit_id, layout)
    return tuple(sorted(folder.glob(spec_pattern(flow, story_id, layout)))) if folder.is_dir() else ()


def read_spec_status(spec: Path | None) -> str | None:
    """The `status:` line of the spec's frontmatter; None when it is absent or cannot be read."""
    if spec is None:
        return None
    try:
        text = spec.read_text(encoding="utf-8")
    except OSError, UnicodeDecodeError:
        return None
    return spec_status(text)
