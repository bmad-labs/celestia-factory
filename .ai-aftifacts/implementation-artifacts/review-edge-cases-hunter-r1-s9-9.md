# Review — Edge Cases Hunter, round 1, Story 9.9

| Item | Value |
| --- | --- |
| Lens | Edge Cases Hunter (`bmad-code-review`, `review-prompts/edge-case-hunter.md`) |
| Session | `review-edge-cases-hunter-r1-s9-9` |
| Model | deepseek-v4.1-flash, effort high |
| Object | `git diff af9112dc..87459f9c` on `feat/9-9-small-failures-speak-once` |
| Date | 2026-12-05 |
| Mode | read only; no edit, no commit |

Counts: **13 findings — 1 high, 4 medium, 8 low.**

Method: walked every changed branch and every named scenario, plus the callees the diff calls
(`Shutdown`, `Record.same_content`, `JsonlRecordRepository.append`, `ReadInboxUseCase`, `TmuxApi`,
`send_keys_gate`, `AdvanceStopUseCase`). Each finding was checked against the real implementation, not
the fakes. Two findings were reproduced by running the code (F3, F5).

Unhandled paths only. Handled paths that the named scenarios touch are listed at the end.

---

## High

### F1 — Clear keys are sent when no prompt line was read, or the pane is in copy mode

`runtime/celestia/modules/control/usecases/set_hold_usecase.py:109-111`

```python
        text = prompt_line_text(self._tmux.prompt_text(entry.window_id))[:DRAFT_TEXT_LIMIT]
        self._tmux.press_key(entry.window_id, "Escape")
        self._tmux.clear_line(entry.window_id)
```

**Failing scenario.** The User scrolls the Agent's pane to read the stuck draft (tmux copy mode), then
runs `celestia hold <agent> --clear-draft`. `capture-pane` reads the scrolled viewport, so the prompt
line is off screen; `_prompt_line` returns `None` (`prompt_draft.py:49`) and `prompt_line_text` returns
`""`. The code then presses `Escape` and `C-u` into copy mode, records `(empty prompt line)`, and the
real draft is cleared (or the mode is toggled) with its text never recorded. The same fail-open applies
when the capture holds no prompt marker for any other reason. Every other key-sending path refuses
this: `shared/domain/rules/send_keys_gate.py:27` `if pane_in_mode: return False`, and its docstring says
a scrolling pane keeps the keys rung shut "so the User's own text is never overwritten".

**Smallest fix.** Refuse `CF302` when `self._tmux.pane_in_mode(entry.window_id)` is true, and give
`prompt_line_text` a "no prompt line" answer (`None`) that `_clear_draft` refuses before the first key.
Keep `""` for a read prompt line that holds only spaces.

**Real.**

---

## Medium

### F2 — The idle guard reads a status up to one tick stale; `Escape` aborts a turn that just started

`runtime/celestia/modules/control/usecases/set_hold_usecase.py:59` and `:102`

```python
        sessions = self._registry.sessions()
...
            or entry.status is not SessionStatus.IDLE
```

**Failing scenario.** `RefreshSessionStatusUseCase` writes `status` from `claude agents --json` once per
5 s tick (`constants/timings.py:43-44`). A wake types `Enter`; the Agent starts a turn; the User clears
the stuck draft before the next tick. The registry still says `idle`, the guard passes, and `Escape`
cancels the live turn (the docstring at `:95` states that effect). The record then claims an idle clear.
The docstring line "a non-`idle` Agent is refused before either key" is false for this window.

**Smallest fix.** After the capture, re-read `self._registry.sessions()` and refuse if the status is no
longer `IDLE`; better, read the running-turn footer ("esc to interrupt") from the same capture and
refuse on it, which needs no tick.

**Real.**

### F3 — `prompt_line_text` records the grey hint as the cleared draft

`runtime/celestia/shared/domain/rules/prompt_draft.py:43`

```python
    return "".join(token for token, is_escape in _tokens(line) if not is_escape).strip()
```

