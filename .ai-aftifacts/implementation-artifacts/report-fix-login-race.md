# Fix report — the login coordinator read the child's marker before the child wrote it

Branch `feat/8-1-contacts-seed`, commit `8116761` on top of `f0d9ee7`. Nothing merged, nothing pushed.

## Symptom

`test_should_answer_ok_and_clear_the_state_when_the_child_ended_on_its_own` in
`runtime/celestia/modules/auth/usecases/test_login_coordinator.py:310` failed once in a full `pytest`
run, then passed. A verifier saw 0 failures in 50 reruns and named a read/write race between
`login_coordinator.py:126` and `:130`.

The file and the lines hold. The cause is wider than the test.

## Proven interleaving

`control.login code` did two things in a row (`login_coordinator.py:126` and `:130`):

```python
self._auth.submit_code(self._attempt, code)                    # os.write to the child's PTY
status = self._auth.status(config.factory.claude_code_version) # runs `claude auth status --json`
```

`submit_code` is `attempt.child.write(code)` → `os.write(self._master, ...)`
(`shared/api/impl/claude_auth_api.py:141`). That call returns when the bytes reach the terminal
buffer. The child then reads the code, makes its token exchange, saves the credential, and ends. The
cost of `claude auth status --json` is a second `claude` process that depends on that credential. The
coordinator read a fact the child had not written yet, and did not wait.

Interleaving, in the order a probe child recorded it (`status sees …` is the coordinator's read,
`child-…` is the login child):

```
status sees absent      <- action `start` reads the state; no child yet
child-read-code         <- the code reached the child
status sees absent      <- action `code` reads the state before the child saved the credential
child-touched-marker    <- the child saves it, too late for that read
```

Evidence, from a scratch probe outside the repo (a copy of the test whose child script logs each step;
deleted after use):

| Child pause before saving the marker | Rounds | Outcome |
| --- | --- | --- |
| none (`touch` at once, as the old test wrote it) | 60 | 60 answers `verified` |
| 0.3 s after reading the code | 10 | 10 answers `CF612` `LOGIN_REQUIRED` "Claude Code did not accept the code" |

The pause stands in for the one HTTPS token exchange the real `claude auth login` makes between the
code and the credential. With no pause the window is sub-millisecond: the child's `touch` beats the
coordinator's fork/exec, which is why 50 reruns pass. With a real network exchange the same code path
answers `CF612` every time for a good code. The old test's `touch` had no delay, so it sat on the
lucky side of the window.

The old test also fabricated the interleaving: it replaced `attempt.child._process` with an `Unreaped`
fake whose `poll` lies (`None`) and whose `wait` returns `0` at once
(`test_login_coordinator.py:324-335`, removed). The real child kept running behind that fake, so the
test read the marker while telling the product the child had ended. A process fake cannot prove an
ordering, and it hid the missing wait.

## Fix

The child owns the credential; its end is the fact the coordinator needs. AD-25 says verification is
`claude auth status --json` again — this makes that read happen after the fact it verifies.

- `shared/domain/apis/claude_auth_api.py` — `LoginChild.wait_for_end(timeout) -> bool`: wait up to
  `timeout` for the child to end.
- `shared/api/impl/claude_auth_api.py` — `PtyLoginChild.wait_for_end` wraps `Popen.wait(timeout=…)`;
  `subprocess.TimeoutExpired` answers `False`.
- `shared/domain/constants/timings.py` — `LOGIN_CODE_TIMEOUT = RUNNER_ANSWER_TIMEOUT -
  CLAUDE_AUTH_STATUS_TIMEOUT` (20 s). The wait and the status read must both fit the CLI's 30 s socket
  answer, or the caller loses the answer to a timeout.
- `modules/auth/usecases/login_coordinator.py:131-134` — after `submit_code`, wait on the child's end;
  a child that outlasts the bound logs a warning and the state is read as it stands, so a login never
  hangs and never invents a success.
- `modules/auth/usecases/fakes.py` — `FakeLoginChild` records the wait and an end that a test can set.

## Regression test and its mutation

`test_should_answer_ok_and_clear_the_state_when_the_child_ended_on_its_own` keeps its name and now runs
a real child: the fake `claude` reads the code, pauses 0.3 s where the token exchange sits, saves the
marker, and ends. No process fake, no `killpg` fake. The API-level test
`test_should_treat_a_gone_or_exiting_child_as_stopped_when_its_group_refuses_a_signal`
(`shared/api/impl/test_claude_auth_api.py:119`) still covers the `PermissionError` tolerance that the
coordinator test used to fake.

Two more assertions pin the order: `test_should_feed_the_code_and_clear_the_state_when_the_status_verifies`
asserts `auth.child.waited == [LOGIN_CODE_TIMEOUT]`, and
`test_should_refuse_cf612_when_the_child_waits_longer_than_the_code_timeout` covers the bound.

Mutation: with the wait disabled (`if False and not self._attempt.child.wait_for_end(...)`), before the
commit:

```
FAILED test_login_coordinator.py::test_should_feed_the_code_and_clear_the_state_when_the_status_verifies
FAILED test_login_coordinator.py::test_should_answer_ok_and_clear_the_state_when_the_child_ended_on_its_own
2 failed, 13 deselected in 0.59s
```

The real-child test failed on `FactoryError: Claude Code did not accept the code`. Restored, the same
selection passes.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1131 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5878 passed in 644.48s` |
| `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

## Note

`tests/uat/run/2026-11-10-01/standin-02-claude.py` and `.../2026-11-10-02/standin-02-claude.py` save the
marker in the same breath as the code arrives, so a UAT run cannot show this race. They are evidence of
past runs and stay as they are.
