# TC-6.3-05: A quick unit's retrospective runs on its spec folder through `-H`

Proves Story 6.3 acceptance criterion 1 for a quick-flow unit (`epics.md` Story 6.3, FR-31, AD-6, AD-20):
the notice for a quick unit names `bmad-retrospective -H <spec folder>`, its key carries the Story and the
ending beside the unit, and a previous unit that `origin/staging` holds no retrospective for leaves that
unit's own path in `ref` with a summary that says so.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. The gate's `merge/`
worktree holds a two-unit plan: a project unit with no retrospective file, then a quick unit whose only
Story sits at `building` in `lab-1`. An idle `delivery-manager` session can ring. No real GitHub, keychain,
product repo, Claude Code turn or User tmux server is touched.

**Harness gate**: Control YES — the case drives the real runner and the real `celestia run set` CLI against
a seeded `gate/merge` plan and a scratch `git` origin on the VM; no desktop click is needed. Observation
YES — it reads the DM's `inbox.jsonl`, the doorbell file, the plan it seeded and `origin`'s `staging` tree,
never the product's own report. Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.3-05: one notice, the spec folder after `-H`, and no previous document

**Priority**: Critical
**Design Ref**: `shared/domain/rules/plan_retro.py` `retro_target`, `retro_document`, `retro_file`,
`retro_request_id`; `modules/delivery/usecases/announce_retro_usecase.py` `_previous`, `_document`, `_tail`;
`shared/domain/apis/git_api.py` `ls_tree`; AD-6; AD-20; FR-31

**Given** a harness home, a project unit with no retrospective, and a quick unit at `building`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6305-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6305-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The unit before this one, with no retrospective of its own.
    approved_by: 0199a6f0-0635-7000-8000-000000000001
  - id: spec-reset
    flow: quick
    path: .ai-aftifacts/specs/spec-reset/SPEC.md
    reason: One small, self-contained requirement.
    approved_by: 0199a6f0-0635-7000-8000-000000000002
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
  - id: spec-reset.1
    unit: spec-reset
    title: The quick unit's only Story
    kind: feature
    depends_on: []
    touches: ["src/reset/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-reset-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
python3 - "$FACTORY" <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
run = factory / "runs/spec-reset.1/state.jsonl"
run.parent.mkdir(parents=True, exist_ok=True)
run.write_text(
    json.dumps({
        "id": "0199a6f0-0635-7000-8000-000000000011",
        "time": "2026-11-07T09:05:00Z", "agent": "delivery-manager",
        "kind": "run.state-changed", "request_id": "seed:6305:spec-reset.1:claimed",
        "story_id": "spec-reset.1", "from": None, "to": "claimed", "lab_id": "lab-1",
        "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "lab_loop": 0, "review_cycle": 0,
    }) + "\n" + json.dumps({
        "id": "0199a6f0-0635-7000-8000-000000000012",
        "time": "2026-11-07T09:06:00Z", "agent": "lab-1-dev",
        "kind": "run.state-changed", "request_id": "seed:6305:spec-reset.1:building",
        "story_id": "spec-reset.1", "from": "claimed", "to": "building", "lab_id": "lab-1",
        "touches": ["src/reset/a.py"], "lab_loop": 0, "review_cycle": 0,
    }) + "\n",
    encoding="utf-8",
)
PY
path="runs/spec-reset.1/state.jsonl"
grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
# The notice reads the previous document from the gate clone's `origin/staging`; no epic-5 retrospective is there.
git -C "$FACTORY_HOME/gate" fetch -q origin
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6305-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6305-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6305-restart.txt" "$RUN_DIR/evidence/tc-6305-dm-session.txt"
```  
**Then** the runner started over the seeded home (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6305-restart.txt"` prints `1`)  
**And** the DM session is registered (verify: `grep -c 'registered delivery-manager' "$RUN_DIR/evidence/tc-6305-dm-session.txt"` prints `1`)  
**And** the DM inbox holds no notice before the park (verify: `test ! -s "$FACTORY/agents/delivery-manager/inbox.jsonl"; echo $?` prints `0`)  

**When** the Delivery Manager parks the quick unit's last Story  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
sh -c '
  . "$HARNESS/env.sh"
  celestia run set <<"JSON"
{"request_id": "delivery-manager:run:spec-reset.1:parked:6305", "story_id": "spec-reset.1", "to": "parked", "reason": "UAT end of quick unit"}
JSON
  sleep 12
' > "$RUN_DIR/evidence/tc-6305-park.json" 2>&1
cat "$RUN_DIR/evidence/tc-6305-park.json"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6305-dm-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" \
  "$RUN_DIR/evidence/tc-6305-dm-bell.txt" 2>/dev/null || true
python3 - "$RUN_DIR/evidence/tc-6305-dm-inbox.jsonl" "$RUN_DIR/evidence/tc-6305-dm-bell.txt" \
  > "$RUN_DIR/evidence/tc-6305-facts.txt" <<'PY'
import json, re, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8").read().splitlines()]
items = [row for row in rows if row.get("kind") == "inbox.item" and row.get("item") == "notice"]
try:
    bell = open(sys.argv[2], encoding="utf-8").read().splitlines()
except OSError:
    bell = []
print("items", len(items))
for item in items:
    print("id", bool(re.fullmatch(r"runner:retro:spec-reset:spec-reset.1:parked", item["request_id"])))
    print("to", item["to"], item["item"])
    print("summary", item["summary"])
    print("ref", item["ref"])
print("wakes", len([line for line in bell if line.startswith("[factory-wake id=")]))
PY
cat "$RUN_DIR/evidence/tc-6305-facts.txt"
```  
**Then** the park answered `ok` (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-6305-park.json"` prints `1`)  
**And** the DM holds exactly one `notice` item (verify: `grep -c '^items 1$' "$RUN_DIR/evidence/tc-6305-facts.txt"` prints `1`)  
**And** the item is keyed by the quick unit, the Story and its ending (verify: `grep -c '^id True$' "$RUN_DIR/evidence/tc-6305-facts.txt"` prints `1`)  
**And** the item is a `notice` addressed to the Delivery Manager (verify: `grep -c '^to delivery-manager notice$' "$RUN_DIR/evidence/tc-6305-facts.txt"` prints `1`)  
**And** the summary names `-H` and the spec folder, and says the previous unit has no retrospective (verify: `grep -c '^summary The last Story of spec-reset is parked; run `bmad-retrospective -H \.ai-aftifacts/specs/spec-reset`, and the previous unit, epic-5, has no retrospective\.$' "$RUN_DIR/evidence/tc-6305-facts.txt"` prints `1`)  
**And** the ref is the previous unit's own path in the Blueprint (verify: `grep -c '^ref .ai-aftifacts/planning-artifacts/epics\.md$' "$RUN_DIR/evidence/tc-6305-facts.txt"` prints `1`)  
**And** the runner rang the DM's doorbell once (verify: `grep -c '^wakes 1$' "$RUN_DIR/evidence/tc-6305-facts.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
