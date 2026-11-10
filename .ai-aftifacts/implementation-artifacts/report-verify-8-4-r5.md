# Verify report — Story 8.4, round 5 (closing): Stop says which Agent it waits for

Verifier subagent, independent of the builder. Branch `story/8.4-stop-progress`, head `cc5d7d6`, base
`a41289c`. Decision: `decision-8-4-withdraw-gone-path.md`; builder: `report-build-8-4-r5.md`; earlier
rounds: `report-verify-8-4.md` through `-r4`. `epics.md` is still the leader's uncommitted AC 1 edit. No
product code edited. No VM run in this phase. Environment: `current-situation-epic-8.md`.

## Verdict: PASS

The withdrawal is complete and nothing else was lost. No early "gone" declaration survives, the only
`launchd.bootout` is the one after a `stopped` answer, the CLI never deletes `registry/stop.json`, and the
two-failure counter is gone. The four acceptance criteria still map to passing tests, AC 3's limit message
is unchanged in strength, and the two revert checks still go red. The four gates are green and no socket
shape changed.

## 1. Gates on `cc5d7d6`

From the repo root, in the `AGENTS.md` order. Counts, not exit codes.

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5859 passed in 367.41s (0:06:07)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0, cancelled 0, skipped 0` |

5859 is round 4's 5862 minus the three deleted gone-path cases, which is what decision step 5 asks.

## 2. The withdrawal is complete

### Greps for the removed symbols

Over the two product files and the two test files:

```
$ for s in forget_stop _forget_stop _unreachable_message 'stopped answering' unreachable failures; do
    grep -n "$s" runtime/celestia/shared/transports/cli/runner_commands.py \
      runtime/celestia/apps/cli_app.py \
      runtime/celestia/shared/transports/cli/test_runner_commands.py \
      runtime/celestia/apps/test_cli_app.py || echo "(no match)"; done
(no match)   six times
```

Repo-wide, so a renamed copy cannot hide:

```
$ grep -rn "forget_stop\|_unreachable_message" --include="*.py" runtime tests
(no match)
```

### Each clause of the decision, with the evidence

| Step | Check | Result |
| --- | --- | --- |
| 1, no early "gone" | `grep -n is_running runner_commands.py` prints `125` and `347` only. Line 125 is the `start` path's "is a runner up" test and line 347 is `_wait_until_running`; neither is in `stop` or `_wait_until_stopped`. The wait returns `(Response \| None, names)` — the boolean is gone | PASS |
| 1, a failed poll waits on | `_wait_until_stopped` marks `healthy = response is not None and …` and on `not healthy` prints `_stall_line` when the line is due, then falls through to `if now >= deadline` | PASS |
| 2, no mid-wait bootout | `grep -n bootout runner_commands.py` prints one call site, `:240`, reached only after `if stopped is None: return <limit answer>`, so a bootout happens only after a `stopped` answer | PASS |
| 3, no `stop.json` deletion | `grep -n "stop_file\|JsonStopRepository" cli_app.py` prints `:41` (import) and `:229` `JsonStopRepository(home.stop_file).read()`. `grep -rn "\.clear()" runtime/celestia/apps runtime/celestia/shared/transports/cli` prints nothing, so no CLI code writes or clears the record | PASS |
| 4, counter gone | `grep -n failures` over the four files prints nothing | PASS |
| 5, tests deleted | `5862 → 5859`, three cases: `test_should_poll_twice_before_calling_the_runner_gone_and_forget_the_stop_record`, `test_should_answer_its_own_message_when_the_gone_job_is_already_unloaded`, `test_should_drop_the_stop_record_when_the_runner_is_gone_before_it_finishes` | PASS |
| 6, the rest kept | X1 cadence, X3 bound, `names = None`, guarded writer, stall wording — all present and re-checked below | PASS |
| 7, the record updated | the spec's `## Verification` says 5859 and "A runner that stops answering mid-wait is a slow poll … never declares it gone, never boots the job out mid-wait and never deletes `registry/stop.json`" | PASS |

The `stop` failure branches now read as one pair, which is the design's shape:

```python
    if stopped is None:
        return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, _limit_message(watch.limit, names))
    try:
        launchd.bootout(label)
```

## 3. Nothing else was lost

### Acceptance criteria

Text from the working-tree `epics.md` Story 8.4. Line numbers at `cc5d7d6`.

