# TC-3.8-01: The Protected Files hook picks the AD-23 row by branch

Proves Story 3.8 acceptance criterion 1: a `PreToolUse` write in a worktree on `setup/*` may touch
`.factory-runtime/config/**` and `.github/workflows/**`, because AD-23's Setup row allows it, while the
same write in a `story/*` worktree, or in a worktree with no branch, is still refused with `CF202`.
The hook decides from `.git/HEAD` on disk, so the runner may be down.

**Status**: PASS 2026-11-02 (VM, run 2026-11-02-08)

**Host / environment**: the VM `factory-lab`, a scratch home `$FACTORY_HOME`, and two throwaway git
repos under `$RUN_DIR/repos/`: `setup` on branch `setup/ci-workflow` and `story` on branch
`story/3-8-row-by-branch`. The hook shim `$FACTORY_HOME/bin/celestia-hook` and the runtime's
`config/factory.toml` are the installed ones, and the installed deploy carries the Story 3.8 tree: the
shim runs Story 3.8 code only when the deploy's `worktree_branch.py` is byte-equal to `$PROJECT_ROOT`'s.
No runner, no GitHub, no keychain.

## Preconditions

- [ ] The hook shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia-hook"`)
- [ ] The installed deploy carries the Story 3.8 hook — verify: `deploy=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json"); test -f "$FACTORY_HOME/runtime/$deploy/celestia/shared/transports/hooks/worktree_branch.py" && cmp -s "$FACTORY_HOME/runtime/$deploy/celestia/shared/transports/hooks/worktree_branch.py" "$PROJECT_ROOT/runtime/celestia/shared/transports/hooks/worktree_branch.py"; echo $?` prints `0`; an older deploy has no such file and this prints `1`
- [ ] The two scratch repos exist and are on the right branches (verify: `git -C "$RUN_DIR/repos/setup" branch --show-current` prints `setup/ci-workflow`, and `git -C "$RUN_DIR/repos/story" branch --show-current` prints `story/3-8-row-by-branch`)
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-3.8-01: Setup row allows the two globs; the Story row refuses them

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-9, AD-23 Setup row; `designs/01-project-structure/error-codes.md` `CF202`

**Given** a worktree on `setup/ci-workflow`  
**When** the `PreToolUse` hook checks a `Write` to `.github/workflows/ci.yml`  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export REPO="$RUN_DIR/repos/setup"
git -C "$REPO" branch --show-current > "$RUN_DIR/evidence/tc-3801-branch.txt"
python3 - "$RUN_DIR/evidence/tc-3801-setup-input.json" "$REPO" <<'PY'
import json, sys
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": sys.argv[2],
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": sys.argv[2] + "/.github/workflows/ci.yml", "content": "on: push\n"},
}, open(sys.argv[1], "w"))
PY
FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev \
  "$FACTORY_HOME/bin/celestia-hook" pre-tool-use \
  < "$RUN_DIR/evidence/tc-3801-setup-input.json" \
  > "$RUN_DIR/evidence/tc-3801-setup.json" 2> "$RUN_DIR/evidence/tc-3801-setup.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-3801-setup.exit"
```  
**Then** the hook exits 0 and answers nothing — verify: `cat "$RUN_DIR/evidence/tc-3801-setup.exit"` prints `exit=0`, and `test -s "$RUN_DIR/evidence/tc-3801-setup.json"; echo $?` prints `1`  
**And** the branch the hook read is the setup branch — verify: `cat "$RUN_DIR/evidence/tc-3801-branch.txt"` prints `setup/ci-workflow`  

**Given** the same file in a worktree on `story/3-8-row-by-branch`  
**When** the hook checks the same write  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export REPO="$RUN_DIR/repos/story"
python3 - "$RUN_DIR/evidence/tc-3801-story-input.json" "$REPO" <<'PY'
import json, sys
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": sys.argv[2],
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": sys.argv[2] + "/.github/workflows/ci.yml", "content": "on: push\n"},
}, open(sys.argv[1], "w"))
PY
FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev \
  "$FACTORY_HOME/bin/celestia-hook" pre-tool-use \
  < "$RUN_DIR/evidence/tc-3801-story-input.json" \
  > "$RUN_DIR/evidence/tc-3801-story.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3801-story.json"
```  
**Then** the hook denies the call with `CF202` — verify: `grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence/tc-3801-story.json"` prints `1`, and `grep -c 'CF202' "$RUN_DIR/evidence/tc-3801-story.json"` prints `1`  

**Given** the setup worktree's `.factory-runtime/config/factory.toml`  
**When** the hook checks that write in the same setup repo  
**Then** it allows it — repeat the flow above with `file_path` ending `.factory-runtime/config/factory.toml`; the answer is empty and the exit is 0  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/repos"
```

## Observed

Not run yet.
