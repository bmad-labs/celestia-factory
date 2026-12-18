# Review 1.19 — Blind Hunter, round 1

- Story: 1.19 "Log in to Claude Code before the Factory starts".
- Diff: `961b4477^..07c2b3c5`. Current code checked at `9e8f2e7b`, including `81167617` (the code step waits for the child to end) and the Epic 9 changes to `runner_app.py`, `cli_app.py`, `launch_session_handler.py`.
- Lens: Blind Hunter. No trust in the author's record.
- Reviewer: Opus 5.5, effort high. Date 2026-12-17.
- Paths below are under `runtime/celestia/` unless they say otherwise.

## Method

- Read the Story code at `9e8f2e7b` with `git archive` into a scratch copy. Did not use the working tree.
- Read AC 1-5 (`epics.md:815-836`) and AD-25 (`ARCHITECTURE-SPINE.md:598-611`).
- Followed every caller of `LaunchSessionCommand` to see where a `CF612` message goes.
- Ran the Story tests in the scratch copy: `modules/auth`, `shared/api/impl/test_claude_auth_api.py`, `shared/domain/rules/test_login_state.py`. Result: 36 passed.
- Added two probe tests in the scratch copy only (removed after). Both passed, so both defects are real:
  - `require_login()` with a logged-out fake raises `FactoryError` whose `str()` holds the URL, and starts one login child (BH1).
  - After a refused code, with a child that ended, `start` answers `pending` with the same URL; the child is not stopped (BH2).
- Checked Claude Code `Read` deny coverage in the Claude Code docs (Context7, `/websites/code_claude`, "What Read and Edit rules cover").
- No real login, no clipboard, no browser, no VM.

## Findings

### BH1 — high — `CF612` message carries the authorize URL into logs, records and Agent answers

`modules/auth/usecases/login_coordinator.py:95-98`

```python
raise FactoryError(
    ErrorCode.LOGIN_REQUIRED,
    f"Claude Code is not logged in. {_sign_in(url)} No session was launched.",
)
```

`require_login()` is the gate for `start` and for every launch. The same exception, with the URL in `message`, goes to every launch caller. Some callers log it or write it to a record:

| Caller | `file:line` | Where the URL goes |
| --- | --- | --- |
| Loop re-dispatch | `modules/delivery/usecases/reconcile_runs_usecase.py:123` `logger.warning("%s: the re-dispatch was refused: %s", run.story_id, error)` | Runner log, once per loop (60 s) while a claimed Story waits. `str(FactoryError)` is the message (`utils/factory_error.py:10`). |
| Claim dispatch | `modules/story/usecases/set_run_state_usecase.py:213` `logger.warning("%s: the dispatch after the claim was refused: %s", request.story_id, error)` | Runner log. |
| Lab create (`agent.request`) | `modules/delivery/usecases/execute_request_usecase.py:322-324` then `:2352` `"message": error.message` | `requests.jsonl` Factory record (`request-refused.message`), and the Agent's `inbox.jsonl` item `summary` (first 200 chars). |
| Lab relaunch at start | `modules/control/usecases/start_factory_usecase.py:494-496` `message = f"{agent_id} was not launched: {error.message}"` | Runner log and the health store. |

What is wrong:
- AC 5: "any Factory record, log or `.factory/` file … holds no URL". It fails when Claude Code logs out during a run, which is the case the launch gate exists for (AD-25 "before every launch").
- AD-25: the URL is for the User's process tree only. Here an Agent gets it in a refusal record and its inbox.
- A timer or an Agent request starts a `claude auth login` child (`_begin`, `login_coordinator.py:92`) that no User asked for.
- The test `test_should_not_put_the_url_the_code_or_a_token_in_a_log_or_a_record` (`modules/auth/usecases/test_login_coordinator.py:256`) calls only the coordinator. It never calls `require_login()` or a launch caller, so it gives a false pass of AC 5.

Suggested fix:
- Keep the URL out of the exception message. Give the launch gate a URL-free `CF612` message ("run `celestia login`") and do not start a child from a launch.
- Let only `control.start` (a User call) name the URL. Put it in `data.url` or build the message in the start use case, not in a shared exception.
- Add a test per caller above: a `CF612` from the launch leaves no URL in `caplog`, `requests.jsonl`, `inbox.jsonl` or the health store.

### BH2 — medium — a refused code leaves a dead child as the pending login

`modules/auth/usecases/login_coordinator.py:133-139`

```python
if not self._attempt.child.wait_for_end(LOGIN_CODE_TIMEOUT):
    logger.warning("the login child did not end after the code; reading its state as it stands")
status = self._auth.status(config.factory.claude_code_version)
if status.logged_in:
    self._clear()
    return LoginPresenter(LoginState.VERIFIED, message=VERIFIED)
raise FactoryError(ErrorCode.LOGIN_REQUIRED, CODE_REFUSED)
```

