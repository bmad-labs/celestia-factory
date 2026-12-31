"""Story 5.6: `risk_flags` names each reason a PR is Silver, and raises nothing for a harmless change.

One case per flag and one per "raises nothing" row: an added name, a major bump, a compatible bump, a
removed dependency, a non-manifest change, all three manifests, a blocking migration finding, a blocking
finding elsewhere, a `should-fix` finding, a blocking finding with no path, a lowered and a tightened
threshold, a shrunken and a grown test file, two rules at once, a shuffled path list, and the deferred
dependency judgement the spec names.
"""

import pytest

from celestia.shared.domain.rules.quality_contract import CONTRACT_PATH, CheckSpec
from celestia.shared.domain.rules.risk_flags import (
    ALWAYS_REVIEW,
    BREAKING_API,
    BREAKING_SCHEMA,
    LOOSENED_QUALITY,
    MAJOR_UPGRADE,
    UNPLANNED_DEPENDENCY,
    WEAKENED_TEST,
    RiskFlag,
    always_review_flags,
    dependency_flags,
    finding_flags,
    quality_flags,
    risk_flags,
)

BEFORE = (CheckSpec(name="coverage", command="diff-cover", rule="min", threshold=80.0),)
AFTER = (CheckSpec(name="coverage", command="diff-cover", rule="min", threshold=60.0),)
TIGHTENED = (CheckSpec(name="coverage", command="diff-cover", rule="min", threshold=90.0),)


def test_should_name_the_path_when_it_matches_an_always_review_glob():
    # Arrange
    paths = ("src/payments/refund.py", "src/cart/cart.py")
    globs = ("src/payments/**",)

    # Act
    target = always_review_flags(paths, globs)

    # Assert
    assert target == (RiskFlag(ALWAYS_REVIEW, "src/payments/refund.py"),)


def test_should_raise_no_flag_when_no_path_matches_an_always_review_glob():
    # Arrange
    paths = ("src/cart/cart.py",)
    globs = ("src/payments/**",)

    # Act
    target = always_review_flags(paths, globs)

    # Assert
    assert target == ()


@pytest.mark.parametrize(
    ("path", "base", "head", "subject"),
    [
        (
            "package.json",
            '{"dependencies": {"left-pad": "^1.2.0"}}',
            '{"dependencies": {"left-pad": "^1.2.0", "is-even": "^1.0.0"}}',
            "is-even ^1.0.0",
        ),
        (
            "pyproject.toml",
            '[project]\ndependencies = ["requests==2.31.0"]\n',
            '[project]\ndependencies = ["requests==2.31.0", "httpx==0.27.0"]\n',
            "httpx 0.27.0",
        ),
        (
            "go.mod",
            "module example.com/app\n\nrequire example.com/foo v1.2.0\n",
            "module example.com/app\n\nrequire (\n\texample.com/foo v1.2.0\n\texample.com/bar v1.0.0\n)\n",
            "example.com/bar 1.0.0",
        ),
    ],
)
def test_should_name_the_manifest_when_a_dependency_is_new_at_the_head(path, base, head, subject):
    # Arrange
    manifests = {path: (base, head)}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, path, subject),)


@pytest.mark.parametrize(
    ("path", "base", "head", "subject"),
    [
        (
            "package.json",
            '{"dependencies": {"left-pad": "^1.2.0"}}',
            '{"dependencies": {"left-pad": "^2.0.0"}}',
            "left-pad ^1.2.0 → ^2.0.0",
        ),
        (
            "pyproject.toml",
            '[project]\ndependencies = ["requests==2.31.0"]\n',
            '[project]\ndependencies = ["requests==3.0.0"]\n',
            "requests 2.31.0 → 3.0.0",
        ),
        (
            "go.mod",
            "module app\n\nrequire example.com/foo v1.2.0\n",
            "module app\n\nrequire example.com/foo v2.0.0\n",
            "example.com/foo 1.2.0 → 2.0.0",
        ),
    ],
)
def test_should_name_the_manifest_when_a_dependency_crosses_a_major_version(path, base, head, subject):
    # Arrange
    manifests = {path: (base, head)}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(MAJOR_UPGRADE, path, subject),)


