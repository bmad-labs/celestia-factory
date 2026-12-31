import json
import posixpath
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from pathlib import PurePosixPath
from typing import Any

# The BMAD layout a product gets when `factory.toml` holds no `[layout]` table (AD-6, D3).
DEFAULT_PLANNING_ARTIFACTS = ".ai-aftifacts/planning-artifacts"
DEFAULT_IMPLEMENTATION_ARTIFACTS = ".ai-aftifacts/implementation-artifacts"
DEFAULT_SPECS = ".ai-aftifacts/specs"
# Folders the Factory, git, Claude Code and BMAD own: a product artifact never sits inside one.
_RESERVED_ROOTS = (".git", ".factory-runtime", ".claude", "_bmad")
_FOLDER_KEYS = ("planning_artifacts", "implementation_artifacts", "specs", "holdouts")
_WILDCARD = re.compile(r"[*?\[]")
# `[layout.files]` names that are glob patterns; every other name is a literal file name.
_PATTERN_NAMES = ("epic_context", "epic_retro", "change_proposal")
# A neutral file name: a folder is matched by a glob when a file below it with this name is.
_PROBE = "__celestia_probe__"
# A glob segment `*` in an epic file name stands for the Epic number; every later `*` is free text.
_EPIC_NUMBER = r"([1-9][0-9]*)"


@dataclass(frozen=True)
class BlueprintPart:
    """One Blueprint part: present when a repo file matches one of `globs` (FR-1)."""

    key: str
    name: str
    globs: tuple[str, ...]
    required: bool


@dataclass(frozen=True)
class LayoutFiles:
    """`[layout.files]`: the BMAD and Factory file names, each one path segment."""

    epics: str = "epics.md"
    sprint_status: str = "sprint-status.yaml"
    stories: str = "stories.yaml"
    stories_folder: str = "stories"
    spec: str = "SPEC.md"
    retrospective: str = "RETROSPECTIVE.md"
    story_spec_prefix: str = "spec-"
    epic_context: str = "epic-*-context.md"
    epic_retro: str = "epic-*-retro-*.md"
    change_proposal: str = "sprint-change-proposal-*.md"
    factory_plan: str = "factory-plan.yaml"

    def __post_init__(self) -> None:
        for name in (entry.name for entry in fields(self)):
            value = getattr(self, name)
            if not isinstance(value, str) or not value or value in (".", "..") or "/" in value:
                raise ValueError(f"layout.files.{name}: {value!r} must be one file name with no `/`")
            if name not in _PATTERN_NAMES and _WILDCARD.search(value):
                raise ValueError(
                    f"layout.files.{name}: {value!r} is a file name, so it holds no `*`, `?` or `[`"
                )
        for name in ("epic_context", "epic_retro"):
            if "*" not in getattr(self, name):
                raise ValueError(
                    f"layout.files.{name}: {getattr(self, name)!r} needs a `*` for the Epic number"
                )


@dataclass(frozen=True)
class BlueprintGlobs:
    """`[layout.blueprint]`: repo-relative globs per part; an empty list takes the default."""

    intent: tuple[str, ...] = ()
    prd: tuple[str, ...] = ()
    architecture: tuple[str, ...] = ()
    design: tuple[str, ...] = ()
    spec: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for name in (entry.name for entry in fields(self)):
            globs = tuple(_path(f"layout.blueprint.{name}", glob) for glob in getattr(self, name))
            for glob in globs:
                if _WILDCARD.search(glob.split("/")[0]):
                    raise ValueError(
                        f"layout.blueprint.{name}: {glob!r} must start with a folder name, not a wildcard"
                    )
            object.__setattr__(self, name, globs)


