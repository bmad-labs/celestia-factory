#!/bin/bash
# TC-6.6-01-a-sync-names-the-drifted-story-and-asks-for-a-recheck.md, blocks and verify commands in file order, verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-02/tc-6601
mkdir -p "$RUN_DIR/evidence"

# --- line 43: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6601-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6601-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
DOC=".ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SPEC=".ai-aftifacts/implementation-artifacts/spec-6-6-blueprint-drift.md"
SPEC_OTHER=".ai-aftifacts/implementation-artifacts/spec-6-7-unit-open.md"
SCRATCH=/tmp/cfuat-37/scratch-6601
rm -rf "$SCRATCH"
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q main
mkdir -p "$SCRATCH/.ai-aftifacts/planning-artifacts/prds/prd-shop" \
  "$SCRATCH/.ai-aftifacts/implementation-artifacts"
{
  printf '## Story 6-6\n\nA Story records the hash of every section it implements.\n'
  printf '\n## Acceptance\n\nThe drift names every changed section.\n'
} > "$SCRATCH/$DOC"
printf -- "---\ntitle: Blueprint changes flag the Stories they affect\nstatus: 'done'\n---\n" > "$SCRATCH/$SPEC"
printf -- "---\ntitle: The Story that keeps the unit open\nstatus: 'ready-for-dev'\n---\n" \
  > "$SCRATCH/$SPEC_OTHER"
