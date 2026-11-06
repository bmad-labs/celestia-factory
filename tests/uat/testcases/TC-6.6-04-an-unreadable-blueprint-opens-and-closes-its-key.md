# TC-6.6-04: An unreadable Blueprint opens `blueprint:drift:unreadable` and a clean sync closes it

Proves Story 6.6 acceptance criterion 1 and the AD-19 read rule (`epics.md:1783-1785`, AD-19, FR-26): when
the plan at the merged tip is present but cannot be read, the sync does not report "no drift". It opens
`blueprint:drift:unreadable` with the fault and leaves any last `blueprint:drift` alone. The next sync that
reads the plan closes that key, and a matching hash leaves `blueprint:drift` absent.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the
real `runner_app.py`. `main` first holds a plan that does not parse; a later commit replaces it with a
valid plan and a document whose section hash matches. The watch merges each head into `staging` on the
next tick. No model turn, `cua-vm`, real GitHub, keychain or product repo is touched.

**Harness gate**: Control YES — the case drives the real runner and the watch loop. Observation YES — it
reads `registry/health.json` and the PO inbox log, never the product's own report.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.6-04: the unreadable key opens, then closes on a clean sync

**Priority**: High
**Design Ref**: `modules/delivery/usecases/blueprint_drift_report.py` `read_drift` and `DRIFT_UNREADABLE`;
`drift_at` (`PLAN_INVALID` on an unreadable plan); `shared/domain/rules/blueprint_drift.py` `DRIFT_KEY`;
`modules/delivery/commands/handlers/sync_staging_handler.py` `execute`;
`01-project-structure/error-codes.md` `CF610`; AD-19; FR-26

**Given** a fresh harness home with a plan on `main` that does not parse  
```bash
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
```  
**Then** the runner answered and the deploy finished (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6604-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6604-harness.txt"` prints `1`)  
**And** `main` holds the plan text that does not parse (verify: `git --git-dir "$UAT_ORIGIN" show main:"$PLAN"` prints `version: [`)  

**When** the next `loop` tick merges that `main` into `staging`  
```bash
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
```  
**Then** `registry/health.json` holds one `blueprint:drift:unreadable` problem naming the fault (verify: `grep -c '^unreadable-ok True$' "$RUN_DIR/evidence/tc-6604-first.txt"` prints `1` and `grep -c '^message-ok True$' "$RUN_DIR/evidence/tc-6604-first.txt"` prints `1`)  
**And** it does not claim there is no drift (verify: `grep -c '^drift-absent True$' "$RUN_DIR/evidence/tc-6604-first.txt"` prints `1`)  
**And** the merge itself succeeded and the PO heard of the new head (verify: `grep -c '^sync-clean True$' "$RUN_DIR/evidence/tc-6604-first.txt"` prints `1` and `grep -c '^po-notices 1$' "$RUN_DIR/evidence/tc-6604-first.txt"` prints `1`)  

**When** the next `main` head holds a valid plan and a document whose section hash matches  
```bash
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
```  
**Then** the clean sync closed the unreadable key (verify: `grep -c '^unreadable-present False$' "$RUN_DIR/evidence/tc-6604-second.txt"` prints `1`)  
**And** the matching hash left `blueprint:drift` absent (verify: `grep -c '^drift-present False$' "$RUN_DIR/evidence/tc-6604-second.txt"` prints `1`)  
**And** the merge wrote no `sync:main-staging` problem (verify: `grep -c '^sync-clean True$' "$RUN_DIR/evidence/tc-6604-second.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6604
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
