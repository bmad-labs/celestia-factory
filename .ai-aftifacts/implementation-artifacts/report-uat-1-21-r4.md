# UAT report — Story 1.21 final post-fix run (r4)

Runner: `uat-r4-1-21`. Date: 2026-12-17. Verdict: **TC-1.21-01 PASS, TC-1.21-02 PASS, TC-1.21-03 PASS, TC-1.21-04 BLOCKED for the User (not run).** No product defect, no case-command defect.

## Environment

- Host source worktree: `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-21`, commit `db1d1bd5` (product `309eb44a`).
- Guest: VM `factory-lab` (`192.168.64.50`), headless boot (`tart-box start`).
- Guest checkout: `/Users/admin/celestia-factory/` synced from host `verify-1-21` with `rsync -a --delete` plus `--exclude .git --exclude _input --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache --exclude .factory-runtime --exclude tests/uat/run/`.
- Run folder (guest and host): `tests/uat/run/2026-12-17-07/`. Earlier folders `-04`, `-05`, `-06` were kept unchanged.
- Scratch root: `$RUN_DIR/cfuat-21` (removed by each case cleanup). Guest demo runner for `bmad-labs/celestia-factory-test` was not touched.

## Harness gate

Control YES and observation YES for TC-1.21-01..03: real `celestia` CLI and real runner from a run-owned `runtime/` copy on the VM, stand-in `claude` (shared 2026-11-10-02 stand-in for 01/02, rejecting stand-in for 03), stand-in `pbpaste` and `open` first on `PATH`, seeded registered Dev shell for `CF201`. Observation: CLI exit code, stdout/stderr, redacted stand-in call log, `pbpaste` read counter, `open` log, `registry/login.json` presence, runner log and records. TC-1.21-04 needs the User's Mac, real Claude Code, browser and clipboard; not run.

## Commands and observed markers

Each case ran its Setup, Preconditions, Given/When/Then and Cleanup blocks via a guest script copied from the case text. Scripts saved as `tc-1.21-0{1,2,3}.sh` in the run folder. Only verification marker lines were saved to `evidence/tc-1.21-0X-checks.txt`.

### TC-1.21-01 — PASS

- Setup: `wait_until.sh 30 1 -- "$FACTORY_HOME/bin/celestia" status` met after 1 s, rc 0. Preconditions: `pre-status-rc=0`, `pre-no-login-ok`, `2.1.308 (Claude Code)`, `pre-open-browser-true-ok`, `standins-ok`, `scripted-ok`.
- `celestia login --clipboard` rc 0 (`when-rc=0`).
- Markers: `exit-ok`, `stdout-ok`, `stderr-empty-ok`, `open-once-ok`, `reads-two-ok`, `code-once-ok`, `calls-redacted-ok`, `login-cleared-ok`, `no-child-ok`, `secret-absent-ok`, `url-query-absent-ok`.
- Observed stdout (redacted): `Waiting for you to click Copy code…` then `Claude Code is logged in.`. Stderr empty. Evidence: `evidence/tc-1.21-01-clipboard.out`, `-clipboard.err`, `-exit.txt`, `-calls.log`, `-open.log`, `-pbpaste-calls.txt`, `-runner.log`, `-checks.txt`. Calls log shows `auth status loggedIn=false`, `auth login start`, `auth login code=<redacted>`, `auth status loggedIn=true`; open log one line `https://claude.com/cai/oauth/authorize?<redacted>`.

### TC-1.21-02 — PASS

- Setup rc 0 after 1 s; preconditions `config-ok`, `standins-ok`, `no-read-yet`.
- Part A: waiting line met after 2 s (attempt 3); read counter >=4 met after 2 s. Markers: `waiting-once-ok`, `repeated-poll-ok`, `waiting-lines-ok`, `no-code-sent-ok`, `exit-three-ok`, `ended-stdout-ok`, `stderr-empty-ok`, `login-gone-ok`, `no-child-ok`, `no-code-ever-sent-ok`, `no-open-ok`, `non-code-secret-absent-ok`. `login --cancel --json` rc 0; helper exit 3.
- Part B: pending `login.json` appeared after 1 s; `login-pending-ok`; helper exit met after 62 s with `login_timeout_min = 1`; `ended-exit-three-ok`, `timeout-ended-ok`, `ended-stderr-empty-ok`, `login-gone-ok`, `no-child-ok`, `no-code-sent-ok`, `no-not-a-code-line-ok`, `ended-secret-absent-ok`, `url-query-absent-ok`.
- Observed Part A final stdout (redacted): `Sign in at https://claude.com/cai/oauth/authorize?<redacted>`, `Waiting for you to click Copy code…`, `The clipboard value is not a code; still waiting.`, `The login ended.`. Part B stdout: same sign-in and waiting lines then `The login ended.`. Stderr empty. Login file state evidence: `state=pending`, `keys=['deadline', 'started_at', 'state', 'url']`, `has_authorize_url=True` (URL not copied). Evidence: `evidence/tc-1.21-02-waiting.out`, `-waiting-calls.log`, `-non-code.out`, `-non-code.err`, `-exit.txt`, `-calls.log`, `-login-file-state.txt`, `-ended.out`, `-ended.err`, `-ended-exit.txt`, `-ended-calls.log`, `-runner.log`, `-checks.txt`.

