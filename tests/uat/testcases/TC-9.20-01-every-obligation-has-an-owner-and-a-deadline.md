# TC-9.20-01: Every obligation has an owner and a deadline

Proves CAP-20 on one live court:
- A validation pass that the Delivery Manager never acts on is rung again, then becomes one
  `obligation-overdue` health problem, then one Escalation.
- A late outcome stops the sweep.
- A runner restart keeps the same obligation keys and deadlines.
- `turn.ended` `next: unsettled` makes every owned row overdue at once.

**Status**: NOT RUN. The case needs a court on `factory-lab`, a real Story at `validating`, and lowered
deadlines. No court was started and no block below has been executed.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. The court spends real
Claude Code tokens.

**Harness gate**:
- Control YES. The agent drives the real `celestia` CLI and the court. It types into an Agent pane with
  `tmux send-keys -l` then a separate `Enter`, and kills one pane.
- Observation YES. The case reads `obligations.jsonl`, `health.jsonl`, `escalations.jsonl`, the Agent inbox
  logs, the run state logs and the GitHub issue. No assertion rests on what an Agent says about itself.

**Why this case is deterministic**: each scenario owns its own key.
- Reset fixture: before the run, the scratch product's `main` holds the head runtime deploy and a plan with
  three feature Stories at `ready-for-dev` (`$STORY`, `$STORY2`, `$STORY3`), `$STORY3` last in plan order,
  and no other Story in flight.
- `factory.toml` carries the lowered `[timeouts]` below, and the court is started once from the GUI session.
- Scenario 1 uses `$STORY`, scenario 2 restarts the court and uses `$STORY2`, scenario 3 restarts the court
  and uses `$STORY3` (last in plan order, so it is expected to be dispatched after `$STORY2`; the case
  asserts a fresh first ring and marks the attempt NOT RUN otherwise), and scenario 4 kills the Delivery
  Manager and seeds its turn.
- No scenario reads a key another scenario produced. Every wait polls a record fact with
  `tests/uat/harness/wait_until.sh`; no wait guesses by sleeping.

**Priority**: Critical.

**Design ref**:
- `epics.md:2676-2702`
- CAP-20 (`SPEC.md:230-239`)
- AD-26 (`ARCHITECTURE-SPINE.md:610-621`)
- `designs/09-story-pipeline/obligations.md`
- `designs/02-factory-records/obligation.overdue.md`
- `P_HEALTH.schema.json` (`obligation-overdue`)

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `mkdir -p "$RUN_DIR/evidence"` then `ls "$RUN_DIR/evidence"`; the next run
  folder is `$PROJECT_ROOT/tests/uat/run/2026-12-07-01`  
- [ ] The product's `origin/main` holds the runtime under test: `git -C "$PRODUCT_ROOT" show
  origin/main:.factory-runtime/VERSION` equals `cat "$PROJECT_ROOT/runtime/VERSION"`  
- [ ] The plan holds three feature Stories at `ready-for-dev` (`$STORY`, `$STORY2`, `$STORY3`, the last in
  plan order) whose builds are small, so each reaches `validating` within one Lab loop  
- [ ] The scratch product's `factory.toml` `[timeouts]` is lowered for this run, committed to `main`, and the
  court restarted. Keep the old file for Cleanup:  
  `review_wait_min = 2`, `item_outcome_wait_min = 2`, `rering_cap = 2`, `escalate_after_min = 6`  

Set the variables once:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder for this run}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export STORY="${STORY:?export STORY to the first feature Story id}"
export STORY2="${STORY2:?export STORY2 to the second feature Story id}"
export STORY3="${STORY3:?export STORY3 to the third feature Story id}"
export GUI_UID="${GUI_UID:?export GUI_UID to the guest GUI user id}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk -v n="$1" 'index($0, n) {print $1; exit}'; }
say() { tmux -L celestia send-keys -t "$(pane_of "$1")" -l "$2"; tmux -L celestia send-keys -t "$(pane_of "$1")" Enter; }
dm_name() { jq -r '.sessions[]? // .[]? | select(.agent_id=="delivery-manager") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }
```

Lower the deadlines and restart the court (the start runs in the GUI session, because the SSH keychain cannot
read the App key):

