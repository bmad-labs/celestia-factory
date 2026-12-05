# TC-9.1-01: A stop notice ends with its session

Proves Story 9.1 (`epics.md:2218-2244`; CAP-1 `SPEC.md:31-42`; FR-36, NFR-4; AD-1, AD-10; RD-4): every
shutdown notice carries the session it was written for, a restarted session hides and acknowledges the
notice from its earlier run while it takes the next item, and an open Lab's App Validator comes back with
`celestia start`.

**Status**: **NOT RUN** — drivable on `factory-lab`, not scheduled. No court was started for this Story.

**Host / environment**: the VM `factory-lab`, with the real runner, the real court and the guest's scratch
product repo. The host is not the test bed.

**Harness gate**: Control PARTIAL — the agent can start the VM, a court on the scratch repo, a real
`celestia stop` and `celestia start`. Observation PARTIAL — the inbox logs, `sessions.jsonl`,
`registry/sessions.json`, `celestia status` and the Agent transcripts are readable, but the live Agent turn
that accepts the next item is unobserved until the case runs. The product's own report is never the
observation.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] `PROJECT_ROOT` names the guest checkout of this branch (verify: `grep -c "strip_exclude_pathspecs" "$PROJECT_ROOT/runtime/celestia/shared/domain/rules/holdout_path.py"` prints `1`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] A court is running with at least one open Lab (verify: `celestia status` names the Lab, its Dev Agent and its App Validator)  
- [ ] The Lab's App Validator has a transcript (verify: `jq -r --arg a "lab-1-validator" '.sessions[] | select(.agent_id == $a) | .session_id' "$FACTORY_HOME/registry/sessions.json"` prints one id, and `grep -c '"kind":"session.started"' "$FACTORY_HOME/factory/labs/lab-1/agents/lab-1-validator/sessions.jsonl"` prints a number above `0`)  

---

### Scenario 1: Every stop notice names the session it was written for

**Priority**: Critical
**Design Ref**: `epics.md:2224-2226`; CAP-1 `SPEC.md:31-42`; AD-1, RD-4; G1

**Given** five live sessions in the registry  
```bash
export FACTORY_HOME RUN_DIR
jq -r '.sessions[] | [.agent_id, .session_id] | @tsv' "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/tc-9101-sessions.txt"
```  
**When** `celestia stop` runs  
```bash
export FACTORY_HOME RUN_DIR
celestia stop > "$RUN_DIR/evidence/tc-9101-stop.txt" 2>&1 || true
```  
**Then** each Agent's `notice` item carries the `session_id` the registry held for that Agent  
(verify: `for agent in $(cut -f1 "$RUN_DIR/evidence/tc-9101-sessions.txt"); do grep '"item":"notice"' "$FACTORY_HOME/factory/agents/$agent/inbox.jsonl" | tail -1; done`
holds one record per Agent, and each record's `session_id` equals the same Agent's line in
`$RUN_DIR/evidence/tc-9101-sessions.txt`)  

---

### Scenario 2: A restarted session hides the stop notice and takes the next item

**Priority**: Critical
**Design Ref**: `epics.md:2228-2234`; CAP-1 `SPEC.md:31-42`; AD-1, RD-4; G2

**Given** the stop from Scenario 1 has ended, and the stop notices are in each Agent's inbox  
```bash
export PROJECT_ROOT FACTORY_HOME RUN_DIR
cat > "$RUN_DIR/evidence/tc-9102-stopped.sh" <<'SH'
#!/bin/sh
if [ -f "$FACTORY_HOME/registry/stop.json" ] &&
  jq -e '.stopping == true' "$FACTORY_HOME/registry/stop.json" >/dev/null 2>&1; then
  exit 1
fi
if [ -f "$FACTORY_HOME/registry/sessions.json" ]; then
  jq -e '(.sessions | length) == 0' "$FACTORY_HOME/registry/sessions.json" >/dev/null 2>&1 || exit 1
fi
SH
chmod +x "$RUN_DIR/evidence/tc-9102-stopped.sh"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 240 2 -- "$RUN_DIR/evidence/tc-9102-stopped.sh"
ROLE="${ROLE:?export ROLE to a shared Agent the case restarts, such as review-lead}"
OLD_NOTICE="$(grep '"item":"notice"' "$FACTORY_HOME/factory/agents/$ROLE/inbox.jsonl" | tail -1 | jq -r .id)"
OLD_SESSION="$(grep '"item":"notice"' "$FACTORY_HOME/factory/agents/$ROLE/inbox.jsonl" | tail -1 | jq -r .session_id)"
printf '%s\n%s\n' "$OLD_NOTICE" "$OLD_SESSION" > "$RUN_DIR/evidence/tc-9102-old-notice.txt"
```  
**When** `celestia start` launches the court again, the Role starts a fresh session, and the Delivery Manager dispatches the next Story to it  
```bash
export FACTORY_HOME RUN_DIR ROLE OLD_NOTICE OLD_SESSION
celestia start "$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/tc-9102-start.txt" 2>&1
celestia status --json > "$RUN_DIR/evidence/tc-9102-status.json"
jq -r --arg a "$ROLE" '.sessions[] | select(.agent_id == $a) | [.session_id, .status] | @tsv' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-9102-session-after.txt"
```  
**Then** the Agent's latest `session.started` is later than the old notice  
(verify: `grep '"kind":"session.started"' "$FACTORY_HOME/factory/agents/$ROLE/sessions.jsonl" | tail -1 | jq -r .time`
is later than the old notice's `time` in
`grep '"item":"notice"' "$FACTORY_HOME/factory/agents/$ROLE/inbox.jsonl" | tail -1 | jq -r .time`)  

