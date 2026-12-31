# TC-um-01: The User understands a Factory question with no Factory knowledge

Proves `.ai-aftifacts/implementation-artifacts/spec-clear-user-messages.md` on one live court: an Escalation
has the shared layout and renders on GitHub, a text with a record id or without a required field opens no
issue, and the runner's question about a late Agent uses names, jobs and the message itself.

**Status**: PASS 2026-12-31 for the body of scenario 1 and for scenario 2, on the `gh` stand-in (VM, run `tests/uat/run/2026-12-31-03/`). **NOT RUN**: the page on GitHub, because the browser of the guest has no GitHub sign-in, and scenario 3.

**Host / environment**: the VM `factory-lab`, its scratch product `/Users/admin/uat/celestia-factory-test`
(its GitHub origin is the scratch repo, never the User's product repo), its Factory home and the `celestia`
CLI shim. The host is not the test bed.

**Harness gate**: Control FULL — the agent starts the court, types into a pane with `tmux send-keys -l`, and
answers on the scratch issue with `gh`. Observation FULL — the case reads the issue body from GitHub, the
rendered page in the guest browser through `cua-vm`, and the records in the state worktree. The printed CLI
answer is evidence only. The page needs `tart-box gui`; a headless boot shows no window.

**Priority**: Critical.

**Design ref**: `04-egress-api/github.md` "Text the User reads"; `03-ingress-api/rpc/agent.escalation.open.md`;
`02-factory-records/escalation.opened.md`; `09-story-pipeline/obligations.md`; FR-17, FR-20; AD-26.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo, owner/name}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] The VM is up with its window: `tart-box gui`, then `tart-box status` reports `factory-lab is on`  
- [ ] The guest checkout and the deployed runtime hold this change  
- [ ] The court runs, and the Delivery Manager and the Operations Director are `idle`  
- [ ] `$FACTORY_HOME/registry/runtime.json` is kept; the case never deletes it  

---

### Scenario 1: an Agent's question has the shared layout

**Priority**: Critical

**Given** the example call in `## Ask the User` of the Delivery Manager's skill  
**When** the operator asks the Delivery Manager to run that call, with the `request_id` `delivery-manager:escalation:um-01`  
**Then** `escalations.jsonl` holds one `escalation.opened` with `work`, `steps`, `current_step`, `option_effects` and `recommended_option`  
**And** the issue body has these parts in this order: question, reply table, reason, default, picture, work, problem, `Technical details`  
**And** the page on GitHub draws the picture with the third step marked, draws the table, and shows `Technical details` closed  
**And** the deadline in the visible part is in the time zone of the guest  

```bash
jq -c 'select(.request_id=="delivery-manager:escalation:um-01")' "$FACTORY/escalations.jsonl" \
  > "$RUN_DIR/evidence/um01-s1-record.jsonl"
ISSUE="$(jq -r .issue "$RUN_DIR/evidence/um01-s1-record.jsonl")"
gh issue view "$ISSUE" -R "$PRODUCT_REPO" --json title,body --jq .body > "$RUN_DIR/evidence/um01-s1-body.md"
```

Save the `cua-vm` screenshot of the issue page as `evidence/um01-s1-page.png`, and write one line that says
what it shows.

---

### Scenario 2: a wrong text opens no issue

**Priority**: Critical

**Given** the number of open Escalations in `escalations.jsonl`  
**When** the Delivery Manager runs the call of scenario 1 with a new `request_id` and without `work`  
**And** it runs the call again with a new `request_id` and a record id in `context`  
**Then** the first answer is `CF101` and names `work`  
**And** the second answer is `CF101`, quotes the id and says to describe the thing in words  
**And** `escalations.jsonl` and the scratch repo hold no new Escalation  

Read both answers from the Delivery Manager's transcript under `$FACTORY_HOME/claude/projects/`, and copy
those lines to `evidence/um01-s2-answers.jsonl`.

---

### Scenario 3: the runner asks about a late Agent in plain words

**Priority**: Critical

**Given** `item_outcome_wait_min = 1` and `rering_cap = 1` in the product's `factory.toml`, and a message from the Operations Director to the Delivery Manager that holds a record id  
**When** the Delivery Manager acks the message and does no work until the runner asks the User  
**Then** one issue names both Agents with their jobs and quotes the message without the id  
**And** no record id, SHA, UTC time or Agent id is outside `Technical details`  
**And** the answer `1` on that issue reaches the Delivery Manager as one `user-reply` item  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1200 20 -- \
  sh -c "jq -e 'select(.kind==\"escalation.opened\" and (.request_id|startswith(\"runner:obligation:owner:delivery-manager:\")))' '$FACTORY/escalations.jsonl' >/dev/null"
ISSUE="$(jq -r 'select(.kind=="escalation.opened" and (.request_id|startswith("runner:obligation:owner:delivery-manager:"))) | .issue' \
  "$FACTORY/escalations.jsonl" | tail -1)"
gh issue view "$ISSUE" -R "$PRODUCT_REPO" --json body --jq .body > "$RUN_DIR/evidence/um01-s3-body.md"
sed '/<details>/,/<\/details>/d; s/<!--.*-->//' "$RUN_DIR/evidence/um01-s3-body.md" > "$RUN_DIR/evidence/um01-s3-visible.md"
grep -cE '[0-9a-f]{8}-[0-9a-f]{4}-|[0-9]{4}-[0-9]{2}-[0-9]{2}T|\b[0-9a-f]{12,40}\b|lab-[0-9]+-(dev|validator)|delivery-manager|operations-director' \
  "$RUN_DIR/evidence/um01-s3-visible.md" > "$RUN_DIR/evidence/um01-s3-ids.txt" || true
gh issue comment "$ISSUE" -R "$PRODUCT_REPO" --body "1" > /dev/null
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- \
  sh -c "jq -e 'select(.item==\"user-reply\" and (.summary|test(\"issue $ISSUE\")))' '$FACTORY/agents/delivery-manager/inbox.jsonl' >/dev/null"
```

**Pass when**: `um01-s3-ids.txt` reads `0`, and the `user-reply` item exists.

## Cleanup

- [ ] Put back `item_outcome_wait_min` and `rering_cap` in `factory.toml`  
- [ ] Close the scratch issues of this case  
- [ ] Copy `$RUN_DIR` to the host before any host-to-guest sync  
- [ ] Stop the VM with `tart-box stop`; write the result only after `tart-box status` says `factory-lab is off`  
