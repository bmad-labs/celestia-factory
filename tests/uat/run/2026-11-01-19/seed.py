"""Seed what Story 2.6's evidence cases read: one Decision Record and the stand-in GitHub's answers.

The Decision Record is written straight into `.factory/decisions.jsonl`, as Story 2.13's command would:
its id is the one the lesson pages name.
"""

import json
import sys
from pathlib import Path

ROOT = Path("/tmp/cfuat-26")
STATE = ROOT / "gh-state.json"
DECISIONS = ROOT / "home/gate/state/.factory/decisions.jsonl"
DECISION_ID = "01a19000-0000-7000-8000-000000000042"
PULLS = {
    "42": {
        "number": 42,
        "url": "https://github.com/acme/uat26/pull/42",
        "headRefOid": "abc123",
        "state": "MERGED",
        "mergedAt": "2026-11-01T04:00:00Z",
    },
    "43": {
        "number": 43,
        "url": "https://github.com/acme/uat26/pull/43",
        "headRefOid": "def456",
        "state": "OPEN",
        "mergedAt": "",
    },
    "44": {
        "number": 44,
        "url": "https://github.com/acme/uat26/pull/44",
        "headRefOid": "012abc",
        "state": "MERGED",
        "mergedAt": "2026-11-01T04:00:00Z",
    },
}
CHECKS = {
    "abc123": [{"name": "factory-quality", "status": "completed", "conclusion": "success"}],
    "012abc": [{"name": "factory-quality", "status": "completed", "conclusion": "failure"}],
}
ISSUES = {"57": "octocat", "58": "celestia-factory[bot]"}
DECISION = {
    "id": DECISION_ID,
    "time": "2026-11-01T04:00:00Z",
    "agent": "delivery-manager",
    "kind": "decision.recorded",
    "request_id": "delivery-manager:decision:seed-user",
    "subject": "silver-pr",
    "question": "Is one seed user enough for the e2e tests?",
    "user_words": "yes, one seed user is fine",
    "where": "https://github.com/acme/uat26/pull/42#pullrequestreview-1",
    "pr": 42,
    "sha": "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d",
    "copy_url": "https://github.com/acme/uat26/pull/42#issuecomment-1",
}


def main() -> int:
    STATE.write_text(
        json.dumps({"pulls": PULLS, "checks": CHECKS, "issues": ISSUES}, indent=2) + "\n",
        encoding="utf-8",
    )
    DECISIONS.parent.mkdir(parents=True, exist_ok=True)
    DECISIONS.write_text(json.dumps(DECISION, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"seeded {DECISION_ID}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
