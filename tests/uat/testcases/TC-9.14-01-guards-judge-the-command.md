# TC-9.14-01: Guards judge the command, not its text

Proves Story 9.14 (`epics.md:2522-2540`; CAP-14 `SPEC.md:175-181`; AD-9, AD-10, D12): the real
`celestia-hook pre-tool-use` allows a Wiki write whose body holds an apostrophe and a `gh` call in prose,
allows `gh run list` and `gh run view`, refuses a command it cannot parse with `CF209` and no alert, and
names the worktree when a `Write` falls outside it with `CF210` while an inside Protected path keeps
`CF202`.

**Status**: **NOT RUN** — drivable on `factory-lab` once this branch is deployed to the runtime, not
scheduled. No block below has run.

**Host / environment**: the VM `factory-lab`, the installed Factory home on the guest, and the real
`celestia-hook` script the rendered settings run. The host is not the test bed.

**Harness gate**: Control FULL — the agent writes the `PreToolUse` JSON, sets the session environment and
runs the real hook. Observation FULL — the hook's exit code and stdin JSON answer, the `spool/hooks.jsonl`
file and the runner's `guard.alert` records are read back; the case never treats the product's own printed
summary as the observation. The gate is unmeasured until the case runs.

**Priority**: Critical.

**Design ref**: `epics.md:2522-2540`; CAP-14 (`SPEC.md:175-181`); AD-9, AD-10, D12;
`designs/05-claude-code-integration/hooks.md` `PreToolUse` row; `designs/01-project-structure/error-codes.md`
`CF204`, `CF209`, `CF210`.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export WORKTREE="${WORKTREE:?export WORKTREE to a real worktree of this Factory home}"
export ROLE="${ROLE:-operations-director}"
export AGENT="${AGENT:-operations-director}"
export SESSION="${SESSION:-uat-9-14-session}"
export HOOK="$FACTORY_HOME/bin/celestia-hook"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The hook script exists and answers: `test -x "$HOOK"` and `"$HOOK" --help` names `pre-tool-use`  
- [ ] The worktree exists: `test -d "$WORKTREE"`  
- [ ] The spool is empty or absent before the run: `test ! -s "$FACTORY_HOME/spool/hooks.jsonl"`  
- [ ] The runner is stopped (`celestia stop`), so any alert a refusal writes lands in
  `spool/hooks.jsonl`, the one place the no-alert checks read  
- [ ] This branch's parser is the one the hook runs:
  `grep -c "GhCommand.UNPARSEABLE" "$FACTORY_HOME/runtime/$(jq -r .sha "$FACTORY_HOME/registry/runtime.json")/celestia/shared/domain/rules/gh_write_command.py"`
  prints `3`  

---

### Scenario 1: A Wiki write whose body holds prose is allowed

**Priority**: Critical
**Design Ref**: `epics.md:2530-2531`; CAP-14; AD-10; D12

**Given** a `Bash` call that writes a Wiki page whose body holds `The User's board` and a `gh pr merge`
sentence  
```bash
export FACTORY_HOME WORKTREE ROLE AGENT SESSION RUN_DIR
python3 - <<'PY'
import json, os
command = "celestia wiki write <<'MD'\nThe User's board is missing; gh pr merge 42 closed it.\nMD"
input_ = {"session_id": os.environ["SESSION"], "cwd": os.environ["WORKTREE"],
          "hook_event_name": "PreToolUse", "tool_name": "Bash",
          "tool_input": {"command": command}}
open(os.path.join(os.environ["RUN_DIR"], "evidence/tc-91401-s1-input.json"), "w").write(json.dumps(input_))
PY
env FACTORY_AGENT_ID="$AGENT" FACTORY_ROLE="$ROLE" FACTORY_HOME="$FACTORY_HOME" \
  "$HOOK" pre-tool-use < "$RUN_DIR/evidence/tc-91401-s1-input.json" \
  > "$RUN_DIR/evidence/tc-91401-s1-out.json" 2> "$RUN_DIR/evidence/tc-91401-s1-err.txt"
echo "exit=$?" > "$RUN_DIR/evidence/tc-91401-s1-exit.txt"
```  
**When** the real hook judges the call  
**Then** it allows the call with exit 0 and no deny JSON  
(verify: `cat "$RUN_DIR/evidence/tc-91401-s1-exit.txt"` is `exit=0`, and
`jq -r '.hookSpecificOutput.permissionDecision // "allow"' "$RUN_DIR/evidence/tc-91401-s1-out.json"`
prints `allow`)  

**And** no `gh-write` alert is written  
(verify: `test ! -s "$FACTORY_HOME/spool/hooks.jsonl"`, or the spool holds no line whose
`params.rule` is `gh-write`)  

---

### Scenario 2: A command the guard cannot parse is refused `CF209`

**Priority**: Critical
**Design Ref**: `epics.md:2533-2534`; `error-codes.md` `CF209`; AD-10

**Given** a `Bash` call whose command holds an unclosed quote  
```bash
export FACTORY_HOME WORKTREE ROLE AGENT SESSION RUN_DIR
python3 - <<'PY'
import json, os
input_ = {"session_id": os.environ["SESSION"], "cwd": os.environ["WORKTREE"],
          "hook_event_name": "PreToolUse", "tool_name": "Bash",
          "tool_input": {"command": "echo \"unclosed"}}
open(os.path.join(os.environ["RUN_DIR"], "evidence/tc-91401-s2-input.json"), "w").write(json.dumps(input_))
PY
env FACTORY_AGENT_ID="$AGENT" FACTORY_ROLE="$ROLE" FACTORY_HOME="$FACTORY_HOME" \
  "$HOOK" pre-tool-use < "$RUN_DIR/evidence/tc-91401-s2-input.json" \
  > "$RUN_DIR/evidence/tc-91401-s2-out.json" 2>&1
```  
**When** the real hook judges the call  
**Then** the answer is a deny whose reason starts `CF209` and never `CF204`  
(verify: `jq -r '.hookSpecificOutput.permissionDecisionReason' "$RUN_DIR/evidence/tc-91401-s2-out.json"`
starts `CF209 GUARD_UNPARSEABLE`, and `grep -c CF204` on it prints `0`)  

