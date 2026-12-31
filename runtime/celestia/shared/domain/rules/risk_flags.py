"""FR-33, AD-16, AD-18: the reasons a reviewed PR is Silver, each one naming a path.

A flag is a fact the diff, the verdict or the Quality Contract shows: a path in `always_review`, a
dependency the plan does not name, a major-version upgrade, a breaking schema or API finding, or a
weakening the contract's carrier reports. The list is deduplicated and sorted, so one input set has one
answer. A compatible upgrade, a removed dependency, a tightened threshold and a test file that gained
cases raise nothing: a Silver grade asks the User, and a false flag spends that attention.
"""

import json
import re
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from celestia.shared.domain.rules.quality_contract import (
    CONTRACT_PATH,
    LOOSENED_QUALITY,
    WEAKENED_TEST,
    CheckSpec,
    test_weakenings,
    weakenings,
)

ALWAYS_REVIEW = "always-review"
UNPLANNED_DEPENDENCY = "unplanned-dependency"
MAJOR_UPGRADE = "major-upgrade"
BREAKING_SCHEMA = "breaking-schema"
BREAKING_API = "breaking-api"
# The severity that sends a PR back; an approval that holds one never counts as free of risk.
BLOCKING = "blocking"

# The manifests and lockfiles the installer's stack presets ship (D28); a dependency change lives there.
MANIFEST_NAMES = (
    "package.json",
    "pyproject.toml",
    "go.mod",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "uv.lock",
    "go.sum",
)
# A breaking finding on a migration or a schema file is `breaking-schema`; every other one is `breaking-api`.
SCHEMA_GLOBS = ("**/migrations/**", "**/schema.sql", "**/*.schema.json")

_NUMBER = re.compile(r"\d+")
_REQUIREMENT = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)")
_GO_REQUIRE = re.compile(r"^\s*([^\s()]+)\s+v(\d[^\s]*)")
_PEP508_VERSION = re.compile(r"[=~!<>]=?\s*v?(\d[^\s,;]*)")
_YAML_PACKAGE = re.compile(
    r"^\s{0,4}/?(@?[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)?)@(\d[^:\s]*):"
)
_YARN_PACKAGE = re.compile(
    r"^\s{0,4}\"?(@?[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)?)@[^:\s]*\":?$"
)
_YARN_VERSION = re.compile(r"^\s+version\s+\"?v?(\d[^\s\"]*)\"?")
_GLOB_CHARS = frozenset("*?[")


@dataclass(frozen=True)
class RiskFlag:
    """One reason a PR is Silver: the flag's name, the path a reader opens, and the package it names.

    `subject` is the package and version an unplanned dependency adds (`ruff 0.17.3`), or the package
    and both versions of a major upgrade; `licence` is the
    licence the lock file names for it, or None when no manifest here holds one. The record keeps
    `{flag, path}`; the subject and the licence live in memory for the Silver text.
    """

    flag: str
    path: str
    subject: str = ""
    licence: str | None = None


def always_review_flags(paths: Iterable[str], globs: Iterable[str]) -> tuple[RiskFlag, ...]:
    """One flag per changed path the `always_review` globs cover, compared case-insensitively.

    A configured area with no glob character is the area and everything below it, so `src/payments`
    covers `src/payments/refund.py`; a glob keeps its own meaning.
    """
    wanted = tuple(glob for entry in globs if entry.strip() for glob in _area_globs(entry))
    found = []
    for path in paths:
        folded = PurePosixPath(path.casefold())
        if any(folded.full_match(glob.casefold()) for glob in wanted):
            found.append(RiskFlag(ALWAYS_REVIEW, path))
    return tuple(found)


