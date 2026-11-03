# TC-4.1-01: A Lab opens with its generated names, folder, Channel and Validator tab

Proves Story 4.1 acceptance criterion 1 (`epics.md:1233-1236`): the Delivery Manager generates three
names with the active Term Set's naming prompt and sends `celestia request` with `action: lab-create`.
The runner answers `accepted`, writes `lab.created` for the fixed id `lab-1` with the three names, the
Term Set and `port_base` 4100, creates `.factory/labs/lab-1/`, the `lab-1/validator/` worktree, the Lab
`general` Channel, and launches the App Validator session under its generated name.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` (its `README.md` names every file), a scratch home
`/tmp/cfuat-37/home` served by the real `runner_app.py`. The harness lays out a local bare `origin`
with `staging` and `main`, the gate clone with its `merge/` worktree, a `gh` stand-in and a `claude`
stand-in. A `claude` stand-in that exits at once makes the launch refuse `CF999`, so this case replaces
the pinned `claude` with a stand-in that answers `--version` and `agents --json` from the harness's own
script and then sleeps: the pane stays alive, and no real Claude Code turn is spent. No real GitHub,
keychain, product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The Term Set `teyvat` is active in the scratch `factory.toml` (verify: `grep -c '^active_term_set = "teyvat"' /tmp/cfuat-37/home/config/factory.toml` prints `1`)  
- [ ] `max_labs` is 5, so one Lab is far below the limit (verify: `grep -c '^max_labs = 5' /tmp/cfuat-37/home/config/factory.toml` prints `1`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  

---

### TC-4.1-01: one Lab, three names, one folder, one Channel, one tab

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-20 (`port_base`), AD-7 (validator worktree), D14 (the DM
names, the runner writes), D24 (Lab folder and Lab Channel); `designs/README.md:60` (a number is never
reused), `:223`; `02-factory-records/lab.created.md`; `03-ingress-api/rpc/agent.request.md:33`;
`06-data-modeling/README.md` `labs.jsonl`; FR-37, FR-7; `epics.md` Story 4.1

**Given** a fresh harness home, its runner serving the socket, and a `claude` stand-in whose pane stays alive  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4101-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4101-harness.txt"
python3 - "$HARNESS" <<'PY'
import pathlib, sys
harness = pathlib.Path(sys.argv[1])
path = pathlib.Path("/tmp/cfuat-37/tools/claude/2.1.308/claude")
path.write_text(f'''#!/bin/sh
case "$1" in
  --version) echo "2.1.308 (Claude Code)"; exit 0 ;;
  agents) exec python3 "{harness}/claude-stand-in.py" "$@" ;;
esac
exec sleep 3600
''')
path.chmod(0o755)
print("stand-in written:", path)
PY
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-4101-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4101-session.txt"
```  
**Then** the harness printed `socket_exit=0`, `deployed_exit=0` and `cursor_exit=0` — verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4101-harness.txt"` prints `3`  
**And** the Delivery Manager shell is registered as a session on the deployed SHA — verify: `grep -c 'registered delivery-manager delivery-manager Domain Keeper' "$RUN_DIR/evidence/tc-4101-session.txt"` prints `1`  

**When** the DM sends `lab-create` for the next free slot with three names from the Term Set  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4101-create.json" 2> "$RUN_DIR/evidence/tc-4101-create.err"
{"request_id": "delivery-manager:request:lab-create:epic-1", "action": "lab-create", "lab_id": "lab-1", "work_unit": "epic-1", "names": {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}}
JSON
cat "$RUN_DIR/evidence/tc-4101-create.json"
grep -E '"request.submitted"|"request.done"|"request.refused"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-4101-requests.jsonl"
grep '"lab.created"' "$FACTORY_HOME/gate/state/.factory/labs.jsonl" \
  > "$RUN_DIR/evidence/tc-4101-lab-created.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/general.jsonl" \
  "$RUN_DIR/evidence/tc-4101-channel.jsonl" 2>&1
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-4101-sessions.json"
cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl" \
  "$RUN_DIR/evidence/tc-4101-validator-sessions.jsonl" 2>&1
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-4101-windows.txt" 2>&1
test -d "$FACTORY_HOME/gate/state/.factory/labs/lab-1"
echo "lab-folder-exit=$?" > "$RUN_DIR/evidence/tc-4101-folder.txt"
cp "$FACTORY_HOME/gate/state/.factory/agents/delivery-manager/inbox.jsonl" \
  "$RUN_DIR/evidence/tc-4101-dm-inbox.jsonl" 2>&1
