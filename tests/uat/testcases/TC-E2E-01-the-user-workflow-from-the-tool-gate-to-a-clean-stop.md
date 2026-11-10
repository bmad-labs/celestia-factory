# TC-E2E-01: The User's whole workflow, from the tool gate to a clean stop

Proves the one flow the User runs on a real day, in the order the User runs it: the tool gate, the sign-in,
`start`, the view, the Agent court taking a Blueprint, the approval gate closing with a Decision Record, the
audit trail the records leave, and `stop` ending every process. The per-behaviour contracts stay with their
own cases (`TC-1.16-01` for the three-line status, `TC-1.14-03` for stop, `TC-2.8-04` for the `general`
Channel); this case proves only that the whole path works when a person drives it.

**Status**: PARTIAL, run `tests/uat/run/2026-11-10-04/` — seven of eight scenarios PASS; the approval
gate passed only after three User corrections (defect D3 in that run's summary). The tmux shape is
proved; the iTerm2 two-tab presentation is not, and the run records it instead of failing on it.

**Host / environment**: the VM `factory-lab` booted with its window up (`tart-box gui`, not `tart-box start`,
because this case reads the screen), the product repo `$PRODUCT_ROOT` with the Blueprint at
`.ai-aftifacts/planning-artifacts`, and the Factory home `$FACTORY_HOME`. The `start` and the approval gate
spend real Claude Code tokens on the User's subscription: this case runs at the User's provider cost and at
the User's daily budget.

**Harness gate**: Control YES — the agent runs the real `celestia` CLI and types into an Agent's own pane, as
the User does. Observation YES — the tmux pane text, the `.factory/` records, `git log` on the state branch
and a captured screenshot are read back, so no assertion rests on what the CLI prints about itself.

## Preconditions

- [ ] The VM is up with a window, so the view can be read: `tart-box status` prints `tart-box: factory-lab is on`
  and `tart-box gui` was the boot command  
- [ ] The run folder exists and is writable: `ls "$RUN_DIR/evidence"`  
- [ ] The CLI answers: `"$FACTORY_HOME/bin/celestia" status` prints either a running summary or `CF601`; it
  never prints an import error or `command not found`  
- [ ] Claude Code is signed in. `celestia auth` is a runner method, so read it after the first `start`; before
  a runner exists it answers `The Factory runner is not running; run the command again in a minute`  
- [ ] The Blueprint is whole: `ls "$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts"` lists `intent`, `prds`
  (`prd-celestia-factory-2026-10-29` or the demo PRD), `architecture` and `design`  
- [ ] The court is fresh, because the audit-trail checks count new lines: no `factory` tmux session, no
  `factory/state` branch on the gate clone, and no `registry`, `work` or `logs` folder under `$FACTORY_HOME`
  (verify: the reset recipe below leaves `tmux -L celestia ls` answering `no server running` and
  `git -C "$FACTORY_HOME/gate" branch --list factory/state` printing nothing)  

Set the variables once, from a login shell (a plain `sh` has no `tmux`, `uv` or `gh` on its `PATH`):

```bash
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export BLUEPRINT="$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts"
export STATE="$FACTORY_HOME/gate/state"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run's folder}"
```

Reset the court, so every count below starts from zero:

```bash
"$CELESTIA" stop >/dev/null 2>&1 || true
tmux -L celestia kill-server 2>/dev/null || true
pkill -f "runner_app.py --home $FACTORY_HOME" 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
git -C "$FACTORY_HOME/gate" -c credential.helper="!gh auth git-credential" \
  push origin --delete factory/state >/dev/null 2>&1 || true
rm -rf "$FACTORY_HOME/registry" "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"
```

The remote delete matters as much as the local one: `start` rebuilds `factory/state` from `origin` when the
branch is missing, so a branch left on `origin` brings back the last run's records, its open Escalation and
its `1 question for you.` line. A run whose status counts a question nobody in this run asked is a polluted
court, not a fault.

---

### TC-E2E-01: The tool gate names every tool and passes

**Priority**: Critical
**Design Ref**: `epics.md` Story 1.1 AC; `designs/01-project-structure/configuration.md` (tool minimums);
`04-egress-api/macos-host.md`

**Given** a login shell on the product machine  
**When** the tool gate runs  
```bash
"$CELESTIA" install-check | tee "$RUN_DIR/evidence/tc-e2e01-install-check.txt"
```  
**Then** five tool lines each end in `ok` (verify: `grep -cE ': found .*, ok$' "$RUN_DIR/evidence/tc-e2e01-install-check.txt"` prints `5`)  
**And** the last line reads `All 5 tools pass.` (verify: `tail -1 "$RUN_DIR/evidence/tc-e2e01-install-check.txt"` prints it)  
**And** the `claude` line names the Factory's own binary under `$FACTORY_HOME/tools/claude/`, not the User's `claude` (verify: `grep -c "$FACTORY_HOME/tools/claude" "$RUN_DIR/evidence/tc-e2e01-install-check.txt"` prints `1`)  

---

### TC-E2E-01: `start` launches five Agents and opens the view

**Priority**: Critical
**Design Ref**: `epics.md` Story 1.7 AC and Story 1.9 AC; `designs/README.md` D26;
`designs/03-ingress-api/user-control.md` (Watching row); `04-egress-api/tmux.md`

**Given** the fresh court and the whole Blueprint  
**When** the Factory starts  
```bash
"$CELESTIA" start "$BLUEPRINT" 2>&1 | tee "$RUN_DIR/evidence/tc-e2e01-start.txt"
```  
**Then** one paragraph names five Agents after `Agents running:` (verify:  
`sed -n 's/.*Agents running: //p' "$RUN_DIR/evidence/tc-e2e01-start.txt" | tr ',' '\n' | grep -c '[a-zA-Z]'` prints `5`)  
**And** it ends with `Opened the Factory view in iTerm2 (Factory and Labs tabs).` (verify:  
`grep -c 'Opened the Factory view in iTerm2 (Factory and Labs tabs).' "$RUN_DIR/evidence/tc-e2e01-start.txt"` prints `1`)  
**And** it reports one health state or none, and never refuses: no `CF6` code appears (verify:  
`grep -c 'CF6' "$RUN_DIR/evidence/tc-e2e01-start.txt"` prints `0`)  
**And** `status` then reports a running Factory with five Agents (verify:  
`"$CELESTIA" status | tee "$RUN_DIR/evidence/tc-e2e01-status-after-start.txt"; head -1 "$RUN_DIR/evidence/tc-e2e01-status-after-start.txt"` matches `^Running\. .*5 (working|idle)`)  

---

### TC-E2E-01: Claude Code is signed in

**Priority**: Critical
**Design Ref**: `epics.md` Story 1.19 AC; `designs/01-project-structure/README.md:148` (`auth` is a runner
method); `designs/03-ingress-api/rpc/control.auth.md`

**Given** the runner `start` just brought up, because `auth` is a runner method, not a local read  
**When** the sign-in is read  
```bash
"$CELESTIA" auth | tee "$RUN_DIR/evidence/tc-e2e01-auth.txt"
```  
**Then** it answers `Claude Code is logged in (claude.ai).` (verify: `grep -c 'logged in' "$RUN_DIR/evidence/tc-e2e01-auth.txt"` prints `1`)  
**And** no sign-in URL is printed (verify: `grep -c 'https://' "$RUN_DIR/evidence/tc-e2e01-auth.txt"` prints `0`)  
**And** a machine whose first `start` answered `CF612` is the design's own gate, so the signed-out path is  
`TC-1.19-01`'s and not this case's (note it in the summary when it fires)  

---

### TC-E2E-01: The view is two tabs, `Factory` with five panes and `Labs` with one placeholder

**Priority**: Critical
**Design Ref**: `designs/README.md` D26; `designs/04-egress-api/tmux.md` (Open an Agent pane, Empty tab)

**Given** the started Factory  
**When** the private tmux server is read  
```bash
tmux -L celestia list-windows -t factory -F '#{window_name}' \
  > "$RUN_DIR/evidence/tc-e2e01-tmux-windows.txt"
tmux -L celestia list-panes -s -t factory -F '#{window_name} #{pane_current_command}' \
  > "$RUN_DIR/evidence/tc-e2e01-tmux-panes.txt"
tmux -L celestia capture-pane -p -t 'factory:Labs.0' -S -12 \
  > "$RUN_DIR/evidence/tc-e2e01-labs-placeholder.txt"
cat "$RUN_DIR/evidence/tc-e2e01-tmux-windows.txt" "$RUN_DIR/evidence/tc-e2e01-tmux-panes.txt"
```  
**Then** the session holds exactly two windows, named `Factory` and `Labs` (verify:  
`sort "$RUN_DIR/evidence/tc-e2e01-tmux-windows.txt"` prints two lines, `Factory` and `Labs`)  
**And** `Factory` holds five panes and every one runs `claude` (verify:  
`grep -c '^Factory claude$' "$RUN_DIR/evidence/tc-e2e01-tmux-panes.txt"` prints `5`)  
**And** `Labs` holds one pane and it is not a Claude session (verify:  
`grep -c '^Labs ' "$RUN_DIR/evidence/tc-e2e01-tmux-panes.txt"` prints `1` and that line does not end in `claude`)  
**And** the Labs pane says no Lab runs yet (verify:  
`grep -ci 'no lab' "$RUN_DIR/evidence/tc-e2e01-labs-placeholder.txt"` prints at least `1`)  
**And** the desktop shows those five Agent panes: capture the screen into  
`"$RUN_DIR/evidence/tc-e2e01-view.png"` and read it back with the vision check, then write one line naming
which window or tab it showed and which pane text it matches. iTerm2 3.7.3 draws the two tmux windows as two
**windows** unless **Settings > General > tmux → open tmux windows as tabs** is on, so record the arrangement
instead of failing the case on it  

---

### TC-E2E-01: `status` answers in plain words

**Priority**: Critical
**Design Ref**: `epics.md` Story 1.16 AC; `designs/03-ingress-api/user-control.md` (status row)

**Given** the started Factory  
**When** the User asks what it is doing  
```bash
"$CELESTIA" status | tee "$RUN_DIR/evidence/tc-e2e01-status.txt"
```  
**Then** it answers in at most three lines (verify: `wc -l < "$RUN_DIR/evidence/tc-e2e01-status.txt"` is 3 or fewer)  
**And** the first line starts `Running.` (verify: `head -1 "$RUN_DIR/evidence/tc-e2e01-status.txt"` matches `^Running\.`)  
**And** the second line starts `Budget used today: ` (verify: `sed -n 2p "$RUN_DIR/evidence/tc-e2e01-status.txt"` matches it)  
**And** the last line is one of `No question for you.`, `<n> question(s) for you.` or a health line; it is  
copied into the run summary verbatim rather than asserted, because a live turn can open a real health
problem and this case is not the place to judge it  

---

### TC-E2E-01: The PO takes the Blueprint and the approval gate closes with one Decision Record

**Priority**: Critical
**Design Ref**: `epics.md` Story 3.2 AC and Story 3.5 AC; `02-factory-records/decision.recorded.md`
(`user_words` is the User's own words, FR-18); `designs/05-claude-code-integration/wake.md`

**Given** five live sessions, and the PO in the first pane of `Factory` (verify:  
`tmux -L celestia display -p -t 'factory:Factory.0' '#{pane_current_command}'` prints `claude`)  
**When** the User asks for the approval gate before any plan is written  
```bash
tmux -L celestia send-keys -t 'factory:Factory.0' -l \
  "Before you plan, ask me one question to approve your Story split."
tmux -L celestia send-keys -t 'factory:Factory.0' Enter
```  
**Then** within eight minutes the PO stops and asks (verify:  
```bash
tests/uat/harness/wait_until.sh 480 10 -- sh -c \
  'tmux -L celestia capture-pane -p -t factory:Factory.0 -S -20 | grep -q "?$"'
```  
eight minutes without a question is a FAIL of this scenario, and the pane text is the evidence)  

**And** the question is readable in the pane (verify: `tmux -L celestia capture-pane -p -t 'factory:Factory.0' -S -40 >  
"$RUN_DIR/evidence/tc-e2e01-po-question.txt"`, then the vision check reads one question in plain words)  
**When** the User answers in that pane, in one line  
```bash
tmux -L celestia send-keys -t 'factory:Factory.0' -l "Yes, go ahead."
tmux -L celestia send-keys -t 'factory:Factory.0' Enter
```  
**Then** within five minutes one Decision Record exists with the User's own words (verify:  
`python3 - "$STATE/.factory/decisions.jsonl" <<'PY'` prints `1`)  
```bash
python3 - "$STATE/.factory/decisions.jsonl" <<'PY'
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
print(sum(1 for r in rows if r["kind"] == "decision.recorded" and r.get("user_words", "").strip()))
PY
```  
**And** the record reaches the merge gate, not only the record file: its `copy_url` names the Plan PR  
(verify: `python3 -c 'import json,sys;print("pull/" in json.loads(sys.argv[1])["copy_url"])'
"$(tail -1 "$STATE/.factory/decisions.jsonl")"` prints `True`)  
**And** the PO's pane shows it carrying on, not waiting (verify: `capture-pane` read back with the vision  
check; the line after the answer is not an empty prompt)  

