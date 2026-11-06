# TC-6.6-03: A `depends_on` change in a merged Plan PR reaches the DM through the health digest

Proves Story 6.6 acceptance criterion 4 (`epics.md:1790-1791`, AD-12, AD-19, FR-26, FR-27): a Plan PR whose
head changes one Story's `depends_on` opens one
`plan:depends-on:<story-id>:<12 hex of the recorded before list, 'none' for empty>` problem in
`registry/health.json` when it merges. The next `health.digest` reports it as `dependency-changed`, with
the Story id as its subject, never a second time as `health-problem`, writes one `health` item to the
Delivery Manager, and then consumes the key: one change is one report. The case reads `health.json`
twice, before the digest and after it, so both states are observed.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds the
Blueprint document and a plan whose one work unit is approved and whose two Stories record the document's
real section hash; the `plan/epic-6` branch adds one `depends_on` entry; the stand-in `gh` holds the PR,
its merge and the Review Lead's verdict. The digest is made due by seeding one digest record 20 awake
minutes old between two runner starts, because the write journal is read once per process. No real GitHub,
keychain, product repo, Claude Code turn or User tmux server is touched.

**Harness gate**: Control YES — the case drives the real runner and the real `celestia request merge`.
Observation YES — it reads `registry/health.json` and the `health.digest` record the runner wrote.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.6-03: one `plan:depends-on` key, one `dependency-changed` problem

**Priority**: Critical
**Design Ref**: `shared/domain/rules/plan_change.py` `changed_dependencies`, `DependencyChange`;
`modules/delivery/usecases/execute_request_usecase.py` `_reconcile_dependencies`;
`shared/domain/rules/health_digest.py` `dependency_changed`, `recorded_problems`, `DEPENDENCY_KEY`;
`modules/clocks/usecases/run_health_digest_usecase.py` `_recorded`;
`02-factory-records/health.digest.md`; AD-12; AD-19; FR-27

**Given** a harness home, an approved `epic-6` plan on `staging`, and a `plan/epic-6` PR that adds one dependency  
```bash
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
```  
**Then** the branch changes only the plan and adds the one dependency (verify: `git --git-dir "$UAT_ORIGIN" diff --name-only staging plan/epic-6` prints `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`, and `git --git-dir "$UAT_ORIGIN" show plan/epic-6:"$PLAN" | grep -c '      - 6-5'` prints `1`)  
**And** both Stories carry one ref whose hash matches the section at `staging`, so the plan meets the schema and no Blueprint drift joins the run (verify: `git --git-dir "$UAT_ORIGIN" show plan/epic-6:"$PLAN" | grep -c "sha256: $(cat "$RUN_DIR/evidence/tc-6603-true-hash.txt")"` prints `2` and `git --git-dir "$UAT_ORIGIN" show staging:"$DOC" | head -1` prints `## Story 6-6`)  
**And** the runner restarted over the journalled verdict (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6603-restart.txt"` prints `1`)  

**When** the Delivery Manager merges the Plan PR  
```bash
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
```  
**Then** the merge answered `ok` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6603-merge.json"` prints `1`)  
**And** `registry/health.json` holds one `plan:depends-on:6-6:<12 hex of the recorded before list>` problem, and an empty before list hashes as `none` (verify: `grep -c '^key-ok True$' "$RUN_DIR/evidence/tc-6603-problem.txt"` prints `1` and `grep -c '^key plan:depends-on:6-6:140bedbf9c3f$' "$RUN_DIR/evidence/tc-6603-problem.txt"` prints `1`)  
**And** the message names both sides in plain words (verify: `grep -c '^message-ok True$' "$RUN_DIR/evidence/tc-6603-problem.txt"` prints `1`)  

**When** one digest becomes due 20 awake minutes after the last one  
```bash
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
```  
**Then** the runner restarted and wrote a second digest (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6603-restart-2.txt"` prints `1` and `grep -c '^digests 2$' "$RUN_DIR/evidence/tc-6603-digest.txt"` prints `1`)  
**And** the digest names the dependency change once, with the Story id as its subject (verify: `grep -c '^problem dependency-changed 6-6$' "$RUN_DIR/evidence/tc-6603-digest.txt"` prints `1`)  
**And** it does not also report the key as `health-problem` (verify: `grep -c '^dup-health-problem False$' "$RUN_DIR/evidence/tc-6603-digest.txt"` prints `1`)  
**And** the Delivery Manager receives one `health` item whose summary names `dependency-changed 6-6` (verify: `grep -c '^health-items 1$' "$RUN_DIR/evidence/tc-6603-digest.txt"` prints `1`, `grep -c '^health-to-ok True$' "$RUN_DIR/evidence/tc-6603-digest.txt"` prints `1`, and `grep -c '^health-summary-ok True$' "$RUN_DIR/evidence/tc-6603-digest.txt"` prints `1`)  
**And** the digest consumed the key it reported (verify: `grep -c '^remaining 0$' "$RUN_DIR/evidence/tc-6603-digest.txt"` prints `1` and `grep -c '^removed-ok True$' "$RUN_DIR/evidence/tc-6603-digest.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6603
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
