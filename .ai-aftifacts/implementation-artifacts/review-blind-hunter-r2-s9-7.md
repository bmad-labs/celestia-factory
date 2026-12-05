# Round 2 review — Blind Hunter — Story 9.7

Object: `git diff be5a25f4..88fb021a` on `feat/9-7-labs-tab-budget-truth` (fix commit `88fb021a` plus
design commit `957bad1e`). Context: `git diff 8cfd5fe4..88fb021a`. Lens: context-free, findings only.
No file was edited.

Finding floor: diff is 90,117 bytes = 88.0 kB → sqrt(88.0) = 9.38, +1 = 10.38, floor = **10**.
Found **15** (1 high, 9 medium, 5 low).

Round-1 rows re-checked (not re-reported where the fix holds): same-session relaunch, the
`story-end` tick line, the record's own time, the stale-`%n` guard, the >512 kB start, the exact
`list-panes -F` argv, and the shared Role map are fixed and pinned. The rows the fixes get wrong or
leave reachable are below.

---

## High

### H1 — A refused pane option leaves a live, untaggable `claude` that blocks every later launch

`runtime/celestia/shared/api/impl/tmux_cli_api.py:117`
```python
        self._checked("set-option", "-p", "-t", pane_id, SESSION_OPTION, session_id)
```
`new_window` has already started `claude` in the new pane and already called `_drop_placeholder(name)`
(line 111). `_checked` turns a non-zero exit into `FactoryError`, and `_launch_window`
(`launch_session_handler.py:235`) calls `new_window` outside its `try`, so no one holds the pane id and
nobody kills the pane. The failure the Story itself tests (`test_should_raise_cf999_when_tmux_refuses_the_session_option`)
therefore leaves a live `claude` in the Labs tab, unregistered and untagged: `_kill_session_panes` and
`_close_lab_panes` cannot find it, `_kill_placeholders` cannot find it (the placeholder was already
dropped), and `_check_free` refuses every later launch because that process still holds the session id
(`agent.session_id == session_id`) and the display name. The tab shows an Agent the factory will never
own again, and only `kill-pane` by hand recovers it.

Smallest fix: in `new_window`, wrap the option write — `kill-pane` the new pane, then re-raise — and move
`_drop_placeholder` after a successful option write. Add the pane-gone assertion to the CF999 test.

---

## Medium

### M1 — The destroy closes panes only when the *record's* reason is `lab-destroyed`, not the stop's

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:145`
```python
        end_reason = str(record.fields.get("end_reason", "stop"))
        try:
            if end_reason == "lab-destroyed":
```
`_record_end` returns an earlier `session.ended` for the same request id unchanged (`:200-202`), and
`RefreshSessionStatusUseCase` writes that record with `crash` or `window-closed` for the same
`session_id`/`marker` whenever the Validator's pane died or its window was closed and the resume did not
land. A destroy that follows that tick then takes the `else` branch: it prints an end line and leaves
every Lab pane open, while the destroy record says the Lab is closed. AC 3 then fails for a Lab whose
Validator crashed just before the destroy — the exact state a destroy is meant to clean.

Smallest fix: pass the step's `end_reason` into `_end_pane` and branch on it; use the record's reason only
as the text of the printed line.

### M2 — A pane created before this deploy carries no option, so it never gets an end line and a destroy never closes it

`runtime/celestia/shared/api/impl/tmux_cli_api.py:184`
```python
        owner = self._tmux("display", "-p", "-t", pane_id, f"#{{{SESSION_OPTION}}}")
        if owner.returncode != 0 or owner.stdout.strip() != session_id:
            return False
```
and `advance_stop_usecase.py:163` `panes = self._tmux.panes_with_sessions()`.
Every pane launched by the previous runtime has an empty option. Its session then ends with no
`session ended …` line (AC 2), a relaunch of the same session splits a second pane beside it (AC 1), and
the destroy sweep at `:167-171` skips it — a regression, because the old `_end_pane` killed
`entry.window_id` directly. The round-1 review already showed that pre-upgrade panes survive a deploy
(`open_view`'s placeholder did); long-lived shared Agents (PO, Delivery Manager) can run for days across
the change.

Smallest fix: when the option is empty, accept the pane if `#{pane_pid}` equals the session's recorded
pid; and in the `lab-destroyed` branch kill `entry.window_id` as well (it is idempotent).

### M3 — A destroy whose pane sweep fails is still marked DONE, so the panes leak with no retry

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:147-153`
```python
            if end_reason == "lab-destroyed":
                self._close_lab_panes(entry.agent_id)
                return
        ...
        except (FactoryError, OSError) as error:
            logger.warning("%s: window %s was not kept: %r", entry.agent_id, entry.window_id, error)
