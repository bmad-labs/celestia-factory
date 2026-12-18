# TC-1.19-01: `celestia start` refuses `CF612` and launches no session when Claude Code is not logged in

Proves Story 1.19 acceptance criterion 1 on a real runner: an unauthenticated Factory config refuses the
start, names the authorize URL and `celestia login --code <code>`, and opens no tmux window.

**Status**: PASS 2026-12-17 (VM run `tests/uat/run/2026-12-17-03/`, round-2 build `fcb88d43`). The earlier
VM run `2026-11-10-01` was on the first build and found defect D1 (the URL regex crossed the OSC-8
control bytes); fixed before this run.

**Host / environment**: the VM `factory-lab`. The guest's real Factory-owned Claude Code 2.1.308 at
`$CELESTIA_ROOT/tools/claude/2.1.308/claude`, with the passing smoke record Story 1.18 left in that
folder, so `control.start` passes its pin and smoke checks and runs no new smoke turn. The real
`build_runner` and `celestia` CLI from a scratch `runtime/` copy, a real runner socket, real tmux on the
private server, and a seeded Blueprint. `CLAUDE_CONFIG_DIR` is `$FACTORY_HOME/claude`, a fresh folder with no `settings.json`, so the guest's own
`apiKeyHelper` login stays in its own `~/.claude`: the gate runs the real `claude auth login` there, and
the guest's login is never read or changed. Nothing else is faked: no stand-in `claude`.

`$CELESTIA_ROOT` is the real `~/.celestia`, so the Factory tools folder is shared with the real install.
`control.start` prunes the other Factory-owned Claude versions from that folder; the pin stays.

**Variables and redaction**: `$PROJECT_ROOT` is the Factory checkout, `$RUN_DIR` is this run's folder,
`$FACTORY_HOME` is the run-owned `$CELESTIA_ROOT/uat-cf19` (not the demo home), `$RUNTIME_DIR` is the
scratch `runtime/` copy and `$PRODUCT_ROOT` is the scratch product repo. Any answer saved to evidence is
redacted before `tee` with `sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#'`. `registry/login.json` is
checked by its mode and key set, never copied into evidence (NFR-2).

## Preconditions

- [ ] `$PROJECT_ROOT` holds the runtime tree (verify: `test -d "$PROJECT_ROOT/runtime/celestia"`)
- [ ] `$CELESTIA_ROOT` is `$HOME/.celestia`, `$FACTORY_HOME` is `$CELESTIA_ROOT/uat-cf19`, and that home
  does not exist yet (verify: `test ! -e "$FACTORY_HOME"`)
- [ ] The real pinned install answers its version
  (verify: `"$CELESTIA_ROOT/tools/claude/2.1.308/claude" --version` prints `2.1.308`)
- [ ] The last smoke run of the pin passed, so `start` skips the smoke test
  (verify: `tail -1 "$CELESTIA_ROOT/tools/claude/2.1.308/smoke-test.jsonl"` holds `"passed": true`;
  a missing or failed line makes `start` run the real smoke test and spend the User's provider budget)
- [ ] The scratch `runtime/` copy has a valid config: the six required keys filled,
  `claude_code_version = "2.1.308"`, `open_browser = false`, and a `quality.toml`
  (verify: `test -f "$RUNTIME_DIR/config/quality.toml"`)
- [ ] The seeded Blueprint exists at `$PRODUCT_ROOT/blueprint` with the four required parts
  (verify: `test -d "$PRODUCT_ROOT/blueprint/architecture/designs"`; the check needs `intent/`, `prds/`,
  `architecture/` and a design under `design/` or `architecture/**/designs/`)

---

### TC-1.19-01: `CF612`, the URL, and no window

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-25 "Detection"; `01-project-structure/modules.md` `LoginCoordinator`; `FR-39`

**Given** a Factory config whose `claude auth status --json` answers `loggedIn: false` in `$FACTORY_HOME/claude`  
**When** the User runs `celestia start <blueprint>`  
```bash
cd "$PRODUCT_ROOT" && "$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json \
  | sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#' \
  | tee "$RUN_DIR/evidence/tc-1.19-01-cf612.txt"
```  
**Then** the answer is `refused` with `CF612`, and the message names the redacted authorize URL and `celestia login --code <code>`  
  — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); m=d["message"]; assert d["status"]=="refused" and d["code"]=="CF612"; assert "https://claude.com/cai/oauth/authorize?<redacted>" in m and "celestia login --code <code>" in m; assert "client_id=" not in m and "code_challenge=" not in m; print("cf612-ok")' "$RUN_DIR/evidence/tc-1.19-01-cf612.txt"` prints `cf612-ok`  
