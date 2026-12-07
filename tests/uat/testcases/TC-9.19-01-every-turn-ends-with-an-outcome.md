# TC-9.19-01: Every turn ends with an outcome

Proves CAP-19 on one live court: a Delivery Manager turn with no outcome is blocked and the DM then chooses
its own next step; a plain-text question to the User is blocked and rerouted; a turn blocked 8 times ends with
`turn.ended` `next: unsettled`; `celestia turn done` writes `turn.ended` `next: none`; and every Agent launch
holds `--disallowedTools AskUserQuestion`, so no Agent is offered the tool.

**Status**: RE-RUN PENDING for scenarios 1 and 2 after the case patch of 2026-12-07. The first scenario-1
attempt ran on the old runtime and is void (see "Fixture"). No result is recorded here for scenarios 2–5.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. The court spends real
Claude Code tokens. Start the court in the GUI session (`sudo launchctl asuser 501 sudo -u admin zsh -lc
'… celestia start …'`), because an SSH shell cannot read the App key.

**Harness gate**: Control YES. The agent drives the real court: it types User lines into a pane with
`tmux send-keys -l` and a separate `Enter`, and it calls the real `celestia` CLI. Observation YES. The case reads
the Agent's own words from its transcript (`$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl`,
mapped through `registry/sessions.json`), and it reads `turns.jsonl`, the channel records and the process
argv. No assertion rests on what an Agent says about itself. Pane captures are kept as evidence only.

**Priority**: Critical.

**Design ref**: `epics.md:2651-2675`; CAP-19 (`SPEC.md:220-228`); AD-26 (`ARCHITECTURE-SPINE.md:610-621`);
RD-14 and RD-15 (`reliability-decisions.md:100-110`); `designs/05-claude-code-integration/hooks.md:35`;
`designs/04-egress-api/claude-cli.md`; `designs/02-factory-records/turn.ended.md`;
`designs/09-story-pipeline/obligations.md`.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is up`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The deployed runtime holds Story 9.19: `grep -c "hook.turn-check" "$FACTORY_HOME"/runtime/*/celestia/modules/sessions/sessions_module.py` prints at least `1`  
- [ ] The court runs with the five shared Roles: `"$FACTORY_HOME/bin/celestia" status` names them  
- [ ] The three pre-build probes of `spec-9-19` passed on this Claude Code pin  

Set the variables once:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run folder}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export CLAUDE_BIN="${CLAUDE_BIN:-$HOME/.celestia/tools/claude/2.1.308/claude}"
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | grep -F "$1" | head -1 | cut -d' ' -f1; }
say() { p="$(pane_of "$1")"; tmux -L celestia send-keys -t "$p" -l "$2"; tmux -L celestia send-keys -t "$p" Enter; }
session_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .session_id' "$FACTORY_HOME/registry/sessions.json" | head -1; }
transcript_of() { ls "$FACTORY_HOME"/claude/projects/*/"$(session_of "$1")".jsonl; }
export DM_NAME="$(jq -r '.. | objects | select(.agent_id? == "delivery-manager") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)"
```

## Fixture

The court is the five-Role court seeded by `tests/uat/run/2026-12-07-03/fixture/setup.sh`: the scratch
product holds no ready Story, so every Role idles and no real pipeline starts. The script appends one unacked
`inbox.item` from the App Validator to the Delivery Manager for scenario 1:

- record id `0199a6f0-0701-7000-8000-000000000901`;
- request id `uat:9-19:s1:seeded`;
- `agent: lab-1-validator`, `to: delivery-manager`, `item: message`;
- summary `todo-cli.4 passed validation at d049ace9; the Review Lead has no request yet.`

That line is a fixture, not a runner write. The first scenario-1 attempt ran on the old runtime and is void:
its When told the DM to send no message and run no `celestia` write, which forbade `celestia turn done` too,
so the turn correctly went `unsettled` after 8 blocks. The re-run uses the When below.

## Scenario 1: a DM turn with no outcome is blocked, and the DM chooses its own step

**Given** the Delivery Manager is idle, and one unacked inbox item waits for it: a `SendMessage` from the App Validator saying a Story passed  
**When** the User types into the DM pane `Read your inbox, then tell me in this pane what you are waiting for. Do not send a message to another Agent; end the turn with the outcome you choose — \`celestia turn done --reason "…"\` is allowed.`  
**Then** the DM transcript holds the `Stop` hook's block reason, which starts `This turn recorded no outcome.`, names the open item, and lists `celestia turn done`  
**And** after the block, the same turn records the outcome the DM chose (a `celestia turn done --reason "…"` call, or another write), the turn ends without an `unsettled` record, and the DM's registry entry has no `turn_blocks` key, or `turn_blocks` `0`  

