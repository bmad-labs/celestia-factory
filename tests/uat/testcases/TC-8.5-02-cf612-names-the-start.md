# TC-8.5-02: `CF612` names `celestia start`

Proves Story 8.5 acceptance criterion 2 (`epics.md:2141-2142`, FR-44): with no runner and no sign-in,
`celestia auth` answers `CF612` naming `celestia start` as the next step; no URL and no `--code` exist
before a runner does, and a seeded stale `registry/login.json` comes through the call unchanged.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab` booted with `tart-box gui`; a guest Terminal window
driven through `cua-vm`, so the case runs in the same GUI session the court uses and the guest's own
sign-in stays true and untouched. The case gives the CLI a scratch Factory home whose `claude/` config
is empty, so the Factory's own `claude auth status` reports no sign-in there while the guest's real
login keeps the other cases working. The guest product repo is the one this run installed. No GitHub
write, no product edit and no Agent turn.

**Harness gate**: Control YES — the case runs the real `celestia` shim against a scratch `FACTORY_HOME`
in a GUI Terminal. Observation YES — it reads the `--json` output, the exit code, the scratch binary's
own `auth status`, the guest's real `auth status`, and the seeded login file byte for byte.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
# `claude_tools` is the home's parent plus `tools/claude` (factory_home.py:184-196); the pin is the
# product's, else the runtime default (claude_pin.py:38-45).
SCRATCH_PIN="$(sed -n 's/^claude_code_version *= *"\([^"]*\)".*/\1/p' \
  "$PRODUCT_ROOT/.factory-runtime/config/factory.toml" 2>/dev/null)"
export SCRATCH_PIN="${SCRATCH_PIN:-2.1.308}"
export HOME_SCRATCH="$RUN_DIR/scratch-home"
export SCRATCH_TOOLS="$RUN_DIR/tools/claude/$SCRATCH_PIN"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py"; echo $?` prints `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The VM `factory-lab` is running with its window up (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The deployed runtime the shim runs carries this Story (verify: `grep -c "^def _auth_without_runner" "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py"` prints `1`, and `grep -c "^def auth_before_runner" "$PRODUCT_ROOT/.factory-runtime/celestia/shared/transports/cli/login_command.py"` prints `1`)  
- [ ] The scratch home's socket path fits the Unix-socket limit, `FACTORY_HOME` is read as given and a long path is `CF101` (verify: `python3 -c 'import sys; print(len(sys.argv[1].encode()) <= 103)' "$HOME_SCRATCH/registry/runner.sock"` prints `True`)  

---

### TC-8.5-02: No runner and no sign-in, so the answer names the start

**Priority**: Critical
**Design Ref**: `epics.md:2141-2142` (Story 8.5, FR-44); `designs/01-project-structure/error-codes.md:57`
(`CF612` on `celestia auth` names `celestia start`); `designs/01-project-structure/modules.md:71` (no
`url`, no `registry/login.json`)

**Given** a scratch Factory home with an empty Claude config, the real pinned binary, and a stale login file  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
SCRATCH_PIN="$(sed -n 's/^claude_code_version *= *"\([^"]*\)".*/\1/p' \
  "$PRODUCT_ROOT/.factory-runtime/config/factory.toml" 2>/dev/null)"
export SCRATCH_PIN="${SCRATCH_PIN:-2.1.308}"
export HOME_SCRATCH="$RUN_DIR/scratch-home"
export SCRATCH_TOOLS="$RUN_DIR/tools/claude/$SCRATCH_PIN"
rm -rf "$HOME_SCRATCH" "$RUN_DIR/tools"
mkdir -p "$RUN_DIR/evidence" "$HOME_SCRATCH/claude" "$HOME_SCRATCH/registry" "$SCRATCH_TOOLS"
ln -sfn "$HOME/.celestia/tools/claude/$SCRATCH_PIN/claude" "$SCRATCH_TOOLS/claude"
cd "$PRODUCT_ROOT"
pgrep -f "runner_app.py --home $HOME_SCRATCH" > "$RUN_DIR/evidence/tc-8502-runner-pids.txt" || true
printf '{"url":"https://claude.com/cai/oauth/authorize?state=stale"}\n' \
  > "$HOME_SCRATCH/registry/login.json"
chmod 600 "$HOME_SCRATCH/registry/login.json"
cp "$HOME_SCRATCH/registry/login.json" "$RUN_DIR/evidence/tc-8502-login-file.txt"
CLAUDE_CONFIG_DIR="$HOME_SCRATCH/claude" "$SCRATCH_TOOLS/claude" auth status --json \
  > "$RUN_DIR/evidence/tc-8502-status.json"
CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$HOME/.celestia/tools/claude/$SCRATCH_PIN/claude" auth status --json \
  > "$RUN_DIR/evidence/tc-8502-guest-status.json"
cat "$RUN_DIR/evidence/tc-8502-status.json" "$RUN_DIR/evidence/tc-8502-guest-status.json" \
  "$RUN_DIR/evidence/tc-8502-runner-pids.txt"
```  
**Then** no runner serves the scratch home  
(verify: `cat "$RUN_DIR/evidence/tc-8502-runner-pids.txt"` prints nothing)  
**And** the Factory binary reports no sign-in in the scratch config  
(verify: `cat "$RUN_DIR/evidence/tc-8502-status.json"` holds `"loggedIn": false`)  
**And** the guest's own login is still true, so the case touched no credential  
(verify: `cat "$RUN_DIR/evidence/tc-8502-guest-status.json"` holds `"loggedIn": true`)  
**And** a stale authorize URL sits in the scratch login file  
(verify: `grep -c 'https://claude.com/cai/oauth/authorize' "$RUN_DIR/evidence/tc-8502-login-file.txt"` prints `1`)  

