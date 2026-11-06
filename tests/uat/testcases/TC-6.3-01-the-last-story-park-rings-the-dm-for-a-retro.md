# TC-6.3-01: The last Story of a unit parked writes one retrospective notice

Proves Story 6.3 acceptance criterion 1 (`epics.md` Story 6.3, FR-31, AD-20): when the last Story of a work
unit is parked, the runner writes one `notice` `inbox.item` in the Delivery Manager's inbox and rings its
doorbell, so the DM runs `bmad-retrospective`. The summary names the unit, the ending and the `-H` target,
the item key carries the Story and the ending beside the unit, and the `ref` is the newest file of the
previous unit's retrospective that `origin/staging` holds, from `factory-plan.yaml` order. A Story with
another Story of its unit after it writes nothing.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The gate's `merge/`
worktree holds a two-unit plan whose second unit has two Stories; both Stories sit at `building` in `lab-1`
from a journalled seed, and an idle `delivery-manager` session can ring. No real GitHub, keychain, product
repo, Claude Code turn or User tmux server is touched.

**Harness gate**: Control YES — the case drives the real runner, the real `celestia run set` CLI and a
scratch `git` origin on the VM; no desktop click is needed. Observation YES — it reads the DM's
`inbox.jsonl`, the doorbell file, the plan it seeded and `origin`'s `staging` tree, never the product's own
report. Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.3-01: one notice for the unit that ends, none for the mid-unit Story

**Priority**: Critical
**Design Ref**: `shared/domain/rules/plan_retro.py` `retro_target`, `retro_document`, `retro_file`,
`retro_request_id`; `modules/delivery/usecases/announce_retro_usecase.py` `_previous`, `_document`, `_tail`;
`shared/domain/apis/git_api.py` `ls_tree`; `modules/story/usecases/set_run_state_usecase.py` `_retro`;
`shared/domain/rules/inbox.py` `notice`; D10; AD-20; FR-31

**Given** a harness home, a two-unit plan, and both Stories of the second unit at `building`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6301-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6301-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
SCRATCH=/tmp/cfuat-37/scratch-6301
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q staging
git -C "$SCRATCH" config user.name UAT
git -C "$SCRATCH" config user.email uat@example.com
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf -- '---\ntitle: Epic 5 retrospective\n---\n\n## Lessons\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-5-retro-2026-11-06.md"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "docs: the epic 5 retrospective"
git -C "$SCRATCH" push -q origin staging
# The notice reads the previous document from the gate clone's `origin/staging`, so the ref must be current.
git -C "$FACTORY_HOME/gate" fetch -q origin
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The unit before this one.
    approved_by: 0199a6f0-0630-7000-8000-000000000001
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The unit that ends here.
    approved_by: 0199a6f0-0630-7000-8000-000000000002
