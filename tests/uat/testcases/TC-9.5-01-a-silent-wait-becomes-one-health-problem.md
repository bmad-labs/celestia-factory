# TC-9.5-01: A silent wait becomes one health problem

Proves Story 9.5 (`epics.md:2324-2350`; CAP-5 `SPEC.md:81-91`; FR-27, FR-34): a Story at `building` whose
`in-review` result has no live App Validator becomes one `health.digest` problem within one loop, the
Delivery Manager's `health` item is the User notice, and `celestia status` shows the row. A `blocked`
Agent session (Claude's `waiting`) becomes one `blocked-session` problem; a busy Agent with unacked work
and no transcript growth becomes one `hung-session` problem with no process killed.

**Status**: **NOT RUN** — drivable on `factory-lab`, not scheduled. No court was started for this Story.

**Host / environment**: the VM `factory-lab`, with the real runner, the real court and the guest's scratch
product repo. The host is not the test bed.

**Harness gate**: Control PARTIAL — the agent can start the VM and a court on the scratch repo, but no
run was scheduled for this Story. Observation PARTIAL — `factory/health.jsonl`, the DM's `inbox.jsonl`,
`celestia status` and the `session.ended` records are readable, but a live court's timing and the DM ack
cycle are unobserved. The product's own report is never the observation.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] `PROJECT_ROOT` names the guest Factory checkout of this branch (verify: `grep -c "blocked_sessions" "$PROJECT_ROOT/runtime/celestia/shared/domain/rules/health_digest.py"` prints a number above `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The product's `origin/main` holds this runtime (verify: `git -C "$PRODUCT_ROOT" show origin/main:runtime/VERSION` equals `cat "$PROJECT_ROOT/runtime/VERSION"`)  
- [ ] A court is running with one Lab (verify: `celestia status` names the Lab, its Dev Agent and its App Validator)  

---

### Scenario 1: A stranded App Validator is one `stuck-lab` problem within one loop

**Priority**: Critical
**Design Ref**: `epics.md:2330-2331`; CAP-5 `SPEC.md:81-91`; AD-3, AD-12; `designs/02-factory-records/health.digest.md`; G1

**Given** a Story at `building` whose newest `run.build-result` is `in-review` for its Lab  
```bash
export FACTORY_HOME RUN_DIR
STORY_ID="${STORY_ID:?export STORY_ID to the Story at building}"
LAB_ID="${LAB_ID:?export LAB_ID to its Lab}"
grep '"kind":"run.build-result"' "$FACTORY_HOME/factory/runs/$STORY_ID/state.jsonl" | tail -1 \
  > "$RUN_DIR/evidence/tc-9501-result-before.json"
```  
**When** the Lab's App Validator session is gone and one `loop` tick runs  
```bash
export FACTORY_HOME LAB_ID RUN_DIR
WINDOW="$(jq -r --arg agent "$LAB_ID-validator" '.sessions[] | select(.agent_id == $agent) | .window_id' \
  "$FACTORY_HOME/registry/sessions.json" | head -1)"
BEFORE="$(grep -c '"check":"stuck-lab"' "$FACTORY_HOME/factory/health.jsonl" 2>/dev/null || true)"; BEFORE="${BEFORE:-0}"
tmux -L celestia kill-pane -t "$WINDOW"
CELESTIA_STOP=0; while [ "$CELESTIA_STOP" -lt 90 ]; do
  AFTER="$(grep -c '"check":"stuck-lab"' "$FACTORY_HOME/factory/health.jsonl" 2>/dev/null || true)"; AFTER="${AFTER:-0}"
  if [ "$AFTER" -gt "$BEFORE" ]; then
    grep '"check":"stuck-lab"' "$FACTORY_HOME/factory/health.jsonl" | tail -1 > "$RUN_DIR/evidence/tc-9501-health.jsonl"
    break
  fi
  CELESTIA_STOP=$((CELESTIA_STOP + 1)); sleep 1
done
```  
**Then** one `health.digest` names `stuck-lab` with the Story as subject and a detail naming the Lab, the Story and the missing owner  
(verify: `$RUN_DIR/evidence/tc-9501-health.jsonl` holds one problem whose `subject` is `$STORY_ID` and
whose `detail` names `$LAB_ID` and `$LAB_ID-validator`)  

**And** the Delivery Manager holds one `health` item that names the digest, and one wake follows  
(verify: `grep '"item":"health"' "$FACTORY_HOME/factory/agents/delivery-manager/inbox.jsonl" | tail -1`
holds the digest id in `ref`; the DM's transcript shows the wake and no process was killed)  

---

### Scenario 2: A blocked Agent session is one `blocked-session` problem and one User notice

**Priority:** Critical
**Design Ref**: `epics.md:2349-2350`; G1, G2

**Given** an Agent session whose registry `status` is `blocked` (the status the runner writes for Claude's `waiting`)  
```bash
export FACTORY_HOME RUN_DIR
jq -c '.sessions[] | select(.status == "blocked")' "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/tc-9502-blocked-before.json"
```  
**When** one `loop` tick runs  
**Then** one `health.digest` names `blocked-session` with that Agent as subject  
(verify: the newest digest in `$FACTORY_HOME/factory/health.jsonl` holds one problem whose `check` is
`blocked-session` and whose `subject` is the blocked Agent's id)  

**And** `celestia status` shows the row and the Delivery Manager's `health` item is the one User notice  
(verify: `celestia status` prints the Agent as blocked, and the DM inbox holds one unacked
`health` item for that digest)  

## Cleanup

- [ ] Leave the court stopped; the next `celestia start <blueprint path>` recreates the Lab and its App Validator. Say that in the summary.  
- [ ] Keep the run's evidence folder.  
- [ ] Stop the court with `celestia stop`; stop the VM with `tart-box stop`.  
- [ ] Restore any config value lowered for the run, and say so in the summary.  
