"""Diagnostic seed: same records as the cases, checks carrying `app.slug` as GitHub returns them.

Not a case file. Used only to learn whether the product grades correctly once the stand-in mimics GitHub.
"""

import json
import pathlib
import sys

factory, gh_state, sha, branch, checks_json, tag = (
    pathlib.Path(sys.argv[1]),
    pathlib.Path(sys.argv[2]),
    sys.argv[3],
    sys.argv[4],
    sys.argv[5],
    sys.argv[6],
)
runs = factory / "runs/5-6"
runs.mkdir(parents=True, exist_ok=True)
with (runs / "state.jsonl").open("a", encoding="utf-8") as handle:
    handle.write(json.dumps({
        "id": f"0199a6f0-9000-7000-8000-{tag.zfill(12)}",
        "time": "2026-11-05T09:00:00Z",
        "agent": "review-lead",
        "kind": "run.state-changed",
        "request_id": f"diag:5-6:reviewing:{tag}",
        "story_id": "5-6",
        "from": "validating",
        "to": "reviewing",
        "lab_id": "lab-1",
        "sha": sha,
        "pr": 51,
        "lab_loop": 0,
        "review_cycle": 0,
    }) + "\n")
with (runs / "holdouts.jsonl").open("a", encoding="utf-8") as handle:
    handle.write(json.dumps({
        "id": f"0199a6f0-9001-7000-8000-{tag.zfill(12)}",
        "time": "2026-11-05T08:59:00Z",
        "agent": "lab-1-validator",
        "kind": "holdout.result",
        "request_id": f"diag:5-6:holdout:{tag}",
        "target": "story",
        "scenario_id": "HS-01",
        "sha": sha,
        "result": "pass",
        "story_id": "5-6",
    }) + "\n")
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": f"0199a6f0-9002-7000-8000-{tag.zfill(12)}",
    "time": "2026-11-05T08:58:00Z",
    "agent": "review-lead",
    "kind": "review.verdict",
    "request_id": f"diag:review-lead:verdict:5-6:{tag}",
    "story_id": "5-6",
    "pr": 51,
    "sha": sha,
    "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-1000",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {
    "number": 51,
    "url": "https://github.com/acme/uat37/pull/51",
    "headRefOid": sha,
    "headRefName": branch,
    "baseRefName": "staging",
    "state": "OPEN",
    "mergedAt": None,
}
state["checks"][sha] = [
    {**run, "app": {"slug": "celestia-factory"}, "id": index + 1}
    for index, run in enumerate(json.loads(checks_json))
]
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("diag-seeded", tag, sha)
