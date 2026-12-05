# Round 3 review — Blind Hunter — Story 9.7

Object: `git diff 88fb021a..94d15da7` on `feat/9-7-labs-tab-budget-truth`; context
`git diff 8cfd5fe4..94d15da7`. Lens: context-free findings only. Round-2 rows are re-opened only when
the fix is wrong. No file was edited.

Focused run: `pytest -q` on the four changed code test files → **131 passed in 17.17s**.

Counts: **1 high, 5 medium, 3 low**.

---

## High

### H1 — The destroy kills a recorded pane id with no owner check, so a recycled id closes another Agent's pane

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:153`

```python
                self._tmux.kill_window(entry.window_id)
```

`_close_lab_panes` has just filtered panes by session option or pid. This line then kills the
recorded id unconditionally. The recorded id can be stale: tmux pane ids restart at `%0` when the
server exits, and a tmux restart leaves the registry entry in place when a `lab-destroy` step exists
because `RefreshSessionStatusUseCase` skips that entry (`refresh_session_status_usecase.py:123-127`).
The stale `%N` can then name a live pane of another Agent after the restart; the destroy closes it.
`print_pane_end` and `print_pane_end`'s stale-id test exist to stop exactly this, and this line
bypasses them. The test cannot see it: `test_should_close_the_panes_when_the_lab_is_destroyed` sets
`window_id="@9"`, an id that appears in no pane list (`test_advance_stop_usecase.py:262,299`), so the
kill is a fake no-op rather than a duplicate of `%9`.

Smallest fix: delete the line. `_close_lab_panes` already covers the tagged pane. For the case the
line was added for (an unreadable session log), let the pid arm of the sweep apply to a tagged pane
too: `if tagged not in session_ids and pane_pid not in pids: continue`. That keeps the entry's pane
findable by the registry pid without trusting a bare pane id.

---

## Medium

### M1 — The old pane is killed before the registry and start record commit, so a failed commit leaves no pane

`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:155`

```python
        self._kill_panes(old_panes - {pane.window_id}, session_id)
```

The kill now follows a live new pane, which fixes r2 M8 for a refused launch. It still precedes the
registry save and `_record_start` (`:158-171`). If either raises, the `except BaseException` block
(`:172-175`) kills the new pane:

```python
        except BaseException:
            # An unregistered live `claude` would hold its display name and refuse every later start.
            self._tmux.kill_window(pane.window_id)
            raise
```

A crash resume then loses both the kept crash pane with its end line and the new pane. The Agent has
no pane and the registry may still point at the old, now-gone one. Smallest fix: move `_kill_panes`
after the `try/except` success, before `return display_name`.

### M2 — The `turn_ended` gate keeps a dead subagent after a killed mid-turn resume, and the spec still says it clears

`runtime/celestia/shared/domain/rules/running_subagents.py:28`

```python
        if entry.get("type") == "user" and turn_ended and _is_prompt(entry, content):
            started.clear()
```

The transcript left by a session killed mid-subagent is `[tool_use(stop_reason=tool_use), user prompt]`
(the wake prompt on resume). `turn_ended` is False, so the prompt does not clear and the status line
shows `1 sub` for a subagent that no longer runs until the resumed turn ends. The rule docstring
(`:13`) and the spec still claim the opposite: `spec-9-7-…:132` says "a start from an earlier turn, or
a killed mid-subagent run, is not running", and the test that is supposed to prove it now inserts
`_end_turn()` first (`test_running_subagents.py:69-78`), so it no longer models the killed-resume
shape. The new test instead pins the opposite behaviour for that exact pair (`:84-92`).

Smallest fix: the two shapes are identical as text; choose one rule and make the artifacts agree. If
"resumed at zero" stays (AC 6 truth), a resume must carry a marker the rule can see (verify on
2.1.308 whether the wake entry is `isMeta` or a system entry) and the test must model it. Otherwise
delete the `turn_ended` gate, keep the injected-prefix filter from r2 M5, and correct `:132` and the
rule docstring.

### M3 — The pid fallback trusts a dead session's pid after a tmux restart, so a reused pid writes over a stranger's live pane

`runtime/celestia/shared/api/impl/tmux_cli_api.py:198`

```python
        if tagged != session_id and (tagged or pid is None or int(fields[1]) != pid):
```

The stale-pane guard exists because a pane id can name a new pane after a restart. The new fallback
reopens that hole through a different id: `entry.pid` belongs to a `claude` that has ended, so macOS
can reuse the pid. A pane whose id was recycled to a live untagged pane (for example a placeholder or
a pre-deploy pane) whose pid now equals `entry.pid` is accepted, then `respawn-pane -k` replaces the
live process and prints the end line into it. `_session_panes`
(`launch_session_handler.py:219`) and `_close_lab_panes` (`advance_stop_usecase.py:175`) repeat the
same identity assumption.

Smallest fix: store a restart-stable pane identity with the session (`#{pane_created}` at launch) and
require it together with the pid, or require `#{pane_dead}` for the pid fallback in `print_pane_end`
and keep the tag-only rule for replacement. A bare pid is not proof.

### M4 — The design rows this Story added were not amended for the fix's new format, order and close rule

`designs/04-egress-api/tmux.md:11`

```
| Find a session's pane | ... -F '#{pane_id} #{@celestia-session}' | ... | the pane whose option equals the session id; ...
```