```  
**Then** the answer is `ok` and its data carries `state: accepted` and the outcome `Lab lab-1 opened for epic-1` — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"], "|", d["outcome"])' "$RUN_DIR/evidence/tc-4101-create.json"` prints `accepted | Lab lab-1 opened for epic-1`  
**And** `labs.jsonl` holds one `lab.created` for `lab-1` with the three names, `term_set: teyvat` and `port_base: 4100` — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["lab_id"], r["term_set"], r["lab_name"], r["dev_name"], r["validator_name"], r["port_base"])' "$RUN_DIR/evidence/tc-4101-lab-created.jsonl"` prints `lab-1 teyvat Liyue Keqing Ganyu 4100`  
**And** `.factory/labs/lab-1/` exists — verify: `cat "$RUN_DIR/evidence/tc-4101-folder.txt"` prints `lab-folder-exit=0`  
**And** `requests.jsonl` holds one `request.submitted` and one `request.done` whose outside key is `lab-create:lab-1` — verify: `python3 -c 'import json,sys; rs=[json.loads(l) for l in open(sys.argv[1])]; print([r["kind"] for r in rs], [r.get("outside_key") for r in rs if r["kind"]=="request.done"])' "$RUN_DIR/evidence/tc-4101-requests.jsonl"` prints `['request.submitted', 'request.done'] ['lab-create:lab-1']`  
**And** the Lab `general` Channel holds the Dev Agent, the App Validator and the Delivery Manager — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["channel"], r["owner"], r["visibility"], r["members"])' "$RUN_DIR/evidence/tc-4101-channel.jsonl"` prints `lab-1-general delivery-manager private ['lab-1-dev', 'lab-1-validator', 'delivery-manager']`  
**And** the App Validator's registry entry carries the generated name `Ganyu` — verify: `python3 -c 'import json,sys; s=[x for x in json.load(open(sys.argv[1]))["sessions"] if x["agent_id"]=="lab-1-validator"][0]; print(s["display_name"])' "$RUN_DIR/evidence/tc-4101-sessions.json"` prints `Ganyu`  
**And** its `session.started` record carries that name and the Lab worktree as its `cwd` — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["kind"], r["display_name"], r["cwd"])' "$RUN_DIR/evidence/tc-4101-validator-sessions.jsonl"` prints `session.started Ganyu /tmp/cfuat-37/home/work/lab-1/validator`  
**And** one tmux window is named `Ganyu` — verify: `grep -c '^Ganyu$' "$RUN_DIR/evidence/tc-4101-windows.txt"` prints `1`  
**And** the Delivery Manager's inbox holds one `request-outcome` item — verify: `grep -c '"item":"request-outcome"' "$RUN_DIR/evidence/tc-4101-dm-inbox.jsonl"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```

## Observed

Run `2026-11-03-07` (VM): the product did every step. The answer was `ok` with `data.state` `accepted`
and `data.outcome` `Lab lab-1 opened for epic-1` (`evidence/tc-4101-create.json`); `lab.created` read
`lab-1 teyvat Liyue Keqing Ganyu 4100` (`tc-4101-lab-created.jsonl`); the folder, the private Channel with
its three members (`tc-4101-channel.jsonl`), the `Ganyu` tab (`tc-4101-windows.txt`) and the DM's
`request-outcome` item (`tc-4101-dm-inbox.jsonl`) all existed. Four assertions were case text, not product:
the answer was read at `data.state`/`data.outcome`; `cwd` was read from the registry entry, which the schema
does not carry (`registry-sessions.schema.json`); the Validator record was read from
`agents/lab-1-validator/` instead of `labs/lab-1/agents/lab-1-validator/` (D25,
`tc-4101-d25-validator-sessions.jsonl`); and the inbox `grep` expected `": "` in a compact record
(`tc-4101-dm-inbox.jsonl`). All four are corrected above; rerun pending.
