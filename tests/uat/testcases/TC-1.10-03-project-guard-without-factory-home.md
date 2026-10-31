# TC-1.10-03: The project guard ends a Factory-worktree session and leaves the User's own alone

Proves Story 1.10 acceptance criterion 4, second half: the project guard runs with no `FACTORY_HOME` and
no runner, allows a session whose `cwd` is outside `<celestia root>/<repo>/work/`, and ends a session
inside a Factory worktree whose launch carried no `FACTORY_SETTINGS_MARKER`, with `continue: false` and
`CF207`.

**Host / environment**: no Factory home. The guard shim is built in `$RUN_DIR/bin` exactly as the runner
writes it; the `<celestia root>` is `$RUN_DIR/userhome/.celestia`, passed through `HOME` so the case never
writes into the User's own `~/.celestia`.

## Preconditions

- [ ] The guard shim is built and names the guard event (verify: the block below prints `1`)
  ```bash
  mkdir -p "$RUN_DIR/bin"
  printf '#!/bin/sh\nexec %s run --no-project %s guard-session-start\n' "$(command -v uv)" \
    "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" > "$RUN_DIR/bin/celestia-guard"
  chmod 755 "$RUN_DIR/bin/celestia-guard"
  grep -c 'guard-session-start' "$RUN_DIR/bin/celestia-guard"
  ```
- [ ] Python 3.14 is available to run the hook app (verify: `uv run --no-project python -c 'import sys; print(sys.version_info[:2])'` prints `(3, 14)`)
- [ ] A scratch celestia root and a User checkout folder exist (verify: `mkdir -p "$RUN_DIR/userhome/.celestia/acme/work/review-lead" "$RUN_DIR/product"; ls -d "$RUN_DIR/product"`)
- [ ] No marker is set for this shell (verify: `printenv FACTORY_SETTINGS_MARKER; echo $?` prints `1`)
- [ ] The guard can run without a Factory home (verify: `env -u FACTORY_HOME printenv FACTORY_HOME; echo $?` prints `1`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.10-03: Only a Factory worktree session without a marker is ended

**Priority**: High
**Design Ref**: `05-claude-code-integration/hooks.md` "The project guard"; `shared/transports/hooks/project_guard.py` `answer`; `shared/domain/rules/session_marker.py` `factory_worktree`; `apps/hook_app.py` `GUARD_SESSION_START`; `ARCHITECTURE-SPINE.md` AD-2

**Given** a session started in a Factory worktree `$RUN_DIR/userhome/.celestia/acme/work/review-lead` — verify: `ls -d "$RUN_DIR/userhome/.celestia/acme/work/review-lead"` prints that path  
**And** that session carries no launch marker, as a hand-run `claude` would — verify: `printenv FACTORY_SETTINGS_MARKER; echo $?` prints `1`  

**When** the project guard answers that session start  
```bash
export PYTHON="$(uv run --no-project python -c 'import sys; print(sys.executable)')"
printf '{"session_id": "%s", "cwd": "%s", "source": "startup"}' \
  "$SESSION_ID" "$RUN_DIR/userhome/.celestia/acme/work/review-lead" \
  > "$RUN_DIR/evidence/tc-1003-worktree.json"
env -u FACTORY_HOME -u FACTORY_SETTINGS_MARKER HOME="$RUN_DIR/userhome" \
  "$PYTHON" "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" guard-session-start \
  < "$RUN_DIR/evidence/tc-1003-worktree.json" \
  > "$RUN_DIR/evidence/tc-1003-worktree.out" 2> "$RUN_DIR/evidence/tc-1003-worktree.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-1003-worktree.exit"
```

**Then** the guard ends the session with `CF207` and exits 0 — verify: `cat "$RUN_DIR/evidence/tc-1003-worktree.exit"` prints `exit=0`, and `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["continue"], d["stopReason"].split()[0])' "$RUN_DIR/evidence/tc-1003-worktree.out"` prints `False CF207`  
**And** the reason is the plain sentence of the code — verify: `grep -c 'This process is not inside a session the Factory runner started' "$RUN_DIR/evidence/tc-1003-worktree.out"` prints `1`  
**And** nothing goes to stderr — verify: `test -s "$RUN_DIR/evidence/tc-1003-worktree.err"; echo $?` prints `1`  

**When** the same guard answers a session in the User's own checkout  
```bash
PYTHON="${PYTHON:-$(uv run --no-project python -c 'import sys; print(sys.executable)')}"
printf '{"session_id": "%s", "cwd": "%s", "source": "startup"}' \
  "$SESSION_ID" "$RUN_DIR/product" > "$RUN_DIR/evidence/tc-1003-product.json"
env -u FACTORY_HOME -u FACTORY_SETTINGS_MARKER HOME="$RUN_DIR/userhome" \
  "$PYTHON" "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" guard-session-start \
  < "$RUN_DIR/evidence/tc-1003-product.json" \
  > "$RUN_DIR/evidence/tc-1003-product.out" 2> "$RUN_DIR/evidence/tc-1003-product.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-1003-product.exit"
```

**Then** the session is left alone: exit 0 and no answer at all — verify: `cat "$RUN_DIR/evidence/tc-1003-product.exit"` prints `exit=0`, and `test -s "$RUN_DIR/evidence/tc-1003-product.out"; echo $?` prints `1`, and `test -s "$RUN_DIR/evidence/tc-1003-product.err"; echo $?` prints `1`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/userhome" "$RUN_DIR/product"
rm -f "$RUN_DIR/evidence"/tc-1003-*.json "$RUN_DIR/evidence"/tc-1003-*.out \
      "$RUN_DIR/evidence"/tc-1003-*.err "$RUN_DIR/evidence"/tc-1003-*.exit
```
