# UAT run 2026-11-10-02 — TC-1.19-02 rerun

Rerun of one case only: `TC-1.19-02` for Story 1.19, after the two defects of run `2026-11-10-01` were fixed
(D1, URL ran across the OSC-8 control bytes; D2, a finished login child made `login --code` answer `CF999`).
No source edit and no commit in this run.

Guest: Tart VM `factory-lab` (macOS 15.7.7), booted headless with `tart-box start`; no desktop step, so no
screen was read. Branch under test: `feat/1-19-login-protocol` with the uncommitted fixes, synced host →
guest with the §15 `rsync`. Guest clock: `2026-11-09T18:36Z`.

Real parts: the runner (`runner_app.py` from a scratch `runtime/` copy), the `celestia` CLI, the RPC socket,
the private tmux server `-L celestia`. Stand-in part: `claude` at `/tmp/cfuat-19/tools/claude/2.1.308/claude`,
never the guest's real `~/.celestia/tools/claude`. The stand-in prints the authorize URL in the shape Claude
Code 2.1.308 uses, an OSC-8 hyperlink `ESC]8;;<url>BEL<url>ESC]8;;BEL`, and exits as soon as the code
arrives, so the stop meets a finished child. `CLAUDE_CONFIG_DIR` is `/tmp/cfuat-19/home/claude`, so the
guest's own `~/.claude` login is never read or changed.

## Verdict

**TC-1.19-02 — PASS (6 of 6 checks).** Both defects are gone on this build.

| # | Check | Observed |
| --- | --- | --- |
| 1 | `login` answers `state: pending` with the authorize URL | `ok CF000`, `state: pending`, `url` 92 chars, 1 URL copy, no control bytes |
| 2 | `registry/login.json` mode `0600`, one clean URL | mode `600`; keys `deadline,started_at,state,url`; `url` 92 chars, 1 copy, `url_control_bytes=[]`, `file_control_bytes=[]`; `url_matches_answer=True` |
| 3 | the code reaches the waiting child and `login --code` answers `ok` `verified` | `ok CF000`, `state: verified`, `Claude Code is logged in.`, exit `0` |
| 4 | `claude auth status` read again after the code, `loggedIn: true` | calls: `auth status loggedIn=false`, `auth login start`, `auth login code=example-code`, `auth status loggedIn=true` |
| 5 | `registry/login.json` gone and the login child ended | `test ! -e` exit `0`; `pgrep -f "claude auth login"` exit `1`, no output |
| 6 | `start` goes past the login gate | `refused CF604`, `keychain item celestia.acme-uat.app-key is missing`, exit `3` — not `CF612` |

`start` stops at the App token, not at the login gate: this layout has no App key, which is case defect C4
from run `2026-11-10-01` and unchanged. The launch of the shared Agents stays BLOCKED on that key.

## Commands and values

```
$FACTORY_HOME/bin/celestia status                → exit 0, "Running. No Agent runs yet."
test ! -e $FACTORY_HOME/registry/login.json      → exit 0
$FACTORY_HOME/bin/celestia login --json           → ok CF000, state pending, url …authorize?code=true&client_id=cfuat-standin&state=cfuat-standin
stat -f %Lp $FACTORY_HOME/registry/login.json     → 600
$FACTORY_HOME/bin/celestia login --code example-code --json
                                                  → ok CF000, state verified, "Claude Code is logged in.", exit 0
test ! -e $FACTORY_HOME/registry/login.json       → exit 0 (gone)
pgrep -f "claude auth login"                      → nothing (exit 1)
grep -E "PermissionError|CF999|Traceback|Unexpected error" runner.log → 0 lines
celestia start $PRODUCT_ROOT/blueprint --json      → refused CF604, exit 3, start_past_login_gate=True
tmux -L celestia list-windows -t factory          → runner-log
$FACTORY_HOME/registry/sessions.json              → absent
```

The runner log holds one login line, `a Claude Code login waits for its code`, and no traceback. D2's
`PermissionError` at `_signal` no longer appears, and `registry/login.json` is gone after the answer.

## D1 fix is falsifiable

