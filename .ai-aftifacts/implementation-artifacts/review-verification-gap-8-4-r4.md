# Review — Verification Gap Finder: Story 8.4, round 4 (closing)

Lens: every acceptance criterion has a test that fails when the behaviour breaks, and no test passes
for the wrong reason.

- Target: `git diff ac9e197..a03eca3`, branch `story/8.4-stop-progress`, HEAD `a03eca3`.
- Earlier rounds: `review-verification-gap-8-4.md`, `-r2.md`, `-r3.md`; fixes claimed in
  `report-build-8-4-r4.md`, routed by `triage-8-4-r3.md`.
- Environment: `.ai-aftifacts/implementation-artifacts/current-situation-epic-8.md`. No VM run.
- Method: read the whole diff and every test in
  `runtime/celestia/shared/transports/cli/test_runner_commands.py` and
  `runtime/celestia/apps/test_cli_app.py`; searched the tree for the changed symbols (`failures`,
  `forget_stop`, `STOP_POLL_ANSWER_TIMEOUT`, `_replace_stream`, `os.devnull`); then ran my own mutations
  in copies of `a03eca3` at `/tmp/verify-gap-8-4-r4/{x1,x1b,x2,x3,x4,e1,e2,e3}`. The repo tree is
  untouched; no process was left running.
- Baseline on the copy: **87 passed** in 3.69 s
  (`pytest runtime/celestia/shared/transports/cli/test_runner_commands.py runtime/celestia/apps/test_cli_app.py`).

## Count

| Kind | Count |
| --- | --- |
| Regression gap | 1 |
| Broken-verification gap (unverified failure path) | 1 |
| Other findings | 2 |

## The four mutations the brief asked for

Each mutation was applied to a fresh copy of `a03eca3`, both module test files were run, and the copy
was rebuilt from the commit before the next one. Every one goes red on the named case, so these four
fixes are pinned.

| id | Mutation applied | Test that goes red |
| --- | --- | --- |
| X1 | `runner_commands.py:305` `- (watch.poll + STOP_POLL_ANSWER_TIMEOUT.total_seconds())` → `- watch.poll` | `test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound`, `test_runner_commands.py:460` `assert all(gap <= 5.0 for gap in gaps)` → False. 4 failed, 83 passed. The measured-cost shape (restore `cost = now - call_started` and budget it) also fails the same case: 3 failed, 84 passed |
| X2 | `runner_commands.py:292` `names: tuple[str, ...] \| None = None` → `= ()` | `test_should_read_the_shutdown_state_when_the_runner_never_answers_inside_the_bound`, `test_runner_commands.py:737` `any("Reading the shutdown state" in line …)` → False. 1 failed, 86 passed |
| X3 | `cli_app.py:196` drop `answer_timeout=STOP_POLL_ANSWER_TIMEOUT` | `test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner`, `test_cli_app.py:492` index 3 `('control.status', None) != ('control.status', timedelta(seconds=2))`. 1 failed, 86 passed |
| X4 | `runner_commands.py:250-251` drop `forget_stop()` | `test_should_poll_twice_before_calling_the_runner_gone_and_forget_the_stop_record` (`assert forgotten == [True]`, `:646`) and `test_should_drop_the_stop_record_when_the_runner_is_gone_before_it_finishes` (`assert not HOME.stop_file.exists()`, `test_cli_app.py:1219`). 2 failed, 85 passed |

X4 is pinned at both levels: the seam's spy and the real `main(["stop"])` against a real
`registry/stop.json`. That is what answers the round-2 question below.

## Findings

### F1 — the "two polls in a row" rule's reset is unverified, so one refused poll after a recovery unloads a live runner