@dataclass(frozen=True)
class ProductLayout:
    """`factory.toml` `[layout]`: where the product keeps its BMAD artifacts and Blueprint parts.

    The one owner of the product layout: every rule, guard and prompt reads its paths from here. Every
    path is relative to the repo root with `/`, so a part may sit outside the planning folder.
    """

    planning_artifacts: str = DEFAULT_PLANNING_ARTIFACTS
    implementation_artifacts: str = DEFAULT_IMPLEMENTATION_ARTIFACTS
    specs: str = DEFAULT_SPECS
    holdouts: str = ""
    blueprint: BlueprintGlobs = field(default_factory=BlueprintGlobs)
    files: LayoutFiles = field(default_factory=LayoutFiles)

    def __post_init__(self) -> None:
        for name in _FOLDER_KEYS:
            value = getattr(self, name)
            if name == "holdouts" and value == "":
                continue
            folder = _path(f"layout.{name}", value)
            if folder == ".":
                raise ValueError(f"layout.{name}: '.' is the repo root; name a folder below it")
            if _WILDCARD.search(folder):
                raise ValueError(f"layout.{name}: {value!r} is a folder, so it holds no `*`, `?` or `[`")
            object.__setattr__(self, name, folder)
        self._check_overlaps()

    def _check_overlaps(self) -> None:
        """Refuse folders that hold one another or that a Blueprint part glob reaches.

        A Ticket Tree folder inside a Blueprint part would be Protected, and holdouts inside a Ticket Tree
        folder or a part would be writable or counted as that part.
        """
        if _nested(self.implementation_artifacts, self.specs):
            raise ValueError(
                f"layout.specs: {self.specs!r} and implementation_artifacts {self.implementation_artifacts!r} "
                "must not be the same folder or hold one another"
            )
        holdouts = self.holdouts_folder
        for name in ("implementation_artifacts", "specs"):
            if _inside(holdouts, getattr(self, name)):
                raise ValueError(f"layout.holdouts: {holdouts!r} must not sit inside {name}")
        part_globs = [
            (key, glob)
            for key in _field_names(BlueprintGlobs)
            for glob in self._globs(key, self.planning_artifacts)
        ]
        for name, folder in (
            ("holdouts", holdouts),
            ("implementation_artifacts", self.implementation_artifacts),
            ("specs", self.specs),
        ):
            for key, glob in part_globs:
                if _reaches(glob, folder):
                    raise ValueError(f"layout.{name}: {folder!r} is matched by the {key} glob {glob!r}")

    @classmethod
    def from_document(cls, document: Any) -> ProductLayout:
        """The layout a `[layout]` table holds; ValueError or TypeError names the key of the first wrong value."""
        table = _table("layout", document, (*_FOLDER_KEYS, "blueprint", "files"))
        folders = {name: _text(f"layout.{name}", table[name]) for name in _FOLDER_KEYS if name in table}
        parts = _table("layout.blueprint", table.get("blueprint", {}), _field_names(BlueprintGlobs))
        names = _table("layout.files", table.get("files", {}), _field_names(LayoutFiles))
        return cls(
            **folders,
            blueprint=BlueprintGlobs(
                **{name: _globs(f"layout.blueprint.{name}", value) for name, value in parts.items()}
            ),
            files=LayoutFiles(
                **{name: _text(f"layout.files.{name}", value) for name, value in names.items()}
            ),
        )

    @property
    def holdouts_folder(self) -> str:
        """The Holdout Scenarios folder: `holdouts`, else `<planning>/holdouts` (AD-10)."""
        return self.holdouts or join(self.planning_artifacts, "holdouts")

    def blueprint_parts(self, base: str | None = None) -> tuple[BlueprintPart, ...]:
        """Every Blueprint part with its globs; `base` replaces the planning folder in the defaults only.

        A list set in `[layout.blueprint]` wins over `base`, as `celestia start <path>` promises.
        """
        root = self.planning_artifacts if base is None else _path("blueprint path", base)
        holdouts = self.holdouts_folder
        return (
            BlueprintPart("intent", "intent", self._globs("intent", root), required=True),
            BlueprintPart("prd", "PRD", self._globs("prd", root), required=True),
            BlueprintPart("architecture", "architecture", self._globs("architecture", root), required=True),
            BlueprintPart("design", "technical design", self._globs("design", root), required=True),
            BlueprintPart("spec", "spec", self._globs("spec", root), required=False),
            BlueprintPart("holdouts", "Holdout Scenarios", (f"{holdouts}/**",), required=False),
        )

    def _globs(self, key: str, root: str) -> tuple[str, ...]:
        configured = getattr(self.blueprint, key)
        if configured:
            return configured
        defaults = {
            "intent": ("intent/**",),
            "prd": ("prds/**",),
            "architecture": ("architecture/**",),
            "design": ("design/**", "architecture/**/designs/**"),
            "spec": (f"**/{self.files.spec}",),
        }
        return tuple(join(root, glob) for glob in defaults[key])

    @property
    def scope_globs(self) -> tuple[str, ...]:
        """The PO's Blueprint scope: intent and PRD (AD-23 Blueprint Change row)."""
        return (*self._globs("intent", self.planning_artifacts), *self._globs("prd", self.planning_artifacts))

    @property
    def design_globs(self) -> tuple[str, ...]:
        """The Architect's Blueprint scope: architecture and technical design (AD-23 Blueprint Change row)."""
        return (
            *self._globs("architecture", self.planning_artifacts),
            *self.technical_design,
        )

    @property
    def technical_design(self) -> tuple[str, ...]:
        """The design part alone, which a Story PR may change where its `touches` name it."""
        return self._globs("design", self.planning_artifacts)

    @property
    def protected_blueprint(self) -> tuple[str, ...]:
        """AD-9's Protected Blueprint globs: intent, PRD, architecture, design, and the holdouts folder."""
        return (*self.scope_globs, *self.design_globs, f"{self.holdouts_folder}/**")

    @property
    def epics(self) -> str:
        return join(self.planning_artifacts, self.files.epics)

    @property
    def change_proposal(self) -> str:
        """`bmad-correct-course` writes its proposal at the planning root, on whichever Role runs it."""
        return join(self.planning_artifacts, self.files.change_proposal)

    @property
    def sprint_status(self) -> str:
        return join(self.implementation_artifacts, self.files.sprint_status)

    @property
    def plan_index(self) -> str:
        """`factory-plan.yaml`: the one Ticket Tree file the merge path edits."""
        return join(self.implementation_artifacts, self.files.factory_plan)

    @property
    def epic_context(self) -> str:
        return join(self.implementation_artifacts, self.files.epic_context)

    @property
    def epic_retro(self) -> str:
        return join(self.implementation_artifacts, self.files.epic_retro)

    @property
    def project_spec(self) -> str:
        """The glob of every project-flow Story spec: `<implementation>/spec-*.md`."""
        return join(self.implementation_artifacts, f"{self.files.story_spec_prefix}*.md")

    @property
    def quick_retro(self) -> str:
        """The glob of every quick unit's retrospective: `<specs>/*/RETROSPECTIVE.md`."""
        return join(self.specs, f"*/{self.files.retrospective}")

    @property
    def ticket_tree(self) -> tuple[str, ...]:
        """AD-9's Ticket Tree globs: the PO's plan files, not Protected (`epics.md` at the root too)."""
        return (
            self.files.epics,
            self.epics,
            join(self.specs, "**"),
            self.project_spec,
            self.sprint_status,
            self.epic_context,
            self.plan_index,
        )

    @property
    def plan_paths(self) -> tuple[str, ...]:
        """AD-23 Plan row: the paths a Plan PR may carry."""
        return (self.epics, join(self.specs, "**"), self.sprint_status, self.epic_context, self.plan_index)

    def epic_context_pattern(self) -> re.Pattern[str]:
        """A compiled Epic context path; group 1 is the Epic number."""
        return re.compile(f"^{_name_pattern(self.implementation_artifacts, self.files.epic_context)}$")

    def epic_retro_pattern(self) -> re.Pattern[str]:
        """A project-flow retrospective path; group 1 is the Epic number."""
        return re.compile(f"^{_name_pattern(self.implementation_artifacts, self.files.epic_retro)}$")

    def environment(self) -> dict[str, str]:
        """The `CELESTIA_*` variables every Agent session gets, so a Role skill names no literal path or
        file name: the folders, one JSON glob array per part, and one `CELESTIA_FILE_<KEY>` per file name."""
        variables = {
            "CELESTIA_PLANNING_ARTIFACTS": self.planning_artifacts,
            "CELESTIA_IMPLEMENTATION_ARTIFACTS": self.implementation_artifacts,
            "CELESTIA_SPECS": self.specs,
            "CELESTIA_HOLDOUTS": self.holdouts_folder,
        }
        for part in self.blueprint_parts():
            if part.key != "holdouts":
                variables[f"CELESTIA_BLUEPRINT_{part.key.upper()}"] = json.dumps(list(part.globs))
        for name in _field_names(LayoutFiles):
            variables[f"CELESTIA_FILE_{name.upper()}"] = getattr(self.files, name)
        return variables


