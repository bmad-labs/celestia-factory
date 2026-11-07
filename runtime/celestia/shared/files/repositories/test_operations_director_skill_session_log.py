"""Story 7.4: the Operations Director reads Agent session logs (FR-23, AD-5).

`epics.md:1869-1880` puts the digest rule, the daily review's selection, the finding destinations and
the 30-day transcript rule in the OD skill. The text is the deliverable, so the tests read it.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

OD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-operations-director" / "SKILL.md"
SESSION_LOGS = "## Session logs"
DAILY = "## Daily review"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`celestia session-log`",
        "`story_id`",
        "run-state windows",
        "`claimed`",
        "`compacted`",
        "`~/.celestia/<repo>/slices/<story>/`",
        "one JSONL slice file per session",
        "absolute paths",
        "`user`, `assistant` and `system`",
        "subagent files a kept tool call started",
        "`session_id`",
    ],
)
def test_should_name_the_command_and_its_slice_when_the_od_reads_the_session_log_section(wording):
    # Arrange
    logs = _prose(section(SESSION_LOGS, OD_SKILL))

    # Act
    missing = wording not in logs

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "helper subagent",
        "Haiku",
        "chunks under 100K tokens",
        "line range",
        "only where the digest points",
        "Never read a whole slice",
    ],
)
def test_should_chunk_the_digest_on_haiku_when_the_od_reads_the_digest_rule(wording):
    # Arrange
    logs = _prose(section(SESSION_LOGS, OD_SKILL))

    # Act
    missing = wording not in logs

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "`compacted: true`",
        "summary",
        "raw entries",
    ],
)
def test_should_keep_the_compaction_summary_when_the_od_reads_the_compacted_slice(wording):
    # Arrange
    logs = _prose(section(SESSION_LOGS, OD_SKILL))

    # Act
    missing = wording not in logs

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "30 days",
        "`cleanupPeriodDays: 30`",
        "`CF102`",
        "`sessions.jsonl`",
        "still names the session",
        "end reason",
    ],
)
def test_should_name_the_thirty_day_rule_when_the_od_reads_the_retention_rule(wording):
    # Arrange
    logs = _prose(section(SESSION_LOGS, OD_SKILL))

    # Act
    missing = wording not in logs

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "outside every repository and every worktree",
        "delete them after you read them",
    ],
)
def test_should_name_the_slice_retention_when_the_od_reads_the_state_tree_rule(wording):
    # Arrange
    logs = _prose(section(SESSION_LOGS, OD_SKILL))

    # Act
    missing = wording not in logs

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "cost much more",
        "many more rounds",
        "similar size and kind",
        "rescue path",
        "five-Review-Cycle cap",
        "moved a metric down",
        "first Stories after a merged Proposal",
        "one sampled finished Story per Lab",
    ],
)
def test_should_name_every_story_the_daily_review_picks_when_the_od_reads_the_selection(wording):
    # Arrange
    daily = _prose(section(DAILY, OD_SKILL))

    # Act
    missing = wording not in daily

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "wasted steps",
        "the same document read again and again",
        "a wrong tool",
        "a loop that does not converge",
        "Blueprint section read wrong",
        "a skill step that was skipped",
        "help asked too late or too early",
        "good practice the other Agents should copy",
    ],
)
def test_should_name_every_fault_the_daily_review_looks_for_when_the_od_reads_the_waste_list(wording):
    # Arrange
    daily = _prose(section(DAILY, OD_SKILL))

    # Act
    missing = wording not in daily

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "goes into the report first",
        "Lesson",
        "Wiki Proposal",
        "`celestia wiki propose`",
        "interview question",
        "Story 7.5",
        "Proposal PR",
        "Story 7.6",
    ],
)
def test_should_name_every_finding_destination_when_the_od_reads_the_finding_rule(wording):
    # Arrange
    daily = _prose(section(DAILY, OD_SKILL))

    # Act
    missing = wording not in daily

    # Assert
    assert missing is False
