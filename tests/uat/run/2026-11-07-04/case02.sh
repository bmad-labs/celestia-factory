#!/bin/bash
# TC-6.3-02-the-last-story-merge-rings-the-dm-once.md: its fenced bash blocks and every verify command, in file order, verbatim.
# The only shell lines that are not the case's are the top PATH (the guest's non-interactive PATH has no Homebrew)
# and the RUN_DIR/PROJECT_ROOT prefix the case assumes the test plan exports.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-04/tc-6302
mkdir -p "$RUN_DIR/evidence"

# --- line 36: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6302-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6302-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6302
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b story/5-7-merge-proof origin/staging
RECORDS="$SCRATCH/.ai-aftifacts/implementation-artifacts"
mkdir -p "$RECORDS" "$SCRATCH/src"
cat > "$RECORDS/spec-5-7-merge-proof.md" <<'MD'
---
title: '5.7 Gold PRs merge to staging'
status: 'in-review'
---

## Tasks & Acceptance
MD
printf 'MERGE = True\n' > "$SCRATCH/src/merge_proof.py"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "5-7: the merge proof"
git -C "$SCRATCH" push -q origin story/5-7-merge-proof
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
mkdir -p "$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
cat > "$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The plan's first unit.
    approved_by: 0199a6f0-0632-7000-8000-000000000001
stories:
  - id: 5-7
    unit: epic-5
    title: Gold PRs merge to staging
    kind: feature
    depends_on: []
    touches: ["src/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-7
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
(factory / "runs/5-7").mkdir(parents=True, exist_ok=True)
(factory / "runs/5-7/state.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0632-7000-8000-000000000007", "time": "2026-11-07T09:02:00Z",
    "agent": "runner", "kind": "run.state-changed", "request_id": f"runner:grade-state:51:{sha[:12]}",
    "story_id": "5-7", "from": "reviewing", "to": "grading", "lab_id": "lab-1", "sha": sha,
    "pr": 51, "lab_loop": 0, "review_cycle": 0,
}) + "\n", encoding="utf-8")
(factory / "runs/5-7/grades.jsonl").write_text(json.dumps({
    "id": "0199a6f0-0632-7000-8000-000000000008", "time": "2026-11-07T09:02:30Z",
    "agent": "runner", "kind": "grade.pr", "request_id": f"runner:grade:51:{sha[:12]}",
    "story_id": "5-7", "pr": 51, "sha": sha, "base_sha": sha, "grade": "gold",
    "failed_checks": [], "risk_flags": [],
}) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "story/5-7-merge-proof", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Gold PRs merge to staging"}
state["merges"] = []
state["check_runs"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
for path in runs/5-7/state.jsonl runs/5-7/grades.jsonl; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6302-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6302-dm-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6302-sha.txt"
cat "$RUN_DIR/evidence/tc-6302-restart.txt" "$RUN_DIR/evidence/tc-6302-dm-session.txt"
echo "block_exit=$?"

# --- line 118: verify 1
echo "--- verify 1, case line 118"
set -x
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6302-restart.txt"
echo "verify_exit=$?"
set +x

# --- line 119: verify 2
echo "--- verify 2, case line 119"
set -x
test ! -s "$FACTORY/agents/delivery-manager/inbox.jsonl"; echo $?
echo "verify_exit=$?"
set +x

# --- line 122: case bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6302-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-6302-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:6302", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
sleep 10
cat "$RUN_DIR/evidence/tc-6302-merge.json"
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-6302-facts.txt" <<'PY'
import json, re, pathlib, sys
factory = pathlib.Path(sys.argv[1])
rows = [json.loads(line) for line in
        (factory / "agents/delivery-manager/inbox.jsonl").read_text(encoding="utf-8").splitlines()]
items = [row for row in rows if row.get("kind") == "inbox.item" and row.get("item") == "notice"]
print("items", len(items))
for item in items:
    print("id", bool(re.fullmatch(r"runner:retro:epic-5:5-7:merged", item["request_id"])))
    print("summary", item["summary"])
    print("ref", item["ref"])
PY
cat "$RUN_DIR/evidence/tc-6302-facts.txt"
echo "block_exit=$?"

# --- line 146: verify 3
echo "--- verify 3, case line 146"
set -x
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["data"]["outcome"])' "$RUN_DIR/evidence/tc-6302-merge.json" | grep -qx "PR 51 squash-merged to staging at $(cut -c1-12 "$RUN_DIR/evidence/tc-6302-sha.txt")"; echo $?
echo "verify_exit=$?"
set +x

# --- line 147: verify 4
echo "--- verify 4, case line 147"
set -x
grep -c '^items 1$' "$RUN_DIR/evidence/tc-6302-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 148: verify 5
echo "--- verify 5, case line 148"
set -x
grep -c '^id True$' "$RUN_DIR/evidence/tc-6302-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 149: verify 6
echo "--- verify 6, case line 149"
set -x
grep -c '^summary The last Story of epic-5 is merged; run `bmad-retrospective -H 5`, with no previous retrospective\.$' "$RUN_DIR/evidence/tc-6302-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 150: verify 7
echo "--- verify 7, case line 150"
set -x
grep -c '^ref .ai-aftifacts/planning-artifacts/epics\.md$' "$RUN_DIR/evidence/tc-6302-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 153: case bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6302-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-6302-replay.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:replay", "action": "merge", "story_id": "5-7", "pr": 51, "sha": "$PR_SHA"}
JSON
sleep 5
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-6302-replay-facts.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
rows = [json.loads(line) for line in
        (factory / "agents/delivery-manager/inbox.jsonl").read_text(encoding="utf-8").splitlines()]
print("items", len([row for row in rows if row.get("item") == "notice"]))
PY
cat "$RUN_DIR/evidence/tc-6302-replay.json" "$RUN_DIR/evidence/tc-6302-replay-facts.txt"
echo "block_exit=$?"

# --- line 171: verify 8
echo "--- verify 8, case line 171"
set -x
grep -c '"outcome": "PR 51 was already merged"' "$RUN_DIR/evidence/tc-6302-replay.json"
echo "verify_exit=$?"
set +x

# --- line 172: verify 9
echo "--- verify 9, case line 172"
set -x
grep -c '^items 1$' "$RUN_DIR/evidence/tc-6302-replay-facts.txt"
echo "verify_exit=$?"
set +x

# --- observation only: the raw files behind the notice and the replay answer
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6302-dm-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-6302-dm-bell.txt" 2>/dev/null || true
cp "$UAT_GH_STATE" "$RUN_DIR/evidence/tc-6302-gh-state.json"
cp "$FACTORY/requests.jsonl" "$RUN_DIR/evidence/tc-6302-requests.jsonl" 2>/dev/null || true
cp "$FACTORY/runs/5-7/grades.jsonl" "$RUN_DIR/evidence/tc-6302-grades.jsonl"

# --- line 175: case bash block
rm -rf /tmp/cfuat-37/scratch-6302
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "block_exit=$?"
