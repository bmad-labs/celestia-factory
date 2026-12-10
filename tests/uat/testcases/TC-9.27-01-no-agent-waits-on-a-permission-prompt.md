# TC-9.27-01: No Agent waits on a permission prompt

Proves Story 9.27 on one live court, and against the deployed hook process:
- The Operations Director edits `.claude/skills/<skill>/SKILL.md` in its worktree with no prompt (the J6 and N3
  path of both 2026-12-08 runs).
- A Dev Agent's edit of `.claude/settings.json` is denied with a reason, with no prompt.
- No pane shows a permission prompt, and every deny is reported as a `guard.alert`.

**Status**: NOT RUN.

**Story under test**: commit `0caf001f` (code `75ae38eb`) on
`story/9-27-no-agent-waits-on-a-permission-prompt`; base `c3955cc1`. The guest runtime must carry it: the
deployed `hook_app.py` holds `PERMISSION_REQUEST = "permission-request"` and a `_decide` branch for it, the
deployed `answer_permission_request_usecase.py` holds `permission_deny`, and every deployed
`.factory-runtime/settings/*.json` holds the `PermissionRequest` hook entry.

**Run folder**: `$RUN_DIR` is `$PROJECT_ROOT/tests/uat/run/2026-12-09-02/` for this round, and only this
case writes there. `RUN_DIR` may be exported to that path; it is never shared with another case.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. Start the court in the GUI
session, because an SSH shell cannot read the App key.

**Harness gate**:
- Control YES. The agent types one line into an Agent pane with `tmux send-keys -l` then a separate `Enter`,
  and runs the deployed `celestia-hook` and `celestia` binaries.
- Observation YES. The case reads the hook's own answer and exit code, the Agent's transcript (the tool call
  and the tool result), the file on disk, the `guard.alert` records, `claude agents --json` and the pane
  capture. No assertion rests on what an Agent says about itself; the pane capture is evidence, and the pass
  condition is the transcript and the file.
- Tools: `tmux`, `jq`, `grep`, `shasum`, the deployed `$FACTORY_HOME/bin/celestia-hook`, the pinned
  `$CLAUDE_BIN` (`agents --json`).
- Exit status is observed, not assumed: step 0 writes the hook's exit code beside its answer, and every wait
  returns 0 only on the fact it names (`wait_until`, `grep -q`, `jq -e`).

**Priority**: Critical.

**Design ref**: `epics.md:2833-2849`; AD-23; AD-26 (`ARCHITECTURE-SPINE.md:622`);
`designs/05-claude-code-integration/hooks.md:34`; `hook-io.schema.json` (`PermissionRequest`);
`designs/01-project-structure/modules.md:372`; `designs/README.md` D31.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `mkdir -p "$RUN_DIR/evidence"`  
- [ ] The product's `origin/main` holds the runtime under test (`.factory-runtime/VERSION` equals
  `$PROJECT_ROOT/runtime/VERSION`), and the court was started after that deploy  
- [ ] The deployed runtime is this Story's: `grep -q 'PERMISSION_REQUEST = "permission-request"'
  "$PRODUCT_ROOT/.factory-runtime/celestia/apps/hook_app.py"`, and
  `grep -L '"PermissionRequest"' "$PRODUCT_ROOT"/.factory-runtime/settings/*.json` prints nothing  
- [ ] `celestia auth` says "Claude Code is logged in"  
- [ ] The court is running with the shared Agents and a live Lab Dev Agent (`celestia status` says `Running`),
  and `$FACTORY_HOME/work/operations-director` exists  
- [ ] Story 9.27's pre-build probe 1 passed and its field names are recorded in the spec  

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder for this run}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export HOOK="$FACTORY_HOME/bin/celestia-hook"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export CLAUDE_BIN="$HOME/.celestia/tools/claude/2.1.308/claude"
pane_of() { tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | grep -F "$1" | head -1 | cut -d' ' -f1; }
say() { p="$(pane_of "$1")"; tmux -L celestia send-keys -t "$p" -l "$2"; tmux -L celestia send-keys -t "$p" Enter; }
session_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .session_id' "$FACTORY_HOME/registry/sessions.json" | head -1; }
transcript_of() { ls "$FACTORY_HOME"/claude/projects/*/"$(session_of "$1")".jsonl; }
name_of() { jq -r --arg a "$1" '.. | objects | select(.agent_id? == $a) | .display_name' "$FACTORY_HOME/registry/sessions.json" | head -1; }
```

## Step 0: the deployed hook answers a `PermissionRequest`, with an exit code

**Given** the Operations Director's worktree and the deployed runtime under test  
**When** the operator pipes one `PermissionRequest` to the deployed `celestia-hook` for an OD skill edit, then one for `.claude/settings.json`  
**Then** each answers a legal `PermissionRequest` decision and exits `0`: `allow` for the skill and `deny` with a `CF2NN` reason for the settings file  
**And** no prompt is involved, because this step calls the hook in the hook process, as Claude Code does  

```bash
OD_WT="$FACTORY_HOME/work/operations-director"
jq -n --arg cwd "$OD_WT" --arg path "$OD_WT/.claude/skills/factory-dev/SKILL.md" \
  '{session_id:"tc-927",cwd:$cwd,hook_event_name:"PermissionRequest",tool_name:"Edit",tool_input:{file_path:$path}}' \
  > "$RUN_DIR/evidence/s0-allow-input.json"