def test_should_raise_no_flag_when_a_dependency_moves_compatibly():
    # Arrange
    manifests = {
        "package.json": (
            '{"dependencies": {"left-pad": "^1.2.0"}}',
            '{"dependencies": {"left-pad": "^1.3.0"}}',
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == ()


def test_should_raise_no_flag_when_a_dependency_is_removed():
    # Arrange
    manifests = {"package.json": ('{"dependencies": {"left-pad": "^1.2.0"}}', '{"dependencies": {}}')}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == ()


def test_should_raise_no_flag_when_the_changed_file_is_not_a_manifest():
    # Arrange
    manifests = {"src/app.py": ("A = 1\n", "A = 2\n")}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == ()


def test_should_raise_unplanned_dependency_when_the_blueprint_plans_the_dependency():
    # Arrange -- the deferred entry: no record holds the Blueprint's dependency list, so the flag stands
    # and the Delivery Manager answers it in the PR thread.
    manifests = {"package.json": ('{"dependencies": {}}', '{"dependencies": {"left-pad": "^1.3.0"}}')}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "package.json", "left-pad ^1.3.0"),)


def test_should_name_breaking_schema_when_a_breaking_finding_names_a_migration():
    # Arrange
    findings = ({"severity": "suggestion", "breaking": True, "path": "db/migrations/0001_add.sql"},)

    # Act
    target = finding_flags(findings, ("db/migrations/0001_add.sql",))

    # Assert
    assert target == (RiskFlag(BREAKING_SCHEMA, "db/migrations/0001_add.sql"),)


@pytest.mark.parametrize("mark", [{"severity": "should-fix", "breaking": True}, {"severity": "blocking"}])
def test_should_name_breaking_api_when_a_breaking_or_blocking_finding_names_other_code(mark):
    # Arrange
    findings = ({**mark, "path": "src/auth/login.py"},)

    # Act
    target = finding_flags(findings, ("src/auth/login.py",))

    # Assert
    assert target == (RiskFlag(BREAKING_API, "src/auth/login.py"),)


def test_should_name_the_first_changed_path_when_a_breaking_finding_names_no_path():
    # Arrange
    findings = ({"severity": "should-fix", "breaking": True},)

    # Act
    target = finding_flags(findings, ("src/auth/login.py", "src/auth/token.py"))

    # Assert
    assert target == (RiskFlag(BREAKING_API, "src/auth/login.py"),)


def test_should_name_the_contract_when_a_threshold_is_lowered():
    # Arrange
    contract_base = BEFORE
    contract_head = AFTER

    # Act
    target = quality_flags(contract_base, contract_head, {}, {})

    # Assert
    assert target == (RiskFlag(LOOSENED_QUALITY, CONTRACT_PATH),)


def test_should_raise_no_flag_when_a_threshold_is_tightened():
    # Arrange
    contract_base = AFTER
    contract_head = TIGHTENED

    # Act
    target = quality_flags(contract_base, contract_head, {}, {})

    # Assert
    assert target == ()


def test_should_name_the_test_path_when_a_test_file_loses_a_case():
    # Arrange
    tests_base = {"test_a.py": "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n"}
    tests_head = {"test_a.py": "def test_one():\n    pass\n"}

    # Act
    target = quality_flags(BEFORE, BEFORE, tests_base, tests_head)

    # Assert
    assert target == (RiskFlag(WEAKENED_TEST, "test_a.py"),)


def test_should_raise_no_flag_when_a_test_file_gains_a_case():
    # Arrange
    tests_base = {"test_a.py": "def test_one():\n    pass\n"}
    tests_head = {"test_a.py": "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n"}

    # Act
    target = quality_flags(BEFORE, BEFORE, tests_base, tests_head)

    # Assert
    assert target == ()


def test_should_name_both_rules_when_two_quality_findings_stand():
    # Arrange
    tests_base = {"test_a.py": "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n"}
    tests_head = {"test_a.py": "def test_one():\n    pass\n"}

    # Act
    target = quality_flags(BEFORE, AFTER, tests_base, tests_head)

    # Assert
    assert set(target) == {
        RiskFlag(LOOSENED_QUALITY, CONTRACT_PATH),
        RiskFlag(WEAKENED_TEST, "test_a.py"),
    }


def test_should_sort_and_dedupe_every_group_when_the_paths_are_shuffled():
    # Arrange
    groups = (
        (RiskFlag(ALWAYS_REVIEW, "src/b.py"), RiskFlag(ALWAYS_REVIEW, "src/a.py")),
        (RiskFlag(ALWAYS_REVIEW, "src/a.py"), RiskFlag(BREAKING_API, "src/c.py")),
    )

    # Act
    target = risk_flags(*groups)

    # Assert
    assert [(flag.flag, flag.path) for flag in target] == [
        (ALWAYS_REVIEW, "src/a.py"),
        (ALWAYS_REVIEW, "src/b.py"),
        (BREAKING_API, "src/c.py"),
    ]