def dependency_flags(
    manifests: Mapping[str, tuple[str, str]], planned: Iterable[str] = ()
) -> tuple[RiskFlag, ...]:
    """One flag per dependency the head manifest adds outside the plan or upgrades across a major version.

    `manifests` maps each changed manifest path to its base text and its head text. `planned` is the
    Story's `dependencies` from `factory-plan.yaml`: a package the plan names is silent, while a new name
    outside it is `unplanned-dependency` (RD-8). A removed dependency and a compatible upgrade raise
    nothing; a major upgrade of a planned package still does.
    """
    named = frozenset(_package_name(name) for name in planned)
    found = []
    for path, (base_text, head_text) in manifests.items():
        base = _dependencies(path, base_text)
        head = _dependencies(path, head_text)
        for name, version in head.items():
            if name not in base:
                if _package_name(name) not in named:
                    subject = f"{name} {version}" if version else name
                    found.append(
                        RiskFlag(
                            UNPLANNED_DEPENDENCY,
                            path,
                            subject,
                            _licence(path, head_text, name),
                        )
                    )
                continue
            if _first_number(version) > _first_number(base[name]):
                found.append(RiskFlag(MAJOR_UPGRADE, path, f"{name} {base[name]} → {version}"))
    return tuple(found)


def _licence(path: str, text: str, name: str) -> str | None:
    """The licence the lock file names for one package, or None (AC 3's measured limit).

    Only `package-lock.json` holds one in this stack: v1 under `dependencies[name].license`, v2/v3 under
    `packages["node_modules/<name>"].license`. A `pyproject.toml`, a `uv.lock` or a `go.mod` names none,
    and the runner makes no registry call.
    """
    if PurePosixPath(path).name != "package-lock.json":
        return None
    try:
        document = json.loads(text)
    except ValueError:
        return None
    if not isinstance(document, Mapping):
        return None
    packages = document.get("packages")
    if isinstance(packages, Mapping):
        for key, entry in packages.items():
            if not isinstance(key, str) or not isinstance(entry, Mapping):
                continue
            # A nested dependency sits at `node_modules/a/node_modules/<name>`.
            if key != f"node_modules/{name}" and not key.endswith(f"/node_modules/{name}"):
                continue
            if isinstance(entry.get("license"), str):
                return str(entry["license"])
    dependencies = document.get("dependencies")
    if isinstance(dependencies, Mapping):
        entry = dependencies.get(name)
        if isinstance(entry, Mapping) and isinstance(entry.get("license"), str):
            return str(entry["license"])
    return None


def _package_name(name: str) -> str:
    """A package name as npm, PyPI and Go compare it, without a version: case-folded, `_` as `-`.

    A plan entry may be written as the manifest names it (`ruff==0.17.3`, `ruff 0.17.3`,
    `left-pad@^1.2.0`), so the version and a pip extra are dropped before the comparison. A dot stays
    distinct: `a.b` is not the package `a-b`.
    """
    bare = name.strip().split("[", 1)[0]
    bare = re.split(r"==|>=|<=|~=|!=|>|<|=|\s", bare, maxsplit=1)[0]
    if bare.startswith("@"):
        scope, _, rest = bare.partition("/")
        bare = f"{scope}/{rest.split('@', 1)[0]}"
    else:
        bare = bare.split("@", 1)[0]
    return re.sub(r"[-_]+", "-", bare).casefold()


def finding_flags(
    findings: Iterable[Mapping[str, object]], changed_paths: Sequence[str]
) -> tuple[RiskFlag, ...]:
    """One flag per finding the Review Lead marked `breaking`, or that is `blocking`: `breaking-schema` on a
    migration, else `breaking-api`.

    Any other finding raises nothing: the grade already refuses a finding that is not settled, and a settled
    small one is no risk to ask the User about. The flag names the finding's own path; a finding about the PR
    as a whole names the first changed path.
    """
    fallback = changed_paths[0] if changed_paths else None
    found = []
    for finding in findings:
        if finding.get("breaking") is not True and finding.get("severity") != BLOCKING:
            continue
        path = finding.get("path")
        if not isinstance(path, str) or not path:
            path = fallback
        if path is None:
            continue
        flag = BREAKING_SCHEMA if _schema_path(path) else BREAKING_API
        found.append(RiskFlag(flag, path))
    return tuple(found)


