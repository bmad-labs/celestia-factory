# Verify report — Story 8.4, round 3: Stop says which Agent it waits for

Verifier subagent, independent of the builder. Branch `story/8.4-stop-progress`, head `ac9e197`, base
`a41289c`. Triage: `triage-8-4-r2.md`; builder: `report-build-8-4-r3.md`; earlier rounds:
`report-verify-8-4.md`, `report-verify-8-4-r2.md`. `epics.md` is still the leader's uncommitted AC 1 edit.
No product code edited. No VM run in this phase. Environment: `current-situation-epic-8.md`.

## Verdict: FAIL — one blocking gap, everything else passes

The product behaviour is right and every acceptance criterion is proven. The single blocker is a coverage
gap the triage's S2 names explicitly: **the stop wait's own `control.status` answer bound is pinned by no
test.** Reverting `cli_app.py:196` to the runner's 30 s default leaves all 83 CLI unit cases and all four
e2e cases green. A stalled poll would then block the 5 s line for up to 30 s and nothing would fail. The
fix is one test, modelled on the `start` case that already exists at `test_cli_app.py:459`.

## 1. Gates on `ac9e197`

From the repo root, in the `AGENTS.md` order. Counts, not exit codes.

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5858 passed in 439.91s (0:07:19)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0, cancelled 0, skipped 0` |

## 2. Falsification

Copy of the head commit at `/tmp/verify-8-4-r3/` (`git archive ac9e197`), never the repo tree. Baseline in
the copy: `83 passed` for `test_cli_app.py` plus `test_runner_commands.py`, `4 passed` for
`tests/e2e/test_factory_lifecycle.py`.

### Mutation A — remove the `write_line` guard

`runner_commands.py:178-189` became a bare write, so neither the `None` stream nor a failed write is
handled:

```python
def write_line(stream: TextIO | None, line: str) -> None:
    print(line, file=stream)
```

Both shell shapes go red. The test asserts shape 1 first, so the two shapes were separated in the copy to
see each one fail on its own.

Shape 1, `celestia stop --json 2>&1 | head -1` — exit 120 and the progress line on stdout:

```
E           assert 120 == 0
E            +  where 120 = CompletedProcess(args=['/bin/bash', '-o', 'pipefail', '-c', '... stop --json 2>&1 | head -1'],
E            returncode=120, stdout='Stopping. Each Agent saves its work first. No health problem.\n', stderr='').returncode
FAILED tests/e2e/test_factory_lifecycle.py::test_should_finish_the_stop_and_exit_zero_when_the_progress_stream_is_closed
1 failed in 25.50s
```

Shape 2, `celestia stop --json 2>&-` — the answer is no longer JSON, because the line went to stdout:

```
E           json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
FAILED tests/e2e/test_factory_lifecycle.py::test_should_finish_the_stop_and_exit_zero_when_the_progress_stream_is_closed
1 failed in 27.60s
```

A weaker mutation, keeping the `None` guard and dropping only the `try/except`, reds shape 1 alone and
leaves shape 2 green. So both halves of the guard are needed, and both are covered: the `None` branch by
the closed-descriptor shape, the replace-on-failure branch by the pipe shape.

### Mutation B — the wait goes back to the runner's 30 s timeout: NOT CAUGHT

`cli_app.py:196`: `poll_runner=RunnerRpcApi(home.socket, answer_timeout=STOP_POLL_ANSWER_TIMEOUT)` →
`poll_runner=RunnerRpcApi(home.socket)`, which is `RUNNER_ANSWER_TIMEOUT` 30 s (`timings.py:74`).

```
runtime/celestia/apps/test_cli_app.py + runtime/celestia/shared/transports/cli/test_runner_commands.py
83 passed in 1.37s