- **Changed surface:** `runtime/celestia/shared/transports/cli/runner_commands.py:301` `failures = 0`,
  new in `a03eca3`, with the rule it serves at `:283` ("the socket must also refuse a connection on two
  polls in a row") and `:306` (`if failures >= 2 and not runner.is_running():`).
- **Impacted consumer:** the gone decision in `stop()`, `runner_commands.py:241-252`, which calls
  `launchd.bootout(label)` and then `forget_stop()` (`cli_app.py:197`) — it unloads the job and erases
  `registry/stop.json` while the runner is up.
- **Existing test evidence:**
  - `test_should_poll_twice_before_calling_the_runner_gone_and_forget_the_stop_record`
    (`test_runner_commands.py:618`) scripts `[WAITING, RUNNER_GONE, RUNNER_GONE]` with `alive=False`:
    three answers, failures never separated.
  - `test_should_answer_its_own_message_when_the_gone_job_is_already_unloaded` (`:658`) uses the same
    three-answer shape.
  - A repo-wide grep for `RUNNER_GONE` and `alive=False` under `runtime/` and `tests/` finds only those
    three sites; no test puts a healthy answer between two failed ones.
  - With the reset deleted (`e1`), the two module files give **87 passed**, and the full gate run also
    stays green (see the mutation table).
- **Missing verification:** a case with a failed poll, then a healthy poll, then a failed poll on a
  runner whose socket refuses, asserting the wait keeps going.
- **Demonstration:** script `[WAITING, RUNNER_GONE, WAITING, RUNNER_GONE, WAITING, ALREADY_STOPPED]`
  with `alive=False`. I ran it in the baseline copy and in `e1`:
  - baseline: `CF000`, `booted []` from `forget_stop`, stop ends at the 7th call;
  - reset removed: `CF601 The runner stopped answering before the stop finished. Its launchd job was
    unloaded; run \`celestia start\` again`, `forget_stop` fired, stop abandoned at the 5th call.
- **Consequence:** a refactor that moves or drops `failures = 0` ships a stop that boots out a runner
  that answered a moment earlier and wipes the stop record — the exact damage X5 was written to prevent —
  with all 87 tests and both gates green.
- **Disposition:** `patch` — add the seam case beside `:618`: the script above, `alive=False`,
  `assert result.data["summary"] == "Stopped. No Agent runs."`, `assert forgotten == []`,
  `booted == ["dev.celestia.acme-shop.runner"]`. It is the only shape that separates "two in a row" from
  "two ever".

### F2 — the guard that swallows a failed stream rebind has no test, so its whole purpose is unprotected

- **Changed surface:** `runtime/celestia/shared/transports/cli/runner_commands.py:193-194`
  `with contextlib.suppress(OSError, ValueError): _replace_stream(stream)` (X7 in
  `report-build-8-4-r4.md`: "An `EMFILE` or a `ValueError` from opening `/dev/null` now drops the line
  and lets the wait, the bootout and the exit code stand").
- **Impacted consumer:** every progress line of a stop through `_report_progress`
  (`runner_commands.py:206-212`), and the answer and bootout that follow it.
- **Existing test evidence:**
  - `test_should_boot_the_job_out_when_the_progress_stream_is_closed` (`:585`) uses a stream whose
    `write` raises, so it reaches the guard, but the real `os.open(os.devnull)` inside `_replace_stream`
    succeeds; the failure the new `suppress` handles is never provoked.
  - Grep for `_replace_stream`, `EMFILE` and `os.devnull` under `runtime/` and `tests/` finds the
    producer and that one case only; nothing patches `os.open`.
  - With the `suppress` removed (`e3`), both module files give **87 passed**; the full suite gives
    `5861 passed` and one failure in `test_login_coordinator.py`, unrelated to this diff and flaky under
    load (3 of 3 re-runs pass on the same copy).
- **Missing verification:** a case that makes `_replace_stream` fail — patch
  `runner_commands.os.open` to raise `OSError(EMFILE)` — and asserts the stop still answers and boots.
- **Demonstration:** stderr raising `BrokenPipeError` plus `os.open` raising `OSError(24, "Too many open
  files")`. Baseline: `stop()` returns normally, `booted == ["label"]`. With the `suppress` removed:
  `OSError(24, 'Too many open files')` escapes `stop()` and `booted == []`.
- **Consequence:** the only behaviour X7 adds is the one no test observes. A revert turns a full
  descriptor table into a crashed stop with the launchd job still loaded, and the suite reports success.
- **Disposition:** `patch` — one case beside `:585` that monkeypatches `runner_commands.os.open` and
  asserts `(result.data["summary"], result.exit_code) == ("Stopped. No Agent runs.", 0)` and the bootout.

## Round-1 and round-2 questions, re-checked

| Question | State | Evidence |
| --- | --- | --- |
| r1 H1: the UAT counts lines that **begin with** the headline | **closed** | `tests/uat/testcases/TC-8.4-01-a-stop-says-who-is-still-saving.md:194` `headlines = sum(text.startswith(HEADLINE) for text in texts)`, `:212` prints it, `:228-229` checks `texts[0].startswith(HEADLINE)` and `headlines == 1`; `HEADLINE` at `:177` is the bare sentence, so the health clause cannot break it. `tests/uat/test-plan.md:504` now says "the headline … once — the standard summary, so a health clause may follow it" |
| r2: no new test asserts a mock's call where the User's output is the contract | **holds** | Of the tests added or changed in `a03eca3`: four assert printed lines or the answer message (`test_runner_commands.py:432, 618, 650, 559`), one asserts the answer, exit code and bootout of a closed stream (`:585`), one asserts a real file (`test_cli_app.py:1219` `not HOME.stop_file.exists()`). The seventh, the X3 extension at `test_cli_app.py:459`, records a constructor keyword only — but the output contract it serves is asserted separately by `test_runner_commands.py:460` (a 2 s stalled call, every gap `<= 5.0`) and the timeout behaviour itself by `test_runner_rpc_api.py:86-95`; the wiring assertion is the missing link between them, not a substitute for an output check. The `forgotten == [True]` spy at `:646` is paired with the real-file check at `test_cli_app.py:1219` |

## Mutation evidence — my own runs

Copies at `/tmp/verify-gap-8-4-r4/<id>`; each holds one mutation of `a03eca3` and was deleted or left
unmodified from the committed content.

| id | Mutation | Result |
| --- | --- | --- |
| x1 | budget the poll only, drop the answer bound | 4 failed (target case among them) |
| x1b | budget the measured cost instead of the bound | 3 failed (target case among them) |
| x2 | `names` starts `()` | 1 failed |
| x3 | drop `answer_timeout` on the stop's poll client | 1 failed |
| x4 | drop `forget_stop()` on the gone path | 2 failed |
| e1 | drop `failures = 0` (the reset) | **0 failed**, 87 passed; the full suite also passes unchanged: `5862 passed in 583.03s` |
| e2 | answer the launchd fault again on the gone path | 1 failed — `test_should_answer_its_own_message_when_the_gone_job_is_already_unloaded` |
| e3 | drop the `suppress` around `_replace_stream` | **0 failed**, 87 passed; the full suite gives `5861 passed` and one failure in `test_login_coordinator.py`, unrelated to this diff and flaky under load (it passes 3 of 3 re-runs on the same copy) |

## Other findings

- The same untested-guard shape exists once more: `cli_app.py:236-240` swallows `OSError` from
  `JsonStopRepository.clear()` in `_forget_stop`, and no test makes `clear()` fail. A revert would let an
  unwritable record crash `main(["stop"])` after the answer was already decided. One case (patch `clear`
  to raise) would cover it; it is smaller than F2 and has the same fix shape.
- Carried, unchanged: the UAT's `gap-ok` (`TC-8.4-01:216`) compares printed lines only to each other,
  never the last line to the stop's own end, so a stop that prints four lines and then goes silent for
  the rest of the wait still reads `gap-ok True`. The cadence itself is caught by
  `test_runner_commands.py:460` and by the e2e's real stderr, so this stays a weak claim in the case.