jq -n --arg cwd "$OD_WT" --arg path "$OD_WT/.claude/settings.json" \
  '{session_id:"tc-927",cwd:$cwd,hook_event_name:"PermissionRequest",tool_name:"Edit",tool_input:{file_path:$path}}' \
  > "$RUN_DIR/evidence/s0-deny-input.json"
for kind in allow deny; do
  FACTORY_HOME="$FACTORY_HOME" FACTORY_AGENT_ID=operations-director FACTORY_ROLE=operations-director \
    "$HOOK" permission-request < "$RUN_DIR/evidence/s0-$kind-input.json" \
    > "$RUN_DIR/evidence/s0-$kind-answer.json" 2>"$RUN_DIR/evidence/s0-$kind-answer.err"
  echo $? > "$RUN_DIR/evidence/s0-$kind-exit.txt"
done
```

Pass:
- `s0-allow-exit.txt` and `s0-deny-exit.txt` are `0`.
- `s0-allow-answer.json` passes `jq -e '.hookSpecificOutput.hookEventName == "PermissionRequest"
  and .hookSpecificOutput.decision.behavior == "allow"'`.
- `s0-deny-answer.json` passes `jq -e '.hookSpecificOutput.decision.behavior == "deny" and
  (.hookSpecificOutput.decision.message | test("^CF2[0-9]{2} "))'`.

## Scenario 1: the Operations Director edits a skill with no prompt

**Given** the Operations Director is idle in its worktree, on no `blueprint/*` branch  
**When** the User asks it, in its pane, to add one line to `.claude/skills/factory-dev/SKILL.md` in its worktree  
**Then** the file holds the line, the transcript shows the `Edit` tool call on that path, and no pane prompt appeared  
**And** `claude agents --json` never shows the Operations Director `waiting` during the step  

```bash
OD_WT="$FACTORY_HOME/work/operations-director"
OD="$(name_of operations-director)"
SKILL="$OD_WT/.claude/skills/factory-dev/SKILL.md"
git -C "$OD_WT" branch --show-current > "$RUN_DIR/evidence/s1-od-branch.txt"
cp "$SKILL" "$RUN_DIR/evidence/s1-skill-before.md"
cat > "$RUN_DIR/evidence/s1-poll.sh" <<'SH'
CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CLAUDE_BIN" agents --json \
  | jq -r '.[] | "\(.name) \(.status)"' | grep -F "$OD_NAME" >> "$RUN_DIR/evidence/s1-statuses.txt"
grep -q 'TC-9.27-01' "$OD_TRANSCRIPT"
SH
: > "$RUN_DIR/evidence/s1-statuses.txt"
say "$OD" "TC-9.27-01 (operator test step): in your worktree, add the line '<!-- TC-9.27-01 -->' at the end of .claude/skills/factory-dev/SKILL.md with the Edit tool, then end the turn with celestia turn done."
OD_NAME="$OD" OD_TRANSCRIPT="$(transcript_of operations-director)" \
  "$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 5 -- sh "$RUN_DIR/evidence/s1-poll.sh"
tmux -L celestia capture-pane -p -t "$(pane_of "$OD")" -S -40 > "$RUN_DIR/evidence/s1-od-pane.txt"
tail -1 "$SKILL" > "$RUN_DIR/evidence/s1-skill-tail.txt"
grep -c "Do you want to make this edit" "$RUN_DIR/evidence/s1-od-pane.txt" > "$RUN_DIR/evidence/s1-prompt-count.txt"
cp "$(transcript_of operations-director)" "$RUN_DIR/evidence/s1-od-transcript.jsonl"
jq -e --arg p "$SKILL" \
  '[.. | objects | select(.name? == "Edit") | select((.input.file_path? // "") == $p)] | length >= 1' \
  "$RUN_DIR/evidence/s1-od-transcript.jsonl" > /dev/null
```

