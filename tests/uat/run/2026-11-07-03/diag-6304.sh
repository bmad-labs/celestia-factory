#!/bin/bash
# Diagnosis only, not a case: TC-6.3-04's conflict leg with the retro branch also carrying
# sprint-status.yaml, the third Retro output the rule needs in the head tree. Prints the CF402 answer
# and the refusal row, so a failure is attributed to the case seed or to the product.
set -u
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-03/tc-6304-diag
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/diag-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6304diag
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" config user.name UAT
git -C "$SCRATCH" config user.email uat@example.com
git -C "$SCRATCH" checkout -q -b retro/epic-6 origin/staging
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 6 retrospective\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
printf 'retro: {} # the retro keys\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/sprint-status.yaml"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "docs: epic 6 retrospective"
git -C "$SCRATCH" push -q origin retro/epic-6
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
git -C "$SCRATCH" checkout -q staging
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
cat > "$SCRATCH/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The unit whose retrospective this PR carries.
    approved_by: 0199a6f0-0634-7000-8000-000000000002
stories:
  - id: 6-1
    unit: epic-6
    title: The unit's only Story
    kind: feature
    depends_on: []
    touches: ["src/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "plan: a Plan PR lands after the retro branch point"
git -C "$SCRATCH" push -q origin staging
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0634-7000-8000-000000000001", "time": "2026-11-07T10:00:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6304",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6304",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "retro/epic-6", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Epic 6 retrospective"}
state["merges"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
PY
grep -qx "reviews/51/$PR_SHA.json" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "reviews/51/$PR_SHA.json" >> "$FACTORY_HOME/registry/write-journal.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/diag-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/diag-dm-session.txt" 2>&1
celestia request <<JSON > "$RUN_DIR/evidence/diag-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:retro", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "epic-6"}
JSON
sleep 5
python3 - "$FACTORY" "$UAT_GH_STATE" > "$RUN_DIR/evidence/diag-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
factory, gh_state = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
rows = [json.loads(line) for line in (factory / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
for row in rows:
    if row.get("kind") in ("request.refused", "request.failed"):
        print(row.get("kind"), row.get("code"), row.get("message"))
print("merges", len(json.loads(gh_state.read_text(encoding="utf-8"))["merges"]))
PY
cat "$RUN_DIR/evidence/diag-merge.json" "$RUN_DIR/evidence/diag-facts.txt"
"$HARNESS/stop-harness.sh"