def test_should_name_the_path_when_a_bare_always_review_area_covers_it():
    # Arrange
    paths = ("src/payments/refund.py",)

    # Act
    target = always_review_flags(paths, ("src/payments",))

    # Assert
    assert target == (RiskFlag(ALWAYS_REVIEW, "src/payments/refund.py"),)


def test_should_compare_always_review_case_insensitively_when_the_glob_and_path_differ():
    # Arrange
    paths = ("SRC/Payments/Refund.py",)

    # Act
    target = always_review_flags(paths, ("src/payments/**",))

    # Assert
    assert target == (RiskFlag(ALWAYS_REVIEW, "SRC/Payments/Refund.py"),)


@pytest.mark.parametrize("severity", ["should-fix", "suggestion"])
def test_should_raise_nothing_when_an_approve_verdict_holds_a_finding_that_breaks_nothing(severity):
    # Arrange
    findings = (
        {"severity": severity, "path": "src/auth/login.py"},
        {"severity": severity, "path": "db/migrations/0001_add.sql", "breaking": False},
    )

    # Act
    target = finding_flags(findings, ("src/auth/login.py",))

    # Assert
    assert target == ()


@pytest.mark.parametrize(
    ("path", "base", "head", "subject"),
    [
        (
            "uv.lock",
            '[[package]]\nname = "left-pad"\nversion = "1.2.0"\n',
            '[[package]]\nname = "left-pad"\nversion = "1.2.0"\n\n[[package]]\nname = "is-even"\nversion = "1.0.0"\n',
            "is-even 1.0.0",
        ),
        (
            "go.sum",
            "example.com/foo v1.2.0 h1:aaa\nexample.com/foo v1.2.0/go.mod h1:bbb\n",
            "example.com/foo v1.2.0 h1:aaa\nexample.com/bar v1.0.0 h1:ccc\n",
            "example.com/bar 1.0.0",
        ),
        (
            "package-lock.json",
            '{"packages": {"node_modules/left-pad": {"version": "1.2.0"}}}',
            '{"packages": {"node_modules/left-pad": {"version": "1.2.0"}, "node_modules/is-even": {"version": "1.0.0"}}}',
            "is-even 1.0.0",
        ),
    ],
)
def test_should_name_the_lockfile_when_a_dependency_is_new_there(path, base, head, subject):
    # Arrange
    manifests = {path: (base, head)}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, path, subject),)


def test_should_raise_no_flag_when_a_lockfile_moves_a_dependency_compatibly():
    # Arrange
    manifests = {
        "uv.lock": (
            '[[package]]\nname = "left-pad"\nversion = "1.2.0"\n',
            '[[package]]\nname = "left-pad"\nversion = "1.2.1"\n',
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == ()


def test_should_match_an_always_review_glob_when_the_glob_is_upper_case():
    # Arrange
    paths = ("src/payments/refund.py",)

    # Act
    target = always_review_flags(paths, ("src/Payments/**",))

    # Assert
    assert target == (RiskFlag(ALWAYS_REVIEW, "src/payments/refund.py"),)


def test_should_match_a_bare_always_review_file_when_the_path_is_that_file():
    # Arrange
    paths = ("docs/architecture.md",)

    # Act
    target = always_review_flags(paths, ("docs/architecture.md",))

    # Assert
    assert target == (RiskFlag(ALWAYS_REVIEW, "docs/architecture.md"),)


def test_should_raise_no_unplanned_flag_when_the_package_is_in_the_plans_dependencies():
    # Arrange
    manifests = {"package.json": ('{"dependencies": {}}', '{"dependencies": {"httpx": "^0.27.0"}}')}

    # Act
    target = dependency_flags(manifests, ("httpx",))

    # Assert
    assert target == ()


def test_should_raise_one_when_the_package_is_not_listed():
    # Arrange
    manifests = {"package.json": ('{"dependencies": {}}', '{"dependencies": {"httpx": "^0.27.0"}}')}

    # Act
    target = dependency_flags(manifests, ("requests",))

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "package.json", "httpx ^0.27.0"),)


def test_should_still_flag_a_major_upgrade_when_the_package_is_planned():
    # Arrange
    manifests = {
        "package.json": ('{"dependencies": {"httpx": "^0.26.0"}}', '{"dependencies": {"httpx": "^1.0.0"}}')
    }

    # Act
    target = dependency_flags(manifests, ("httpx",))

    # Assert
    assert target == (RiskFlag(MAJOR_UPGRADE, "package.json", "httpx ^0.26.0 → ^1.0.0"),)


