# UAT run 2026-12-17-03 — Story 1.19 login protocol

Guest: Tart VM `factory-lab`, booted headless with `tart-box start`. Host source tree synced was
`/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-19` at commit `eca64d05`
(product commit `fcb88d43`). No source edit in this run.

Cases were executed over SSH on the guest from the guest checkout
`/Users/admin/celestia-factory`, run folder `tests/uat/run/2026-12-17-03/`.

## Verdicts

| Case | Verdict | Key evidence |
| --- | --- | --- |
| TC-1.19-01 | PASS | `evidence/tc-1.19-01-cf612.txt`, `-login-mode.txt`, `-login-check.txt`, `-windows-before.txt`, `-windows-after.txt`, `-session-started.txt`; console `tc-1.19-01-run.log` |
| TC-1.19-02 | PASS | `evidence/tc-1.19-02-login-ok.txt`, `-code.txt`, `-calls.log`, `-start.txt`; console `tc-1.19-02-run.log` |
| TC-1.19-03 | BLOCKED | Not run: needs the User's live sign-in. |
| TC-1.19-04 | PASS | `evidence/tc-1.19-04-login-start.txt`, `-timeout-code.txt`, `-start.txt`, `-login-again.txt`, `-cancel.txt`; console `tc-1.19-04-run.log` |

## TC-1.19-01 — `CF612` blocks the start

- Preconditions: runtime tree present (`exit 0`); `$FACTORY_HOME` absent (`exit 0`); real pin
  `2.1.308 (Claude Code)` (`exit 0`); last smoke line holds `"passed": true` (`exit 0`);
  `quality.toml` present (`exit 0`); seeded Blueprint design dir present (`exit 0`); no
  `$FACTORY_HOME/claude/settings.json` before and after the status call (`exit 0`).
- Given: `CLAUDE_CONFIG_DIR=$FACTORY_HOME/claude claude auth status --json` printed
  `"loggedIn": false`, `"authMethod": "none"`, `configDirectory` under `uat-cf19/claude`;
  exit `1` (`evidence/tc-1.19-01-auth-status-before.txt`).
- When: `celestia start "$PRODUCT_ROOT/blueprint" --json` printed
  `{"status": "refused", "code": "CF612", "message": "Claude Code is not logged in. Sign in at https://claude.com/cai/oauth/authorize?<redacted> then run \`celestia login --code <code>\`. No session was launched."}`
  (`evidence/tc-1.19-01-cf612.txt`). Verify printed `cf612-ok`, exit `0`.
- `registry/login.json`: mode `600`; keys `deadline,started_at,state,url`, state `pending`,
  `deadline > started_at`, URL prefix `https://claude.com/cai/oauth/authorize?`, no control byte.
  Verify printed `login-file-ok`, exit `0`. URL never copied into evidence.
- tmux windows `-t factory`: `runner-log` before and after; `diff` exit `0`.
- `session.started`: `.factory absent`; `sessions.json absent`
  (`evidence/tc-1.19-01-session-started.txt`).
- Redaction scan: `client_id=` hits `0`, `code_challenge=` hits `0` in `evidence/` and run logs;
  unredacted authorize URL occurrences in `evidence/` `0`.
- Cleanup: `login --cancel` printed `The login was cancelled.`; `FACTORY_HOME`, `RUNTIME_DIR`,
  `PRODUCT_ROOT` removed (`exit 0`); no runner, no `uat-cf19` process, no tmux server.

## TC-1.19-02 — the code verifies the login

Stand-in: `tests/uat/run/2026-11-10-02/standin-02-claude.py` copied into the run-owned
`$RUN_DIR/cfuat-19/tools/claude/2.1.308/claude`; `$FACTORY_HOME=$RUN_DIR/cfuat-19/home`; real
runner/CLI from the scratch runtime copy; guest `~/.celestia/tools/claude` untouched.

- Preconditions: runner printed `Running. No Agent runs yet.` (exit `0`); no
  `registry/login.json` (exit `0`); stand-in executable (exit `0`), `--version` printed
  `2.1.308 (Claude Code)` (exit `0`).
- When `celestia login --json`: printed
  `{"status": "ok", "code": "CF000", "message": "Sign in at the URL, then run: celestia login --code <code>", "data": {"state": "pending", "url": "https://claude.com/cai/oauth/authorize?<redacted>"}}`.
  Verify printed `pending-url-ok`, exit `0`.
- `registry/login.json` observed by mode/keys only: `login_json_mode=600`, keys
  `deadline,started_at,state,url`, state `pending`, `has_authorize_url=True`, `no_control=True`;
  never copied raw (`evidence_login_json_count=0`).