def quality_flags(
    contract_base: Sequence[CheckSpec],
    contract_head: Sequence[CheckSpec],
    tests_base: Mapping[str, str],
    tests_head: Mapping[str, str],
) -> tuple[RiskFlag, ...]:
    """A `loosened-quality` flag at the contract for each weakening, and `weakened-test` at each test."""
    found = [
        RiskFlag(LOOSENED_QUALITY, CONTRACT_PATH)
        for weakening in weakenings(contract_base, contract_head)
        if weakening.grade_flag
    ]
    found += [
        RiskFlag(WEAKENED_TEST, weakening.subject)
        for weakening in test_weakenings(tests_base, tests_head)
        if weakening.grade_flag
    ]
    return tuple(found)


def risk_flags(*groups: Iterable[RiskFlag]) -> tuple[RiskFlag, ...]:
    """Every group's flags, deduplicated and sorted, so one input set has one answer.

    The key is `(flag, path, subject)`: one manifest that adds three packages raises three flags, each
    naming its own package, and a flag repeated across groups collapses to one.
    """
    unique = {(flag.flag, flag.path, flag.subject): flag for group in groups for flag in group}
    return tuple(unique[key] for key in sorted(unique))


def _dependencies(path: str, text: str) -> dict[str, str | None]:
    """One manifest's or lockfile's dependencies: each name and the first number of its version, or None."""
    if not text.strip():
        return {}
    name = PurePosixPath(path).name
    try:
        if name == "package.json":
            return _package_json(text)
        if name == "package-lock.json":
            return _package_lock(text)
        if name == "pyproject.toml":
            return _pyproject(text)
        if name in ("poetry.lock", "uv.lock"):
            return _toml_packages(text)
        if name == "go.mod":
            return _go_mod(text)
        if name == "go.sum":
            return _go_sum(text)
        if name in ("pnpm-lock.yaml", "yarn.lock"):
            return _yaml_lock(text, name)
    except ValueError, tomllib.TOMLDecodeError:
        return {}
    return {}


def _package_json(text: str) -> dict[str, str | None]:
    document = json.loads(text)
    found: dict[str, str | None] = {}
    if not isinstance(document, Mapping):
        return found
    for field in ("dependencies", "devDependencies"):
        entries = document.get(field)
        if isinstance(entries, Mapping):
            found.update(
                {str(name): version for name, version in entries.items() if isinstance(version, str)}
            )
    return found


def _pyproject(text: str) -> dict[str, str | None]:
    document = tomllib.loads(text)
    project = document.get("project")
    found: dict[str, str | None] = {}
    if isinstance(project, Mapping):
        _pep508(project.get("dependencies"), found)
        optional = project.get("optional-dependencies")
        if isinstance(optional, Mapping):
            for group in optional.values():
                _pep508(group, found)
    groups = document.get("dependency-groups")
    if isinstance(groups, Mapping):
        for group in groups.values():
            _pep508(group, found)
    return found


def _pep508(entries: object, found: dict[str, str | None]) -> None:
    if not isinstance(entries, list):
        return
    for entry in entries:
        if not isinstance(entry, str):
            continue
        match = _REQUIREMENT.match(entry.strip())
        if match is None:
            continue
        version = _PEP508_VERSION.search(entry)
        found[match.group(1)] = version.group(1) if version is not None else None


def _go_mod(text: str) -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    in_block = False
    for line in text.splitlines():
        entry = line.split("//", 1)[0].strip()
        if entry.startswith("require ("):
            in_block = True
            continue
        if in_block and entry == ")":
            in_block = False
            continue
        if entry.startswith("require "):
            entry = entry.removeprefix("require ").strip()
        elif not in_block:
            continue
        match = _GO_REQUIRE.match(entry)
        if match is not None:
            found[match.group(1)] = match.group(2)
    return found


