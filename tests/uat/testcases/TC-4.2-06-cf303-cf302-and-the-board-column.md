# TC-4.2-06: A Dev Agent is CF303, a merged Story is CF302, and the board column moves

Proves Story 4.2 acceptance criteria 2 and 3 (`epics.md:1259-1263`): `Run.move` refuses a writer that
does not own `claimed` with `CF303` and a move the canon table lacks (`merged` → `claimed`) with `CF302`;
and `celestia board status` sets one Story's Status column on the Progress Board.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The plan and the two Story specs are seeded into the gate's `merge/` worktree; the
`merged` run log and the `board.json` cache are seeded lines, because `celestia run set` and the board
sync are their only writers. The harness's `gh` stand-in holds the board as `$UAT_BOARD_STATE` with
`app_can_write` true, so the App token may write it and no keychain is read; the stand-in records the
`gh` call it received in `$UAT_GH_LOG` and stores a single-select field as the option id it was sent, as a
real board does, so the last assertion reads the flag `gh project item-edit --help` names for a
single-select field. No real GitHub, keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git`, `tmux` and `python3` are on `PATH` (verify: `uv --version`, `git --version`, `tmux -V` and `python3 -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] The board stand-in starts with no item (verify: `python3 -c 'import json,os; print(len(json.load(open(os.environ["UAT_BOARD_STATE"]))["items"]))'` prints `0` after the Given)  

---

### TC-4.2-06: the wrong writer, the impossible move, then one column write

**Priority**: Critical
**Design Ref**: `designs/README.md:163` (the canon table and its named writers) and `:158`;
`shared/domain/entities/run.py` `RUN_STATE_MOVES`, `Run.move`; `01-project-structure/error-codes.md:26-27`
(`CF302`, `CF303`); `architecture/ARCHITECTURE-SPINE.md` AD-11, D15; `02-factory-records/run.state-changed.md`
Errors; `03-ingress-api/rpc/agent.board.status.md`; `publishing/commands/handlers/sync_board_handler.py`
(the `board.json` cache); FR-6, FR-7; `epics.md` Story 4.2

**Given** a fresh harness home whose runner answers, a merged plan of two Stories, a board cache, and both a Dev Agent shell and a DM shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4206-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4206-harness.txt"
. "$HARNESS/env.sh"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
FACTORY="$FACTORY_HOME/gate/state/.factory"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-4
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: Several Stories share one design.
    approved_by: 0199a6f0-0310-7000-8000-000000000310