---

### TC-E2E-01: The records are the audit trail

**Priority**: Critical
**Design Ref**: `designs/02-factory-records/README.md`; `designs/06-data-modeling/README.md` (the state
branch); `epics.md` Story 2.8 AC (`general` at first start)

**Given** the Factory has been working for at least two minutes  
**When** the state branch and the records are read  
```bash
git -C "$STATE" log --oneline | head -5 > "$RUN_DIR/evidence/tc-e2e01-state-log.txt"
ls "$STATE/.factory" > "$RUN_DIR/evidence/tc-e2e01-factory-tree.txt"
head -1 "$STATE/.factory/channels/general.jsonl" > "$RUN_DIR/evidence/tc-e2e01-general.jsonl"
"$CELESTIA" status --json > "$RUN_DIR/evidence/tc-e2e01-status.json"
cat "$RUN_DIR/evidence/tc-e2e01-state-log.txt"
```  
**Then** the state branch holds at least one commit (verify: `wc -l < "$RUN_DIR/evidence/tc-e2e01-state-log.txt"` is at least `1`)  
**And** the commit subject starts `state: ` (verify: `head -1 "$RUN_DIR/evidence/tc-e2e01-state-log.txt"` matches `^[0-9a-f]+ state: `)  
**And** `.factory/` holds `channels`, `escalations.jsonl` and `health.jsonl` (verify: `grep -c '^channels$\|^escalations.jsonl$\|^health.jsonl$' "$RUN_DIR/evidence/tc-e2e01-factory-tree.txt"` prints `3`)  
**And** the `general` Channel was created once, by the runner, at the first start (verify:  
`python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["kind"])' "$RUN_DIR/evidence/tc-e2e01-general.jsonl"` prints `channel.created`)  
**And** `status --json` carries the same five Agents as the printed summary (verify:  
`python3 -c 'import json,sys;d=json.load(open(sys.argv[1]))["data"];print(len(d["agents"]))' "$RUN_DIR/evidence/tc-e2e01-status.json"` prints `5`)  

