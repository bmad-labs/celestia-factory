# UAT run 2026-11-10-01 — Story 1.19 login protocol

Guest: Tart VM `factory-lab` (macOS 15.7.7), booted headless with `tart-box start`; no desktop step, so no
screen was read. Branch under test: `feat/1-19-login-protocol` with the uncommitted fixes, synced host → guest
with the §15 `rsync`. Guest clock: `2026-11-09T18:1x–18:2xZ`.

The real runner (`runner_app.py` from a scratch `runtime/` copy), the real `celestia` CLI, the real RPC
socket, the real private tmux server `-L celestia`, and the real pinned Claude Code 2.1.308 answered.
`TC-1.19-01` used the guest's real pin and its passing smoke record (`pin=2.1.308 passed=True`), so the
smoke test did not run and no provider budget was spent. `TC-1.19-02` and `TC-1.19-04` used a stand-in
`claude` under `/tmp/cfuat-19/tools/claude/2.1.308/`, never the real tools folder.

## Verdicts

| Case | Verdict | What the run showed |
| --- | --- | --- |
| TC-1.19-01 | PASS (all five Thens), defect D1 raised | `refused CF612` naming the real authorize URL and `celestia login --code <code>`, `registry/login.json` mode `600` with `url`/`started_at`/`deadline`/`state: pending` and the same URL, windows `runner-log` before and after (identical), no `session.started`, no `sessions.json`, no window. The relayed URL is polluted (D1). |
| TC-1.19-02 | FAIL (2 of 6 checks fail) | `login` answered `state: pending` with the URL, the child got `example-code`, the second `auth status` answered `loggedIn: true`, but `login --code` answered `failed CF999` and `registry/login.json` stayed behind. |
| TC-1.19-03 | BLOCKED (not run) | Needs the User's own Claude sign-in on the host. |
| TC-1.19-04 | PASS | The expired login made `login --code` answer `CF612` `No login waits; run \`celestia login\` first`, the child and the state were gone, `start` still answered `CF612` with no window and no session, and `--cancel` answered `ok` with `state: none` and stopped the child. |

## TC-1.19-01 — `CF612` blocks the start

Given: `CLAUDE_CONFIG_DIR=$FACTORY_HOME/claude` (fresh, no `settings.json`) answered

```
{"loggedIn": false, "authMethod": "none", ..., "configDirectory": "/Users/admin/.celestia/uat-cf19/claude"}
auth_status_before_exit=1
```

When: `cd "$PRODUCT_ROOT" && "$FACTORY_HOME/bin/celestia" start "$PRODUCT_ROOT/blueprint" --json` answered

```
{"status": "refused", "code": "CF612", "message": "Claude Code is not logged in. Sign in at
https://claude.com/cai/oauth/authorize?code=true&client_id=9d1c250a-…&code_challenge=…&state=… , then run
`celestia login --code <code>`. No session was launched."}
has_url=True  has_code_hint=True
```

`registry/login.json`: `stat -f %Lp` = `600`; keys `['deadline', 'started_at', 'state', 'url']`;
`state='pending'`, `started_at='2026-11-09T18:19:09Z'`, `deadline='2026-11-09T18:29:09Z'`, and its `url`
is the same value the message names.

Windows: `runner-log` before, `runner-log` after, `windows_identical=yes`. `grep -r "session.started"
"$FACTORY_HOME/gate/state/.factory"` found nothing (`gate/state` did not exist, so grep exited `2`);
`sessions.json` is absent. The gate's child was the real binary: `1182 …/tools/claude/2.1.308/claude auth
login`. `celestia login --cancel --json` then answered `ok CF000 state: none` and `pgrep` found no child.

**Defect D1.** The URL in the message and in `login.json` is 937 characters and holds the URL **twice** plus
`\x07` (BEL) and `\x1b` (ESC): Claude Code 2.1.308 prints the sign-in URL as an OSC-8 hyperlink
(`ESC]8;;<url>BEL<url>ESC]8;;BEL`), and `AUTHORIZE_URL` at
`runtime/celestia/shared/api/impl/claude_auth_api.py:28` uses `\S*`, which runs across the BEL to the second
copy. A terminal renders it as one clickable link, but the stored value and the response message are not a
plain URL: paste them from a file or a pipe and the sign-in page does not open. The regex should stop at a
control character, for example `https://claude\.com/cai/oauth/authorize[^\s\x00-\x1f]*`.

## TC-1.19-02 — the code verifies the login