stories:
  - id: 4-1
    unit: epic-4
    title: Create and close named Labs
    kind: feature
    depends_on: []
    touches: ["src/labs/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
  - id: 4-2
    unit: epic-4
    title: Claim the next ready Story
    kind: feature
    depends_on: ["4-1"]
    touches: ["src/story/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-4-2
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
printf -- '---\ntitle: Create and close named Labs\nstatus: done\n---\n' > "$SPECS/spec-4-1-create-labs.md"
printf -- '---\ntitle: Claim the next ready Story\nstatus: ready-for-dev\n---\n' > "$SPECS/spec-4-2-claim.md"
cat > "$FACTORY/board.json" <<'JSON'
{"owner": "octocat", "project_number": 3, "project_id": "PVT_board3",
 "status_field_id": "PVTF_status",
 "status_options": {"Todo": "PVTSS_todo", "Done": "PVTSS_done"},
 "epic_field_id": "FIELD_EPIC", "order_field_id": "FIELD_ORDER",
 "items": [{"story_id": "4-2", "issue": 60, "item_id": "ITEM_1"}],
 "synced_at": "2026-11-03T09:00:00Z"}
JSON
python3 - <<'PY'
import json, os, pathlib
path = pathlib.Path(os.environ["UAT_BOARD_STATE"])
document = json.loads(path.read_text(encoding="utf-8"))
document["items"] = [{"id": "ITEM_1", "url": "https://github.com/acme/uat37/issues/60", "fields": {}}]
path.write_text(json.dumps(document, indent=2), encoding="utf-8")
print("board items", len(document["items"]))
PY
python3 "$HARNESS/write-session.py" lab-1-dev dev "Amber" > "$RUN_DIR/evidence/tc-4206-dev-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4206-dev-session.txt"
```  
**Then** the runner answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-4206-harness.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-4206-harness.txt"` prints `1`  
**And** the board stand-in holds the one seeded item — verify: `python3 -c 'import json,os; print(len(json.load(open(os.environ["UAT_BOARD_STATE"]))["items"]))'` prints `1`  

**When** the Dev Agent claims, then the DM claims a `merged` Story, then the DM sets the board column  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4206-claim-dev.json" 2>&1
{"request_id": "lab-1-dev:run:4-2:claimed:1", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4206-claim-dev.json"
python3 - "$FACTORY_HOME/registry/sessions.json" <<'PY'
import json, sys
path = sys.argv[1]
document = json.loads(open(path, encoding="utf-8").read())
document["sessions"] = [s for s in document["sessions"] if s["agent_id"] != "lab-1-dev"]
open(path, "w", encoding="utf-8").write(json.dumps(document, indent=2) + "\n")
print("sessions", [s["agent_id"] for s in document["sessions"]])
PY
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4206-dm-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4206-dm-session.txt"
mkdir -p "$FACTORY/runs/4-2"
cat > "$FACTORY/runs/4-2/state.jsonl" <<'JSON'
{"id": "0199a6f0-0402-7000-8000-000000000402", "time": "2026-11-03T09:10:00Z", "agent": "runner", "kind": "run.state-changed", "request_id": "runner:run:4-2:merged", "story_id": "4-2", "from": "merging", "to": "merged", "lab_id": "lab-1", "sha": "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b", "lab_loop": 0, "review_cycle": 0}
JSON
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-4206-claim-merged.json" 2>&1
{"request_id": "delivery-manager:run:4-2:claimed:2", "story_id": "4-2", "to": "claimed", "lab_id": "lab-1"}
JSON
cat "$RUN_DIR/evidence/tc-4206-claim-merged.json"
wc -l < "$FACTORY/runs/4-2/state.jsonl" | tr -d '[:space:]' > "$RUN_DIR/evidence/tc-4206-state-lines.txt"
cat "$RUN_DIR/evidence/tc-4206-state-lines.txt"
celestia board status <<'JSON' > "$RUN_DIR/evidence/tc-4206-board.json" 2>&1
{"request_id": "delivery-manager:board:4-2:done", "story_id": "4-2", "board_status": "Done"}
JSON
cat "$RUN_DIR/evidence/tc-4206-board.json"
cp "$UAT_BOARD_STATE" "$RUN_DIR/evidence/tc-4206-board-state.json"
grep '"item-edit"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-4206-item-edit.jsonl" 2>&1
cat "$RUN_DIR/evidence/tc-4206-item-edit.jsonl"
grep '"request.done"' "$FACTORY/requests.jsonl" > "$RUN_DIR/evidence/tc-4206-requests.jsonl"
cat "$RUN_DIR/evidence/tc-4206-requests.jsonl"
```  
**Then** the Dev Agent's claim is refused with `CF303` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["code"])' "$RUN_DIR/evidence/tc-4206-claim-dev.json"` prints `refused CF303`  
**And** the `merged` → `claimed` move is refused with `CF302` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["code"])' "$RUN_DIR/evidence/tc-4206-claim-merged.json"` prints `refused CF302`  
**And** neither refusal appended a record: the Story's log still holds its one seeded move — verify: `cat "$RUN_DIR/evidence/tc-4206-state-lines.txt"` prints `1`  
**And** `celestia board status` answers `accepted` with the outcome naming the column — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], "|", d["outcome"])' "$RUN_DIR/evidence/tc-4206-board.json"` prints `accepted | Story 4-2 is Done on the board`  
**And** one `request.done` names the board write and its outside key — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["action"], r["outside_key"])' "$RUN_DIR/evidence/tc-4206-requests.jsonl"` prints `board-status board-status:4-2:Done`  
**And** the board holds the Story's item on `PVTF_status` as `PVTSS_done` — verify: `python3 -c 'import json,sys; i=json.load(open(sys.argv[1]))["items"][0]; print(i["id"], i["fields"]["PVTF_status"])' "$RUN_DIR/evidence/tc-4206-board-state.json"` prints `ITEM_1 PVTSS_done`  
**And** the `gh` call names the option id in the flag `gh project item-edit --help` prints for a single-select field — verify: `python3 -c 'import json,sys; a=json.loads(open(sys.argv[1]).readline())["argv"]; print(a[:5], "--single-select-option-id" in a and a[a.index("--single-select-option-id")+1] == "PVTSS_done")' "$RUN_DIR/evidence/tc-4206-item-edit.jsonl"` prints `['project', 'item-edit', '--id', 'ITEM_1', '--project-id'] True`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
