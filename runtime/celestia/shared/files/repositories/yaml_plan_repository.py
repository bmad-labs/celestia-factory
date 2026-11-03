import re
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from celestia.shared.domain.apis.schema_validator import SchemaValidator
from celestia.shared.domain.apis.yaml_parser import YamlParser
from celestia.shared.domain.entities.story import BlueprintRef, Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.plan_check import plan_problem
from celestia.shared.files.repositories import schema_files
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PLAN_PATH = ".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
PLAN_SCHEMA = "06-data-modeling/factory-plan.schema.json"
QUICK_SPECS = ".ai-aftifacts/specs"
PROJECT_SPECS = ".ai-aftifacts/implementation-artifacts"
FRONTMATTER = "---"
# BMAD 6.12.4 writes one `status:` line in a story spec's frontmatter, with the value in single quotes
# (`status: 'done'`); an unquoted or double-quoted value is the same YAML string, and a trailing `#`
# comment is not part of it.
STATUS_LINE = re.compile(r"""^status:\s*(['"]?)([A-Za-z0-9._-]+)\1\s*(?:#.*)?$""")


class YamlPlanRepository:
    """`factory-plan.yaml` in the Agent clone's `staging/`: the one plan index, read fresh on each call.

    The plan is validated against the shipped schema and the cross-field rules, then each Story's BMAD
    spec is found by its flow. The Factory never writes a plan or BMAD file.
    """

    def __init__(self, staging: Path, parser: YamlParser, validator: SchemaValidator) -> None:
        self._staging = staging
        self._parser = parser
        self._validator = validator
        self._schema: dict[str, Any] | None = None

    def work_units(self) -> list[WorkUnit]:
        return self._read()[0]

    def stories(self) -> list[Story]:
        return self._stories()

    def story(self, story_id: str) -> Story:
        for story in self._stories():
            if story.id == story_id:
                return story
        raise FactoryError(
            ErrorCode.UNKNOWN_STORY,
            f"{story_id} is not a Story in {PLAN_PATH}; add it to the plan, or use an id the plan has",
        )

    def _stories(self) -> list[Story]:
        work_units, stories = self._read()
        flows = {unit.id: unit.flow for unit in work_units}
        return [self._with_spec(story, flows[story.unit]) for story in stories]

    def _with_spec(self, story: Story, flow: str) -> Story:
        """The Story with the spec BMAD wrote for it, and the status that spec's frontmatter names."""
        spec = self._spec_file(story, flow)
        return replace(story, spec_file=spec, status=_status(spec))

    def _read(self) -> tuple[list[WorkUnit], list[Story]]:
        path = self._staging / PLAN_PATH
        if not path.exists():
            return [], []
        document: Any = self._parse(_text(path))
        if document is None:
            raise FactoryError(
                ErrorCode.PLAN_INVALID, f"{PLAN_PATH} is empty; write the plan or delete the file"
            )
        violation = self._validator.first_violation(document, self._plan_schema())
        if violation is not None:
            where = "/".join(str(part) for part in violation.path) or "plan"
            raise FactoryError(ErrorCode.PLAN_INVALID, f"{PLAN_PATH} {where}: {violation.reason}")
        work_units = [_work_unit(entry) for entry in document["work_units"]]
        stories = [_story(entry, order) for order, entry in enumerate(document["stories"], start=1)]
        problem = plan_problem(work_units, stories)
        if problem is not None:
            raise FactoryError(ErrorCode.PLAN_INVALID, f"{PLAN_PATH}: {problem}")
        return work_units, stories

    def _parse(self, text: str) -> object:
        try:
            return self._parser.parse(text)
        except ValueError as error:
            raise FactoryError(ErrorCode.PLAN_INVALID, f"{PLAN_PATH}: {error}") from None

    def _plan_schema(self) -> dict[str, Any]:
        if self._schema is None:
            self._schema = self._read_schema()
        return self._schema

    def _read_schema(self) -> dict[str, Any]:
        """The shipped schema, bundled once; a broken install names its own file instead of `CF999`.

        A file that is valid JSON but not an object (`null`, `[]`) raises `TypeError` from the bundle,
        which is the same install fault as a missing or unparsable file.
        """
        try:
            return schema_files.bundled_schema(PLAN_SCHEMA)
        except (OSError, TypeError, ValueError) as error:
            raise FactoryError(
                ErrorCode.PLAN_INVALID,
                f"The shipped plan schema {schema_files.SCHEMAS / PLAN_SCHEMA} is missing or corrupt "
                f"({error}); reinstall celestia-factory and read the plan again",
            ) from None

    def _spec_file(self, story: Story, flow: str) -> Path | None:
        """The Story's BMAD spec, found by the prefix BMAD names it with; None before BMAD writes it."""
        if flow == "quick":
            bmad_id = story.id.split(".", 1)[1]
            folder = self._staging / QUICK_SPECS / story.unit / "stories"
            pattern = f"{bmad_id}-*.md"
        else:
            folder = self._staging / PROJECT_SPECS
            pattern = f"spec-{story.id}-*.md"
        matches = sorted(folder.glob(pattern)) if folder.is_dir() else []
        if len(matches) > 1:
            found = ", ".join(path.relative_to(self._staging).as_posix() for path in matches)
            raise FactoryError(
                ErrorCode.PLAN_INVALID,
                f"{PLAN_PATH}: Story {story.id} has more than one spec file, {found}; keep one",
            )
        return matches[0] if matches else None


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise FactoryError(
            ErrorCode.PLAN_INVALID, f"{PLAN_PATH}: the plan could not be read ({error})"
        ) from None


def _status(spec: Path | None) -> str | None:
    """The `status:` line of the spec's frontmatter; None before BMAD writes the spec or the line."""
    if spec is None:
        return None
    try:
        text = spec.read_text(encoding="utf-8")
    except OSError, UnicodeDecodeError:
        return None
    for line in _frontmatter(text):
        found = STATUS_LINE.match(line)
        if found is not None:
            return found.group(2)
    return None


def _frontmatter(text: str) -> list[str]:
    """The lines between the leading `---` pair; none when the file opens with anything else."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != FRONTMATTER:
        return []
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == FRONTMATTER:
            return lines[1:index]
    return []


def _work_unit(entry: Mapping[str, Any]) -> WorkUnit:
    return WorkUnit(
        id=entry["id"],
        flow=entry["flow"],
        path=entry["path"],
        reason=entry["reason"],
        approved_by=entry.get("approved_by"),
    )


def _story(entry: Mapping[str, Any], order: int) -> Story:
    return Story(
        id=entry["id"],
        unit=entry["unit"],
        title=entry["title"],
        kind=entry["kind"],
        depends_on=tuple(entry["depends_on"]),
        touches=tuple(entry["touches"]),
        blueprint_refs=tuple(
            BlueprintRef(doc=ref["doc"], anchor=ref["anchor"], sha256=ref["sha256"])
            for ref in entry["blueprint_refs"]
        ),
        order=order,
        spec_file=None,
    )
