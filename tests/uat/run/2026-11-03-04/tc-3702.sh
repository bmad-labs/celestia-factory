#!/bin/bash
# TC-3.7-02, run verbatim from the case file against the scratch runtime on /tmp/cfuat-37.
set -u
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-03-04
export PROJECT_ROOT=/Users/admin/celestia-factory
cd "$RUN_DIR" || exit 1

echo "### Preconditions"
. "$RUN_DIR/env.sh"
echo "--- runner socket"
test -S "$FACTORY_HOME/registry/runner.sock"; echo "socket_exit=$?"
echo "--- gh stand-in"
command -v gh
echo "--- origin heads"
git --git-dir "$UAT_ORIGIN" rev-parse --verify main staging
echo "--- notices in the PO inbox"
grep -c '"item": "notice"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" 2>/dev/null
echo "--- sync problem"
grep -c 'sync:main-staging' "$FACTORY_HOME/registry/health.json" 2>/dev/null
echo "--- watch at start"
cat "$FACTORY_HOME/gate/state/.factory/github-watch.json" 2>/dev/null
echo "--- gh state"
cat "$UAT_GH_STATE"
echo "--- sessions"
cat "$FACTORY_HOME/registry/sessions.json" 2>/dev/null

echo
echo "### Warm-up: the runner's first loop is done (the case's Given names it as already done)"
WARM=$(git --git-dir "$UAT_ORIGIN" rev-parse main)
for _ in $(seq 1 36); do
  test -f "$FACTORY_HOME/registry/runtime.json" &&
    grep -q "\"main_sha\": \"$WARM\"" "$FACTORY_HOME/gate/state/.factory/github-watch.json" && break
  sleep 5
done
echo "warm main=$WARM"
cat "$FACTORY_HOME/registry/runtime.json"
cat "$FACTORY_HOME/gate/state/.factory/github-watch.json"

echo
echo "### Part 1 Given"
. "$RUN_DIR/env.sh"
mkdir -p "$RUN_DIR/evidence"
sleep 900 >/dev/null 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-3702-po-pid.txt"
SESSION_PID=$(cat "$RUN_DIR/evidence/tc-3702-po-pid.txt") \
  python3 "$RUN_DIR/write-session.py" po po Nahida
M1=$(git --git-dir "$UAT_ORIGIN" rev-parse main)
for _ in $(seq 1 36); do
  test -f "$FACTORY_HOME/gate/state/.factory/github-watch.json" &&
    grep -q "\"main_sha\": \"$M1\"" "$FACTORY_HOME/gate/state/.factory/github-watch.json" && break
  sleep 5
done
echo "$M1" > "$RUN_DIR/evidence/tc-3702-head-1.txt"
cat "$FACTORY_HOME/gate/state/.factory/github-watch.json" > "$RUN_DIR/evidence/tc-3702-watch-1.json"
cat "$RUN_DIR/evidence/tc-3702-watch-1.json"

echo "### Part 1 Then"
echo "M1=$M1"
grep -c "\"main_sha\": \"$(cat "$RUN_DIR/evidence/tc-3702-head-1.txt")\"" "$RUN_DIR/evidence/tc-3702-watch-1.json"
grep -c '"item": "notice"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" 2>/dev/null
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-3702-sessions-1.json" 2>/dev/null
cp "$RUN_DIR/evidence/runner.log" "$RUN_DIR/evidence/tc-3702-runner-1.log" 2>/dev/null

echo
echo "### Part 1 When: the User merges a Blueprint Change PR"
. "$RUN_DIR/env.sh"
M1=$(cat "$RUN_DIR/evidence/tc-3702-head-1.txt")
rm -rf "$RUN_DIR/work-main"
git clone --quiet "$UAT_ORIGIN" "$RUN_DIR/work-main"
git -C "$RUN_DIR/work-main" checkout --quiet main
echo "Refunds are allowed within 30 days." > "$RUN_DIR/work-main/blueprint-note.md"
git -C "$RUN_DIR/work-main" add blueprint-note.md
git -C "$RUN_DIR/work-main" -c user.name=uat -c user.email=uat@example.com \
  commit --quiet -m "the User merged a Blueprint Change PR"
