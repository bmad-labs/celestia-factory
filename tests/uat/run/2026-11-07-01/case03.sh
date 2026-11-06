#!/bin/bash
# TC-6.6-03-a-dependency-change-reaches-the-digest.md, blocks and verify commands in file order, verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/uat-6607/tc-6603
mkdir -p "$RUN_DIR/evidence"

# --- line 41: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6603-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6603-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-6603
rm -rf "$SCRATCH"
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q staging
mkdir -p "$SCRATCH/.ai-aftifacts/planning-artifacts/prds/prd-shop" \
  "$SCRATCH/.ai-aftifacts/implementation-artifacts"
DOC=".ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md"
printf '## Story 6-6\n\nA Story records the hash of every section it implements.\n' > "$SCRATCH/$DOC"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "blueprint: the section both Stories implement"
git -C "$SCRATCH" push -q origin staging
TRUE_HASH=$(PYTHONPATH="$PROJECT_ROOT/runtime" python3 - "$SCRATCH/$DOC" <<'PY'
import sys
from celestia.shared.domain.rules.blueprint_section import section_hash
print(section_hash(open(sys.argv[1], encoding="utf-8").read(), "story-6-6"))
PY
)
echo "$TRUE_HASH" > "$RUN_DIR/evidence/tc-6603-true-hash.txt"
cat > "$SCRATCH/$PLAN" <<YAML
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0663-7000-8000-000000000663
stories:
  - id: 6-5
    unit: epic-6
    title: The Story 6-6 now needs
    kind: feature
    depends_on: []
    touches:
      - src/drift/**
    blueprint_refs:
      - doc: $DOC
        anchor: story-6-6
        sha256: $TRUE_HASH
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
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: epic-6 approved"
git -C "$SCRATCH" push -q origin staging
git -C "$SCRATCH" checkout -q -b plan/epic-6
python3 - "$SCRATCH/$PLAN" <<'PY'
import sys
path = sys.argv[1]
text = open(path, encoding="utf-8").read()
text = text.replace(
    "  - id: 6-6\n    unit: epic-6\n    title: Blueprint changes flag the Stories they affect\n"
    "    kind: feature\n    depends_on: []\n",
    "  - id: 6-6\n    unit: epic-6\n    title: Blueprint changes flag the Stories they affect\n"
    "    kind: feature\n    depends_on:\n      - 6-5\n",
)
open(path, "w", encoding="utf-8").write(text)
print("depends_on", "6-5" in text)
PY
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "plan: 6-6 now depends on 6-5"
git -C "$SCRATCH" push -q origin plan/epic-6
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
printf '%s' "$PR_SHA" > "$RUN_DIR/evidence/tc-6603-sha.txt"
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0663-7000-8000-000000000010", "time": "2026-11-06T09:00:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6603",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6603",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "plan/epic-6", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Plan: 6-6 depends on 6-5"}
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print("seeded", sha)
PY
grep -qx "reviews/51/$PR_SHA.json" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "reviews/51/$PR_SHA.json" >> "$FACTORY_HOME/registry/write-journal.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6603-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6603-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6603-restart.txt"

echo "block_exit=$?"
# --- line 148: verify 1
echo "VERIFY: git --git-dir "$UAT_ORIGIN" diff --name-only staging plan/epic-6"
git --git-dir "$UAT_ORIGIN" diff --name-only staging plan/epic-6
echo "verify_exit=$?"
echo "VERIFY: git --git-dir "$UAT_ORIGIN" show plan/epic-6:"$PLAN" | grep -c '      - 6-5'"
git --git-dir "$UAT_ORIGIN" show plan/epic-6:"$PLAN" | grep -c '      - 6-5'
echo "verify_exit=$?"

# --- line 149: verify 2
echo "VERIFY: git --git-dir "$UAT_ORIGIN" show plan/epic-6:"$PLAN" | grep -c "sha256: $(cat "$RUN_DIR/evidence/tc-6603-true-hash.txt")""
git --git-dir "$UAT_ORIGIN" show plan/epic-6:"$PLAN" | grep -c "sha256: $(cat "$RUN_DIR/evidence/tc-6603-true-hash.txt")"
echo "verify_exit=$?"
echo "VERIFY: git --git-dir "$UAT_ORIGIN" show staging:"$DOC" | head -1"
git --git-dir "$UAT_ORIGIN" show staging:"$DOC" | head -1
echo "verify_exit=$?"

# --- line 150: verify 3
echo "VERIFY: grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6603-restart.txt""
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6603-restart.txt"
echo "verify_exit=$?"

# --- line 153: case bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
PR_SHA=$(cat "$RUN_DIR/evidence/tc-6603-sha.txt")
celestia request <<JSON > "$RUN_DIR/evidence/tc-6603-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "epic-6"}
JSON
for _ in $(seq 1 20); do
  test -f "$FACTORY_HOME/registry/health.json" &&
    grep -q '"plan:depends-on:6-6:' "$FACTORY_HOME/registry/health.json" && break
  sleep 3
done
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6603-health.json"
python3 - "$RUN_DIR/evidence/tc-6603-health.json" > "$RUN_DIR/evidence/tc-6603-problem.txt" <<'PY'
import hashlib, json, sys
health = json.load(open(sys.argv[1], encoding="utf-8"))
before_digest = hashlib.sha256(b"none").hexdigest()[:12]
key = f"plan:depends-on:6-6:{before_digest}"
problem = next((p for p in health["problems"] if p["key"] == key), None)
print("key-ok", problem is not None)
print("key", problem["key"] if problem else "absent")
print("message-ok", bool(problem) and problem["message"] == "Story 6-6 depends_on changed from none to 6-5")
print("message", problem["message"] if problem else "absent")
PY
cat "$RUN_DIR/evidence/tc-6603-merge.json" "$RUN_DIR/evidence/tc-6603-problem.txt"

echo "block_exit=$?"
# --- line 179: verify 4
echo "VERIFY: grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6603-merge.json""
grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6603-merge.json"
echo "verify_exit=$?"

# --- line 180: verify 5
echo "VERIFY: grep -c '^key-ok True$' "$RUN_DIR/evidence/tc-6603-problem.txt""
grep -c '^key-ok True$' "$RUN_DIR/evidence/tc-6603-problem.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^key plan:depends-on:6-6:140bedbf9c3f$' "$RUN_DIR/evidence/tc-6603-problem.txt""
grep -c '^key plan:depends-on:6-6:140bedbf9c3f$' "$RUN_DIR/evidence/tc-6603-problem.txt"
echo "verify_exit=$?"

# --- line 181: verify 6
echo "VERIFY: grep -c '^message-ok True$' "$RUN_DIR/evidence/tc-6603-problem.txt""
grep -c '^message-ok True$' "$RUN_DIR/evidence/tc-6603-problem.txt"
echo "verify_exit=$?"

# --- line 184: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
STATE="$FACTORY_HOME/gate/state/.factory"
pkill -f "runner_app.py --home /tmp/cfuat-37" || true
for _ in $(seq 1 20); do pgrep -f "runner_app.py --home /tmp/cfuat-37" >/dev/null || break; sleep 1; done
python3 - "$STATE" > "$RUN_DIR/evidence/tc-6603-seed.txt" <<'PY'
import json, sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
state = Path(sys.argv[1])
now = datetime.now(UTC)
stamp = (now - timedelta(minutes=20)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
row = {"id": "0199a6f0-0663-7000-8000-000000000020", "time": stamp, "agent": "runner",
       "kind": "health.digest", "request_id": "runner:health:seed-6603", "ok": True, "problems": []}
path = state / "health.jsonl"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(row) + "\n", encoding="utf-8")
print("seeded one digest at", stamp)
PY
grep -qx "health.jsonl" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "health.jsonl" >> "$FACTORY_HOME/registry/write-journal.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6603-restart-2.txt" 2>&1
# The digest rides the next `loop` tick; 200 s is the budget.
for _ in $(seq 1 40); do
  python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; raise SystemExit(0 if len(rows) >= 2 else 1)' \
    "$STATE/health.jsonl" 2>/dev/null && break
  sleep 5
done
cp "$STATE/health.jsonl" "$RUN_DIR/evidence/tc-6603-digests.jsonl"
# The digest consumes the key it reported: the `loop` removes it right after the record lands, so the
# case polls for the removal and copies the snapshot that proves it.
for _ in $(seq 1 20); do
  python3 -c 'import json,sys; problems=json.load(open(sys.argv[1]))["problems"]; raise SystemExit(0 if not any(p["key"].startswith("plan:depends-on:6-6:") for p in problems) else 1)' \
    "$FACTORY_HOME/registry/health.json" 2>/dev/null && break
  sleep 3
done
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6603-health-after.json"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6603-dm-inbox.jsonl"
python3 - "$RUN_DIR/evidence/tc-6603-digests.jsonl" "$RUN_DIR/evidence/tc-6603-dm-inbox.jsonl" \
  "$RUN_DIR/evidence/tc-6603-health-after.json" > "$RUN_DIR/evidence/tc-6603-digest.txt" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
latest = rows[-1]
pairs = [(problem["check"], problem["subject"]) for problem in latest["problems"]]
print("digests", len(rows))
print("ok", latest["ok"])
for check, subject in pairs:
    print("problem", check, subject)
print("dup-health-problem", any(
    check == "health-problem" and subject.startswith("plan:depends-on:") for check, subject in pairs))
dm = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8") if line.strip()]
health_items = [row for row in dm if row["kind"] == "inbox.item" and row["item"] == "health"]
print("health-items", len(health_items))
print("health-to-ok", bool(health_items) and health_items[0]["to"] == "delivery-manager")
print("health-summary-ok", bool(health_items)
      and health_items[0]["summary"] == "Health digest found dependency-changed 6-6")
print("health-summary", health_items[0]["summary"] if health_items else "none")
remaining = [problem["key"] for problem in json.load(open(sys.argv[3], encoding="utf-8"))["problems"]
             if problem["key"].startswith("plan:depends-on:")]
print("remaining", len(remaining))
print("removed-ok", not remaining)
PY
cat "$RUN_DIR/evidence/tc-6603-restart-2.txt" "$RUN_DIR/evidence/tc-6603-digest.txt"

echo "block_exit=$?"
# --- line 250: verify 7
echo "VERIFY: grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6603-restart-2.txt""
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6603-restart-2.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^digests 2$' "$RUN_DIR/evidence/tc-6603-digest.txt""
grep -c '^digests 2$' "$RUN_DIR/evidence/tc-6603-digest.txt"
echo "verify_exit=$?"

# --- line 251: verify 8
echo "VERIFY: grep -c '^problem dependency-changed 6-6$' "$RUN_DIR/evidence/tc-6603-digest.txt""
grep -c '^problem dependency-changed 6-6$' "$RUN_DIR/evidence/tc-6603-digest.txt"
echo "verify_exit=$?"

# --- line 252: verify 9
echo "VERIFY: grep -c '^dup-health-problem False$' "$RUN_DIR/evidence/tc-6603-digest.txt""
grep -c '^dup-health-problem False$' "$RUN_DIR/evidence/tc-6603-digest.txt"
echo "verify_exit=$?"

# --- line 253: verify 10
echo "VERIFY: grep -c '^health-items 1$' "$RUN_DIR/evidence/tc-6603-digest.txt""
grep -c '^health-items 1$' "$RUN_DIR/evidence/tc-6603-digest.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^health-to-ok True$' "$RUN_DIR/evidence/tc-6603-digest.txt""
grep -c '^health-to-ok True$' "$RUN_DIR/evidence/tc-6603-digest.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^health-summary-ok True$' "$RUN_DIR/evidence/tc-6603-digest.txt""
grep -c '^health-summary-ok True$' "$RUN_DIR/evidence/tc-6603-digest.txt"
echo "verify_exit=$?"

# --- line 254: verify 11
echo "VERIFY: grep -c '^remaining 0$' "$RUN_DIR/evidence/tc-6603-digest.txt""
grep -c '^remaining 0$' "$RUN_DIR/evidence/tc-6603-digest.txt"
echo "verify_exit=$?"
echo "VERIFY: grep -c '^removed-ok True$' "$RUN_DIR/evidence/tc-6603-digest.txt""
grep -c '^removed-ok True$' "$RUN_DIR/evidence/tc-6603-digest.txt"
echo "verify_exit=$?"

# --- line 257: case bash block
rm -rf /tmp/cfuat-37/scratch-6603
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"

echo "block_exit=$?"