tests/e2e/test_factory_lifecycle.py
4 passed in 97.34s
```

Nothing goes red. This is the blocking gap below.

### Mutation B′ — the look-ahead stops paying for the measured poll cost

`runner_commands.py:294`: `printed_at + line_seconds - (watch.poll + cost)` →
`printed_at + line_seconds - watch.poll`.

```
>       assert all(gap <= 5.0 for gap in gaps)
E       assert False
FAILED ...::test_should_keep_the_cadence_when_one_poll_takes_three_seconds
1 failed, 31 passed in 0.26s
```

That is the slow-poll case, and it does fail for the right reason: a 3 s iteration pushes the gap past 5 s
once the measured cost is no longer subtracted. So the cadence half of S2 is pinned; the answer-bound half
is not.

### The blocking gap, in one line

`STOP_POLL_ANSWER_TIMEOUT` (`timings.py:93`) and the `poll_runner` it feeds have no test. The model already
exists: `test_cli_app.py:459` `test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner`
records `answer_timeout` per method for `status` and `start`. A stop-shaped copy of it, asserting
`timeouts["control.status"] == STOP_POLL_ANSWER_TIMEOUT` on `main(["stop"])`, closes this in about ten lines.

## 3. Acceptance criteria map

Text from the working-tree `epics.md` Story 8.4.

| # | Criterion | Test that proves it | Result |
| --- | --- | --- | --- |
| 1 | five live sessions; `celestia stop` prints the headline, "the standard summary and may carry the health clause after it", then one line at least every 5 s naming the count and the wait | `test_runner_commands.py:394` — headline first, exactly four gaps, each `4.0 <= gap <= 5.0` on fractional stamps; `test_runner_commands.py:428` repeats it with a 3 s poll; the real process at `tests/e2e/test_factory_lifecycle.py:104`, whose stderr assertions require the headline and `Waited` | PASS |
| 2 | one Agent's save finishes, the next progress line counts one fewer | `test_runner_commands.py:457` — exact lines `(1000.0, headline)`, `(1002.0, "4 Agents are still saving. Waited 2 s.")`; the count rule at `test_shutdown.py:281`; the clock starts at `1000.0`, so `int(now)` instead of `int(now - started)` prints `Waited 1002 s` and fails | PASS |
| 3 | the wait passes the shutdown limit; the message names the Agents still saving and the retry command, and the exit code is unchanged | `test_runner_commands.py:490` — `"Still saving: po, architect."`, `` `celestia stop` again ``, `("CF601", 1)`, no bootout; the unknown-count wording at `:669`; the CLI seam at `test_cli_app.py:1018` | PASS |
| 4 | no Agent is still saving; it prints `Stopped. No Agent runs.` and exits 0 | `test_runner_commands.py:524` — summary, exit 0, no line, job booted out; `test_cli_app.py:1089` asserts stdout is exactly `Stopped.\n` with no `Waited`; `test_cli_app.py:1124` asserts `--json` prints one line and the wait lines stay on stderr | PASS |

No AC is a GAP. The triage rows, and what pins each:

| id | Test |
| --- | --- |
| S1 / T1 | `tests/e2e/test_factory_lifecycle.py:130` — both shell shapes, real subprocess, exit 0, sessions ended, job booted out, JSON still parsable |
| S2 cadence | `test_runner_commands.py:428` — a fake whose iteration costs 3 s; red under mutation B′ |
| S2 answer bound | **no test** — the gap above |
| S3 timeout | `test_runner_commands.py:606` — the socket still answers `is_running`, so the wait keeps going and prints `The runner is taking longer than usual.` |
| S3 error answer | `test_runner_commands.py:640` — the last count stands in every stall line, never `No Agent is saving now` |
| S3 gone | `test_runner_commands.py` `…when_it_vanishes` with `alive=False` — `CF601`, job unloaded |
| T5 | `test_cli_app.py:1124` (`--json`) and `:1089` (plain answer, `captured.out == "Stopped.\n"`) |
| T6 | `test_cli_app.py:1147` — `{not a stop` in `registry/stop.json`, the run prints `Reading the shutdown state` and never the no-Agent claim |
| T7 | `test_runner_commands.py:457` and the `FakeClock`/`StopClock` origin at `1000.0` |
| BH7 / BH8 | `test_runner_commands.py:669` and the wording table at `:724` — `No Agent is saving now; waiting for the runner to finish`, and `Still saving: unknown (the stop record did not read).` |
| EC7 | `test_should_refuse_a_poll_that_cannot_keep_the_cadence_when_a_stop_watch_is_built` — three parametrized refusals in `StopWatch.__post_init__` |

## 4. UAT cases

### The two required greps

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.4-*.md | grep -v '  $'
(no output)

$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.4-*.md
(no output)
```

Both print nothing, which is the pass condition.

### The drop is tied to a save the case sends (T2)

PASS. `TC-8.4-01` now reads `tc-8401-stop-record-saved.json` after the two `final-save` sends it issues
into the `po` and `architect` panes, and requires `final_save_at` on both steps (`saved`), then measures the
stamp of the first line at three or fewer against the headline and requires `drop-seconds < 180.0`
(`drop-inside-180`). A drop caused by the 180 s kill cannot pass. Both are folded into `checks-ok`.

### The probe tells 0, 1 and 2 apart (T3)

PASS, and checked by running the case's own shell block against three prepared evidence files:

```
== case 1: no progress line, both files present
PROGRESS-NONE
…/tc-8403-stop-err.txt:0
…/tc-8403-stop-out.txt:0
grep=1
== case 2: a progress line present
PROGRESS-FOUND
…/tc-8403-stop-err.txt:1
…/tc-8403-stop-out.txt:0
grep=0
== case 3: an evidence file missing
PROGRESS-PROBE-ERROR: an evidence file is missing
```

Exit 1 is "no match" and gives `PROGRESS-NONE`; exit 0 is a match and gives `PROGRESS-FOUND`; a missing
file gives `PROGRESS-PROBE-ERROR`, so it can never read as a pass. An unreadable-but-present file would
record `grep=2` and report `PROGRESS-FOUND`, which is a loud failure, not a false pass.

### Other checks

| Check | Result |
| --- | --- |
| Cleanup kills no shared tmux server | PASS — `kill-server` appears in no `TC-8.4-*` file; `TC-8.4-01` cleans with `tmux -L celestia kill-session -t uat84` |
| The launchd label matches what the CLI derives | PASS — unchanged from round 2: the scratch checkout's origin `cfuat/uat84` gives `dev.celestia.cfuat-uat84.runner` |
| Each session registers its own window id | PASS — per-pane `#{window_id}` |
| tmux server matches the runner's | PASS — round 2's `-L celestia-uat84` is gone; every call is `-L celestia`, the server `TmuxCliApi` is fixed to |

No case defect found this round, so no case file was edited. One observation, not a defect: the
"stop is finished" assertions moved from `test_should_end_every_session…` to the new e2e case; the suite
still asserts them once.

## 5. Claim check — no socket shape changed

```
$ git diff --name-only a41289c..ac9e197 | grep -E 'control\.status|_api\.json|schema|status_presenter|get_status'
NONE
```

- No `control.status` use case or presenter, no `control.status.md`, no `control.status.schema.json`, no
  `designs/03-ingress-api/_api.json`.
- The vessel is still `registry/stop.json`; `Shutdown.saving` is a property only (`shutdown.py:163`), so it
  reaches no record and no response.
- The answers keep `CF601` (`RUNNER_UNAVAILABLE`): a timeout leaves the job loaded, a refused socket
  unloads it, and both answer exit 1. No new error code.

## 6. What remains unrun

| Case | State | Why |
| --- | --- | --- |
| `TC-8.4-01` five Agents, a line every 5 s, the count dropping after two saves | `NOT RUN` | Needs the VM `factory-lab`: a real runner under the scratch launchd label, five real panes, real `celestia final-save` |
| `TC-8.4-03` the empty stop | `NOT RUN` | Needs the VM: a real runner with no session and a real launchd job to boot out |
| `TC-8.4-02` the limit message at 205 s | `BLOCKED` | A stop past `STOP_WAIT` needs a hung runner tick, which no supported harness creates. Unit coverage is the evidence |

The blocking gap above is code, not a UAT case: one unit test for the stop poll's answer bound.
