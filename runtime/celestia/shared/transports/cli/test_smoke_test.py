from datetime import UTC, datetime

import pytest

from celestia.shared.domain.types.smoke_check import CHECKS, FILE_CHANGED_WAKE
from celestia.shared.domain.types.smoke_report import SmokeReport
from celestia.shared.transports.cli.smoke_test import run_smoke_test

PIN = "2.1.308"
STARTED = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


class FakeSmoke:
    """Answers one report for `PIN`; `failing` names the check it stopped at, or None to pass."""

    def __init__(self, failing=None, detail="the bell line never woke the idle session"):
        self.failing = failing
        self.detail = detail

    def run(self, pin):
        from celestia.shared.domain.types.smoke_check import SmokeResult

        results = []
        for check in CHECKS:
            if check is self.failing:
                results.append(SmokeResult(check, False, self.detail))
                break
            results.append(SmokeResult(check, True, "proved"))
        return SmokeReport(
            pin=pin,
            results=tuple(results),
            evidence={"pre_trust_key": {"key": 'projects["/tmp/x"].hasTrustDialogAccepted'}},
            log=f"/tools/claude/{pin}/smoke-test.jsonl",
            scratch="/tmp/celestia-smoke-x",
            started=STARTED,
        )

    def passed(self, pin):
        return self.failing is None


def test_should_answer_ok_with_one_line_per_check_when_every_check_passes():
    # Arrange
    target = run_smoke_test

    # Act
    response, summary = target(FakeSmoke(), PIN)

    # Assert
    assert response.exit_code == 0
    assert response.to_dict()["code"] == "CF000"
    assert response.to_dict()["data"]["passed"] is True
    assert summary.splitlines()[0] == "settings-hooks: ok. proved"
    assert summary.splitlines()[-1] == (
        f"Claude Code {PIN} passed all {len(CHECKS)} checks. Log: /tools/claude/{PIN}/smoke-test.jsonl"
    )


def test_should_answer_cf606_naming_the_check_and_its_scratch_folder_when_a_check_fails():
    # Arrange
    target = run_smoke_test

    # Act
    response, summary = target(FakeSmoke(failing=FILE_CHANGED_WAKE), PIN)

    # Assert
    assert response.exit_code == 1
    result = response.to_dict()
    assert result["code"] == "CF606"
    assert result["status"] == "failed"
    assert "file-changed-wake" in result["message"]
    assert "The Agents stay on the version they run." in result["message"]
    assert summary.splitlines()[-1].startswith(
        f"The Claude Code {PIN} smoke test failed at file-changed-wake"
    )
    assert "Scratch folder: /tmp/celestia-smoke-x" in summary


@pytest.mark.parametrize("failing", [None, FILE_CHANGED_WAKE])
def test_should_print_every_check_it_reached_and_no_more_when_the_run_ends(failing):
    # Arrange
    target = run_smoke_test

    # Act
    _response, summary = target(FakeSmoke(failing=failing), PIN)

    # Assert
    named = [line.split(":")[0] for line in summary.splitlines() if ": ok." in line or "FAILED." in line]
    expected = [check.id for check in CHECKS]
    assert named == (expected if failing is None else expected[: expected.index(failing.id) + 1])