### TC-1.21-03 — PASS

- Setup rc 0 after 2 s; preconditions `config-ok`, `standins-ok`.
- Part A: `celestia login --clipboard` exit 3. Markers: `exit-three-ok`, `rejected-stdout-ok`, `stderr-empty-ok`, `sent-once-ok`, `calls-redacted-ok`, `reads-two-ok`, `no-child-ok`, `login-gone-ok`, `still-logged-out-ok`, `secret-absent-ok`. Stdout (redacted): `Sign in at https://claude.com/cai/oauth/authorize?<redacted>`, `Waiting for you to click Copy code…`, ``The code was rejected; run `celestia login --clipboard` again.``; runner message absent; stderr empty.
- Part B: registered `lab-1-dev`/`dev` shell exit 3. Markers: `agent-exit-three-ok`, `agent-refusal-ok`, `agent-stderr-empty-ok`, `no-clipboard-read-ok`, `no-open-ok`, `no-login-file-ok`, `agent-secret-absent-ok`. Stdout: `Your Role cannot use this command`; stderr empty.
- Part C: first pending login exit 0 (`pending-url-ok`); `--code paste-code-21 --json` with `PATH` set to empty bin exit 0: `code-verified-ok`, `code-stderr-empty-ok`, `empty-bin-ok`, `no-clipboard-ok`, `calls-redacted-ok`, `code-path-ok`, `login-gone-ok`, `no-child-ok`, `code-path-secret-absent-ok`. JSON output (redacted): `{"status": "ok", "code": "CF000", "message": "Claude Code is logged in.", "data": {"state": "verified"}}`. Second pending login exit 0 and trapping-`pbpaste` `--code` call exit 0: `trap-pbpaste-absent-ok`, `trap-pending-ok`, `trap-code-verified-ok`, `trap-code-stderr-empty-ok`, `trap-login-gone-ok`, `trap-secret-absent-ok`, `url-query-absent-ok`.
- Evidence: `evidence/tc-1.21-03-rejected.out`, `-rejected.err`, `-rejected-exit.txt`, `-calls.log`, `-agent.out`, `-agent.err`, `-agent-exit.txt`, `-agent-caller.txt`, `-plain-login.txt`, `-plain-login-exit.txt`, `-code-json.txt`, `-code-json.err`, `-code-exit.txt`, `-code-calls.log`, `-trap-plain-login.txt`, `-trap-plain-exit.txt`, `-trap-code.json`, `-trap-code.err`, `-trap-code-exit.txt`, `-runner.log`, `-checks.txt`.

## TC-1.21-04

BLOCKED for the User. Not run: needs real Claude Code 2.1.308, real browser opened by `open_browser = true`, and real `pbpaste` on the User's Mac. DQ-L1 and DQ-L2 stay open for that run.

## Evidence, redaction and copy

- Full run folder copied guest→host to `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory/tests/uat/run/2026-12-17-07/`; 46 files, `shasum` list identical on guest and host.
- Redaction check: `grep -rlE 'client_id=|code_challenge=' evidence/` returned no files on guest and host. Authorize query appears only as `https://claude.com/cai/oauth/authorize?<redacted>`; sent code only as `auth login code=<redacted>`; `registry/login.json` was never copied raw.
- Cleanup after each case: `login --cancel`, runner and stand-in `claude` processes for `$RUNTIME_DIR` killed, private tmux server `-L celestia` killed, `$CELESTIA_ROOT` removed. Post-run guest check: no run-owned leftover process, no `celestia` tmux server, scratch root absent.

## VM state

`tart-box stop` completed. `tart-box status`: `factory-lab is off`, relay on `http://127.0.0.1:8011/mcp`, guest bridge off. Nothing left running.
