---
title: '8.4 Stop says which Agent it waits for'
type: 'feature'
created: '2026-11-10'
status: 'planned'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'a41289c'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/user-control.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/runner-socket.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/control.status.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/README.md'
---

# 8.4 Stop says which Agent it waits for

**Source:** `epics.md:2108-2127` (Story 8.4), FR-43 (`epics.md:103`), NFR-7 (`epics.md:115`),
coverage map `epics.md:280`, `:283`. Defect D6 (`tests/uat/run/2026-11-10-04/summary.md:37`).

As the User,
I want to see who is still saving,
So that I know a slow stop from a hung one (FR-43, NFR-7).

## Acceptance Criteria

Copied from `epics.md:2116-2127`:

| Line | Text |
| --- | --- |
| 2116 | **Given** five live sessions |
| 2117 | **When** `celestia stop` runs |
| 2118 | **Then** it prints `Stopping. Each Agent saves its work first.`, then one line at least every 5 s naming how many Agents are still saving and how long it has waited |
| 2120 | **Given** one Agent's save finishes |
| 2121 | **Then** the next progress line counts one fewer |
| 2123 | **Given** the wait passes the shutdown limit |
| 2124 | **Then** the message names the Agents still saving and the retry command, and the exit code is unchanged |
| 2126 | **Given** no Agent is still saving |
| 2127 | **Then** it prints `Stopped. No Agent runs.` and exits 0 |

The Story text also names these lines in `epics.md:2114` (`**Acceptance Criteria:**`) and
`:2119`, `:2122`, `:2125` (blank lines between the blocks).

## Implementation Notes

### What the defect is

`celestia stop` sends `control.stop`, then polls `control.status` once a second for up to
`STOP_WAIT` 205 s and prints nothing until it answers. `runner_commands.py:150-198` holds the whole
wait and has no output channel. The `Stopping. Each Agent saves its work first.` headline exists —
`stop_factory_usecase.py:18` `HEADLINE` and `status_summary.py:27` — but the CLI prints only the
**final** summary (`cli_app.py:377`), which is the `stopped` answer. The User sees 205 s of silence
and then `CF601` telling them to run it again.

### Where the count comes from, and why no response shape changes

The count of Agents still saving is in `registry/stop.json`, one `SessionShutdown` per Agent
(`shutdown.py:44-61`). A save is recorded there by `confirm_final_save_usecase.py:50-51`
(`final_save_at`), and the end of a step by `advance_stop_usecase.py:131` (`phase: done`).

- AD-1 (`ARCHITECTURE-SPINE.md:136`) says "The progress lives in `registry/stop.json`, runner-only and
  never committed … `control.status` reads `stopping` while either mode runs". So the spine names
  `stop.json` as **the** stop-progress vessel, and limits `control.status` to the single `stopping`
  flag.