git -C "$RUN_DIR/work-main" push --quiet origin main
M2=$(git --git-dir "$UAT_ORIGIN" rev-parse main)
echo "$M2" > "$RUN_DIR/evidence/tc-3702-head-2.txt"
python3 - "$UAT_GH_STATE" "$M2" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["main_sha"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("the stand-in now answers", sys.argv[2], "for commits/main")
PY
# The sync rides the next `loop` tick; 180 s is the budget.
for _ in $(seq 1 36); do
  test -s "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" &&
    grep -q "$M2" "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" && break
  sleep 5
done
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-3702-po-inbox.jsonl" 2>/dev/null
cp "$FACTORY_HOME/gate/state/.factory/github-watch.json" "$RUN_DIR/evidence/tc-3702-watch-2.json"
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-3702-health.json" 2>/dev/null
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-3702-staging-2.txt"
git --git-dir "$UAT_ORIGIN" show staging:blueprint-note.md > "$RUN_DIR/evidence/tc-3702-staging-note.txt" 2>&1
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-3702-po-bell.txt" 2>/dev/null
grep '"api", "repos/acme/uat37/commits/main"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3702-main-calls.jsonl"
grep -i 'sync\|staging' "$RUN_DIR/evidence/runner.log" > "$RUN_DIR/evidence/tc-3702-runner-sync.txt" 2>/dev/null
python3 - "$RUN_DIR/evidence" "$M1" "$M2" <<'PY'
import json, os, sys
evidence, m1, m2 = sys.argv[1], sys.argv[2], sys.argv[3]
items = [json.loads(line) for line in open(f"{evidence}/tc-3702-po-inbox.jsonl", encoding="utf-8")]
notices = [item for item in items if item["item"] == "notice"]
watch = json.load(open(f"{evidence}/tc-3702-watch-2.json", encoding="utf-8"))
health = json.load(open(f"{evidence}/tc-3702-health.json", encoding="utf-8")) if os.path.exists(f"{evidence}/tc-3702-health.json") else {"problems": []}
bells = [line for line in open(f"{evidence}/tc-3702-po-bell.txt", encoding="utf-8").read().splitlines() if line.strip()] if os.path.exists(f"{evidence}/tc-3702-po-bell.txt") else []
calls = [json.loads(line) for line in open(f"{evidence}/tc-3702-main-calls.jsonl", encoding="utf-8")]
note = open(f"{evidence}/tc-3702-staging-note.txt", encoding="utf-8").read().strip()
print("notices:", [(n["ref"], n["to"], n["request_id"]) for n in notices])
print("summary:", notices[0]["summary"] if notices else None)
print("cursor:", watch["main_sha"], "bells:", len(bells))
print("staging holds:", note)
print("main-calls:", len(calls), "argv:", calls[0]["argv"] if calls else None)
print("open problems:", [p["key"] for p in health["problems"]])
assert len(notices) == 1, "one notice for the one new head"
assert notices[0]["ref"] == m2 and notices[0]["to"] == "po", "the notice names the new head and goes to the PO"
assert notices[0]["item"] == "notice", "the item kind is notice"
assert notices[0]["request_id"] == f"runner:notice:main:{m2}", "the request id is keyed by the new head"
assert m1 in notices[0]["summary"] and m2 in notices[0]["summary"], "the summary names both heads"
assert watch["main_sha"] == m2, "the watch stored the head it synced"
assert len(bells) == 1, "the PO was woken once"
assert note == "Refunds are allowed within 30 days.", "staging holds the merged Blueprint change"
assert calls and calls[0]["argv"][:2] == ["api", "repos/acme/uat37/commits/main"], "the head was read from GitHub"
assert not [p for p in health["problems"] if p["key"] == "sync:main-staging"], "a clean merge leaves no problem"
print("part 1 PASS")
PY

echo
echo "### Part 2 When: one more loop runs with main unchanged"
. "$RUN_DIR/env.sh"
BEFORE=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
sleep 70
AFTER=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
echo "$BEFORE" > "$RUN_DIR/evidence/tc-3702-staging-before.txt"
echo "$AFTER" > "$RUN_DIR/evidence/tc-3702-staging-after.txt"
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-3702-po-inbox-after.jsonl"
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-3702-po-bell-after.txt"
python3 - "$RUN_DIR/evidence" <<'PY'
import json, sys
evidence = sys.argv[1]
items = [json.loads(line) for line in open(f"{evidence}/tc-3702-po-inbox-after.jsonl", encoding="utf-8")]
notices = [item for item in items if item["item"] == "notice"]
bells = [line for line in open(f"{evidence}/tc-3702-po-bell-after.txt", encoding="utf-8").read().splitlines() if line.strip()]
before = open(f"{evidence}/tc-3702-staging-before.txt", encoding="utf-8").read().strip()
after = open(f"{evidence}/tc-3702-staging-after.txt", encoding="utf-8").read().strip()
print("notices:", len(notices), "bells:", len(bells), "staging:", before, "->", after)
assert len(notices) == 1, "no second notice for the same head"
assert len(bells) == 1, "no second wake for the same head"
assert before == after, "no second push for the same head"
print("part 2 PASS")
PY

echo
echo "### Part 3 When: the User merges again"
. "$RUN_DIR/env.sh"
M2=$(cat "$RUN_DIR/evidence/tc-3702-head-2.txt")
echo "Holdout Scenarios are drafted by the PO." > "$RUN_DIR/work-main/holdout-note.md"
git -C "$RUN_DIR/work-main" add holdout-note.md
git -C "$RUN_DIR/work-main" -c user.name=uat -c user.email=uat@example.com \
  commit --quiet -m "the User merged a second Blueprint Change PR"
git -C "$RUN_DIR/work-main" push --quiet origin main
M3=$(git --git-dir "$UAT_ORIGIN" rev-parse main)
echo "$M3" > "$RUN_DIR/evidence/tc-3702-head-3.txt"
python3 - "$UAT_GH_STATE" "$M3" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["main_sha"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
for _ in $(seq 1 36); do
  test "$(grep -c '"item": "notice"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl")" -ge 2 && break
  sleep 5
done
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-3702-po-inbox-3.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/github-watch.json" "$RUN_DIR/evidence/tc-3702-watch-3.json"
git --git-dir "$UAT_ORIGIN" show staging:holdout-note.md > "$RUN_DIR/evidence/tc-3702-staging-note-3.txt" 2>&1
python3 - "$RUN_DIR/evidence" "$M2" "$M3" <<'PY'
import json, sys
evidence, m2, m3 = sys.argv[1], sys.argv[2], sys.argv[3]
items = [json.loads(line) for line in open(f"{evidence}/tc-3702-po-inbox-3.jsonl", encoding="utf-8")]
notices = [item for item in items if item["item"] == "notice"]
watch = json.load(open(f"{evidence}/tc-3702-watch-3.json", encoding="utf-8"))
note = open(f"{evidence}/tc-3702-staging-note-3.txt", encoding="utf-8").read().strip()
print("notices:", [(n["ref"][:7], n["summary"]) for n in notices], "cursor:", watch["main_sha"][:7])
assert len(notices) == 2, "the third head gets its own notice"
assert notices[1]["ref"] == m3 and m2 in notices[1]["summary"] and m3 in notices[1]["summary"]
assert watch["main_sha"] == m3, "the cursor moved to the third head"
assert note == "Holdout Scenarios are drafted by the PO.", "staging holds the second change"
print("part 3 PASS")
PY

echo
echo "### Extra state"
cp "$RUN_DIR/evidence/runner.log" "$RUN_DIR/evidence/tc-3702-runner.log" 2>/dev/null
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-3702-health-final.json" 2>/dev/null
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-3702-po-inbox-final.jsonl" 2>/dev/null
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-3702-po-bell-final.txt" 2>/dev/null
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-3702-sessions-final.json" 2>/dev/null
git --git-dir "$UAT_ORIGIN" rev-parse main staging > "$RUN_DIR/evidence/tc-3702-origin-heads-final.txt"
echo "done"