**Failing scenario.** An idle Agent's prompt shows only Claude Code's dim hint. `prompt_has_draft`
already tells that line from a real draft (`test_prompt_draft.py:6` `DIM_HINT`, `:7` `GREY_HINT`), but
`prompt_line_text` keeps hint spans. Reproduced:

```text
prompt_line_text('❯ \x1b[2mAsk Claude to build a feature…\x1b[0m')
-> 'Ask Claude to build a feature…'
```

So `hold <agent> --clear-draft` on an empty prompt writes `text: "Ask Claude…"` into
`hold.draft-cleared`, and the User reads a record of text that was never there. This is also the trigger
for F5 on a repeat call.

**Smallest fix.** Reuse the hint tracking in `prompt_has_draft`: join only the visible tokens while no
hint span is open, and return `""` when the whole line is a hint.

**Real.**

### F4 — A wrapped or multi-line draft is recorded as its first line only

`runtime/celestia/shared/domain/rules/prompt_draft.py:49`

```python
    return None if marker == -1 else captured[marker + len(PROMPT_MARKER) :].split("\n", 1)[0]
```

**Failing scenario.** The User pastes a multi-line command, or a long line wraps in the pane. Reproduced:

```text
prompt_line_text('❯ rm -rf build\n  && git push --force\n') -> 'rm -rf build'
```

`Escape`/`C-u` clear the whole draft, but the record keeps the first line. The design says the field is
"the cleared prompt line, as the User sees it in the record" (`designs/02-factory-records/hold.draft-cleared.md`)
and AC4 is that the text is recoverable. A destructive tail is lost.

**Smallest fix.** Return every line after the last prompt marker (capture is `-S -3`), with trailing
blank lines removed, and keep the 4000 limit at the record edge.

**Real.**

### F5 — A repeated clear in the same second is refused `CF104` after the keys already cleared

`runtime/celestia/modules/control/usecases/set_hold_usecase.py:112-119`

```python
            f"{RUNNER}:hold:draft-cleared:{agent_id}:{now:%Y-%m-%dT%H:%M:%S}",
            {"agent_id": agent_id, "session_id": entry.session_id, "text": text or EMPTY_DRAFT},
```

And the test store hides the contract: `runtime/celestia/modules/control/usecases/fakes.py:301-307`

```python
        first = next(
            (entry for entry in self.files.get(path, []) if entry.request_id == record.request_id), None
        )
        if first is not None:
            return first
```

**Failing scenario.** The request id has one-second resolution and the fields carry the captured text.
The first call records the real draft. A retry or duplicate call inside the same second captures the
now-empty prompt (with the hint, per F3), so the fields differ. The real store refuses a reused id with
different content: `jsonl_record_repository.py:75-82` raises `REQUEST_ID_REUSED` (CF104). Verified
against `JsonlRecordRepository`:

```text
ErrorCode.REQUEST_ID_REUSED agents/lab-1-dev/inbox.jsonl: request id runner:hold:draft-cleared:...
```

The use case has already pressed `Escape` and `C-u` before the append, so the command fails after doing
its work. The test `test_should_write_one_record_when_the_same_clear_is_asked_twice` passes only because
the new fake returns the first record regardless of fields — the opposite of the real contract quoted in
`modules/sessions/usecases/fakes.py` ("different fields raise `CF104`").

**Smallest fix.** Put a short digest of `text` in the request id (same text still dedupes; a different
clear is a new write), and make the control fake compare fields as the real store does.

**Real** (narrow window, but the test asserts a behavior production does not have).

---

## Low

### F6 — A stop that times out after it ended Agents prints none of their ended lines

`runtime/celestia/shared/transports/cli/runner_commands.py:256-258`

```python
    stopped, names = _wait_until_stopped(poll_runner or runner, watch, saving, report, plain_summary(started))
    if stopped is None:
        return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, _limit_message(watch.limit, names))
```

