"""Every app's PEP 723 block declares the packages its own import graph imports.

The runner died at import on the `factory-lab` UAT run because its block named `jsonschema` only, while
its graph also imports `yaml` through `PyYamlParser`; `uv run --no-project` installs nothing else.
"""

import ast
import re
import sys
from pathlib import Path

APPS = Path(__file__).resolve().parent
RUNTIME = APPS.parent.parent
# The distribution of every third-party module the runtime imports. A new module here is the moment to
# decide which app declares it.
DISTRIBUTIONS = {"jsonschema": "jsonschema", "yaml": "pyyaml"}
_DEPENDENCIES = re.compile(r"^# dependencies = \[(?P<items>.*)\]$", re.MULTILINE)
_SPECIFIER = re.compile(r"[<>=!~\[ ]")


def _declared(app: Path) -> list[str] | None:
    """The `dependencies` of an app's script block, or None when it carries none."""
    found = _DEPENDENCIES.search(app.read_text(encoding="utf-8"))
    return None if found is None else list(ast.literal_eval(f"[{found['items']}]"))


def _needed(module: str, seen: set[str]) -> set[str]:
    """The third-party top-level modules an app imports, through every `celestia` module it reaches."""
    path = _path(module)
    if path is None or module in seen:
        return set()
    seen.add(module)
    imported: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module)
    third_party: set[str] = set()
    for name in imported:
        top = name.split(".")[0]
        if name.startswith("celestia"):
            third_party |= _needed(name, seen)
        elif top not in sys.stdlib_module_names and top != "__future__":
            third_party.add(top)
    return third_party


def _path(module: str) -> Path | None:
    """The file of a `celestia` module, or None when the name is not one."""
    relative = RUNTIME / Path(*module.split("."))
    for candidate in (relative.with_suffix(".py"), relative / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _distribution(module: str) -> str:
    assert module in DISTRIBUTIONS, f"name the distribution of {module} in DISTRIBUTIONS"
    return DISTRIBUTIONS[module]


def _names(entries: list[str]) -> set[str]:
    """The distribution names of script-block entries, version specifiers dropped."""
    return {_SPECIFIER.split(entry, maxsplit=1)[0].lower().replace("_", "-") for entry in entries}


def _apps() -> list[Path]:
    """Every app with a script block; `factory_exec` declares none and imports the standard library only."""
    return [
        app
        for app in sorted(APPS.glob("*.py"))
        if not app.stem.startswith(("test_", "_")) and _declared(app) is not None
    ]


def test_should_read_the_declared_dependencies_when_the_runner_block_is_read():
    # Arrange
    app = APPS / "runner_app.py"

    # Act
    declared = _declared(app)

    # Assert
    assert declared == ["jsonschema==4.26.0", "pyyaml==6.0.2"]


def test_should_reach_pyyaml_through_the_runner_when_the_graph_is_walked():
    # Arrange
    module = "celestia.apps.runner_app"

    # Act
    needed = _needed(module, set())

    # Assert
    assert {"jsonschema", "yaml"} <= needed


def test_should_declare_every_third_party_import_when_an_app_carries_a_script_block():
    # Arrange
    apps = _apps()

    # Act
    missing = {
        app.name: sorted(
            {_distribution(module) for module in _needed(f"celestia.apps.{app.stem}", set())}
            - _names(_declared(app) or [])
        )
        for app in apps
    }

    # Assert
    assert apps
    assert missing == {app.name: [] for app in apps}
