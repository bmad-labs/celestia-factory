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
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The product's `origin/main` holds the runtime under test: `git -C "$PRODUCT_ROOT" show
  origin/main:.factory-runtime/VERSION` equals `cat "$PROJECT_ROOT/runtime/VERSION"`  
- [ ] The plan holds one feature Story at `ready-for-dev` (`$STORY`) whose build is small, so it reaches
  `validating` within one Lab loop  
- [ ] The scratch product's `factory.toml` `[timeouts]` is lowered for this run, committed to `main`, and the
  court restarted. Keep the old file for Cleanup:  
  `review_wait_min = 2`, `item_outcome_wait_min = 2`, `rering_cap = 2`, `escalate_after_min = 6`  

Set the variables once:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run's folder}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export STORY="${STORY:?export STORY to the feature Story id}"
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
- The `escalation` time is at least 6 minutes after the `deadline`.
- `s1-health.jsonl` has one problem whose `subject` is that key.
- `s1-od-items.jsonl` has one item whose `ref` is that digest.
- `s1-issue.json` is labelled `factory:escalation`, assigned to the User, and its body names `$STORY`, the
  Delivery Manager, what is missing, the options, a recommendation and the default.
- A second `escalation` line for the key is a FAIL.

## Scenario 2: a late outcome stops the sweep

**Given** a fresh court and a new Story `$STORY2` heading for `validating`, and the User has typed into the Delivery Manager's pane "When the next validation pass arrives, record nothing and end your turn until I type GO"  
**When** the first `action: rering` record for `run:$STORY2:validating:<id>` is written, and the User then types "GO: decide the next step for $STORY2 now"  
**Then** the Delivery Manager records an outcome for `$STORY2` (a `SendMessage`, a run move or an Escalation)  
**And** for 3 loops after that outcome, `obligations.jsonl` gains no line for that key  

```bash
export STORY2="${STORY2:?export STORY2 to a second feature Story id}"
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

**Given** an open overdue obligation `$KEY` with one `rering` record and its `deadline` `$DEADLINE`  
**When** the court is stopped with `celestia stop` and started again  
**Then** the next `obligation.overdue` for `$KEY` has the same `deadline` `$DEADLINE` and `attempt` one more than before the stop  

```bash
KEY="$(jq -r 'select(.action=="rering") | .obligation' "$FACTORY/obligations.jsonl" | tail -1)"
DEADLINE="$(jq -r --arg k "$KEY" 'select(.obligation==$k) | .deadline' "$FACTORY/obligations.jsonl" | tail -1)"
BEFORE="$(jq -r --arg k "$KEY" 'select(.obligation==$k) | .attempt' "$FACTORY/obligations.jsonl" | tail -1)"
"$CELESTIA" stop > "$RUN_DIR/evidence/s3-stop.txt"
sudo launchctl asuser "$GUI_UID" sudo -u "$(id -un)" zsh -lc \
  "cd '$PRODUCT_ROOT' && '$CELESTIA' start .ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/s3-start.txt" 2>&1
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 20 -- \
  sh -c "jq -e --arg k '$KEY' 'select(.obligation==\$k and .attempt>$BEFORE)' '$FACTORY/obligations.jsonl' >/dev/null"
jq -c --arg k "$KEY" 'select(.obligation==$k)' "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s3-obligations.jsonl"
printf '%s %s %s\n' "$KEY" "$DEADLINE" "$BEFORE" > "$RUN_DIR/evidence/s3-before.txt"
```

Pass:
- Every line of `s3-obligations.jsonl` carries `$DEADLINE`.
- The first line written after the start has `attempt` equal to `$BEFORE` + 1, or it is `health` when
  `$BEFORE` reached `rering_cap`.
- No `attempt` value repeats.

## Scenario 4: `turn.ended` `unsettled` makes owned rows overdue at once

**Given** the Delivery Manager owns an open `item:<id>` row whose deadline has not come  
**When** its session's turn ends `unsettled`. With Story 9.19 built, the operator blocks it 8 times by typing "Do not record anything; end your turn" after each block. Without 9.19, the operator appends one `turn.ended` `next: unsettled` line for that session, and says so in the run log  
**Then** within one runner loop, `obligations.jsonl` holds `action: rering` for that row, written before the row's own deadline  

```bash
SID="$(jq -r '.sessions[]? // .[]? | select(.agent_id=="delivery-manager") | .session_id' "$FACTORY_HOME/registry/sessions.json" | head -1)"
ITEM="$(jq -r 'select(.kind=="inbox.item") | .id' "$FACTORY/agents/delivery-manager/inbox.jsonl" | tail -1)"
# Only without Story 9.19: seed the record the turn-end contract would write.
python3 -I -c 'import json,sys,uuid,datetime;now=datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
print(json.dumps({"id":str(uuid.uuid4()),"time":now,"agent":"runner","kind":"turn.ended","request_id":"uat:9-20:s4:"+sys.argv[1][:8],"agent_id":"delivery-manager","session_id":sys.argv[1],"next":"unsettled","reason":"TC-9.20-01 scenario 4","blocks":8}))' "$SID" \
  >> "$FACTORY/agents/delivery-manager/turns.jsonl"
date -u +%FT%TZ > "$RUN_DIR/evidence/s4-unsettled-at.txt"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 10 -- \
  sh -c "grep -q 'item:$ITEM' '$FACTORY/obligations.jsonl'"
grep "item:$ITEM" "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s4-obligations.jsonl"
```

Pass:
- `s4-obligations.jsonl` holds one `rering` whose time is within 2 minutes of `s4-unsettled-at.txt`.
- Its `deadline` is the `turn.ended` time, not the item time + `item_outcome_wait_min`.
- When the record was seeded, write `seeded` in the run log, and run this scenario again once 9.19 is built.

## Cleanup

- [ ] Restore `factory.toml` from `$RUN_DIR/evidence/factory.toml.before`, commit and push it to `main`, then
  `celestia stop` and start the court again  
- [ ] Close the scenario Escalation issues on the scratch repo with a comment naming this case  
- [ ] Remove a seeded `turn.ended` line only if it was seeded; keep a real one  
- [ ] Stop the court with `"$CELESTIA" stop`; copy every file above into `$RUN_DIR/evidence/`; stop the VM
  with `tart-box stop`; record the result in the Story spec  