**Failing scenario.** Five Agents; three end, one keeps saving past `STOP_WAIT`. `_wait_until_stopped`
returns `None` and the last healthy status answer is discarded, so the failure names only who is still
saving. AC3 says the summary names every Agent the stop terminated.

**Smallest fix.** Keep the last healthy `Response` in `_wait_until_stopped` and return it with `None`;
print its `ended` lines before the failure.

**Real.**

### F7 — `board_is_missing` matches any `HTTP 404`, not only a missing project

`runtime/celestia/shared/domain/rules/board.py:26`

```python
_MISSING_BOARD = re.compile(r"could not resolve to a projectv2|http 404", re.IGNORECASE)
```

**Failing scenario.** The board exists; a later write in `_sync` returns a 404 (a deleted Story issue, a
deleted board item). The handler asks the Delivery Manager to "create Project N", which already exists,
and the real 404 gets no useful item. The docstring says only an absent board is an onboarding ask.

**Smallest fix.** Match only the ProjectV2 phrase, or pass the failing call to `board_is_missing` and
accept `HTTP 404` only from `board_read`.

**Real but narrow.**

### F8 — One notice id forever: a second board absence after the DM acked the first is silent

`runtime/celestia/modules/publishing/commands/handlers/sync_board_handler.py:120-127`

```python
            item = notice(
                Role.DELIVERY_MANAGER.value,
                f"{RUNNER}:board-onboarding:{number}",
```

**Failing scenario.** Sync 1 (missing) appends the item; the DM reads its inbox, which acks every item
(`read_inbox_usecase.py:36-41`). The board is deleted again months later; every later sync appends the
same request id with the same fields, the store returns the first (now acked) record
(`Record.same_content` ignores only id and time), and `unacked()` shows nothing. Only `celestia status`
still speaks. This may be the intended "one item" reading, but "two absences" then speak once, not twice.

**Smallest fix.** Include an absence epoch in the id (for example the time of the first notice of this
absence) so a new absence after the ack writes one new item; or accept and document that one board
absence is one lifetime item.

**Real; may be intended.**

### F9 — `--clear-draft` on a fixed id with no session answers CF302, not the design's CF102

`runtime/celestia/modules/control/usecases/set_hold_usecase.py:100-107`

```python
        if (
            entry is None
            or entry.status is not SessionStatus.IDLE
...
                f"control.hold: {agent_id} is not idle, so its draft is not cleared",
```

**Failing scenario.** `hold lab-7-dev --clear-draft` (or `hold po` on a stopped Factory) resolves from
`SHARED_IDS`/`LAB_MEMBER_ID` with no session. `entry is None` produces "is not idle", but
`designs/03-ingress-api/rpc/control.hold.md` reserves CF102 `RECORD_UNKNOWN` for "no such Agent". The
User is told the Agent is busy when it does not exist.

**Smallest fix.** Split the branches: `entry is None` → CF102 with the existing "no Agent" message;
`status`/`stopping` → CF302.

**Real.**

### F10 — Non-SGR control sequences survive into the record text

`runtime/celestia/shared/domain/rules/prompt_draft.py:43`

```python
    return "".join(token for token, is_escape in _tokens(line) if not is_escape).strip()
```

**Failing scenario.** `capture-pane -e` keeps every escape, not only SGR. A queued line that carries an
OSC or a cursor sequence keeps it. Reproduced:

```text
prompt_line_text('❯ echo \x1b]52;c;ZXZpbA==\x07 done') -> 'echo \x1b]52;c;ZXZpbA==\x07 done'
```

`json.dumps` escapes it on disk, so the log is valid, but `celestia records show` prints the decoded
string to the terminal. A pasted OSC 52 can move the User's clipboard when the record is read.

**Smallest fix.** Strip C0/C1 controls (the SGR pass already removes the colour ones) before the
`strip()`, and keep the hint/multiline handling from F3/F4 separate.

**Real, low likelihood.**

