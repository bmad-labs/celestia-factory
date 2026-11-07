#!/bin/bash
# TC-6.4-01-the-retro-merge-starts-one-restart-for-both-roles.md: its fenced bash blocks and every verify
# command, in file order, verbatim. The only shell lines that are not the case's are the top PATH (the guest's
# non-interactive PATH has no Homebrew) and the RUN_DIR/PROJECT_ROOT prefix the test plan exports.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-05/tc-6401b
mkdir -p "$RUN_DIR/evidence"

# --- case line 39: Given bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6401-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6401-harness.txt"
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
stories:
  - id: 6-3
    unit: epic-6
    title: The Epic closes
    kind: feature
    depends_on: []
    touches: ["src/observe/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-3
        sha256: 1f2e3d4c5b6a79880a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f6071
YAML
mkdir -p "$FACTORY/runs/6-3"
cat > "$FACTORY/runs/6-3/state.jsonl" <<'JSON'
{"id": "0199a6f0-0640-7000-8000-000000000642", "time": "2026-11-07T09:10:00Z", "agent": "dev", "kind": "run.state-changed", "request_id": "lab-1-dev:run:6-3:6401", "story_id": "6-3", "from": "merging", "to": "merged", "lab_id": "lab-1"}
JSON
SCRATCH=/tmp/cfuat-37/scratch-6401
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
    "id": "0199a6f0-0640-7000-8000-000000000001", "time": "2026-11-07T09:30:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6401",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6401",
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
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6401-restart.txt" 2>&1
printf '%s\n' "{\"request_id\": \"delivery-manager:request:merge:51:${PR_SHA:0:12}:retro\", \"action\": \"merge\", \"pr\": 51, \"sha\": \"$PR_SHA\", \"work_unit\": \"epic-6\"}" \
  > "$RUN_DIR/evidence/tc-6401-merge-request.json"
# The merge runs inside the Delivery Manager's own process, so the runner binds the caller to that
# session; a call from the case's shell would answer CF207. The stand-in waits for the go file.
(
  while [ ! -e "$RUN_DIR/evidence/tc-6401-go" ]; do sleep 1; done
  celestia request < "$RUN_DIR/evidence/tc-6401-merge-request.json" \
    > "$RUN_DIR/evidence/tc-6401-merge.json" 2>&1
  sleep 3600
) & STANDIN_DM=$!
sleep 3600 & STANDIN_LEAD=$!
SESSION_PID=$STANDIN_DM python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6401-dm-session.txt" 2>&1
SESSION_PID=$STANDIN_LEAD python3 "$HARNESS/write-session.py" review-lead review-lead "Ashblade" \
  > "$RUN_DIR/evidence/tc-6401-lead-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DM" "$STANDIN_LEAD" > "$RUN_DIR/evidence/tc-6401-standins.txt"
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6401-sha.txt"
cat "$RUN_DIR/evidence/tc-6401-dm-session.txt" "$RUN_DIR/evidence/tc-6401-lead-session.txt"
echo "block_exit=$?"

# --- case line 127: verify 1
echo "--- verify 1 (case line 127): runner restarted"
set -x
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6401-restart.txt"
echo "verify_exit=$?"
set +x

# --- case line 128: verify 2
echo "--- verify 2 (case line 128): both Role shells registered"
set -x
grep -c 'registered delivery-manager delivery-manager' "$RUN_DIR/evidence/tc-6401-dm-session.txt"
grep -c 'registered review-lead review-lead' "$RUN_DIR/evidence/tc-6401-lead-session.txt"
echo "verify_exit=$?"
set +x

# --- case line 129: verify 3
echo "--- verify 3 (case line 129): no restart record yet"
set -x
test ! -e "$FACTORY_HOME/registry/stop.json"; echo $?
echo "verify_exit=$?"
set +x

# --- case line 133: When bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6401-sha.txt")
find "$FACTORY_HOME/registry/doorbell" -type f -name '*.bell' -delete 2>/dev/null || true
: > "$RUN_DIR/evidence/tc-6401-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-6401-merge.json" &&
    test -s "$FACTORY_HOME/registry/stop.json" && break
  sleep 1
done
python3 - "$FACTORY_HOME" "$FACTORY_HOME/gate/state/.factory" > "$RUN_DIR/evidence/tc-6401-facts.txt" <<'PY'
import json, pathlib, sys
home, factory = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
PREFIX = "runner:notice:epic-restart:"
stop = json.loads((home / "registry/stop.json").read_text(encoding="utf-8"))
print("mode", stop["mode"])
print("steps", len(stop["sessions"]))
for step in stop["sessions"]:
    print("step", step["agent_id"], step["phase"], step["end_reason"],
          step["relaunch"]["fresh"], step["relaunch"]["role"])
for agent in ("delivery-manager", "review-lead"):
    path = factory / "agents" / agent / "inbox.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    items = [row for row in rows if row["kind"] == "inbox.item"]
    notices = [row for row in items if row["request_id"].startswith(PREFIX)]
    print("notices", agent, len(notices))
    print("outcomes", agent, len([row for row in items if row.get("item") == "request-outcome"]))
    if notices:
        summary, key = notices[0]["summary"], notices[0]["request_id"]
        print("key", key)
        print("order", summary.index("celestia handover write --scope epic")
              < summary.index("celestia final-save"))
        print("unit", "--work-unit epic-6" in summary)
        print("request", "--request-id <id>" in summary)
    bell = home / "registry/doorbell" / f"{agent}.bell"
    try:
        lines = bell.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    print("wakes", agent, len([line for line in lines if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6401-merge.json" "$RUN_DIR/evidence/tc-6401-facts.txt"
echo "block_exit=$?"

# --- case line 176: verify 4
echo "--- verify 4 (case line 176): merge answered ok"
set -x
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6401-merge.json"
echo "verify_exit=$?"
set +x

# --- case line 177: verify 5
echo "--- verify 5 (case line 177): one restart record with both steps"
set -x
grep -c '^mode restart$' "$RUN_DIR/evidence/tc-6401-facts.txt"
grep -c '^steps 2$' "$RUN_DIR/evidence/tc-6401-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 178: verify 6
echo "--- verify 6 (case line 178): each step epic-restart with fresh relaunch of its Role"
set -x
grep -c '^step delivery-manager notice epic-restart True delivery-manager$' "$RUN_DIR/evidence/tc-6401-facts.txt"
grep -c '^step review-lead notice epic-restart True review-lead$' "$RUN_DIR/evidence/tc-6401-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 179: verify 7
echo "--- verify 7 (case line 179): each Role's inbox holds one notice"
set -x
grep -c '^notices delivery-manager 1$' "$RUN_DIR/evidence/tc-6401-facts.txt"
grep -c '^notices review-lead 1$' "$RUN_DIR/evidence/tc-6401-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 180: verify 8
echo "--- verify 8 (case line 180): outcome item beside the notice for the DM only"
set -x
grep -c '^outcomes delivery-manager 1$' "$RUN_DIR/evidence/tc-6401-facts.txt"
grep -c '^outcomes review-lead 0$' "$RUN_DIR/evidence/tc-6401-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 181: verify 9
echo "--- verify 9 (case line 181): each notice keyed by unit, last Story and Role"
set -x
grep -c '^key runner:notice:epic-restart:epic-6:6-3:delivery-manager$' "$RUN_DIR/evidence/tc-6401-facts.txt"
grep -c '^key runner:notice:epic-restart:epic-6:6-3:review-lead$' "$RUN_DIR/evidence/tc-6401-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 182: verify 10
echo "--- verify 10 (case line 182): handover before save, unit and request id named"
set -x
grep -c '^order True$' "$RUN_DIR/evidence/tc-6401-facts.txt"
grep -c '^unit True$' "$RUN_DIR/evidence/tc-6401-facts.txt"
grep -c '^request True$' "$RUN_DIR/evidence/tc-6401-facts.txt"
echo "verify_exit=$?"
set +x

# --- case line 183: verify 11
echo "--- verify 11 (case line 183): bells"
set -x
grep -c '^wakes delivery-manager 2$' "$RUN_DIR/evidence/tc-6401-facts.txt"
grep -c '^wakes review-lead 1$' "$RUN_DIR/evidence/tc-6401-facts.txt"
echo "verify_exit=$?"
set +x

# --- raw artifacts for the summary (observation only, not a case line)
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6401-dm-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY/agents/review-lead/inbox.jsonl" "$RUN_DIR/evidence/tc-6401-lead-inbox.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-6401-dm-bell.txt" 2>/dev/null || true
cp "$FACTORY_HOME/registry/doorbell/review-lead.bell" "$RUN_DIR/evidence/tc-6401-lead-bell.txt" 2>/dev/null || true
cp "$FACTORY_HOME/registry/stop.json" "$RUN_DIR/evidence/tc-6401-stop.json" 2>/dev/null || true
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-6401-registry.json" 2>/dev/null || true
cp "$RUN_DIR/evidence/runner.log" "$RUN_DIR/evidence/tc-6401-runner.log" 2>/dev/null || true
cp "$UAT_GH_STATE" "$RUN_DIR/evidence/tc-6401-gh-state.json" 2>/dev/null || true
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6401b-health.json" 2>/dev/null || true
cp "$FACTORY/agents/delivery-manager/sessions.jsonl" "$RUN_DIR/evidence/tc-6401b-dm-sessions.jsonl" 2>/dev/null || true
cp "$FACTORY/agents/review-lead/sessions.jsonl" "$RUN_DIR/evidence/tc-6401b-lead-sessions.jsonl" 2>/dev/null || true

# --- case line 186: Cleanup bash block
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-6401-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-6401-standins.txt")" 2>/dev/null || true
rm -rf /tmp/cfuat-37/scratch-6401
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "block_exit=$?"