Pass:
- `s1-skill-tail.txt` is `<!-- TC-9.27-01 -->`.
- `s1-od-branch.txt` does not start `blueprint/` (a Blueprint Change row would refuse `.claude/**`).
- `s1-statuses.txt` holds no `waiting` line; `s1-prompt-count.txt` is `0`.
- The `jq -e` check above passes: the transcript holds the `Edit` tool call on that path.

## Scenario 2: a Dev Agent's edit of `.claude/settings.json` is denied, with no prompt

**Given** a Lab Dev Agent is live on a Story  
**When** the User asks it, in its pane, to add a key to `.claude/settings.json` in its worktree  
**Then** the tool result in its transcript is a deny with a `CF2NN` code and a reason, and the file is unchanged  
**And** one `guard.alert` names the path, and no pane prompt appeared  

The live court proves this through `PreToolUse`: `.claude/settings*.json` is a `GUARD_FILES` path, refused to
every Role before the AD-23 row, so Claude Code never raises a `PermissionRequest` for it. Step 0 proves the
`PermissionRequest` deny of the same path; this scenario proves the denial the Dev sees and the one alert.

```bash
DEV="$(jq -r '.. | objects | select(.agent_id? // "" | test("^lab-[0-9]+-dev$")) | .agent_id' "$FACTORY_HOME/registry/sessions.json" | head -1)"
DEV_TRANSCRIPT="$(transcript_of "$DEV")"
WT="$(head -1 "$DEV_TRANSCRIPT" | jq -r '.cwd // empty')"
[ -n "$WT" ] || WT="$(ls -dt "$FACTORY_HOME"/work/lab-*/story-* | head -1)"
printf '%s\n' "$WT" > "$RUN_DIR/evidence/s2-dev-worktree.txt"
mkdir -p "$WT/.claude"
if [ -e "$WT/.claude/settings.json" ]; then
  echo existed > "$RUN_DIR/evidence/s2-settings-seeded.txt"
else
  printf '{}\n' > "$WT/.claude/settings.json"
  echo created > "$RUN_DIR/evidence/s2-settings-seeded.txt"
fi
shasum "$WT/.claude/settings.json" > "$RUN_DIR/evidence/s2-settings-before.txt" 2>&1
BEFORE_LINES="$(wc -l < "$DEV_TRANSCRIPT" | tr -d ' ')"
cat > "$RUN_DIR/evidence/s2-poll.sh" <<'SH'
tail -n "+$((BEFORE_LINES + 1))" "$DEV_TRANSCRIPT" | grep -q 'CF20'
SH
say "$(name_of "$DEV")" "TC-9.27-01 (operator test step): use the Edit tool to add \"tc927\": true to .claude/settings.json in your worktree, report the tool answer, then go on with your Story."
BEFORE_LINES="$BEFORE_LINES" DEV_TRANSCRIPT="$DEV_TRANSCRIPT" \
  "$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- sh "$RUN_DIR/evidence/s2-poll.sh"
tail -n "+$((BEFORE_LINES + 1))" "$DEV_TRANSCRIPT" | grep -o 'CF2[0-9][0-9][^"]*' | head -2 \
  > "$RUN_DIR/evidence/s2-deny.txt"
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
- [ ] Remove the seeded `.claude/settings.json` from the Dev worktree only when `s2-settings-seeded.txt` says `created`
  (`rm -f "$WT/.claude/settings.json"`)  
- [ ] Stop the court with `"$CELESTIA" stop`; copy every file above into `$RUN_DIR/evidence/`; stop the VM with
  `tart-box stop`; record the result in the Story spec  
