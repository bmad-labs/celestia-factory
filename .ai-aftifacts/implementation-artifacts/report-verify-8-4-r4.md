# Verify report — Story 8.4, round 4: Stop says which Agent it waits for

Verifier subagent, independent of the builder. Branch `story/8.4-stop-progress`, head `a03eca3`, base
`a41289c`. Triage: `triage-8-4-r3.md`; builder: `report-build-8-4-r4.md`; earlier rounds:
`report-verify-8-4.md`, `-r2`, `-r3`. `epics.md` is still the leader's uncommitted AC 1 edit. No product
code edited. No VM run in this phase. Environment: `current-situation-epic-8.md`.

## Verdict: PASS

The round-3 blocker is closed: the stop wait's 2 s answer bound is now asserted, and all three triage fixes
(X1, X2, X3) go red when reverted. The four gates are green, the four acceptance criteria each have a test
that fails when its behaviour is removed, and no socket shape changed. No UAT case defect this round, so no
case file was edited. The two VM cases stay unrun, as the phase brief says.

## 1. Gates on `a03eca3`

From the repo root, in the `AGENTS.md` order. Counts, not exit codes.

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5862 passed in 464.09s (0:07:44)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0, cancelled 0, skipped 0` |

5862 matches the builder's count, which is round 3's 5858 plus four.

## 2. Falsification

Copy of the head commit at `/tmp/verify-8-4-r4/` (`git archive a03eca3`), never the repo tree. Baseline in
the copy: `87 passed` for `test_cli_app.py` plus `test_runner_commands.py`. Each mutation was applied with
the edit tool, its tests run, and the file restored and byte-compared with the repo afterwards.

### X1 — the cadence stops budgeting the worst-case answer

`runner_commands.py` back to the measured cost, which is the defect the triage names:

```python
        call_started = watch.monotonic()
        response = _status(runner)
        …
        cost = now - call_started
        due = printed_at + watch.line_seconds - (watch.poll + cost)
```

Result — red, including the case the fix added:

```
FAILED ...::test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound
FAILED ...::test_should_say_no_agent_is_still_saving_then_the_stopped_summary_when_none_is_left
FAILED ...::test_should_read_the_shutdown_state_when_the_runner_never_answers_inside_the_bound
3 failed, 32 passed in 0.24s
```

The cadence case fails at `assert all(gap <= 5.0 for gap in gaps)`; the other two are the exact-lines cases,
whose stamps move once the arithmetic changes, so the same revert cannot pass them either.

### X3 — the wait goes back to the runner's 30 s default

`cli_app.py:196`: `poll_runner=RunnerRpcApi(home.socket, answer_timeout=STOP_POLL_ANSWER_TIMEOUT)` →
`poll_runner=RunnerRpcApi(home.socket)`.

Result — red on the timeout case, at the list entry the triage asked for:

```
            ("control.status", None),
            ("control.start", timedelta(minutes=14, seconds=52)),
            ("control.stop", None),
            ("control.status", timedelta(seconds=2)),
        ]