- When `celestia login --code example-code --json`: printed
  `{"status": "ok", "code": "CF000", "message": "Claude Code is logged in.", "data": {"state": "verified"}}`.
  Verify printed `verified-ok`, exit `0`.
- Stand-in calls log: `auth status loggedIn=false`, `auth login start`,
  `auth login code=example-code`, `auth status loggedIn=true`; verify printed
  `status-after-code-ok`, exit `0`.
- `registry/login.json` gone (exit `0`); `pgrep -f "claude auth login"` exit `1`, no child;
  evidence holds no `login.json` copy.
- When `celestia start "$PRODUCT_ROOT/blueprint" --json`: printed
  `{"status": "refused", "code": "CF604", "message": "keychain item celestia.acme-uat.app-key is missing"}`;
  code `CF604` (not `CF612`), message holds no `not logged in`; verify printed
  `past-login-gate-ok`, exit `0`. tmux windows: `runner-log`; `sessions.json absent`.
- Redaction scan: `client_id=` hits `0`, `code_challenge=` hits `0` in `evidence/` and run logs;
  unredacted authorize URL occurrences in `evidence/` `0`.
- Cleanup: `login --cancel` printed `No login waits; there is nothing to cancel.`; `$CELESTIA_ROOT`
  and `$PRODUCT_ROOT` removed (exit `0`); no runner, no stand-in, no tmux server.

## TC-1.19-04 — timeout and cancel

Variables per case: `$CELESTIA_ROOT=$RUN_DIR/cfuat-19`, `$FACTORY_HOME=$CELESTIA_ROOT/home`,
`$RUNTIME_DIR=$CELESTIA_ROOT/runtime`, `$PRODUCT_ROOT=$RUN_DIR/product`,
`$CFUAT19_STATE=$CELESTIA_ROOT/state`. Stand-in same script as 02; `login_timeout_min = 1` in the
scratch copy.

- Preconditions: `grep "^login_timeout_min = 1$"` exit `0`; no login JSON (exit `0`); stand-in
  executable (exit `0`), `--version` `2.1.308 (Claude Code)`.
- Given `celestia login --json`: printed pending with redacted URL; file mode `600`, keys
  `deadline,started_at,state,url`, `started_at=2026-12-17T08:38:21Z`,
  `deadline=2026-12-17T08:39:21Z`; child `.../cfuat-19/tools/claude/2.1.308/claude auth login`
  running.
- Waited with `tests/uat/harness/wait_until.sh` until past deadline+5s: `met after 65s`;
  `now_utc=2026-12-17T08:39:26.810491+00:00`; after the tick `login.json` gone and `pgrep`
  found no child.
- When `celestia login --code stale-code --json`: printed
  `{"status": "refused", "code": "CF612", "message": "No login waits; run \`celestia login\` first"}`;
  verify printed `timeout-code-ok`, exit `0`.
- Child stopped (`pgrep` exit `1`, no output); `login.json` gone (exit `0`).
- When `celestia start ... --json`: printed refused `CF612` with redacted URL and the code hint;
  verify printed `start-still-cf612-ok`, exit `0`; `sessions.json absent`; tmux window `runner-log`.
- When new-login block: `celestia login --json` printed pending with redacted URL (`A login waits...`),
  child `... auth login` running; `celestia login --cancel --json` printed
  `{"status": "ok", "code": "CF000", "message": "The login was cancelled.", "data": {"state": "none"}}`;
  verify printed `cancel-ok`, exit `0`; `pgrep` exit `1`, no child; `login.json` gone (exit `0`).
- Redaction scan: `client_id=` hits `0`, `code_challenge=` hits `0` in `evidence/` and run logs;
  unredacted authorize URL occurrences in `evidence/` `0`.
- Cleanup: `login --cancel` printed `No login waits; there is nothing to cancel.`; `$CELESTIA_ROOT`
  and `$PRODUCT_ROOT` removed (exit `0`); no runner, no `cfuat-19` process, no tmux server.

## Guest state after the run

- Real guest pin `~/.celestia/tools/claude/2.1.308/claude` untouched: `--version` printed
  `2.1.308 (Claude Code)`, executable.
- `~/.celestia` holds only the pre-existing `bin`, `bmad-labs-celestia-factory-test` demo home, and
  `tools`; demo home and `/Users/admin/uat/celestia-factory-test` untouched.
- No run-owned scratch paths remain; no tmux server; no case runner or stand-in child.

## VM

Booted headless with `tart-box start`; run folder copied to the host before
`tart-box stop`. Final VM state is recorded in the report `report-uat-1-19.md`.