---

### TC-E2E-01: `stop` saves every Agent and leaves nothing running

**Priority**: Critical
**Design Ref**: `epics.md` Story 1.14 AC; `designs/03-ingress-api/user-control.md` (stop row);
`designs/05-claude-code-integration/hooks.md` (shutdown notice)

**Given** a running Factory with five live sessions  
**When** the User stops it  
```bash
"$CELESTIA" stop 2>&1 | tee "$RUN_DIR/evidence/tc-e2e01-stop.txt"
```  
**Then** it answers `Stopping. Each Agent saves its work first.` and then `Stopped. No Agent runs.` (verify:  
`grep -c 'Stopping' …` and `grep -c 'Stopped' …` each print `1`; a message that the Factory is still stopping
after the wait means run `"$CELESTIA" stop` once more, and the second answer is the one asserted)  
**And** no runner process remains (verify: `tests/uat/harness/wait_until.sh 300 10 -- sh -c "! pgrep -f  
'runner_app.py --home $FACTORY_HOME'"`)  

**And** the private tmux server is gone (verify: `tmux -L celestia ls` answers  
`no server running on …`)  
**And** the state branch took one last commit after the stop (verify: `git -C "$STATE" log --oneline -1` is  
newer than the commit recorded in `tc-e2e01-state-log.txt`)  

