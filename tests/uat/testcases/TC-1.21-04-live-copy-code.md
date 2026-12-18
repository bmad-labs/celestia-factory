# TC-1.21-04: The live Copy code login on the User's Mac

Proves Story 1.21 acceptance criteria 1, 2, 5 and 6 with the real host: the real pinned Claude Code
2.1.308, the real browser opened by `celestia login --clipboard`, the real macOS clipboard (`pbpaste`)
and the real `open` command (`epics.md` Story 1.21; design `designs/04-egress-api/macos-host.md`
"Clipboard"; `FR-39`, AD-25). The User signs in on the page and clicks its Copy code button once; the
helper reads the new clipboard value, sends a code-shaped value through `control.login code`, lets
`claude auth status` verify, prints `Waiting for you to click Copy code…` and `Claude Code is logged
in.`, and exits 0. Nothing the starter or any log can read holds the code or the clipboard value; the
secret-absent check reads the live clipboard value in memory only and never writes it to evidence. The
User also measures the two live observations the design leaves open: the real code shape (DQ-L1) and
what the child does when it refuses a wrong code (DQ-L2). The agent cannot drive a real account
sign-in, the real browser or the real host clipboard, so this case is BLOCKED for the User.

**Status**: PASS 2026-12-18 (live run `tests/uat/run/2026-12-18-01/`): real Claude Code 2.1.308,
browser and clipboard on the User's Mac; helper exited 0 with the two expected stdout sentences,
`auth status` answered `loggedIn: true`, secrets absent, DQ-L1/DQ-L2 recorded in `-shape-notes.md`.

**Harness gate**: Control NO for the agent — the real account sign-in, page button click and host
clipboard belong to the User; the agent cannot type a real code or click a real browser button.
Observation NO for the agent — the live code and pasteboard are the User's; the only independent
observation is the User's own reading of stdout, exit code, the pinned `claude auth status --json`
and the files, recorded without the code. The User runs the sequence; the agent does not claim PASS.