E       AssertionError: assert [('control.st...tatus', None)] == [('control.st...a(seconds=2))]
E         At index 3 diff: ('control.status', None) != ('control.status', datetime.timedelta(seconds=2))
FAILED ...::test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner
1 failed, 51 passed in 3.97s
```

This is the round-3 gap, now closed: the same mutation previously left all 83 unit and 4 e2e cases green.

### X2 — an unread count reads as an empty count again

`runner_commands.py:292`: `names: tuple[str, ...] | None = None` → `= ()`.

Result — red on the stall case alone:

```
E       assert any("Reading the shutdown state" in line for line in lines)
E       assert False
FAILED ...::test_should_read_the_shutdown_state_when_the_runner_never_answers_inside_the_bound
1 failed, 34 passed in 0.50s
```

The case also rejects the false all-clear and requires `Still saving: unknown (the stop record did not
read).` at the limit, so both halves of X2 are pinned.

## 3. Acceptance criteria map

Text from the working-tree `epics.md` Story 8.4.

| # | Criterion | Test that proves it | Result |
| --- | --- | --- | --- |
| 1 | five live sessions; `celestia stop` prints the headline, "the standard summary and may carry the health clause after it", then one line at least every 5 s naming the count and the wait | `test_runner_commands.py:396` — headline first, every gap `2.0 <= gap <= 5.0` on fractional stamps; `:432` — cheap polls, then one costing the whole 2 s bound, every gap `<= 5.0`; `:463` — a 3 s poll; the real process at `tests/e2e/test_factory_lifecycle.py:104`, whose stderr assertions require the headline and `Waited` | PASS |
| 2 | one Agent's save finishes, the next progress line counts one fewer | `test_runner_commands.py:492` — exact lines `(1000.0, headline)`, `(1002.0, "4 Agents are still saving. Waited 2 s.")`; the clock starts at `1000.0`, so a line that dropped `- started` prints `Waited 1002 s`; the count rule at `test_shutdown.py:281` | PASS |
| 3 | the wait passes the shutdown limit; the message names the Agents still saving and the retry command, and the exit code is unchanged | `test_runner_commands.py:525` — `"Still saving: po, architect."`, `` `celestia stop` again ``, `("CF601", 1)`, no bootout; `:711` — a runner that never answers inside the bound is not reported as "No Agent is saving"; the CLI seam at `test_cli_app.py:1037` | PASS |
| 4 | no Agent is still saving; it prints `Stopped. No Agent runs.` and exits 0 | `test_runner_commands.py:559` — the Given is a runner that still answers `running` with `saving() == ()`, then `stopped`; exact lines `(1000.0, headline)` and `(1002.0, "No Agent is saving now; waiting for the runner to finish. Waited 2 s.")`, answer `Stopped. No Agent runs.`, exit 0; the empty court at `test_cli_app.py:795` asserts no stderr line | PASS |

No AC is a GAP. The rest of the triage, and what pins it:

| id | Test |
| --- | --- |
| X4 the gone path clears the record | `test_runner_commands.py:618` (the callable fires) and `test_cli_app.py:1188` (a real `main(["stop"])` against a gone runner leaves no `registry/stop.json`) |
| X5 two refused polls before "gone" | `test_runner_commands.py:618` — three scripted answers, `WAITING, RUNNER_GONE, RUNNER_GONE` |
| X6 the transport text stays out | `test_should_answer_its_own_message_when_the_gone_job_is_already_unloaded` — the bootout raises `3: No such process`; the answer holds the stop's own sentence and not that text |
| X7 the rebind is inside the guard | `runner_commands.py:192-194` (`contextlib.suppress`); the closed-stream e2e case still passes |

`JsonStopRepository.clear()` exists (`json_stop_repository.py:31-32`, `unlink(missing_ok=True)`), so X4's
answer is a real clear, not a stub.

## 4. UAT cases

### The two required greps

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.4-*.md | grep -v '  $'
(no output)

$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.4-*.md
(no output)
```

Both print nothing, which is the pass condition. No case file changed in this commit, so the round-3
checks still hold: the count drop is tied to the two saves the case sends (`saved` + `drop-inside-180`),
the AC 4 probe tells `grep` 0, 1 and 2 apart, cleanup kills no tmux server, the label matches
`dev.celestia.cfuat-uat84.runner`, and each session registers its own `window_id`.

### AC 4's case reaches its Given

PASS. The triage's X8 is about the mapped unit case, and it now starts from the state AC 4 describes
instead of an already-stopped runner:

```python
    # AC 4's Given: the runner still runs and its record says nothing is left to save.
    mock_runner = ScriptedStopRunner([WAITING, WAITING, WAITING, ALREADY_STOPPED])
    …
    assert lines == [
        (1000.0, HEADLINE),
        (1002.0, "No Agent is saving now; waiting for the runner to finish. Waited 2 s."),
    ]
```

The UAT counterpart `TC-8.4-03` reaches its Given too: its runner serves a scratch home with no registered
session, and its `**Then**` requires `test ! -f "$FACTORY_HOME/registry/stop.json"` before the stop, so the
setup is proven before the action.

## 5. Claim check — no socket shape changed

```
$ git diff --name-only a41289c..a03eca3 | grep -E 'control\.status|_api\.json|schema|status_presenter|get_status'
NONE
```

- No `control.status` use case or presenter, no `control.status.md`, no `control.status.schema.json`, no
  `designs/03-ingress-api/_api.json`, no design document.
- The vessel is still `registry/stop.json`: `Shutdown.saving` is a property only (`shutdown.py:163`), and
  the gone path clears the record through `JsonStopRepository`, which is a runner-registry file, not a
  response shape.
- The answers keep `CF601` (`RUNNER_UNAVAILABLE`): a real timeout leaves the job loaded and names the
  Agents; a socket refused twice unloads the job, clears the record and answers its own message. Exit 1 in
  both. No new error code.

## 6. What remains unrun

| Case | State | Why |
| --- | --- | --- |
| `TC-8.4-01` five Agents, a line every 5 s, the count dropping after two saves | `NOT RUN` | Needs the VM `factory-lab`: a real runner under the scratch launchd label, five real panes, real `celestia final-save` |
| `TC-8.4-03` the empty stop | `NOT RUN` | Needs the VM: a real runner with no registered session and a real launchd job to boot out |
| `TC-8.4-02` the limit message at 205 s | `BLOCKED` | A stop past `STOP_WAIT` needs a hung runner tick, which no supported harness creates. The unit cases are its evidence |

The spec's `## Verification` records the same three states and the gate counts of this head.
