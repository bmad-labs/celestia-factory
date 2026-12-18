# TC-1.19-02: A pasted code verifies the login and clears the pending state

Proves Story 1.19 acceptance criterion 2 on a real runner: `celestia login` prints the URL,
`celestia login --code <code>` feeds it to the waiting child, `claude auth status` answers logged in, and
`registry/login.json` is gone.

**Status**: PASS 2026-12-17 (VM run `tests/uat/run/2026-12-17-03/`, round-2 build `fcb88d43`). The earlier
VM run `2026-11-10-02` was on the first build and found defect D2 (`PermissionError` in `stop()` when the
child had already ended); fixed before this run.

**Host / environment**: the VM `factory-lab`. The real `build_runner`, the real `celestia` CLI and a
stand-in `claude` at `$CELESTIA_ROOT/tools/claude/2.1.308/claude`, where `$CELESTIA_ROOT` is the run-owned
`$RUN_DIR/cfuat-19` (never the guest's real `~/.celestia`), so the stand-in never lands on the guest's real
`~/.celestia/tools/claude`. `auth status --json` answers `loggedIn: false` until a marker file exists,
`auth login` prints one authorize URL and waits on stdin, and writing the code creates the marker.
`CLAUDE_CONFIG_DIR` is `$FACTORY_HOME/claude`, so the guest's own `~/.claude` login is never read or
changed. Nothing leaves the VM and no Claude Code turn starts.
The last `When` (a start after the login) needs the `TC-1.19-01` setup; the login legs run on the real
runner alone.

**Variables and redaction**: `$PROJECT_ROOT` is the Factory checkout, `$RUN_DIR` is this run's folder,
`$CELESTIA_ROOT="$RUN_DIR/cfuat-19"`, `$FACTORY_HOME="$CELESTIA_ROOT/home"`,
`$RUNTIME_DIR="$CELESTIA_ROOT/runtime"`, `$PRODUCT_ROOT="$RUN_DIR/product"` and
`$CFUAT19_STATE="$CELESTIA_ROOT/state"`. Both the runner and the CLI run from `$RUNTIME_DIR`, a copy of
`$PROJECT_ROOT/runtime` with the six required keys, `open_browser = false`, a `quality.toml` and the guest
config. The stand-in's four behaviours are listed above; its script is
`$PROJECT_ROOT/tests/uat/run/2026-11-10-02/standin-02-claude.py`. Any answer saved to evidence is redacted
before `tee` with `sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#'`; `registry/login.json` is checked by
mode and keys, never copied raw.

## Preconditions

- [ ] The runner answers (verify: `"$FACTORY_HOME/bin/celestia" status` exits 0)
- [ ] No login waits (verify: `test ! -e "$FACTORY_HOME/registry/login.json"`)
- [ ] The stand-in answers its version (verify: `"$CELESTIA_ROOT/tools/claude/2.1.308/claude" --version` prints `2.1.308`)

---

### TC-1.19-02: The code clears the pending login

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-25 "The User's shell calls"; `modules.md` `LoginCoordinator`; `FR-39`

**Given** Claude Code is not logged in and no login waits  
**When** the User runs `celestia login`  
```bash
"$FACTORY_HOME/bin/celestia" login --json \
  | sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-02-login-ok.txt"
```  
**Then** the answer holds `state: pending` and the redacted authorize URL  
  — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); x=d["data"]; assert x["state"]=="pending" and x["url"].startswith("https://claude.com/cai/oauth/authorize?<redacted>"); print("pending-url-ok")' "$RUN_DIR/evidence/tc-1.19-02-login-ok.txt"` prints `pending-url-ok`  
**When** the User runs `celestia login --code <code>`  
```bash
"$FACTORY_HOME/bin/celestia" login --code example-code --json \
  | tee "$RUN_DIR/evidence/tc-1.19-02-code.txt"
```  
**Then** the answer is `ok` with `state: verified`  
  — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["code"]=="CF000" and d["data"]["state"]=="verified"; print("verified-ok")' "$RUN_DIR/evidence/tc-1.19-02-code.txt"` prints `verified-ok`  
**And** `claude auth status --json` was read again after the code, and answered `loggedIn: true`  
  — verify: `python3 -c 'import sys; l=[x.strip() for x in open(sys.argv[1]) if x.strip()]; s=[i for i,x in enumerate(l) if x.startswith("auth status")]; c=[i for i,x in enumerate(l) if "code=" in x]; assert len(s)>=2 and c and s[-1]>c[0] and l[s[-1]].endswith("loggedIn=true"); print("status-after-code-ok")' "$CFUAT19_STATE/calls.log"` prints `status-after-code-ok`  
**And** `registry/login.json` is gone, and the login child ended  
  — verify: `test ! -e "$FACTORY_HOME/registry/login.json"`; `pgrep -f "claude auth login"` finds nothing; the login file was never copied into evidence  
**When** the User runs `celestia start <blueprint>`  
**Then** the start goes past the login gate: it does not answer `CF612` (with no App key in this scratch home it next refuses `CF604`; with the guest App key it launches the shared Agents)  
  — verify: `cd "$PRODUCT_ROOT" && "$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json | sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#' | tee "$RUN_DIR/evidence/tc-1.19-02-start.txt"` prints a code other than `CF612` and no `not logged in` message; in `$RUN_DIR/evidence/tc-1.19-02-start.txt` `code != "CF612"`  
  — evidence: `evidence/tc-1.19-02-login-ok.txt`, `-code.txt`, `-start.txt`

**Setup** (run once per run, after the plan's own Setup commands):
```bash
export CELESTIA_ROOT="$RUN_DIR/cfuat-19"
export FACTORY_HOME="$CELESTIA_ROOT/home"
export RUNTIME_DIR="$CELESTIA_ROOT/runtime"
export PRODUCT_ROOT="$RUN_DIR/product"
export CFUAT19_STATE="$CELESTIA_ROOT/state"
mkdir -p "$FACTORY_HOME/bin" "$CFUAT19_STATE" "$CELESTIA_ROOT/tools/claude/2.1.308"
cp "$PROJECT_ROOT/tests/uat/run/2026-11-10-02/standin-02-claude.py" \
  "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
chmod 755 "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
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

Not run yet on this build. Keep `$RUN_DIR/evidence/` when the case ends: cleanup removes only the
run-owned scratch folder `$CELESTIA_ROOT`.
