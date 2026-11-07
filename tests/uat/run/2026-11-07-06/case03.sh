#!/bin/bash
# TC-6.4-03-both-sessions-come-back-fresh.md: its fenced bash blocks and every verify command, in file
# order, verbatim. The only shell lines that are not the case's are the top PATH (the guest's
# non-interactive PATH has no Homebrew) and the RUN_DIR/PROJECT_ROOT prefix the test plan exports.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-06/tc-6403
mkdir -p "$RUN_DIR/evidence"

# --- case line 36: Given bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6403-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6403-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS" "$FACTORY_HOME/work/delivery-manager" "$FACTORY_HOME/work/review-lead"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: One Feature ends the Epic.
    approved_by: 0199a6f0-0640-7000-8000-000000000640
stories: []
YAML
SCRATCH=/tmp/cfuat-37/scratch-6403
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
    "id": "0199a6f0-0640-7000-8000-000000000003", "time": "2026-11-07T09:30:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6403",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6403",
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
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6403-restart.txt" 2>&1
printf '%s\n' "{\"request_id\": \"delivery-manager:request:merge:51:${PR_SHA:0:12}:retro\", \"action\": \"merge\", \"pr\": 51, \"sha\": \"$PR_SHA\", \"work_unit\": \"epic-6\"}" \
  > "$RUN_DIR/evidence/tc-6403-merge-request.json"
# Each Role runs its own calls inside its registered process, so the runner binds the caller to that
# session; a call from the case's shell would answer CF207. Both wait for the go file.
(
  while [ ! -e "$RUN_DIR/evidence/tc-6403-go" ]; do sleep 1; done
  celestia request < "$RUN_DIR/evidence/tc-6403-merge-request.json" \
    > "$RUN_DIR/evidence/tc-6403-merge.json" 2>&1
  sleep 40
  celestia final-save --json > "$RUN_DIR/evidence/tc-6403-dm-save.json" 2>&1
  sleep 3600
) & STANDIN_DM=$!
(
  while [ ! -e "$RUN_DIR/evidence/tc-6403-go" ]; do sleep 1; done
  sleep 42
  celestia final-save --json > "$RUN_DIR/evidence/tc-6403-lead-save.json" 2>&1
  sleep 3600
) & STANDIN_LEAD=$!
SESSION_PID=$STANDIN_DM python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6403-dm-session.txt" 2>&1
SESSION_PID=$STANDIN_LEAD python3 "$HARNESS/write-session.py" review-lead review-lead "Ashblade" \
  > "$RUN_DIR/evidence/tc-6403-lead-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DM" "$STANDIN_LEAD" > "$RUN_DIR/evidence/tc-6403-standins.txt"
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-6403-old-registry.json"
rm -f "$FACTORY_HOME/registry/claude-argv.jsonl"
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6403-sha.txt"
cat "$RUN_DIR/evidence/tc-6403-dm-session.txt" "$RUN_DIR/evidence/tc-6403-lead-session.txt"
echo "block_exit=$?"

# --- case line 119: verify 1
echo "--- verify 1 (case line 119): runner restarted"
set -x
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6403-restart.txt"
echo "verify_exit=$?"
set +x

# --- case line 120: verify 2
echo "--- verify 2 (case line 120): both Role sessions registered"
set -x
grep -c 'registered delivery-manager delivery-manager' "$RUN_DIR/evidence/tc-6403-dm-session.txt"
grep -c 'registered review-lead review-lead' "$RUN_DIR/evidence/tc-6403-lead-session.txt"
echo "verify_exit=$?"
set +x

# --- case line 121: verify 3
echo "--- verify 3 (case line 121): no relaunch has run yet"
set -x
test ! -e "$FACTORY_HOME/registry/claude-argv.jsonl"; echo $?
echo "verify_exit=$?"
set +x

# --- case line 124: When bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6403-sha.txt")
: > "$RUN_DIR/evidence/tc-6403-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-6403-merge.json" && break
  sleep 1
done
for _ in $(seq 1 60); do
  test -e "$FACTORY_HOME/registry/claude-argv.jsonl" &&
    test "$(wc -l < "$FACTORY_HOME/registry/claude-argv.jsonl")" -ge 2 && break
  sleep 2
done
python3 - "$FACTORY_HOME" "$FACTORY" "$RUN_DIR/evidence/tc-6403-old-registry.json" \
  > "$RUN_DIR/evidence/tc-6403-facts.txt" <<'PY'
