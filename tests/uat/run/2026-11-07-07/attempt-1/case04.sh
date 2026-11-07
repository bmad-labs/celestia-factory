#!/bin/bash
# TC-6.4-04-a-running-story-holds-the-restart-back.md: its fenced bash blocks and every verify command,
# in file order, verbatim. The only shell lines that are not the case's are the top PATH (the guest's
# non-interactive PATH has no Homebrew), the RUN_DIR/PROJECT_ROOT prefix the test plan exports, and the
# out-of-band snapshot watcher the run brief asks for.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-07
mkdir -p "$RUN_DIR/evidence"

# --- case line 42: Given bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6404-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6404-harness.txt"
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
  - id: epic-7
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The next Epic starts.
    approved_by: 0199a6f0-0640-7000-8000-000000000641
stories:
  - id: 6-2
    unit: epic-6
    title: Problems the User files become Stories
    kind: feature
    depends_on: []
    touches: ["src/observe/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 7-1
    unit: epic-7
    title: The next Epic starts here
    kind: feature
    depends_on: []
    touches: ["src/next/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-7-1
        sha256: 2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a
YAML
mkdir -p "$FACTORY/runs/6-2"
cat > "$FACTORY/runs/6-2/state.jsonl" <<'JSON'
{"id": "0199a6f0-0640-7000-8000-000000000644", "time": "2026-11-07T09:00:00Z", "agent": "lab-1-dev", "kind": "run.state-changed", "request_id": "lab-1-dev:run:6-2:6404", "story_id": "6-2", "from": "claimed", "to": "building", "lab_id": "lab-1"}
JSON
SCRATCH=/tmp/cfuat-37/scratch-6404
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
    "id": "0199a6f0-0640-7000-8000-000000000004", "time": "2026-11-07T09:30:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6404",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6404",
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
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6404-restart.txt" 2>&1
printf '%s\n' "{\"request_id\": \"delivery-manager:request:merge:51:${PR_SHA:0:12}:retro\", \"action\": \"merge\", \"pr\": 51, \"sha\": \"$PR_SHA\", \"work_unit\": \"epic-6\"}" \
  > "$RUN_DIR/evidence/tc-6404-merge-request.json"
printf '%s\n' '{"request_id": "delivery-manager:run:7-1:claim:6404", "story_id": "7-1", "to": "claimed", "lab_id": "lab-1"}' \
  > "$RUN_DIR/evidence/tc-6404-claim-request.json"
printf '%s\n' '{"request_id": "delivery-manager:run:6-2:park:6404", "story_id": "6-2", "to": "parked", "reason": "the last Story of the unit ends"}' \
  > "$RUN_DIR/evidence/tc-6404-park-request.json"
# The merge, the claim and the park run inside the Delivery Manager's own process, so the runner binds the
# caller to that session; a call from the case's shell would answer CF207. The stand-in waits for each go file.
(
  while [ ! -e "$RUN_DIR/evidence/tc-6404-go" ]; do sleep 1; done
  celestia request < "$RUN_DIR/evidence/tc-6404-merge-request.json" \
    > "$RUN_DIR/evidence/tc-6404-merge.json" 2>&1
  sleep 12
  celestia run set < "$RUN_DIR/evidence/tc-6404-claim-request.json" \
    > "$RUN_DIR/evidence/tc-6404-claim.json" 2>&1
  while [ ! -e "$RUN_DIR/evidence/tc-6404-park-go" ]; do sleep 1; done
  celestia run set < "$RUN_DIR/evidence/tc-6404-park-request.json" \
    > "$RUN_DIR/evidence/tc-6404-park.json" 2>&1
  sleep 3600
) & STANDIN_DM=$!
sleep 3600 & STANDIN_LEAD=$!
SESSION_PID=$STANDIN_DM python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6404-dm-session.txt" 2>&1
SESSION_PID=$STANDIN_LEAD python3 "$HARNESS/write-session.py" review-lead review-lead "Ashblade" \
  > "$RUN_DIR/evidence/tc-6404-lead-session.txt" 2>&1
printf '%s %s\n' "$STANDIN_DM" "$STANDIN_LEAD" > "$RUN_DIR/evidence/tc-6404-standins.txt"
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6404-sha.txt"
cat "$RUN_DIR/evidence/tc-6404-restart.txt"

# --- out-of-band snapshots: ask, stop, run state, health and both inboxes, on every content change.
snapshot() {
  local tag="$1"
  mkdir -p "$tag"
  for f in registry/epic-restart.json registry/stop.json runs/6-2/state.jsonl registry/health.json \
           gate/state/.factory/agents/delivery-manager/inbox.jsonl \
           gate/state/.factory/agents/review-lead/inbox.jsonl; do
    if [ -e "$FACTORY_HOME/$f" ]; then
      cp "$FACTORY_HOME/$f" "$tag/$(printf '%s' "$f" | tr / _)"
    fi
  done
}
(
  last=""
  while [ ! -e "$RUN_DIR/evidence/tc-6404-watch-stop" ]; do
    ts=$(date -u +%Y%m%dT%H%M%SZ)
    now=""
    for f in registry/epic-restart.json registry/stop.json runs/6-2/state.jsonl registry/health.json; do
      p="$FACTORY_HOME/$f"
      if [ -e "$p" ]; then now="$now $f=$(shasum -a 256 "$p" | cut -c1-12)"; fi
    done
    if [ "$now" != "$last" ]; then
      last="$now"
      snapshot "$RUN_DIR/evidence/tc-6404-snap-$ts"
      echo "$ts$now" >> "$RUN_DIR/evidence/tc-6404-snapshots.txt"
    fi
    sleep 2
  done
) & WATCH=$!

echo "--- verify 1 (case line 155): the runner restarted over the seeded home"
set -x
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6404-restart.txt"
echo "verify_exit=$?"
set +x

echo "--- verify 2 (case line 156): Story 6-2's run reads building"
set -x
grep -c '"to":"building"' "$FACTORY/runs/6-2/state.jsonl"
echo "verify_exit=$?"
set +x

# --- case line 159: When bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6404-sha.txt")
: > "$RUN_DIR/evidence/tc-6404-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-6404-claim.json" && break
  sleep 1
done
cp "$RUN_DIR/evidence/runner.log" "$RUN_DIR/evidence/tc-6404-runner.log"
python3 - "$FACTORY_HOME" > "$RUN_DIR/evidence/tc-6404-facts.txt" <<'PY'
import json, pathlib, sys
home = pathlib.Path(sys.argv[1])
PREFIX = "runner:notice:epic-restart:"
print("stop_present", (home / "registry/stop.json").exists())
ask_path = home / "registry/epic-restart.json"
asks = json.loads(ask_path.read_text(encoding="utf-8")) if ask_path.exists() else []
print("asks", len(asks))
for ask in asks:
    print("ask", ask["work_unit"], ask["story_id"])
for agent in ("delivery-manager", "review-lead"):
    path = home / "gate/state/.factory/agents" / agent / "inbox.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    items = [row for row in rows if row["kind"] == "inbox.item"]
    print("notices", agent, len([row for row in items if row["request_id"].startswith(PREFIX)]))
    print("outcomes", agent, len([row for row in items if row.get("item") == "request-outcome"]))
PY
cat "$RUN_DIR/evidence/tc-6404-merge.json" "$RUN_DIR/evidence/tc-6404-facts.txt" \
  "$RUN_DIR/evidence/tc-6404-claim.json"

echo "--- verify 3 (case line 190): the merge still answered ok"
set -x
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6404-merge.json"
echo "verify_exit=$?"
set +x

echo "--- verify 4 (case line 191): no restart record was written"
set -x
grep -c '^stop_present False$' "$RUN_DIR/evidence/tc-6404-facts.txt"
echo "verify_exit=$?"
set +x

echo "--- verify 5 (case line 192): no Epic-restart notice in either inbox"
set -x
grep -c '^notices delivery-manager 0$' "$RUN_DIR/evidence/tc-6404-facts.txt"
grep -c '^notices review-lead 0$' "$RUN_DIR/evidence/tc-6404-facts.txt"
grep -c '^outcomes delivery-manager 1$' "$RUN_DIR/evidence/tc-6404-facts.txt"
grep -c '^outcomes review-lead 0$' "$RUN_DIR/evidence/tc-6404-facts.txt"
echo "verify_exit=$?"
set +x

echo "--- verify 6 (case line 193): the refusal kept the ask"
set -x
grep -c '^asks 1$' "$RUN_DIR/evidence/tc-6404-facts.txt"
grep -c '^ask epic-6 6-2$' "$RUN_DIR/evidence/tc-6404-facts.txt"
echo "verify_exit=$?"
set +x

echo "--- verify 7 (case line 194): the claim is refused while the ask holds"
set -x
python3 -c 'import json,sys; answer=json.load(open(sys.argv[1])); print(answer["code"], "epic-restart" in answer["message"], "epic-6" in answer["message"])' "$RUN_DIR/evidence/tc-6404-claim.json"
echo "verify_exit=$?"
set +x

echo "--- verify 8 (case line 195): the runner logged why it waits"
set -x
grep -c 'epic-6: Story 6-2 has not ended; the Epic restart waits' "$RUN_DIR/evidence/tc-6404-runner.log"
echo "verify_exit=$?"
set +x

echo "=== held-state snapshots (out of band, before the park)"
snapshot "$RUN_DIR/evidence/tc-6404-held"
cp "$FACTORY/runs/6-2/state.jsonl" "$RUN_DIR/evidence/tc-6404-state-before-park.jsonl"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6404-inbox-dm-before-park.jsonl" 2>/dev/null || true
cp "$FACTORY/agents/review-lead/inbox.jsonl" "$RUN_DIR/evidence/tc-6404-inbox-lead-before-park.jsonl" 2>/dev/null || true
cat "$FACTORY_HOME/registry/epic-restart.json" 2>/dev/null | tee "$RUN_DIR/evidence/tc-6404-ask-before-park.json"

# --- case line 198: When bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-6404-park-go"
for _ in $(seq 1 30); do
  test -s "$RUN_DIR/evidence/tc-6404-park.json" && break
  sleep 1
done
for _ in $(seq 1 30); do
  test -s "$FACTORY_HOME/registry/stop.json" && break
  sleep 5
done
python3 - "$FACTORY_HOME" > "$RUN_DIR/evidence/tc-6404-retry.txt" <<'PY'
import json, pathlib, sys
home = pathlib.Path(sys.argv[1])
PREFIX = "runner:notice:epic-restart:"
ask_path = home / "registry/epic-restart.json"
asks = json.loads(ask_path.read_text(encoding="utf-8")) if ask_path.exists() else []
print("ask_units", ",".join(sorted(ask["work_unit"] for ask in asks)) or "-")
stop_path = home / "registry/stop.json"
stop = json.loads(stop_path.read_text(encoding="utf-8")) if stop_path.exists() else {"sessions": []}
print("steps", len(stop["sessions"]))
for agent in ("delivery-manager", "review-lead"):
    path = home / "gate/state/.factory/agents" / agent / "inbox.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    notices = [row for row in rows if row["kind"] == "inbox.item" and row["request_id"].startswith(PREFIX)]
    print("notices", agent, len(notices))
    print("key", notices[0]["request_id"] if notices else "-")
PY
cat "$RUN_DIR/evidence/tc-6404-retry.txt" "$RUN_DIR/evidence/tc-6404-park.json"

echo "--- verify 9 (case line 230): the park ran through the runner"
set -x
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6404-park.json"
echo "verify_exit=$?"
set +x

echo "--- verify 10 (case line 231): Story 6-2 reads parked"
set -x
grep -c '"to":"parked"' "$FACTORY/runs/6-2/state.jsonl"
echo "verify_exit=$?"
set +x

echo "--- verify 11 (case line 232): the held ask became a real restart"
set -x
grep -c '^steps 2$' "$RUN_DIR/evidence/tc-6404-retry.txt"
echo "verify_exit=$?"
set +x

echo "--- verify 12 (case line 233): each Role holds one notice"
set -x
grep -c '^notices delivery-manager 1$' "$RUN_DIR/evidence/tc-6404-retry.txt"
grep -c '^key runner:notice:epic-restart:epic-6:6-2:delivery-manager$' "$RUN_DIR/evidence/tc-6404-retry.txt"
grep -c '^key runner:notice:epic-restart:epic-6:6-2:review-lead$' "$RUN_DIR/evidence/tc-6404-retry.txt"
echo "verify_exit=$?"
set +x

echo "--- verify 13 (case line 234): the pending ask is dropped"
set -x
grep -c '^ask_units -$' "$RUN_DIR/evidence/tc-6404-retry.txt"
echo "verify_exit=$?"
set +x

echo "=== final snapshots (out of band, after the restart landed)"
snapshot "$RUN_DIR/evidence/tc-6404-after"
cp "$FACTORY/runs/6-2/state.jsonl" "$RUN_DIR/evidence/tc-6404-run-state.jsonl"
cp "$FACTORY_HOME/registry/stop.json" "$RUN_DIR/evidence/tc-6404-stop.json" 2>/dev/null || echo "stop record absent"
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6404-health.json" 2>/dev/null || echo "no health.json (no health problem)"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6404-inbox-dm.jsonl" 2>/dev/null || true
cp "$FACTORY/agents/review-lead/inbox.jsonl" "$RUN_DIR/evidence/tc-6404-inbox-lead.jsonl" 2>/dev/null || true
ls "$FACTORY_HOME/registry/epic-restart.json" >/dev/null 2>&1 \
  && cp "$FACTORY_HOME/registry/epic-restart.json" "$RUN_DIR/evidence/tc-6404-ask-after.json" \
  || echo "ask file absent after the restart"
test -e "$FACTORY_HOME/registry/epic-restart.json"; echo "ask_after_absent=$?"
test -e "$FACTORY_HOME/registry/health.json"; echo "health_absent=$?"

# stop the watcher before cleanup
: > "$RUN_DIR/evidence/tc-6404-watch-stop"
wait "$WATCH" 2>/dev/null

# --- case line 237: Cleanup block
export RUN_DIR
kill "$(awk '{print $1}' "$RUN_DIR/evidence/tc-6404-standins.txt")" \
  "$(awk '{print $2}' "$RUN_DIR/evidence/tc-6404-standins.txt")" 2>/dev/null || true
rm -rf /tmp/cfuat-37/scratch-6404
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"

echo CASE_DONE
