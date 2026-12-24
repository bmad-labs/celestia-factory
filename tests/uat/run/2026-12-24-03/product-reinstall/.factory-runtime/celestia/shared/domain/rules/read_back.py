"""The body of a Plan PR: what the PO understood, its own body, the spec it names, the always-review areas.

The Agent writes the first two parts; the spec part names each quick unit's `path` and where `bmad-spec`
came from, so the User approves a head that already holds it (FR-42); the last comes from `factory.toml`
(`always_review`, AD-22), so a plan always says whether the User has named such areas, even when the PO
forgot to mention them. FR-5 asks for these parts. The PO's body already holds `**The question**` and the
gaps it found, in that order (RD-6), so the runner adds no heading over them (R5).
"""

from collections.abc import Sequence

UNDERSTOOD = "**What I understood**"
SPEC = "**The spec**"
ALWAYS_REVIEW = "**Always review**"
NONE_NAMED = (
    "The Blueprint names no always-review areas. You can add some in `factory.toml` (`always_review`)."
)
SPEC_FROM_SKILL = (
    "`bmad-spec` comes from `.claude/skills/bmad-spec/` in this repo, and the PR already holds the "
    "`SPEC.md` it wrote."
)
SPEC_WITHOUT_BMAD = (
    "BMAD is not installed in this repo: the PO wrote `SPEC.md` in the `bmad-spec` layout, and the PR "
    "already holds it."
)


def read_back(
    summary: str,
    body: str,
    always_review: Sequence[str],
    spec_paths: Sequence[str],
    bmad_installed: bool,
) -> str:
    """The sections in the order the User reads them: understood, the PO's body, the spec, always review."""
    areas = "\n".join(f"- `{area}`" for area in always_review)
    parts = [UNDERSTOOD, summary.strip(), body.strip()]
    if spec_paths:
        paths = "\n".join(f"- `{path}`" for path in spec_paths)
        parts += [SPEC, paths, SPEC_FROM_SKILL if bmad_installed else SPEC_WITHOUT_BMAD]
    parts += [ALWAYS_REVIEW, areas or NONE_NAMED]
    return "\n\n".join(parts)
