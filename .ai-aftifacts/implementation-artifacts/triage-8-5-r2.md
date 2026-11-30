# Triage — Story 8.5, round 2

Head: `4b81f62`. The verifier passed the gates and the AC map, and the Edge Cases lens then found that the
remedy the fix prints does not work. The verifier's PASS does not cover the sentence, only the code branch.

## Fix now

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| N1 | high | `apps/cli_app.py:341-344` | The `CF607` sentence says to run `celestia install-check` "to install the pinned version". `install-check` installs nothing (`install_check.py:70`: "Nothing was installed."), and its own install line for Claude is `run celestia start` (`install_check.py:22`). The User is sent in a circle | Name `celestia start` in the sentence: it installs the pinned version (`prepare_claude_code_usecase.py:55-58`) and then prints the sign-in step. Keep `CF607` |
| N2 | medium | `shared/api/impl/claude_auth_api.py:62-87` | `status()` raises `CF999` for a missing binary, a `TimeoutExpired` and unparseable output alike, so a 10 s timeout or a broken JSON answer would be reported as "tool missing" once the fix maps the error class | Decide the `CF607` branch by the binary's existence before the call, not by the exception. A present binary whose read fails stays `CF999`, with a sentence that fits a machine with no runner (`run celestia start and read its log`, not "the runner log has the detail") |
| N3 | medium | `shared/transports/cli/login_command.py` `login`, `--code`, `--cancel` | With no runner they answer `CF612` "Claude Code is not logged in" without reading any state, so a signed-in machine is told a falsehood | Answer `CF601` with a sentence that names `celestia start`, and claim no sign-in state. `CF612` stays for the `auth` path, which reaches it from a real read |

## Deferred, with the reason

| Finding | Reason |
| --- | --- |
| A second `celestia start` during an install can remove the live staging folder | Installer concurrency lives in `control`'s install API, not in the CLI's message. It needs its own Story with a lock, and this Story cannot prove a fix for it |
| `install-check` judges the pinned Claude by `--version` only, so a pin that answers the version but fails `auth status` passes the check | Pre-existing depth of `install-check`, unrelated to the sign-in read. `celestia start`'s own smoke test is the check that catches it (`prepare_claude_code_usecase.py:45-50`), which is why N1 names `start` |

## Round rule

N1 decides the Story: the fix currently prints a command that cannot repair the state it reports. After this
batch: gates, the mutants, one verifier pass, and two lenses (the diff is production code, but small and
confined to two files).