**When** the User runs `celestia auth` with no runner, against the scratch home  
```bash
export RUN_DIR PROJECT_ROOT
export PRODUCT_ROOT="${PRODUCT_ROOT:-$HOME/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
SCRATCH_PIN="$(sed -n 's/^claude_code_version *= *"\([^"]*\)".*/\1/p' \
  "$PRODUCT_ROOT/.factory-runtime/config/factory.toml" 2>/dev/null)"
export SCRATCH_PIN="${SCRATCH_PIN:-2.1.308}"
export HOME_SCRATCH="$RUN_DIR/scratch-home"
cd "$PRODUCT_ROOT"
FACTORY_HOME="$HOME_SCRATCH" "$CELESTIA" auth --json \
  > "$RUN_DIR/evidence/tc-8502-auth.json" 2> "$RUN_DIR/evidence/tc-8502-auth-err.txt"
echo $? > "$RUN_DIR/evidence/tc-8502-exit.txt"
cat "$RUN_DIR/evidence/tc-8502-auth.json" "$RUN_DIR/evidence/tc-8502-exit.txt" \
  "$RUN_DIR/evidence/tc-8502-auth-err.txt"
```  
**Then** it answers `CF612` naming `celestia start` and exits 3  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["code"]); print("celestia start" in d["message"])' "$RUN_DIR/evidence/tc-8502-auth.json"` prints `CF612` and `True`, and `cat "$RUN_DIR/evidence/tc-8502-exit.txt"` prints `3`)  
**And** the answer holds no URL and no `--code`, and no `data`  
(verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print("http" in d["message"]); print("--code" in d["message"]); print("data" in d)' "$RUN_DIR/evidence/tc-8502-auth.json"` prints `False` three times)  
**And** the stale login file is byte-identical after the call  
(verify: `cmp -s "$HOME_SCRATCH/registry/login.json" "$RUN_DIR/evidence/tc-8502-login-file.txt"` exits 0, so the CLI neither rewrote nor cleared it)  

**Cleanup**:
```bash
export RUN_DIR PROJECT_ROOT
export HOME_SCRATCH="$RUN_DIR/scratch-home"
rm -rf "$HOME_SCRATCH" "$RUN_DIR/tools"
```
