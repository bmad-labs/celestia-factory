"""Story 5.9: the UAT stand-in `gh` answers the commit-to-PR read the readiness grade makes."""

import json
import os
import subprocess
import sys
from pathlib import Path

FAKE = Path(__file__).resolve().parent / "harness" / "story-3-7" / "fake-gh.py"
REPO = "acme/uat37"
SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"


def _run(tmp_path: Path, state: dict) -> list:
    """One `gh api .../commits/<sha>/pulls`, with the fake's three state files under `tmp_path`."""
    (tmp_path / "gh-state.json").write_text(json.dumps(state), encoding="utf-8")
    (tmp_path / "board.json").write_text("{}", encoding="utf-8")
    environment = {
        **os.environ,
        "UAT_GH_STATE": str(tmp_path / "gh-state.json"),
        "UAT_BOARD_STATE": str(tmp_path / "board.json"),
        "UAT_GH_LOG": str(tmp_path / "gh.log"),
    }
    completed = subprocess.run(
        [sys.executable, str(FAKE), "api", f"repos/{REPO}/commits/{SHA}/pulls"],
        capture_output=True,
        text=True,
        env=environment,
        check=True,
    )
    return json.loads(completed.stdout)


def test_should_answer_no_pr_when_the_state_seeds_no_commit_pull(tmp_path):
    # Arrange
    target = _run

    # Act
    answer = target(tmp_path, {})

    # Assert
    assert answer == []


def test_should_answer_the_seeded_pr_when_the_state_names_the_commit(tmp_path):
    # Arrange
    target = _run
    seeded = [{"number": 42, "merged_at": "2026-11-02T08:55:00Z", "base": {"ref": "staging"}}]

    # Act
    answer = target(tmp_path, {"commit_pulls": {SHA: seeded}})

    # Assert
    assert answer == seeded


def test_should_record_the_label_and_the_assignee_when_a_release_issue_is_created(tmp_path):
    # Arrange
    (tmp_path / "gh-state.json").write_text("{}", encoding="utf-8")
    (tmp_path / "board.json").write_text("{}", encoding="utf-8")
    environment = {
        **os.environ,
        "UAT_GH_STATE": str(tmp_path / "gh-state.json"),
        "UAT_BOARD_STATE": str(tmp_path / "board.json"),
        "UAT_GH_LOG": str(tmp_path / "gh.log"),
    }
    command = [
        sys.executable,
        str(FAKE),
        "issue",
        "create",
        "--title",
        "The login screen is ready to try",
        "--body-file",
        "-",
        "--label",
        "factory:release",
        "--assignee",
        "octocat",
    ]

    # Act
    completed = subprocess.run(
        command,
        input="The login screen now works on staging.\n",
        capture_output=True,
        text=True,
        env=environment,
        check=True,
    )

    # Assert
    [issue] = json.loads((tmp_path / "gh-state.json").read_text(encoding="utf-8"))["issues"]
    assert (issue["labels"], issue["assignee"]) == (["factory:release"], "octocat")
    assert issue["body"] == "The login screen now works on staging.\n"
    assert completed.stdout.strip() == f"https://github.com/{REPO}/issues/60"


def test_should_answer_only_the_user_issue_when_the_list_filters_by_author(tmp_path):
    # Arrange
    (tmp_path / "gh-state.json").write_text(
        json.dumps(
            {
                "issues": [
                    {
                        "number": 63,
                        "url": f"https://github.com/{REPO}/issues/63",
                        "title": "Login is blank",
                        "createdAt": "2026-11-02T08:30:00Z",
                        "author": {"login": "octocat"},
                        "body": "The login page is blank.",
                    },
                    {
                        "number": 62,
                        "url": f"https://github.com/{REPO}/issues/62",
                        "title": "A release report",
                        "createdAt": "2026-11-02T08:40:00Z",
                        "author": {"login": "celestia-factory[bot]"},
                        "body": "<!-- factory-agent=delivery-manager; key=k -->",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "board.json").write_text("{}", encoding="utf-8")
    environment = {
        **os.environ,
        "UAT_GH_STATE": str(tmp_path / "gh-state.json"),
        "UAT_BOARD_STATE": str(tmp_path / "board.json"),
        "UAT_GH_LOG": str(tmp_path / "gh.log"),
    }
    command = [
        sys.executable,
        str(FAKE),
        "issue",
        "list",
        "--author",
        "octocat",
        "--state",
        "all",
        "--limit",
        "50",
        "--json",
        "number,url,title,createdAt,body",
    ]

    # Act
    completed = subprocess.run(command, capture_output=True, text=True, env=environment, check=True)

    # Assert
    [issue] = json.loads(completed.stdout)
    assert (issue["number"], issue["title"]) == (63, "Login is blank")
    assert issue["createdAt"] == "2026-11-02T08:30:00Z"
    assert issue["author"] == {"login": "octocat"}