**Host / environment**: the User's own Mac (macOS, the host where the Factory runs), never the VM. The
real pinned Claude Code 2.1.308 at `$CELESTIA_ROOT/tools/claude/2.1.308/claude` with `$CELESTIA_ROOT`
= the User's real `~/.celestia`; the real runner and CLI from a scratch `runtime/` copy; a run-owned
`$FACTORY_HOME="$CELESTIA_ROOT/uat-cf21"` (never the demo home and never the User's `~/.claude`); a
fresh `$FACTORY_HOME/claude` config folder that the runner passes as `CLAUDE_CONFIG_DIR`;
`open_browser = true` in the scratch `factory.toml` so the real `open` opens the printed authorize URL
in the host browser. The browser and Claude Code account belong to the User. Nothing is copied into
evidence except redacted stdout/stderr and property notes; the code and clipboard value never appear
in a file.

**Variables and redaction**: `$PROJECT_ROOT` is the Factory checkout, `$RUN_DIR` is this run's folder,
`$CELESTIA_ROOT="$HOME/.celestia"`, `$FACTORY_HOME="$CELESTIA_ROOT/uat-cf21"` and
`$RUNTIME_DIR="$RUN_DIR/runtime"`. Every saved answer passes through
`sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#'` before `tee`; `registry/login.json` is never
copied raw. The User never pastes the real code into a note, shell history file, transcript or
evidence file: the shape notes record properties only (length band, character classes, whitespace
presence).

## Preconditions

- [ ] The User is at the Mac's keyboard with the host browser able to reach the Claude Code sign-in page  
- [ ] The real pinned install answers its version (verify: `"$HOME/.celestia/tools/claude/2.1.308/claude" --version` prints `2.1.308 (Claude Code)`)
- [ ] The run-owned `$FACTORY_HOME="$HOME/.celestia/uat-cf21"` does not exist yet (verify: `test ! -e "$HOME/.celestia/uat-cf21"`), so the User's demo home and `~/.claude` are untouched
- [ ] `$RUN_DIR/evidence/` exists (verify: `mkdir -p "$RUN_DIR/evidence" && ls "$RUN_DIR/evidence"`)
- [ ] The scratch config copy has `open_browser = true` (verify: `grep -q '^open_browser = true' "$RUNTIME_DIR/config/factory.toml"` after Setup)
- [ ] No `$FACTORY_HOME/claude/settings.json` exists, so the fresh config folder has no saved login (verify: `test ! -e "$FACTORY_HOME/claude/settings.json"`)

---

### TC-1.21-04: A real Copy code click completes the login

**Priority**: High
**Design Ref**: `designs/04-egress-api/macos-host.md` "Clipboard" (Command, Read rule, Output, Starter); `designs/01-project-structure/modules.md` `WaitForLoginCodeUseCase`; `designs/01-project-structure/configuration.md` `open_browser`; Story 1.21 AC 1, 2, 5, 6; decisions 3, 10, 11 in `epic-1-close-decisions.md`

**Given** the runner answers on the run-owned scratch home, Claude Code is not logged in, and the real browser is ready  
**When** the User runs `celestia login --clipboard` in a host terminal  
```bash
export CELESTIA_ROOT="$HOME/.celestia"
export FACTORY_HOME="$CELESTIA_ROOT/uat-cf21"
export RUNTIME_DIR="$RUN_DIR/runtime"
"$FACTORY_HOME/bin/celestia" login --clipboard \
  > "$FACTORY_HOME/raw.out" 2> "$FACTORY_HOME/raw.err"
echo "$?" > "$RUN_DIR/evidence/tc-1.21-04-exit.txt"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$FACTORY_HOME/raw.out" \
  > "$RUN_DIR/evidence/tc-1.21-04-clipboard.out"
sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$FACTORY_HOME/raw.err" \
  > "$RUN_DIR/evidence/tc-1.21-04-clipboard.err"
rm -f "$FACTORY_HOME/raw.out" "$FACTORY_HOME/raw.err"
```  
**Then** the real browser opens the Claude Code sign-in page once, the User signs in, and clicks the page's Copy code button once  
**And** the terminal shows only `Waiting for you to click Copy code…` and `Claude Code is logged in.`; the helper exits 0 and stderr is empty  
  — verify: `test "$(cat "$RUN_DIR/evidence/tc-1.21-04-exit.txt")" = 0 && python3 -c 'import sys; got=open(sys.argv[1], encoding="utf-8").read(); want="Waiting for you to click Copy code\u2026\nClaude Code is logged in.\n"; assert got==want, repr(got); print("live-stdout-ok")' "$RUN_DIR/evidence/tc-1.21-04-clipboard.out"` prints `live-stdout-ok`; `test ! -s "$RUN_DIR/evidence/tc-1.21-04-clipboard.err" && echo live-stderr-empty-ok` prints `live-stderr-empty-ok`  
**And** the pinned `claude auth status --json` exits 0 in the fresh config folder, answers `loggedIn: true`, `registry/login.json` is gone and no `claude auth login` child remains  
  — verify: `CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CELESTIA_ROOT/tools/claude/2.1.308/claude" auth status --json > "$FACTORY_HOME/auth-status.out" 2> "$FACTORY_HOME/auth-status.err"; auth_status_exit=$?; sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' "$FACTORY_HOME/auth-status.out" > "$RUN_DIR/evidence/tc-1.21-04-auth-status.json"; rm -f "$FACTORY_HOME/auth-status.out"; test "$auth_status_exit" = 0 && python3 -c 'import json,sys; d=json.load(open(sys.argv[1], encoding="utf-8")); assert d.get("loggedIn") is True, d; print("live-auth-ok")' "$RUN_DIR/evidence/tc-1.21-04-auth-status.json" && test ! -s "$FACTORY_HOME/auth-status.err" && echo live-auth-stderr-empty-ok` prints `live-auth-ok` and `live-auth-stderr-empty-ok`; `test ! -e "$FACTORY_HOME/registry/login.json" && echo live-login-gone-ok` prints `live-login-gone-ok`; `if pgrep -f "$CELESTIA_ROOT/tools/claude/2.1.308/claude.*auth login" >/dev/null; then echo FAIL; else echo no-child-ok; fi` prints `no-child-ok`  
**And** while the copied code is still on the clipboard, the code and clipboard value appear in no saved stdout, stderr, runner log or record; the fail-closed check reads the live `pbpaste` value in memory without writing it to evidence, scans the case evidence and Factory records, and prints `secret-absent-ok` only when the value is absent (an empty clipboard prints `FAIL`)  
  — verify: `python3 -c 'import pathlib, subprocess, sys; raw = subprocess.run(["pbpaste"], capture_output=True, check=False).stdout; candidates = {v for v in (raw, raw.strip()) if v}; sys.exit("FAIL: live clipboard is empty; keep the copied code on the clipboard for this scan") if not candidates else None; ev = pathlib.Path(sys.argv[1]); rec = pathlib.Path(sys.argv[2]); files = sorted(ev.glob("tc-1.21-04-*")); files += sorted(p for p in rec.rglob("*") if p.is_file()) if rec.exists() else []; hits = [str(p) for p in files if any(v in p.read_bytes() for v in candidates)]; sys.exit("FAIL: clipboard value found in " + ", ".join(hits)) if hits else print("secret-absent-ok")' "$RUN_DIR/evidence" "$FACTORY_HOME/gate/state/.factory"` prints `secret-absent-ok`; `test "$(grep -lrE 'client_id=|code_challenge=' "$RUN_DIR/evidence/"tc-1.21-04-* | wc -l | tr -d ' ')" = 0 && echo url-query-absent-ok` prints `url-query-absent-ok`  
**And** the User records the real code shape (DQ-L1) and the wrong-code child behaviour (DQ-L2) without the code  
  — verify: `$RUN_DIR/evidence/tc-1.21-04-shape-notes.md` holds `DQ-L1`: single token/short phrase, character classes, length band, whitespace present or not (properties only, never the value); and `DQ-L2`, observed by starting a second login, running `celestia login --code wrong-code-21 --json`, and recording whether the child ended or stayed waiting, the refusal `code`/category and whether `registry/login.json` stayed; never paste the real code  
  — evidence: `evidence/tc-1.21-04-clipboard.out`, `-clipboard.err`, `-exit.txt`, `-auth-status.json`, `-runner.log`, `-shape-notes.md`

**Setup** (run once by the User on the host, after the plan's Setup commands):
```bash
export CELESTIA_ROOT="$HOME/.celestia"
export FACTORY_HOME="$CELESTIA_ROOT/uat-cf21"
export RUNTIME_DIR="$RUN_DIR/runtime"
mkdir -p "$FACTORY_HOME/bin" "$RUN_DIR/evidence"
test -x "$CELESTIA_ROOT/tools/claude/2.1.308/claude"
cp -R "$PROJECT_ROOT/runtime" "$RUNTIME_DIR"
cp "$PROJECT_ROOT/installer/presets/node/quality.toml" "$RUNTIME_DIR/config/quality.toml"
sed -i '' \
  -e 's|^budget_usd_per_day = ""|budget_usd_per_day = 20|' \
  -e "s|^user_priorities_path = \"\"|user_priorities_path = \"$RUN_DIR/priorities.md\"|" \
  -e 's|^user_github_login = ""|user_github_login = "acme"|' \
  -e 's|^github_app_id = ""|github_app_id = 1|' \
  -e 's|^github_installation_id = ""|github_installation_id = 1|' \
  -e 's|^board_project_number = ""|board_project_number = 1|' \
  "$RUNTIME_DIR/config/factory.toml"
printf '# Priorities\n' > "$RUN_DIR/priorities.md"
printf '#!/bin/sh\nexec %s run --no-project %s "$@"\n' "$(command -v uv)" \
  "$RUNTIME_DIR/celestia/apps/cli_app.py" > "$FACTORY_HOME/bin/celestia"
chmod 755 "$FACTORY_HOME/bin/celestia"
uv run --no-project "$RUNTIME_DIR/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat \
  > "$RUN_DIR/evidence/tc-1.21-04-runner.log" 2>&1 &
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- "$FACTORY_HOME/bin/celestia" status
test ! -e "$FACTORY_HOME/claude/settings.json"
```

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" login --cancel 2>/dev/null || true
pkill -f "$RUNTIME_DIR/celestia/apps/runner_app.py" 2>/dev/null || true
pgrep -f "claude auth login" || true
rm -rf "$FACTORY_HOME" "$RUNTIME_DIR" "$RUN_DIR/priorities.md"
# The User's own ~/.claude, ~/.celestia/<repo> homes and browser profile are untouched.
# The User may replace the copy on the clipboard with harmless text.
```

## Observed

PASS 2026-12-18, run `tests/uat/run/2026-12-18-01/`: the User signed in with the real browser and
clicked Copy code; the helper exited 0 with the exact two-line stdout (`live-stdout-ok`), empty stderr
(`live-stderr-empty-ok`), `claude auth status --json` exited 0 with `loggedIn: true`
(`live-auth-ok`, `live-auth-stderr-empty-ok`), `registry/login.json` gone (`live-login-gone-ok`), no
child remained (`no-child-ok`), and the live clipboard value was absent from evidence/records
(`secret-absent-ok`; URL query absent). DQ-L1/DQ-L2 live observations are in
`tests/uat/run/2026-12-18-01/evidence/tc-1.21-04-shape-notes.md`: real code is 65–512 ASCII characters,
no whitespace, letters/digits/underscore/other punctuation; Claude Code 2.1.308 stays running after a
wrong code with `CF612` and `registry/login.json` pending. Browser auto-send path is covered by the
helper's 5 s `control.login status` poll.