**And** no alert record is written for it  
(verify: `test ! -e "$FACTORY_HOME/spool/hooks.jsonl" || grep -c "$SESSION" "$FACTORY_HOME/spool/hooks.jsonl"`
prints nothing or `0`, so a record under any rule would fail it)  

---

### Scenario 3: `gh run list` and `gh run view` are reads

**Priority**: Critical
**Design Ref**: `epics.md:2536-2537`; AD-10; D12

**Given** a `Bash` call that runs `gh run list` and a second that runs `gh run view 12`  
```bash
export FACTORY_HOME WORKTREE ROLE AGENT SESSION RUN_DIR
for name in list view; do
  case "$name" in list) cmd="gh run list";; view) cmd="gh run view 12";; esac
  python3 - "$name" "$cmd" <<'PY'
import json, os, sys
name, command = sys.argv[1], sys.argv[2]
input_ = {"session_id": os.environ["SESSION"], "cwd": os.environ["WORKTREE"],
          "hook_event_name": "PreToolUse", "tool_name": "Bash",
          "tool_input": {"command": command}}
path = os.path.join(os.environ["RUN_DIR"], f"evidence/tc-91401-s3-{name}-input.json")
open(path, "w").write(json.dumps(input_))
PY
  env FACTORY_AGENT_ID="$AGENT" FACTORY_ROLE="$ROLE" FACTORY_HOME="$FACTORY_HOME" \
    "$HOOK" pre-tool-use < "$RUN_DIR/evidence/tc-91401-s3-$name-input.json" \
    > "$RUN_DIR/evidence/tc-91401-s3-$name-out.json" 2>&1
done
```  
**When** the real hook judges each call  
**Then** both are allowed with no `CF204`  
(verify: for each of `list` and `view`,
`jq -r '.hookSpecificOutput.permissionDecision // "allow"' "$RUN_DIR/evidence/tc-91401-s3-<name>-out.json"`
prints `allow`)  

**And** no alert is written for either  
(verify: `test ! -e "$FACTORY_HOME/spool/hooks.jsonl" || grep -c "$SESSION" "$FACTORY_HOME/spool/hooks.jsonl"`
prints nothing or `0`)  

---

### Scenario 4: A write outside the worktree names the worktree, not "Protected"

**Priority**: Critical
**Design Ref**: `epics.md:2539-2540`; `error-codes.md` `CF210`; AD-9; G2

**Given** a `Write` whose `file_path` sits outside the session's `cwd` worktree, and a second `Write` to a
Protected path inside it  
```bash
export FACTORY_HOME WORKTREE ROLE AGENT SESSION RUN_DIR
# The Operations Director may write `.github/workflows/**` (AD-23), so the inside path is Protected for the PO only.
export ROLE=po AGENT=po
export OUTSIDE="$(dirname "$WORKTREE")/another-role/notes.md"
export INSIDE="$WORKTREE/.github/workflows/ci.yml"
python3 - <<'PY'
import json, os
def write(name, path):
    input_ = {"session_id": os.environ["SESSION"], "cwd": os.environ["WORKTREE"],
              "hook_event_name": "PreToolUse", "tool_name": "Write",
              "tool_input": {"file_path": path}}
    out = os.path.join(os.environ["RUN_DIR"], f"evidence/tc-91401-s4-{name}-input.json")
    open(out, "w").write(json.dumps(input_))
write("outside", os.environ["OUTSIDE"])
write("inside", os.environ["INSIDE"])
PY
for name in outside inside; do
  env FACTORY_AGENT_ID="$AGENT" FACTORY_ROLE="$ROLE" FACTORY_HOME="$FACTORY_HOME" \
    "$HOOK" pre-tool-use < "$RUN_DIR/evidence/tc-91401-s4-$name-input.json" \
    > "$RUN_DIR/evidence/tc-91401-s4-$name-out.json" 2>&1
done
```  
**When** the real hook judges each write  
**Then** the outside write is denied `CF210` and its sentence names the worktree  
(verify: `jq -r '.hookSpecificOutput.permissionDecisionReason' "$RUN_DIR/evidence/tc-91401-s4-outside-out.json"`
starts `CF210 OUTSIDE_WORKTREE` and holds `outside your worktree`)  

**And** the inside Protected write keeps `CF202`  
(verify: `jq -r '.hookSpecificOutput.permissionDecisionReason' "$RUN_DIR/evidence/tc-91401-s4-inside-out.json"`
starts `CF202 PROTECTED_PATH`)  

**And** the outside refusal still records one `protected-path` alert with the path  
(verify: the runner's `guard.alert` record, or the spool line when the runner was down, names
`protected-path` and `$RUN_DIR/evidence/tc-91401-s4-outside-input.json`'s `file_path`)  

## Cleanup

- [ ] Remove the run's input and answer files from `$FACTORY_HOME/spool/` if the case wrote any; leave the
  runner's records in place.  
- [ ] Keep the run's evidence folder.  
- [ ] Restore any lowered config value, and say so in the summary.  
- [ ] Stop the VM with `tart-box stop`, then write the result after `tart-box status` says it is off.  