`probe-url-regex.py` reads the stand-in's PTY output once and matches both regexes against the same bytes
(`evidence/tc-1.19-02-url-regex-probe.txt`):

```
old_\S*: length=191 copies=2 control_bytes=['0x7', '0x1b', '0x7']  old_\S*_equals_clean_url=False
new_control_stop: length=92 copies=1 control_bytes=[]              new_control_stop_equals_clean_url=True
pty_output_contains_esc=True pty_output_contains_bel=True
```

The old pattern reproduces D1 on the same bytes the new one handles: 191 chars, the URL twice, BEL and ESC.
The shipped pattern at `runtime/celestia/shared/api/impl/claude_auth_api.py:30` returns the clean 92-char URL.

## Evidence

In `evidence/`:

- `runner.log` — the whole run's runner log; no `PermissionError`, no `CF999`, no traceback.
- `tc-1.19-02-login-start.txt`, `-login-answer-check.txt` — the `login` answer and its parsed values.
- `tc-1.19-02-login.json`, `-login-json-check.txt` — the pending file (`-rw-------`, mode `600`) and the
  clean-URL check: 1 copy, no control bytes in the value or in the raw file, url equals the answer's url.
- `tc-1.19-02-calls-after-start.log`, `-child-before.txt` — `auth status loggedIn=false`, `auth login start`,
  and the live child `…/cfuat-19/tools/claude/2.1.308/claude auth login`.
- `tc-1.19-02-login-code.txt`, `-code-answer-check.txt` — `ok CF000`, `state: verified`.
- `tc-1.19-02-calls.log`, `-calls-check.txt` — `code_fed=True`, `second_status_after_code=True`,
  `last_status_logged_in=True`.
- `tc-1.19-02-child-after.txt` — empty, `pgrep` exit `1`.
- `tc-1.19-02-runner-errors.txt` — empty (0 lines).
- `tc-1.19-02-start.txt`, `-start-check.txt` — `CF604`, `start_past_login_gate=True`.
- `tc-1.19-02-windows.txt` — `runner-log`; `-session-started.txt` — nothing found (grep exit `2`, folder
  absent, case defect C3).
- `tc-1.19-02-url-regex-probe.txt` — the old/new regex comparison above.
- `tc-1.19-02-config.txt`, `-status.txt`, `-runner-pid.txt`, `-standin-version.txt` — the scratch config
  (`login_timeout_min = 10`, `open_browser = false`, pin `2.1.308`), the runner answer and its pid.
- `guest-restore.txt` — the guest after the run.

Case scripts: `tc-1.19-02.sh`, `standin-02-claude.py`, `probe-url-regex.py`, `guest-restore.sh`.
`run.log` is the run's console output.

## Case defects (not patched)

- **C1.** The case `Cleanup` runs `rm -rf "$RUN_DIR"`, which deletes the evidence the case requires. Not
  followed; the scratch tree is `/tmp/cfuat-19` and only it is removed.
- **C3.** The `session.started` verify greps a folder that may not exist, so it exits `2`, not `1`.
- **C4.** The last `When` says the start "launches the shared Agents". This layout has no App key and no
  gate clone, so the start is proven to pass the login gate (`CF604`) and the launch is BLOCKED.

## Guest restore

`guest-restore.txt`:

- `/tmp/cfuat-19` gone; no `cfuat-19` process; no `celestia` tmux server.
- Real pin `~/.celestia/tools/claude/2.1.308/claude` untouched, `--version` `2.1.308 (Claude Code)`.
- Guest `~/.claude` and factory home both `loggedIn: false`, `authMethod: none`, exit `1` — unchanged.
- Keychain item `celestia.bmad-labs-celestia-factory-test.app-key` still present (exit `0`).
- The guest's own Factory runner (pids 568/641) was left untouched.

## VM state

Booted headless with `tart-box start` and stopped with `tart-box stop` after the evidence was copied and the
guest was restored. `tart-box status` after the stop: `factory-lab is off`, relay on, guest bridge off. No
`cua-vm` tool was enabled: this case needs no desktop.