| Command | Answer |
| --- | --- |
| `celestia login --json` | `ok CF000`, `state: pending`, `url: https://claude.com/cai/oauth/authorize?code=true&client_id=cfuat-standin&state=cfuat-standin` |
| `registry/login.json` | mode `600`, `{"url": …, "started_at": "2026-11-09T18:20:41Z", "deadline": "2026-11-09T18:30:41Z", "state": "pending"}` |
| `celestia login --code example-code --json` | `failed CF999`, `Unexpected error; the runner log has the detail`, exit `1` |
| stand-in call log | `auth status loggedIn=false`, `auth login start`, `auth login code=example-code`, `auth status loggedIn=true` |
| `test ! -e registry/login.json` | exit `1`: the file is **still there** (`state: pending`, mode `600`) |
| `pgrep -f "claude auth login"` | nothing |
| `celestia start "$PRODUCT_ROOT/blueprint" --json` | `refused CF604`, `keychain item celestia.acme-uat.app-key is missing`, exit `3` |
| tmux windows / sessions | `runner-log` only; `sessions.json` absent; no `.factory/` |

The second `auth status` did run after the code and answered `loggedIn: true`; the child ended. The two
failed checks are the ones the case asserts: the answer must be `ok` with `state: verified`, and
`registry/login.json` must be gone.

**Defect D2 (blocker for AC 2), reproduced 3 of 3 times.** The runner log shows

```
File ".../modules/auth/usecases/login_coordinator.py", line 132, in _code
    self._clear()
File ".../login_coordinator.py", line 184, in _clear
    self._auth.stop(attempt)
File ".../shared/api/impl/claude_auth_api.py", line 160, in _signal
    os.killpg(process.pid, number)
PermissionError: [Errno 1] Operation not permitted
```

`stop()` closes the PTY master, asks `poll()`, then signals the group; `_signal`
(`claude_auth_api.py:157-160`) suppresses only `ProcessLookupError`, so a child that has already reached
its exit path raises `PermissionError`. `_clear` (`login_coordinator.py:181-188`) unlinks `login.json`
**after** `stop`, so the pending state also stays on disk. `celestia auth --json` run straight after the
same failure answered `ok CF000`, `state: verified`, `method: oauth`, and only then removed the file — the
verification worked; the answer and the clean-up did not. A minimal repro of `start_login` → `submit_code`
→ `status` → `stop` against the stand-in (`evidence/…`, `repro-02-stop.py`) printed
`pid=… poll_before_stop=None`, then `stop raised PermissionError errno=1`, then `poll_after_stop=0`.

## TC-1.19-04 — timeout and cancel

`grep "^login_timeout_min = 1$"` in the scratch copy: exit `0`.

