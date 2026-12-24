import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

# The commands the User runs in the product; the Factory installs nothing (CAP-6, G4).
BMAD_INSTALL_COMMAND = "npx bmad-method@6.12.4 install"
FACTORY_INSTALL_COMMAND = "npx celestia-factory install"

_NEED = re.compile(r"^(?P<name>[a-z0-9][a-z0-9-]*)(?: \(fallback (?P<fallback>[a-z0-9][a-z0-9-]*)\))?$")
_REQUIRES = "requires-skills:"


@dataclass(frozen=True)
class SkillNeed:
    """One skill a Role skill names, and the skill that stands in for it when it is absent."""

    role: str
    name: str
    fallback: str | None = None


@dataclass(frozen=True)
class ProductSkills:
    """The Role skills a product holds and the skills they name."""

    roles: tuple[str, ...]
    needs: tuple[SkillNeed, ...]


def named_skills(role: str, text: str) -> tuple[SkillNeed, ...]:
    """Read the `requires-skills` frontmatter line of one Role skill.

    A Role skill that names no BMAD skill carries no line and answers no need. A file with no readable
    frontmatter, an empty `requires-skills:` line, an item that does not name a skill, a fallback that
    names the skill itself, or a fallback of a fallback is refused rather than guessed. A YAML comment,
    one pair of quotes, or an inline list is accepted.
    """
    lines = _frontmatter(text)
    if not lines:
        raise ValueError(f"{role}: the file has no readable frontmatter")
    line = next((line for line in lines if line.strip().startswith(_REQUIRES)), None)
    if line is None:
        return ()
    value = line.strip()[len(_REQUIRES) :].strip()
    items = _items(value)
    if not items:
        raise ValueError(f"{role}: `{_REQUIRES}` names no skill")
    return tuple(_need(role, item) for item in items)


def missing_skills(needs: Iterable[SkillNeed], exists: Callable[[str], bool]) -> tuple[SkillNeed, ...]:
    """The needs neither their named skill nor their fallback satisfies."""
    return tuple(need for need in needs if not _satisfied(need, exists))


def resolved_skill(need: SkillNeed, exists: Callable[[str], bool]) -> str | None:
    """The installed skill that satisfies a need: the named one first, then its fallback."""
    if exists(need.name):
        return need.name
    if need.fallback is not None and exists(need.fallback):
        return need.fallback
    return None


def skill_lines(needs: Iterable[SkillNeed], exists: Callable[[str], bool]) -> tuple[str, ...]:
    """One line per satisfied need, naming the fallback when it is the one that satisfies it."""
    lines = []
    for need in needs:
        resolved = resolved_skill(need, exists)
        if resolved == need.name:
            lines.append(f"{need.role}: {need.name} ok")
        elif resolved is not None:
            lines.append(f"{need.role}: {need.name} (fallback {need.fallback}) ok")
    return tuple(lines)


def missing_skill_message(
    needs: Iterable[SkillNeed], product: Path, action: str = "then run the check again"
) -> str:
    """One sentence naming every distinct missing skill, the product path and the BMAD command."""
    named = _join(_distinct([_need_text(need) for need in needs]))
    return f"The product at {product} is missing {named}; run `{BMAD_INSTALL_COMMAND}` in {product}, {action}"


def not_pushed_message(needs: Iterable[SkillNeed], product: Path) -> str:
    """One sentence for skills the checkout holds but `origin/staging` does not."""
    named = _join(_distinct([_need_text(need) for need in needs]))
    return (
        f"The product at {product} is missing {named} from origin/staging; commit and push the skills "
        "to origin/staging, then start again"
    )


def role_skill_message(needs: Iterable[SkillNeed], worktree: Path, stale_note: str | None = None) -> str:
    """One sentence for a Role worktree that lacks a declared skill.

    `stale_note` is why the start did not move the worktree to `origin/staging`, with its remedy.
    """
    named = _join(_distinct([_need_text(need) for need in needs]))
    if stale_note is not None:
        return f"The {worktree.name} worktree at {worktree} is missing {named}. {stale_note}"
    return (
        f"The {worktree.name} worktree at {worktree} is missing {named}; push or discard its work so it "
        "can follow origin/staging, then start again"
    )


def missing_factory_message(product: Path) -> str:
    """One sentence for a product with no Role skill or no readable declaration: reinstall the Factory."""
    folder = product / ".claude" / "skills"
    return (
        f"The product at {product} has no factory-* skill with a `requires-skills` line under {folder}; "
        f"run `{FACTORY_INSTALL_COMMAND}` in {product}, then run the check again"
    )


def _need(role: str, item: str) -> SkillNeed:
    if item.count("(fallback") > 1:
        raise ValueError(f"{role}: `{_REQUIRES} {item}` names a fallback of a fallback")
    match = _NEED.match(item)
    if match is None:
        raise ValueError(
            f"{role}: `{_REQUIRES} {item}` does not name a skill and an optional (fallback <skill>)"
        )
    if match.group("fallback") == match.group("name"):
        raise ValueError(f"{role}: `{_REQUIRES} {item}` names the skill as its own fallback")
    return SkillNeed(role, match.group("name"), match.group("fallback"))


def _items(value: str) -> list[str]:
    """The skill items of one line: an inline list, a comment tail, and one pair of quotes accepted."""
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    items = []
    for raw in value.split(","):
        item = raw.strip()
        if not item:
            continue
        if len(item) >= 2 and item[0] in "\"'" and item[-1] == item[0]:
            item = item[1:-1].strip()
        if " #" in item:
            item = item.split(" #", 1)[0].strip()
        if item:
            items.append(item)
    return items


def _distinct(items: list[str]) -> list[str]:
    seen = set()
    distinct = []
    for item in items:
        if item not in seen:
            seen.add(item)
            distinct.append(item)
    return distinct


def _need_text(need: SkillNeed) -> str:
    if need.fallback is None:
        return need.name
    return f"{need.name} (fallback {need.fallback})"


def _join(items: list[str]) -> str:
    if len(items) == 1:
        return items[0]
    return f"{', '.join(items[:-1])} and {items[-1]}"


def _frontmatter(text: str) -> tuple[str, ...]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ()
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return tuple(lines[1:index])
    return ()


def _satisfied(need: SkillNeed, exists: Callable[[str], bool]) -> bool:
    return exists(need.name) or (need.fallback is not None and exists(need.fallback))