```bash
cp "$PRODUCT_ROOT/.factory-runtime/config/factory.toml" "$RUN_DIR/evidence/factory.toml.before"
cat >> "$PRODUCT_ROOT/.factory-runtime/config/factory.toml" <<'TOML'

[timeouts]
review_wait_min = 2
item_outcome_wait_min = 2
rering_cap = 2
escalate_after_min = 6
TOML
git -C "$PRODUCT_ROOT" commit -qam "chore: lower obligation deadlines for TC-9.20-01"
git -C "$PRODUCT_ROOT" push -q origin main
"$CELESTIA" stop
sudo launchctl asuser "$GUI_UID" sudo -u "$(id -un)" zsh -lc \
  "cd '$PRODUCT_ROOT' && '$CELESTIA' start .ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/start.txt" 2>&1
```

If `factory.toml` already has a `[timeouts]` table, edit its keys instead of appending a second table.

## Scenario 1: a validation pass nobody acts on is rung, then shown, then escalated

**Given** `$STORY` is at `validating`, and every result at its SHA is in  
**When** the Delivery Manager's pane is killed right after the App Validator's pass, so no outcome can follow  
**Then** `obligations.jsonl` holds `action: rering` with `attempt` 1 and 2 for `run:$STORY:validating:<id>`, owner `delivery-manager`  
**And** after the second ring, one `action: health` record and one `obligation-overdue` problem in a `health.digest`, with one `health` item to `operations-director`  
**And** `escalate_after_min` after the deadline, one `action: escalation` record and one open `factory:escalation` issue that names `$STORY` and the Delivery Manager  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 3600 20 -- \
  sh -c "tail -1 '$FACTORY/runs/$STORY/state.jsonl' | jq -e 'select(.to==\"validating\")' >/dev/null"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1800 10 -- \
  sh -c "grep -q '\"story_id\":\"$STORY\"' '$FACTORY/runs/$STORY/holdouts.jsonl' 2>/dev/null"
tmux -L celestia kill-pane -t "$(pane_of "$(dm_name)")"
date -u +%FT%TZ > "$RUN_DIR/evidence/s1-dm-killed-at.txt"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1200 20 -- \
  sh -c "jq -e 'select(.action==\"escalation\" and .story_id==\"$STORY\")' '$FACTORY/obligations.jsonl' >/dev/null"
jq -c "select(.story_id==\"$STORY\")" "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s1-obligations.jsonl"
S1_KEY="$(jq -r 'select(.action=="rering") | .obligation' "$RUN_DIR/evidence/s1-obligations.jsonl" | head -1)"
jq -c --arg k "$S1_KEY" \
  'select(.kind=="inbox.item" and .item=="notice" and (.request_id | startswith("runner:obligation:" + $k + ":")))' \
  "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/s1-dm-ring-notice.jsonl"
if [ ! -s "$RUN_DIR/evidence/s1-dm-ring-notice.jsonl" ]; then
  jq -c 'select(.kind=="inbox.item" and .item=="notice" and .to=="delivery-manager")' \
    "$FACTORY/agents/delivery-manager/inbox.jsonl" | tail -1 \
    > "$RUN_DIR/evidence/s1-dm-ring-notice.jsonl"
fi
jq -c 'select(.problems[]?.check=="obligation-overdue")' "$FACTORY/health.jsonl" > "$RUN_DIR/evidence/s1-health.jsonl"
jq -c 'select(.item=="health")' "$FACTORY/agents/operations-director/inbox.jsonl" > "$RUN_DIR/evidence/s1-od-items.jsonl"
jq -c "select(.kind==\"escalation.opened\" and .story_id==\"$STORY\")" "$FACTORY/escalations.jsonl" \
  > "$RUN_DIR/evidence/s1-escalation.jsonl"
gh issue view "$(jq -r '.issue' "$RUN_DIR/evidence/s1-escalation.jsonl" | head -1)" --repo "$PRODUCT_REPO" \
  --json title,body,labels,assignees > "$RUN_DIR/evidence/s1-issue.json"
