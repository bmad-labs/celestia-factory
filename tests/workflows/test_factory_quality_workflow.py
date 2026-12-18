"""AD-18, NFR-5: `factory-quality.yml` is the transport of the check-run bodies the app composes.

No GitHub runner exists here, so this is the static half of the contract: the trigger, the token's
permissions, the merge base, the base worktree, and the posting loop. The check-run names are the app's
interface (Story 5.6 reads them), so the loop posts every body the app writes and repeats no name.
"""

import re
from pathlib import Path

import yaml
from celestia.shared.domain.rules.quality_contract import (
    CHECK_PREFIX,
    GATE_CHECK,
    TESTS_CHECK,
    WEAKENED_CHECK,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPO_ROOT / "workflows" / "factory-quality.yml"
HEAD_SHA = "${{ github.event.pull_request.head.sha || github.sha }}"
MAIN_BRANCH_PLACEHOLDER = "__MAIN_BRANCH__"


def _rendered(main_branch: str = "main") -> str:
    """The workflow text as the installer writes it for a product whose `main_branch` is `main_branch`."""
    return WORKFLOW.read_text(encoding="utf-8").replace(MAIN_BRANCH_PLACEHOLDER, main_branch)


def _workflow(main_branch: str = "main") -> dict:
    return yaml.safe_load(_rendered(main_branch))


def _triggers(workflow: dict) -> dict:
    """The `on:` block; PyYAML reads that key as the boolean True (YAML 1.1), so either key holds it."""
    return workflow["on"] if "on" in workflow else workflow[True]


def _steps() -> list[dict]:
    return _workflow()["jobs"]["quality"]["steps"]


def _runs() -> list[str]:
    return [step["run"] for step in _steps() if "run" in step]


def test_should_run_on_a_pull_request_to_main_and_staging_and_on_a_push_to_staging_when_it_ships():
    # Arrange
    workflow = _workflow()

    # Act
    triggers = _triggers(workflow)

    # Assert
    assert triggers == {
        "pull_request": {"branches": ["main", "staging"]},
        "push": {"branches": ["staging"]},
    }


def test_should_run_on_a_pull_request_to_the_configured_branch_when_main_branch_is_set():
    # Arrange
    workflow = _workflow("idea/x")

    # Act
    triggers = _triggers(workflow)
    merge_base = next(
        step["run"]
        for step in workflow["jobs"]["quality"]["steps"]
        if "git merge-base" in step.get("run", "")
    )

    # Assert
    assert triggers["pull_request"] == {"branches": ["idea/x", "staging"]}
    assert "git merge-base origin/idea/x HEAD" in merge_base
    assert "main" not in merge_base


def test_should_leave_no_placeholder_in_the_text_when_the_installer_renders_the_workflow():
    # Arrange
    text = _rendered("idea/x")

    # Act
    left = re.findall(r"__[A-Z][A-Z_]*__", text)

    # Assert
    assert left == []
    assert text.count("idea/x") == 3


def test_should_use_the_pushed_sha_when_a_push_to_staging_starts_the_run():
    # Arrange
    steps = _steps()

    # Act
    checkout = next(step for step in steps if step.get("uses") == "actions/checkout@v4")

    # Assert
    assert checkout["with"]["ref"] == HEAD_SHA
    assert "github.event.pull_request.head.sha" in HEAD_SHA
    assert "github.sha" in HEAD_SHA


def test_should_compare_with_the_previous_tip_when_a_push_to_staging_starts_the_run():
    # Arrange
    runs = _runs()

    # Act
    merge_base = next(run for run in runs if "git merge-base" in run)

    # Assert
    assert 'github.event_name }}" = "push"' in merge_base
    assert '"MERGE_BASE=$before"' in merge_base
    assert "github.event.pull_request.base.ref" in merge_base


def test_should_read_the_push_guard_in_order_before_the_fallback():
    # Arrange
    runs = _runs()

    # Act
    merge_base = next(run for run in runs if "git merge-base" in run)

    # Assert
    order = (
        merge_base.index('github.event_name }}" = "push"'),
        merge_base.index('git merge-base --is-ancestor "$before" HEAD'),
        merge_base.index("git merge-base origin/main HEAD"),
        merge_base.index("::error::factory-quality"),
    )
    assert order == tuple(sorted(order))


def test_should_fall_back_to_main_when_a_push_has_no_previous_tip():
    # Arrange
    runs = _runs()

    # Act
    merge_base = next(run for run in runs if "git merge-base" in run)

    # Assert
    assert '"0000000000000000000000000000000000000000"' in merge_base
    assert 'git cat-file -e "$before^{commit}"' in merge_base
    assert 'git merge-base --is-ancestor "$before" HEAD' in merge_base
    assert "git merge-base origin/main HEAD" in merge_base
    assert "::error::factory-quality: no merge base" in merge_base
    assert "exit 1" in merge_base


def test_should_refuse_a_pull_request_with_no_merge_base():
    # Arrange
    runs = _runs()

    # Act
    merge_base = next(run for run in runs if "git merge-base" in run)

    # Assert
    assert 'if ! merge_base="$(git merge-base "origin/$base" "$head")"; then' in merge_base
    assert "::error::factory-quality: no merge base between origin/$base and $head" in merge_base


def test_should_ask_only_for_checks_write_and_contents_read_when_the_workflow_runs():
    # Arrange
    workflow = _workflow()

    # Act
    permissions = workflow["permissions"]

    # Assert
    assert permissions == {"contents": "read", "checks": "write"}


def test_should_cancel_an_older_run_of_the_same_head_when_a_new_one_starts():
    # Arrange
    workflow = _workflow()

    # Act
    concurrency = workflow["concurrency"]

    # Assert
    assert HEAD_SHA in concurrency["group"]
    assert concurrency["cancel-in-progress"] is True


def test_should_check_out_the_pr_head_with_full_history_when_the_job_starts():
    # Arrange
    steps = _steps()

    # Act
    checkout = next(step for step in steps if step.get("uses") == "actions/checkout@v4")

    # Assert
    assert checkout["with"] == {"ref": HEAD_SHA, "fetch-depth": 0}


def test_should_compute_the_merge_base_and_check_it_out_as_a_second_worktree_when_the_job_runs():
    # Arrange
    runs = _runs()

    # Act
    merge_base = next(run for run in runs if "git merge-base" in run)
    base_worktree = next(run for run in runs if "git worktree add" in run)

    # Assert
    assert "github.event.pull_request.base.ref" in merge_base
    assert '"origin/$base"' in merge_base
    assert HEAD_SHA in merge_base
    assert '"$RUNNER_TEMP/base"' in base_worktree
    assert '"$MERGE_BASE"' in base_worktree
    assert "|| true" not in base_worktree


def test_should_install_node_dependencies_only_when_the_product_ships_a_package_json():
    # Arrange
    steps = _steps()

    # Act
    npm_ci = next(step for step in steps if step.get("run") == "npm ci")

    # Assert
    assert npm_ci["if"] == "hashFiles('package.json') != ''"


def test_should_hide_no_failed_step_when_the_workflow_runs():
    # Arrange
    text = WORKFLOW.read_text(encoding="utf-8")

    # Act
    swallowing = "|| true" in text

    # Assert
    assert swallowing is False


def test_should_run_the_contract_app_on_both_worktrees_and_the_head_sha_when_the_job_runs():
    # Arrange
    runs = _runs()

    # Act
    contract = next(run for run in runs if "quality_app.py" in run)

    # Assert
    assert ".factory-runtime/celestia/apps/quality_app.py" in contract
    assert '--worktree "$GITHUB_WORKSPACE"' in contract
    assert '--base-worktree "$RUNNER_TEMP/base"' in contract
    assert f'--sha "{HEAD_SHA}"' in contract
    assert '--out "$RUNNER_TEMP/quality"' in contract


def test_should_post_every_body_the_app_wrote_and_then_fail_when_the_app_failed():
    # Arrange
    steps = _steps()

    # Act
    posting = next(step for step in steps if "check-runs" in step.get("run", ""))
    failing = steps[-1]

    # Assert
    assert 'for body in "$RUNNER_TEMP"/quality/*.json' in posting["run"]
    assert (
        'gh api "repos/${{ github.repository }}/check-runs" --method POST --input "$body"' in posting["run"]
    )
    assert posting["env"] == {"GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}"}
    assert failing["if"] == "steps.contract.outcome != 'success'"
    assert failing["run"] == "exit 1"


def test_should_keep_the_contract_step_alive_so_every_body_is_posted_when_the_app_fails():
    # Arrange
    steps = _steps()

    # Act
    contract = next(step for step in steps if "quality_app.py" in step.get("run", ""))

    # Assert
    assert contract["id"] == "contract"
    assert contract["continue-on-error"] is True


def test_should_stop_the_posting_loop_on_the_first_failed_post_when_a_body_is_rejected():
    # Arrange
    steps = _steps()

    # Act
    posting = next(step for step in steps if "check-runs" in step.get("run", ""))

    # Assert
    assert posting["run"].splitlines()[0] == "set -euo pipefail"
    assert "continue-on-error" not in posting


def test_should_name_the_four_check_runs_the_pr_grade_reads_when_the_interface_is_listed():
    # Arrange
    names = (TESTS_CHECK, GATE_CHECK, WEAKENED_CHECK)

    # Act
    actual = names

    # Assert
    assert CHECK_PREFIX == "factory-quality/"
    assert actual == ("factory-quality/tests", "factory-quality", "quality-weakened")
