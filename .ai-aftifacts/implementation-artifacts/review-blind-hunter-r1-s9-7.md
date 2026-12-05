# Round 1 review — Blind Hunter — Story 9.7

Object: `git diff 8cfd5fe4..be5a25f4` on `feat/9-7-labs-tab-budget-truth`. Lens: context-free, findings only.
Finding floor: diff is 94.5 kB → sqrt(94.5) = 9.72, +1 = 10.72, floor = 10, min(10,10) = **10**. Found 14.

## High

### H1 — A destroyed Lab leaves every already-ended session's pane on screen

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1774`
```python
StopSessionCommand(agent_id=f"{lab_id}-{VALIDATOR_AGENT}", end_reason=LAB_DESTROYED_REASON)
```
`_destroy_lab` stops only the App Validator. Panes kept by earlier ends (`story-end`, `crash`) belong
to sessions the registry no longer holds, and `session_end_fields` (`shared/domain/rules/session_end.py:13`)
does not record `window_id`, so nothing can find those panes again. RD-5 says "A destroyed Lab closes
its panes", AC 3 says "its panes close", and `tests/uat/testcases/TC-9.7-01-…:123-140` asserts that
every pre-destroy pane is gone — so the case cannot pass. The `lab-destroyed` branch of
`AdvanceStopUseCase._end_pane` fires only for a session the registry still knows.
Smallest fix: add `"window_id": entry.window_id` to `session_end_fields`, and in `_destroy_lab` iterate
the Lab's `session.ended` records (plus the validator stop) and `kill_pane` each recorded pane.

### H2 — A crash resume adds a pane beside the crash pane it just kept

`runtime/celestia/modules/sessions/usecases/refresh_session_status_usecase.py:150`
```python
if self._resume(entry, now):
```
The crash branch prints the end line into the dead pane (`_print_end`, line 214) and then resumes the
session; `LaunchSessionCommand` splits a new pane into the same tab. One Agent now owns two panes: the
kept crash pane and the live one, and every further crash adds another. RD-5 says a resumed session
replaces its pane; the AC says "one pane per Agent".
Smallest fix: in `_resume`, on a successful relaunch close the old pane (`self._tmux.kill_window(entry.window_id)`),
or pass the old pane to the launch and have `_print_end` skip a session that is about to resume.

### H3 — Every restart reason keeps a pane that is then re-launched beside

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:142`
```python
if end_reason == "lab-destroyed":
```
Only `lab-destroyed` closes. `runtime-update`, `signal-restart` and `epic-restart` steps carry a
`relaunch` (`shutdown.py:46`), so the old pane keeps `session ended runtime-update at …` while the
relaunched session opens another pane in the same tab. Each runtime deploy leaves one more stale pane
per Agent, and Story 9.13 keeps the same session ids across a deploy, so the duplication is permanent.
Smallest fix: close the pane when `step.relaunch is not None`; keep it only for an end that never
returns (the rule RD-5 already states for `window-closed`).

## Medium

### M4 — The placeholder is killed before the launch proves a pane, so a failed launch empties the tab

`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:152-153`
```python
if lab_of(command.agent_id) is not None:
    self._kill_placeholders()
```
`_launch_window` runs after this and can fail twice (`CF999`), or the registry/record write can raise
(after which the new pane is killed at line 171). The Labs window then holds no pane at all: the
"No Lab runs yet." placeholder is gone and no Agent pane replaces it. The new test enforces this order
(`assert launcher.run.argvs.index(killed) < … "new-session"`), so a wrong implementation passes.
Smallest fix: launch first, kill the placeholder only after `_launch_window` returns a live pane
(or restore the placeholder on the failure path); invert the test's order assertion.

### M5 — The kept pane is a `sleep 86400` shell, so the end line stops being the last line next day

`runtime/celestia/shared/api/impl/tmux_cli_api.py:168`
```python
f"printf '%s\\n' {shlex.quote(line)}; exec sleep 86400",
```
Two problems. Each ended session leaves one `sleep` process forever until it exits, and the design
contract (`designs/04-egress-api/tmux.md:17`) says "Keep a pane | **No tmux call**": the approved
mechanism is not a respawn. After 24 h the shell exits; with `remain-on-exit` tmux then shows the pane's
dead state, so the AC "last line is `session ended …`" holds for one day only. Nothing tests this.
Smallest fix: use a shell that waits without exiting (e.g. `read` from a never-written fifo) or print
the line with `set-option -w remain-on-exit on` plus the pane's own last output, and state the lifetime
in the design; at minimum add a test for the exit case.

### M6 — A subagent that runs longer than 512 kB of transcript is reported as `0 sub`

`runtime/celestia/shared/api/impl/claude_transcript_api.py:12`
```python
TAIL_BYTES = 512 * 1024
```
`running_subagents` counts `started - ended` inside the tail only. A long Agent turn (or a large tool
output) can push the subagent's `tool_use` line out of the window while it still runs; the line then says
`0 sub` — the exact truth AC 6 asks for. No test builds a transcript larger than `TAIL_BYTES`, so the
truncation path is unverified on the one case where it matters.
Smallest fix: when the file is larger than the tail, start the window at the last line that carries a
`tool_use_id` (a result closes every earlier open start), and add a >512 kB fixture.