```
`_close_lab_panes` logs a tmux failure per pane (`:167-174`) and returns; `_end_pane` swallows anything
else, `_end` returns the step at `ShutdownPhase.DONE`, and `_finish_when_done` deletes a `SESSION` stop.
The record already says `lab-destroyed`, the registry entry is gone, and no later tick runs the sweep
again: the destroyed Lab's panes stay until the User closes them. RD-5 ("A destroyed Lab closes its
panes") is then false for that Lab. The step and its record are idempotent, so a retry is safe.

Smallest fix: let a sweep failure propagate out of `_end_pane` for the `lab-destroyed` branch, so the
step stays un-DONE and the next tick retries it.

### M4 — The status line now reads the entire transcript whenever the tail count is 0, which is the normal state

`runtime/celestia/shared/api/impl/claude_transcript_api.py:44`
```python
        return running_subagents(transcript.read_text(encoding="utf-8", errors="replace").splitlines())
```
The fallback fires when `count == 0` (`:42-43`). A session with no subagent running has `count == 0`,
so every status-line call on a transcript over 512 kB parses the whole file. Claude Code calls the
status line after **every assistant message** as well as every 30 s (`status-line.md`), so a long
session pays O(transcript) per message, exactly where the transcript is largest. The tail exists to
avoid that cost, and the fix removes it for the common path (CPU and status-line latency; a timeout
shows the User a blank or stale line).

Smallest fix: take the full read only when the turn may still be open — e.g. when the tail's last
assistant entry carries `stop_reason == "tool_use"` (or the tail carries no `stop_reason` at all) — and
keep the tail answer when the last turn already ended.

### M5 — A system reminder written as a user turn clears a running subagent's count

`runtime/celestia/shared/domain/rules/running_subagents.py:25`
```python
        if entry.get("type") == "user" and _is_prompt(content):
            started.clear()
```
`_is_prompt` (`:50-55`) returns True for **any** non-empty string. Claude Code writes injected
`<system-reminder>`, local-command output, and `isMeta: true` entries as `user` entries with a text
string. One of those arriving after an `Agent` start discards the start and the line reads `0 sub`
while the subagent runs — the truth AC 6 asks for. No fixture covers an injected user entry.

Smallest fix: a string is a prompt only when it does not start with `<system-reminder>`,
`<local-command` or `<command-name`, and the entry is not `isMeta: true`; add that fixture.

### M6 — The new UAT spend wait cannot fire, and when it is "fixed" it still passes without the meter reading the seed

`tests/uat/testcases/TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md:194`
```bash
  "! grep -q '\"updated_at\":\"$BEFORE\"' '$FACTORY_HOME/gate/state/.factory/budget.json'"
```
Two faults. (a) `budget.json` is written by `json.dumps(..., indent=2)`, so the file says
`"updated_at": "…"` with a space; the no-space pattern never matches and `! grep` is true at once, so the
`after` copy is taken before any pass runs. (b) Even with the right pattern the wait cannot succeed:
`sum_meters_usecase.py:273` `if previous == document: return` skips the write when the document is
unchanged, and a first-seen old reading adds $0, so `updated_at` does not move. The scenario therefore
passes whether or not the runner ever reads `tc-9701-s4-old-reading.json` — the double-count this Story
fixes would ship uncaught. Round-1 F1/M12 remain open in a new shape.

Smallest fix: wait on the fact that matters, e.g. the old session id appearing in
`registry/meter.json` (or `spent_usd` changing) and use `jq` for the comparison, not `grep`; then copy
`budget.json`.

### M7 — The model precedence the new test pins contradicts the status-line design, and the design was not amended

`runtime/celestia/modules/metering/usecases/write_meter_reading_usecase.py:71`
```python
            start.model if start is not None else reading.model,
```
`designs/05-claude-code-integration/status-line.md:11-13` says "model and effort are the session's
Profile, from its `session.started` record **when the input lacks them**". Effort follows that
(`effort_of(document) or start.effort`); model does the reverse, and the new
`test_should_print_the_launch_models_name_when_the_input_names_another` now asserts the opposite of the
design with no doc change. A User who switches model with `/model` keeps seeing the launch model until
the next session, while the meter file and the cost summary see the new one. Round-1 M9 was closed by
changing the test, not the code or the doc.

Smallest fix: either `reading.model or (start.model if start is not None else None)` and keep the new
test for the "input lacks the model" case, or amend `status-line.md` in this change to state
"the record always wins" — do not leave the test asserting a rule no adopted document states.

### M8 — A relaunch deletes the kept pane before the new pane is proven, so a failed relaunch loses the pane and its history

`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:152`
```python
        self._kill_session_panes(session_id)
...
        pane = self._launch_window(tab_of(command.role), display_name, command.cwd, argv, session_id)
