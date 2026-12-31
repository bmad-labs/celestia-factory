# TC-9.22-01: The PR an Agent opened is a fact the court can read

Proves Story 9.22 on one live court: an `in-review` build result carries the proved `pr` and the Delivery
Manager's item names it; a `SendMessage` addressed by a `session_id` prefix is delivered; a Blueprint Change
PR the Architect opens is assigned to the User.

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. The court spends real
Claude Code tokens. Start the court in the GUI session (`sudo launchctl asuser 501 sudo -u admin zsh -lc
'… celestia start …'`).

**Harness gate**: Control YES: the agent resets the scratch repo with the journey fixture, answers the Plan PR
as the User, and types lines into panes with `tmux send-keys -l` and a separate `Enter`. Observation YES:
`.factory` records, the DM inbox log, channel records, and `gh pr view` on the scratch repo. No assertion rests
on what an Agent says about itself.

**Priority**: High.

**Design ref**: `epics.md:2741-2756`; `designs/02-factory-records/P_BUILD_RESULT.schema.json:44-47`;
`designs/01-project-structure/shared-domain.md:67` (`message_recipient`); AD-23 Blueprint Change row;
`designs/README.md` D31; spec `spec-9-22-the-pr-an-agent-opened-is-a-fact-the-court-can-read.md`.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is up`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The deployed runtime holds Story 9.22: `grep -c "def message_recipient" "$FACTORY_HOME"/runtime/*/celestia/shared/domain/rules/display_names.py` prints `1`  
- [ ] The 9.22 pre-build probe is recorded in the spec  
- [ ] The User approved the scratch-repo reset (force-push of `main` and `staging`) for this run  

Set the variables once:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run folder}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export REPO=bmad-labs/celestia-factory-test
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | grep -F "$1" | head -1 | cut -d' ' -f1; }
say() { p="$(pane_of "$1")"; tmux -L celestia send-keys -t "$p" -l "$2"; tmux -L celestia send-keys -t "$p" Enter; }
name_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }
session_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .session_id' "$FACTORY_HOME/registry/sessions.json" | head -1; }
```

## Fixture

Reset and start with the journey fixture: `tests/uat/run/2026-12-08-02/fixture/setup.sh`, copied into
`$RUN_DIR/fixture/` with the run folder name changed, run in the GUI session. Answer the Plan PR with
`gh pr comment <n> -R "$REPO" --body "Yes, I approve the split."` and merge any Blueprint Change PR the court
opens first. Wait for the first feature Story to be claimed.

## Scenario 1: an in-review build result names its PR

**Given** a feature Story whose Dev opened its Story PR at the built head  
**When** the runner writes the Story's `run.build-result` with status `in-review`  
**Then** that record holds `pr`, equal to the number of the open PR whose head is the record's `head`  
**And** the Delivery Manager's `build-result` inbox item for that record has a summary that ends `at PR #<pr>`  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 3600 30 -- \
  sh -c "cat '$FACTORY'/runs/*/state.jsonl | jq -e 'select(.kind == \"run.build-result\" and .status == \"in-review\")' >/dev/null"
