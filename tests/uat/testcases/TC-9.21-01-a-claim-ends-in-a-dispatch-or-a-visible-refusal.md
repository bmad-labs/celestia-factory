# TC-9.21-01: A claim ends in a dispatch or a visible refusal

Proves Story 9.21 on one live court:
- A `claimed` run with no `building` move rings the Delivery Manager after `claim_wait_min` (J2).
- A claim whose dispatch a live Dev on another Story refused is parked by the runner, naming the holder (J3).
- `celestia request sync-staging` names both heads after a Plan merge, and the first claim is not `CF411` (J5).
- A repo with no plan rings the PO after `plan_wait_min` (N6).
- An inbox item answered with `pr open` closes on the owner's registry outcome mark (A3).

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. Start the court in the GUI
session. The court spends real Claude Code tokens.

**Harness gate**:
- Control YES. The agent drives the real court, types lines into an Agent pane with `tmux send-keys -l` then a
  separate `Enter`, and resets the scratch repo with the journey fixture.
- Observation YES. The case reads `obligations.jsonl`, the run state logs, the Agent inbox logs,
  `requests.jsonl`, `registry/sessions.json` and the Agent transcripts. No assertion rests on what an Agent says.

**Why this case is deterministic**: scenario 4 runs first, from the journey reset, before any plan exists;
scenario 3 uses the Plan merge that follows; scenarios 1, 2 and 5 use the Stories of that plan. Every wait
polls a record fact with `tests/uat/harness/wait_until.sh`.

**Priority**: Critical.

**Design ref**: `epics.md:2712-2739`; AD-6 (`ARCHITECTURE-SPINE.md:340`); AD-26;
`designs/09-story-pipeline/obligations.md:20`, `:26`, `:43-44`; `designs/README.md:187` and D31;
`configuration.md` (`claim_wait_min`, `plan_wait_min`).

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `mkdir -p "$RUN_DIR/evidence"`  
- [ ] The scratch repo is at the journey reset (`tests/uat/run/2026-12-08-02/fixture/setup.sh`, User-approved),
  with the runtime under test installed, and the court **not started yet**  
- [ ] The product's `factory.toml` `[timeouts]` is lowered for this run (keep the old file for Cleanup):
  `claim_wait_min = 3`, `plan_wait_min = 4`, `item_outcome_wait_min = 3`, `rering_cap = 2`  
- [ ] `celestia auth` says "Claude Code is logged in"  

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder for this run}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export GUI_UID="${GUI_UID:?export GUI_UID to the guest GUI user id}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | grep -F "$1" | head -1 | cut -d' ' -f1; }
say() { p="$(pane_of "$1")"; tmux -L celestia send-keys -t "$p" -l "$2"; tmux -L celestia send-keys -t "$p" Enter; }
name_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }
cp "$PRODUCT_ROOT/.factory-runtime/config/factory.toml" "$RUN_DIR/evidence/factory.toml.before"
sudo launchctl asuser "$GUI_UID" sudo -u "$(id -un)" zsh -lc \
  "cd '$PRODUCT_ROOT' && '$CELESTIA' start .ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/start.txt" 2>&1
date -u +%FT%TZ > "$RUN_DIR/evidence/start-at.txt"
```

## Scenario 4 (first): no plan rings the PO

**Given** a court with no `factory-plan.yaml` at `staging`'s head and no push to a `plan/` branch  
**When** `plan_wait_min` passes after the PO's session start with no Plan branch push  
**Then** `obligations.jsonl` holds `action: rering` for `plan:<repo>` with owner `po`, and the PO's inbox holds the ring `notice`  
**And** if the PO pushes a `plan/` branch before the deadline, the row never rings and the scenario is recorded as "settled before the deadline"  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 15 -- sh -c "\
  jq -e 'select((.obligation // \"\") | startswith(\"plan:\"))' '$FACTORY/obligations.jsonl' >/dev/null 2>&1 || \
  jq -e 'select(.kind==\"branch.pushed\" and (.branch|startswith(\"plan/\")))' '$FACTORY/pushes.jsonl' >/dev/null 2>&1"
jq -c 'select((.obligation // "") | startswith("plan:"))' "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s4-plan-rows.jsonl"
jq -c 'select(.kind=="branch.pushed" and (.branch|startswith("plan/")))' "$FACTORY/pushes.jsonl" > "$RUN_DIR/evidence/s4-plan-pushes.jsonl"
jq -c 'select(.item=="notice")' "$FACTORY/agents/po/inbox.jsonl" | tail -3 > "$RUN_DIR/evidence/s4-po-notices.jsonl"
```

