# TC-6.6-01: A `main` → `staging` sync names the drifted Story and asks the DM for a re-check

Proves Story 6.6 acceptance criteria 1 and 3 (`epics.md:1783-1791`, AD-19, FR-26): the sync compares every
Story's recorded `blueprint_refs` hash with the section at the merged tip, opens one `blueprint:drift`
problem in `registry/health.json` naming the section, writes one `notice` to the Delivery Manager keyed
`runner:blueprint-drift:<story-id>:<12 hex of the drifted sections and their current hashes>` for the
affected `done` Story, and rings the DM's doorbell once. A repeat sync at the same tip, a reordered
`blueprint_refs` list, and a later `main` move that leaves the same sections drifted all write no second
item; the same section drifting to a new hash writes one. The PO notice names the affected Story, and its
id is digest-suffixed only because drift exists: a clean sync keeps `runner:notice:main:<prev>:<head>`.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the
real `runner_app.py`. The plan, the Story spec and the Blueprint document are pushed to the stand-in
`origin`'s `main`; the watch merges them into `staging` on the next tick. One registered
`delivery-manager` session is idle, so a wake can ring. No real GitHub, keychain, product repo, Claude
Code turn or User tmux server is touched.

**Harness gate**: Control YES — the case drives the real runner and the GitHub watch loop. Observation
YES — it reads `registry/health.json`, the DM inbox log, the PO inbox log and the doorbell file, never the
product's own report.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.6-01: one health problem, one DM item, one wake, then only a new drift adds one

**Priority**: Critical
**Design Ref**: `shared/domain/rules/blueprint_drift.py` `blueprint_drift`, `section_hashes`, `Drift.digest`,
`DRIFT_KEY`; `modules/delivery/usecases/blueprint_drift_report.py` `drift_at`, `reconcile_drift`,
`sections_digest`; `modules/delivery/commands/handlers/sync_staging_handler.py` `_wake_dm`, `_notify`;
`shared/domain/rules/inbox.py` `notice`; `02-factory-records/inbox.item.md` (`notice`);
`skills/factory-delivery-manager/SKILL.md` `## Blueprint drift`; AD-19; FR-26

**Given** a fresh harness home, warm and deployed  
```bash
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
```  
**Then** the runner answered, the deploy finished and the cursor holds `main` (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6601-harness.txt"` prints `1`, `grep -c 'deployed_exit=0' …` prints `1`, `grep -c 'cursor_exit=0' …` prints `1`)  
**And** `main` moved to the commit that holds the plan, the spec and the document (verify: `git --git-dir "$UAT_ORIGIN" show --stat --oneline "$(cat "$RUN_DIR/evidence/tc-6601-main.txt")" | grep -c 'factory-plan.yaml'` prints `1`)  
**And** both sections have a real hash the case recorded (verify: `grep -c '^story-6-6 [0-9a-f]\{64\}$' "$RUN_DIR/evidence/tc-6601-hashes.txt"` prints `1` and `grep -c '^acceptance [0-9a-f]\{64\}$' "$RUN_DIR/evidence/tc-6601-hashes.txt"` prints `1`)  
**And** the Delivery Manager is a registered session and its bell was empty (verify: `grep -c 'registered delivery-manager' "$RUN_DIR/evidence/tc-6601-dm-session.txt"` prints `1` and `cat "$RUN_DIR/evidence/tc-6601-bell-before.txt"` prints `bell_empty_exit=0`)  

**When** the next `loop` tick syncs the new `main` head into `staging`  
```bash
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
```  
**Then** `registry/health.json` holds one `blueprint:drift` problem that names the Story and both sections (verify: `grep -c '^problem-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`)  
**And** the Delivery Manager holds exactly one drift item, a `notice` addressed to it (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1` and `grep -c '^to-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`)  
**And** no release report is due, because Story 6-7 is not `done` (verify: `grep -c '^release-items 0$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`)  
**And** the item is keyed by the Story and the drifted sections with their current hashes (verify: `grep -c '^key-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`; the id ends `:<12 hex over "<doc>#<anchor>=<current hash>">`)  
**And** the item's `ref` is the changed document and its summary names the Story, both sections, the PO and the re-check (verify: `grep -c '^ref-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`, `grep -c '^summary-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`)  
**And** the runner rang the Delivery Manager's bell once, for the one drift item (verify: `grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`)  
**And** the PO notice names the affected Story and carries the drift digest (verify: `grep -c '^po-notices 1$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`, `grep -c '^po-id-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`, and `grep -c '^po-summary-ok True$' "$RUN_DIR/evidence/tc-6601-facts.txt"` prints `1`)  

**When** the same refs arrive in a different order on `main` and the sync runs again  
```bash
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
```  
**Then** the watch synced the reordered head, so the leg ran (verify: `grep -c '^cursor-ok True$' "$RUN_DIR/evidence/tc-6601-reorder.txt"` prints `1`)  
**And** the DM still holds one drift item and its bell one wake, because the digest ignores the refs order (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-6601-reorder.txt"` prints `1` and `grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6601-reorder.txt"` prints `1`)  
**And** still no release report (verify: `grep -c '^release-items 0$' "$RUN_DIR/evidence/tc-6601-reorder.txt"` prints `1`)  

**When** the same section drifts to a new hash on `main`  
```bash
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
```  
**Then** the watch synced the new head, so the leg ran (verify: `grep -c '^cursor-ok True$' "$RUN_DIR/evidence/tc-6601-new.txt"` prints `1`)  
**And** the section's real hash moved, so the digest moves (verify: `grep -c '^changed True$' "$RUN_DIR/evidence/tc-6601-new.txt"` prints `1`)  
**And** a second drift item lands, keyed by the new content digest (verify: `grep -c '^items 2$' "$RUN_DIR/evidence/tc-6601-new.txt"` prints `1` and `grep -c '^new-key-ok True$' "$RUN_DIR/evidence/tc-6601-new.txt"` prints `1`)  
**And** the runner rang the bell once more, so two asks in total (verify: `grep -c '^wakes 2$' "$RUN_DIR/evidence/tc-6601-new.txt"` prints `1`)  
**And** still no release report (verify: `grep -c '^release-items 0$' "$RUN_DIR/evidence/tc-6601-new.txt"` prints `1`)  
**And** `blueprint:drift` is still open, because K1 drift is not consumed the way a dependency key is (verify: `grep -c '^drift-still-open True$' "$RUN_DIR/evidence/tc-6601-new.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6601
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