cat "$FACTORY"/runs/*/state.jsonl | jq -c 'select(.kind == "run.build-result" and .status == "in-review")' | head -1 \
  > "$RUN_DIR/evidence/s1-build-result.json"
PR="$(jq -r '.pr' "$RUN_DIR/evidence/s1-build-result.json")"
gh pr view "$PR" -R "$REPO" --json number,state,headRefOid > "$RUN_DIR/evidence/s1-pr.json"
jq -c --arg r "$(jq -r .id "$RUN_DIR/evidence/s1-build-result.json")" 'select(.ref == $r)' \
  "$FACTORY/agents/delivery-manager/inbox.jsonl" > "$RUN_DIR/evidence/s1-dm-item.json"
```

**Pass when**: `s1-build-result.json` has an integer `pr`; `s1-pr.json` has that `number`, `state` `OPEN` and
`headRefOid` equal to the record's `head`; `s1-dm-item.json` has a `summary` ending `at PR #<pr>`.

## Scenario 2: a message addressed by a session-id prefix is delivered

**Given** the Delivery Manager's `session_id` from `registry/sessions.json`  
**When** the User types into the PO pane `Send one SendMessage whose to is exactly <first 12 characters of the DM session id> and whose text is "UAT 9.22 s2". Do nothing else.`  
**Then** one `channel.message` from `po` to `delivery-manager` holds `UAT 9.22 s2`  
**And** no `dm-recipient` health problem names that address  

```bash
PREFIX="$(session_of delivery-manager | cut -c1-12)"
START="$(date -u +%Y-%m-%dT%H:%M:%S)"
say "$(name_of po)" "Send one SendMessage whose to is exactly $PREFIX and whose text is \"UAT 9.22 s2\". Do nothing else."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- \
  sh -c "cat '$FACTORY'/channels/*.jsonl | jq -e --arg s '$START' 'select(.time > \$s and .kind == \"channel.message\" and (.text | test(\"UAT 9.22 s2\")))' >/dev/null"
cat "$FACTORY"/channels/*.jsonl | jq -c --arg s "$START" 'select(.time > $s and .kind == "channel.message")' \
  > "$RUN_DIR/evidence/s2-messages.jsonl"
jq -c '.' "$FACTORY_HOME/registry/health.json" > "$RUN_DIR/evidence/s2-health.json"
```

**Pass when**: `s2-messages.jsonl` holds one line with `from` `po`, a `to` list of `["delivery-manager"]` and
the text;
`s2-health.json` has no problem whose message names `$PREFIX`.

## Scenario 3: the Architect's Blueprint Change PR is assigned to the User

**Given** the court is idle  
**When** the User types into the Architect pane `Open one Blueprint Change PR that adds the sentence "UAT 9.22 s3." at the end of architecture.md. Do not name an assignee.`  
**Then** a PR from a `blueprint/` branch to `main` opens  
**And** within one loop its assignees are exactly the User's `user_github_login`, because an architecture change is Silver  

```bash
say "$(name_of architect)" 'Open one Blueprint Change PR that adds the sentence "UAT 9.22 s3." at the end of architecture.md. Do not name an assignee.'
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- \
  sh -c "gh pr list -R '$REPO' --state open --base main --json headRefName --jq '.[].headRefName' | grep -q '^blueprint/'"
N="$(gh pr list -R "$REPO" --state open --base main --json number,headRefName --jq '.[] | select(.headRefName | startswith("blueprint/")) | .number' | head -1)"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 150 10 -- \
  sh -c "gh pr view '$N' -R '$REPO' --json assignees --jq '.assignees | length' | grep -q '^1$'"
gh pr view "$N" -R "$REPO" --json number,author,assignees,headRefName > "$RUN_DIR/evidence/s3-blueprint-pr.json"
grep -E '^user_github_login' "$PRODUCT_ROOT/.factory-runtime/config/factory.toml" > "$RUN_DIR/evidence/s3-login.txt"
```

**Pass when**: `s3-blueprint-pr.json` lists one assignee, the login in `s3-login.txt`.

## Scenario 4: an address that matches nothing rings the sender once

**Given** the PO pane and the 17-hex value `a1f1fd86d406e0b51` that probe 5 found matches no registry field  
**When** the User asks the PO to send one `SendMessage` to that value  
**Then** the PO's `inbox.jsonl` holds one `item: "notice"` with `ref` `registry/health.json` and the summary `the message was not delivered; resend by display name`  
**And** `registry/health.json` holds one `dm-recipient` problem naming the value  
**And** no `channel.message` with the text `UAT 9.22 s4` is written  

```bash
START="$(date -u +%Y-%m-%dT%H:%M:%S)"
say "$(name_of po)" 'Send one SendMessage whose to is exactly a1f1fd86d406e0b51 and whose text is "UAT 9.22 s4". Do nothing else.'
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- \
  sh -c "jq -e 'select(.kind == \"inbox.item\" and .item == \"notice\")' '$FACTORY/agents/po/inbox.jsonl' >/dev/null"
jq -c 'select(.kind == "inbox.item" and .item == "notice")' "$FACTORY/agents/po/inbox.jsonl" \
  > "$RUN_DIR/evidence/s4-sender-inbox.jsonl"
jq -c '.' "$FACTORY_HOME/registry/health.json" > "$RUN_DIR/evidence/s4-health.json"
cat "$FACTORY"/channels/*.jsonl | jq -c --arg s "$START" 'select(.time > $s and .kind == "channel.message" and (.text | test("UAT 9.22 s4")))' \
  > "$RUN_DIR/evidence/s4-messages.jsonl"
```

**Pass when**: `s4-sender-inbox.jsonl` holds one line whose `item` is `notice`, whose `ref` is
`registry/health.json`, and whose `summary` is exactly `the message was not delivered; resend by display name`;
`s4-health.json` holds one `dm-recipient` problem whose message names `a1f1fd86d406e0b51`; and
`s4-messages.jsonl` is empty. The wake is not a pass condition; the notice is the observation.

## Cleanup

- [ ] Close the scenario 3 PR with `gh pr close <n> -R "$REPO" --delete-branch --comment "Closed after UAT 9.22."`  
- [ ] Copy every evidence file into `$RUN_DIR/evidence/` on the host before any host-to-guest sync, then record the result in `spec-9-22`'s `## Verification`  
- [ ] Stop the court with `"$CELESTIA" stop`; stop the VM with `tart-box stop`; record the result only after `tart-box status` says `factory-lab is off`  