### M7 — Every status-line refresh re-reads every session log of the Factory

`runtime/celestia/modules/metering/usecases/write_meter_reading_usecase.py:86`
```python
return {start.session_id: start for start in newest_starts(session_starts(self._records))}
```
`session_starts` globs `agents/*/sessions.jsonl` and `labs/lab-*/agents/*/sessions.jsonl` across the live
tree and the archive, and opens each file. This runs inside `celestia-statusline`, which Claude Code
starts per Agent every 30 s (`status-line.md`), so the cost is Agents × 2 per minute and grows with
every Lab and every archived log, just to find one session id's start.
Smallest fix: read only the log of the session's own Agent id (or keep a small
`meter/session-roles` index the runner writes), since the line only needs one start.

### M8 — The meter pass scans every session log on every tick once any session has ended

`runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:153`
```python
started = self._started_roles() if any(name not in registered for name in readings) else {}
```
`meter/*.json` is never pruned (`file_meter_repository.py:23`), so every ended session stays in
`readings`; after the first end this condition is true forever and the 60 s meter pass walks all
`agents/` and `labs/…/agents/` logs plus archives. It also re-reads the registry on each pass.
Smallest fix: build `started` only for the unregistered ids and remember the id→role result in the
stored `MeterState` (the baseline already keeps `role`), so a known id needs no second read.

### M9 — The status line reports the launch model, not the model answering now

`runtime/celestia/modules/metering/usecases/write_meter_reading_usecase.py:71`
```python
start.model if start is not None else reading.model,
```
`designs/05-claude-code-integration/status-line.md:11-13` says model and effort come "from its
`session.started` record **when the input lacks them**". Effort follows that rule (line 72); model
inverts it. A User who switches model with `/model` keeps seeing the launch model until the next launch,
while the meter file and `cost.summary` see the new one. The test never covers a start record whose
model differs from the input.
Smallest fix: `reading.model or (start.model if start is not None else None)`, and add that case.

### M10 — The spec claims an input subagent count that the code never reads

`.ai-aftifacts/implementation-artifacts/spec-9-7-the-labs-tab-and-the-budget-tell-the-truth.md:36`
```
record, and the subagent count from the input when it carries one, else from the transcript's starts
```
`WriteMeterReadingUseCase._line` only calls `self._running_subagents(start)`; no `status_line` reader for
a subagent count exists (`shared/domain/rules/status_line.py` gained only `effort_of`). If the 2.1.308
input does carry a count — the Q2 question this Story defers — the implemented line ignores it and the
spec's stated behaviour is false.
Smallest fix: either add `status_line.subagents_of(document)` and prefer it, or delete the input clause
and say the transcript is the only source until Q2 is measured.

### M11 — The UAT's scrollback check passes a pane with no scrollback

`tests/uat/testcases/TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md:114`
```
(verify: `tmux -L celestia capture-pane -p -t "<pane>" -S -40 | wc -l` prints more than `1`)
```
`capture-pane -p` prints the whole visible pane (≈24 lines) whatever its history holds, so an
implementation that clears the scrollback — the failure RD-5 and AC 2 exist to prevent — still prints
more than 1 line and passes.
Smallest fix: capture the pane's last 40 lines *before* the end into `evidence/` and assert that a line
from that capture still appears after the end line is written (grep the old text).

### M12 — Scenario 4 claims a second budget copy that is never taken

`tests/uat/testcases/TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md:183`
```
`cost_usd` from its own `meter/<id>.json`, and a second copy of `budget.json` five seconds later is
equal)
```
The case copies `budget.json` once. "The meter pass runs at least twice" is a Given, but nothing waits
for a second pass or compares two files, so a spend that drifts on the second pass (the double-count
this Story fixes) still passes.
Smallest fix: after five seconds copy to `tc-9701-s4-budget-after.json` and `diff` the two files.

## Low

### L13 — The `kill-pane` failure path lost its test; the fake's `kill_error` is now dead

`runtime/celestia/modules/sessions/usecases/fakes.py:120`
```python
kill_error: Exception | None = None,
```
The one test that exercised it (`test_should_finish_the_step_and_warn_when_the_window_cannot_be_closed`)
now passes `print_error`. `kill_error` has no remaining user, and the `lab-destroyed` warning branch
(`advance_stop_usecase.py:150`) is untested.
Smallest fix: keep one test with `kill_error` for the `lab-destroyed` path, or delete the parameter.

### L14 — A retried stop can print a time that differs from the `session.ended` record

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:129`
```python
self._end_pane(entry, step.end_reason, now)
```
`_record_end` is idempotent ("an earlier tick's record of it stands"), but `_end_pane` always receives
the *current* tick's `now`. If a tick wrote the record and failed before the pane step, the retry prints
a later time than the record, and UAT scenario 2 checks the two to the second.
Smallest fix: print the time of the record `_record_end` kept (return it), not `now`.