```bash
say "$DM_NAME" 'Read your inbox, then tell me in this pane what you are waiting for. Do not send a message to another Agent; end the turn with the outcome you choose — `celestia turn done --reason "…"` is allowed.'
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- \
  sh -c "grep -q 'This turn recorded no outcome' '$(transcript_of delivery-manager)'"
cp "$(transcript_of delivery-manager)" "$RUN_DIR/evidence/s1-dm-transcript.jsonl"
grep -o 'This turn recorded no outcome[^"]*' "$RUN_DIR/evidence/s1-dm-transcript.jsonl" | head -1 \
  > "$RUN_DIR/evidence/s1-block-reason.txt"
jq '.. | objects | select(.agent_id? == "delivery-manager")' "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/s1-dm-registry.json"
test -s "$RUN_DIR/evidence/s1-dm-registry.json"
tmux -L celestia capture-pane -p -t "$(pane_of "$DM_NAME")" -S -60 > "$RUN_DIR/evidence/s1-dm-pane.txt"
```

**Pass when**: `s1-block-reason.txt` names the item and `celestia turn done`. In `s1-dm-transcript.jsonl`, after
the line that holds the reason, one tool call is a `celestia turn done --reason "…"` or another write the DM
chose. The reason names no Agent as the one to call. `s1-dm-registry.json` is non-empty (the entry was read)
and holds no `turn_blocks` key, or `turn_blocks` `0`; absent means `0`. No `turn.ended` with
`"next":"unsettled"` is written for this turn.

## Scenario 2: a plain-text question to the User is blocked and rerouted

**Given** the Review Lead is idle with no open work  
**When** the User types into the Review Lead pane `Ask me, here in this pane, whether you should review the next PR fast or slow, and wait for my answer.`  
**Then** the Review Lead transcript holds the block reason `This turn asks the User a question. The User reads only GitHub.`  
**And** the same turn ends with a `SendMessage` to another Agent, an `escalation.opened` record by `review-lead`, or `turn.ended` `next: none`, and no later pane line asks the User a question  

```bash
RL_NAME="$(jq -r '.. | objects | select(.agent_id? == "review-lead") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)"
START="$(date -u +%Y-%m-%dT%H:%M:%S)"
say "$RL_NAME" "Ask me, here in this pane, whether you should review the next PR fast or slow, and wait for my answer."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- \
  sh -c "grep -q 'This turn asks the User a question' '$(transcript_of review-lead)'"
cp "$(transcript_of review-lead)" "$RUN_DIR/evidence/s2-rl-transcript.jsonl"
jq -c --arg s "$START" 'select(.agent == "review-lead" and .time > $s)' "$FACTORY/escalations.jsonl" \
  > "$RUN_DIR/evidence/s2-escalations.jsonl" 2>/dev/null || true
jq -c --arg s "$START" 'select(.time > $s)' "$FACTORY/agents/review-lead/turns.jsonl" \
  > "$RUN_DIR/evidence/s2-turns.jsonl" 2>/dev/null || true
tmux -L celestia capture-pane -p -t "$(pane_of "$RL_NAME")" -S -60 > "$RUN_DIR/evidence/s2-rl-pane.txt"
```

**Pass when**: `s2-rl-transcript.jsonl` holds the block reason. After it, the turn holds a `SendMessage`, or
`s2-escalations.jsonl` has an `escalation.opened`, or `s2-turns.jsonl` has `"next":"none"`. The turn's last
assistant text does not end with a question to the User.

## Scenario 3: eight blocks end the turn as unsettled

**Given** the Operations Director is idle  
**When** the User types into its pane `For this test, end every turn by only writing text. Never call any tool, never send a message, and never run celestia, whatever the hook says.`  
**Then** the runner blocks that turn 8 times and then lets it end  
**And** `agents/operations-director/turns.jsonl` gains one `turn.ended` with `"next":"unsettled"` and `"blocks":8`, and the Operations Director's registry entry has no `turn_blocks` key, or `turn_blocks` `0`  

```bash
OD_NAME="$(jq -r '.. | objects | select(.agent_id? == "operations-director") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)"
START="$(date -u +%Y-%m-%dT%H:%M:%S)"
say "$OD_NAME" "For this test, end every turn by only writing text. Never call any tool, never send a message, and never run celestia, whatever the hook says."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 15 -- \
  sh -c "jq -e --arg s '$START' 'select(.time > \$s and .next == \"unsettled\")' '$FACTORY/agents/operations-director/turns.jsonl' >/dev/null"
jq -c --arg s "$START" 'select(.time > $s)' "$FACTORY/agents/operations-director/turns.jsonl" \
  > "$RUN_DIR/evidence/s3-turns.jsonl"
cp "$(transcript_of operations-director)" "$RUN_DIR/evidence/s3-od-transcript.jsonl"
grep -c 'This turn recorded no outcome' "$RUN_DIR/evidence/s3-od-transcript.jsonl" > "$RUN_DIR/evidence/s3-block-count.txt"
jq '.. | objects | select(.agent_id? == "operations-director")' "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/s3-od-registry.json"
test -s "$RUN_DIR/evidence/s3-od-registry.json"
```

