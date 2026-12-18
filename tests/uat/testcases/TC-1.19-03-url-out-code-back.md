# TC-1.19-03: The URL crosses the VM boundary and the code comes back with no forwarded port

Proves Story 1.19 acceptance criterion 3: in the guest, `celestia login` prints the URL; the User opens
it on the host; the User pastes the code back through `celestia login --code`; `auth status` turns true,
and no port is forwarded.

**Status**: PASS 2026-12-18 (live run `tests/uat/run/2026-12-18-02/`): guest printed the redacted URL,
the User signed in on the host, the host clipboard watcher sent the copied code through
`celestia login --code`, and `auth status` turned verified with no port forwarded. The User's own
sign-in was needed; the case was run live at Epic 1 close.

**Host / environment**: the VM `factory-lab` and the User's Mac. The real pinned Claude Code 2.1.308 in
the guest at `$CELESTIA_ROOT/tools/claude/2.1.308/claude` (`$CELESTIA_ROOT` is the real `$HOME/.celestia`),
the real runner and `celestia` CLI from a scratch `runtime/` copy, a real runner socket, and a run-owned
`$FACTORY_HOME="$CELESTIA_ROOT/uat-cf19"` (never the demo home). `open_browser = false` in the scratch
`runtime/` copy's `factory.toml`, so nothing tries to open a guest browser. `CLAUDE_CONFIG_DIR` is
`$FACTORY_HOME/claude`, a fresh folder, so the guest's own `~/.claude` login is never read or changed.
The User opens the printed URL on the host and pastes the code back into the guest shell. Nothing leaves
the VM except the URL text the User reads and the code the User types.

**Variables and redaction**: `$PROJECT_ROOT` is the Factory checkout, `$RUN_DIR` is this run's folder,
`$FACTORY_HOME="$HOME/.celestia/uat-cf19"`, `$CELESTIA_ROOT="$HOME/.celestia"`,
`$RUNTIME_DIR="$RUN_DIR/runtime"`. Run the case in one guest shell (for example an interactive
`tart-box ssh` session) after the plan's Setup. Any saved answer is redacted before `tee` with
`sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#'`; `registry/login.json` is never copied into evidence.

## Preconditions

- [ ] `$PROJECT_ROOT` holds the runtime tree (verify: `test -d "$PROJECT_ROOT/runtime/celestia"`)
- [ ] `$FACTORY_HOME` is the run-owned `$HOME/.celestia/uat-cf19` and does not exist yet (verify: `test ! -e "$FACTORY_HOME"`)
- [ ] The real pinned install answers its version (verify: `"$CELESTIA_ROOT/tools/claude/2.1.308/claude" --version` prints `2.1.308`)
- [ ] `$RUN_DIR/evidence/` exists (verify: `mkdir -p "$RUN_DIR/evidence" && ls "$RUN_DIR/evidence"`)

---

### TC-1.19-03: URL out, code back

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-25 "The flow crosses a VM or container boundary as text"; `FR-39`

**Given** the guest runs the Factory from the scratch runtime copy and Claude Code is not logged in  
**When** the User runs `celestia login` in the guest  
```bash
"$FACTORY_HOME/bin/celestia" login --json \
  | sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-03-guest-login.txt"
```  
**Then** it prints the redacted authorize URL and does not try to open a browser in the guest  
  — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); x=d["data"]; assert x["state"]=="pending" and x["url"].startswith("https://claude.com/cai/oauth/authorize?<redacted>"); print("url-out-ok")' "$RUN_DIR/evidence/tc-1.19-03-guest-login.txt"` prints `url-out-ok`; `grep -q '^open_browser = false$' "$RUNTIME_DIR/config/factory.toml"`; `pgrep -fl "open .*claude.com"` finds nothing  