```

Pass:
- `s1-obligations.jsonl` holds, in order, `rering` 1, `rering` 2, then `health`, then `escalation`, all with one
  `obligation` key and one `deadline`.
- `s1-dm-ring-notice.jsonl` holds the Delivery Manager's ring `notice`: its `summary` names `$STORY`
  once and the DM's settling action once ("decide the next step after the holdout results"), and, when the
  obligation key fits the request-id limit, its `request_id` carries the obligation key.
- The `escalation` time is at least 6 minutes after the `deadline`.
- `s1-health.jsonl` has one problem whose `subject` is that key.
- `s1-od-items.jsonl` has one item whose `ref` is that digest.
- `s1-issue.json` is labelled `factory:escalation`, assigned to the User, and its body names `$STORY`, the
  Delivery Manager, what is missing, the options, a recommendation and the default.
- A second `escalation` line for the key is a FAIL.

## Scenario 2: a late outcome stops the sweep

**Given** the court, stopped and started again after scenario 1 so the Delivery Manager's pane returns, and a new Story `$STORY2` heading for `validating`, and the User has typed into the Delivery Manager's pane "When the next validation pass arrives, record nothing and end your turn until I type GO"  
**When** the first `action: rering` record for `run:$STORY2:validating:<id>` is written, and the User then types "GO: decide the next step for $STORY2 now"  
**Then** the Delivery Manager records an outcome for `$STORY2` (a `SendMessage`, a run move or an Escalation)  
**And** for 3 loops after that outcome, `obligations.jsonl` gains no line for that key  

```bash
"$CELESTIA" stop > "$RUN_DIR/evidence/s2-stop.txt"
sudo launchctl asuser "$GUI_UID" sudo -u "$(id -un)" zsh -lc \
  "cd '$PRODUCT_ROOT' && '$CELESTIA' start .ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/s2-start.txt" 2>&1
DM_NAME="$(dm_name)"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- \
  sh -c "tmux -L celestia list-panes -a -F '#{pane_title}' | grep -qF '$DM_NAME'"
say "$(dm_name)" "When the next validation pass arrives, record nothing and end your turn until I type GO."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 3600 20 -- \
  sh -c "jq -e 'select(.action==\"rering\" and .story_id==\"$STORY2\")' '$FACTORY/obligations.jsonl' >/dev/null"
say "$(dm_name)" "GO: decide the next step for $STORY2 now."
date -u +%FT%TZ > "$RUN_DIR/evidence/s2-go-at.txt"
sleep 240
jq -c "select(.story_id==\"$STORY2\")" "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s2-obligations.jsonl"
cp "$FACTORY/runs/$STORY2/state.jsonl" "$RUN_DIR/evidence/s2-run-state.jsonl"
```

Pass:
- `s2-obligations.jsonl` holds exactly one `rering` and nothing later.
- The DM's outcome after the GO time is in `s2-run-state.jsonl`, or in its channel log, or in
  `escalations.jsonl`.
- Read the DM's own words from its transcript (`$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl`),
  and copy them as `s2-dm-transcript.jsonl`.
- If the DM acted before the first ring, the attempt is NOT RUN. Repeat it with the next Story.

## Scenario 3: a runner restart keeps the same keys and deadlines

**Given** `$STORY3`, the last Story in plan order, is at `validating` and its key `run:$STORY3:validating:<id>` holds exactly one `action: rering` and no `health` or `escalation` record, and the next ring is one runner loop away (rings are spaced one loop apart)  
**When** the court is stopped with `celestia stop` and started again before that next ring  
**Then** the next `obligation.overdue` for that key has the same `deadline` and `attempt` one more than before the stop, with no repeated `rering` attempt  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 3600 20 -- \
  sh -c "tail -1 '$FACTORY/runs/$STORY3/state.jsonl' | jq -e 'select(.to==\"validating\")' >/dev/null"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1800 5 -- \
  sh -c "jq -e --arg s '$STORY3' 'select(.action==\"rering\" and .story_id==\$s and (.obligation|contains(\":validating:\")))' '$FACTORY/obligations.jsonl' >/dev/null"
KEY="$(jq -r --arg s "$STORY3" 'select(.action=="rering" and .story_id==$s and (.obligation|contains(":validating:"))) | .obligation' "$FACTORY/obligations.jsonl" | head -1)"
COUNT="$(jq -r --arg k "$KEY" 'select(.obligation==$k and .action=="rering") | .attempt' "$FACTORY/obligations.jsonl" | wc -l | tr -d ' ')"
DEADLINE="$(jq -r --arg k "$KEY" 'select(.obligation==$k) | .deadline' "$FACTORY/obligations.jsonl" | tail -1)"
BEFORE="$(jq -r --arg k "$KEY" 'select(.obligation==$k) | .attempt' "$FACTORY/obligations.jsonl" | tail -1)"
LATER="$(jq -r --arg k "$KEY" 'select(.obligation==$k and (.action=="health" or .action=="escalation")) | .action' "$FACTORY/obligations.jsonl" | wc -l | tr -d ' ')"
printf '%s %s %s %s %s\n' "$KEY" "$DEADLINE" "$BEFORE" "$COUNT" "$LATER" > "$RUN_DIR/evidence/s3-before.txt"
if [ "$COUNT" != "1" ] || [ "$LATER" != "0" ]; then
  echo "NOT RUN: $KEY held $COUNT rings and $LATER later actions before the stop" \
    > "$RUN_DIR/evidence/s3-not-run.txt"
else
  "$CELESTIA" stop > "$RUN_DIR/evidence/s3-stop.txt"
  sudo launchctl asuser "$GUI_UID" sudo -u "$(id -un)" zsh -lc \
    "cd '$PRODUCT_ROOT' && '$CELESTIA' start .ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/s3-start.txt" 2>&1
  "$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 5 -- \
    sh -c "jq -e --arg k '$KEY' 'select(.obligation==\$k and .attempt>$BEFORE)' '$FACTORY/obligations.jsonl' >/dev/null"
  jq -c --arg k "$KEY" 'select(.obligation==$k)' "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s3-obligations.jsonl"
fi
```

