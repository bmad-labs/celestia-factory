#!/bin/bash
# TC-6.3-03-a-retro-pr-merges-on-the-verdict.md: its fenced bash blocks and every verify command, in file order, verbatim.
# The only shell lines that are not the case's are the top PATH (the guest's non-interactive PATH has no Homebrew)
# and the RUN_DIR/PROJECT_ROOT prefix the case assumes the test plan exports.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-04/tc-6303
mkdir -p "$RUN_DIR/evidence"

# --- line 35: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6303-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6303-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6303
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b retro/epic-6 origin/staging
git -C "$SCRATCH" config user.name UAT
git -C "$SCRATCH" config user.email uat@example.com
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 6 retrospective\n\n## Findings\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
printf 'last_updated: 11-07-2026 10:00\ndevelopment_status:\n  epic-6-retrospective: done\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/sprint-status.yaml"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "docs: epic 6 retrospective"
git -C "$SCRATCH" push -q origin retro/epic-6
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0633-7000-8000-000000000001", "time": "2026-11-07T09:30:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6303",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6303",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "retro/epic-6", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Epic 6 retrospective"}
state["merges"] = []
state["check_runs"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
for path in "reviews/51/$PR_SHA.json"; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6303-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6303-dm-session.txt" 2>&1
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6303-sha.txt"
cat "$RUN_DIR/evidence/tc-6303-restart.txt"
echo "block_exit=$?"

# --- line 88: verify 1
echo "--- verify 1, case line 88"
set -x
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6303-restart.txt"
echo "verify_exit=$?"
set +x

# --- line 91: case bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6303-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-6303-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:retro", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "epic-6"}
JSON
python3 - "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6303-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
state = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
merge = state["merges"][-1]
check = state["check_runs"][-1]
print("merges", len(state["merges"]))
print("check", check["name"], check["external_id"], check["output"]["title"])
print("head", merge["argv"][merge["argv"].index("--match-head-commit") + 1])
PY
cat "$RUN_DIR/evidence/tc-6303-merge.json" "$RUN_DIR/evidence/tc-6303-facts.txt"
echo "block_exit=$?"

# --- observation only: the raw files behind the merge answer, before the next block resets the stand-in state
cp "$UAT_GH_STATE" "$RUN_DIR/evidence/tc-6303-gh-state.json"
cp "$FACTORY/reviews/51/$PR_SHA.json" "$RUN_DIR/evidence/tc-6303-verdict-51.json" 2>/dev/null || true
find "$FACTORY/reviews" -type f > "$RUN_DIR/evidence/tc-6303-reviews-tree.txt" 2>&1
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6303-dm-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-6303-dm-bell.txt" 2>/dev/null || true

# --- line 109: verify 2
echo "--- verify 2, case line 109"
set -x
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["outcome"])' "$RUN_DIR/evidence/tc-6303-merge.json"
echo "verify_exit=$?"
set +x

# --- line 110: verify 3
echo "--- verify 3, case line 110"
set -x
grep -qx "head $PR_SHA" "$RUN_DIR/evidence/tc-6303-facts.txt"; echo $?
echo "verify_exit=$?"
set +x

# --- line 111: verify 4
echo "--- verify 4, case line 111"
set -x
grep -c '^check factory/graded merge:51:' "$RUN_DIR/evidence/tc-6303-facts.txt"
echo "verify_exit=$?"
grep -q 'epic-6 retrospective$' "$RUN_DIR/evidence/tc-6303-facts.txt"; echo $?
echo "verify_exit=$?"
set +x

# --- line 112: verify 5
echo "--- verify 5, case line 112"
set -x
grep -c '^merges 1$' "$RUN_DIR/evidence/tc-6303-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 113: verify 6
echo "--- verify 6, case line 113"
set -x
git --git-dir "$UAT_ORIGIN" cat-file -e "staging:.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"; echo $?
echo "verify_exit=$?"
set +x

# --- line 114: verify 7
echo "--- verify 7, case line 114"
set -x
test ! -s "$FACTORY/decisions.jsonl"; echo $?
echo "verify_exit=$?"
set +x

# --- line 117: case bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6303b
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q -b retro/epic-6-code origin/staging
git -C "$SCRATCH" config user.name UAT
git -C "$SCRATCH" config user.email uat@example.com
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts" "$SCRATCH/src"
printf '# Epic 6 retrospective\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
printf 'FIX = True\n' > "$SCRATCH/src/fix.py"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "docs: epic 6 retrospective with a fix"
git -C "$SCRATCH" push -q origin retro/epic-6-code
BAD_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$FACTORY" "$UAT_GH_STATE" "$BAD_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/52" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0633-7000-8000-000000000002", "time": "2026-11-07T09:40:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:52:6303",
    "pr": 52, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/52#pullrequestreview-6303",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 52, "url": "https://github.com/acme/uat37/pull/52", "headRefOid": sha,
               "headRefName": "retro/epic-6-code", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Epic 6 retrospective with a fix"}
state["merges"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
PY
for path in "reviews/52/$BAD_SHA.json"; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
celestia request <<JSON > "$RUN_DIR/evidence/tc-6303-bad.json" 2>&1
{"request_id": "delivery-manager:request:merge:52:${BAD_SHA:0:12}:retro", "action": "merge", "pr": 52, "sha": "$BAD_SHA", "work_unit": "epic-6"}
JSON
sleep 5
printf '%s' "$BAD_SHA" > "$RUN_DIR/evidence/tc-6303-bad-sha.txt"
python3 - "$FACTORY" "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6303-bad-facts.txt" <<'PY'
import json, pathlib, sys
factory, gh_state = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
rows = [json.loads(line) for line in (factory / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
refused = [row for row in rows if row.get("kind") == "request.refused"][-1]
print("code", refused["code"])
print("names", "src/fix.py" in refused["message"])
print("merges", len(json.loads(gh_state.read_text(encoding="utf-8"))["merges"]))
PY
cat "$RUN_DIR/evidence/tc-6303-bad.json" "$RUN_DIR/evidence/tc-6303-bad-facts.txt"
echo "block_exit=$?"

# --- line 173: verify 8
echo "--- verify 8, case line 173"
set -x
grep -c '"code": "CF412"' "$RUN_DIR/evidence/tc-6303-bad.json"
echo "verify_exit=$?"
set +x

# --- line 174: verify 9
echo "--- verify 9, case line 174"
set -x
grep -c '^names True$' "$RUN_DIR/evidence/tc-6303-bad-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 175: verify 10
echo "--- verify 10, case line 175"
set -x
grep -c '^merges 0$' "$RUN_DIR/evidence/tc-6303-bad-facts.txt"
echo "verify_exit=$?"
set +x

# --- observation only: the request log of both merge asks
cp "$FACTORY/requests.jsonl" "$RUN_DIR/evidence/tc-6303-requests.jsonl" 2>/dev/null || true
cp "$UAT_GH_STATE" "$RUN_DIR/evidence/tc-6303-gh-state-after-bad.json"
find "$FACTORY/reviews" -type f > "$RUN_DIR/evidence/tc-6303-reviews-tree-after-bad.txt" 2>&1

# --- line 178: case bash block
rm -rf /tmp/cfuat-37/scratch-6303 /tmp/cfuat-37/scratch-6303b
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "block_exit=$?"
