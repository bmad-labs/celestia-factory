# Review — Edge Cases Hunter, round 2, Story 9.7

- Lens: `edge-case-hunter` (`bmad-code-review/review-prompts/edge-case-hunter.md`). No other lens.
- Object: `git diff be5a25f4..88fb021a`; context: `git diff 8cfd5fe4..88fb021a`.
- Method: path tracing from the changed lines. Round-1 rows are not repeated; a r1 row is named only
  when its fix is incomplete.
- Evidence: focused suite of the ten touched test files, `260 passed in 6.56s`.
- No code was edited.

Counts: **1 high, 5 medium, 3 low**.

---

## High

### H1 — The pane option is the only identity, so a pane from the previous runtime is never found

`runtime/celestia/shared/api/impl/tmux_cli_api.py:184-186`

```
        owner = self._tmux("display", "-p", "-t", pane_id, f"#{{{SESSION_OPTION}}}")
        if owner.returncode != 0 or owner.stdout.strip() != session_id:
            return False
```

`@celestia-session` is new in this diff. Every pane that an earlier runtime opened — and every pane
that earlier runtime respawned for an end line — has an empty option. Three call sites then treat the
pane as gone: `print_pane_end` returns False (debug log only), `_kill_session_panes`
(`launch_session_handler.py:200-211`) skips it, `_close_lab_panes` (`advance_stop_usecase.py:167-173`)
skips it.