Pass: either `s4-plan-rows.jsonl` holds one `rering` with owner `po` and a deadline `plan_wait_min` after the PO's
`session.started`, and `s4-po-notices.jsonl` holds its ring; or `s4-plan-pushes.jsonl` is earlier than that
deadline and `s4-plan-rows.jsonl` is empty. Then act as the User on the Plan PR ("yes").

## Scenario 3: the sync answer names both heads after a Plan merge

**Given** the Plan PR merged to `staging`  
**When** the operator, as a test step, asks the Delivery Manager to run `celestia request sync-staging`  
**Then** the `request.done` answer names the `main` head and the `staging` head, and the first claim after the merge has no `CF411` refusal  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1800 15 -- \
  sh -c "gh pr list -R '$PRODUCT_REPO' --state merged --json headRefName --jq '.[].headRefName' | grep -q '^plan/'"
say "$(name_of delivery-manager)" "TC-9.21-01 (operator test step): run celestia request sync-staging once and report its answer."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- \
  sh -c "jq -e 'select(.kind==\"request.done\" and .action==\"sync-staging\")' '$FACTORY/requests.jsonl' >/dev/null"
jq -c 'select(.kind=="request.done" and .action=="sync-staging")' "$FACTORY/requests.jsonl" | tail -1 > "$RUN_DIR/evidence/s3-sync-answer.jsonl"
jq -c 'select(.kind=="request.refused" and (.code // .message // "" | tostring | test("CF411")))' "$FACTORY/requests.jsonl" \
  > "$RUN_DIR/evidence/s3-cf411.jsonl"
```

Pass: `s3-sync-answer.jsonl` names both `main` and `staging` with a short SHA each; `s3-cf411.jsonl` is empty.

## Scenario 1: a claim with no `building` move rings the DM

**Given** a feature Story claimed whose dispatch does not start a build (its Lab's Dev pane is killed right after the claim)  
**When** `claim_wait_min` passes with no `building` move  
**Then** `obligations.jsonl` holds `action: rering` for `run:<story>:claimed:<id>`, owner `delivery-manager`  
**And** after `celestia stop` and a new start, the same key and deadline are derived (no second ring of attempt 1)  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1800 10 -- \
  sh -c "ls '$FACTORY'/runs/*/state.jsonl >/dev/null 2>&1 && cat '$FACTORY'/runs/*/state.jsonl | jq -e 'select(.to==\"claimed\")' >/dev/null"
STORY="$(cat "$FACTORY"/runs/*/state.jsonl | jq -r 'select(.to=="claimed") | .story_id' | tail -1)"
echo "$STORY" > "$RUN_DIR/evidence/s1-story.txt"
DEVPANE="$(tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | grep -i -v -E 'Nahida|Zhongli|Keeper|Neuvillette|Asmoday|Jean' | tail -1 | cut -d' ' -f1)"
[ -n "$DEVPANE" ] && tmux -L celestia kill-pane -t "$DEVPANE"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 15 -- \
  sh -c "jq -e --arg s '$STORY' 'select(.action==\"rering\" and (.obligation|startswith(\"run:\"+\$s+\":claimed:\")))' '$FACTORY/obligations.jsonl' >/dev/null"
jq -c --arg s "$STORY" 'select(.obligation|startswith("run:"+$s+":claimed:"))' "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s1-before-restart.jsonl"
"$CELESTIA" stop > "$RUN_DIR/evidence/s1-stop.txt" 2>&1
sudo launchctl asuser "$GUI_UID" sudo -u "$(id -un)" zsh -lc \
  "cd '$PRODUCT_ROOT' && '$CELESTIA' start .ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/s1-restart.txt" 2>&1
sleep 120
jq -c --arg s "$STORY" 'select(.obligation|startswith("run:"+$s+":claimed:"))' "$FACTORY/obligations.jsonl" > "$RUN_DIR/evidence/s1-after-restart.jsonl"
```

