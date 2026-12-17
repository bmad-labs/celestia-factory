# Story 1.19: UAT report

Runner: `uat-r1-1-19` (fresh subagent session).
Tested source tree: host worktree `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-19`
at commit `eca64d05` (`git log -1 --oneline` = `eca64d05 test(1-19): redact UAT evidence and fix login UAT cases`).
Product commit `fcb88d43`. No product code and no test case was edited in this run.
Run folder: `tests/uat/run/2026-12-17-03/` (guest and host copy).
Report path: `.ai-aftifacts/implementation-artifacts/report-uat-1-19.md`.

**Verdict:** TC-1.19-01 PASS, TC-1.19-02 PASS, TC-1.19-04 PASS. TC-1.19-03 BLOCKED and not run (needs the
User's live sign-in). No product defect found. No case command was wrong.

## Method

1. `tart-box status` before the run: `factory-lab is off`, relay on `http://127.0.0.1:8011/mcp`,
   `guest bridge off`.
2. Started the VM headless with `tart-box start`: `factory-lab is up at 192.168.64.50`, `bridge: ready on
   port 8011`, `factory-lab is running (pid 59612)`. No `cua-vm`/desktop step was needed; cases are
   settled by CLI answers, files, processes and tmux windows.
3. Synced the host `verify-1-19` tree into the guest `/Users/admin/celestia-factory/` with the
   `AGENTS.md` section 15 `rsync` command plus `--exclude tests/uat/run/`:
   `rsync -a --delete --exclude .git --exclude _input --exclude __pycache__ --exclude .pytest_cache
   --exclude .ruff_cache --exclude .factory-runtime --exclude tests/uat/run/ -e "ssh -i
   $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts"
   /Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-19/
   admin@192.168.64.50:/Users/admin/celestia-factory/`. Result: `SYNC-OK` (only rsync warnings about a
   pre-existing non-empty guest `tests/uat/story-3-7` directory).
4. Guest checks before the cases: no `tests/uat/run/2026-12-17-03/` existed (chose that id; only
   `2026-12-17-02` was present); `~/.celestia/uat-cf19` did not exist; real pin answered
   `2.1.308 (Claude Code)`; last `smoke-test.jsonl` line held `"passed": true`; guest `tmux` path
   `/opt/homebrew/bin/tmux`.
5. Ran all cases over the guest SSH command (`ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o
   UserKnownHostsFile=$HOME/.tart-box/known_hosts admin@192.168.64.50`) inside `sh` scripts stored in the run
   folder (`tc-1.19-01.sh`, `tc-1.19-02.sh`, `tc-1.19-04.sh`), with `PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"`.
   Each case's Setup ran first, then preconditions, When/Then commands as written, then Cleanup in a
   separate SSH call. Ran sequentially. Used `tests/uat/harness/wait_until.sh` for runner readiness and the
   deadline wait; no bare sleep.
6. For TC-1.19-02 and TC-1.19-04 the stand-in `claude` was `tests/uat/run/2026-11-10-02/standin-02-claude.py`
   copied from the guest checkout into the run-owned scratch root `$RUN_DIR/cfuat-19/tools/claude/2.1.308/claude`.
   Never touched the guest real `~/.celestia/tools/claude` or its smoke record. Used the real runner and
   real `celestia` CLI from a scratch `runtime/` copy in each case.
7. Secret hygiene: all saved answers passed through the case `sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#`
   before `tee`; `registry/login.json` was never copied raw and never printed. Confirmed on the host copy:
   `grep -rl 'client_id=' .../evidence | wc -l` = `0`, `grep -rl 'code_challenge=' .../evidence | wc -l` = `0`,
   and a Python scan found `unredacted_url_occurrences=0` in `evidence/` (all authorize URLs are
   `https://claude.com/cai/oauth/authorize?<redacted>`). Run logs also have `client_id=`/`code_challenge=` hits `0`;
   only the case script `tc-1.19-01.sh` contains those strings as assertion text.

## TC-1.19-01 — `CF612` blocks the start — PASS

Guest run script: `tests/uat/run/2026-12-17-03/tc-1.19-01.sh` (console log `tc-1.19-01-run.log`).
Run folder path in guest: `/Users/admin/celestia-factory/tests/uat/run/2026-12-17-03/`.

Setup and preconditions (observed lines; all exits `0` unless shown):

```
pre_runtime_tree_exit=0
pre_home_absent_exit=0
2.1.308 (Claude Code)
pre_pin_version_exit=0
pre_smoke_passed_exit=0
met after 3s (attempt 2): /Users/admin/.celestia/uat-cf19/bin/celestia status
setup_no_settings_exit=0
pre_quality_toml_exit=0
pre_blueprint_exit=0
budget_usd_per_day = 20
claude_code_version = "2.1.308"
login_timeout_min = 10
open_browser = false
windows-before: runner-log
```

Given (`CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CELESTIA_ROOT/tools/claude/2.1.308/claude" auth status --json`):
`auth_status_before_exit=1`; output saved to `evidence/tc-1.19-01-auth-status-before.txt`:
`"loggedIn": false`, `"authMethod": "none"`, `"configDirectory": "/Users/admin/.celestia/uat-cf19/claude"`.
`given_no_settings_exit=0`.

When `cd "$PRODUCT_ROOT" && "$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json | sed -E
's#(oauth/authorize)[^ "]*#\1?<redacted>#' | tee .../tc-1.19-01-cf612.txt` printed:

```
{"status": "refused", "code": "CF612", "message": "Claude Code is not logged in. Sign in at https://claude.com/cai/oauth/authorize?<redacted> then run `celestia login --code <code>`. No session was launched."}
start_pipe_exit=0
```

Then checks (all exit `0`):

- `cf612-ok` from the case Python assertion (`evidence/tc-1.19-01-cf612.txt`): refused `CF612`, message
  names `https://claude.com/cai/oauth/authorize?<redacted>` and ``celestia login --code <code>``, no
  `client_id=`/`code_challenge=`.
- `stat -f %Lp` printed `600` (`evidence/tc-1.19-01-login-mode.txt`).
- Python check printed `login-file-ok` (`evidence/tc-1.19-01-login-check.txt`): keys
  `deadline,started_at,state,url`, state `pending`, deadline > started_at, URL prefix
  `https://claude.com/cai/oauth/authorize?`, no control byte. URL never copied into evidence.
- Windows: `tmux -L celestia list-windows -t factory -F '#{window_name}'` before and after both
  `runner-log`; `diff` exit `0` (`evidence/tc-1.19-01-windows-before.txt`, `-windows-after.txt`).
- Session record (`evidence/tc-1.19-01-session-started.txt`): `.factory absent`; `sessions.json absent`.
- Redaction scan over 01 evidence and run log: `client_id=` hits `0`, `code_challenge=` hits `0`.

Cleanup (observed): `login --cancel` printed `The login was cancelled.`; `FACTORY_HOME`,
`RUNTIME_DIR`, `PRODUCT_ROOT` all gone (`exit 0`); `runner_pgrep_exit=1`, `uat_cf19_pgrep_exit=1`
(no processes); `tmux_ls_exit=1` (no tmux server).

**TC-1.19-01 verdict: PASS (all five Thens/Ands).**

## TC-1.19-02 — the code verifies the login — PASS

Guest run script: `tests/uat/run/2026-12-17-03/tc-1.19-02.sh` (console log `tc-1.19-02-run.log`).
Variables per case: `$CELESTIA_ROOT="$RUN_DIR/cfuat-19"`, `$FACTORY_HOME="$CELESTIA_ROOT/home"`,
`$RUNTIME_DIR="$CELESTIA_ROOT/runtime"`, `$PRODUCT_ROOT="$RUN_DIR/product"`,
`$CFUAT19_STATE="$CELESTIA_ROOT/state"`. Setup mirrored the case Host/environment and prior run setup:
scratch runtime copy with six required keys, `open_browser = false`, `quality.toml`, seeded Blueprint under
`$PRODUCT_ROOT/blueprint`, the stand-in at `$CELESTIA_ROOT/tools/claude/2.1.308/claude` plus
`smoke-test.jsonl` with `"passed": true`, runner socket, `celestia` shim, private tmux server.

Preconditions:

```
met after 2s (attempt 2): .../cfuat-19/home/bin/celestia status
Running. No Agent runs yet.
Budget used today: 0 %. No health problem.
No question for you.
pre_status_exit=0
pre_no_login_json_exit=0
pre_standin_exec_exit=0
2.1.308 (Claude Code)
standin_version_exit=0
```

When `"$FACTORY_HOME/bin/celestia" login --json | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' | tee
.../tc-1.19-02-login-ok.txt` printed:

```
{"status": "ok", "code": "CF000", "message": "Sign in at the URL, then run: celestia login --code <code>", "data": {"state": "pending", "url": "https://claude.com/cai/oauth/authorize?<redacted>"}}
login_pipe_exit=0
```

Then:

- Case verify printed `pending-url-ok`, `pending_check_exit=0` (`evidence/tc-1.19-02-login-ok.txt`).
- `registry/login.json` observed without copying raw: `login_json_mode=600`,
  `keys=['deadline', 'started_at', 'state', 'url']`, `state=pending`, `has_authorize_url=True`,
  `no_control=True`, `login-file-mode-keys-ok`; `evidence_login_json_count=0`
  (`evidence/tc-1.19-02-evidence-login-json.txt` empty; `-login-file-check.txt`).

When `"$FACTORY_HOME/bin/celestia" login --code example-code --json | tee .../tc-1.19-02-code.txt` printed:

```
{"status": "ok", "code": "CF000", "message": "Claude Code is logged in.", "data": {"state": "verified"}}
code_pipe_exit=0
```

Then/And:

- Case verify printed `verified-ok`, `verified_check_exit=0`.
- Stand-in calls log (`evidence/tc-1.19-02-calls.log`, original `$CFUAT19_STATE/calls.log`):
  `auth status loggedIn=false`, `auth login start`, `auth login code=example-code`,
  `auth status loggedIn=true`. Case verify printed `status-after-code-ok`,
  `status_after_code_check_exit=0` (`s[-1] > c[0]`, ends `loggedIn=true`).
- `test ! -e "$FACTORY_HOME/registry/login.json"` exit `0` (`login_json_gone_exit=0`).
  `pgrep -fl "claude auth login"` exit `1`, no output (`evidence/tc-1.19-02-child-after.txt` empty).
  Evidence holds no `login.json` copy.
- When `"$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json | sed ... | tee
  .../tc-1.19-02-start.txt` printed:

```
{"status": "refused", "code": "CF604", "message": "keychain item celestia.acme-uat.app-key is missing"}
start_pipe_exit=0
start_status=refused
start_code=CF604
start_message=keychain item celestia.acme-uat.app-key is missing
past-login-gate-ok
start_check_exit=0
```

`start` does not answer `CF612` and its message does not say `not logged in`; in this scratch home without an
App key it next refuses `CF604`. tmux window list `runner-log` (`evidence/tc-1.19-02-windows.txt`);
`evidence/tc-1.19-02-sessions.txt`: `sessions.json absent`.

Cleanup (observed): `login --cancel` printed `No login waits; there is nothing to cancel.`;
`$CELESTIA_ROOT` and `$PRODUCT_ROOT` gone (`exit 0`); runner pgrep exit `1`; stand-in pgrep exit `1`;
`tmux_ls_exit=1`.

**TC-1.19-02 verdict: PASS (all four Then/As).**

## TC-1.19-03 — BLOCKED, not run

Needs the User's live sign-in. Not run, as instructed; no evidence folder created.

## TC-1.19-04 — timeout and cancel — PASS

Guest run script: `tests/uat/run/2026-12-17-03/tc-1.19-04.sh` (console log `tc-1.19-04-run.log`).
Variables per case: `$CELESTIA_ROOT="$RUN_DIR/cfuat-19"`, `$FACTORY_HOME="$CELESTIA_ROOT/home"`,
`$RUNTIME_DIR="$CELESTIA_ROOT/runtime"`, `$PRODUCT_ROOT="$RUN_DIR/product"`,
`$CFUAT19_STATE="$CELESTIA_ROOT/state"`. Same stand-in script as 02 installed at the run-owned
`$CELESTIA_ROOT/tools/claude/2.1.308/claude`; `login_timeout_min` lowered to `1` only in the scratch
`runtime/` copy; real runner and CLI run from that copy.

Preconditions:

```
login_timeout_min = 1
pre_timeout_grep_exit=0
pre_no_login_json_exit=0
pre_standin_exec_exit=0
met after 1s (attempt 2): .../cfuat-19/home/bin/celestia status
```

Given `"$FACTORY_HOME/bin/celestia" login --json | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' | tee
.../tc-1.19-04-login-start.txt` printed:

```
{"status": "ok", "code": "CF000", "message": "Sign in at the URL, then run: celestia login --code <code>", "data": {"state": "pending", "url": "https://claude.com/cai/oauth/authorize?<redacted>"}}
login_start_pipe_exit=0
deadline=2026-12-17T08:39:21Z
login_json_mode=600
keys=['deadline', 'started_at', 'state', 'url']
state=pending
started_at=2026-12-17T08:38:21Z deadline=2026-12-17T08:39:21Z
has_authorize_url=True
no_control=True
2183 python3 /Users/admin/celestia-factory/tests/uat/run/2026-12-17-03/cfuat-19/tools/claude/2.1.308/claude auth login
```

When nobody answered past `login_timeout_min`: `wait_until.sh 180 5 -- python3 -c ... deadline+5s` printed
`met after 65s (attempt 14)`; `now_utc=2026-12-17T08:39:26.810491+00:00`; after the deadline tick
`login_json_exists_after_deadline=1` (test `-e` exit 1 means gone), `pgrep_after_deadline_exit=1`
(no child; `evidence/tc-1.19-04-child-after-deadline.txt` empty).

Then `"$FACTORY_HOME/bin/celestia" login --code stale-code --json | tee .../tc-1.19-04-timeout-code.txt`:

```
{"status": "refused", "code": "CF612", "message": "No login waits; run `celestia login` first"}
timeout_code_pipe_exit=0
timeout-code-ok
timeout_code_check_exit=0
```

Message equality asserted exactly with backticks. `pgrep_after_timeout_exit=1` (no child);
`login_json_gone_after_timeout_exit=0`.

And `"$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json | sed ... | tee
.../tc-1.19-04-start.txt` printed:

```
{"status": "refused", "code": "CF612", "message": "Claude Code is not logged in. Sign in at https://claude.com/cai/oauth/authorize?<redacted> then run `celestia login --code <code>`. No session was launched."}
start_pipe_exit=0
start-still-cf612-ok
start_cf612_check_exit=0
sessions.json absent
runner-log
```

When new-login block: `"$FACTORY_HOME/bin/celestia" login --json | sed ... | tee
.../tc-1.19-04-login-again.txt` printed:

```
{"status": "ok", "code": "CF000", "message": "A login waits. Sign in at the URL, then run: celestia login --code <code>", "data": {"state": "pending", "url": "https://claude.com/cai/oauth/authorize?<redacted>"}}
login_again_pipe_exit=0
2437 python3 /Users/admin/celestia-factory/tests/uat/run/2026-12-17-03/cfuat-19/tools/claude/2.1.308/claude auth login
```

`"$FACTORY_HOME/bin/celestia" login --cancel --json | tee .../tc-1.19-04-cancel.txt` printed:

```
{"status": "ok", "code": "CF000", "message": "The login was cancelled.", "data": {"state": "none"}}
cancel_pipe_exit=0
cancel-ok
cancel_check_exit=0
pgrep_after_cancel_exit=1 (no child)
login_json_gone_after_cancel_exit=0
```

Redaction scan over 04 evidence and run log: `client_id=` hits `0`, `code_challenge=` hits `0`.

Cleanup (observed): `login --cancel` printed `No login waits; there is nothing to cancel.`;
`$CELESTIA_ROOT` and `$PRODUCT_ROOT` removed (`exit 0`); runner pgrep exit `1`; `cfuat19_pgrep_exit=1`;
`tmux_ls_exit=1`; `no run scratch process`.

**TC-1.19-04 verdict: PASS (all Then/Ands).**

## Evidence and host copy

Copied the complete guest run folder to host `tests/uat/run/2026-12-17-03/` before stopping the VM with
`rsync -a` over SSH. Host copy check: 34 files in `evidence/`, plus `summary.md`, the three `tc-1.19-0*-run.log`
files, and the three `tc-1.19-0*.sh` scripts. Host evidence secret scan: `client_id=0 code_challenge=0`.
Host `tests/uat/run/2026-12-17-02/` (Story 1.20) was not touched.

Evidence files (all under `tests/uat/run/2026-12-17-03/evidence/`):

- 01: `tc-1.19-01-auth-status-before.txt`, `tc-1.19-01-cf612.txt`, `tc-1.19-01-config.txt`,
  `tc-1.19-01-login-check.txt`, `tc-1.19-01-login-mode.txt`, `tc-1.19-01-session-started.txt`,
  `tc-1.19-01-windows-before.txt`, `tc-1.19-01-windows-after.txt`.
- 02: `tc-1.19-02-calls.log`, `tc-1.19-02-child-after.txt`, `tc-1.19-02-code.txt`,
  `tc-1.19-02-config.txt`, `tc-1.19-02-evidence-login-json.txt`, `tc-1.19-02-login-file-check.txt`,
  `tc-1.19-02-login-ok.txt`, `tc-1.19-02-sessions.txt`, `tc-1.19-02-standin-version.txt`,
  `tc-1.19-02-start.txt`, `tc-1.19-02-windows.txt`.
- 04: `tc-1.19-04-cancel.txt`, `tc-1.19-04-child-after-cancel.txt`, `tc-1.19-04-child-after-deadline.txt`,
  `tc-1.19-04-child-after-timeout.txt`, `tc-1.19-04-child-again.txt`, `tc-1.19-04-child-before.txt`,
  `tc-1.19-04-config.txt`, `tc-1.19-04-login-again.txt`, `tc-1.19-04-login-start.txt`,
  `tc-1.19-04-sessions.txt`, `tc-1.19-04-standin-version.txt`, `tc-1.19-04-start.txt`,
  `tc-1.19-04-timeout-code.txt`, `tc-1.19-04-windows.txt`.
- Shared `runner.log` is the last case's (04) runner log because each case writes `$RUN_DIR/evidence/runner.log`.

Guest state after cleanup: real guest pin `~/.celestia/tools/claude/2.1.308/claude --version` printed
`2.1.308 (Claude Code)` and stayed executable; `~/.celestia` lists only pre-existing `bin`,
`bmad-labs-celestia-factory-test`, `tools`. The guest's pre-existing demo runner (pid 470/606 on
`bmad-labs-celestia-factory-test`) and `/Users/admin/uat/celestia-factory-test` were not touched. No
run-owned scratch paths, case runner, stand-in child or `celestia` tmux server remain.

## VM off confirmation

Stopped the VM with `tart-box stop` after the host copy was verified. `tart-box status` after the stop:

```
tart-box: factory-lab is off
tart-box: relay on http://127.0.0.1:8011/mcp
tart-box: guest bridge off
local  factory-lab  50 GB  35 GB  3 seconds ago  stopped
```

Relay state is unchanged (on, `127.0.0.1:8011`), guest bridge off, VM `factory-lab` stopped. Nothing is
left running by this run.

## Limits

- TC-1.19-03 is BLOCKED: live sign-in with the User's own Claude account was not run.
- The real Claude Code TUI behaviour after a wrong code and the CR submit remains unmeasured; 02 and 04
  use the stand-in as specified.
- The guest's pre-existing demo runner was left running as it was found.
