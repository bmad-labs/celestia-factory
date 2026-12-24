# TC-9.23-01: One blocked or deaf session, one restart, one question

Proves Story 9.23 on one live court:
- Every Agent session runs with the feedback survey off.
- A session blocked on a pane prompt gets `blocked-session`, then a runner restart after
  `blocked_session_restart_min`, and the restarted Agent reads its inbox (J6).
- A session whose wakes stay unproven gets one `deaf-session` problem, then a runner restart (N2).
- At the restart limit, one Escalation opens for the owner, names every overdue row and the cause, and the
  User's answer reaches the owner as a `user-reply` item (N5).

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. Start the court in the GUI
session. The court spends real Claude Code tokens.

**Harness gate**:
- Control YES. The agent drives the real court and types into an Agent pane with `tmux send-keys -l` then a
  separate `Enter`. To make a session deaf it removes the session's doorbell hook target for the test only
  (see scenario 3) and restores it in Cleanup.
- Observation YES. The case reads `health.jsonl`, `registry/sessions.json`, the session logs
  (`sessions.jsonl` `end_reason`), `escalations.jsonl`, inbox logs, the process environment and the GitHub issue.
  Pane captures are evidence only.

**Priority**: Critical.

**Design ref**: `epics.md:2758-2779`; AD-1 (`ARCHITECTURE-SPINE.md:128`); AD-26;
`designs/09-story-pipeline/obligations.md` "The sweep" step 3 and "A session that cannot act";
`P_HEALTH.schema.json` (`blocked-session`, `deaf-session`); `configuration.md` (`deaf_wake_min`,
`blocked_session_restart_min`, `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY`); `designs/README.md` D31.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `mkdir -p "$RUN_DIR/evidence"`  
- [ ] The runtime under test is installed and the court was started after the deploy; `celestia auth` says
  "Claude Code is logged in"  
- [ ] Story 9.23's pre-build probes are recorded in its spec  
- [ ] The product's `factory.toml` `[timeouts]` is lowered for this run (keep the old file for Cleanup):
  `deaf_wake_min = 3`, `blocked_session_restart_min = 3`, `item_outcome_wait_min = 3`, `rering_cap = 1`,
  `escalate_after_min = 4`  
- [ ] Story 9.27 is **not** in this runtime, or its hook is disabled for scenario 2 only (scenario 2 needs a real
  pane prompt); otherwise mark scenario 2 NOT RUN and say why  

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder for this run}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export CLAUDE_BIN="$HOME/.celestia/tools/claude/2.1.308/claude"
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | grep -F "$1" | head -1 | cut -d' ' -f1; }
say() { p="$(pane_of "$1")"; tmux -L celestia send-keys -t "$p" -l "$2"; tmux -L celestia send-keys -t "$p" Enter; }
session_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .session_id' "$FACTORY_HOME/registry/sessions.json" | head -1; }
pid_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .pid' "$FACTORY_HOME/registry/sessions.json" | head -1; }
name_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }
```

## Scenario 1: every session runs with the survey off

**Given** the court is up  
**When** the environment of each Agent's `claude` process is read  
**Then** every one holds `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1`  

```bash
for a in po architect delivery-manager review-lead operations-director; do
  printf '%s ' "$a"; ps eww -p "$(pid_of "$a")" | tr ' ' '\n' | grep -c '^CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1$'
done > "$RUN_DIR/evidence/s1-survey-env.txt"
```

Pass: every line of `s1-survey-env.txt` ends in `1`.

## Scenario 2: a session blocked on a prompt is restarted

**Given** the Operations Director is idle and Story 9.27's hook is off for this scenario  
**When** the User asks it, in its pane, to edit `.claude/skills/factory-dev/SKILL.md`, so a permission prompt shows, and nobody answers  
**Then** one `blocked-session` problem names it, and after `blocked_session_restart_min` the runner restarts it (`session.ended` `end_reason: signal-restart`, same `session_id` resumed)  
**And** the resumed OD acks its waiting inbox items within one tick  

```bash
OD="$(name_of operations-director)"; SID="$(session_of operations-director)"
say "$OD" "TC-9.23-01 (operator test step): add the line '<!-- TC-9.23-01 -->' at the end of .claude/skills/factory-dev/SKILL.md in your worktree with the Edit tool."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- \
  sh -c "CLAUDE_CONFIG_DIR='$FACTORY_HOME/claude' '$CLAUDE_BIN' agents --json | jq -e '.[] | select(.name==\"$OD\" and .status==\"waiting\")' >/dev/null"
tmux -L celestia capture-pane -p -t "$(pane_of "$OD")" -S -30 > "$RUN_DIR/evidence/s2-od-pane-prompt.txt"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 15 -- \
  sh -c "grep -h '\"session.ended\"' '$FACTORY'/agents/operations-director/sessions.jsonl 2>/dev/null | grep -q signal-restart"
jq -c 'select(.problems[]?.check=="blocked-session")' "$FACTORY/health.jsonl" | tail -2 > "$RUN_DIR/evidence/s2-health.jsonl"
cp "$FACTORY/agents/operations-director/sessions.jsonl" "$RUN_DIR/evidence/s2-od-sessions.jsonl"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- \
  sh -c "[ \"\$(jq -s '[.[]|select(.kind==\"inbox.item\")]|length' '$FACTORY/agents/operations-director/inbox.jsonl')\" -le \"\$(jq -s '[.[]|select(.kind==\"inbox.acked\")]|length' '$FACTORY/agents/operations-director/inbox.jsonl')\" ]"
