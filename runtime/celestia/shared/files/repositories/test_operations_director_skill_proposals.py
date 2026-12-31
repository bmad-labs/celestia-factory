"""Stories 7.6 and 11.2: the Operations Director's Proposal rule (FR-25).

`epics.md:1899-1921` puts the Proposal in the OD skill: one small change, the evidence, the metric it
should move, the past cases, the cost when it is a cost Proposal, the Blueprint Change PR for a Blueprint
finding, and the rollback. The text is the deliverable, so the test reads it.
"""

import json
from pathlib import Path

import pytest

from celestia.shared.domain.rules.blueprint_review import diagram_problem
from celestia.shared.files.repositories.po_skill_section import section

OD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-operations-director" / "SKILL.md"
PROPOSALS = "## Proposals"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "Keep each change small and give it its own commit",
        "`proposal/<date>`, the one PR of that day, with one commit for each change",
        "It repairs a fault that stops an Agent or a Story",
        "`proposal/repair-<slug>`, its own PR | At once",
        "`proposal/user-<slug>`, its own PR | When the User merges it",
        "Never put a change that only the User may merge in the day's PR",
        "commit the change on that branch, run `celestia push`, and open no PR",
        "post one `celestia comment` on the PR for that change, with the same sections",
        "a merged branch takes no new PR (`CF101`)",
        "Put at most 20 changes in one Proposal PR",
        "The PR base is `main`",
        "Open with a plain summary",
        "`## Evidence`",
        "at least one link or path",
        "`## Metric`",
        "raise, lower, keep",
        "`## Past cases`",
        "past finished Stories",
        "`## Cost`",
        "expected cost per finished Story",
        "must not expect a drop in SM-2, SM-3, SM-5 or SM-8",
        "Blueprint Change PR",
        "locked deploy applies the change (Story 1.17)",
        "next daily reports say whether the metric moved",
        "rollback Proposal",
        "A change of Factory code carries a test beside its subject, as `test_<name>.py`, in the same PR",
        "Run it before you push, and say the result in the PR body",
        "A change of `.factory-runtime/config/` deploys at once",
    ],
)
def test_should_name_the_one_change_and_the_rollback_when_the_od_reads_the_proposals_section(wording):
    # Arrange
    proposals = _prose(section(PROPOSALS, OD_SKILL))

    # Act
    missing = wording not in proposals

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "You never merge with `gh`",
        "While `director_merges_proposals` is `false`, the User merges every Proposal",
        "`gold_approver`, `silver_approver` and `bronze_approver` say who merges that grade",
        "never remove the label",
        "`.factory-runtime/config/factory.toml` or `.factory-runtime/config/quality.toml`",
        "`.factory-runtime/settings/**` or `.factory-runtime/sandbox/**`",
        "`.claude/settings*.json` or `.mcp.json`",
        "`.github/workflows/**`",
        "outside `.factory-runtime/`, `.claude/` and `_bmad/custom/`",
        "the Review Lead is its check",
        "to the Agent that opened it",
        "label `Manual`",
        "Never write the same change in another file to get past the label",
        "Ask the Review Lead",
        "a missing Blueprint review at that SHA",
        "call `celestia blueprint review` at that SHA",
        '"action": "merge-proposal"',
        "`Blueprint Changed — <date>`",
        '"changes": [{"change":',
        "one entry for each change in the PR, in the order of their first commits",
        "The old fields `change` and `reason` answer `CF101`",
        "one row per change",
        "what each change in it is for, with its evidence",
        "`undo #<n> change <k>`",
        "An undo with no `change <k>` takes back the whole PR",
        "`git revert --no-commit <commit>`",
        "`git fetch origin pull/<n>/head`",
        "`git log --reverse --format='%h %s' origin/main..FETCH_HEAD`",
        "Merge your day's PR at the next daily review, and a repair at once",
        "at once when its author says that a Story waits for it",
        "Never open a second issue",
        "undo a change, open the revert",
        "last good one is back",
    ],
)
def test_should_name_the_merge_steps_when_the_od_reads_the_safe_change_section(wording):
    # Arrange
    steps = _prose(section("### Merge a safe change", OD_SKILL))

    # Act
    missing = wording not in steps

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "before you ask for its merge",
        "a Story PR that changes a technical design file",
        "`$CELESTIA_BLUEPRINT_INTENT`",
        "`celestia records tail --record decisions --n 200`",
        '`celestia records search --record decisions --query "<word>"`',
        "never by its record id",
        "ask the Agent that opened the PR for a new commit",
        "name each change in `before`, `after` and `why`",
        "The label `Manual` stays after a repaired conflict",
        "A Story PR gets no row there",
        "Never write holdout text in any field",
        "with no code fence",
        "After each new commit, review the new head",
        "`conflicts` makes the PR `bronze`",
        "does not replace the verdict of the Review Lead",
    ],
)
def test_should_name_the_review_steps_when_the_od_reads_the_blueprint_review_section(wording):
    # Arrange
    steps = _prose(section("### Review a Blueprint change", OD_SKILL))

    # Act
    missing = wording not in steps

    # Assert
    assert missing is False


def test_should_show_a_diagram_the_runner_accepts_when_the_od_copies_the_example():
    # Arrange
    steps = section("### Review a Blueprint change", OD_SKILL)
    [line] = [line for line in steps.splitlines() if '"diagram"' in line]
    example = json.loads(line.replace("<n>", "141").replace("<sha>", "a" * 40))

    # Act
    problem = diagram_problem(example["diagram"])

    # Assert
    assert problem is None
    assert "accTitle: " in example["diagram"]
    assert "accDescr: " in example["diagram"]
    assert '["NEW: account opens again"]' in example["diagram"]
