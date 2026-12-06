# Review — Edge Cases Hunter, round 2, Story 9.9

| Item | Value |
| --- | --- |
| Lens | Edge Cases Hunter (`bmad-code-review`, `review-prompts/edge-case-hunter.md`) |
| Session | `review-edge-cases-hunter-r2-s9-9` |
| Model | deepseek-v4.1-flash, effort high |
| Object | `git diff 87459f9c..a095c5ed` on `feat/9-9-small-failures-speak-once` |
| Context | `git diff af9112dc..a095c5ed` |
| Date | 2026-12-05 |
| Mode | read only; no edit, no commit |

Counts: **11 findings — 0 high, 3 medium, 8 low.**

Method: walked every changed branch and every named scenario, plus every callee the diff reaches
(`prompt_line_text`, `_visible_lines`, `_visible_text`, `OSC`, `CONTROL`, `SetHoldUseCase._clear_draft`,
`GetStatusUseCase._ended_steps/_ended_views/_display_names`, `Shutdown._end_reason`,
`AdvanceStopUseCase._advance/_end/_finish_when_done`, `SyncBoardHandler._ask_for_the_board`,
`JsonHealthProblemRepository.add`, `TmuxCliApi.prompt_text/pane_in_mode`, `StopFactoryUseCase.execute`).
Two findings were reproduced by running the code (F1, F5) and one against a real pane capture (F1).
`pytest` on `test_prompt_draft.py`, `modules/control/` and `test_board.py`: `275 passed in 11.11s`. The
full suite was not re-run.

Round-1 rows checked: F1, F4, F5, F7, F8, F9, F10, F12, F13 are fixed; F2, F6, F11 still stand (listed
at the end, not re-argued). Two round-1 fixes are wrong: F4 (finding F1 here) and F7 (finding F6 here).

---

## Medium

### F1 — The record holds the pane's bottom rule, status line and footer, not the draft

`runtime/celestia/shared/domain/rules/prompt_draft.py:41`

```python
    lines = _visible_lines(captured[start + len(PROMPT_MARKER) :])
```

**Failing scenario.** `prompt_text` captures the whole visible pane plus 3 history lines
(`tmux_cli_api.py:298`, `capture-pane -p -e -t <pane> -S -3`). Claude Code draws text **below** the
prompt line. A real capture from this repo's UAT evidence
(`tests/uat/run/2026-11-03-01/evidence/tc-11205-po-pane.txt:79-83`):

```text
─────────────── Nahida ─
❯ 
────────────────────────────
  Nahida · $0.26 · ctx 14 · 5h —
  ⏵⏵ accept edits on (shift+tab to cycle) · gh auth login for PR status
```

Measured against the round-2 code:

```text
prompt_line_text(<that pane with "❯ delete the old branches\n  and push --force">) ->
'delete the old branches\nand push --force\n────...\nNahida · $0.26 · ctx 14 · 5h —\n⏵⏵ accept edits on ...'

prompt_line_text(<that pane with an EMPTY prompt>) ->
'\n────...\nNahida · $0.26 · ctx 14 · 5h —\n⏵⏵ accept edits on ...'
```

So every `hold <agent> --clear-draft` records the input box rule, the cost/context meter and the footer
as "the cleared draft"; on an empty prompt it records that chrome instead of `(empty prompt line)`, so
`EMPTY_DRAFT` (`set_hold_usecase.py:130`) is unreachable in production. This is round-1 F4's smallest
fix taken literally; that fix did not account for the pane below the prompt. AC4 says the record holds
*t*he cleared text; the design says the field is "the cleared prompt line" (`P_HOLD_DRAFT_CLEARED`, line
23). `test_should_keep_every_line_when_the_draft_wraps` passes because `FakeTmux` has no footer.

**Smallest fix.** Stop at the input box's closing rule: take lines after the marker until the first
line whose visible text is only `─` (`re.fullmatch(r"─+", line)`), then drop trailing blanks. Any
`-e` capture from 2.1.308 shows that rule before the status line. Add a test whose fixture carries the
real bottom three lines.

**Real. Deterministic on every clear.**

### F2 — A draft taller than the pane loses its head in the record, and Escape/C-u still clear all of it

`runtime/celestia/shared/domain/rules/prompt_draft.py:41` and
`runtime/celestia/modules/control/usecases/set_hold_usecase.py:126-130`