**And** `registry/login.json` holds `url`, `started_at`, `deadline` and `state: pending`, mode `0600`  
  — verify: `stat -f %Lp "$FACTORY_HOME/registry/login.json" | tee "$RUN_DIR/evidence/tc-1.19-01-login-mode.txt"` prints `600`; `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert sorted(d)==["deadline","started_at","state","url"] and d["state"]=="pending" and d["deadline"]>d["started_at"]; assert d["url"].startswith("https://claude.com/cai/oauth/authorize?") and not any(ord(c)<32 or ord(c)==127 for c in d["url"]); print("login-file-ok")' "$FACTORY_HOME/registry/login.json" | tee "$RUN_DIR/evidence/tc-1.19-01-login-check.txt"` prints `login-file-ok` (key names and verdict only, never the URL)  
**And** no tmux window opened on the private server  
  — verify: `tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-1.19-01-windows-after.txt"`; `diff "$RUN_DIR/evidence/tc-1.19-01-windows-before.txt" "$RUN_DIR/evidence/tc-1.19-01-windows-after.txt"` prints nothing; no Role window  
**And** no `session.started` record exists under `.factory/`, and the session registry holds no session  
  — verify: `{ test ! -d "$FACTORY_HOME/gate/state/.factory" && echo ".factory absent"; } > "$RUN_DIR/evidence/tc-1.19-01-session-started.txt"` or `grep -r "session.started" "$FACTORY_HOME/gate/state/.factory" >> "$RUN_DIR/evidence/tc-1.19-01-session-started.txt" 2>&1 || true` prints no `session.started` line; `test ! -e "$FACTORY_HOME/registry/sessions.json"` or that file holds `[]`  
  — evidence: `evidence/tc-1.19-01-cf612.txt`, `-login-mode.txt`, `-login-check.txt`, `-windows-before.txt`, `-windows-after.txt`, `-session-started.txt`

**Setup** (run once per run, after the plan's own Setup commands):
```bash
export CELESTIA_ROOT="$HOME/.celestia"
export FACTORY_HOME="$CELESTIA_ROOT/uat-cf19"
export RUNTIME_DIR="$RUN_DIR/runtime"
export PRODUCT_ROOT="$RUN_DIR/product"
mkdir -p "$FACTORY_HOME/bin"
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
tmux -L celestia list-windows -t factory -F '#{window_name}' > "$RUN_DIR/evidence/tc-1.19-01-windows-before.txt"
test ! -e "$FACTORY_HOME/claude/settings.json"   # no apiKeyHelper, so status answers loggedIn: false
```

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" login --cancel 2>/dev/null || true   # stop the login child the gate started
pkill -f "$RUNTIME_DIR/celestia/apps/runner_app.py" 2>/dev/null || true
tmux -L celestia kill-server 2>/dev/null || true
rm -rf "$FACTORY_HOME" "$RUNTIME_DIR" "$PRODUCT_ROOT"
```

## Observed

Not run on this build. Two real-binary risks to record if the case fails on its first `Then`:

- `claude auth status --json` in a fresh `CLAUDE_CONFIG_DIR` must print JSON alone; any other line makes
  `status()` answer `CF999` instead of `CF612`.
- `claude auth login` on 2.1.308 must print the `https://claude.com/cai/oauth/authorize` line without a
  browser; if it prints no URL, the start answers `CF612` with no URL and the case fails.
- The guest signs in with an `apiKeyHelper` in its own `~/.claude/settings.json`, not an OAuth
  credential. If `claude auth status` in the scratch folder still answers `loggedIn: true` (a shared
  keychain item), the start passes the gate and the case fails on its first `Then`; record that the
  factory config folder does not isolate the credential.
