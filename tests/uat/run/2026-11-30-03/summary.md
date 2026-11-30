# Story 8.5 UAT run 2026-11-30-03

Run on the VM `factory-lab` (guest `192.168.64.50`), booted with its window (`tart-box gui`).
All case blocks ran in a Terminal window inside the GUI session, so `claude auth status` saw the
login keychain. No Claude turn was spent and no court ran.

## Deployment facts

- Guest product repo: `/Users/admin/uat/celestia-factory-test`, checked out at `85d0b8e`
  (`origin/main`, "chore: deploy the auth before start and drop bytecode").
- Deployed runtime the shim runs: `runtime/b4611b81543b6c45637307bcc8ef000da03690f0`, and
  `registry/runtime.json` says `"sha": "b4611b8...", "deployed_at": "2026-11-30T03:53:04Z"`.
  `grep -c "^def _auth_without_runner" .../apps/cli_app.py` prints `1`, and
  `grep -c "^def auth_before_runner" .../shared/transports/cli/login_command.py` prints `1`.
- Two older runtimes stay in `runtime/` (`512213f`, `5a5d07b`). The shim names `b4611b8`.
- Two facts differ from the dispatch brief. It named `origin/main = 26ab0dd`; that commit exists in
  neither repo, and the real `origin/main` is `85d0b8e`. The working tree had been at `ccabfc8`, whose
  `.factory-runtime/` did not carry the Story (`grep` printed `0`). This run ran
  `git checkout origin/main` in the guest product repo before case 01, so the case preconditions hold.
- Claude sign-in reads `loggedIn: true`, `authMethod: claude.ai`, `email tannt@example.com`,
  `subscriptionType: team` (`tc-8501-status.json`).

## TC-8.5-01 — The sign-in reads before the first start: PASS

| Assertion | Observed |
| --- | --- |
| No runner serves the home | `tc-8501-runner-pids.txt` empty |
| GUI session reads the sign-in | `tc-8501-status.json` holds `"loggedIn": true` |
| `celestia auth --json` answers the state and exits 0 | `CF000 verified`, `tc-8501-exit.txt` = `0` |
| Plain sentence | `Claude Code is logged in.` (plain exit `0`) |
| No `CF601` | `grep -c CF601` = `0` in both files, grep exit 1 |
| Answer is the CLI's read, not `control.auth` | `"method" in data` = `False` |
| GUI session is the session that read true | `tc-8501-screen.png`: Terminal window, prompt, `"loggedIn": true`, `CF000`, exit `0` |

Raw: `{"status": "ok", "code": "CF000", "message": "Claude Code is logged in.", "data": {"state": "verified"}}`

## TC-8.5-02 — `CF612` names `celestia start`: PASS

Scratch home was `$RUN_DIR/scratch-home` with an empty `claude/`; guest login untouched.

| Assertion | Observed |
| --- | --- |
| No runner serves the scratch home | `tc-8502-runner-pids.txt` empty |
| No sign-in in the scratch config | `tc-8502-status.json` holds `"loggedIn": false` |
| Guest login still true | `tc-8502-guest-status.json` holds `"loggedIn": true` |
| Stale authorize URL seeded | `grep -c https://claude.com/cai/oauth/authorize` = `1` |
| `CF612` names `celestia start`, exit 3 | `CF612`, `celestia start` present, `tc-8502-exit.txt` = `3` |
| No URL, no `--code`, no `data` | `http` False, `--code` False, `data` False |
| Stale login file unchanged | `cmp -s` exit `0` |

Exact sentence: `Claude Code is not logged in. Run `celestia start`: it starts the runner and prints the authorize URL to open.`

## TC-8.5-03 — Both paths agree on the same machine: PASS

| Assertion | Observed |
| --- | --- |
| Start refuses the empty Blueprint with `CF604`, exit 3 | `tc-8503-start.json` code `CF604`, `tc-8503-start-exit.txt` = `3`, stderr empty |
| Runner stays listening | runner answer carries `"method": "claude.ai"`, so the socket served `control.auth` |
| Factory is signed in | `auth status` holds `"loggedIn": true` |
| Runner answer shape | `CF000`, `verified`, `method` True, `url` False |
| Local answer shape | `CF000`, `verified`, `method` False, `url` False |
| States agree | `tc-8503-compare.txt`: `states-agree True` |

The `CF604` sentence: `The Blueprint at /Users/admin/uat/celestia-factory-test/uat-empty-blueprint has no intent, no PRD, no architecture, no technical design; add them and start again`

## State after the run

- No runner is up. `pgrep -f runner_app.py` prints nothing and `registry/runner.sock` is gone.
- `uat-empty-blueprint/` removed; `scratch-home/` and `run/tools/` removed. Cases 01 and 03 changed no
  product state.
- The VM stays up. The guest product repo stays checked out at `85d0b8e`.

## Notes

- `celestia start`/`stop` print `Budget used today: 99 %. Guard on: claims stopped. 1 health problem.`
  This is pre-existing meter state, not a case result (`tc-8501-stop.txt`, `tc-8503-stop.txt`).
- A synthetic scroll into the case 03 Terminal window typed stray text at its prompt. It was cleared
  with `Ctrl-U` and nothing ran.