def join(folder: str, path: str) -> str:
    """`folder/path`, where a `.` folder is the repo root."""
    return path if folder == "." else f"{folder}/{path}"


def literal_prefix(glob: str) -> str:
    """The folder a glob can match below: its segments before the first wildcard, `.` for none.

    A glob with no wildcard names one file, so its folder is the parent.
    """
    parts = glob.split("/")
    index = next((place for place, part in enumerate(parts) if _WILDCARD.search(part)), len(parts) - 1)
    return "/".join(parts[:index]) or "."


def _name_pattern(folder: str, name: str) -> str:
    """A regex for `folder/name`: the first `*` is the Epic number, every other `*` free text."""
    first, _, rest = name.partition("*")
    body = re.escape(first) + _EPIC_NUMBER + r"[^/]+".join(re.escape(piece) for piece in rest.split("*"))
    return re.escape(join(folder, "")) + body


def _inside(path: str, folder: str) -> bool:
    """True when `path` is `folder` or below it, compared case-folded as APFS compares names."""
    path, folder = path.casefold(), folder.casefold()
    return path == folder or path.startswith(f"{folder}/")


def _nested(first: str, second: str) -> bool:
    return _inside(first, second) or _inside(second, first)


def _reaches(glob: str, folder: str) -> bool:
    """True when `glob` matches `folder` or a file below it."""
    pattern = glob.casefold()
    return any(PurePosixPath(path.casefold()).full_match(pattern) for path in (folder, f"{folder}/{_PROBE}"))