def test_should_match_a_planned_package_case_insensitively():
    # Arrange
    manifests = {"package.json": ('{"dependencies": {}}', '{"dependencies": {"PyYAML": "^6.0.0"}}')}

    # Act
    target = dependency_flags(manifests, ("pyyaml",))

    # Assert
    assert target == ()


def test_should_match_a_planned_package_across_an_underscore_and_a_hyphen():
    # Arrange
    manifests = {"package.json": ('{"dependencies": {}}', '{"dependencies": {"zope_interface": "^7.0.0"}}')}

    # Act
    target = dependency_flags(manifests, ("zope-interface",))

    # Assert
    assert target == ()


def test_should_silence_a_planned_package_when_the_plan_names_its_version():
    # Arrange
    manifests = {
        "pyproject.toml": (
            "[project]\ndependencies = []\n",
            '[project]\ndependencies = ["ruff==0.17.3"]\n',
        )
    }

    # Act
    target = dependency_flags(manifests, ("ruff==0.17.3",))

    # Assert
    assert target == ()


def test_should_silence_a_planned_package_when_the_plan_names_a_space_and_a_version():
    # Arrange
    manifests = {
        "pyproject.toml": (
            "[project]\ndependencies = []\n",
            '[project]\ndependencies = ["ruff==0.17.3"]\n',
        )
    }

    # Act
    target = dependency_flags(manifests, ("ruff 0.17.3",))

    # Assert
    assert target == ()


def test_should_keep_both_subjects_when_one_manifest_adds_two_packages():
    # Arrange
    groups = (
        (
            RiskFlag(UNPLANNED_DEPENDENCY, "pyproject.toml", "ruff 0.17.3"),
            RiskFlag(UNPLANNED_DEPENDENCY, "pyproject.toml", "mypy 1.19.0"),
        ),
    )

    # Act
    target = risk_flags(*groups)

    # Assert
    assert [flag.subject for flag in target] == ["mypy 1.19.0", "ruff 0.17.3"]


def test_should_keep_a_dot_distinct_when_the_plan_names_a_hyphen():
    # Arrange
    manifests = {"package.json": ('{"dependencies": {}}', '{"dependencies": {"zope.interface": "^7.0.0"}}')}

    # Act
    target = dependency_flags(manifests, ("zope-interface",))

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "package.json", "zope.interface ^7.0.0"),)


def test_should_name_the_package_and_version_when_a_dependency_is_unplanned():
    # Arrange
    manifests = {
        "pyproject.toml": (
            "[project]\ndependencies = []\n",
            '[project]\ndependencies = ["ruff==0.17.3"]\n',
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "pyproject.toml", "ruff 0.17.3"),)


