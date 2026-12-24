"""No Factory code path pushes to `main`, and one alone merges into it: `merge-proposal` (AD-7, AD-9, AD-16).

The guard is structural because the falsifying input is a new call, not a behaviour: the test reads the
runtime as AST, finds every `merge_pr` call site, and proves each merge path's own `push` names the PR's
head branch and nothing named `main`. The design names the merge call sites — a Story merge in
`ExecuteRequestUseCase`, the merge at a head it shares with `MergeProposalUseCase`, and the runner's Wiki
publish (`github.md:30,39,40`) — so all are read here, and another one fails the test until the design names it. `stage` and `process` calls are out of scope: this test
is about the two writes that can move a release branch.
"""

import ast
from pathlib import Path

import pytest

RUNTIME = Path(__file__).resolve().parents[3]
MERGE_PATH = "modules/delivery/usecases/execute_request_usecase.py"
WIKI_PUBLISH_PATH = "modules/publishing/commands/handlers/publish_wiki_handler.py"
MERGE_AT_HEAD_PATH = "modules/delivery/usecases/pr_merge.py"
PROPOSAL_PATH = "modules/delivery/usecases/merge_proposal_usecase.py"
MERGE_PATHS = (MERGE_PATH, MERGE_AT_HEAD_PATH, WIKI_PUBLISH_PATH)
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


def test_should_name_the_designed_merge_call_sites_when_the_runtime_is_read():
    # Arrange
    sources = _sources()

    # Act
    callers = [path.relative_to(RUNTIME).as_posix() for path in sources if _calls(path, "merge_pr")]

    # Assert
    assert sorted(callers) == sorted(MERGE_PATHS)


def test_should_let_only_the_two_gate_merges_use_the_merge_at_a_head_when_the_runtime_is_read():
    # Arrange
    sources = _sources()

    # Act
    users = [
        path.relative_to(RUNTIME).as_posix()
        for path in sources
        if any(isinstance(node, ast.alias) and node.name == "merge_at_head" for node in ast.walk(_tree(path)))
    ]

    # Assert
    assert sorted(users) == sorted((MERGE_PATH, PROPOSAL_PATH))


@pytest.mark.parametrize("merge_path", [MERGE_PATH, MERGE_AT_HEAD_PATH])
def test_should_name_no_main_branch_in_a_merge_or_a_push_when_the_merge_path_is_read(merge_path):
    # Arrange
    path = RUNTIME / merge_path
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
