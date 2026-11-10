# Triage — Story 8.4, round 1

Base commit of the round: `a5ccd05` on `story/8.4-stop-progress`.
Sources: `report-verify-8-4.md`, `review-blind-hunter-8-4.md`, `review-edge-cases-8-4.md`,
`review-verification-gap-8-4.md`.

The leader read all four reports and routed each finding. A row marked **wrong layer** is not fixed where
the reviewer pointed.

## High

| id | Finding | Route | Required fix |
| --- | --- | --- | --- |
| H1 | The printed headline is `plain_summary(started)`, which carries the health clause, so the UAT's exact `count(...) == 1` can never hold | **wrong layer: test** | The design package names no such sentence, and `FactoryStatusPresenter` appends health to every summary. AC1 now says the headline "may carry the health clause after it" (`epics.md`, Story 8.4). Change `TC-8.4-01` and the `test-plan.md` row to count lines that **begin with** the headline, not lines equal to it |

## Medium — product

| id | Finding | Required fix |
| --- | --- | --- |
| M1 | `runner_commands.py:228` measures the cadence from the last print at poll instants, so one line can land at 5.0-6.0 s and NFR-7 says 5 s | Decide from the next due time, not from the last print: with `poll = 1 s`, a line must come no later than 5 s after the previous one. Prove it with a fractional fake clock, not whole seconds |
| M2 | `runner_commands.py:169` `print(..., file=sys.stderr)` is unguarded, so `celestia stop 2>&1 \| head -1` raises `BrokenPipeError` and the job is never booted out | Guard the write: a closed or failing stderr must never abort the wait or skip `launchd.bootout` |
| M3 | `cli_app.py:215` reads an absent or unreadable `stop.json` as "nothing is saving", so the CLI prints `No Agent is still saving.` while five save | Distinguish unknown from empty: when the file is missing or unreadable, print no count line, or say the shutdown state is being read. Never claim no Agent is saving unless the state says so |
| M4 | `runner_commands.py:219-220` reports a runner that died mid-wait with the timeout message | Say the runner stopped answering and still boot the job out; keep exit code and `CF601` for the real timeout |

## Medium — test

| id | Finding | Required fix |
| --- | --- | --- |
| M5 | `_report_progress` can be a no-op and all 5,840 tests still pass | One case that drives the **real** CLI stop path and asserts the progress line on stderr |
| M6 | `saving=lambda: ()` in `cli_app.py:186` passes every test, so the real reader is unpinned | One case that writes a `stop.json` and asserts the count line the real `_saving` produces |
| M7 | `test_runner_commands.py:403` asserts `gap <= 5` on whole-second stamps, which fails on correct code after ~27 lines | Use fractional stamps, or assert the bound the product actually promises; the test must fail for the right reason |
| M8 | `TC-8.4-01:41` names a launchd label `celestia stop` never uses | The verifier reports this fixed in the case files; confirm the label matches what `cli_app` derives, and if it still differs, fix the case |
| M9 | `TC-8.4-01:97` registers `window_id "@0"` for all five sessions | Register the real window id per session |
| M10 | `TC-8.4-01:73,:209` cleanup kills `tmux -L celestia` | Cleanup must remove only the windows this case created, never the server |

## Low — accepted, fix now because they are cheap

| id | Finding | Fix |
| --- | --- | --- |
| L1 | `shutdown.py:168` duplicates `SessionShutdown.final_save` | Reuse the existing property |
| L2 | `docs/demo/live-demo.md:380` promises two lines | Say the stop now prints a progress line every 5 s |

## Low — accepted, not fixed now

| id | Finding | Reason |
| --- | --- | --- |
| L3 | A step in `TERM` after its 180 s save timeout still counts as saving for the grace window | Correct: it has not saved. Recorded in the Story spec's `## Deferred` if the builder disagrees |
| L4 | `time.monotonic` does not advance while the Mac sleeps | The existing timing rule; not this Story's to change |

## Round rule

The Story cannot close with a high or a medium finding open. Fix H1 and M1 to M10. When you report, say
per id what you did, and name anything you did not fix with its reason.