stories:
  - id: 5-1
    unit: epic-5
    title: The previous unit's only Story
    kind: feature
    depends_on: []
    touches: ["src/previous/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 6-1
    unit: epic-6
    title: The mid-unit Story
    kind: feature
    depends_on: []
    touches: ["src/mid/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 6-2
    unit: epic-6
    title: The last Story of the unit
    kind: feature
    depends_on: ["6-1"]
    touches: ["src/last/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
for spec in spec-5-1 spec-6-1 spec-6-2; do
  printf -- "---\ntitle: A Story\nstatus: 'ready-for-dev'\n---\n\n## Tasks\n" > "$SPECS/$spec.md"
done
python3 - "$FACTORY" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
for story_id, path in (("6-1", "src/mid/a.py"), ("6-2", "src/last/a.py")):
    run = factory / f"runs/{story_id}/state.jsonl"
    run.parent.mkdir(parents=True, exist_ok=True)
    run.write_text(
        json.dumps({
            "id": f"0199a6f0-0630-7000-8000-00000000001{story_id[-1]}",
            "time": "2026-11-07T09:00:00Z", "agent": "delivery-manager",
            "kind": "run.state-changed", "request_id": f"seed:6301:{story_id}:claimed",
            "story_id": story_id, "from": None, "to": "claimed", "lab_id": "lab-1",
            "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
            "lab_loop": 0, "review_cycle": 0,
        }) + "\n" + json.dumps({
            "id": f"0199a6f0-0630-7000-8000-00000000002{story_id[-1]}",
            "time": "2026-11-07T09:01:00Z", "agent": "lab-1-dev",
            "kind": "run.state-changed", "request_id": f"seed:6301:{story_id}:building",
            "story_id": story_id, "from": "claimed", "to": "building", "lab_id": "lab-1",
            "touches": [path], "lab_loop": 0, "review_cycle": 0,
        }) + "\n",
        encoding="utf-8",
    )
PY
for story in 6-1 6-2; do
  path="runs/$story/state.jsonl"
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6301-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6301-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6301-restart.txt" "$RUN_DIR/evidence/tc-6301-dm-session.txt"
```  
**Then** the runner started over the seeded home (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6301-restart.txt"` prints `1`)  
**And** the DM session is registered (verify: `grep -c 'registered delivery-manager' "$RUN_DIR/evidence/tc-6301-dm-session.txt"` prints `1`)  
**And** the DM inbox holds no notice before the park (verify: `test ! -s "$FACTORY/agents/delivery-manager/inbox.jsonl"; echo $?` prints `0`)  

**When** the Delivery Manager parks the unit's mid-unit Story  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:run:6-1:parked:6301", "story_id": "6-1", "to": "parked", "reason": "UAT mid-unit"}
JSON
  sleep 10
' > "$RUN_DIR/evidence/tc-6301-park-mid.json" 2>&1
cat "$RUN_DIR/evidence/tc-6301-park-mid.json"
python3 - "$FACTORY" > "$RUN_DIR/evidence/tc-6301-mid-facts.txt" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
inbox = factory / "agents/delivery-manager/inbox.jsonl"
rows = [json.loads(line) for line in inbox.read_text(encoding="utf-8").splitlines()] if inbox.exists() else []
print("items", len([row for row in rows if row.get("kind") == "inbox.item"]))
PY
cat "$RUN_DIR/evidence/tc-6301-mid-facts.txt"
```  
**Then** the park answered `ok` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6301-park-mid.json"` prints `1`)  
**And** the mid-unit Story wrote no DM item (verify: `grep -c '^items 0$' "$RUN_DIR/evidence/tc-6301-mid-facts.txt"` prints `1`)  

**When** the Delivery Manager parks the unit's last Story  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:run:6-2:parked:6301", "story_id": "6-2", "to": "parked", "reason": "UAT end of unit"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-6301-park-last.json" 2>&1
cat "$RUN_DIR/evidence/tc-6301-park-last.json"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6301-dm-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" \
  "$RUN_DIR/evidence/tc-6301-dm-bell.txt" 2>/dev/null || true
python3 - "$RUN_DIR/evidence/tc-6301-dm-inbox.jsonl" "$RUN_DIR/evidence/tc-6301-dm-bell.txt" \
  > "$RUN_DIR/evidence/tc-6301-facts.txt" <<'PY'
import json, re, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8").read().splitlines()]
items = [row for row in rows if row.get("kind") == "inbox.item" and row.get("item") == "notice"]
try:
    bell = open(sys.argv[2], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
print("items", len(items))
for item in items:
    print("id", bool(re.fullmatch(r"runner:retro:epic-6:6-2:parked", item["request_id"])))
    print("to", item["to"], item["item"])
    print("summary", item["summary"])
    print("ref", item["ref"])
print("wakes", len([line for line in bell if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6301-facts.txt"
```  
**Then** the park answered `ok` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6301-park-last.json"` prints `1`)  
**And** the DM holds exactly one `notice` item (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-6301-facts.txt"` prints `1`)  
**And** the item is keyed by the unit, the Story and its ending (verify: `grep -c '^id True$' "$RUN_DIR/evidence/tc-6301-facts.txt"` prints `1`)  
**And** the item is a `notice` addressed to the Delivery Manager (verify: `grep -c '^to delivery-manager notice$' "$RUN_DIR/evidence/tc-6301-facts.txt"` prints `1`)  
**And** the summary names the unit, `parked` and the `-H 6` target (verify: `grep -c '^summary The last Story of epic-6 is parked; run `bmad-retrospective -H 6` and pass the previous retrospective\.$' "$RUN_DIR/evidence/tc-6301-facts.txt"` prints `1`)  
**And** the ref is the newest concrete file of the previous unit's retrospective on `staging` (verify: `grep -c '^ref .ai-aftifacts/implementation-artifacts/epic-5-retro-2026-11-06\.md$' "$RUN_DIR/evidence/tc-6301-facts.txt"` prints `1`)  
**And** the runner rang the DM's doorbell once (verify: `grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6301-facts.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6301
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