import json, pathlib, sys
home, factory = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
old = json.loads(pathlib.Path(sys.argv[3]).read_text(encoding="utf-8"))
new = json.loads((home / "registry/sessions.json").read_text(encoding="utf-8"))
old_ids = {entry["session_id"] for entry in old["sessions"]}
new_ids = {entry["session_id"] for entry in new["sessions"]}
lines = (home / "registry/claude-argv.jsonl").read_text(encoding="utf-8").splitlines()
for row in lines:
    argv = json.loads(row)["argv"]
    flag = "--resume" if "--resume" in argv else "--session-id" if "--session-id" in argv else "-"
    print("launch", argv[argv.index("--name") + 1], flag)
    print("prompt", argv[-1])
print("old_sessions", len(old_ids & new_ids))
print("stop_present", (home / "registry/stop.json").exists())
for agent in ("delivery-manager", "review-lead"):
    path = factory / "agents" / agent / "sessions.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    ended = [row for row in rows if row["kind"] == "session.ended"]
    print("ended", agent, len(ended), ended[0]["end_reason"] if ended else "-",
          ended[0]["final_save"] if ended else "-")
PY
cat "$RUN_DIR/evidence/tc-6403-facts.txt" "$RUN_DIR/evidence/tc-6403-dm-save.json" \
  "$RUN_DIR/evidence/tc-6403-lead-save.json"
echo "block_exit=$?"

# --- case line 165: verify 4
echo "--- verify 4 (case line 165): each Role's save was acknowledged"
set -x
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["acknowledged"])' "$RUN_DIR/evidence/tc-6403-dm-save.json"
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"]["acknowledged"])' "$RUN_DIR/evidence/tc-6403-lead-save.json"
echo "verify_exit=$?"
set +x

# --- case line 166: verify 5
echo "--- verify 5 (case line 166): each Role ended for the Epic restart with its save"
set -x
grep -c '^ended delivery-manager 1 epic-restart True$' "$RUN_DIR/evidence/tc-6403-facts.txt"
grep -c '^ended review-lead 1 epic-restart True$' "$RUN_DIR/evidence/tc-6403-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 167: verify 6
echo "--- verify 6 (case line 167): launched again with a new session id and no resume"
set -x
grep -c '^launch Domain Keeper --session-id$' "$RUN_DIR/evidence/tc-6403-facts.txt"
grep -c '^launch Neuvillette --session-id$' "$RUN_DIR/evidence/tc-6403-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 168: verify 7
echo "--- verify 7 (case line 168): neither launch resumed a transcript"
set -x
grep -c -- '--resume' "$RUN_DIR/evidence/tc-6403-facts.txt" || true
echo "verify_exit=$?"
set +x

# --- case line 169: verify 8
echo "--- verify 8 (case line 169): each first prompt names its Role skill"
set -x
grep -c '^prompt Load the factory-delivery-manager skill and follow its boot read order.$' "$RUN_DIR/evidence/tc-6403-facts.txt"
grep -c '^prompt Load the factory-review-lead skill and follow its boot read order.$' "$RUN_DIR/evidence/tc-6403-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 170: verify 9
echo "--- verify 9 (case line 170): no session id from before the restart is registered now"
set -x
grep -c '^old_sessions 0$' "$RUN_DIR/evidence/tc-6403-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 171: verify 10
echo "--- verify 10 (case line 171): the restart record is gone once both relaunched"
set -x
grep -c '^stop_present False$' "$RUN_DIR/evidence/tc-6403-facts.txt"
echo "verify_exit=$?"
set +x

# --- raw artifacts for the summary (observation only, not a case line)
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-6403-new-registry.json" 2>/dev/null || true
cp "$FACTORY_HOME/registry/claude-argv.jsonl" "$RUN_DIR/evidence/tc-6403-claude-argv.jsonl" 2>/dev/null || true
cp "$FACTORY/agents/delivery-manager/sessions.jsonl" "$RUN_DIR/evidence/tc-6403-dm-sessions.jsonl" 2>/dev/null || true
cp "$FACTORY/agents/review-lead/sessions.jsonl" "$RUN_DIR/evidence/tc-6403-lead-sessions.jsonl" 2>/dev/null || true
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6403-dm-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY/agents/review-lead/inbox.jsonl" "$RUN_DIR/evidence/tc-6403-lead-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6403-health.json" 2>/dev/null || true
test -e "$FACTORY_HOME/registry/health.json" || echo "health.json absent" > "$RUN_DIR/evidence/tc-6403-health-absent.txt"
cp "$RUN_DIR/evidence/runner.log" "$RUN_DIR/evidence/tc-6403-runner.log" 2>/dev/null || true
cp "$UAT_GH_STATE" "$RUN_DIR/evidence/tc-6403-gh-state.json" 2>/dev/null || true

# --- case line 173: Cleanup bash block
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-6403-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-6403-standins.txt")" 2>/dev/null || true
rm -rf /tmp/cfuat-37/scratch-6403
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "block_exit=$?"
