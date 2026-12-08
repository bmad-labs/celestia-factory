# TC-9.28-01: A lost Claude login pauses the Factory and asks once

Proves Story 9.28 on one live court: when the Factory's own Claude Code login is gone and a turn fails with
`authentication_failed`, the runner pauses waking and dispatch, writes one `claude-login` health problem, opens
one Escalation that says to run `celestia login`, and `celestia status` names the lost login in its first line;
after the User's `celestia login --code`, the pause ends, the Escalation closes with a comment, and the court
resumes with no restart.

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, the Factory home at `$FACTORY_HOME`. The login removed is the
**guest's Factory login only**: the credential of the Factory config folder `$FACTORY_HOME/claude` in the
guest's own keychain. The User's host keychain and the guest's default `~/.claude` login are never touched.
Every `celestia` and `claude auth` call runs in the guest GUI session (`sudo launchctl asuser 501 sudo -u admin
zsh -lc '…'`), because an SSH shell cannot read that keychain.

**Harness gate**: Control YES for scenarios 1-2: the agent logs the Factory config folder out and types one
line into a pane. Scenario 3 needs the User: the sign-in at the printed URL is a browser step with the User's
own account. The agent prints the URL and runs `celestia login --code` only with the code the User gives, or
the User runs it with `!`. Observation YES: `celestia auth`, `celestia status`, `control.json`, the health
digest, `escalations.jsonl`, the GitHub issue, and the runner log.

**Priority**: High.