What is wrong:
- The comment above says the child "ends without one" when the code fails. Then `_attempt` and `registry/login.json` stay. `_live()` (`:166`) checks only `self._attempt is None` and the deadline, never whether the child still runs.
- Next `celestia login` answers `pending` with the same URL and "A login waits" (`:115-118`). `start` names the same dead URL in `CF612`. `--code` writes to a PTY with no reader. The User loops until `--cancel` or the 10-minute deadline.
- `CODE_REFUSED` tells the User to "run again", which feeds the dead child.
- The test `test_should_refuse_cf612_and_keep_the_login_when_the_code_is_not_accepted` (`test_login_coordinator.py:156`) asserts this wrong state. Its `FakeLoginChild` says it ended (`ends=True`, `fakes.py:11`), yet the test wants `PENDING`. Probe test confirmed: `start` again gives `pending`, `starts == 1`, `stops == 0`.

Suggested fix: when `wait_for_end` returns `True` and status is not logged in, call `_clear()` and say "run `celestia login` again". Add `alive()` to `LoginChild` and use it in `_live()`. Change the test to expect `NONE` and a stopped child.

### BH3 — high — the timeout does not stop the child; only a later call does

`modules/auth/usecases/login_coordinator.py:166-168`

```python
if self._attempt is None or session.expired(self._now()):
    self._clear()
    return None
```

What is wrong:
- AC 4: "a login that is not finished within the timeout … the process is stopped, the state is cleared". AD-25 "Prevents: … a login left running after the User gives up".
- The only stop at the deadline is this lazy check inside `_live()`. No timer calls it (`runner_app.py:459-460` wires the coordinator; no timer entry names it). A User who gives up and never calls again leaves `claude auth login` running and `registry/login.json` on disk past the deadline, until the next `control.*` call or launch.
- The test `test_should_stop_the_child_and_clear_the_state_when_the_deadline_passes` (`test_login_coordinator.py:203`) moves the clock and then calls `status`. It proves the lazy check, not a stop at the deadline.

Suggested fix: add an `expire()` method and run it from the 5 s tick timer (or a timer set at `_begin`). Test: start, move the clock past the deadline, run the tick only, then assert the child stopped and the file is gone.

### BH4 — medium — a refused code never says what the page or the child said

`modules/auth/usecases/login_coordinator.py:30`

```python
CODE_REFUSED = "Claude Code did not accept the code; check the code the page showed and run again"
```

What is wrong: AD-25 "Verification … on failure the message names what the page said". After `submit_code` nothing reads the PTY again (`shared/api/impl/claude_auth_api.py:121-122`), so the reason (wrong code, expired code, network error) is lost. The User cannot tell a typo from an expired code.

Suggested fix: after the child ends, read what is left on the master, keep the last error line, remove any URL or code-shaped text, and put that line in the message. Test with a child that prints a known error.

### BH5 — medium — "the User" is any process outside a registered session chain

`shared/domain/rules/bind_caller.py:15-20`

```python
by_pid = {session.pid: session for session in sessions}
for pid in chain:
    session = by_pid.get(pid)
    if session is not None:
        return Caller(session.agent_id, session.role, session.session_id)
return Caller()
```

What is wrong:
- AD-25: "Only the User's own process tree may call them: no Agent, no Role." `control.auth` and `control.login` rely on `_refusal()` (`shared/transports/rpc/rpc_server.py:219-235`), which trusts this binder.
- An Agent with Bash can leave its chain: a detached process that its parent leaves (reparented to launchd), or a window made with `tmux -L celestia new-window` (parent is the tmux server, not the session). That process binds as the User. It can read the URL with `control.auth`, or cancel the User's login.
- The binder is older than this Story (AD-2). The Story is the first to put a secret behind it. `test_should_refuse_cf201_when_an_agent_calls_the_login` (`modules/auth/test_auth_socket.py:73`) covers only a direct child of the session.

Suggested fix: for `control.auth` and `control.login`, also refuse a peer whose chain holds the Factory tmux server pid, or whose chain reaches launchd with no terminal session leader of the User. Raise it with `bmad-correct-course` if AD-2 must change. A deferred item is acceptable with a named owner.

### BH6 — low — the `login.json` deny is a `Read` rule only

`shared/domain/rules/render_settings.py:79`

```python
return f"Read(/{home}/{LOGIN_FILE})"
```

