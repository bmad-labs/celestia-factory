from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from celestia.shared.domain.apis.schema_validator import SchemaValidator
from celestia.shared.domain.apis.yaml_parser import YamlParser
from celestia.shared.domain.entities.story import BlueprintRef, Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.plan_check import plan_problem
from celestia.shared.domain.rules.protected_path import is_blueprint_file
from celestia.shared.domain.rules.story_spec import spec_problem
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.shared.files.repositories import schema_files
from celestia.shared.files.repositories.story_spec_files import read_spec_status, spec_matches
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PLAN_SCHEMA = "06-data-modeling/factory-plan.schema.json"


class YamlPlanRepository:
    """`factory-plan.yaml` in the Agent clone's `staging/`: the one plan index, read fresh on each call.

    The plan is validated against the shipped schema and the cross-field rules, then each Story's BMAD
    spec is found by its flow. The Factory never writes a plan or BMAD file.
    """

    def __init__(
        self,
        staging: Path,
        parser: YamlParser,
        validator: SchemaValidator,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._staging = staging
        self._parser = parser
        self._validator = validator
        self._layout = layout
        self._plan = layout.plan_index
        self._schema: dict[str, Any] | None = None

    def work_units(self) -> list[WorkUnit]:
        return self._read()[0]

    def stories(self) -> list[Story]:
        return self.index()[1]

    def index(self) -> tuple[list[WorkUnit], list[Story]]:
        units, stories = self._read()
        flows = {unit.id: unit.flow for unit in units}
        return units, [self._with_spec(story, flows[story.unit]) for story in stories]

    def entries(self, text: str) -> tuple[list[WorkUnit], list[Story]]:
        if not text.strip():
            return [], []
        return self._entries(text)

    def story(self, story_id: str) -> Story:
        for story in self.index()[1]:
            if story.id == story_id:
                return story
        raise FactoryError(
            ErrorCode.UNKNOWN_STORY,
            f"{story_id} is not a Story in {self._plan}; add it to the plan, or use an id the plan has",
        )

    def _with_spec(self, story: Story, flow: str) -> Story:
        """The Story with the spec BMAD wrote for it, and the status that spec's frontmatter names."""
        spec = self._spec_file(story, flow)
        return replace(story, spec_file=spec, status=read_spec_status(spec))

    def _read(self) -> tuple[list[WorkUnit], list[Story]]:
        path = self._staging / self._plan
        if not path.exists():
            return [], []
        text = _text(path, self._plan)
        if not text.strip():
            raise FactoryError(
                ErrorCode.PLAN_INVALID, f"{self._plan} is empty; write the plan or delete the file"
            )
        return self._entries(text)

    def _entries(self, text: str) -> tuple[list[WorkUnit], list[Story]]:
        """One plan text's units and Stories, after the schema and the cross-field rules pass."""
        document: Any = self._parse(text)
        if document is None:
            raise FactoryError(
                ErrorCode.PLAN_INVALID, f"{self._plan} is empty; write the plan or delete the file"
            )
        violation = self._validator.first_violation(document, self._plan_schema())
        if violation is not None:
            where = "/".join(str(part) for part in violation.path) or "plan"
            raise FactoryError(ErrorCode.PLAN_INVALID, f"{self._plan} {where}: {violation.reason}")
        work_units = [_work_unit(entry) for entry in document["work_units"]]
        stories = [_story(entry, order) for order, entry in enumerate(document["stories"], start=1)]
        problem = plan_problem(work_units, stories) or self._ref_problem(stories)
        if problem is not None:
            raise FactoryError(ErrorCode.PLAN_INVALID, f"{self._plan}: {problem}")
        return work_units, stories

    def _ref_problem(self, stories: list[Story]) -> str | None:
        """A Blueprint ref outside the Protected Blueprint globs of `[layout]`, which is no Blueprint file."""
        for story in stories:
            for ref in story.blueprint_refs:
                if not is_blueprint_file(ref.doc, self._layout):
                    return (
                        f"Story {story.id} blueprint_refs doc {ref.doc} is not a Blueprint file; name a file "
                        f"under {', '.join(self._layout.protected_blueprint)}"
                    )
        return None

    def _parse(self, text: str) -> object:
        try:
            return self._parser.parse(text)
        except ValueError as error:
            raise FactoryError(ErrorCode.PLAN_INVALID, f"{self._plan}: {error}") from None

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
        matches = spec_matches(self._staging, flow, story.id, story.unit, self._layout)
        problem = spec_problem(matches, self._staging, story.id)
        if problem is not None:
            raise FactoryError(ErrorCode.PLAN_INVALID, f"{self._plan}: {problem}")
        return matches[0] if matches else None


def _text(path: Path, plan: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise FactoryError(ErrorCode.PLAN_INVALID, f"{plan}: the plan could not be read ({error})") from None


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
        dependencies=tuple(entry.get("dependencies", ())),
    )