| Command | Answer |
| --- | --- |
| `celestia login --json` | `ok CF000`, `state: pending`, URL; `deadline=2026-11-09T18:23:07Z`; child `2056 python3 /tmp/cfuat-19/tools/claude/2.1.308/claude auth login` |
| wait past the deadline | `waited_until=2026-11-09T18:23:13.662770+00:00` |
| `celestia login --code cafe --json` | `refused CF612`, `No login waits; run \`celestia login\` first` |
| `pgrep -f "claude auth login"` | nothing (exit `1`) |
| `test ! -e registry/login.json` | exit `0`: gone |
| `celestia start … --json` | `refused CF612`, `Claude Code is not logged in. Sign in at https://claude.com/cai/oauth/authorize…, then run \`celestia login --code <code>\`. No session was launched.`, exit `3` |
| tmux windows / sessions | `runner-log` only; `sessions.json` absent |
| `celestia login --cancel --json` (the start's pending login) | `ok CF000`, `state: none` |
| `celestia login --json` then `--cancel --json` | `pending` (child `2266`), then `ok CF000`, `state: none`; no child; `login.json` gone |

The lowered `login_timeout_min` was put back to `10` before the scratch copy went away.

Attempt 1 of this case did not wait (my wait loop used `datetime.UTC` on `/usr/bin/python3` 3.9) and
therefore proved the neighbouring branch instead: `login --code cafe` before the deadline answered
`refused CF612`, `Claude Code did not accept the code; check the code the page showed and run again`, the
child stayed alive and `login.json` stayed `pending`, as the Story's I/O matrix says. That attempt is kept
in `evidence/tc-1.19-04-attempt1-summary.txt`; it is not the case result.

## Evidence

- `evidence/tc-1.19-01-cf612.txt`, `-answer.txt`, `-login.json`, `-login-json.txt`, `windows-before.txt`,
  `windows-after.txt`, `-session-started.txt`, `-login-child.txt`, `-auth-status-before.json`,
  `-guest-auth-after.json`, `-cancel.txt` — the 01 answer, the pending file and its mode, the window lists,
  the absent record and session, the real login child, and both auth reads.
- `evidence/tc-1.19-02-login-start.txt`, `-login.json`, `-login-code.txt`, `-calls.log`, `-child.txt`,
  `-start.txt`, `-windows.txt` — the 02 legs.
- `evidence/tc-1.19-02-probe-*.txt|json|log` plus `repro-02-stop.py` — the failure state the failed code
  left behind, and the 3/3 repro of the `PermissionError`.
- `evidence/tc-1.19-04-login-start.txt`, `-login.json`, `-child-before.txt`, `-timeout-code.txt`,
  `-child-after-timeout.txt`, `-start.txt`, `-windows.txt`, `-login-again.txt`, `-cancel.txt`,
  `-child-after-cancel.txt`, `-calls.log` — the 04 legs.
- `evidence/repro-02-stop.log` — three runs of `repro-02-stop.py`: `poll_before_stop=None`, then
  `stop raised PermissionError errno=1`, then `poll_after_stop=0`. This is the D2 proof.
- `evidence/runner-probe.log` — the 02 probe's runner, with the `PermissionError` traceback from `_code`.
- `evidence/runner-04.log` — the 04 runner; its two tracebacks are the scratch home's expected App-token
  and `gh` failures in the `loop` timers, not the login path. The 02 case's own runner log was overwritten
  by the later 04 run under the one `$EVIDENCE/runner.log` name; the probe log holds the same traceback.
- `evidence/guest-restore.txt` — the guest after the run: scratch homes gone, pin intact, login state,
  keychain items.
- Case scripts: `tc-1.19-01.sh`, `tc-1.19-02.sh`, `tc-1.19-02-probe.sh`, `tc-1.19-04.sh`,
  `guest-restore.sh`, `repro-02-stop.sh`/`repro-02-stop.py`, and the two stand-ins
  `standin-02-claude.py`, `standin-04-claude.py`.

## Case defects found (not patched)

- **C1 (TC-1.19-02, TC-1.19-04).** The `Cleanup` block runs `rm -rf "$RUN_DIR"`, which deletes the run
  folder and its evidence the case requires. Not followed; `AGENTS.md` §9 keeps evidence and the runner
  removes only the scratch trees.
- **C2 (TC-1.19-01).** The `When` pipes `start` into `tee`, so `$?` is `tee`'s, and the case asserts no exit
  code. On this build a refusal exits `3` (seen on the same command in TC-1.19-04).
- **C3 (TC-1.19-01).** The verify `grep -r "session.started" "$FACTORY_HOME/gate/state/.factory"` exits `2`,
  not `1`, when the folder does not exist: "finds nothing" holds, but a run that trusts the exit code would
  read it as an error.
- **C4 (TC-1.19-02).** Its last `When` says the start "launches the shared Agents", but its own layout (stand-in
  tools folder, no gate clone, no App key) refuses the start at the App token. On this layout the start is
  proved to pass the login gate (`CF604`, not `CF612`); the launch itself is BLOCKED, not run.

## Guest login state

| Read | Before the run | After the run |
| --- | --- | --- |
| `~/.celestia/tools/claude/2.1.308/claude auth status --json` (guest's own `~/.claude`) | `loggedIn: false`, `authMethod: none`, exit `1` | `loggedIn: false`, `authMethod: none`, exit `1` |
| same binary, `CLAUDE_CONFIG_DIR=~/.celestia/bmad-labs-celestia-factory-test/claude` | (same as after) | `loggedIn: false`, `authMethod: none`, exit `1` |

The run changed neither read. The instruction's "still reads logged in" cannot hold in this guest: it read
logged out before the run, and there is no `apiKeyHelper` in `~/.claude/settings.json`, `~/.claude.json` or
`~/.zshrc`, so §15's note about the LiteLLM key no longer matches the guest. TC-1.19-01 therefore passed its
Given without a shared credential, which is what the case wanted to prove.

The obsolete keychain item `factory-macos-vm-litellm` is deleted (`find-generic-password` exits `44`).
Nothing in the guest referenced it: no user settings file, no `runtime/config` file, and none of the five
rendered `settings/*.json` templates. The deletion cannot be undone and no secret was printed. The item
`celestia.bmad-labs-celestia-factory-test.app-key` is still present (`exit 0`).

## VM state

Booted headless for this run and stopped with `tart-box stop` after every case had its evidence and the
guest was restored. No `cua-vm` tool was enabled: no case needed the desktop. The guest's own Factory
runner (`~/.celestia/bmad-labs-celestia-factory-test`, pids 619/671) was already running and was left
untouched; no runner, login child, tmux server or scratch home of this run is left.