- `control.status` `data` is closed: `control.status.schema.json:154` sets
  `additionalProperties: false`, and `control.status.md:22-36` lists every field. A new
  `data` field is a design-contract edit (source `_api.json` plus `tools/render_api.py`, the
  leader's commit). The Story does not need it.
- The CLI already reads a runner registry file for itself: `cli_app.py:205-208` `_deployed_sha`
  reads `registry/runtime.json` through `FileRuntimeRepository`, and `FactoryHome.stop_file`
  (`factory_home.py:40-42`) exists so the CLI and the runner name one path.
- The file is safe to read mid-stop: `replace_file` (`factory_files.py:76-88`) writes a temp file,
  `fsync`, then `rename`, so "A reader sees the old or the new file" — never a half-written one.

**NFR-7 through the socket.** The socket answers one request at a time, but the wait does not need
a streamed answer: `runner-socket.md:15` says "a read-only method (`control.status`) … reads files
only and runs beside it", so the 1 s poll keeps answering while the shutdown runs. The progress
line is produced **between** polls by the CLI, from the poll it already makes plus one small local
file read. No new method, no new field, no new error code. `stop` keeps `CF601` on timeout (exit 1)
and exit 0 when the Factory stops.

**Alternative the leader may reverse.** Put `stopping_agents` in `control.status` `data`. That is a
contract change: `control.status.schema.json:154`, `control.status.md`, `_api.json` and a
`tools/render_api.py` run, all in the leader's commit, and it contradicts AD-1's "`control.status`
reads `stopping`". The plan below does not take it. AD-2 (`:144`, "the CLI … sends one JSON-RPC
call … and prints the result") is the clause this plan reads loosely, as `_deployed_sha` already
does.

### Files to change

| File | Where | Change |
| --- | --- | --- |
| `runtime/celestia/shared/domain/entities/shutdown.py` | `Shutdown` (`:64-160`), after `session()` (`:159`) | New property `saving: tuple[str, ...]`: the Agent ids whose step `phase is not ShutdownPhase.DONE` **and** whose `final_save_at is None`. Pure, no I/O |
| `runtime/celestia/shared/domain/constants/timings.py` | after `STOP_POLL_SECONDS` (`:84`) | `STOP_PROGRESS_SECONDS = 5.0` with a comment naming NFR-7 |
| `runtime/celestia/shared/transports/cli/runner_commands.py` | `stop` (`:150-178`), `_wait_until_stopped` (`:181-198`) | New `@dataclass(frozen=True) class StopWatch` (`limit`, `poll`, `line_seconds`, `monotonic`, `sleep`); `stop` gains keyword-only `saving: Callable[[], tuple[str, ...]]` and `report: Callable[[str], None]`; the wait prints the headline once, a line every ≤5 s or on a count change, and the limit message names the Agents |
| `runtime/celestia/apps/cli_app.py` | `_runner_command` stop branch (`:183-185`), beside `_deployed_sha` (`:205`) | Pass `saving=lambda: _saving(home)`; new helper `_saving(home)` reading `JsonStopRepository(home.stop_file).read()`; import `JsonStopRepository` (`:37` area) |
| `runtime/celestia/shared/domain/entities/test_shutdown.py` | new case | The `saving` property |
| `runtime/celestia/shared/transports/cli/test_runner_commands.py` | new cases; `FakeLaunchd` (`:46-56`) gains `bootout`; new scripted stop runner | The four progress cases |
| `runtime/celestia/apps/test_cli_app.py` | `_stop_target` (`:965-978`), `test_should_answer_cf601_when_launchd_refuses_the_bootout` (`:1007-1020`), `test_should_boot_the_job_out_after_the_stop_answers_stopped` (`:782-797`), new case | The new call shape, the saving reader, "no progress when already stopped" |
| `tests/uat/testcases/TC-8.4-01-*.md`, `-02-`, `-03-` | new | The three cases |
| `tests/uat/test-plan.md` | `## 5. Test Case Index` | Three rows |

No change to `get_status_usecase.py`, `status_presenter.py`, `control.status.*`, the tmux, GitHub or
Claude adapters, and none to `tests/e2e/test_factory_lifecycle.py` (it reads `--json` on stdout and
must stay green as written).

### The code

`shutdown.py`, on `Shutdown`:

```python
@property
def saving(self) -> tuple[str, ...]:
    """The Agents whose final save the stop still waits for: no save written, and not ended."""
    return tuple(
        step.agent_id
        for step in self.sessions
        if step.phase is not ShutdownPhase.DONE and step.final_save_at is None
    )
```

`phase is not DONE` keeps a missed save out of the count once its step ended; `final_save_at is
None` makes the count drop on the **save** (criterion 2), not 10 s later at the end of the grace.

`runner_commands.py` needs two imports added: `sys` (for the stderr writer) and
`from dataclasses import dataclass` (for `StopWatch`). Current imports are `runner_commands.py:1-18`;
`Callable` already comes in from `collections.abc` at `:2`.

`runner_commands.py`:

```python
@dataclass(frozen=True)
class StopWatch:
    """How `celestia stop` spends its wait: the limit, the poll, the line cadence, the clock, the sleep."""
    limit: timedelta = STOP_WAIT
    poll: float = STOP_POLL_SECONDS
    line_seconds: float = STOP_PROGRESS_SECONDS
    monotonic: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
```

```python
def _report_progress(line: str) -> None:
    """A stop's progress is not the command's answer: stdout keeps one response, so the lines go to stderr."""
    print(line, file=sys.stderr)
```

`stop(runner, launchd, label, *, saving, watch=StopWatch(), report=_report_progress)`:
`control.stop` → on a non-OK answer return it unchanged → `headline = plain_summary(started)` →
`_wait_until_stopped(runner, watch, saving, report, headline)` returning
`(Response | None, names)` → `None` gives
`Response.failure(RUNNER_UNAVAILABLE, _limit_message(watch.limit, names))` → else
`launchd.bootout(label)` as today.

`_wait_until_stopped` keeps the deadline loop and adds, on the first answer that is not yet
`stopped`, `report(headline)` and `reported_at = monotonic()`; then each poll reads
`saving()`, and reports when `now - reported_at >= watch.line_seconds` or the names changed. It
returns the last names with the answer, so the limit message can name them.

```python
def _progress_line(names: tuple[str, ...], waited: int) -> str:
    if not names:
        count = "No Agent is still saving"
    elif len(names) == 1:
        count = "1 Agent is still saving"
    else:
        count = f"{len(names)} Agents are still saving"
    return f"{count}. Waited {waited} s."

def _limit_message(limit: timedelta, names: tuple[str, ...]) -> str:
    message = f"The Factory is still stopping after {int(limit.total_seconds())} s."
    if names:
        message += f" Still saving: {', '.join(names)}."
    return message + " The launchd job stays loaded; run `celestia status` and `celestia stop` again"
```

The limit message keeps `still stopping after <n> s` verbatim, so
`test_should_keep_the_job_loaded_and_answer_cf601_when_the_stop_never_finishes` (`test_cli_app.py:994`)
stays green. Names are fixed Agent ids, never display names: `control.status.md:27` says an
`agent_id` is "Never a display name", and `stop.json` holds no display name.

`cli_app.py`:

```python
def _saving(home: FactoryHome) -> tuple[str, ...]:
    """The Agents a stop still waits for, from the runner's own record: the CLI reads it between polls."""
    shutdown = JsonStopRepository(home.stop_file).read()
    return shutdown.saving if shutdown is not None else ()
```

`_saving` answers `()` on a missing or unreadable record (`json_stop_repository.py:22-25` logs and
returns `None`), so a stop never fails on this read.

### Tasks, in order

1. Add `Shutdown.saving` to `shutdown.py` and its case to `test_shutdown.py`.
   *Verify:* `pytest runtime/celestia/shared/domain/entities/test_shutdown.py`.
2. Add `STOP_PROGRESS_SECONDS` to `timings.py`. *Verify:* `ruff check runtime/celestia/shared/domain`.
3. Rework `stop` and `_wait_until_stopped` in `runner_commands.py`; add `StopWatch`,
   `_report_progress`, `_progress_line`, `_limit_message`. *Verify:* `pytest
   runtime/celestia/shared/transports/cli/test_runner_commands.py`.
4. Add `_saving` and the `_runner_command` wiring in `cli_app.py`; update the two direct `stop`
   call sites in `test_cli_app.py` to `StopWatch` and `saving=…`; add the two new cases there.
   *Verify:* `pytest runtime/celestia/apps/test_cli_app.py`.
5. Run the four gates in order (below) over the whole tree. *Verify:* the exit status of each.
6. Write the three UAT cases and the three rows in `tests/uat/test-plan.md`; run `TC-8.4-01` and
   `TC-8.4-03` on `factory-lab`; record the result in `## Verification`. *Verify:* evidence files
   in `tests/uat/run/<date>-<nn>/evidence/`, `tart-box status` prints `factory-lab is off`.
7. Commit on branch `feat/8-4-stop-progress`, one Conventional Commit, no trailer.

### Tests, one line per acceptance criterion

| AC | File | Test |
| --- | --- | --- |
| 1 | `runtime/celestia/shared/transports/cli/test_runner_commands.py` | `test_should_print_the_headline_then_one_line_at_least_every_five_seconds_when_a_stop_waits` — the headline first, then gaps between 2 s and 5 s on fractional stamps; `test_should_keep_the_cadence_when_one_poll_costs_the_whole_answer_bound` — cheap polls, then one that spends the 2 s bound, every gap ≤ 5 s; `test_should_keep_the_cadence_when_one_poll_takes_three_seconds` |
| 2 | same | `test_should_count_one_agent_fewer_when_a_final_save_arrives` |
| 3 | same | `test_should_name_the_saving_agents_and_the_retry_command_and_keep_the_exit_code_when_the_wait_passes_the_limit`; `test_should_read_the_shutdown_state_when_the_runner_never_answers_inside_the_bound` — a runner that never answers inside 2 s is not reported as "No Agent is saving" |
| 4 | same | `test_should_say_no_agent_is_still_saving_then_the_stopped_summary_when_none_is_left` — the Given is the runner's `running` answer with `saving() == ()`, not an already-stopped runner |
| 3, 4 | `runtime/celestia/apps/test_cli_app.py` | `test_should_boot_the_job_out_after_the_stop_answers_stopped` (extended: `captured.err == ""` on a court with no Agent) |
| — (the count rule) | `runtime/celestia/shared/domain/entities/test_shutdown.py` | `test_should_name_the_agents_with_no_save_when_the_stop_reads_its_saving_agents` |
| — (the wiring) | `runtime/celestia/apps/test_cli_app.py` | `test_should_read_the_saving_agents_from_stop_json_when_the_cli_builds_its_list`; `test_should_count_the_agents_from_stop_json_on_the_cli_progress_line` |
| — (the 2 s poll bound) | `runtime/celestia/apps/test_cli_app.py` | `test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner` — records `answer_timeout` per call: `control.stop` keeps the 30 s default and the wait's `control.status` gets 2 s |
| — (a runner that stops answering) | `runtime/celestia/shared/transports/cli/test_runner_commands.py` | `test_should_read_the_shutdown_state_when_the_runner_never_answers_inside_the_bound` — the wait says the runner is slow, polls on, and answers at the limit; the CLI never declares it gone |
| — (the closed stream) | `tests/e2e/test_factory_lifecycle.py` | `test_should_finish_the_stop_and_exit_zero_when_the_progress_stream_is_closed` — the `2>&1 \| head -1` and `2>&-` shapes, each a real CLI process |

The seam cases use one fake clock (`FakeClock`, `test_runner_commands.py:73`), a scripted
`control.status` responder (`ScriptedStopRunner`, whose `costs` gives each call its own duration),
`FakeLaunchd` with `bootout`, and `report=lines.append` so the printed order and the gaps between lines
are asserted as `(clock.now, line)` pairs. AC 3 also asserts
`(result.to_dict()["code"], result.exit_code) == ("CF601", 1)` and `mock_launchd.booted == []`.

`tests/e2e/test_factory_lifecycle.py::test_should_end_every_session_and_boot_the_job_out_when_the_cli_stops`
(`:104-127`) is the five-session proof that the stop still ends every session.

### Gate commands

From the repo root, in this order:

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

No design file changes, so no `designs/tools/` render or check run.

### UAT on the VM

Harness gate: **the agent can drive and observe this Story.** The stop path needs no Claude Code
turn: `TC-8.4-01` registers five tmux panes on the Factory's own server `-L celestia` as sessions, so the
count, the cadence and the end are observed from the CLI's own timestamped lines and `registry/stop.json`
— not from the product's report.

| Case | Command and setup | Evidence |
| --- | --- | --- |
| `TC-8.4-01` five sessions, a line every 5 s, the count drops | Scratch home and a scratch checkout whose origin slug is `cfuat-uat84`, served by the real `runner_app.py` under `dev.celestia.cfuat-uat84.runner`; five panes of session `uat84` on `tmux -L celestia`, one per shared Agent, registered with their `pid` and `window_id`. `celestia stop` writes stdout to `tc-8401-stop-out.txt`, stderr through a fifo stamped with `time.time()` at two decimals into `tc-8401-stop.txt`, and its exit code to `tc-8401-exit.txt`. After the first `Waited` line, two `celestia final-save` sends go to the `po` and `architect` panes | `evidence/tc-8401-stop.txt`, `-stop-out.txt`, `-exit.txt`, `-stop-record-notice.json`, `-stop-record-saved.json`, `-checks.txt` |
| `TC-8.4-02` the limit names the Agents and the retry | **BLOCKED**, see `## Deferred` | — |
| `TC-8.4-03` an empty stop | The same scratch runner with no registered session; `celestia stop > tc-8403-stop-out.txt 2> tc-8403-stop-err.txt`, then `tc-8403-exit.txt` and a `grep` probe that tells "no match" (`grep=1`) from "file missing" | `evidence/tc-8403-stop-out.txt`, `-stop-err.txt`, `-exit.txt`, `-progress-count.txt` |

`TC-8.4-01` asserts through `tc-8401-checks.txt`: exactly one line starts with
`Stopping. Each Agent saves its work first.` and it is the first; every gap between the fractional stamps
is ≤ 5 s (`gap-ok True`); the counts start at `5` and a later line reads `3` or fewer, with
`final_save_at` on both `po` and `architect` and the drop inside 180 s (`drop-inside-180 True`), so a drop
caused by the 180 s kill cannot pass; the summary starts `Stopped. No Agent runs.`; `exit=0`;
`checks-ok True`. `TC-8.4-03` asserts the first stdout line is `Stopped. No Agent runs.`, the probe
prints `PROGRESS-NONE` (both evidence files present, both counts `0`, `grep=1`), and `exit=0`.
Both run headless (`tart-box start`); the VM is stopped with `tart-box stop` before the run summary.

The real five-Agent court was observed in `tests/uat/run/2026-11-10-04` (defect D6) and is not
rerun: that run cost ten PO turns, about `$2.10` on the PO's meter (`summary.md:45`), and each
`start` spends the day's Claude budget (`current-situation-epic-8.md:34`).

## Verification

Unit and e2e proof on the build host, at the Story's head:

| Check | Result |
| --- | --- |
| `ruff format --check` | 1124 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5859 passed |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

A runner that stops answering mid-wait is a slow poll: the wait prints the stall line, polls on to the
limit, and answers `CF601` with the limit message. The CLI never declares it gone, never boots the job out
mid-wait and never deletes `registry/stop.json`; `decision-8-4-withdraw-gone-path.md` withdraws that path,
and its tests are deleted.

UAT: `TC-8.4-01` and `TC-8.4-03` are NOT RUN; they need the VM, which this round did not start.
`TC-8.4-02` is BLOCKED as `## Deferred` says. The unit cases above are the evidence for every AC until
the leader dispatches the two VM runs.

### Open questions

| Question | Answer, with the evidence |
| --- | --- |
| Does the progress line need a new `control.status` `data` field? | **No.** `control.status.schema.json:154` closes `data`, and AD-1 (`ARCHITECTURE-SPINE.md:136`) gives `registry/stop.json` as the progress vessel while `control.status` answers only `stopping`. Reading it from the CLI adds no contract. The alternative and its cost are above |
| Does the socket answer during a stop? | **Yes.** `runner-socket.md:15`: a read-only method (`control.status`) "reads files only and runs beside" the worker thread. `stop_factory_usecase.py:24-28` says the same |
| What exactly is "still saving"? | A step whose `phase is not DONE` and whose `final_save_at is None`. `confirm_final_save_usecase.py:50-51` writes the save; `advance_stop_usecase.py:99-114` moves the step to `term` after the save or the 180 s timeout, so a saved Agent leaves the count on its save (AC 2) and a killed one leaves it at `done` |
| Does the empty court print the headline? | **No.** `stop_factory_usecase.py:51-58` records `stopping=False` when no session runs, so the first `control.status` answers `stopped` and the CLI returns before it prints a headline |
| Is the exit code changed? | **No.** The limit answer is `Response.failure(ErrorCode.RUNNER_UNAVAILABLE, …)` (`runner_commands.py:169-173`), `CF601`, exit 1; `response.py:38-40`. The stopped answer is OK, exit 0 |
| Where do the progress lines go? | **stderr.** `user-control.md:24` gives stdout the summary and `--json` the response object; the e2e helper parses stdout as JSON (`factory_scratch.py:299-319`), so a line on stdout would break `celestia stop --json`. NFR-7 says nothing about the stream |
| Display names or ids in the limit message? | **Fixed ids.** `stop.json` holds no display name (`shutdown.py:48`), and `control.status.md:27` says an `agent_id` is never a display name |
| Does this need a new `CF` code? | **No.** `error-codes.md` has `CF601` for an unresponsive runner; the timeout keeps it |

## Deferred

| Item | Blocker |
| --- | --- |
| `TC-8.4-02` — the 205 s limit message observed on the VM | A stop that passes `STOP_WAIT` needs a runner tick stuck past 180 s + 10 s + 3 ticks. `advance_stop_usecase.py:99-131` always reaches `done` from a killed or timed-out step, so the only reachable limit is a hung tick, and no supported harness can freeze the runner's worker thread. `TC-1.14-03` (`tests/uat/run/2026-11-01-02`) is the closest run: its two unsaved sessions ended at 193 s, inside the 205 s limit. Covered at unit level by `test_should_name_the_saving_agents_and_the_retry_command_and_keep_the_exit_code_when_the_wait_passes_the_limit` |