PYTHONPATH="$PROJECT_ROOT/runtime" python3 - "$SCRATCH/$DOC" > "$RUN_DIR/evidence/tc-6601-hashes.txt" <<'PY'
import sys
from celestia.shared.domain.rules.blueprint_section import section_hash
text = open(sys.argv[1], encoding="utf-8").read()
print("acceptance", section_hash(text, "acceptance"))
print("story-6-6", section_hash(text, "story-6-6"))
PY
cat "$RUN_DIR/evidence/tc-6601-hashes.txt"
TRUE_ACCEPTANCE=$(awk '$1 == "acceptance" { print $2 }' "$RUN_DIR/evidence/tc-6601-hashes.txt")
cat > "$SCRATCH/$PLAN" <<YAML
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: One Feature spans the drift check.
    approved_by: 0199a6f0-0660-7000-8000-000000000660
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
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      - doc: $DOC
        anchor: acceptance
        sha256: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  - id: 6-7
    unit: epic-6
    title: The Story that keeps the unit open
    kind: feature
    depends_on: []
    touches:
      - src/drift/**
    blueprint_refs:
      - doc: $DOC
        anchor: acceptance
        sha256: $TRUE_ACCEPTANCE
YAML
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: 6-6 drifts, 6-7 still builds"
git -C "$SCRATCH" push -q origin main
M2=$(git -C "$SCRATCH" rev-parse HEAD)
echo "$M2" > "$RUN_DIR/evidence/tc-6601-main.txt"
python3 - "$UAT_GH_STATE" "$M2" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["main_sha"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("the stand-in answers", sys.argv[2], "for commits/main")
PY
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6601-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6601-dm-session.txt"
test ! -s "$FACTORY_HOME/registry/doorbell/delivery-manager.bell"; echo "bell_empty_exit=$?" \
  > "$RUN_DIR/evidence/tc-6601-bell-before.txt"

echo "block_exit=$?"
# --- line 130: verify 1
echo "VERIFY: grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6601-harness.txt""
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6601-harness.txt"
echo "verify_exit=$?"

# --- line 131: verify 2
echo "VERIFY: git --git-dir "$UAT_ORIGIN" show --stat --oneline "$(cat "$RUN_DIR/evidence/tc-6601-main.txt")" | grep -c 'factory-plan.yaml'"
git --git-dir "$UAT_ORIGIN" show --stat --oneline "$(cat "$RUN_DIR/evidence/tc-6601-main.txt")" | grep -c 'factory-plan.yaml'
echo "verify_exit=$?"

# --- line 132: verify 3
echo "VERIFY: grep -c '^story-6-6 [0-9a-f]\{64\}$' "$RUN_DIR/evidence/tc-6601-hashes.txt""
grep -c '^story-6-6 [0-9a-f]\{64\}$' "$RUN_DIR/evidence/tc-6601-hashes.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^acceptance [0-9a-f]\{64\}$' "$RUN_DIR/evidence/tc-6601-hashes.txt""
grep -c '^acceptance [0-9a-f]\{64\}$' "$RUN_DIR/evidence/tc-6601-hashes.txt"
echo "verify_exit=$?"

# --- line 133: verify 4
echo "VERIFY: grep -c 'registered delivery-manager' "$RUN_DIR/evidence/tc-6601-dm-session.txt""
grep -c 'registered delivery-manager' "$RUN_DIR/evidence/tc-6601-dm-session.txt"
echo "verify_exit=$?"
echo "VERIFY: cat "$RUN_DIR/evidence/tc-6601-bell-before.txt""
cat "$RUN_DIR/evidence/tc-6601-bell-before.txt"
echo "verify_exit=$?"

# --- line 136: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
# The sync rides the next `loop` tick; 180 s is the budget.
for _ in $(seq 1 36); do
  test -f "$FACTORY_HOME/registry/health.json" &&
    grep -q '"blueprint:drift"' "$FACTORY_HOME/registry/health.json" && break
  sleep 5
done
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6601-health.json"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6601-dm-inbox.jsonl"
cp "$FACTORY/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-6601-po-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-6601-dm-bell.txt"
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-6601-facts.txt" <<'PY'
import hashlib, json, sys
evidence = sys.argv[1]
doc = ".ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md"
hashes = dict(line.split() for line in open(f"{evidence}/tc-6601-hashes.txt", encoding="utf-8") if line.strip())
sections = sorted(f"{doc}#{anchor}" for anchor in hashes)
pairs = "\n".join(f"{section}={hashes[section.rsplit('#', 1)[1]]}" for section in sections)
digest = hashlib.sha256(pairs.encode("utf-8")).hexdigest()[:12]
names_digest = hashlib.sha256("\n".join(sections).encode("utf-8")).hexdigest()[:12]
health = json.load(open(f"{evidence}/tc-6601-health.json", encoding="utf-8"))
problem = next((p for p in health["problems"] if p["key"] == "blueprint:drift"), None)
dm = [json.loads(line) for line in open(f"{evidence}/tc-6601-dm-inbox.jsonl", encoding="utf-8")]
items = [row for row in dm if row["kind"] == "inbox.item"
         and row["request_id"].startswith("runner:blueprint-drift:")]
releases = [row for row in dm if row["kind"] == "inbox.item"
            and row["request_id"].startswith("runner:release:")]
po = [json.loads(line) for line in open(f"{evidence}/tc-6601-po-inbox.jsonl", encoding="utf-8")]
notices = [row for row in po if row["kind"] == "inbox.item" and row["item"] == "notice"]
bells = [line for line in open(f"{evidence}/tc-6601-dm-bell.txt", encoding="utf-8").read().splitlines()
         if line.startswith("[factory-wake id=")]
text = f"6-6: {', '.join(sections)} changed in the Blueprint. Ask the PO for a re-check Story."
print("problem-ok", bool(problem) and problem["message"] == f"6-6 {', '.join(sections)}")
print("problem", problem["message"] if problem else "absent")
print("items", len(items))
print("release-items", len(releases))
print("to-ok", bool(items) and items[0]["to"] == "delivery-manager" and items[0]["item"] == "notice")
print("key-ok", bool(items) and items[0]["request_id"] == f"runner:blueprint-drift:6-6:{digest}")
print("key", items[0]["request_id"] if items else "absent")
print("ref-ok", bool(items) and items[0]["ref"] == doc)
print("summary-ok", bool(items) and items[0]["summary"] == text)
print("summary", items[0]["summary"] if items else "absent")
print("po-notices", len(notices))
print("po-id-ok", bool(notices) and notices[0]["request_id"].startswith("runner:notice:main:")
      and notices[0]["request_id"].endswith(f":{names_digest}"))
print("po-id", notices[0]["request_id"] if notices else "absent")
print("po-summary-ok", bool(notices) and notices[0]["summary"].endswith("Blueprint drift affects 6-6."))
print("wakes", len(bells))
PY
cat "$RUN_DIR/evidence/tc-6601-facts.txt"

echo "block_exit=$?"
# --- line 191: verify 5
echo "VERIFY: grep -c '^problem-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^problem-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"

# --- line 192: verify 6
echo "VERIFY: grep -c '^items 1$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^items 1$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^to-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^to-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"

# --- line 193: verify 7
echo "VERIFY: grep -c '^release-items 0$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^release-items 0$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"

# --- line 194: verify 8
echo "VERIFY: grep -c '^key-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^key-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"

# --- line 195: verify 9
echo "VERIFY: grep -c '^ref-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^ref-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^summary-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^summary-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"

# --- line 196: verify 10
echo "VERIFY: grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"

# --- line 197: verify 11
echo "VERIFY: grep -c '^po-notices 1$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^po-notices 1$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^po-id-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^po-id-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^po-summary-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt""
grep -c '^po-summary-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"
echo "verify_exit=$?"

# --- line 200: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6601
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
git -C "$SCRATCH" checkout -q main
python3 - "$SCRATCH/$PLAN" <<'PY'
import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
if not text.endswith("\n"):
    text += "\n"
lines = text.splitlines(keepends=True)
start = next(
    index for index, line in enumerate(lines)
    if line.strip().startswith("- doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md")
)
first, second = lines[start:start + 3], lines[start + 3:start + 6]
assert any("anchor: story-6-6" in line for line in first), "the first ref is not story-6-6"
assert any("anchor: acceptance" in line for line in second), "the second ref is not acceptance"
lines[start:start + 6] = second + first
open(path, "w", encoding="utf-8").write("".join(lines))
PY
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: reorder 6-6 refs, same hashes"
git -C "$SCRATCH" push -q origin main
M3=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$UAT_GH_STATE" "$M3" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["main_sha"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
# The watch syncs the new `main` head on its next `loop` tick, and saves the cursor only after the
# sync returns, so the cursor is the proof the sync ran. 180 s is the budget.
for _ in $(seq 1 36); do
  grep -q "\"main_sha\": \"$M3\"" "$FACTORY/github-watch.json" 2>/dev/null && break
  sleep 5
done
sleep 5
cp "$FACTORY/github-watch.json" "$RUN_DIR/evidence/tc-6601-watch-reorder.json"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6601-dm-inbox-reorder.jsonl"
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-6601-dm-bell-reorder.txt"
python3 - "$RUN_DIR/evidence" "$M3" > "$RUN_DIR/evidence/tc-6601-reorder.txt" <<'PY'
import json, sys
evidence, head = sys.argv[1], sys.argv[2]
dm = [json.loads(line) for line in open(f"{evidence}/tc-6601-dm-inbox-reorder.jsonl", encoding="utf-8")]
items = [row for row in dm if row["kind"] == "inbox.item"
         and row["request_id"].startswith("runner:blueprint-drift:")]
releases = [row for row in dm if row["kind"] == "inbox.item"
            and row["request_id"].startswith("runner:release:")]
bells = [line for line in open(f"{evidence}/tc-6601-dm-bell-reorder.txt", encoding="utf-8").read().splitlines()
         if line.startswith("[factory-wake id=")]
watch = json.load(open(f"{evidence}/tc-6601-watch-reorder.json", encoding="utf-8"))
print("cursor-ok", watch.get("main_sha") == head)
print("cursor", watch.get("main_sha"), "head", head)
print("items", len(items))
print("release-items", len(releases))
print("wakes", len(bells))
PY
cat "$RUN_DIR/evidence/tc-6601-reorder.txt"

echo "block_exit=$?"
# --- line 264: verify 12
echo "VERIFY: grep -c '^cursor-ok True$' "$RUN_DIR/evidence/tc-6601-reorder.txt""
grep -c '^cursor-ok True$' "$RUN_DIR/evidence/tc-6601-reorder.txt"
echo "verify_exit=$?"

# --- line 265: verify 13
echo "VERIFY: grep -c '^items 1$' "$RUN_DIR/evidence/tc-6601-reorder.txt""
grep -c '^items 1$' "$RUN_DIR/evidence/tc-6601-reorder.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6601-reorder.txt""
grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6601-reorder.txt"
echo "verify_exit=$?"

# --- line 266: verify 14
echo "VERIFY: grep -c '^release-items 0$' "$RUN_DIR/evidence/tc-6601-reorder.txt""
grep -c '^release-items 0$' "$RUN_DIR/evidence/tc-6601-reorder.txt"
echo "verify_exit=$?"

# --- line 269: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6601
DOC=".ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md"
git -C "$SCRATCH" checkout -q main
python3 - "$SCRATCH/$DOC" <<'PY'
import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
text = text.replace(
    "A Story records the hash of every section it implements.",
    "A Story records the hash of every section it implements, and re-reads it when it moves.",
)
open(path, "w", encoding="utf-8").write(text)
PY
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "blueprint: the section 6-6 implements moved"
git -C "$SCRATCH" push -q origin main
M4=$(git -C "$SCRATCH" rev-parse HEAD)
python3 - "$UAT_GH_STATE" "$M4" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["main_sha"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
PYTHONPATH="$PROJECT_ROOT/runtime" python3 - "$SCRATCH/$DOC" > "$RUN_DIR/evidence/tc-6601-hashes-new.txt" <<'PY'
import sys
from celestia.shared.domain.rules.blueprint_section import section_hash
text = open(sys.argv[1], encoding="utf-8").read()
print("acceptance", section_hash(text, "acceptance"))
print("story-6-6", section_hash(text, "story-6-6"))
PY
# The watch syncs the new `main` head on its next `loop` tick, and saves the cursor only after the
# sync returns. Poll the cursor, then the second drift item. 240 s is the budget.
for _ in $(seq 1 48); do
  grep -q "\"main_sha\": \"$M4\"" "$FACTORY/github-watch.json" 2>/dev/null && break
  sleep 5
done
for _ in $(seq 1 12); do
  python3 -c 'import json,sys
rows=[json.loads(line) for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
raise SystemExit(0 if len([r for r in rows if r["kind"]=="inbox.item" and r["request_id"].startswith("runner:blueprint-drift:")]) >= 2 else 1)' \
    "$FACTORY/agents/delivery-manager/inbox.jsonl" 2>/dev/null && break
  sleep 5
done
cp "$FACTORY/github-watch.json" "$RUN_DIR/evidence/tc-6601-watch-new.json"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6601-dm-inbox-new.jsonl"
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-6601-dm-bell-new.txt"
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6601-health-new.json"
python3 - "$RUN_DIR/evidence" "$M4" > "$RUN_DIR/evidence/tc-6601-new.txt" <<'PY'
import hashlib, json, sys
evidence, head = sys.argv[1], sys.argv[2]
doc = ".ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md"
first = dict(line.split() for line in open(f"{evidence}/tc-6601-hashes.txt", encoding="utf-8") if line.strip())
new = dict(line.split() for line in open(f"{evidence}/tc-6601-hashes-new.txt", encoding="utf-8") if line.strip())
sections = sorted(f"{doc}#{anchor}" for anchor in new)
pairs = "\n".join(f"{section}={new[section.rsplit('#', 1)[1]]}" for section in sections)
digest = hashlib.sha256(pairs.encode("utf-8")).hexdigest()[:12]
dm = [json.loads(line) for line in open(f"{evidence}/tc-6601-dm-inbox-new.jsonl", encoding="utf-8")]
items = [row for row in dm if row["kind"] == "inbox.item"
         and row["request_id"].startswith("runner:blueprint-drift:")]
releases = [row for row in dm if row["kind"] == "inbox.item"
            and row["request_id"].startswith("runner:release:")]
bells = [line for line in open(f"{evidence}/tc-6601-dm-bell-new.txt", encoding="utf-8").read().splitlines()
         if line.startswith("[factory-wake id=")]
keys = [problem["key"] for problem in json.load(open(f"{evidence}/tc-6601-health-new.json", encoding="utf-8"))["problems"]]
watch = json.load(open(f"{evidence}/tc-6601-watch-new.json", encoding="utf-8"))
print("cursor-ok", watch.get("main_sha") == head)
print("items", len(items))
print("release-items", len(releases))
print("wakes", len(bells))
print("changed", first["story-6-6"] != new["story-6-6"])
print("new-key-ok", bool(items) and items[-1]["request_id"] == f"runner:blueprint-drift:6-6:{digest}")
print("new-key", items[-1]["request_id"] if items else "absent")
print("drift-still-open", "blueprint:drift" in keys)
PY
cat "$RUN_DIR/evidence/tc-6601-new.txt"

echo "block_exit=$?"
# --- line 350: verify 15
echo "VERIFY: grep -c '^cursor-ok True$' "$RUN_DIR/evidence/tc-6601-new.txt""
grep -c '^cursor-ok True$' "$RUN_DIR/evidence/tc-6601-new.txt"
echo "verify_exit=$?"

# --- line 351: verify 16
echo "VERIFY: grep -c '^changed True$' "$RUN_DIR/evidence/tc-6601-new.txt""
grep -c '^changed True$' "$RUN_DIR/evidence/tc-6601-new.txt"
echo "verify_exit=$?"

# --- line 352: verify 17
echo "VERIFY: grep -c '^items 2$' "$RUN_DIR/evidence/tc-6601-new.txt""
grep -c '^items 2$' "$RUN_DIR/evidence/tc-6601-new.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^new-key-ok True$' "$RUN_DIR/evidence/tc-6601-new.txt""
grep -c '^new-key-ok True$' "$RUN_DIR/evidence/tc-6601-new.txt"
echo "verify_exit=$?"

# --- line 353: verify 18
echo "VERIFY: grep -c '^wakes 2$' "$RUN_DIR/evidence/tc-6601-new.txt""
grep -c '^wakes 2$' "$RUN_DIR/evidence/tc-6601-new.txt"
echo "verify_exit=$?"

# --- line 354: verify 19
echo "VERIFY: grep -c '^release-items 0$' "$RUN_DIR/evidence/tc-6601-new.txt""
grep -c '^release-items 0$' "$RUN_DIR/evidence/tc-6601-new.txt"
echo "verify_exit=$?"

# --- line 355: verify 20
echo "VERIFY: grep -c '^drift-still-open True$' "$RUN_DIR/evidence/tc-6601-new.txt""
grep -c '^drift-still-open True$' "$RUN_DIR/evidence/tc-6601-new.txt"
echo "verify_exit=$?"

# --- line 358: case bash block
rm -rf /tmp/cfuat-37/scratch-6601
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"

echo "block_exit=$?"
