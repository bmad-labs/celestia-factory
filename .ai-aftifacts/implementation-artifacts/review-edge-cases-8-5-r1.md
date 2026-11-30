# Edge cases — Story 8.5, round 1

Lens: Edge Cases Hunter. Scope: `git diff f7dafd3..282953c` on `feat/8-5-auth-before-first-start`
(head `282953c`, tree clean at review time).

Method: read the diff and the code it calls (`cli_app.py`, `runner_commands.py`,
`runner_rpc_api.py`, `claude_auth_api.py`, `login_command.py`, `login_coordinator.py`,
`read_auth_status_usecase.py`). Ran the real CLI on a scratch repo under `/tmp` with
`FACTORY_HOME` pointed at throwaway homes: no runner, no product `factory.toml`. No VM, no runner,
nothing left running.

## Corners asked

| Corner | Answer |
| --- | --- |
| No `factory.toml` at all | Yes. Config is never loaded on this path; `pin_of` falls back and the read works. Verified locally: `CF612`, exit 3. |
| `factory.toml` fails validation | Yes for the answer, no for the pin. The file is never validated here, so `auth` answers, but a broken pin key silently falls back to `DEFAULT_PIN` (F9). |
| Stale socket from a killed runner | Yes. `connect` refuses, `call_runner` answers `CF601`, the local read runs. |
| Runner starting, not answering | Partly. The fallback is right, the sentence is wrong: it says run `celestia start` while `start` is booting, and can block 30 s + 10 s (F2). |
| `--json` vs human line | Same state, except `method` (F3). No `url` leak: verified `CF612` output has no `data` and no `url`. |
| `claude auth status` slow, or JSON on stderr | No. Both end in `CF999` naming a runner log that cannot exist (F6, F7). |
| Runner `NONE`, local read `VERIFIED` | Yes by design: the runner answer wins, the local read never runs (test asserts `statuses == 0`). The divergence is not reported to the User. |
| `auth` outside a product repo | Yes: `CF101` "Run celestia inside the product repo", exit 2. `FACTORY_HOME` in the environment bypasses the repo probe. Clear, acceptable. |
| `login --code` with no runner | Refuses, but with the wrong next step: `CF601` "run the command again in a minute" (F4). |
| `CF612` exit code | Exit 3 (`Status.REFUSED`), shared with six other codes; AC 2 states no exit code (F5). |

## Findings

Highest: F1. A fresh home with no installed pinned `claude` answers `CF999` and points at a runner
log that does not exist. This is the Story's own first-run situation.

1. **F1 · high** — `runtime/celestia/apps/cli_app.py:335`: the use case raises `CF999` when the
   pinned binary is absent (`claude_auth_api.py:73-76`), and no runner means no log. Verified:
   `{"code": "CF999", "message": "claude auth status --json did not answer; the runner log has the
   detail"}`, exit 1. Fix: catch `FactoryError` here and answer `CF607` naming
   `celestia install-check`, or replace the "runner log" sentence with that command.

2. **F2 · medium** — `runtime/celestia/apps/cli_app.py:298`: every `CF601` is read as "no runner",
   including the 30 s answer timeout, a non-JSON answer and a dropped call
   (`runner_rpc_api.py:50-58`). A runner that is booting or stalled sends the User to a second
   `celestia start`, and the call can block 40 s before it answers. Fix: choose the local read only
   when `runner.is_running()` is false, and keep `CF601` when the socket listens but does not answer.

3. **F3 · medium** — `runtime/celestia/modules/auth/usecases/read_auth_status_usecase.py:30`:
   returns `LoginPresenter` (`{"state"}`) while `control.auth` returns `AuthPresenter`
   (`{"state", "method"}`, `auth_presenter.py:20`). AC 3 says both paths agree; `data.method` is
   gone and the human line loses `(oauth)` (`login_command.py:41`). Fix: build
   `AuthPresenter(state, status.method)` in the use case.

4. **F4 · medium** — `runtime/celestia/apps/cli_app.py:312`: `login` and `login --code` with no
   runner answer `CF601` "The Factory runner is not running; run the command again in a minute".
   Verified with `login --code 123456`, exit 1. The code can never apply and the message does not
   name `celestia start`. Fix: in the login branch, on `RUNNER_UNAVAILABLE` answer `CF612` with the
   sentence that names `celestia start` (no URL, no code echo).

5. **F5 · medium** — `runtime/celestia/utils/error_codes.py:226-230` with
   `epics.md:2141-2142`: AC 2 states no exit code. `CF612` is `REFUSED`, so exit 3 — the same value
   as `CF201`, `CF604`, `CF605`, `CF607`, `CF608`, `CF609`, `CF610`, and the human line carries no
   code. Fix: state "exit 3" in AC 2 through `bmad-correct-course`, and say in the Story that a
   script reads `code` from `celestia auth --json`.

6. **F6 · low** — `runtime/celestia/shared/api/impl/claude_auth_api.py:78-84`: only stdout is
   parsed. A `claude` that writes its status JSON to stderr answers `CF999` "printed no login state;
   the runner log has the detail" — the same dead-end pointer as F1. Fix: parse stderr when stdout
   holds no JSON, and put its first line in the message.

7. **F7 · low** — `runtime/celestia/apps/cli_app.py:335` with `timings.py:104`: a signed-in
   `claude auth status` slower than 10 s answers `CF999`, exit 1, indistinguishable from a broken
   install. AC 1 promises the state and exit 0. Fix: one retry at a longer bound, or a
   "the status read timed out; run again" answer that is not `CF999`.

8. **F8 · low** — `runtime/celestia/apps/cli_app.py:295` and `:333`: `_factory_home` runs twice per
   `auth`, so two `git remote get-url` subprocesses, and a socket path over 103 bytes answers
   `CF101` before a local read that needs no socket. Fix: build `home` once in `_auth_command` and
   pass it to `RunnerRpcApi` and to the local read.

9. **F9 · low** — `runtime/celestia/shared/transports/cli/claude_pin.py:40-42`: a `factory.toml`
   that exists but holds no readable `claude_code_version` silently falls back to `DEFAULT_PIN`, so
   `auth` can read a different Claude install than the runner would. Fix: report `CF608` when the
   file exists and the key is unreadable; keep the default only when the file is absent.

## Deletion check

Removed code: the old `_runner_for` body, now `_factory_home` plus a one-line wrapper. No contract
lost. No finding.

## Smell check

No new smell from this diff. The duplicate home probe (F8) is the only shape worth a second look.

## Not verified

- The VM UAT cases `TC-8.5-01..03` were not run; this review is static plus local scratch runs.
- The tests in the diff were read, not executed. `pytest`, `ruff` and `node --test` were not run,
  because the review changes nothing.
