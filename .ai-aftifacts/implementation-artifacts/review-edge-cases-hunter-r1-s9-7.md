# Review — Edge Cases Hunter, round 1, Story 9.7

- Lens: `edge-case-hunter` (`bmad-code-review/review-prompts/edge-case-hunter.md`). No other lens.
- Object: `git diff 8cfd5fe4..be5a25f4` on `feat/9-7-labs-tab-budget-truth`.
- Method: path tracing from the changed lines. Each finding below is a path the diff reaches and does
  not guard. Severity: high = wrong in a normal path; medium = wrong under a routine failure; low =
  wrong under a rare event or cosmetic.
- No code was edited.

Counts: **2 high, 3 medium, 7 low**.

---

## High

### H1 — A `story-end` session never gets its end line

`runtime/celestia/modules/sessions/usecases/refresh_session_status_usecase.py:138` and `:145`

```
                    if not fresh:
```
```
                        self._print_end(entry, verdict.end_reason, now)
```

The end line is printed only when `fresh` is True and the verdict is `crash` (`:142`, `:145`). The
normal Dev Agent end writes the record from another process:
`confirm_final_save_usecase.py:88-100` appends `session.ended` with reason `story-end` and the same
`session_end_request_id(entry)`. The later tick finds that record, so `_end` returns `fresh=False`,
the tick runs `continue` at `:140`, and `_print_end` is never called.

**Failing scenario.** A Dev Agent ends a Story (`celestia final-save`), its `claude` exits, the pane
stays dead under `remain-on-exit`. The Labs tab then shows tmux's "Pane is dead", not
`session ended story-end at <time>`. This is the most common session end in the product and AC 2
fails for it. The `keep` branch has the same shape at `:134-135`.

**Smallest fix.** Print the end line on the not-fresh path too, using the reason the first record
holds:

```python
if not fresh:
    if verdict.end_reason == "crash":
        self._print_end(entry, str(record.fields.get("end_reason") or verdict.end_reason), now)
    continue
```

`print_pane_end` respawns the pane as a shell, so `pane_dead` is False on the next tick and the line
is not printed twice.

**Real.** The record id is deterministic in both writers.

### H2 — A relaunched Agent adds a pane; nothing removes the previous pane

`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:154` (`_launch_window`)
with `runtime/celestia/shared/api/impl/tmux_cli_api.py:92` (`split-window`) and
`advance_stop_usecase.py:147`

```
        pane = self._launch_window(tab_of(command.role), display_name, command.cwd, argv)
```

When the tab already has a window, `new_window` splits it (`tmux_cli_api.py:92`). The kept end-line
pane is in that window and dies with `exec sleep 86400`, so it stays. `_kill_placeholders`
(`:197-208`) kills only panes carrying `@celestia-placeholder`.

**Failing scenario.** A Dev Agent ends Story N (`story-end`, pane kept, H1), the Delivery Manager
launches the Dev Agent for Story N+1: the same tab splits a new pane. After 20 Stories the Labs tab
holds 20+ panes and 20+ `sleep` processes. The same growth comes from every crash resume
(`refresh_session_status_usecase.py:236-243`) and every `runtime-update`/`signal-restart` relaunch.
This contradicts D26 and AC 1's "one pane per Agent".

**Smallest fix.** Tag each Agent pane with `@celestia-agent <agent_id>` in `new_window` (the option
machinery already exists at `tmux_cli_api.py:140`) and, in the launch handler, kill the pane carrying
that agent's own tag before the split — or `respawn-pane` that pane instead of splitting.

**Real.** `story-end` is dispatched per Story; the stop record mode is `SESSION` and
`_finish_when_done` does not call `end_session()`.

---

## Medium

### M1 — A stale pane id after a tmux server restart is respawned with `-k`

`runtime/celestia/shared/api/impl/tmux_cli_api.py:160-164`

```
            "respawn-pane",
            "-k",
            "-t",
            pane_id,
```

`entry.window_id` is a tmux pane id recorded before the restart (`TmuxWindow.window_id` is
`#{pane_id}`). Pane ids restart at `%0` on a new server. `print_pane_end` does not check that the
pane is dead or that it belongs to the session the registry names.