echo "$SID" > "$RUN_DIR/evidence/s2-session-before.txt"; session_of operations-director > "$RUN_DIR/evidence/s2-session-after.txt"
```

Pass: `s2-od-pane-prompt.txt` shows the prompt; `s2-health.jsonl` holds `blocked-session` for the OD;
`s2-od-sessions.jsonl` holds `end_reason: signal-restart` after the prompt time; `s2-session-after.txt` equals
`s2-session-before.txt` (resumed); the last wait returned (every item acked).

## Scenario 3: a deaf session gets one `deaf-session` problem and a restart

**Given** the Delivery Manager is idle, its bell file is renamed to `delivery-manager.bell.off` so the doorbell hook cannot fire, and one character sits in its prompt without `Enter` so the keys rung stays shut  
**When** the runner rings the DM for a new item and `deaf_wake_min` passes  
**Then** one `deaf-session` problem names the DM and its last proven wake  
**And** after `blocked_session_restart_min` the runner restarts the DM, which then acks the item  

```bash
DM="$(name_of delivery-manager)"
mv "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$FACTORY_HOME/registry/doorbell/delivery-manager.bell.off" 2>/dev/null || true
tmux -L celestia send-keys -t "$(pane_of "$DM")" -l "x"
say "$(name_of operations-director)" "TC-9.23-01 (operator test step): post one line to the Delivery Manager with celestia channel post (not SendMessage), so it gets one inbox item, then end your turn."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 15 -- \
  sh -c "jq -e 'select(.problems[]?.check==\"deaf-session\")' '$FACTORY/health.jsonl' >/dev/null"
jq -c 'select(.problems[]?.check=="deaf-session")' "$FACTORY/health.jsonl" > "$RUN_DIR/evidence/s3-health.jsonl"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 15 -- \
  sh -c "grep -h '\"session.ended\"' '$FACTORY'/agents/delivery-manager/sessions.jsonl | grep -q signal-restart"
cp "$FACTORY/agents/delivery-manager/sessions.jsonl" "$RUN_DIR/evidence/s3-dm-sessions.jsonl"
```

Pass: `s3-health.jsonl` names `delivery-manager` once per digest with its last proven wake id;
`s3-dm-sessions.jsonl` holds `end_reason: signal-restart` after the first `deaf-session` time. If the operator
cannot make the session deaf this way on this runtime (the bell path differs), record scenario 3 NOT RUN with the
reason; the unit tests of AC 2 stand.

## Scenario 4: one Escalation per owner at the restart limit

**Given** `rering_cap = 1`, so the limit is reached at the second stuck state  
**When** the Operations Director is blocked again as in scenario 2, with three items unacted in its inbox  
**Then** one `factory:escalation` issue opens for the OD, names all three overdue rows and the cause `blocked-session` in `Technical details`  
**And** the User's answer on that issue reaches the OD as one `user-reply` item that names the issue  

```bash
OD="$(name_of operations-director)"
say "$OD" "TC-9.23-01 (operator test step): add the line '<!-- TC-9.23-01 b -->' at the end of .claude/skills/factory-dev/SKILL.md in your worktree with the Edit tool."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 2400 20 -- \
  sh -c "jq -e 'select(.kind==\"escalation.opened\" and ((.question // \"\") + (.context // \"\") + (.details // \"\") | test(\"blocked-session\")))' '$FACTORY/escalations.jsonl' >/dev/null"
jq -c 'select(.kind=="escalation.opened")' "$FACTORY/escalations.jsonl" | tail -5 > "$RUN_DIR/evidence/s4-escalations.jsonl"
ISSUE="$(jq -r 'select((.question // "") + (.context // "") + (.details // "") | test("blocked-session")) | .issue' "$RUN_DIR/evidence/s4-escalations.jsonl" | tail -1)"
gh issue view "$ISSUE" -R "$PRODUCT_REPO" --json title,body > "$RUN_DIR/evidence/s4-issue.json"
gh issue comment "$ISSUE" -R "$PRODUCT_REPO" --body "TC-9.23-01: keep ringing." > /dev/null
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- \
  sh -c "jq -e 'select(.item==\"user-reply\" and (.summary|test(\"issue $ISSUE\")))' '$FACTORY/agents/operations-director/inbox.jsonl' >/dev/null"
jq -c 'select(.item=="user-reply")' "$FACTORY/agents/operations-director/inbox.jsonl" | tail -1 > "$RUN_DIR/evidence/s4-reply-item.jsonl"
```

Pass: exactly one escalation in `s4-escalations.jsonl` names the OD and `blocked-session`; `s4-issue.json` lists
every overdue row of the OD; `s4-reply-item.jsonl` is addressed to `operations-director` and names the issue.

## Cleanup

- [ ] Rename `delivery-manager.bell.off` back, clear the DM prompt (`tmux send-keys -t <dm pane> BSpace`)  
- [ ] Undo the OD worktree edits: `git -C "$FACTORY_HOME/work/operations-director" checkout -- .claude/skills/factory-dev/SKILL.md`  
- [ ] Restore `factory.toml` from `$RUN_DIR/evidence/factory.toml.before`, commit and push it to `main` (User-approved scratch-repo write); re-enable Story 9.27's hook if it was disabled  
- [ ] Close the scenario Escalation issues with a comment naming this case  
- [ ] Stop the court with `"$CELESTIA" stop`; copy every file above into `$RUN_DIR/evidence/`; stop the VM with
  `tart-box stop`; record the result in the Story spec  
