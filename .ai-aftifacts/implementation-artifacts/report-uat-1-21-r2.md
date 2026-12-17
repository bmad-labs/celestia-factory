# UAT Run Report — Story 1.21, round 2 (`uat-r2-1-21`)

Date: 2026-12-17. Runner: subagent `uat-r2-1-21`. VM: `factory-lab` (192.168.64.50), headless boot.
Verified tree: host worktree `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-21`,
commit `56322244bf4a7be81199a1792f9c7f2ec747548a` (product `fa2473fb`; case fix at `56322244` on top
of `79f9d1b7`).

## Verdicts

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-1.21-02 (Parts A and B) | PASS | `tests/uat/run/2026-12-17-05/evidence/tc-1.21-02-*` |
| TC-1.21-03 (Parts A, B and C) | PASS | `tests/uat/run/2026-12-17-05/evidence/tc-1.21-03-*` |
| TC-1.21-01 | NOT RERUN | PASS in run `2026-12-17-04`, as directed |
| TC-1.21-04 | BLOCKED (User) | Not run, as directed |

## Environment and setup

- `tart-box start` printed `tart-box: factory-lab is up at 192.168.64.50`, `bridge: ready on port 8011`.
- Synced host `verify-1-21/` into guest `/Users/admin/celestia-factory/` with the AGENTS §15 rsync plus
  `--exclude tests/uat/run/`. `RSYNC_EXIT=0`; only warnings were `tests/uat/story-3-7: not empty, cannot
  delete`. Guest run folders `2026-12-17-04` and `2026-12-17-05` were preserved.
- Ran both cases over explicit SSH:
  `ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts admin@192.168.64.50 'zsh -s'`.
  Each case ran Setup, Preconditions, all Given/When/Then blocks and Cleanup exactly as written, in one
  remote zsh process with `PROJECT_ROOT=/Users/admin/celestia-factory` and
  `RUN_DIR=$PROJECT_ROOT/tests/uat/run/2026-12-17-05`. Waits used `tests/uat/harness/wait_until.sh`.
- Run-owned scratch root `$RUN_DIR/cfuat-21` held `home`, `runtime`, `state`, stand-ins. The guest's
  `~/.celestia` and `~/.claude` were not read or changed.

## TC-1.21-02 — PASS

Setup and preconditions:

- `wait_until.sh 30 1 -- "$FACTORY_HOME/bin/celestia" status` printed `met after 1s (attempt 2)`.
- `precond-evidence-ok`; `precond-status-exit=0`; `precond-no-login-ok`;
  `2.1.308 (Claude Code)`; `config-ok`; `standins-ok`; `no-read-yet`.

Part A (non-code value keeps waiting; cancel ends helper):

- `wait_until.sh 20 1 -- grep -qF 'The clipboard value is not a code; still waiting.'` printed
  `met after 3s (attempt 3)`, rc=0.
- `wait_until.sh 20 1 -- sh -c 'test "$(cat "$CFUAT19_STATE/pbpaste/count")" -ge 4'` printed
  `met after 2s (attempt 3)`, rc=0.
- Exact stdout check printed `waiting-once-ok` (rc=0). Observed `waiting-out-lines=2`.
- `repeated-poll-ok`; `no-code-sent-ok`. `waiting-calls.log` held
  `auth status loggedIn=false` and `auth login start` only.
- `celestia login --cancel --json` exited 0. Exit-file wait printed `met after 2s (attempt 3)`, rc=0.
- `exit-three-ok` (rc=0); `ended-stdout-ok` (rc=0); `stderr-empty-ok`; `login-gone-ok`;
  `no-child-ok`; `no-code-ever-sent-ok`; `no-open-ok`.
- Observed `tc-1.21-02-non-code.out`:
  `Waiting for you to click Copy code…`, `The clipboard value is not a code; still waiting.`,
  `The login ended.`

Part B (runner `login_timeout_min = 1` ends waiting helper):

- `wait_until.sh 15 1 -- test -e "$FACTORY_HOME/registry/login.json"` printed
  `met after 1s (attempt 2)`, rc=0.
- `tc-1.21-02-login-file-state.txt` held `state=pending`, `keys=['deadline', 'started_at', 'state', 'url']`,
  `has_authorize_url=True`.
- Exit-file wait printed `met after 62s (attempt 32)`, rc=0 (timeout branch not entered).
- `login-pending-ok`; `ended-exit-three-ok` (rc=0); `timeout-ended-ok` (rc=0); `ended-stderr-empty-ok`;
  `login-gone-ok`; `no-child-ok`; `no-code-sent-ok`; `no-not-a-code-line-ok`; `unredacted-count=0`.
- Observed `tc-1.21-02-ended.out`: `Waiting for you to click Copy code…`, `The login ended.`
- Evidence files: `tc-1.21-02-waiting.out`, `-waiting-calls.log`, `-non-code.out`, `-non-code.err`,
  `-exit.txt`, `-calls.log`, `-login-file-state.txt`, `-ended.out`, `-ended.err`, `-ended-exit.txt`,
  `-ended-calls.log`, `-runner.log`. All per-assertion checks above returned their expected markers and rc=0.

## TC-1.21-03 — PASS

Setup and preconditions:

- `wait_until.sh 30 1 -- "$FACTORY_HOME/bin/celestia" status` printed `met after 1s (attempt 2)`.
- `precond-evidence-ok`; `precond-status-exit=0`; `precond-no-login-ok`;
  `2.1.308 (Claude Code)`; `config-ok`; `standins-ok`.

Part A (rejected code stops helper):

- `exit-three-ok` (rc=0); `rejected-stdout-ok` (rc=0); `stderr-empty-ok`; `sent-once-ok` (rc=0);
  `reads-two-ok` (rc=0); `no-child-ok`; `login-gone-ok`; `still-logged-out-ok`; `secret-absent-ok`.
- Observed `tc-1.21-03-rejected.out`:
  `Waiting for you to click Copy code…`,
  ``The code was rejected; run `celestia login --clipboard` again.``
- Observed `tc-1.21-03-calls.log`: `auth status loggedIn=false`, `auth login start`,
  `auth login code=wrong-code-21`, `auth status loggedIn=false`.
- Evidence files: `tc-1.21-03-rejected.out`, `-rejected.err`, `-rejected-exit.txt`, `-calls.log`,
  `-runner.log`.

Part B (registered Agent caller refused before clipboard read):

- `agent-exit-three-ok` (rc=0); `agent-refusal-ok` (rc=0); `agent-stderr-empty-ok`;
  `no-clipboard-read-ok`; `no-open-ok`; `no-login-file-ok`; `agent-secret-absent-ok`.
- Observed `tc-1.21-03-agent.out`: `Your Role cannot use this command`.
- Observed `tc-1.21-03-agent-caller.txt`: `registered_pid=1942 window=@0`.
- Evidence files: `tc-1.21-03-agent.out`, `-agent.err`, `-agent-exit.txt`, `-agent-caller.txt`.

Part C (`--code` path with no `pbpaste` on `PATH`):

- `empty-bin-ok`; `pending-url-ok` (rc=0); `code-verified-ok` (rc=0); `code-stderr-empty-ok`;
  `no-clipboard-ok`; `code-path-ok` (rc=0); `login-gone-ok`; `no-child-ok`;
  `code-path-secret-absent-ok`; `unredacted-count=0`.
- Observed `tc-1.21-03-plain-login.txt`: `{"status": "ok", "code": "CF000", "message": "Sign in at the URL, then run: celestia login --code <code>", "data": {"state": "pending", "url": "https://claude.com/cai/oauth/authorize?<redacted>"}}`.
- Observed `tc-1.21-03-code-json.txt`: `{"status": "ok", "code": "CF000", "message": "Claude Code is logged in.", "data": {"state": "verified"}}`.
- Observed `tc-1.21-03-code-calls.log`: `auth status loggedIn=false`, `auth login start`,
  `auth login code=paste-code-21`, `auth status loggedIn=true`.
- Evidence files: `tc-1.21-03-plain-login.txt`, `-plain-login-exit.txt`, `-code-json.txt`,
  `-code-json.err`, `-code-exit.txt`, `-code-calls.log`, `-runner.log`.

## Redaction and evidence copy

- Guest and host grep `grep -R -E "client_id=|code_challenge=" tests/uat/run/2026-12-17-05` printed
  `zero-real-query-strings`; no real authorize query string was printed, copied or stored.
- The only authorize URL in evidence is redacted: `tc-1.21-03-plain-login.txt` holds
  `oauth/authorize?<redacted>`. `registry/login.json` was never copied raw.
- Five evidence files are zero-byte by design: the stderr files `tc-1.21-02-non-code.err`,
  `tc-1.21-02-ended.err`, `tc-1.21-03-rejected.err`, `tc-1.21-03-agent.err`, `tc-1.21-03-code-json.err`.
- Copied guest `/Users/admin/celestia-factory/tests/uat/run/2026-12-17-05/` to host main worktree
  `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory/tests/uat/run/2026-12-17-05/` before VM stop.
  27 evidence files on host; host and guest sha sums matched (`host-guest-copy-identical`).
- Host `tests/uat/run/2026-12-17-04/` was not modified (directory mtime still `17 Dec 17:04`).

## Cleanup and VM state

- Each case's Cleanup block ran: `login --cancel` answered `No login waits; there is nothing to cancel.`;
  runner and stand-in `claude` killed; `tmux -L celestia kill-server`; `rm -rf "$CELESTIA_ROOT"`
  (`$RUN_DIR/cfuat-21` absent afterward).
- Guest checks after cleanup: `pgrep -fl cfuat-21` printed `no-cfuat21-procs`;
  `pgrep -fl "claude auth login"` printed `no-auth-login-procs`;
  `/opt/homebrew/bin/tmux -L celestia ls` printed `no server running on /private/tmp/tmux-501/celestia`.
  A pre-existing demo runner under guest `~/.celestia/bmad-labs-celestia-factory-test` (pids 506, 668)
  was left untouched.
- `tart-box stop` printed `tart-box: factory-lab is off` (exit 0).
- Final `tart-box status`: `factory-lab is off`, `relay on http://127.0.0.1:8011/mcp`,
  `guest bridge off`, VM list `local factory-lab ... stopped`. Nothing run-owned left running.
