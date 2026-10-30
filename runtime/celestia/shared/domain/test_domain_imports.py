import ast
import sys
from pathlib import Path

DOMAIN_ROOT = Path(__file__).resolve().parent
DOMAIN_PACKAGE = "celestia.shared.domain"
# Unit tests beside domain code need their runner; nothing else outside the standard library.
TEST_ONLY_MODULES = frozenset({"pytest"})
# Standard-library modules that reach outside the process: the domain does no subprocess,
# network or file I/O.
OUTSIDE_IO_MODULES = frozenset(
    {"subprocess", "socket", "ssl", "http", "urllib", "shutil", "ftplib", "smtplib", "multiprocessing"}
)


def _imported_modules(path: Path, package: str) -> list[str]:
    modules = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                modules.append(node.module or "")
            else:
                base = package.split(".")[: len(package.split(".")) - (node.level - 1)]
                modules.append(".".join([*base, node.module] if node.module else base))
    return modules


def _is_allowed(module: str, is_test: bool) -> bool:
    top_level = module.split(".")[0]
    if top_level in OUTSIDE_IO_MODULES:
        return False
    if top_level in sys.stdlib_module_names:
        return True
    if module == DOMAIN_PACKAGE or module.startswith(DOMAIN_PACKAGE + "."):
        return True
    return is_test and top_level in TEST_ONLY_MODULES


def find_forbidden_imports(root: Path, root_package: str) -> list[str]:
    """List `<file>: <module>` for every import under root that the domain may not use."""
    forbidden = []
    for path in sorted(root.rglob("*.py")):
        relative_parts = path.relative_to(root).with_suffix("").parts
        package = ".".join([root_package, *relative_parts[:-1]])
        is_test = path.name.startswith("test_") or path.name == "conftest.py"
        for module in _imported_modules(path, package):
            if not _is_allowed(module, is_test):
                forbidden.append(f"{path.relative_to(root)}: {module}")
    return forbidden


def test_should_find_no_forbidden_import_when_domain_is_scanned():
    # Arrange
    target = find_forbidden_imports

    # Act
    forbidden = target(DOMAIN_ROOT, DOMAIN_PACKAGE)

    # Assert
    assert forbidden == []


def test_should_name_file_and_module_when_domain_imports_third_party_code(tmp_path):
    # Arrange
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "pr_grade.py").write_text("import requests\nfrom datetime import timedelta\n")
    (tmp_path / "rules" / "test_pr_grade.py").write_text("import pytest\n")
    target = find_forbidden_imports

    # Act
    forbidden = target(tmp_path, DOMAIN_PACKAGE)

    # Assert
    assert forbidden == ["rules/pr_grade.py: requests"]


def test_should_flag_relative_import_when_it_leaves_the_domain(tmp_path):
    # Arrange
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "protected_path.py").write_text(
        "from ..types import version\nfrom ...transports.cli import install_check\n"
    )
    target = find_forbidden_imports

    # Act
    forbidden = target(tmp_path, DOMAIN_PACKAGE)

    # Assert
    assert forbidden == ["rules/protected_path.py: celestia.shared.transports.cli"]


def test_should_flag_pytest_when_domain_code_that_is_not_a_test_imports_it(tmp_path):
    # Arrange
    (tmp_path / "grade.py").write_text("import pytest\n")
    target = find_forbidden_imports

    # Act
    forbidden = target(tmp_path, DOMAIN_PACKAGE)

    # Assert
    assert forbidden == ["grade.py: pytest"]


def test_should_flag_stdlib_module_when_domain_imports_outside_io(tmp_path):
    # Arrange
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "can_claim.py").write_text(
        "import subprocess\nfrom urllib.request import urlopen\n"
    )
    target = find_forbidden_imports

    # Act
    forbidden = target(tmp_path, DOMAIN_PACKAGE)

    # Assert
    assert forbidden == ["rules/can_claim.py: subprocess", "rules/can_claim.py: urllib.request"]


def test_should_allow_pytest_when_conftest_imports_it(tmp_path):
    # Arrange
    (tmp_path / "conftest.py").write_text("import pytest\n")
    target = find_forbidden_imports

    # Act
    forbidden = target(tmp_path, DOMAIN_PACKAGE)

    # Assert
    assert forbidden == []