**Failing scenario.** A Factory upgraded from the previous release keeps its tmux session across a
`runtime-update` restart (`_finish_when_done` skips `end_session()` for `RESTART`). Each Agent's kept
pane has no option. `celestia stop` after that upgrade prints no end line (AC 2 fails, silently: the
pane keeps "Pane is dead"); every relaunch splits beside the untagged pane, so the tab gains one dead
pane per Agent per upgrade and AC 1 fails permanently (AC 3 leaves a destroyed Lab's old panes too).
The tests cannot see it: the fakes tag a pane only through `set-option`, so no fixture holds an
untagged pane.

**Smallest fix.** Fall back to the pid the registry already has: pass `entry.pid`/`pane_pid` and accept
a pane whose option is empty when `#{pane_pid}` equals it, in `print_pane_end`, `_kill_session_panes`
and `_close_lab_panes`; or close every pane of a `window-closed` entry by its recorded pane id when the
option is empty.

**Real.** One upgrade is the normal path, and no migration of existing panes exists.

---

## Medium

### M1 — A failed pane list at relaunch leaves two panes carrying the same option

`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:200-204`

```
        except (FactoryError, OSError) as error:
            logger.warning("the session panes did not list: %r", error)
            return
```

The launch continues after a failed `list-panes`, so the kept pane stays and the new pane is tagged
with the same session id. `panes_with_sessions` raises on any non-"no session" answer (a tmux timeout,
a hung server); `TMUX_COMMAND_TIMEOUT` is seconds, not minutes.

**Failing scenario.** A relaunch whose pane list times out once: the Agent owns the old pane (showing
`session ended crash at …`) and the live pane. AC 1 fails until the *next* relaunch, and a
`lab-destroy` closes both later. This is not caught because the fake never raises from the list.

**Smallest fix.** Treat the list failure as a refusal of this launch (`raise`), or retry it once; the
same guard is already the pattern in `_window_alive`, which kills the pane and raises.

**Real**, on a routine tmux hiccup; low probability per launch, permanent until the next relaunch.

### M2 — A destroyed Lab with no registry entry aborts the whole tick on a records read

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:76-77`

```
                if step.end_reason == "lab-destroyed":
                    self._close_lab_panes(step.agent_id)
```

`_close_lab_panes` catches the pane-list error but not `_lab_session_ids`, whose
`self._records.records(...)` can raise `FactoryError`/`OSError`. This call sits **outside** the
`try` at :80, so the error escapes `AdvanceStopUseCase.execute`.

**Failing scenario.** A destroyed Lab whose `sessions.jsonl`/archive cannot be read (permissions, a
directory in place of a file, a `Record.from_dict` `KeyError` on a corrupt envelope): every tick
raises before `_finish_when_done`, the step never reaches `DONE`, and `control.status` reports the
Factory stopping for as long as the file is broken. The `_end_pane` path is safe (it is inside the
try), so only the missing-entry path stalls.

**Smallest fix.** Move both lines inside the `try`, or wrap the `records` reads in
`_lab_session_ids` with the same `(FactoryError, OSError)` guard and log.

**Real**, under a routine filesystem failure; the branch is new in this diff.

### M3 — A relaunch kills the old pane before the new one is proven

`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:152-155`

```
        self._kill_session_panes(session_id)
        if lab_of(command.agent_id) is not None:
            self._kill_placeholders()
        pane = self._launch_window(tab_of(command.role), display_name, command.cwd, argv, session_id)
```

`_launch_window` can raise `CF999` after two `claude` processes that end at once (:234-248). The old
pane — the kept end line or the crash scrollback — is already gone.

**Failing scenario.** A crash resume whose `claude` now fails at once (revoked login, a bad settings
pin): the tab loses the crash pane with its last words and gains no pane, so the Agent disappears from
the view that the Story exists to keep truthful. r1 L1 covers the placeholder for the first launch; the
kept Agent pane is the same defect on the relaunch path and is not covered by any test.

**Smallest fix.** Kill the session's panes after `_launch_window` returns the live pane (two panes for
one launch call is harmless), or restore the old pane in the `CF999` path.

**Real**, conditional on a launch that cannot start.

### M4 — r1 M1's fix guards the end line, not the verdict that reads the stale pane id

`runtime/celestia/shared/domain/rules/session_health.py:47` with `refresh_session_status_usecase.py:152`

```
    return "crash" if window.pane_dead else None
```
```
                    if self._resume(entry, now):
```

r1 M1 asked to stop trusting a pane id recorded before a tmux server restart. The option check stops
the respawn and the kill, but `verdict_for` still matches `entry.window_id` against the new server's
panes, and `_resume` is unguarded.

**Failing scenario.** The User restarts the tmux server; pane ids restart at `%0`. A registry entry
whose recorded id is later reused by another Agent's live pane reads `keep` while that pane lives,
then `crash` when it dies: `_end` writes `session.ended crash` for a session that ended
`window-closed` hours earlier, and `_resume` starts a `claude --resume` of it beside the other Agent.
`print_pane_end` answers False, so the line is not written and nothing shows the lie.

**Smallest fix.** Compare the pane's option (or `pane_pid`) in `verdict_for`/`_end` before an end is
recorded, or clear registry entries whose window is missing before the verdict loop.

**Real** after a server restart, for a non-Dev entry; a Dev entry is skipped by `continue` and leaves
the registry entry behind instead.

### M5 — A user prompt typed while a subagent runs clears its count

`runtime/celestia/shared/domain/rules/running_subagents.py:25-26`

```
        if entry.get("type") == "user" and _is_prompt(content):
            started.clear()
```

The clear assumes a user text entry arrives only between turns. A queued or steering message that
Claude Code writes to the transcript mid-turn clears every open start while the subagent still runs.

**Failing scenario.** The User types "carry on" while a Review Lead runs a 3-minute subagent: the status
line prints `0 sub` for the rest of the run — the exact number AC 6 exists to show — and the stopped
turn's real starts are gone from the count.

**Smallest fix.** Clear on the user prompt only when the last assistant entry had `stop_reason` other
than `tool_use` (or when no subagent start is open at that point); keep the `stop_reason` clear as the
turn-end signal.

**Real conditional on 2.1.308 writing queued input mid-turn** — the same Q2 the Story defers. Worth
the guard because the current rule is unconditional.

---

## Low

### L1 — A missing or null `end_reason` prints a factually false line

`runtime/celestia/modules/sessions/usecases/refresh_session_status_usecase.py:218`
(`advance_stop_usecase.py:145` is the same shape)

```
        reason = str(record.fields.get("end_reason", "crash"))
```

`.get` with a default does not cover a present `null`: JSON `"end_reason": null` yields
`str(None) == "None"`, and a record with no field yields `crash` (refresh) or `stop` (advance stop).
`pane_end_line` is typed `EndReason` but receives any string unchecked.

**Failing scenario.** A `sessions.jsonl` line written by a future writer, a hand edit, or a partial
migration prints `session ended None at …` or `session ended crash` for a story end. AC 2 says the line
names the reason.

**Smallest fix.** `reason = record.fields.get("end_reason") or "stop"` and reject a value outside
`END_REASONS` before `pane_end_line`.

**Theoretical today**: all three writers set the field.

### L2 — A long transcript is re-read whole on every status-line refresh when no subagent runs

`runtime/celestia/shared/api/impl/claude_transcript_api.py:42-44`

```
        if count or size <= TAIL_BYTES:
            return count
        return running_subagents(transcript.read_text(encoding="utf-8", errors="replace").splitlines())
```

The fallback cannot tell "no start" from "start outside the tail", so a 1 MB session with no subagent
at all is read and parsed in full every 30 s, per Agent, for the session's whole life — after the tail
read has already read 512 KB.

**Failing scenario.** Two long-lived Agents with 5-10 MB transcripts: 4-6 full parses a minute, on the
process that must answer in one status-line paint. No test covers a large transcript whose count is
legitimately zero.

**Smallest fix.** Take the full read only when the tail was truncated and its first entry is a
`tool_result`/continuation (i.e. the window starts mid-turn), or memoise by `(size, mtime)`.

**Real**, cost only; the count itself is right.

### L3 — The shared Role title map lost its type and is indexed directly

`runtime/celestia/shared/domain/rules/role_title.py:5` with `github_writes.py:57`

```
ROLE_TITLES = {
```
```
    return f"**[{display_name} · {ROLE_TITLES[role]}]**"
```

The move from `github_writes` dropped `dict[Role, str]`; `agent_header` indexes with `[]`, so a Role
the map lacks is a `KeyError` in a GitHub body instead of a blank title (`role_title` answers None).

**Failing scenario.** A Role added to the enum and to `role_title`'s callers but not to this map:
`test_should_name_every_role_with_its_glossary_title_when_the_title_is_read` fails today, so this is a
future edit only. A role read from a record as a plain string would index by value and can miss.

**Smallest fix.** Restore `ROLE_TITLES: dict[Role, str]` and use `role_title(role) or ""` in
`agent_header`.

**Theoretical**; the enum test guards the current set.

---

## Hunt list, each item

| Item | Result |
| --- | --- |
| Two panes with the same option | M1 (failed list at relaunch) and H1 (untagged pane) |
| A pane option lost on a tmux server restart | Panes die with the server, so no orphan pane; M4 is the residue (the verdict still trusts a recycled id) |
| A destroy while a relaunch spawns | No gap proven: the runner is one worker thread (`runner_app.py:431`, `rpc_server.py:46`), so a launch and `_close_lab_panes` cannot interleave; `_lab_session_ids` re-reads live records. The launch path has no Lab-closed check (defence in depth only) |
| A story-end record with an unknown reason | L1 |
| A kept pane whose session id is reused | No gap: a resume reuses the id and `_kill_session_panes` replaces the pane before it opens; `print_pane_end` still needs the match. The recycled-*pane*-id case is M4 |
| A 1 MB transcript | L2 (cost); the count is correct and now tested |
| A subagent start without an id | No gap: `isinstance(identifier, str)` skips it (`running_subagents.py:40`); M5 is the turn-boundary rule |
| A meter file for a destroyed Lab | No gap: the Role comes from the Lab's own `sessions.jsonl` (`sum_meters_usecase.py:209-215`); the read cost is r1 M8 |
| A Role title map with an unknown Role | L3 |

## Round-1 rows still open (not re-reported)

Edge-case r1 L1 (placeholder killed before the launch proves a pane), L2 (untagged placeholder), L3
(pane work after `_registry.remove`), L6 (status line reads every log), L7 (first line before
`session.started`); blind r1 M5 (`sleep 86400` keeps the line for one day; the design row still says
"No tmux call"), M9 (model precedence), M10-M12; verification r1 F3 (`TC-9.7-01` still `NOT RUN`).
