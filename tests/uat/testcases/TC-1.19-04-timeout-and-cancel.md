# TC-1.19-04: The timeout and `--cancel` stop the child and clear the pending state

Proves Story 1.19 acceptance criterion 4: a login not finished in time, or cancelled, ends its child and
clears `registry/login.json`; `start` still answers `CF612`.

**Status**: PASS 2026-12-17 (VM run `tests/uat/run/2026-12-17-03/`, round-2 build `fcb88d43`). The earlier
VM run `2026-11-10-01` covered this case on the first build; this build changed the deadline timer and
cancel paths.

**Host / environment**: the VM `factory-lab`. The real `build_runner` and `celestia` CLI from a scratch
`runtime/` copy, and a stand-in `claude` at `$CELESTIA_ROOT/tools/claude/2.1.308/claude` whose `auth login`
prints one URL and then waits forever on stdin. `$CELESTIA_ROOT` is the run-owned `$RUN_DIR/cfuat-19`
(never the guest's real `~/.celestia`), so the stand-in never lands on the guest's real
`~/.celestia/tools/claude`. `login_timeout_min` is lowered to `1` in the scratch copy; the scratch copy
is removed on cleanup, so the guest config is never changed. Both the runner and the CLI read
`$RUNTIME_DIR/config`, so both must run from that copy for the lowered value to apply. The last `When` (a
start) needs the `TC-1.19-01` blueprint, because the Blueprint check and the smoke test run before the
login gate.

**Variables and redaction**: `$PROJECT_ROOT` is the Factory checkout, `$RUN_DIR` is this run's folder,
`$CELESTIA_ROOT="$RUN_DIR/cfuat-19"`, `$FACTORY_HOME="$CELESTIA_ROOT/home"`,
`$RUNTIME_DIR="$CELESTIA_ROOT/runtime"`, `$PRODUCT_ROOT="$RUN_DIR/product"` and
`$CFUAT19_STATE="$CELESTIA_ROOT/state"`. The stand-in's script is
`$PROJECT_ROOT/tests/uat/run/2026-11-10-01/standin-04-claude.py`. Any saved answer is redacted before `tee`
with `sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#'`; `registry/login.json` is never copied into
evidence.

## Preconditions

- [ ] `login_timeout_min = 1` in the scratch copy `$RUNTIME_DIR/config/factory.toml` (verify: `grep "^login_timeout_min = 1$" "$RUNTIME_DIR/config/factory.toml"`)
- [ ] No login waits (verify: `test ! -e "$FACTORY_HOME/registry/login.json"`)
- [ ] The stand-in is installed under the run-owned root (verify: `test -x "$CELESTIA_ROOT/tools/claude/2.1.308/claude"`)

---

### TC-1.19-04: Timeout and cancel leave nothing

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-25 "Timeout `login_timeout_min`"; `FR-39`

**Given** a login that waits for a code, started with `"$FACTORY_HOME/bin/celestia" login --json`, and the runner's `auth.expire-login` tick runs  
```bash
"$FACTORY_HOME/bin/celestia" login --json \
  | sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-04-login-start.txt"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 120 5 -- sh -c 'test ! -e "$FACTORY_HOME/registry/login.json"'
```  
**When** nobody answers it for more than `login_timeout_min` (wait past the `deadline` in the pending login)  
**Then** the next `celestia login --code <code>` answers `CF612`, because the expired login is cleared before the code is read; its message is exactly ``No login waits; run `celestia login` first``  
  — verify: `"$FACTORY_HOME/bin/celestia" login --code stale-code --json | tee "$RUN_DIR/evidence/tc-1.19-04-timeout-code.txt"`; `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["code"]=="CF612" and d["message"]=="No login waits; run " + chr(96) + "celestia login" + chr(96) + " first"; print("timeout-code-ok")' "$RUN_DIR/evidence/tc-1.19-04-timeout-code.txt"` prints `timeout-code-ok`  
**And** the child is stopped and `registry/login.json` is gone  
  — verify: `pgrep -f "claude auth login"` finds nothing; `test ! -e "$FACTORY_HOME/registry/login.json"`  
**And** `celestia start <blueprint>` still answers `CF612` and launches no session  
  — verify: `cd "$PRODUCT_ROOT" && "$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json | sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#' | tee "$RUN_DIR/evidence/tc-1.19-04-start.txt"`; `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["code"]=="CF612"; print("start-still-cf612-ok")' "$RUN_DIR/evidence/tc-1.19-04-start.txt"` prints `start-still-cf612-ok`; `test ! -e "$FACTORY_HOME/registry/sessions.json"` or it holds no running session  
**When** a new login waits and the User runs `celestia login --cancel`  
```bash
"$FACTORY_HOME/bin/celestia" login --cancel --json > /dev/null   # clear the login the start gate began
"$FACTORY_HOME/bin/celestia" login --json \
  | sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-04-login-again.txt"
"$FACTORY_HOME/bin/celestia" login --cancel --json \
  | tee "$RUN_DIR/evidence/tc-1.19-04-cancel.txt"
```  
**Then** the answer is `ok` with `state: none`, the child is stopped and the state is cleared  
  — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["data"]["state"]=="none"; print("cancel-ok")' "$RUN_DIR/evidence/tc-1.19-04-cancel.txt"` prints `cancel-ok`; `pgrep -f "claude auth login"` finds nothing; `test ! -e "$FACTORY_HOME/registry/login.json"`  
  — evidence: `evidence/tc-1.19-04-timeout-code.txt`, `-start.txt`, `-login-again.txt`, `-cancel.txt`

**Setup** (run once per run, after the plan's own Setup commands):
```bash
export CELESTIA_ROOT="$RUN_DIR/cfuat-19"
export FACTORY_HOME="$CELESTIA_ROOT/home"
export RUNTIME_DIR="$CELESTIA_ROOT/runtime"
export PRODUCT_ROOT="$RUN_DIR/product"
export CFUAT19_STATE="$CELESTIA_ROOT/state"
mkdir -p "$FACTORY_HOME/bin" "$CFUAT19_STATE" "$CELESTIA_ROOT/tools/claude/2.1.308"
cp "$PROJECT_ROOT/tests/uat/run/2026-11-10-01/standin-04-claude.py" \
  "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
chmod 755 "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
printf '{"pin": "2.1.308", "passed": true}\n' > "$CELESTIA_ROOT/tools/claude/2.1.308/smoke-test.jsonl"
cp -R "$PROJECT_ROOT/runtime" "$RUNTIME_DIR"
cp "$PROJECT_ROOT/installer/presets/node/quality.toml" "$RUNTIME_DIR/config/quality.toml"
sed -i '' \
  -e 's|^budget_usd_per_day = ""|budget_usd_per_day = 20|' \
  -e "s|^user_priorities_path = \"\"|user_priorities_path = \"$PRODUCT_ROOT/priorities.md\"|" \
  -e 's|^user_github_login = ""|user_github_login = "acme"|' \
  -e 's|^github_app_id = ""|github_app_id = 1|' \
  -e 's|^github_installation_id = ""|github_installation_id = 1|' \
  -e 's|^board_project_number = ""|board_project_number = 1|' \
  -e 's|^open_browser = true|open_browser = false|' \
  -e 's|^login_timeout_min = 10.*$|login_timeout_min = 1|' \
  "$RUNTIME_DIR/config/factory.toml"
mkdir -p "$PRODUCT_ROOT/blueprint"/{intent,prds,architecture/designs}
printf '# Intent\n' > "$PRODUCT_ROOT/blueprint/intent/intent.md"
printf '# PRD\n' > "$PRODUCT_ROOT/blueprint/prds/prd.md"
printf '# Architecture\n' > "$PRODUCT_ROOT/blueprint/architecture/architecture.md"
printf '# Technical design\n' > "$PRODUCT_ROOT/blueprint/architecture/designs/design.md"
git -C "$PRODUCT_ROOT" init -q -b main
git -C "$PRODUCT_ROOT" -c user.email=uat@example.test -c user.name=uat add -A
git -C "$PRODUCT_ROOT" -c user.email=uat@example.test -c user.name=uat commit -qm "seed the Blueprint"
printf '#!/bin/sh\nexec %s run --no-project %s "$@"\n' "$(command -v uv)" \
  "$RUNTIME_DIR/celestia/apps/cli_app.py" > "$FACTORY_HOME/bin/celestia"
chmod 755 "$FACTORY_HOME/bin/celestia"
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/runner.log" 2>&1 &
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- "$FACTORY_HOME/bin/celestia" status
```

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" login --cancel 2>/dev/null || true
pkill -f "$RUNTIME_DIR/celestia/apps/runner_app.py" 2>/dev/null || true
pkill -f "$CELESTIA_ROOT/tools/claude" 2>/dev/null || true
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$CELESTIA_ROOT" "$PRODUCT_ROOT"
```

## Observed

Not run yet on this build.
