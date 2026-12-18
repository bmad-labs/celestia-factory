"""Story 5.7 AC 4 and Story 7.7: no Factory code path pushes to or merges into `main` (AD-16, AD-7).

The guard is structural because the falsifying input is a new call, not a behaviour: the test reads the
runtime as AST, finds every `merge_pr` call site, and proves each merge path's own `push` names the PR's
head branch and nothing named `main`. The design names two merge call sites — a Story/Plan/Retro merge in
`ExecuteRequestUseCase` and the runner's Wiki publish (`github.md:30,39,40`) — so both are read here, and a
third one fails the test until the design names it. `stage` and `process` calls are out of scope: this test
is about the two writes that can move a release branch.
"""

import ast
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[3]
MERGE_PATH = "modules/delivery/usecases/execute_request_usecase.py"
WIKI_PUBLISH_PATH = "modules/publishing/commands/handlers/publish_wiki_handler.py"
MERGE_PATHS = (MERGE_PATH, WIKI_PUBLISH_PATH)
WRITES = ("merge_pr", "push")
# The main branch is the configured `MainBranch`, held as `main_branch` or `_main_branch`.
FORBIDDEN_NAMES = frozenset({"DEFAULT_MAIN_BRANCH", "MainBranch", "main_branch", "_main_branch"})
FORBIDDEN_TEXT = "main"


def _sources() -> list[Path]:
    """Every production module: a test and a fake may call the API it stands in for."""
    return [
        path
        for path in RUNTIME.rglob("*.py")
        if "__pycache__" not in path.parts and not path.name.startswith("test_") and path.name != "fakes.py"
    ]


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _calls(path: Path, name: str) -> list[ast.Call]:
    """Every `<something>.<name>(...)` call in one module."""
    return [
        node
        for node in ast.walk(_tree(path))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == name
    ]


def _names_main(expression: ast.AST) -> bool:
    """True when the expression names the configured main branch or the literal `main`."""
    for node in ast.walk(expression):
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            return True
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_NAMES:
            return True
        if isinstance(node, ast.Constant) and node.value == FORBIDDEN_TEXT:
            return True
    return False


def test_should_name_the_two_designed_merge_call_sites_when_the_runtime_is_read():
    # Arrange
    sources = _sources()

    # Act
    callers = [path.relative_to(RUNTIME).as_posix() for path in sources if _calls(path, "merge_pr")]

    # Assert
    assert sorted(callers) == sorted(MERGE_PATHS)


def test_should_name_no_main_branch_in_a_merge_or_a_push_when_the_merge_path_is_read():
    # Arrange
    path = RUNTIME / MERGE_PATH
    writes = [(name, call) for name in WRITES for call in _calls(path, name)]

    # Act
    offenders = [
        name
        for name, call in writes
        if any(
            _names_main(argument) for argument in [*call.args, *(keyword.value for keyword in call.keywords)]
        )
    ]

    # Assert
    assert offenders == []


def test_should_push_only_the_pull_requests_own_head_when_the_merge_path_pushes():
    # Arrange
    pushes = _calls(RUNTIME / MERGE_PATH, "push")

    # Act
    branches = [call.args[1] if len(call.args) > 1 else None for call in pushes]

    # Assert
    assert pushes != []
    assert all(isinstance(branch, ast.Attribute) and branch.attr == "head_branch" for branch in branches)


def test_should_name_no_main_branch_and_push_only_the_day_branch_when_the_wiki_publish_writes():
    # Arrange
    path = RUNTIME / WIKI_PUBLISH_PATH
    writes = [(name, call) for name in WRITES for call in _calls(path, name)]

    # Act
    offenders = [
        name
        for name, call in writes
        if any(
            _names_main(argument) for argument in [*call.args, *(keyword.value for keyword in call.keywords)]
        )
    ]
    branches = [call.args[1] if len(call.args) > 1 else None for call in _calls(path, "push")]

    # Assert
    assert offenders == []
    assert all(
        isinstance(branch, ast.Call) and isinstance(branch.func, ast.Name) and branch.func.id == "wiki_branch"
        for branch in branches
    )