def _go_sum(text: str) -> dict[str, str | None]:
    """`go.sum`: one `module version hash` line each; a `/go.mod` line names the same module."""
    found: dict[str, str | None] = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 2:
            found[fields[0]] = fields[1].removeprefix("v").removesuffix("/go.mod")
    return found


def _package_lock(text: str) -> dict[str, str | None]:
    """`package-lock.json`, v1's `dependencies` tree or v2/v3's `packages` map."""
    document = json.loads(text)
    found: dict[str, str | None] = {}
    if not isinstance(document, Mapping):
        return found
    packages = document.get("packages")
    if isinstance(packages, Mapping):
        for key, entry in packages.items():
            if not isinstance(entry, Mapping) or not isinstance(entry.get("version"), str):
                continue
            name = str(key).rsplit("node_modules/", 1)[-1] if "node_modules/" in str(key) else None
            if name:
                found[name] = str(entry["version"])
    dependencies = document.get("dependencies")
    if isinstance(dependencies, Mapping):
        _lock_dependencies(dependencies, found)
    return found


def _lock_dependencies(entries: Mapping[str, object], found: dict[str, str | None]) -> None:
    for name, entry in entries.items():
        if not isinstance(entry, Mapping):
            continue
        if isinstance(entry.get("version"), str):
            found[str(name)] = str(entry["version"])
        nested = entry.get("dependencies")
        if isinstance(nested, Mapping):
            _lock_dependencies(nested, found)


def _toml_packages(text: str) -> dict[str, str | None]:
    """`poetry.lock` and `uv.lock`: one `[[package]]` table per dependency, never the project itself."""
    document = tomllib.loads(text)
    packages = document.get("package")
    if not isinstance(packages, list):
        return {}
    found: dict[str, str | None] = {}
    for entry in packages:
        if not isinstance(entry, Mapping):
            continue
        name, version = entry.get("name"), entry.get("version")
        if not isinstance(name, str) or _is_project_root(entry):
            continue
        if isinstance(version, (int, float)):
            version = str(version)
        elif not isinstance(version, str):
            continue
        found[name] = version
    return found


def _is_project_root(entry: Mapping[str, object]) -> bool:
    """A `uv.lock` row that is the product's own package: `source = { editable = "." }` or `{ virtual = "." }`."""
    source = entry.get("source")
    if not isinstance(source, Mapping):
        return False
    return source.get("editable") == "." or source.get("virtual") == "."


def _yaml_lock(text: str, name: str) -> dict[str, str | None]:
    """`pnpm-lock.yaml` and `yarn.lock`: a package entry's name and the version line under it."""
    found: dict[str, str | None] = {}
    pending = ""
    for line in text.splitlines():
        match = _YAML_PACKAGE.match(line)
        if match is not None:
            found[match.group(1)] = match.group(2)
            pending = ""
            continue
        if name != "yarn.lock":
            continue
        match = _YARN_PACKAGE.match(line)
        if match is not None:
            pending = match.group(1)
            continue
        match = _YARN_VERSION.match(line)
        if match is not None and pending:
            found[pending] = match.group(1)
            pending = ""
    return found


def _area_globs(glob: str) -> tuple[str, ...]:
    """A configured area: bare text matches the file itself and everything below it."""
    area = PurePosixPath(glob.strip()).as_posix()
    if _GLOB_CHARS & set(area):
        return (area,)
    return (area, f"{area}/**")


def _first_number(version: str | None) -> int:
    """The first number of a version string; a missing number compares as 0, so it raises no upgrade."""
    match = _NUMBER.search(version or "")
    return int(match.group()) if match is not None else 0


def _schema_path(path: str) -> bool:
    return any(PurePosixPath(path).full_match(glob) for glob in SCHEMA_GLOBS)