def _path(key: str, value: str) -> str:
    """`value` as a normal repo-relative path; ValueError names the key when it is not one."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key}: {value!r} must be a path below the repo root")
    normal = posixpath.normpath(value.strip())
    parts = normal.split("/")
    if normal.startswith("/") or "\\" in normal or ".." in parts:
        raise ValueError(f"{key}: {value!r} must be a path below the repo root, with no `..`")
    if parts[0].casefold() in _RESERVED_ROOTS:
        raise ValueError(f"{key}: {value!r} sits inside {parts[0]}/, which the Factory, git or BMAD owns")
    return normal


def _field_names(kind: type) -> tuple[str, ...]:
    return tuple(entry.name for entry in fields(kind))


def _table(key: str, value: Any, allowed: tuple[str, ...]) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError(f"{key}: must be a table")
    unknown = sorted(set(value) - set(allowed))
    if unknown:
        raise ValueError(f"{key}.{unknown[0]}: unknown key; the keys are {', '.join(allowed)}")
    return value


def _text(key: str, value: Any) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{key}: {value!r} must be a string")
    return value


def _globs(key: str, value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(glob, str) for glob in value):
        raise TypeError(f"{key}: must be a list of glob strings")
    return tuple(value)


# The layout of a product with no `[layout]` table; a constructor default, never a module path constant.
DEFAULT_LAYOUT = ProductLayout()