The code now reads `SESSION_FORMAT = '#{pane_id} #{?@celestia-session,#{@celestia-session},-} #{pane_pid}'`
and accepts an untagged pane by pid (`tmux_cli_api.py:25,184-201`); the design row, and C27.2 in
`sprint-change-proposal-2026-12-04-epic-9-contracts.md:1447`, still name a two-field format and no pid
rule. The Open row (`tmux.md:8`) still says `select-layout` then `set-option -p`, while `new_window`
now writes the option before both the placeholder drop and the layout (`tmux_cli_api.py:116-123`). The
Close row (`tmux.md:19`) says "every pane whose `@celestia-session` names a Lab Agent", but the code
also closes by pid and by the unconditional `entry.window_id` of H1. `designs/README.md` wins over
code, so this is a live divergence, not a note. Smallest fix: amend `tmux.md:8,11,19` and C27.1/C27.2
to the implemented argv, order and pid rule (approval per policy), or revert the format/order to the
documented contract.

### M5 — The 27-clause approval record still presents C27 as User-approved, and C27 authorised a design edit

`sprint-change-proposal-2026-12-04-epic-9-contracts.md:5`

```
Status: **approved by the User on 2026-12-04** ...
```

and `:127` `**Direct adjustment.** Twenty-seven clauses`, `:1473` `already applied ... under the
User's recorded answer of 2026-12-04`. The new C27 note says C27 was settled by the leader on
2026-12-05 and is not one of the 2026-12-04 answers. The document therefore still claims a User
approval for the clause that edits `tmux.md`, while the note says it has none. Project policy forbids
design edits during build without the User's approval; a leader note is not that approval. Smallest
fix: set the status and counts to 26 approved plus C27 **proposed**, or record C27's actual User
approval (date and words) and make line 1473 say which clauses it covers.

---

## Low

### L1 — The Story spec now carries two contradictory fix logs and a dead test name

`spec-9-7-the-labs-tab-and-the-budget-tell-the-truth.md:134`

```
| Model precedence | The launch Profile's model wins over a differing input (AD-1) | `test_write_meter_reading_usecase.py` — `test_should_print_the_launch_models_name_when_the_input_names_another` |
```

The r2 table at `:151` says the input's model wins and cites the renamed
`test_should_print_the_input_model_when_the_record_names_another`; the old test name no longer exists.
The r1 "Pane identity" row (`:127`) still says a launch kills the panes "before spawning", which the
r2 fix changed. The `## Fix round 1` / `## Fix round 2` tables are progress logs, which AGENTS §3
forbids in artifacts. Smallest fix: delete both tables, fold the current rules and their tests into
the design/`## Verification` sections, and remove the dead test name.

### L2 — The UAT spend wait can return before `budget.json` holds the old reading

`tests/uat/testcases/TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md:196-199`

```bash
"$HARNESS/wait_until.sh" 120 5 -- jq -e --arg id "$OLD" '.sessions[$id]' \
  "$FACTORY_HOME/registry/meter.json" >/dev/null
cp "$FACTORY_HOME/registry/meter.json" "$RUN_DIR/evidence/tc-9701-s4-meter.json"
cp "$FACTORY_HOME/gate/state/.factory/budget.json" "$RUN_DIR/evidence/tc-9701-s4-budget-after.json"
```

`SumMetersUseCase.execute` saves the baseline state first and writes `budget.json` later
(`sum_meters_usecase.py:86,102`). The wait fires between the two, so the `after` copy can predate the
pass; then `by_role["operations-director"]` is absent and the case fails on correct code, or the
delta is measured on the old file. Smallest fix: wait on the budget evidence itself, e.g.
`jq -e --arg id "$OLD" '.by_role["operations-director"] == 0'` (the new key is what makes the write
differ), then copy both files.

### L3 — The relaunch test still claims three paths and drives one

`runtime/celestia/modules/sessions/commands/handlers/test_launch_session_handler.py:336`

```python
@pytest.mark.parametrize("label", ["relaunch", "crash-resume", "runtime-restart"])
```

The body never reads `label`; all three cases run `_command(home)` then `_command(home, SESSION)`. The
crash-resume path is now covered in `test_runner_app.py`, but the runtime-restart path
(`RestartOnSignalUseCase`) and a fresh relaunch with a new id are still not driven, and the spec's
r1 row cites all three labels as evidence. Smallest fix: drop the labels and name the test for the
kept-id relaunch, or add the two missing cases with their expected pane counts.

---

## Round-2 rows checked and not re-reported

- Option-before-placeholder write and the refused-option kill hold: the pane is killed before the
  placeholder is dropped, and the CF999 test pins `kill-pane -t %7`.
- Crash-resume replacement now falsifies: `ToolsAnswer.session=True`, `panes=1`, and
  `session_of == {"%2": DEAD_SESSION}` would fail if the replace kill were removed.
- Failed pane list refuses the launch; the old pane survives `CF999`; record time and destroy step
  reason are pinned; the model precedence now matches `status-line.md:11-13`.
- UAT scenario 3's record-before-sweep race is addressed by waiting on the pane list.

Still open, not repeated here: r2 M3 (a failed destroy sweep still reaches DONE), r2 M4/L2 (full
transcript read when the count is legitimately 0), r2 L3 (Lab suffixes hard-coded in
`_lab_session_ids`).

## Accepted

- The new three-field `SESSION_FORMAT` parses correctly for UUID session ids; `-` cannot be a session id.
- `recorded_end_reason` correctly maps a missing or unknown reason to `stop` and cannot return `None`.
- The option write on a `split-window` failure kills only the new pane; the placeholder stays for the
  next attempt.
- The `display_name`/Role precedence is unchanged by the model fix.
