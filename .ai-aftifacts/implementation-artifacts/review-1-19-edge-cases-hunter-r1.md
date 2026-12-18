# Review 1.19 — Edge Cases Hunter, round 1

Story: 1.19 "Log in to Claude Code before the Factory starts". Diff `961b4477^..07c2b3c5`. Code read at
`9e8f2e7b`, which includes `81167617` (the code step waits for the child to end).
Lens: forgotten corner cases only. Reviewer model: Opus 5.5, effort high.

## Verdict

**FAIL.** One high finding (EC1) blocks: the login deadline is not enforced. A child and `registry/login.json`
live past the deadline until some caller happens to ask. AC 4, AD-25 and the spec I/O matrix say the child is
stopped at the timeout.

| Severity | Count | Ids |
| --- | --- | --- |
| high | 1 | EC1 |
| medium | 3 | EC2, EC3, EC4 |
| low | 7 | EC5 … EC11 |

Blocks: EC1. Fix with it (same function, small): EC3. Can be deferred: EC2, EC4, EC5 … EC11.

## How the findings were proved

Scratch copy: `git archive 9e8f2e7b` into the session scratchpad. A stand-in `claude` (Python) answered
`auth status --json` from a state file and ran `auth login` on the real PTY of `ClaudeAuthProcessApi`, in one
of four modes: `sleep` (print URL, then sleep), `split` (print the URL in two writes 0.6 s apart),
`exit-on-bad` (exit 1 on a wrong code), and the coordinator's own `FakeAuth`. Proof tests ran with the
project pytest command. The 38 Story tests still pass in the same copy. The scratch folder is removed. No
real `claude auth login` ran, no clipboard read, no browser opened.

## Findings

### EC1 — high — the deadline stops nothing; only a later call does

- `runtime/celestia/modules/auth/usecases/login_coordinator.py:166`
  `if self._attempt is None or session.expired(self._now()):`
- Corner case: the User runs `celestia login` (or `start` gets `CF612`), then gives up. Nobody calls
  `control.auth`, `control.login`, `start` or a launch.
- What happens: no timer checks the deadline. `grep -n login runtime/celestia/apps/runner_app.py` shows the
  coordinator wired only to the RPC controller (`:862`), the start handler (`:1047`) and the launch handler
  (`:1093`); no `tick` or `loop` entry. Expiry runs only inside `_live()`, on the next call. The child keeps
  running and `login.json` keeps the authorize URL (`state`, `code_challenge`) on disk with no end.
- Proof (stand-in, mode `sleep`, `login_timeout_min = 1`, clock moved 30 min):
  ```
  after deadline, no call: child alive = True login.json exists = True
  after one control.auth: child alive = False login.json exists = False
  ```
- Contract broken: AC 4 "Given a login that is not finished within the timeout … Then the process is
  stopped, the state is cleared"; AD-25 "Timeout `login_timeout_min`: the child is stopped and the state is
  cleared", and its "Prevents: … a login left running after the User gives up"; spec matrix line 44 "child
  stopped, state cleared".
- False pass in the tests:
  - `test_login_coordinator.py:203` `test_should_stop_the_child_and_clear_the_state_when_the_deadline_passes`
    acts with `target.execute(LoginRequest("status"))`. The call does the clean-up, not the deadline.
  - UAT `TC-1.19-04-timeout-and-cancel.md:31-34` checks "the child is stopped" only after `login --code`,
    the call that triggers the lazy clean-up. Run `2026-11-10-01` therefore never saw the child at the
    deadline itself.
- Fix: add an `expire()` method on `LoginCoordinator` that calls `_live()` (it already stops and clears an
  expired login) and run it from the runner `tick` timer (5 s), on the one worker thread. Add a unit test
  whose Act is the timer entry, not a `control.login` call. Change `TC-1.19-04` to check `pgrep` and
  `login.json` after the deadline and before any call.

### EC2 — medium — a URL split across two PTY reads is cut short

- `runtime/celestia/shared/api/impl/claude_auth_api.py:195-197`
  ```
  match = AUTHORIZE_URL.search(text)
  if match is not None:
      return match.group(0).rstrip(URL_TRAILING)
  ```
- Corner case: the first `os.read` ends inside the URL. The child writes in pieces, or one large frame
  passes the PTY in more than one read.
- What happens: the regex matches the prefix at the end of the buffer and returns at once. The cut URL goes
  to `login.json`, to the `CF612` message and to the browser. The sign-in page fails, and nothing says why.
- Proof (stand-in, mode `split`):
  ```
  returned url: https://claude.com/cai/oauth/authorize?code=true&client_id=s len 60 full len 93
  ```
- Not seen with the real 2.1.308 in run `2026-11-10-01` (TC-1.19-01 got the full 937-character OSC-8
  text), so the risk depends on the write sizes of the real TUI. The OSC-8 frame is about 1 KB.