**Failing scenario.** The User kills the tmux server (`pkill tmux`, a tmux upgrade, `kill-server`),
the runner keeps its registry. A new Lab Agent launch creates `%0`; a stale registry entry also holds
`%0`, and that new pane is dead (or the entry ends through `advance_stop`). `respawn-pane -k` kills
whatever process now holds `%0` and prints a false `session ended ...` line. `kill_window` for
`lab-destroyed` (`advance_stop_usecase.py:143`) has the same misidentification, but the `-k` respawn
also leaves the lie visible instead of removing the pane.

**Smallest fix.** Before the respawn, read `#{pane_dead} #{pane_pid}` for the target and return
False unless `pane_dead == 1` (or the pid equals the session's recorded pid).

**Real.** The runner is a launchd process, independent of the tmux server.

### M2 — The subagent count reads a byte tail, so a start outside it reads as `0 sub`

`runtime/celestia/shared/api/impl/claude_transcript_api.py:12` and `:33-34`

```
TAIL_BYTES = 512 * 1024
```
```
            if size > TAIL_BYTES:
                source.seek(size - TAIL_BYTES)
```

A start written before the tail and its result after it leaves `started` empty: the count is 0 while
two subagents run. The reverse case (result outside the tail) leaves a start unmatched: the count is
1 after the subagent returned. A single line larger than the tail makes the read empty.

**Failing scenario.** An Agent runs three subagents whose prompts and outputs total more than 512 KB
in one turn; the status line shows `0 sub` for the minutes they run.

**Smallest fix.** Keep the tail for the common case, but when the tail was cut and
`running_subagents(tail) > 0`, read the whole file once; the cost is paid only while a subagent runs.

**Real.** 512 KB is one or two large tool results.

### M3 — A subagent killed with its session reads as running forever

`runtime/celestia/shared/domain/rules/running_subagents.py:38`

```
    return len(started - ended)
```

A `claude` killed mid-subagent (crash, stop, SIGKILL) leaves the `tool_use` line and no
`tool_result`. The transcript is kept and the session is resumed with `--resume` on the same file, so
the unmatched start stays in the tail for the rest of the session.

**Failing scenario.** A stop lands while a Review Lead runs a subagent. On restart its status line
reads `1 sub` forever while nothing runs; the same after `celestia stop`/`start` for a PO session.

**Smallest fix.** Clear unmatched starts when the turn that held them has ended: drop `started` when
an assistant entry reports `stop_reason` other than `tool_use` (and at a `user` text entry that is a
new prompt). A resume therefore starts from 0.

**Real**, subject to the transcript's `stop_reason` field; the format is the same one `_usage`
already parses.

---

## Low

### L1 — The placeholder is killed before the launch can fail

`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:152-154`

```
        if lab_of(command.agent_id) is not None:
            self._kill_placeholders()
        pane = self._launch_window(tab_of(command.role), display_name, command.cwd, argv)
```

`_launch_window` raises `CF999` after two launches that end at once. The placeholder was already
killed; it was often the only pane of the Labs window, so the tab disappears until the next
`celestia open`.

**Smallest fix.** Call `_kill_placeholders()` after `_launch_window` returns, or open the placeholder
again in the `CF999` path.

**Real**, conditional on a bad launch (wrong settings, refused login at the next start).

### L2 — A placeholder opened before this version carries no option

`runtime/celestia/shared/api/impl/tmux_cli_api.py:140` (`placeholders()` reads only the option)

```
        self._tmux("set-option", "-p", "-t", fields[0], PLACEHOLDER_OPTION, "1")
```

The option is new in this diff. A Labs placeholder created by the previous runtime is still running
(`exec sleep 86400`) and has no option, so `_kill_placeholders` cannot find it and the first Lab
Agent splits beside it. Two panes, AC 1 fails, until a stop or a new tmux session.

**Smallest fix.** Also treat a pane in the Labs window whose `pane_current_command` is `sh`/`sleep`
and whose text starts with `No Lab runs yet` as a placeholder, or accept and document that the tab
heals at the next stop.

**Real** for an upgraded installation with a live view.

### L3 — The stop drops the step before the pane work; one tmux failure loses the line

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:131-132`

```
        self._registry.remove(entry.agent_id)
        self._end_pane(entry, step.end_reason, now)
```

`_end_pane` never fails the step, by design. If the runner dies between the remove and the pane
work, or `print_pane_end` warns, the next tick finds no registry entry and drops the step
(`:72-76`), so the record exists but no pane ever shows the line; for `lab-destroyed` the pane also
stays open.

**Smallest fix.** Do the pane work before `_registry.remove` (both calls are idempotent), so a
retried step repaints the line.

**Real**, narrow window.

### L4 — A destroyed Lab with no registry entry leaves its pane

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:72-76`

```
            if entry is None:
```

A `session` stop step whose entry is already gone is set DONE and dropped. For `lab-destroyed` this
is the only place that closes the pane, so the pane of a destroyed Lab stays (dead or live) in the
Labs tab. The step does not carry the pane id, so nothing else can close it.

**Smallest fix.** Record the pane id (or the agent option tag, see H2) in the session stop step and
close it from the step when the entry is gone.

**Real** when the entry was lost (a registry write that failed, a destroy racing a crash end).

### L5 — A first sighting across midnight drops the money, or counts it all today

`runtime/celestia/modules/metering/usecases/sum_meters_usecase.py:180-181`

```
            written = reading.written_at.astimezone().date().isoformat()
            baseline = reading.cost_usd if written < today else 0.0
```

- A reading written at 23:59 and first seen by a pass at 00:00 adds $0, and no earlier pass counted
  the spend (the runner was down across midnight): that money never enters any day total.
- A reading written at exactly `00:00:00` of today starts at 0, so the whole cumulative cost of a
  session that also ran yesterday counts as today, which can trip the spend guard.

**Smallest fix.** None in code: RD-3 states this rule. If the loss is not accepted, decide the
baseline from the session's first `session.started` time and the day boundary, which needs a spec
change, not a patch.

**Real, spec-consistent.** Report only; do not change without `bmad-correct-course`.

### L6 — The status line reads every live and archived `sessions.jsonl` on each refresh

`runtime/celestia/modules/metering/usecases/write_meter_reading_usecase.py:84-86`

```
        return {start.session_id: start for start in newest_starts(session_starts(self._records))}
```

`session_starts` calls `log_paths` for both globs and `records(path)` for each; `records` reads the
live file plus every archived copy (`jsonl_record_repository.py:179-187`). The status line runs every
30 s per Agent, so work grows with the whole Factory history, not with today's sessions.

**Failing scenario.** After months of Labs, each refresh parses tens of MB. When it passes the
status-line timeout, the User's line is blank or stale.

**Smallest fix.** Read only the newest record per log (`records.tail(path, 1)`) or cache the start map
by file mtime; the status line needs one start per session id, not the history.

**Real**, grows monotonically.

### L7 — The first status line can run before `session.started` is written

`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:154` and `:170-176`

```
        pane = self._launch_window(tab_of(command.role), display_name, command.cwd, argv)
```

`_record_start` runs after the pane is alive and after the registry save. `claude` in that pane can
run its first status line before the record exists, so `_line` shows `— · <model> — · 0 sub`.

**Smallest fix.** Write the start record before opening the pane (or accept the one refresh).

**Real**, self-healing in 30 s, and the start record is then written for a pane that may fail
`CF999`, so the smaller fix is to accept it.

---

## Checked from the hunt list, no gap

| Case | Result |
| --- | --- |
| A pane killed before the option is set | `print_pane_end` sets `remain-on-exit` before the respawn and returns False for a gone pane; `_kill_placeholders` warns per pane. |
| Two placeholders | `placeholders()` lists all and the loop kills each; a second `open_view` race heals at the first kill. |
| Two sessions with the same Role | `by_role` sums both (`sum_meters_usecase.py:158`) and `role_title` maps one Role to one title. |
| A meter file with a zero cost | `_baseline` gives `(0.0, 0.0)`; `spend_usd()` is 0 and the state is stable. |
| A transcript without subagent events | `running_subagents` returns 0; `_running_subagents` catches `FactoryError`/`OSError`. |
| A subagent that starts twice | A repeated `tool_use` id collapses in the set; two distinct ids count 2. |
| A session id reused | `newest_starts` picks the newest record in both readers; the meter file stays one counter. |
| A destroyed Lab with a live Agent (entry present) | Notice → SIGTERM → SIGKILL → `session.ended` → `kill-pane`; only the missing-entry path is L4. |
