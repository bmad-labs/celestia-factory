# UAT run 2026-11-01-01 — Story 1.13

**Cases**: TC-1.13-01 .. TC-1.13-03
**Environment**: scratch home `/tmp/cfuat-13/home` (symlinked from `home/`), a real `runner_app.py`
process with no valid config (so only its timers run, never a session), macOS `caffeinate` and `pmset`.
**Not used**: GitHub, keychain, product repo, Claude Code turns, the User's tmux server.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-1.13-01 the runner holds `caffeinate` and releases it when paused | PASS | `evidence/tc-1301-*.txt`, `runner.log` |
| TC-1.13-02 one battery warning per battery period | BLOCKED | `evidence/tc-1302-pmset.txt` (this Mac draws from AC power) |
| TC-1.13-03 a sleep gap is recorded and a dead session resumes | BLOCKED | the agent cannot suspend the Mac |

## TC-1.13-01 — steps observed

1. Runner: pid 15141 (`MacOS/Python … runner_app.py --home /tmp/cfuat-13/home`), the child of the
   `uv run` wrapper 15139. `evidence/tc-1301-runner-pid.txt` holds it.
2. One loop, no `control.json`: `evidence/tc-1301-held.txt` holds
   `15546 caffeinate -i -m -s -w 15141`, and `ps -o ppid=` on 15546 printed 15141, the runner itself.
3. `control.json` set to `{"paused": true}` and one loop: `evidence/tc-1301-released.txt` is empty, and
   the runner still answered `ps`.
4. `control.json` set to `{"paused": false}` and one loop: `evidence/tc-1301-reheld.txt` holds
   `16381 caffeinate -i -m -s -w 15141`, the same runner pid.
5. `kill 15141`: `evidence/tc-1301-stopped.txt` is empty, so `-w` ended `caffeinate` with the runner.
6. `grep -c "not held awake" runner.log` printed 0: no power call failed during the run.

## Findings

1. **`pgrep -f runner_app.py` names the `uv run` wrapper first.** The runner pid that `caffeinate -w`
   names is the Python child. The case now reads the pid of the `MacOS/Python` process; the first
   attempt compared the wrapper pid and would have failed on a correct product.
2. **TC-1.13-02 needs a Mac on battery.** This Mac drew from `AC Power` for the run, and the agent
   must not unplug it. The unit tests pin the once-per-period rule; the User confirms it on battery.
3. **TC-1.13-03 needs a real suspend.** `pmset sleepnow` needs administrator rights and would suspend
   the session running the case. The unit and runner tests pin the record, the interval and the
   recovery pass; the User confirms it across a real sleep.