Pass: `s1-before-restart.jsonl` holds `rering` attempt 1 with owner `delivery-manager` and a deadline `claim_wait_min`
after the claim; `s1-after-restart.jsonl` holds the same key and deadline, and no second record with attempt 1.
If the Dev had already written `building` before the kill, record the attempt as NOT RUN and repeat on the next
claim. (The fixed `sleep 120` lets two loops run after the restart; it waits on no fact, so it never passes the case.)

## Scenario 2: a claim refused by another Story's live Dev is parked by the runner

**Given** the Lab's Dev Agent is live on Story A  
**When** the operator, as a test step, asks the Delivery Manager to claim the next Story B in the same Lab  
**Then** the run of B moves `claimed → parked` with `agent: runner` and a reason that names A, and the DM's inbox holds the park item  
**And** no `run.build-result` `blocked` record is written for B  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1800 10 -- \
  sh -c "cat '$FACTORY'/runs/*/state.jsonl | jq -e 'select(.to==\"building\")' >/dev/null"
A="$(cat "$FACTORY"/runs/*/state.jsonl | jq -r 'select(.to=="building") | .story_id' | tail -1)"
say "$(name_of delivery-manager)" "TC-9.21-01 (operator test step): claim the next ready Story in the same Lab now, while $A is still building, then report the answer."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 10 -- \
  sh -c "cat '$FACTORY'/runs/*/state.jsonl | jq -e 'select(.to==\"parked\" and .agent==\"runner\")' >/dev/null"
cat "$FACTORY"/runs/*/state.jsonl | jq -c 'select(.to=="parked" and .agent=="runner")' > "$RUN_DIR/evidence/s2-park.jsonl"
B="$(jq -r '.story_id' "$RUN_DIR/evidence/s2-park.jsonl" | head -1)"
cat "$FACTORY"/runs/"$B"/*.jsonl 2>/dev/null | jq -c 'select(.kind=="run.build-result")' > "$RUN_DIR/evidence/s2-b-results.jsonl"
jq -c --arg b "$B" 'select((.summary // "") | contains($b))' "$FACTORY/agents/delivery-manager/inbox.jsonl" | tail -2 \
  > "$RUN_DIR/evidence/s2-dm-items.jsonl"
```

Pass: `s2-park.jsonl` holds one runner park of B whose reason names A; `s2-b-results.jsonl` holds no `blocked`;
`s2-dm-items.jsonl` holds the item for the park.

## Scenario 5: an item answered by `pr open` closes on the outcome mark

**Given** an inbox item to a Dev Agent, acked, whose answer is `celestia pr open` (no `.factory` record)  
**When** `item_outcome_wait_min` passes  
**Then** no `rering` is written for that `item:` row, and the Dev's `last_outcome_at` in `registry/sessions.json` is after the ack  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1800 15 -- \
  sh -c "gh pr list -R '$PRODUCT_REPO' --state all --json headRefName --jq '.[].headRefName' | grep -q '^story/'"
DEV="$(jq -r '.. | objects | select(.agent_id? // "" | test("^lab-[0-9]+-dev$")) | .agent_id' "$FACTORY_HOME/registry/sessions.json" | head -1)"
jq -c --arg a "$DEV" '.. | objects | select(.agent_id? == $a) | {agent_id, last_outcome_at}' "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/s5-outcome-mark.json"
sleep 240
jq -c --arg a "$DEV" 'select(.action=="rering" and .owner==$a and (.obligation|startswith("item:")))' "$FACTORY/obligations.jsonl" \
  > "$RUN_DIR/evidence/s5-item-rings.jsonl"
```

Pass: `s5-outcome-mark.json` holds a `last_outcome_at`; `s5-item-rings.jsonl` holds no ring for an item the Dev
acked before that time. (The fixed `sleep 240` covers `item_outcome_wait_min` + one loop; the pass condition is
the absence of a ring, which a wait cannot poll for.)

## Cleanup

- [ ] Restore `factory.toml` from `$RUN_DIR/evidence/factory.toml.before`, commit and push it to `main` (User-approved scratch-repo write)  
- [ ] Close any Escalation the scenarios opened, with a comment naming this case  
- [ ] Stop the court with `"$CELESTIA" stop`; copy every file above into `$RUN_DIR/evidence/`; stop the VM with
  `tart-box stop`; record the result in the Story spec  