**And** the Role is started fresh, not resumed with the id the stop ended  
(verify: the first field of `$RUN_DIR/evidence/tc-9102-session-after.txt` does not equal `$OLD_SESSION`, and
`grep '"kind":"session.started"' "$FACTORY_HOME/factory/agents/$ROLE/sessions.jsonl" | tail -1 | jq -r .resumed`
is `false`)  

**And** the Agent's first `agent.inbox` call acknowledges the old notice and does not return it  
(verify: the newest `"kind":"inbox.acked"` record in `$FACTORY_HOME/factory/agents/$ROLE/inbox.jsonl` holds
`$OLD_NOTICE` in `items`; the Agent's transcript under
`$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl` (map `agent_id` to `session_id` through
`registry/sessions.json`) shows no stop notice after the resume)  

**And** the next item is returned and accepted within one tick  
(verify: the same inbox log's `inbox.acked` record names the dispatch item after `$OLD_NOTICE`, and the
Agent's transcript shows its turn on that item)  

---

### Scenario 3: The open Lab's App Validator is back before `start` answers

**Priority**: Critical
**Design Ref**: `epics.md:2236-2239`; CAP-1 `SPEC.md:31-42`; D17, AD-1; G3

**Given** the court is stopped again, `labs.jsonl` still holds the open Lab, and its last line is torn  
```bash
export PROJECT_ROOT FACTORY_HOME RUN_DIR
LAB_ID="${LAB_ID:?export LAB_ID to the open Lab}"
grep '"kind":"lab.created"' "$FACTORY_HOME/factory/labs.jsonl" | tail -1 \
  > "$RUN_DIR/evidence/tc-9103-lab.json"
printf '%s-validator\n' "$LAB_ID" > "$RUN_DIR/evidence/tc-9103-agent.txt"
OLD_VALIDATOR_SESSION="$(awk -v a="$LAB_ID-validator" '$1 == a {print $2}' "$RUN_DIR/evidence/tc-9101-sessions.txt")"
test -n "$OLD_VALIDATOR_SESSION"
test "$OLD_VALIDATOR_SESSION" = "$(grep '"kind":"session.started"' "$FACTORY_HOME/factory/labs/$LAB_ID/agents/$LAB_ID-validator/sessions.jsonl" | tail -1 | jq -r .session_id)"
cp "$FACTORY_HOME/factory/labs.jsonl" "$RUN_DIR/evidence/tc-9103-labs-before.jsonl"
printf '{"kind":"lab.created"' >> "$FACTORY_HOME/factory/labs.jsonl"
celestia stop > "$RUN_DIR/evidence/tc-9103-stop.txt" 2>&1 || true
cat > "$RUN_DIR/evidence/tc-9103-gone.sh" <<'SH'
#!/bin/sh
! jq -e --arg a "$LAB_ID-validator" '.sessions[] | select(.agent_id == $a)' \
  "$FACTORY_HOME/registry/sessions.json" >/dev/null
SH
chmod +x "$RUN_DIR/evidence/tc-9103-gone.sh"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 240 2 -- "$RUN_DIR/evidence/tc-9103-gone.sh"
```  
**When** `celestia start` runs again  
```bash
export FACTORY_HOME RUN_DIR LAB_ID
celestia start "$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/tc-9103-start.txt" 2>&1
jq -r --arg a "$LAB_ID-validator" '.sessions[] | select(.agent_id == $a) | [.agent_id, .session_id, .display_name] | @tsv' \
  "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-9103-validator.txt"
```  
**Then** the App Validator is registered and its pane is alive  
(verify: `$RUN_DIR/evidence/tc-9103-validator.txt` holds one line whose display name is the Lab's
`validator_name`, and `tmux -L celestia list-panes -a -F '#{window_name}'` names it)  

**And** it resumed the session the stop ended, not a fresh one  
(verify: the second field of `$RUN_DIR/evidence/tc-9103-validator.txt` equals `$OLD_VALIDATOR_SESSION`,
and `grep '"kind":"session.started"' "$FACTORY_HOME/factory/labs/$LAB_ID/agents/$LAB_ID-validator/sessions.jsonl" | tail -1 | jq -r .resumed` is `true`)  

**And** `start` names it in its own answer  
(verify: `grep -c "App Validator\\|$(cut -f3 "$RUN_DIR/evidence/tc-9103-validator.txt")" "$RUN_DIR/evidence/tc-9103-start.txt"` prints a number above `0`)  

**And** the torn line opens one `labs` health problem that matches what `start` did  
(verify: `jq -r '.problems[] | select(.key == "labs") | .message' "$FACTORY_HOME/registry/health.json"` names the
unreadable `labs.jsonl` line and does not say "no open Lab it names was checked", because the readable Lab's
App Validator was launched in the first Then)  

---

### Scenario 4: A Bash exclude pathspec is not a holdout read

**Priority**: Critical
**Design Ref**: `epics.md:2241-2243`; AD-10; G4

**Given** a live Role session and no `holdout-read` alert for it  
```bash
export FACTORY_HOME RUN_DIR
ROLE="${ROLE:?export ROLE to a shared Agent of the live court}"
SESSION_ID="$(jq -r --arg a "$ROLE" '.sessions[] | select(.agent_id == $a) | .session_id' \
  "$FACTORY_HOME/registry/sessions.json" | head -1)"
ALERTS_BEFORE="$(grep -c '"rule":"holdout-read"' "$FACTORY_HOME/factory/alerts.jsonl" 2>/dev/null || true)"
ALERTS_BEFORE="${ALERTS_BEFORE:-0}"
printf '%s\n' "$SESSION_ID" > "$RUN_DIR/evidence/tc-9104-session.txt"
```  
**When** the Role's `PreToolUse` hook judges a `Bash` command that excludes the holdout folder  
```bash
export PROJECT_ROOT FACTORY_HOME RUN_DIR ROLE SESSION_ID
CWD="$FACTORY_HOME/work/$ROLE"
(
  cd "$CWD"
  FACTORY_HOME="$FACTORY_HOME" FACTORY_AGENT_ID="$ROLE" FACTORY_ROLE="$ROLE" \
    uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" pre-tool-use <<JSON
{"session_id":"$SESSION_ID","cwd":"$CWD","tool_name":"Bash","tool_input":{"command":"git diff -- ':!.ai-aftifacts/planning-artifacts/holdouts/**'"}}
JSON
) > "$RUN_DIR/evidence/tc-9104-hook.txt" 2>&1
```  
**Then** the hook allows the call  
(verify: `$RUN_DIR/evidence/tc-9104-hook.txt` holds no `"permissionDecision":"deny"`)  

**And** no alert and no holdout mark follow  
(verify: `grep -c '"rule":"holdout-read"' "$FACTORY_HOME/factory/alerts.jsonl"` still equals
`$ALERTS_BEFORE`, `grep -c 'holdout-read' "$FACTORY_HOME/spool/hooks.jsonl" 2>/dev/null || true` adds no
row, and `jq -r --arg a "$ROLE" '.sessions[] | select(.agent_id == $a) | .holdout_read' "$FACTORY_HOME/registry/sessions.json"`
is not `true`)  

---

## Cleanup

- [ ] Stop the court with `celestia stop`; leave its records in place.  
- [ ] Restore `labs.jsonl` from `$RUN_DIR/evidence/tc-9103-labs-before.jsonl` if Scenario 3 appended the torn line.  
- [ ] Keep the run's evidence folder.  
- [ ] Restore any config value changed for the run, and say so in the summary.  
- [ ] Stop the VM with `tart-box stop`, then write the result after `tart-box status` says it is off.  
