from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BlueprintRef:
    """One Blueprint section a Story implements: its document, heading slug and section hash (AD-19)."""

    doc: str
    anchor: str
    sha256: str


@dataclass(frozen=True)
class Story:
    """One `factory-plan.yaml` entry with its BMAD story spec, once the spec is found.

    `order` is the Story's 1-based place in the plan's one global build order; `spec_file` is None
    until BMAD has written the spec. `status` is BMAD's own value, read from that spec's frontmatter
    and never from the plan (AD-11). `dependencies` are the packages the Blueprint plans for this
    Story, as their manifest names; the risk rule reads them so a planned package raises no flag.
    """

    id: str
    unit: str
    title: str
    kind: str
    depends_on: tuple[str, ...]
    touches: tuple[str, ...]
    blueprint_refs: tuple[BlueprintRef, ...]
    order: int
    spec_file: Path | None
    status: str | None = None
    dependencies: tuple[str, ...] = ()