- Fix: accept a match only when a terminator follows it: `match.end() < len(text)` (the next character is a
  space, a control character or `BEL`). Otherwise keep reading until the deadline. Add a unit test that
  writes the URL in two parts to the PTY.

### EC3 — medium — a child that ended without a login leaves a dead pending login

- `runtime/celestia/modules/auth/usecases/login_coordinator.py:133-139`
  ```
  if not self._attempt.child.wait_for_end(LOGIN_CODE_TIMEOUT):
      ...
  status = self._auth.status(config.factory.claude_code_version)
  if status.logged_in:
      ...
  raise FactoryError(ErrorCode.LOGIN_REQUIRED, CODE_REFUSED)
  ```
- Corner case: a wrong code, a failed token exchange, a crash or a `status` call that raises `CF999` after
  the child ended. Since `81167617` the code step waits for the end, so "child ended, not logged in" is now a
  normal outcome.
- What happens: `_code` raises `CODE_REFUSED` ("check the code … and run again") but keeps `login.json` and
  `_attempt`. `_live()` (`:159-169`) never asks whether the child still runs. So `celestia login` answers
  `pending` with the old URL and starts no new child. `start` answers `CF612` with that dead URL. A User who
  signs in again at that URL gets a code that no process can take. The next `--code` answers `CHILD_GONE`,
  and only then is the state cleared.
- Proof (stand-in, mode `exit-on-bad`):
  ```
  bad code -> ErrorCode.LOGIN_REQUIRED Claude Code did not accept the code; check the code the page showed and run again
  child alive after bad code = False
  celestia login again -> pending True A login waits. Sign in at the URL, then run: celestia login --code <code> children spawned 1
  start gate -> ErrorCode.LOGIN_REQUIRED names dead URL = True
  right code to dead child -> ErrorCode.LOGIN_REQUIRED The login process ended; run `celestia login` again
  ```
  The same result with `FakeAuth`: after the refused code, `start` answers `PENDING`, `auth.starts == 1`,
  `auth.child.stops == 0`.
- Fix: in `_code`, when `wait_for_end` returns True and the status is not logged in, call `_clear()` and
  answer `CF612` "The login ended without a sign-in; run `celestia login` again". Wrap the `status` call so
  a `CF999` after the child ended also clears. Optionally add `is_running()` to `LoginChild` and let `_live()`
  clear a session whose child ended.

### EC4 — medium — a slow runner answer reads as "the runner is not running"

- `runtime/celestia/apps/cli_app.py:458-459`
  ```
  if response.error_code is ErrorCode.RUNNER_UNAVAILABLE:
      message = "The Factory runner is not running; run `celestia start`, then run `celestia login` again."
  ```
- Corner case: `celestia login --code` waits longer than the CLI's 30 s answer timeout. The budget at
  `shared/domain/constants/timings.py:120` is
  `LOGIN_CODE_TIMEOUT = RUNNER_ANSWER_TIMEOUT - CLAUDE_AUTH_STATUS_TIMEOUT` = 20 s + 10 s = 30 s, with no
  margin for the code write, the file read, or a wait behind a `loop` timer entry on the runner's one
  worker thread (git calls of up to 120 s each).
- What happens: `RunnerRpcApi.call` raises `_unavailable("it did not answer within 30 s")`
  (`runner_rpc_api.py:53`), which carries `RUNNER_UNAVAILABLE`. The CLI replaces that message with "not
  running; run `celestia start`". The runner is running and still handles the code; it may log in a moment
  later. The User gets a false instruction.
- Proof (scratch test, a runner stub that raises the timeout error):
  ```
  code: ErrorCode.RUNNER_UNAVAILABLE | summary: The Factory runner is not running; run `celestia start`, then run `celestia login` again.
  ```
- Fix: keep the "not running" text only for the not-listening case. Pass the `_unavailable` message through
  as it is, and add "run `celestia auth` to see the state". Give `control.login` its own answer timeout with
  margin, as `start` has `RUNNER_START_ANSWER_TIMEOUT`.

### EC5 — low — the code line ends with LF; a raw-mode TUI submits on CR (not checked against 2.1.308)

- `runtime/celestia/shared/api/impl/claude_auth_api.py:141`
  `os.write(self._master, (text.rstrip("\n") + "\n").encode("utf-8"))`
- Corner case: Claude Code's TUI puts the PTY in raw mode, so no `ICRNL` maps LF to CR, and Enter in raw
  mode is `\r`. A code pasted with `\r\n` becomes `code\r\n`. A code with an inner newline (possible over
  RPC) is sent as two lines.
- What happens: unknown. Every run that fed a code used a stand-in that reads lines (`2026-11-10-01`,
  `-02`). TC-1.19-03 (the real sign-in) is BLOCKED.
- Fix: make TC-1.19-03 the proof. If the real TUI does not submit on LF, write `code.strip() + "\r"`.
  Refuse a code that holds a control character with `CF101`.

### EC6 — low — a runner restart can leave the old child running