**Design ref**: `epics.md:2851-2868`; AD-13 "Lost login" (`ARCHITECTURE-SPINE.md:395`); AD-25;
`designs/05-claude-code-integration/hooks.md:38`; `designs/01-project-structure/modules.md:151`;
`designs/02-factory-records/P_HEALTH.schema.json:37`; spec
`spec-9-28-a-lost-claude-login-pauses-the-factory-and-asks-once.md`.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is up`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The deployed runtime holds Story 9.28: `grep -c "authentication_failed" "$FACTORY_HOME"/runtime/*/celestia/modules/metering/usecases/handle_rate_limit_usecase.py` prints at least `1`  
- [ ] The 9.28 pre-build probe is recorded in the spec  
- [ ] The court runs and is logged in: `gui "$CELESTIA" auth` prints `Claude Code is logged in`  
- [ ] The User is at the keyboard for scenario 3  

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run folder}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export CLAUDE_BIN="${CLAUDE_BIN:-$HOME/.celestia/tools/claude/2.1.308/claude}"
export REPO=bmad-labs/celestia-factory-test
gui() { sudo launchctl asuser 501 sudo -u admin zsh -lc "cd '$PRODUCT_ROOT' && $*"; }
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | grep -F "$1" | head -1 | cut -d' ' -f1; }
say() { p="$(pane_of "$1")"; tmux -L celestia send-keys -t "$p" -l "$2"; tmux -L celestia send-keys -t "$p" Enter; }
name_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }
```

## Scenario 1: a lost login pauses the Factory and asks once

**Given** a running court whose Factory config folder is logged out with `CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CLAUDE_BIN" auth logout`  
**When** the User types `Reply with one word.` into the Architect pane, so one turn runs and fails  
**Then** within 2 minutes `control.json` says `paused` with the reason `Claude Code is not logged in; run \`celestia login\`.`  
**And** exactly one `escalation.opened` by `runner` with a request id that starts `runner:claude-login:` exists, its GitHub issue says to run `celestia login`, and the next health digest has exactly one `claude-login` problem  

```bash
START="$(date -u +%Y-%m-%dT%H:%M:%S)"
gui "CLAUDE_CONFIG_DIR='$FACTORY_HOME/claude' '$CLAUDE_BIN' auth logout" > "$RUN_DIR/evidence/s1-logout.txt" 2>&1
gui "'$CELESTIA' auth" > "$RUN_DIR/evidence/s1-auth.txt"
say "$(name_of architect)" "Reply with one word."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 120 5 -- \
  sh -c "jq -e '.paused == true' '$FACTORY/control.json' >/dev/null"
cp "$FACTORY/control.json" "$RUN_DIR/evidence/s1-control.json"
say "$(name_of po)" "Reply with one word."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- \
  sh -c "jq -e --arg s '$START' 'select(.time > \$s and .kind == \"health.digest\")' '$FACTORY/health.jsonl' >/dev/null"
jq -c --arg s "$START" 'select(.time > $s and .kind == "escalation.opened" and (.request_id | startswith("runner:claude-login:")))' \
  "$FACTORY/escalations.jsonl" > "$RUN_DIR/evidence/s1-escalations.jsonl"
jq -c --arg s "$START" 'select(.time > $s and .kind == "health.digest")' "$FACTORY/health.jsonl" | tail -1 \
  > "$RUN_DIR/evidence/s1-digest.json"
gh issue view "$(jq -r .issue "$RUN_DIR/evidence/s1-escalations.jsonl" | head -1)" -R "$REPO" --json body,assignees \
  > "$RUN_DIR/evidence/s1-issue.json"
grep "authentication_failed" "$FACTORY_HOME/logs/runner.err.log" | tail -5 > "$RUN_DIR/evidence/s1-runner-log.txt"
```

**Pass when**: `s1-auth.txt` says not logged in; `s1-control.json` is paused with the login reason;
`s1-escalations.jsonl` has exactly one line although two turns failed; `s1-issue.json` body names
`celestia login`; `s1-digest.json` has exactly one problem with `check` `claude-login`.

## Scenario 2: `celestia status` names the lost login first

**Given** the Factory paused for the lost login  
**When** the User runs `celestia status`  
**Then** its first line starts `Paused.` and names `celestia login`  

```bash
gui "'$CELESTIA' status" > "$RUN_DIR/evidence/s2-status.txt"
head -1 "$RUN_DIR/evidence/s2-status.txt" > "$RUN_DIR/evidence/s2-first-line.txt"
```

**Pass when**: `s2-first-line.txt` starts `Paused.` and holds `celestia login`.

## Scenario 3: the User logs in and the court resumes (needs the User)

**Given** the Factory paused for the lost login, and the User at the keyboard  
**When** the agent runs `celestia login` and shows the User the printed URL, the User signs in and gets a code, and `celestia login --code <code>` runs (by the User with `!`, or by the agent with the code the User gave)  
**Then** within one runner tick `control.json` is no longer paused, and the `claude-login` Escalation issue is closed with a comment that the login is back  
**And** the next User line in the Architect pane gets an answer, and `registry/sessions.json` shows the same `session_id` for every Agent as before scenario 1 (no restart)  

```bash
jq -c '[.. | objects | select(.session_id? != null) | {agent_id, session_id}]' "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/s3-sessions-before.json"
gui "'$CELESTIA' login" > "$RUN_DIR/evidence/s3-login-start.txt"
# User step: open the URL in s3-login-start.txt, sign in, then run celestia login --code <code> in the GUI session.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 900 10 -- \
  sh -c "jq -e '.paused == false' '$FACTORY/control.json' >/dev/null"
gui "'$CELESTIA' auth" > "$RUN_DIR/evidence/s3-auth.txt"
gh issue view "$(jq -r .issue "$RUN_DIR/evidence/s1-escalations.jsonl" | head -1)" -R "$REPO" --json state,comments \
  > "$RUN_DIR/evidence/s3-issue.json"
say "$(name_of architect)" "Reply with one word."
jq -c '[.. | objects | select(.session_id? != null) | {agent_id, session_id}]' "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/s3-sessions-after.json"
```

**Pass when**: `s3-auth.txt` says logged in; `control.json` is not paused; `s3-issue.json` `state` is `CLOSED`
with a comment that names the login; the Architect transcript holds an answer after the line;
`s3-sessions-before.json` equals `s3-sessions-after.json`. The URL and the code are never copied into
`evidence/`: keep `s3-login-start.txt` out of the host copy, or redact its URL line.

## Cleanup

- [ ] If scenario 3 did not run, the court stays paused: the User logs in with `celestia login` before the next run  
- [ ] Remove or redact `s3-login-start.txt` (it holds the sign-in URL)  
- [ ] Copy every other evidence file to the host before any host-to-guest sync; record the result in `spec-9-28`'s `## Verification`  
- [ ] Stop the court with `celestia stop` in the GUI session; stop the VM with `tart-box stop`; record the result only after `tart-box status` says `factory-lab is off`  
