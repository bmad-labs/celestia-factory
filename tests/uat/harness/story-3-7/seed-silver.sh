#!/bin/sh
# Put one commit on the Story branch of PR 51 and seed what a grade at that commit reads: the run in
# `reviewing`, a passed Holdout Scenario, the approving verdict and green CI.
#   seed-silver.sh auth <text>   the commit writes <text> to src/auth/login.py, an "always review" path
#   seed-silver.sh plain <text>  the commit removes that file and writes <text> to src/shop.py
# Prints the SHA. The PR's comments, reviews, labels and assignees stay as they are.
set -eu
HARNESS_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$HARNESS_DIR/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-silver
BRANCH=story/5-8-silver
if [ ! -d "$SCRATCH" ]; then
  git clone -q "$UAT_ORIGIN" "$SCRATCH"
  git -C "$SCRATCH" checkout -q -b "$BRANCH" origin/staging
fi
mkdir -p "$SCRATCH/src/auth"
if [ "$1" = auth ]; then
  printf '%s\n' "$2" > "$SCRATCH/src/auth/login.py"
else
  rm -f "$SCRATCH/src/auth/login.py"
  printf '%s\n' "$2" > "$SCRATCH/src/shop.py"
fi
git -C "$SCRATCH" add -A
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-8: $1"
git -C "$SCRATCH" push -q origin "$BRANCH"
SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$SHA" "$FACTORY_HOME/registry/write-journal.txt" <<'PY'
import json, pathlib, sys, uuid
from datetime import UTC, datetime

factory, gh_state, sha = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
journal = pathlib.Path(sys.argv[4])
now = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def row(agent, kind, request_id, **fields):
    return {"id": str(uuid.uuid7()), "time": now, "agent": agent, "kind": kind, "request_id": request_id, **fields}


def append(relative, record):
    path = factory / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


append("runs/5-8/state.jsonl", row(
    "review-lead", "run.state-changed", f"seed:5-8:reviewing:{sha[:12]}", story_id="5-8",
    **{"from": "validating", "to": "reviewing"}, lab_id="lab-1", sha=sha, pr=51, lab_loop=0, review_cycle=0,
))
append("runs/5-8/holdouts.jsonl", row(
    "lab-1-validator", "holdout.result", f"seed:5-8:holdout:{sha[:12]}", target="story",
    scenario_id="HS-01", sha=sha, result="pass", story_id="5-8",
))
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps(row(
    "review-lead", "review.verdict", f"review-lead:verdict:5-8:{sha[:12]}", story_id="5-8", pr=51, sha=sha,
    verdict="approve", review_url="https://github.com/acme/uat37/pull/51#pullrequestreview-1000", findings=[],
), indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {
    "number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
    "headRefName": "story/5-8-silver", "baseRefName": "staging", "state": "OPEN", "mergedAt": None,
    "title": "Lock an account after five wrong passwords",
}
state.setdefault("checks", {})[sha] = [
    {"name": name, "status": "completed", "conclusion": "success", "app": {"slug": "celestia-factory"}}
    for name in ("factory-quality", "factory-quality/tests", "quality-weakened")
]
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
known = journal.read_text(encoding="utf-8").splitlines() if journal.exists() else []
wanted = ["runs/5-8/state.jsonl", "runs/5-8/holdouts.jsonl", f"reviews/51/{sha}.json"]
with journal.open("a", encoding="utf-8") as handle:
    handle.writelines(f"{path}\n" for path in wanted if path not in known)
PY
echo "$SHA"
