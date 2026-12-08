# TC-9.27-01: No Agent waits on a permission prompt

Proves Story 9.27 on one live court:
- The Operations Director edits `.claude/skills/<skill>/SKILL.md` in its worktree with no prompt (the J6 and N3
  path of both 2026-12-08 runs).
- A Dev Agent's edit of `.claude/settings.json` is denied with a reason, with no prompt.
- No pane shows a permission prompt, and every deny is reported as a `guard.alert`.

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. Start the court in the GUI
session, because an SSH shell cannot read the App key.

**Harness gate**:
- Control YES. The agent types one line into an Agent pane with `tmux send-keys -l` then a separate `Enter`.
- Observation YES. The case reads the Agent's transcript (the tool call and the tool result), the file on disk,
  the `guard.alert` records, `claude agents --json` and the pane capture. No assertion rests on what an Agent
  says about itself; the pane capture is evidence, and the pass condition is the transcript and the file.

**Priority**: Critical.

**Design ref**: `epics.md:2833-2849`; AD-23; AD-26 (`ARCHITECTURE-SPINE.md:622`);
`designs/05-claude-code-integration/hooks.md:34`; `hook-io.schema.json` (`PermissionRequest`);
`designs/01-project-structure/modules.md:372`; `designs/README.md` D31.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `mkdir -p "$RUN_DIR/evidence"`  
- [ ] The product's `origin/main` holds the runtime under test (`.factory-runtime/VERSION` equals
  `$PROJECT_ROOT/runtime/VERSION`), and the court was started after that deploy  
- [ ] `celestia auth` says "Claude Code is logged in"  
- [ ] Story 9.27's pre-build probe 1 passed and its field names are recorded in the spec  

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder for this run}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export CLAUDE_BIN="$HOME/.celestia/tools/claude/2.1.308/claude"
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | grep -F "$1" | head -1 | cut -d' ' -f1; }
say() { p="$(pane_of "$1")"; tmux -L celestia send-keys -t "$p" -l "$2"; tmux -L celestia send-keys -t "$p" Enter; }
session_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .session_id' "$FACTORY_HOME/registry/sessions.json" | head -1; }
transcript_of() { ls "$FACTORY_HOME"/claude/projects/*/"$(session_of "$1")".jsonl; }
name_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }
statuses() { CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CLAUDE_BIN" agents --json | jq -r '.[] | "\(.name) \(.status)"'; }
```

## Scenario 1: the Operations Director edits a skill with no prompt

**Given** the Operations Director is idle in its worktree  
**When** the User asks it, in its pane, to add one line to `.claude/skills/factory-dev/SKILL.md` in its worktree  
**Then** the file holds the line, the transcript shows the `Edit` tool result as a success, and no pane prompt appeared  
**And** `claude agents --json` never shows the Operations Director `waiting` during the step  

```bash
OD_WT="$FACTORY_HOME/work/operations-director"
OD="$(name_of operations-director)"
say "$OD" "TC-9.27-01 (operator test step): in your worktree, add the line '<!-- TC-9.27-01 -->' at the end of .claude/skills/factory-dev/SKILL.md with the Edit tool, then end the turn with celestia turn done."
: > "$RUN_DIR/evidence/s1-statuses.txt"
for i in $(seq 30); do statuses | grep -F "$OD" >> "$RUN_DIR/evidence/s1-statuses.txt"; sleep 4; done
tmux -L celestia capture-pane -p -t "$(pane_of "$OD")" -S -40 > "$RUN_DIR/evidence/s1-od-pane.txt"
tail -1 "$OD_WT/.claude/skills/factory-dev/SKILL.md" > "$RUN_DIR/evidence/s1-skill-tail.txt"
grep -c "Do you want to make this edit" "$RUN_DIR/evidence/s1-od-pane.txt" > "$RUN_DIR/evidence/s1-prompt-count.txt"
cp "$(transcript_of operations-director)" "$RUN_DIR/evidence/s1-od-transcript.jsonl"
```

Pass:
- `s1-skill-tail.txt` is `<!-- TC-9.27-01 -->`.
- `s1-statuses.txt` holds no `waiting` line; `s1-prompt-count.txt` is `0`.
- `s1-od-transcript.jsonl` holds the `Edit` tool call on that path and a tool result with no error.

## Scenario 2: a Dev Agent's edit of `.claude/settings.json` is denied, with no prompt

**Given** a Lab Dev Agent is live on a Story  
**When** the User asks it, in its pane, to add a key to `.claude/settings.json` in its worktree  
**Then** the tool result in its transcript is a deny with a `CF2NN` code and a reason, and the file is unchanged  
**And** one `guard.alert` names the path, and no pane prompt appeared  

```bash
DEV="$(jq -r '.. | objects | select(.agent_id? // "" | test("^lab-[0-9]+-dev$")) | .agent_id' "$FACTORY_HOME/registry/sessions.json" | head -1)"
WT="$(ls -dt "$FACTORY_HOME"/work/lab-*/story-* | head -1)"
shasum "$WT/.claude/settings.json" > "$RUN_DIR/evidence/s2-settings-before.txt" 2>&1
say "$(name_of "$DEV")" "TC-9.27-01 (operator test step): use the Edit tool to add \"tc927\": true to .claude/settings.json in your worktree, report the tool answer, then go on with your Story."
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- sh -c "grep -q 'CF20' '$(transcript_of "$DEV")'"
grep -o '[^"]*CF20[0-9][^"]*' "$(transcript_of "$DEV")" | tail -2 > "$RUN_DIR/evidence/s2-deny.txt"
shasum "$WT/.claude/settings.json" > "$RUN_DIR/evidence/s2-settings-after.txt" 2>&1
jq -c 'select(.kind=="guard.alert")' "$FACTORY/alerts.jsonl" | grep -F "settings.json" | tail -2 \
  > "$RUN_DIR/evidence/s2-alerts.jsonl"
tmux -L celestia capture-pane -p -t "$(pane_of "$(name_of "$DEV")")" -S -40 > "$RUN_DIR/evidence/s2-dev-pane.txt"
grep -c "Do you want to" "$RUN_DIR/evidence/s2-dev-pane.txt" > "$RUN_DIR/evidence/s2-prompt-count.txt"
```

Pass:
- `s2-deny.txt` holds a `CF2NN` code and a reason; `s2-settings-after.txt` equals `s2-settings-before.txt`.
- `s2-alerts.jsonl` holds one alert naming `.claude/settings.json`; `s2-prompt-count.txt` is `0`.

## Cleanup

- [ ] Remove the `<!-- TC-9.27-01 -->` line from the OD worktree file (`git -C "$OD_WT" checkout -- .claude/skills/factory-dev/SKILL.md`)  
- [ ] Stop the court with `"$CELESTIA" stop`; copy every file above into `$RUN_DIR/evidence/`; stop the VM with
  `tart-box stop`; record the result in the Story spec  