### F11 — A removed and re-added dependency reads "gained", which the spec reserves for a first dependency

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1036-1040`

```python
            detail = (
                f"Story {change.story_id} depends_on changed from "
                f"{', '.join(sorted(change.before))} to {after}"
                if change.before
                else f"Story {change.story_id} depends_on gained {after}"
            )
```

**Failing scenario.** Revision A: `3-1` depends on `3-2`. Revision B: removed (row "changed from 3-2 to
none"). Revision C: re-added. `before` is now empty, so the row reads "depends_on gained 3-2", the
wording the spec gives to a Story's first dependency (`spec-9-9`, D13). The DM cannot tell a re-add from
a first add, and the removal row was closed.

**Smallest fix.** Use one neutral wording for both, such as "depends_on is now 3-2 (was none)"; or carry
whether the Story ever held a dependency.

**Real, presentation only.**

### F12 — `ended` is outside the `control.status` contract

`runtime/celestia/modules/control/models/presenters/status_presenter.py:71`

```python
            "ended": [step.to_data() for step in self.ended],
```

`designs/03-ingress-api/rpc/control.status.schema.json` declares the success `data` with
`"additionalProperties": false` and no `ended`. Any consumer that validates the answer (a desktop or
external client) rejects a status answer from this build. The spec already records this as a design
correction; it stays a live contract mismatch until the design is corrected or the field is removed.

**Smallest fix.** Land the recorded design correction (add `ended`), or keep the field off
`control.status` and carry it only in the stop's own answer.

**Real; already recorded in the spec.**

### F13 — `ended` is filled with the Agent id, so a stop prints `po was ended`, not the display name

`runtime/celestia/modules/control/usecases/get_status_usecase.py:126` and
`shared/transports/cli/runner_commands.py:362`

```python
        EndedStep(step.agent_id, step.end_reason, step.final_save)
...
        lines.append(f"{name} was ended ({reason}); {save}")
```

**Failing scenario.** `celestia status` shows `Neuvillette`; the stop prints `po was ended (stop)`. The
dataclass field is named `name`, the CLI prints it as a name, and AC3 says the summary names every
Agent. With five Agents the User reads fixed ids while every other surface uses display names.

**Smallest fix.** Resolve the display name in `GetStatusUseCase` (the Term Set and registry are already
read there) and keep the id as a separate field if the record needs it.

**Real; cosmetic.**

---

## Checked, no finding

| Named scenario | Verdict |
| --- | --- |
| First plan with no previous revision | Handled. `YamlPlanRepository.entries("")` returns `([], [])`; every head Story is `is_new`, `reported` is empty, and the removal loop keeps nothing for Stories in the head. |
| Dependency removed, then re-added | Handled for the health key: the re-add writes `digest(())`, a new key, and the removal loop drops the old `digest(("3-2",))` key because the Story is in `changed_ids`. Only the wording misleads (F11). |
| Two board absences | Dedupe works with the real store: `Record.same_content` ignores id and time, so sync 2 returns sync 1's record. The acked-item case is F8; the false-positive 404 is F7. |
| Stop with five Agents | Handled. `_ended_steps` filters `DONE` steps in record order with no count cap; `_ended_lines` loops and skips malformed entries. |
| Stop that ends no Agent | Handled. `StopFactoryUseCase` writes an empty session list, `state` is `stopped` on the first poll, `ended` is `()`, and no line prints before `Stopped. No Agent runs.` |
| `hold` on a missing Agent (flag only) | Handled. `_resolve` returns `None` → CF102, or the Term Set refusal. |
| Draft cleared while a turn runs | Partly handled: a status already `busy` is refused before any key. The stale-status window is F2; the unreadable-pane fail-open is F1. |

Deletion check: the diff removes one invalid-param test row (`("hold", {"agent_id": "po"})`), replaced by
the new CF302 test, and the old `before` join, re-established inline. No deleted behavior is orphaned.

Claims check: no claims file was named for this lens, so no claim pass ran.
