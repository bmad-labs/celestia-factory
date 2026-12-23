"""Read the PO skill's text, because that text is the deliverable the tests assert."""

import re
from pathlib import Path

from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT

SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-po" / "SKILL.md"


def section(heading: str, skill: Path = SKILL) -> str:
    """Return the lines from `heading` to the next level-1..3 heading, fences kept whole."""
    lines = skill.read_text(encoding="utf-8").splitlines()
    start = lines.index(heading)
    end = len(lines)
    fenced = False
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("```"):
            fenced = not fenced
            continue
        if not fenced and re.match(r"^#{1,3} ", lines[index]):
            end = index
            break
    return "\n".join(lines[start:end])


def with_layout(text: str) -> str:
    """`text` with each `$CELESTIA_*` name the skill writes replaced by its default layout value, and the
    examples' `<PRD file>` by a file the default PRD glob matches."""
    for name, value in sorted(DEFAULT_LAYOUT.environment().items(), key=lambda item: -len(item[0])):
        text = text.replace(f"${name}", value)
    return text.replace("<PRD file>", f"{DEFAULT_LAYOUT.planning_artifacts}/prds/prd.md")


def plan_example(heading: str) -> str:
    """The one ```yaml block of `heading` that opens with `version: 1`, with the default layout's paths."""
    blocks: list[str] = []
    block: list[str] = []
    fenced = False
    for line in section(heading).splitlines():
        if line == "```yaml":
            fenced, block = True, []
            continue
        if fenced and line == "```":
            blocks.append("\n".join(block) + "\n")
            fenced = False
            continue
        if fenced:
            block.append(line)
    examples = [text for text in blocks if text.startswith("version: 1")]
    assert len(examples) == 1, f"{SKILL} needs one plan example in {heading}, found {len(examples)}"
    return with_layout(examples[0])