What is wrong: Claude Code applies `Read` deny to its file tools and to Bash commands it can parse (`cat`, `head`). It does not apply to a script that opens the file (`python3 -c "print(open(...).read())"`) or `grep -r` from the folder (Claude Code docs, "What Read and Edit rules cover"). AC 5 says "denied to every session". The sandbox is `[POST-MVP]`, so the `Read` rule is the MVP stand-in.

Suggested fix: write this limit in the spec and in `designs/` so nobody counts the rule as a full block. Optional: a `guarding` PreToolUse check that refuses a Bash command naming `registry/login.json`.

### BH7 — low — the PTY is never read after the URL

`shared/api/impl/claude_auth_api.py:110-119`

```python
child = PtyLoginChild(process, master)
read_timeout = min(timeout, self._url_timeout)
url = _authorize_url(master, read_timeout)
```

What is wrong: after the URL, nobody reads the master for up to 10 minutes. The PTY output buffer is small. A child that writes more (redraw, prompt, echo of the pasted code) blocks on its write and never takes the code; then `wait_for_end` runs out and the User gets `CODE_REFUSED`. The code step was only proved with a stand-in that exits when the code arrives (`tests/uat/run/2026-11-10-02/summary.md`); TC-1.19-03 with the real Claude Code 2.1.308 is BLOCKED.

Suggested fix: drain the master in a small reader thread, or drain before `write` and while waiting in `wait_for_end`. Run TC-1.19-02 once with the real pinned binary.

### BH8 — low — the login answers have no margin inside `RUNNER_ANSWER_TIMEOUT`

`shared/domain/constants/timings.py:120`

```python
LOGIN_CODE_TIMEOUT = RUNNER_ANSWER_TIMEOUT - CLAUDE_AUTH_STATUS_TIMEOUT
```

What is wrong:
- `code`: 20 s wait + 10 s status = 30 s = `RUNNER_ANSWER_TIMEOUT` (`:74`), plus the write and the socket round trip. The CLI times out first when both waits run long.
- `start`: `_start` reads status (10 s) and then `start_login` waits for the URL (`LOGIN_URL_TIMEOUT` 20 s, `:114`) = 30 s, same problem. The User gets a socket timeout while the runner keeps a child.

Suggested fix: subtract a fixed margin (for example 2 s) and state it, or give the CLI a longer timeout for `control.login`.

### BH9 — low — a runner restart drops the pending login with no word to the User

`modules/auth/usecases/login_coordinator.py:166`

```python
if self._attempt is None or session.expired(self._now()):
```

What is wrong: `_attempt` lives in memory only. The runner restarts by design (loop `restart_runner`, deploy, launchd reload). After a restart `_live()` deletes `login.json`, and the User's `--code` answers "No login waits". Runner shutdown does not stop the child either; it depends on the child seeing EOF on its PTY (not verified).

Suggested fix: stop the attempt on runner close. When a restart drops a pending login, keep a URL-free note so `celestia login --code` says "the runner restarted; run `celestia login` again".

### BH10 — low — the code and the URL travel in argv

`shared/transports/cli/login_command.py:37`

```python
run([OPEN_COMMAND, url], capture_output=True, check=False)
```

What is wrong: `open <url>` puts the URL in an argv that any process of the same user can read with `ps`, including Agents. `celestia login --code <code>` (`apps/cli_app.py:152`) puts the code in the User's shell history and argv. The code is short-lived, and AC 2 names `--code`, so the risk is small.

Suggested fix: accept `--code -` to read the code from stdin, and say so in the help. Keep `open` as is, or pass the URL through a file the browser opens.

## What blocks the Story

| Finding | Severity | Blocks | Reason |
| --- | --- | --- | --- |
| BH1 | high | yes | Breaks AC 5 and AD-25: URL in the runner log, in `requests.jsonl`, and in an Agent's inbox. The AC 5 test is a false pass. |
| BH3 | high | yes | Breaks AC 4 and the AD-25 "Prevents" line: the child runs past the deadline. |
| BH2 | medium | fix in this round | Small fix; a refused code traps the User, and the test asserts the wrong state. |
| BH4 | medium | may defer | AD-25 message rule; needs BH7 drain first. |
| BH5 | medium | may defer | Older binder (AD-2); needs a design item with an owner. |
| BH6 | low | may defer | Accepted MVP stand-in; record the limit. |
| BH7 | low | may defer | Needs the real-binary UAT to measure. |
| BH8 | low | may defer | |
| BH9 | low | may defer | |
| BH10 | low | may defer | |

## Counts

- High: 2 (BH1, BH3).
- Medium: 3 (BH2, BH4, BH5).
- Low: 5 (BH6-BH10).

## Verdict

**FAIL.** BH1 and BH3 break AC 5 and AC 4. Fix BH1, BH2 and BH3, with tests that would fail on the current code, before the Story closes.