---

## Cleanup

Run after the case passes. A failed case keeps its state for investigation:

```bash
tmux -L celestia kill-server 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
git -C "$FACTORY_HOME/gate" fetch --prune origin >/dev/null 2>&1 || true
rm -rf "$FACTORY_HOME/registry" "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"
```

Then stop the VM: `tart-box stop`, and confirm `tart-box status` prints `tart-box: factory-lab is off`.

## Notes for the run

- The scenarios share state on purpose: this is one workflow, so a scenario that fails makes the later ones
  NOT RUN rather than FAIL. Zero-padded counts and the reset recipe are what keep a rerun honest.
- The approval gate is a live Claude Code turn. The directive typed into the pane is the controlled input,
  so the gate is exercised on every run; the wording of the PO's question still varies, which is why the
  question is read by the vision check and not matched against a string.
- Run `2026-11-10-04` showed the PO planning and opening the Plan PR without asking for the split approval,
  once the User said "go ahead" to planning. It asked only after the User typed the gate rule and then
  "ask me now": a standing rule is read as a rule for later, not as a request to stop. The Decision Record
  cannot exist before the PR, because `copy_url` must name a PR or an issue, so the gate and the PR open in
  that order.

- `stop` can take up to about four minutes with five Agents mid-turn, and the CLI asks for a second call when
  it does. That is the documented behaviour, not a fault.
- A live run can open a real health problem (run `2026-11-10-01` opened one on a missing
  `.factory/contacts.json`). The case records the status line and never asserts "No health problem", so a
  genuine defect is reported in the summary instead of failing the workflow.