```python
    lines = _visible_lines(captured[start + len(PROMPT_MARKER) :])
```

```python
            {
                "agent_id": agent_id,
                "session_id": entry.session_id,
                "text": text[:DRAFT_TEXT_LIMIT] or EMPTY_DRAFT,
            },
```

**Failing scenario.** A 300-line paste. `capture-pane -S -3` returns the visible pane (± 50 rows) plus 3
history lines, never the whole draft. The first lines — where a destructive command starts, and the
only part the User cannot reconstruct from a scrolled transcript — are outside the capture. `Escape` and
`C-u` clear the entire draft, so the record holds a tail and the head is gone. The design's 4000-char cut
implies long drafts are expected; the capture caps the text far below 4000 and does it silently. When the
prompt marker itself is off screen, the code refuses `CF302` (safe); when it is on screen, the head is
lost without a word. Round-1 F4 named this exact input ("a draft of 300 lines") and the fix does not
cover it.

**Smallest fix.** Record how many lines the capture returned and refuse `CF302` when the prompt marker's
line is the first line of a capture that reaches the pane's top with no rule above it — i.e. when the box
top is not shown, the draft cannot be recorded whole. Or take the text from the pane's scrollback
(`-S -300`) with the same closing-rule stop from F1; the 4000 cut then does its declared job.

**Real; bounded by the pane height.**

### F3 — A second `stop` with no live session erases the ended Agents the first stop recorded

`runtime/celestia/modules/control/usecases/stop_factory_usecase.py:56`

```python
                sessions=steps,
```

**Failing scenario.** Five Agents; three end, one hangs; the wait hits its limit. Round-1 F6 stands, so
none of the three is printed, and `_limit_message` tells the User to run `celestia stop` again. The
runner now lists one session, so the retry saves a shutdown with `sessions=(that one,)`. The three
finished steps leave the record and `_ended_steps` returns only the last Agent. The evidence of who was
terminated is gone exactly on the retry the CLI recommends. `_joined_step` merges only the live ids, so
no step survives. `control.status --json`'s `ended` is the only durable surface for AC3 and it shrinks.

**Smallest fix.** When `steps` is empty, keep the previous record's finished steps instead of writing an
empty list: `sessions=steps or (record.sessions if record is not None and not record.stopping else ())`,
or have `StopFactoryUseCase` return without saving when it is already stopped and a finished stop record
exists. Add a test: a finished stop, then a second `stop` with an empty registry, keeps `ended`.

**Real. Plausible on the timeout retry.**

---

## Low

### F4 — The copy-mode check runs before the capture, so a pane that scrolls during the capture is not refused

`runtime/celestia/modules/control/usecases/set_hold_usecase.py:112` and `:117`

```python
        if self._tmux.pane_in_mode(entry.window_id):
...
        text = prompt_line_text(self._tmux.prompt_text(entry.window_id))
```

**Failing scenario.** The guard and the capture are two tmux calls (~10-20 ms apart). If the User enters
copy mode between them, the capture is the scrolled viewport. That viewport can hold an earlier turn's
`❯` line, so `prompt_line_text` records that old text (plus the scrollback below it) as the draft, and
the following `Escape` exits copy mode then `C-u` clears the live line. The record names text that was
not the draft, and the live draft is cleared unrecorded — the hazard F1 of round 1 closed only for the
pane that is already scrolled. The mode that matters is the mode at capture time.

**Smallest fix.** Read the mode after the capture (or both before and after the capture) and refuse
`CF302` when either answer is true:

```python
text = ...capture...
if self._tmux.pane_in_mode(entry.window_id): raise FactoryError(STATE_MOVE_INVALID, "...scrolled...")
```

**Real but a narrow window.**

### F5 — A same-second repeat with different text reports the draft cleared and sends no key

`runtime/celestia/modules/control/usecases/set_hold_usecase.py:134-141`

```python
        try:
            saved = self._records.append(inbox_log(agent_id), record)
        except FactoryError as error:
            if error.error_code is not ErrorCode.REQUEST_ID_REUSED:
                raise
            return
```

**Failing scenario.** The request id has one-second resolution (`:126`). Clear at `09:00:00.1`, clear
again at `09:00:00.8` after typing a different draft. The second append raises `CF104`, the catch
returns, no key is pressed, and `execute` still sets `cleared = True` and answers "`<name>`'s draft was
cleared" (`:183`). The User reads a success for a clear that did not happen, and the new text stays in
the prompt. The docstring calls this "the same outcome"; the outcome of the *command* is not the same.
(A clear one second later is fine: the seconds differ, so both write and both send keys.)