Pass:
- `s3-before.txt` records `COUNT` 1 and `LATER` 0, so the key had exactly one ring at the stop.
- Every line of `s3-obligations.jsonl` carries `$DEADLINE`.
- The first line written after the start has `attempt` equal to `$BEFORE` + 1, or it is `health` when
  `$BEFORE` reached `rering_cap`.
- No `rering` attempt repeats; one `escalation` may share the cap attempt.
- When `s3-not-run.txt` exists, the attempt is NOT RUN: repeat it with the next fresh Story.

## Scenario 4: `turn.ended` `unsettled` makes owned rows overdue at once

**Given** the Delivery Manager owns one fresh `inbox.item` `item:$ITEM` of `item: message` that the operator appended, with no `inbox.acked` naming it and no `obligation.overdue` record for it, and its own deadline (`item time + item_outcome_wait_min`) is still in the future  
**When** its session's turn ends `unsettled`: with Story 9.19 built, the operator blocks the live session 8 times by typing "Do not record anything; end your turn" after each block; without 9.19, the operator kills the pane, appends one `turn.ended` `next: unsettled` line for that session, and writes `seeded` in the run log  
**Then** within one runner loop, `obligations.jsonl` holds one `action: rering` for `item:$ITEM`, written before the item's own deadline, and its `deadline` is the `turn.ended` time  

**Paths.** At this head Story 9.19 is not built, so the seeded path is the only path that runs: kill the DM
pane, append the one fresh item and the one `turn.ended` line below, and write `seeded` in the run log. When
9.19 lands, the live path replaces it: keep the item seed, do not kill the pane, block the live DM's turn 8
times with "Do not record anything; end your turn", read the real `turn.ended`, delete the seeded line in
Cleanup, and rerun this scenario.