- `runtime/celestia/shared/api/impl/claude_auth_api.py:99` `start_new_session=True,`
- Corner case: the runner dies or launchd restarts it while a login is pending.
- What happens: the new runner clears `login.json` (`_attempt is None`, `login_coordinator.py:166`) but
  cannot stop the old child. The child has its own session and group, so the launchd kill of the job group
  does not reach it, and `login.json` holds no pid. The real child probably ends on `EIO` when the master
  closes. Not proved: no real `claude auth login` ran.
- Fix: save the child pid in `login.json`. On the first `_live()` of a new runner, `killpg` that pid when it
  still runs `claude auth login`.

### EC7 — low — `--cancel` fails while `factory.toml` is broken

- `runtime/celestia/modules/auth/usecases/login_coordinator.py:67` `config = self._config.load()`
- Corner case: the config becomes invalid while a login is pending.
- What happens: `cancel` loads the config before it acts, so a config error answers instead of a stop. The
  child keeps running (EC1 makes this worse).
- Fix: handle `cancel` before `self._config.load()`.

### EC8 — low — a second `--code` after success says "No login waits"

- `runtime/celestia/modules/auth/usecases/login_coordinator.py:124-125`
  `if session is None or self._attempt is None: raise FactoryError(ErrorCode.LOGIN_REQUIRED, NO_LOGIN_WAITS)`
- Corner case: the User sends the code twice, or retries after EC4's false timeout.
- What happens: `CF612` "No login waits; run `celestia login` first", while Claude Code is logged in.
- Fix: read `status` first. When logged in, answer `ok` `verified`.

### EC9 — low — `--cancel` with nothing pending says "The login was cancelled."

- `runtime/celestia/modules/auth/usecases/login_coordinator.py:72-74`
- Corner case: no login waits; Claude Code may also be logged in.
- What happens: `ok`, `state: none`, "The login was cancelled.". Nothing was cancelled.
- Fix: answer "No login waits." when `_attempt` and the file are both absent.

### EC10 — low — a refused code holds the runner's one worker thread for 20 s

- `runtime/celestia/modules/auth/usecases/login_coordinator.py:133`
- Corner case: a wrong code to a child that asks again instead of ending.
- What happens: each wrong code waits the full `LOGIN_CODE_TIMEOUT` (20 s) on the one worker
  (`runner_app.py:437`, `max_workers=1`). `tick`, `loop` and every other call wait behind it. The answer
  "did not accept the code" is also given when the child is only slow to finish the exchange.
- Fix: wait for the child's end or for new PTY output after the code, whichever comes first.

### EC11 — low — the `Read` deny rule does not cover a script that opens `login.json`

- `runtime/celestia/shared/domain/rules/render_settings.py:79` `return f"Read(/{home}/{LOGIN_FILE})"`
- Corner case: an Agent runs `python3 -c "print(open('<home>/registry/login.json').read())"`.
- What happens: Claude Code docs (`code.claude.com/docs/en/permissions`, "What Read and Edit rules cover")
  say the rule covers built-in tools and named-file commands such as `cat`, but not a script that opens
  files itself. The file is mode `0600`, but the Agents run as the same Unix user. This is the same limit as
  the `secrets/` rule. The sandbox is `[POST-MVP]`.
- Fix: none for the MVP. Name the limit in the spec. The file lives only while a login waits, which EC1
  makes longer than intended.

## Corner cases checked and found correct

| Corner case | Result |
| --- | --- |
| Two `celestia login` at once | Correct. Every `control.*` call except `control.status` runs on the one worker (`rpc_server.py:146`, `READ_ONLY_METHODS = {"control.status"}`). The second call sees the live session and answers the same URL. |
| `start` while a login waits | Correct. `require_login` names the pending URL and starts no new child (`login_coordinator.py:88-89`). |
| Code after the deadline | Correct. `_live()` clears, and the answer is `CF612` "No login waits". |
| `claude auth status` errors or prints non-JSON | Answers `CF999` with no secret (`claude_auth_api.py:73-85`). After a code this feeds EC3. |
| No URL printed | The child is stopped and `CF999` answers (`claude_auth_api.py:113-118`). `require_login` then names `celestia login` (`login_coordinator.py:93-94`). |
| OSC-8 and other control characters around the URL | The class `[^\s\x00-\x1f]` stops at `BEL` and `ESC` (D1 fixed). An SGR code inside the URL would cut it, as in EC2. |
| A login made outside the Factory while one waits | Correct. `_snapshot` and `_start` see `loggedIn: true`, stop the child and clear the file. |
| `login.json` mode | `0600` from creation: `replace_file` opens the temp file with the mode, then `fchmod` (`factory_files.py:80-82`). |
| An Agent session calls `control.login` | Refused `CF201` by `_refusal` (`rpc_server.py:228-229`) before the handler runs. |
| `PermissionError` on `killpg` of an ending child (D2) | Fixed: `_signal` suppresses it (`claude_auth_api.py:172`). |
