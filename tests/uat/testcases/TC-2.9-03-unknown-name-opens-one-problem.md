# TC-2.9-03: An unknown display name writes no record and opens one health problem

Proves Story 2.9 acceptance criterion 1 for a name the Factory cannot map: a DM record needs two fixed ids, so
the report writes nothing; the runner opens one health problem whose message names the receiver and the sender,
which `celestia status` shows. The message is not silently dropped.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-13`).

**Host / environment**: the scratch home of TC-2.9-01, whose `teyvat` Term Set and Lab 1 names hold no
`Sucrose`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] No health problem is open (verify: `python3 -c 'import json,os,sys; p=sys.argv[1]; d=json.load(open(p)) if os.path.exists(p) else {"problems": []}; print([x["key"] for x in d["problems"]])' "$FACTORY_HOME/registry/health.json"` prints `[]`)
- [ ] The number of DM files before the call is known (verify: `ls "$FACTORY_HOME/gate/state/.factory/channels" | wc -l`)

---

### TC-2.9-03: No record, one health problem, and the status names it

**Priority**: High
**Design Ref**: `01-project-structure/modules.md` `RecordSentMessageUseCase`; `05-claude-code-integration/hooks.md` "Report-only hooks never block on a failure"; `03-ingress-api/user-control.md` `celestia status`

**Given** a `delivery-manager` session is registered and no Agent has the display name `Sucrose`  
**When** the `PostToolUse` hook reports a delivered message to `Sucrose`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager
  session=$(python3 "$RUN_DIR/read-session.py" delivery-manager)
  python3 - "$RUN_DIR/evidence/tc-2903-input.json" "$session" <<PY
import json, sys
json.dump(
    {
        "session_id": sys.argv[2],
        "cwd": "/tmp/cfuat-29",
        "hook_event_name": "PostToolUse",
        "tool_name": "SendMessage",
        "tool_input": {"to": "Sucrose", "message": "Are you there?"},
    },
    open(sys.argv[1], "w"),
)
PY
  ls "$FACTORY_HOME/gate/state/.factory/channels" | wc -l > "$RUN_DIR/evidence/tc-2903-before.txt"
  "$FACTORY_HOME/bin/celestia-hook" post-tool-use \
    < "$RUN_DIR/evidence/tc-2903-input.json" \
    > "$RUN_DIR/evidence/tc-2903-hook.json" 2> "$RUN_DIR/evidence/tc-2903-hook.err"
  echo "exit=$?" > "$RUN_DIR/evidence/tc-2903-hook.exit"
  ls "$FACTORY_HOME/gate/state/.factory/channels" | wc -l > "$RUN_DIR/evidence/tc-2903-after.txt"
  python3 - "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-2903-problem.json" <<PY
import json, sys
problems = [p for p in json.load(open(sys.argv[1]))["problems"] if p["key"] == "dm-recipient"]
json.dump(problems, open(sys.argv[2], "w"), indent=2)
PY
'  
# `celestia status` is the User's command: a registered Agent's shell is refused with CF201, so this
# call runs from the User's own shell, outside every Factory session.
"$FACTORY_HOME/bin/celestia" status > "$RUN_DIR/evidence/tc-2903-status.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-2903-status.txt"
"$FACTORY_HOME/bin/celestia" status --json > "$RUN_DIR/evidence/tc-2903-status.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-2903-status.json"

**Then** the hook exits 0 and answers nothing, so the session goes on — verify: `cat "$RUN_DIR/evidence/tc-2903-hook.exit"` prints `exit=0` and `test -s "$RUN_DIR/evidence/tc-2903-hook.json"; echo $?` prints `1`  
**And** no DM file was written — verify: `diff "$RUN_DIR/evidence/tc-2903-before.txt" "$RUN_DIR/evidence/tc-2903-after.txt"` prints nothing  
**And** one problem with key `dm-recipient` names both Agents — verify: `grep -c "dm-recipient" "$RUN_DIR/evidence/tc-2903-problem.json"` prints `1`, and the message holds `Sucrose` and `delivery-manager`  
**And** `celestia status` counts the problem — verify: `grep -c "1 health problem" "$RUN_DIR/evidence/tc-2903-status.txt"` prints `1`  
**And** `celestia status --json` carries the message that names `Sucrose` — verify: `grep -c "Sucrose" "$RUN_DIR/evidence/tc-2903-status.json"` prints `1`  

**Cleanup**:
```bash
python3 - "$FACTORY_HOME/registry/health.json" <<'PY'
import json, sys
path = sys.argv[1]
document = json.load(open(path))
document["problems"] = [p for p in document["problems"] if p["key"] != "dm-recipient"]
json.dump(document, open(path, "w"), indent=2)
PY
```

## Observed (2026-11-01)

1. The hook exited 0 with no output. `channels/` held the same number of files before and after the call.
2. `registry/health.json` gained one problem: key `dm-recipient`, message
   `delivery-manager messaged "Sucrose", but no Agent has that display name; the message is not recorded`.
3. `celestia status` counted `1 health problem`; `celestia status --json` carried the message itself in
   `health_problems`. A `guard.alert` cannot carry it: its `rule` is a closed enum of four guard rules. An
   Agent's shell cannot run `status` (the socket refuses `control.*` with `CF201`), so the User's shell reads
   it.