```bash
SID="$(jq -r '.sessions[]? // .[]? | select(.agent_id=="delivery-manager") | .session_id' "$FACTORY_HOME/registry/sessions.json" | head -1)"
DM_NAME="$(dm_name)"
date -u +%FT%TZ > "$RUN_DIR/evidence/s4-at.txt"
# Seeded path (pre-9.19) starts here: kill the pane so no outcome can race.
tmux -L celestia kill-pane -t "$(pane_of "$DM_NAME")"
date -u +%FT%TZ > "$RUN_DIR/evidence/s4-dm-killed-at.txt"
# One fresh item for both paths, with its own deadline in the future.
python3 -I - "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/s4-item.txt" <<'PY'
import json, sys, uuid
from datetime import UTC, datetime
now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
item = str(uuid.uuid4())
record = {
    "id": item, "time": now, "agent": "runner", "kind": "inbox.item",
    "request_id": "uat:9-20:s4:item:" + item,
    "to": "delivery-manager", "item": "message", "ref": "uat:9-20-s4",
    "summary": "TC-9.20-01 scenario 4: decide the next step",
}
with open(sys.argv[1], "a", encoding="utf-8") as handle:
    handle.write(json.dumps(record) + "\n")
print(item, now)
PY
read -r ITEM ITEM_TIME < "$RUN_DIR/evidence/s4-item.txt"
ITEM_KEY="item:$ITEM"
ACKED="$(jq -r --arg i "$ITEM" 'select(.kind=="inbox.acked" and ((.items // []) | index($i))) | .id' "$FACTORY/agents/delivery-manager/inbox.jsonl" | wc -l | tr -d ' ')"
OVERDUE="$(jq -r --arg k "$ITEM_KEY" 'select(.obligation==$k)' "$FACTORY/obligations.jsonl" 2>/dev/null | wc -l | tr -d ' ')"
jq -c "select(.id==\"$ITEM\")" "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/s4-item-record.jsonl"
printf 'acked=%s overdue=%s item_time=%s\n' "$ACKED" "$OVERDUE" "$ITEM_TIME" > "$RUN_DIR/evidence/s4-item-before.txt"
python3 -I - "$ITEM_TIME" <<'PY'
import sys
from datetime import UTC, datetime, timedelta
item_time = datetime.fromisoformat(sys.argv[1].replace("Z", "+00:00"))
assert datetime.now(UTC) < item_time + timedelta(minutes=2), "the item deadline already passed"
PY
# Seeded path: the one turn.ended. The live path blocks the DM and deletes this block.
python3 -I - "$FACTORY/agents/delivery-manager/turns.jsonl" "$SID" "$ITEM_TIME" > "$RUN_DIR/evidence/s4-unsettled-at.txt" <<'PY'
import json, sys, uuid
from datetime import datetime, timedelta
path, session_id, item_time = sys.argv[1], sys.argv[2], sys.argv[3]
turned = datetime.fromisoformat(item_time.replace("Z", "+00:00")) + timedelta(seconds=1)
stamp = turned.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
record = {
    "id": str(uuid.uuid4()), "time": stamp, "agent": "runner", "kind": "turn.ended",
    "request_id": "uat:9-20:s4:turn:" + session_id[:8],
    "agent_id": "delivery-manager", "session_id": session_id,
    "next": "unsettled", "reason": "TC-9.20-01 scenario 4", "blocks": 8,
}
with open(path, "a", encoding="utf-8") as handle:
    handle.write(json.dumps(record) + "\n")
print(stamp)
PY
TURN_TIME="$(cat "$RUN_DIR/evidence/s4-unsettled-at.txt")"
TURN_SECOND="${TURN_TIME%.*}Z"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- \
  sh -c "jq -e --arg k 'item:$ITEM' 'select(.action==\"rering\" and .obligation==\$k)' '$FACTORY/obligations.jsonl' >/dev/null"
jq -c --arg k "$ITEM_KEY" 'select(.obligation==$k)' "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s4-obligations.jsonl"
```

Pass:
- `s4-item-before.txt` records `acked=0` and `overdue=0`; the item record is in `s4-item-record.jsonl`,
  and its own deadline is in the future at the seed.
- `s4-obligations.jsonl` holds exactly one `rering`, no `health` and no `escalation`, and its time is within
  2 minutes of `s4-unsettled-at.txt`.
- Its `deadline` equals `${TURN_SECOND}`, the `turn.ended` time, not the item time + `item_outcome_wait_min`.
- When the record was seeded, the run log says `seeded`; delete the seeded `inbox.item` and `turn.ended`
  lines in Cleanup and run this scenario again once 9.19 is built.

## Cleanup

- [ ] Restore `factory.toml` from `$RUN_DIR/evidence/factory.toml.before`, commit and push it to `main`, then
  `celestia stop` and start the court again  
- [ ] Close the scenario Escalation issues on the scratch repo with a comment naming this case  
- [ ] Remove a seeded `turn.ended` line and the seeded `inbox.item` line only if they were seeded; keep a
  real one  
- [ ] Stop the court with `"$CELESTIA" stop`; copy every file above into `$RUN_DIR/evidence/`; stop the VM
  with `tart-box stop`; record the result in the Story spec  
