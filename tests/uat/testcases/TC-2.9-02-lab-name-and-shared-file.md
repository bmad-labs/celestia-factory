# TC-2.9-02: A Lab member's name comes from `labs.jsonl` and its file stays shared

Proves Story 2.9 acceptance criterion 1 for a Lab Agent: the generated display name of a Lab member is mapped
to its fixed id from the open Lab's `lab.created` record, and the DM file is in the shared `channels/` folder,
because a `dm-<id-a>-<id-b>` name carries no `lab-<n>-` prefix for D24 to move.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-13`).

**Host / environment**: the scratch home of TC-2.9-01. `labs.jsonl` holds one `lab.created` line for Lab 1
(`dev_name` `Amber`, `validator_name` `Kokomi`), written by `seed.py` because `celestia lab create` arrives in
Epic 4. The shell registers as `lab-1-dev`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] `labs.jsonl` names Lab 1's members (verify: `python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["dev_name"])' "$FACTORY_HOME/gate/state/.factory/labs.jsonl"` prints `Amber`)
- [ ] The Lab has no `channels/` folder yet (verify: `test ! -d "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels"`)

---

### TC-2.9-02: The Lab member's name maps from `labs.jsonl`, in the shared folder

**Priority**: High
**Design Ref**: `02-factory-records/lab.created.md`; `02-factory-records/channel.message.md`; `06-data-modeling/registry-sessions.jsonc`; `README.md` D24, D25

**Given** Lab 1 is open with the generated names `Amber` and `Kokomi`, and `lab-1-dev` is registered  
**When** `lab-1-dev` reports a `SendMessage` to `Kokomi`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev
  session=$(python3 "$RUN_DIR/read-session.py" lab-1-dev)
  python3 - "$RUN_DIR/evidence/tc-2902-input.json" "$session" <<PY
import json, sys
json.dump(
    {
        "session_id": sys.argv[2],
        "cwd": "/tmp/cfuat-29",
        "hook_event_name": "PostToolUse",
        "tool_name": "SendMessage",
        "tool_input": {"to": "Kokomi", "message": "Which seed user do your holdout runs log in with?"},
    },
    open(sys.argv[1], "w"),
)
PY
  "$FACTORY_HOME/bin/celestia-hook" post-tool-use \
    < "$RUN_DIR/evidence/tc-2902-input.json" \
    > "$RUN_DIR/evidence/tc-2902-hook.json" 2> "$RUN_DIR/evidence/tc-2902-hook.err"
  echo "exit=$?" > "$RUN_DIR/evidence/tc-2902-hook.exit"
  cp "$FACTORY_HOME/gate/state/.factory/channels/dm-lab-1-dev-lab-1-validator.jsonl" \
    "$RUN_DIR/evidence/tc-2902-dm.jsonl"
  test -d "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels"; echo "lab-folder-exists=$?" \
    > "$RUN_DIR/evidence/tc-2902-lab-folder.txt"
'  
**Then** the hook exits 0 and answers nothing — verify: `cat "$RUN_DIR/evidence/tc-2902-hook.exit"` prints `exit=0` and `test -s "$RUN_DIR/evidence/tc-2902-hook.json"; echo $?` prints `1`  
**And** the DM file is `channels/dm-lab-1-dev-lab-1-validator.jsonl`, in the shared folder — verify: `cat "$RUN_DIR/evidence/tc-2902-dm.jsonl"` prints one `channel.message` with `"channel":"dm-lab-1-dev-lab-1-validator"`  
**And** the receiver's id is the Lab member's, from `labs.jsonl` — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["from"], r["to"])' "$RUN_DIR/evidence/tc-2902-dm.jsonl"` prints `lab-1-dev ['lab-1-validator']`  
**And** the Lab folder gained no Channel — verify: `cat "$RUN_DIR/evidence/tc-2902-lab-folder.txt"` prints `lab-folder-exists=1`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/channels/dm-lab-1-dev-lab-1-validator.jsonl"
# The runner keeps its request-id index in memory: restart it before this case runs again in the same home.
```

## Observed (2026-11-01)

1. The hook exited 0 with no output. The DM landed at
   `gate/state/.factory/channels/dm-lab-1-dev-lab-1-validator.jsonl` with `from` `lab-1-dev` and `to`
   `["lab-1-validator"]`: `Kokomi` came from Lab 1's `lab.created` line, not from the Term Set.
2. `labs/lab-1/channels/` did not exist after the call. D24 moves a Channel with a `lab-<n>-` name; a
   `dm-<id-a>-<id-b>` name has none, and `channel_file` maps it to `channels/`, which is the path the reads
   use.