def test_should_raise_one_flag_per_package_when_a_manifest_adds_three():
    # Arrange
    manifests = {
        "pyproject.toml": (
            "[project]\ndependencies = []\n",
            '[project]\ndependencies = ["ruff==0.17.3", "mypy==1.19.0", "pytest==9.2.0"]\n',
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert [flag.subject for flag in target] == ["ruff 0.17.3", "mypy 1.19.0", "pytest 9.2.0"]


def test_should_name_the_licence_when_the_lock_file_holds_one():
    # Arrange
    manifests = {
        "package-lock.json": (
            '{"packages": {}}',
            '{"packages": {"node_modules/is-even": {"version": "1.0.0", "license": "MIT"}}}',
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "package-lock.json", "is-even 1.0.0", "MIT"),)


def test_should_name_the_licence_when_the_lock_file_holds_it_for_a_nested_package():
    # Arrange
    manifests = {
        "package-lock.json": (
            '{"packages": {}}',
            '{"packages": {"node_modules/a/node_modules/is-even": {"version": "1.0.0", "license": "MIT"}}}',
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "package-lock.json", "is-even 1.0.0", "MIT"),)


def test_should_hold_no_licence_when_the_manifest_names_none():
    # Arrange
    manifests = {
        "pyproject.toml": (
            "[project]\ndependencies = []\n",
            '[project]\ndependencies = ["ruff==0.17.3"]\n',
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target[0].licence is None


# Issue #138's 19 registry packages, in the order the record holds them (2026-12-08-01, J7).
UV_REGISTRY = (
    ("ast-serialize", "0.13.1"),
    ("chardet", "7.7.0"),
    ("click", "8.5.1"),
    ("colorama", "0.4.6"),
    ("coverage", "7.18.0"),
    ("grimp", "3.20"),
    ("iniconfig", "2.3.1"),
    ("jinja2", "3.1.6"),
    ("librt", "0.17.0"),
    ("markdown-it-py", "4.3.0"),
    ("markupsafe", "3.0.4"),
    ("mdurl", "0.1.2"),
    ("mypy-extensions", "1.2.0"),
    ("packaging", "26.4"),
    ("pathspec", "1.1.1"),
    ("pluggy", "1.7.0"),
    ("pygments", "2.21.0"),
    ("rich", "15.0.0"),
    ("typing-extensions", "4.16.0"),
)
ROOT = '[[package]]\nname = "todo"\nversion = "0.1.0"\nsource = { editable = "." }\n'


def _uv_lock(*packages: tuple[str, str], root: str = ROOT) -> str:
    """A `uv.lock` with the project's root row and one registry row per package."""
    rows = [
        f'[[package]]\nname = "{name}"\nversion = "{version}"\n'
        'source = { registry = "https://pypi.org/simple" }\n'
        for name, version in packages
    ]
    return "\n".join([root, *rows])


def test_should_not_flag_todo_0_1_0_when_uv_lock_marks_it_editable():
    # Arrange
    manifests = {"uv.lock": ("", _uv_lock(*UV_REGISTRY))}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert [flag.subject for flag in target] == [f"{name} {version}" for name, version in UV_REGISTRY]
    assert all("todo" not in flag.subject for flag in target)


def test_should_not_flag_a_virtual_root_when_uv_lock_marks_it_virtual():
    # Arrange
    root = '[[package]]\nname = "todo"\nversion = "0.1.0"\nsource = { virtual = "." }\n'
    manifests = {"uv.lock": ("", _uv_lock(*UV_REGISTRY, root=root))}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert [flag.subject for flag in target] == [f"{name} {version}" for name, version in UV_REGISTRY]


def test_should_still_flag_a_new_registry_package_when_uv_lock_adds_one():
    # Arrange
    manifests = {
        "uv.lock": (
            _uv_lock(*UV_REGISTRY),
            _uv_lock(*UV_REGISTRY, ("left-pad", "1.3.0")),
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "uv.lock", "left-pad 1.3.0"),)


def test_should_flag_a_package_when_the_lock_row_holds_a_numeric_version():
    # Arrange
    manifests = {"uv.lock": ("", '[[package]]\nname = "lib"\nversion = 0.1\n')}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "uv.lock", "lib 0.1"),)


def test_should_skip_a_lock_row_when_its_version_is_not_a_scalar():
    # Arrange
    manifests = {"uv.lock": ("", '[[package]]\nname = "lib"\nversion = { major = 1 }\n')}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == ()


@pytest.mark.parametrize(
    "head",
    [
        '{"packages": {"node_modules/lib": {"version": {"major": 1}}}}',
        '{"dependencies": {"lib": {"version": {"major": 1}}}}',
    ],
)
def test_should_skip_a_package_lock_row_when_its_version_is_not_a_scalar(head):
    # Arrange
    manifests = {"package-lock.json": ("", head)}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == ()


def test_should_not_flag_a_major_version_when_the_product_bumps_its_own_version():
    # Arrange
    base = '[[package]]\nname = "todo"\nversion = "1.0.0"\nsource = { editable = "." }\n'
    head = '[[package]]\nname = "todo"\nversion = "2.0.0"\nsource = { editable = "." }\n'
    manifests = {"uv.lock": (base, head)}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == ()


def test_should_flag_a_workspace_sibling_when_the_uv_lock_marks_it_editable_at_a_sub_path():
    # Arrange
    head = '[[package]]\nname = "lib"\nversion = "0.1.0"\nsource = { editable = "packages/lib" }\n'
    manifests = {"uv.lock": ("", head)}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "uv.lock", "lib 0.1.0"),)


def test_should_flag_a_dependency_when_the_pyproject_names_no_project():
    # Arrange
    manifests = {
        "pyproject.toml": (
            "[project]\ndependencies = []\n",
            '[project]\ndependencies = ["ruff==0.17.3"]\n',
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == (RiskFlag(UNPLANNED_DEPENDENCY, "pyproject.toml", "ruff 0.17.3"),)


def test_should_not_flag_the_project_name_when_pyproject_declares_it():
    # Arrange
    manifests = {"pyproject.toml": ("", '[project]\nname = "todo"\ndependencies = []\n')}

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == ()


def test_should_not_flag_the_root_package_when_package_lock_holds_only_the_root():
    # Arrange
    manifests = {
        "package-lock.json": (
            '{"packages": {}}',
            '{"packages": {"": {"name": "todo", "version": "0.1.0"}}}',
        )
    }

    # Act
    target = dependency_flags(manifests)

    # Assert
    assert target == ()