| # | Criterion | Test that proves it | Result |
| --- | --- | --- | --- |
| 1 | five live sessions; the headline, which "may carry the health clause after it", then one line at least every 5 s naming the count and the wait | `test_runner_commands.py:394` — headline first, every gap `2.0 <= gap <= 5.0`; `:430` — cheap polls then one costing the whole 2 s bound, every gap `<= 5.0`; `:461` — a 3 s poll; the real process at `tests/e2e/test_factory_lifecycle.py:104` | PASS |
| 2 | one Agent's save finishes, the next progress line counts one fewer | `test_runner_commands.py:490` — exact lines `(1000.0, headline)`, `(1002.0, "4 Agents are still saving. Waited 2 s.")`, with the clock starting at `1000.0` | PASS |
| 3 | past the shutdown limit, the message names the Agents still saving and the retry command, and the exit code is unchanged | `test_runner_commands.py:523` and `test_cli_app.py:1031` — detail below | PASS |
| 4 | with nothing saving, `Stopped. No Agent runs.` and exit 0 | `test_runner_commands.py:557` — runner answers `running` with `saving() == ()`, then `stopped`; the line `(1002.0, "No Agent is saving now; waiting for the runner to finish. Waited 2 s.")`, answer `Stopped. No Agent runs.`, exit 0; `test_cli_app.py:795` asserts no stderr line on the empty court | PASS |

### AC 3 specifically, as the brief asks

Unchanged in strength, and stronger than the deleted path's answer, which replaced it. The unit case:

```python
    assert (result.to_dict()["code"], result.exit_code) == ("CF601", 1)
    assert "still stopping after 3 s" in result.message
    assert "Still saving: po, architect." in result.message
    assert "`celestia stop` again" in result.message
    assert mock_launchd.booted == []
```

The CLI seam repeats it (`test_cli_app.py:1031`: `["code"] == "CF601"`, `"Still saving: po, architect."`,
`launchd.booted == []`). The unknown-count clause survives (`runner_commands.py` `_limit_message`:
`Still saving: unknown (the stop record did not read).`), and `test_runner_commands.py:650` covers a runner
that never answers inside the bound. Both AC 3 cases were run on their own at this head: `3 passed`.

## 4. Falsification

Copy of the head commit at `/tmp/verify-8-4-r5/` (`git archive cc5d7d6`). Baseline in the copy:
`84 passed` for `test_cli_app.py` plus `test_runner_commands.py`. Both mutations were applied with the edit
tool, run, and the files restored and byte-compared with the repo afterwards.

### X1 — the cadence stops budgeting the worst-case answer

`_wait_until_stopped` back to the measured cost (`call_started`; `cost = now - call_started`;
`due = printed_at + line_seconds - (watch.poll + cost)`):

```
FAILED ...::test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound
FAILED ...::test_should_say_no_agent_is_still_saving_then_the_stopped_summary_when_none_is_left
FAILED ...::test_should_read_the_shutdown_state_when_the_runner_never_answers_inside_the_bound
3 failed, 30 passed in 15.49s
```

The named case fails at `assert all(gap <= 5.0 for gap in gaps)`; the other two are the exact-lines cases,
whose stamps move with the arithmetic.

### X3 — the wait goes back to the runner's 30 s default

`cli_app.py:196`: `…answer_timeout=STOP_POLL_ANSWER_TIMEOUT` removed.

```
E       AssertionError: assert [('control.st...tatus', None)] == [('control.st...a(seconds=2))]
E         At index 3 diff: ('control.status', None) != ('control.status', datetime.timedelta(seconds=2))
FAILED ...::test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner
1 failed, 50 passed in 16.56s
```

Both survived the deletion, as the decision requires.

## 5. Claim check — no socket shape changed

```
$ git diff --name-only a41289c..cc5d7d6 | grep -E 'control\.status|_api\.json|schema|status_presenter|get_status'
NONE
```

- No `control.status` use case or presenter, no `control.status.md`, no `control.status.schema.json`, no
  `designs/03-ingress-api/_api.json`, no design document.
- The vessel is still `registry/stop.json`, read only by the CLI (`cli_app.py:229`) and written only by the
  runner, which is the lifecycle the decision restores.
- `CF601` and exit 1 are unchanged on the limit path, and the stopped path still exits 0.

## 6. UAT cases

Unchanged since round 4 (this commit touches no `tests/uat/` file), so the round-4 checks stand. Re-ran the
two greps as a closing check:

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.4-*.md | grep -v '  $'
(no output)

$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.4-*.md
(no output)
```

## 7. What remains unrun

| Case | State | Why |
| --- | --- | --- |
| `TC-8.4-01` five Agents, a line every 5 s, the count dropping after two saves | `NOT RUN` | Needs the VM `factory-lab`: a real runner under the scratch launchd label, five real panes, real `celestia final-save` |
| `TC-8.4-03` the empty stop | `NOT RUN` | Needs the VM: a real runner with no registered session and a real launchd job to boot out |
| `TC-8.4-02` the limit message at 205 s | `BLOCKED` | A stop past `STOP_WAIT` needs a hung runner tick, which no supported harness creates. The unit cases are its evidence |

The spec's `## Verification` records the same three states, the gate counts of this head, and the withdrawn
path in one sentence.
