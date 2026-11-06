#!/bin/bash
# TC-6.6-04-an-unreadable-blueprint-opens-and-closes-its-key.md, blocks and verify commands in file order, verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-6607/tc-6604
mkdir -p "$RUN_DIR/evidence"

# --- line 36: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6604-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6604-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-6604
rm -rf "$SCRATCH"
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q main
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf 'version: [\n' > "$SCRATCH/$PLAN"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: a draft that does not parse"
git -C "$SCRATCH" push -q origin main
M2=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$UAT_GH_STATE" "$M2" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["main_sha"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("the stand-in answers", sys.argv[2], "for commits/main")
PY

echo "block_exit=$?"
# --- line 63: verify 1
echo "VERIFY: grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6604-harness.txt""
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6604-harness.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6604-harness.txt""
grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6604-harness.txt"
echo "verify_exit=$?"

# --- line 64: verify 2
echo "VERIFY: git --git-dir "$UAT_ORIGIN" show main:"$PLAN""
git --git-dir "$UAT_ORIGIN" show main:"$PLAN"
echo "verify_exit=$?"

# --- line 67: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
# The sync rides the next `loop` tick; 180 s is the budget.
for _ in $(seq 1 36); do
  test -f "$FACTORY_HOME/registry/health.json" &&
    grep -q '"blueprint:drift:unreadable"' "$FACTORY_HOME/registry/health.json" && break
  sleep 5
done
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6604-health-first.json"
cp "$FACTORY/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-6604-po-inbox-first.jsonl"
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-6604-first.txt" <<'PY'
import json, sys
evidence = sys.argv[1]
health = json.load(open(f"{evidence}/tc-6604-health-first.json", encoding="utf-8"))
keys = [problem["key"] for problem in health["problems"]]
problem = next((p for p in health["problems"] if p["key"] == "blueprint:drift:unreadable"), None)
po = [json.loads(line) for line in open(f"{evidence}/tc-6604-po-inbox-first.jsonl", encoding="utf-8")]
notices = [row for row in po if row["kind"] == "inbox.item" and row["item"] == "notice"]
print("unreadable-ok", problem is not None)
print("message-ok", bool(problem) and problem["message"].startswith("the Blueprint drift did not read:"))
print("message", problem["message"] if problem else "absent")
print("drift-absent", "blueprint:drift" not in keys)
print("sync-clean", "sync:main-staging" not in keys)
print("po-notices", len(notices))
PY
cat "$RUN_DIR/evidence/tc-6604-first.txt"

echo "block_exit=$?"
# --- line 97: verify 3
echo "VERIFY: grep -c '^unreadable-ok True$' "$RUN_DIR/evidence/tc-6604-first.txt""
grep -c '^unreadable-ok True$' "$RUN_DIR/evidence/tc-6604-first.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^message-ok True$' "$RUN_DIR/evidence/tc-6604-first.txt""
grep -c '^message-ok True$' "$RUN_DIR/evidence/tc-6604-first.txt"
echo "verify_exit=$?"

# --- line 98: verify 4
echo "VERIFY: grep -c '^drift-absent True$' "$RUN_DIR/evidence/tc-6604-first.txt""
grep -c '^drift-absent True$' "$RUN_DIR/evidence/tc-6604-first.txt"
echo "verify_exit=$?"

# --- line 99: verify 5
echo "VERIFY: grep -c '^sync-clean True$' "$RUN_DIR/evidence/tc-6604-first.txt""
grep -c '^sync-clean True$' "$RUN_DIR/evidence/tc-6604-first.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^po-notices 1$' "$RUN_DIR/evidence/tc-6604-first.txt""
grep -c '^po-notices 1$' "$RUN_DIR/evidence/tc-6604-first.txt"
echo "verify_exit=$?"

# --- line 102: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
DOC=".ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-6604
git -C "$SCRATCH" fetch -q origin
git -C "$SCRATCH" checkout -q main
git -C "$SCRATCH" reset --hard --quiet origin/main
mkdir -p "$SCRATCH/.ai-aftifacts/planning-artifacts/prds/prd-shop"
printf '## Story 6-6\n\nA Story records the hash of every section it implements.\n' > "$SCRATCH/$DOC"
TRUE_HASH=$(PYTHONPATH="$PROJECT_ROOT/runtime" python3 - "$SCRATCH/$DOC" <<'PY'
import sys
from celestia.shared.domain.rules.blueprint_section import section_hash
print(section_hash(open(sys.argv[1], encoding="utf-8").read(), "story-6-6"))
PY
)
cat > "$SCRATCH/$PLAN" <<YAML
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: One Feature spans the drift check.
stories:
  - id: 6-6
    unit: epic-6
    title: Blueprint changes flag the Stories they affect
    kind: feature
    depends_on: []
    touches:
      - src/drift/**
    blueprint_refs:
      - doc: $DOC
        anchor: story-6-6
        sha256: $TRUE_HASH
YAML
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: a valid plan that matches the Blueprint"
git -C "$SCRATCH" push -q origin main
M3=$(git -C "$SCRATCH" rev-parse HEAD)
echo "$TRUE_HASH" > "$RUN_DIR/evidence/tc-6604-hash.txt"
python3 - "$UAT_GH_STATE" "$M3" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["main_sha"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
# The clean sync rides the next `loop` tick; 180 s is the budget.
for _ in $(seq 1 36); do
  test -f "$FACTORY_HOME/registry/health.json" &&
    ! grep -q '"blueprint:drift:unreadable"' "$FACTORY_HOME/registry/health.json" && break
  sleep 5
done
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6604-health-second.json"
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-6604-second.txt" <<'PY'
import json, sys
evidence = sys.argv[1]
health = json.load(open(f"{evidence}/tc-6604-health-second.json", encoding="utf-8"))
keys = [problem["key"] for problem in health["problems"]]
print("unreadable-present", "blueprint:drift:unreadable" in keys)
print("drift-present", "blueprint:drift" in keys)
print("sync-clean", "sync:main-staging" not in keys)
print("keys", keys)
PY
cat "$RUN_DIR/evidence/tc-6604-second.txt"

echo "block_exit=$?"
# --- line 171: verify 6
echo "VERIFY: grep -c '^unreadable-present False$' "$RUN_DIR/evidence/tc-6604-second.txt""
grep -c '^unreadable-present False$' "$RUN_DIR/evidence/tc-6604-second.txt"
echo "verify_exit=$?"

# --- line 172: verify 7
echo "VERIFY: grep -c '^drift-present False$' "$RUN_DIR/evidence/tc-6604-second.txt""
grep -c '^drift-present False$' "$RUN_DIR/evidence/tc-6604-second.txt"
echo "verify_exit=$?"

# --- line 173: verify 8
echo "VERIFY: grep -c '^sync-clean True$' "$RUN_DIR/evidence/tc-6604-second.txt""
grep -c '^sync-clean True$' "$RUN_DIR/evidence/tc-6604-second.txt"
echo "verify_exit=$?"

# --- line 176: case bash block
rm -rf /tmp/cfuat-37/scratch-6604
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"

echo "block_exit=$?"