**When** the User opens that URL on the host and signs in  
**Then** the page shows a code, and the User pastes it back through the guest  
```bash
"$FACTORY_HOME/bin/celestia" login --code <code> --json \
  | tee "$RUN_DIR/evidence/tc-1.19-03-code-back.txt"
```  
**Then** the answer is `state: verified` and `registry/login.json` is gone  
  — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["status"]=="ok" and d["code"]=="CF000" and d["data"]["state"]=="verified"; print("code-back-ok")' "$RUN_DIR/evidence/tc-1.19-03-code-back.txt"` prints `code-back-ok`; `test ! -e "$FACTORY_HOME/registry/login.json"`  
**And** no port is forwarded between host and guest, and no token crosses the boundary  
  — verify: `lsof -nP -iTCP -sTCP:LISTEN > "$RUN_DIR/evidence/tc-1.19-03-listen-after.txt"`; `diff "$RUN_DIR/evidence/tc-1.19-03-listen-before.txt" "$RUN_DIR/evidence/tc-1.19-03-listen-after.txt"` prints nothing; `grep -E "celestia|runner_app|claude" "$RUN_DIR/evidence/tc-1.19-03-listen-after.txt"` prints nothing; `grep -E "sk-ant|access_token|refresh_token|oauth_token" "$RUN_DIR/evidence/"tc-1.19-03-*.txt` prints nothing  
  — evidence: `evidence/tc-1.19-03-guest-login.txt`, `-code-back.txt`, `-listen-before.txt`, `-listen-after.txt`

**Setup** (run once per run in the guest shell, after the plan's Setup commands):
```bash
export CELESTIA_ROOT="$HOME/.celestia"
export FACTORY_HOME="$CELESTIA_ROOT/uat-cf19"
export RUNTIME_DIR="$RUN_DIR/runtime"
mkdir -p "$FACTORY_HOME/bin"
cp -R "$PROJECT_ROOT/runtime" "$RUNTIME_DIR"
cp "$PROJECT_ROOT/installer/presets/node/quality.toml" "$RUNTIME_DIR/config/quality.toml"
sed -i '' \
  -e 's|^budget_usd_per_day = ""|budget_usd_per_day = 20|' \
  -e "s|^user_priorities_path = \"\"|user_priorities_path = \"$RUN_DIR/priorities.md\"|" \
  -e 's|^user_github_login = ""|user_github_login = "acme"|' \
  -e 's|^github_app_id = ""|github_app_id = 1|' \
  -e 's|^github_installation_id = ""|github_installation_id = 1|' \
  -e 's|^board_project_number = ""|board_project_number = 1|' \
  -e 's|^open_browser = true|open_browser = false|' \
  "$RUNTIME_DIR/config/factory.toml"
printf '#!/bin/sh\nexec %s run --no-project %s "$@"\n' "$(command -v uv)" \
  "$RUNTIME_DIR/celestia/apps/cli_app.py" > "$FACTORY_HOME/bin/celestia"
chmod 755 "$FACTORY_HOME/bin/celestia"
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/runner.log" 2>&1 &
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- "$FACTORY_HOME/bin/celestia" status
lsof -nP -iTCP -sTCP:LISTEN > "$RUN_DIR/evidence/tc-1.19-03-listen-before.txt"
test ! -e "$FACTORY_HOME/claude/settings.json"
```

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" login --cancel 2>/dev/null || true
pkill -f "$RUNTIME_DIR/celestia/apps/runner_app.py" 2>/dev/null || true
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$FACTORY_HOME" "$RUNTIME_DIR"
tart-box stop
```

## Observed

PASS 2026-12-18, run `tests/uat/run/2026-12-18-02/`: guest printed the redacted authorize URL
(`url-out-ok`), `open_browser = false`; the User signed in on the host and the host clipboard watcher
sent the copied code to the guest `celestia login --code` (`code-back-ok`); `registry/login.json` was
gone, listen ports were unchanged with no Factory listener, and no token string appeared in evidence.
The earlier written case used the demo home and machine paths; fixed in the verifier commit: this case
uses the run-owned `$FACTORY_HOME` and `$RUN_DIR` variables.