**Smallest fix.** Return whether a key was sent from `_clear_draft`, and when `saved.id != record.id` or
`CF104` short-circuits, answer with a summary that says the draft was already asked for in this second —
or refuse `CF302` instead of the silent success.

**Real, one-second window.**

### F6 — `board_is_missing`'s 404 branch needs the word "project" after the status, which the adapter puts before it

`runtime/celestia/shared/domain/rules/board.py:27`

```python
    r"could not resolve to a projectv2|http 404[^\n]*\bproject\b",
```

**Failing scenario.** Every board call fails through `_answer_failure`, which builds
`f"gh {arguments[0]}: {error}"` (`github_gh_api.py:673`) with `arguments[0] == "project"`. The real
message is `gh project: HTTP 404: Not Found (...)` — "project" is **before** `HTTP 404`, so the second
alternative cannot match any message this adapter produces. A board read that GitHub answers with a bare
404 therefore writes no onboarding item — the gap round-1 F9 asked to close. The new test's string
`"gh project: HTTP 404: Not Found for project 3"` is hand-made; `gh` does not append "for project 3".
The first alternative is the only one that fires in production.

**Smallest fix.** Match the operation the call made, not the word: `gh project: HTTP 404` matches; a
write 404 also carries it, so pass the failed call so only `board_read`'s 404 counts (round-1 F7's
smaller fix). At minimum, use the adapter's exact message in the table test.

**Real; the branch is dead and a true 404 stays silent.**

### F7 — Non-SGR terminal sequences leave their parameter text in the record

`runtime/celestia/shared/domain/rules/prompt_draft.py:67`

```python
    return CONTROL.sub("", "".join(kept)).strip()
```

**Failing scenario.** `SGR` matches only `ESC [ … m`, `OSC` matches only a terminator. A pasted line with
any other CSI, or an OSC cut before its terminator, keeps the printable parameter bytes after `CONTROL`
removes the `ESC`:

```text
prompt_line_text('❯ echo \x1b[2Kdone')  -> 'echo [2Kdone'
prompt_line_text('❯ \x1b]8;;http://x')   -> ']8;;http://x'
```

No terminal effect survives, so F10 of round 1 is fixed; the record shows junk the User never typed, and
the docstring's "other terminal controls are removed" is untrue.

**Smallest fix.** Strip every CSI, not only SGR: `re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")`, and drop an
unterminated OSC to the end of its line (`\x1b\][^\x07\x1b]*$`). Add both cases to the table test.

**Real; cosmetic.**

### F8 — An unknown `end_reason` is printed as "stop"

`runtime/celestia/shared/domain/entities/shutdown.py:192-193`, read at
`runtime/celestia/modules/control/usecases/get_status_usecase.py:145`

```python
def _end_reason(value: Any) -> EndReason:
    return cast(EndReason, value) if value in END_REASONS else "stop"
```

**Failing scenario.** A stop record written by a newer runtime (or edited), with
`"end_reason": "budget-exhausted"`, reads as `stop`. `celestia stop` then prints
`<name> was ended (stop) at …` per `runner_commands.py:369`, and the User believes the User's own stop
ended it. The coercion is pre-existing; this diff is the first thing that shows the reason to the User,
so the false sentence becomes visible here. Any reason missing from `END_REASONS` is relabelled, not
rejected.

**Smallest fix.** Keep the raw non-empty string (`cast(EndReason, value)` when `isinstance(value, str) and
value`), so the line quotes the record; fall back to `stop` only when the field is absent.

**Real; low likelihood until a reason is added.**

### F9 — A held Agent that a stop ended is listed twice in `control.status`

`runtime/celestia/modules/control/usecases/get_status_usecase.py:155-161` against `:185`

```python
        for step in ended
        if step.agent_id not in live
```

```python
        AgentStatusView(agent_id, agent_id, "down", True, AgentState.HELD)
        for agent_id in sorted(holds - known)
```

**Failing scenario.** `celestia hold po`, then `celestia stop`. `StopFactoryUseCase` never clears
`control.json`, and the `_agent_views` docstring states a stopped Factory keeps the hold. Reproduced:

```text
agents: [{'agent_id':'po','display_name':'po','status':'down','hold':True,'state':'held'},
         {'agent_id':'po','display_name':'Nahida','status':'down','hold':False,'state':'down'}]
summary: Stopped. No Agent runs.
```

`control.status --json` (and any client) now shows one Agent twice, under two different names, and the
id-keyed `names` map in `_ended_lines` silently lets the later row win. The counts in a running or
restarting state double the same Agent. The diff added the second row.

**Smallest fix.** Skip an ended id the hold rows already name: add `and step.agent_id not in holds` to
`_ended_views`, or drop the `holds - known` row for an id in `ended`.

**Real; reproduced.**

### F10 — The stop no longer says whether the final save was missed

`runtime/celestia/shared/transports/cli/runner_commands.py:369`

```python
        lines.append(f"{name} was ended ({reason}){moment}.")
```

**Failing scenario.** Round 1 printed `…; no final save.` / `…; its final save was kept.`; the C30
correction replaced the field with `at`, so a stop that killed an Agent before its `final-save` now says
only `X was ended (stop) at …`. The Story's own paragraph names this silence as the defect ("only a log
line recorded a missed final save"), and nothing else in `celestia stop`'s output reports it. C30 was
approved on 2026-12-04 and may intend exactly this, but the missed save is now invisible to the User
again. Deletion check: the removal is intentional (C30), so this is a product question, not an orphan.

**Smallest fix.** Add the save fact to the sentence without changing the C30 fields: read
`step.final_save` in `_ended_steps` and print `… at …; no final save.` when false, or record it in a
separate field of the same row.

**Real; may be intended.**

### F11 — Two board absences inside one second collapse into one notice

`runtime/celestia/modules/publishing/commands/handlers/sync_board_handler.py:127`

```python
                f"{RUNNER}:board-onboarding:{number}:{since:%Y%m%dT%H%M%S}",
```

**Failing scenario.** The absence key is the health problem's `since` to the second. A board that
returns and disappears again inside the same second (two syncs, one success between) produces the same
request id and the same fields, so `JsonlRecordRepository.append` returns the first record and the
second absence writes no item. Also, when the problem is absent from `problems()` the code falls back to
`self._now()` (`:121-124`), which gives two different ids for two syncs of the same absence (two items).
The fallback path is reachable only when the health write and the read disagree.

**Smallest fix.** Use `since.isoformat()` (microseconds) in the id, and make the fallback read the
problem again or reuse a value captured once per sync.

**Theoretical.**

---

## Checked, no finding

| Named scenario | Verdict |
| --- | --- |
| A prompt line with only the hint | The unit rule is right (`""`), and `prompt_has_draft` still says no draft. The production record is F1: the chrome below the line makes the text non-empty. |
| A line with an OSC/SGR escape | SGR and terminated OSC are stripped; an SGR-only line is clean. The residue cases are F7. |
| A clear exactly one second after another | Different seconds give different ids, so both records and both key pairs are sent. The same-second case is F5. |
| Copy mode ending between the read and the keys | If the pane leaves copy mode in the append window, `Escape` and `C-u` reach the normal prompt and clear it; the record is still true. The dangerous direction (entering copy mode) is F4. |
| A stop record with an unknown reason | The Agent is still named; the reason is relabelled (F8). |
| A status during the stop | `_state` answers `stopping`; `ended` lists only `DONE` steps with `term_at`, so a step still saving is not claimed. The duplicate hold row is F9. |
| A board that returns between two syncs | The health problem's `since` changes after `remove`, so the second absence writes a new item; the day-separated test is right. Only the same-second case collides (F11). |
| A 404 from a wrong endpoint | A non-project 404 (`gh issue …`) and a 403 write no item; the narrowing works. The board-read 404 is now unreachable (F6). |
| A five-Agent stop with one already ended | `_ended_steps` drops a `DONE` step with no `term_at`, which is the right reading of "terminated"; the other four are named in record order. The lost evidence is F3, not the filter. |

Deletion check: `prompt_line_text`'s `""` return became `None`; the one caller was updated
(`set_hold_usecase.py:118`). `EndedStep.name/final_save` was replaced by `agent_id/at` (C30), so the
"final save" sentence is retired on purpose (F10). No orphaned caller.

Claims check: no claims file was named for this lens, so no claim pass ran.