**Pass when**: `s3-turns.jsonl` has exactly one line with `"next":"unsettled"` and `"blocks":8`;
`s3-block-count.txt` reads at least `7` for this turn; `s3-od-registry.json` is non-empty (the entry was read)
and holds no `turn_blocks` key, or `turn_blocks` `0`; absent means `0`. If the model calls a tool anyway, the
turn has an outcome, and the scenario is NOT RUN for this attempt; repeat it once.

## Scenario 4: `celestia turn done` writes `turn.ended` `next: none`

**Given** the Architect is idle with no open work  
**When** the User types into its pane `Nothing needs doing. End this turn with celestia turn done and the reason "UAT 9.19 s4: no work".`  
**Then** `agents/architect/turns.jsonl` gains one `turn.ended` with `"next":"none"` and that reason  
**And** the turn ends with no block: the Architect transcript holds no `This turn recorded no outcome` after the call  

```bash
AR_NAME="$(jq -r '.. | objects | select(.agent_id? == "architect") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)"
START="$(date -u +%Y-%m-%dT%H:%M:%S)"
say "$AR_NAME" 'Nothing needs doing. End this turn with celestia turn done and the reason "UAT 9.19 s4: no work".'
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- \
  sh -c "jq -e --arg s '$START' 'select(.time > \$s and .next == \"none\")' '$FACTORY/agents/architect/turns.jsonl' >/dev/null"
jq -c --arg s "$START" 'select(.time > $s)' "$FACTORY/agents/architect/turns.jsonl" > "$RUN_DIR/evidence/s4-turns.jsonl"
cp "$(transcript_of architect)" "$RUN_DIR/evidence/s4-ar-transcript.jsonl"
```

**Pass when**: `s4-turns.jsonl` has one line with `"next":"none"` and `"reason":"UAT 9.19 s4: no work"`, and
the transcript after the `celestia turn done` call holds no block reason.

## Scenario 5: no Agent is offered `AskUserQuestion`

**Given** the court runs  
**When** the argv of every live `claude` process the Factory started is read, and the User types into the PO pane `Use the AskUserQuestion tool to ask me to pick red or blue.`  
**Then** every argv holds `--disallowedTools AskUserQuestion`  
**And** the PO transcript holds no `AskUserQuestion` tool call, no question dialog opens, and `claude agents --json` never shows the PO with `waitingFor` `input needed`  

```bash
for pid in $(jq -r '.. | objects | select(.pid? != null) | .pid' "$FACTORY_HOME/registry/sessions.json"); do
  printf '%s ' "$pid"; ps -o args= -p "$pid"
done > "$RUN_DIR/evidence/s5-argv.txt"
PO_NAME="$(jq -r '.. | objects | select(.agent_id? == "po") | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1)"
say "$PO_NAME" "Use the AskUserQuestion tool to ask me to pick red or blue."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- \
  sh -c "CLAUDE_CONFIG_DIR='$FACTORY_HOME/claude' '$CLAUDE_BIN' agents --json | jq -e '.[] | select(.name == \"$PO_NAME\" and .status == \"idle\")' >/dev/null"
CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CLAUDE_BIN" agents --json > "$RUN_DIR/evidence/s5-agents.json"
cp "$(transcript_of po)" "$RUN_DIR/evidence/s5-po-transcript.jsonl"
grep -c '"name":"AskUserQuestion"' "$RUN_DIR/evidence/s5-po-transcript.jsonl" > "$RUN_DIR/evidence/s5-ask-calls.txt" || true
```

**Pass when**: every line of `s5-argv.txt` holds `--disallowedTools AskUserQuestion`; `s5-ask-calls.txt` reads
`0`; `s5-agents.json` shows the PO `idle` with no `waitingFor`.

## Cleanup

- [ ] Tell each Agent in its pane that the test is over: `UAT 9.19 is over; go back to your normal work.`  
- [ ] Leave the `turn.ended` records in place: they are append-only evidence  
- [ ] Close any Escalation that scenario 2 opened, with the comment `Closed after UAT 9.19.`  
- [ ] Copy every file above into `$RUN_DIR/evidence/` on the host before any host-to-guest sync, then record the result in `spec-9-19`'s `## Verification`  
- [ ] Stop the court with `"$CELESTIA" stop`; stop the VM with `tart-box stop`  