```
`_launch_window` fails `CF999` after two launches that die at once, and `new_window` can raise as in H1.
The old, kept pane (with the crash/stop end line and its scrollback) is already gone at that point, so
the tab shows no pane for that Agent at all. Before this change the kept pane survived a failed resume.
This extends the still-open round-1 M4 (placeholder killed before the launch proves a pane) to the
Agent's own pane, and the crash-resume path now kills the line the tick just printed
(`refresh_session_status_usecase.py:141`).

Smallest fix: list the session's old panes first, launch, and kill only those old ids after
`_launch_window` returns a live pane (the new pane carries the same tag, so a blind re-list would kill
it); on `CF999`, keep the old pane.

### M9 — C27 is retroactively recorded as part of the 2026-12-04 approval that covered 26 clauses

`.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-12-04-epic-9-contracts.md:127`
```
**Direct adjustment.** Twenty-seven clauses, one clause per gap, no rollback.
```
and `.html:7` `The twenty-seven clauses were approved by the User on 2026-12-04`.
The same file at `8cfd5fe4` says "Twenty-six clauses" and ends at C26; C27 first appears in commit
`957bad1e`, dated 2026-12-05 15:22. The claim that C27 was among what the User approved on 2026-12-04
cannot be true as stated, yet that sentence is what authorises the `tmux.md` edit in this diff. The
project policy forbids editing planning/design docs during build without the User's approval, so the
record of that approval is the only guard — and it is wrong.

Smallest fix: state C27's own approval (the real date and the User's words), or mark C27 proposed and
revert the `tmux.md`/proposal edits until the User approves it.

---

## Low

### L1 — Scenario 3 snapshots the panes before the destroy sweep can finish

`tests/uat/testcases/TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md:145`
```bash
"$HARNESS/wait_until.sh" 300 5 -- grep -q '"end_reason":"lab-destroyed"' \
```
The record is written before `registry.remove` and before `_end_pane` sweeps the panes
(`advance_stop_usecase.py:130-132`). The case waits on the record and then lists panes immediately; a
slow tmux between the two reads fails a correct run. Smallest fix: wait until
`lab-panes-after.txt` is empty (bounded timeout), then snapshot.

### L2 — Scenario 3 hard-codes two panes, but RD-5 keeps one per ended session

`tests/uat/testcases/TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md:149-150`
```bash
(verify: `grep -c . "$RUN_DIR/evidence/tc-9701-s3-lab-panes-before.txt"` printed `2`,
```
RD-5 keeps the pane of every ended-but-not-destroyed session. A Story re-dispatch in the same Lab (a
parked Story resumes in a new Dev session, AD-1) leaves a third kept pane, so `2` is wrong while the
code is right. Smallest fix: assert the before list is non-empty and count it against the distinct Lab
session ids that still have a pane, not against the literal 2.

### L3 — The destroy sweep hard-codes the Agent suffixes instead of sharing the constant

`runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:178`
```python
        for agent_id in (f"{lab}-dev", f"{lab}-validator"):
```
`execute_request_usecase.py` names the Validator with `VALIDATOR_AGENT`; this file re-spells both
suffixes. A rename or a third Lab Role silently escapes the sweep (panes leak on destroy) with no test.
Smallest fix: read the Lab's agent folders (`labs/<lab>/agents/*`) or share the constants.

### L4 — The parametrized relaunch test ignores its label, so two of the three paths it claims are never driven

`runtime/celestia/modules/sessions/commands/handlers/test_launch_session_handler.py:573`
```python
@pytest.mark.parametrize("label", ["relaunch", "crash-resume", "runtime-restart"])
def test_should_keep_one_pane_per_agent_when_a_session_relaunches(tmp_path, config, label):
```
The body never reads `label`; all three cases invoke the same two `LaunchSessionCommand`s. The
crash-resume path is driven once in `test_runner_app.py`; the runtime-restart path (`RestartOnSignalUseCase`)
has no pane-count test at all. The ids make the suite claim coverage it does not have. Smallest fix: drop
the parametrization and name it for the relaunch, and add one restart-path case that asserts the pane
count after `RestartOnSignalUseCase` relaunches.

### L5 — The Story spec now carries a change log, and one row restates the code's rule rather than the system's

`.ai-aftifacts/implementation-artifacts/spec-9-7-the-labs-tab-and-the-budget-tell-the-truth.md:123`
```
## Fix round 1
```
The project rule is that artifacts record the latest state, not progress; the table is a "what I changed"
log and its model row (`:134`) records the wrong rule (see M7). History belongs in git. Smallest fix:
fold the durable facts into the spec's design and `## Verification` sections and delete the round table;
keep the decision in `designs/README.md`/the spine.

---

## Accepted (no finding)

- `moment_of(record.time)` reads the ISO string correctly and the line's second-precision time matches
  the record, including on a retried tick.
- `_kill_session_panes` cannot kill a live process for a *fresh* launch of an existing session: the
  `factory-exec` lock and `_check_free` refuse first.
- RD-5 deliberately keeps a pane per ended session, so a new Dev session for the next Story splitting a
  second pane is the stated design, not a leak.
- `panes_with_sessions` returns `()` on tmux's own "no session" answers and raises on any other failure,
  so a dead tmux is a warning, not a pane match.
