# Review — Verification Gap Finder — Round 2 — Story 9.1

- Object: `git diff 5b0b1067..aae3160b` on `feat/9-1-stop-notice-session`; context `592cef8b..aae3160b`.
- Lens: verification gaps only. No source edited. Round-1 rows re-checked only where their test is still weak.
- Method: each of the 14 new tests was run against a mutated copy of `aae3160b` in a scratch worktree.
  Every mutation was reverted with `git checkout -- .`; the scratch tree ended clean.
- Count: spec line 87 `6394 passed` verified — `6394 passed in 413.08s`. 12 new test functions plus 2
  new parametrize rows = 14; all 14 turn red on the revert named below. Arithmetic `6380 + 14` agrees.
- Revert results (all red, one test each unless noted): `_last_session_id` → U1; `of` →
  `test_should_hide_the_old_notice_when_the_caller_binds_a_resumed_session`; `cwd.is_dir()` → worktree
  test; `torn` → torn-reader test; `health.remove` → clear-row test; `or self._lock_held(...)` → lock
  test; `live_labs(records)[:1]` → two-Lab test; wrap removal → refusal test; `EXCLUDE_MAGIC` revert →
  2 param rows + the combined-magic use-case test; guarded read removal → session-log test;
  `has_transcript` removal → fresh-validator test; time-only stale rule → older-dispatch test.
- U1 does **not** run a real stop: it fabricates the post-stop state at
  `test_start_factory_usecase.py:1043` `registry.registered.clear()`. The fabricated state matches
  `AdvanceStopUseCase._end` (`advance_stop_usecase.py:129`), so this is not a finding by itself; the
  observable it leaves untested is the *newest-record* choice (V3).
- U7 uses the shipped reader: `JsonlRecordRepository` + `FileWriteJournal` + `JsonschemaValidator`, the
  same trio as `runtime/celestia/apps/runner_app.py:435`. U9 covers both magic forms, through the pure
  rule's two new param ids (`:(exclude,glob)`, `:(top,exclude)`) and through the hook use case for the
  combined form.

## Findings

### V1 (high) — UAT Scenario 2 asserts a same-id resume that `start` never performs for a shared Role

- **Changed surface:** `tests/uat/testcases/TC-9.1-01-a-stop-notice-ends-with-its-session.md:87-88`
  `**And** the resumed session keeps the id the stop ended` / `the first field of
  $RUN_DIR/evidence/tc-9102-session-after.txt equals $OLD_SESSION`; same claim in
  `spec-9-1-a-stop-notice-ends-with-its-session.md` ("the resumed id in both the Role and the Validator").
- **Impacted consumer:** Scenario 2 (`:74-98`), which resumes a shared Role (`review-lead`) with
  `celestia stop` then `celestia start`.
- **Existing test evidence:** the only same-id resume path added by this diff is for a Lab Validator,
  `start_factory_usecase.py:374` `session.session_id if session is not None else self._last_session_id(agent_id)`,
  reached only from `_launch_open_labs`. A shared Role goes through `_launch_shared_agents:307`
  (`registered = {... self._registry.sessions()}`) and `_launch_command:451-471`, which resumes only
  when a registry entry exists. A real stop removes every entry (`advance_stop_usecase.py:129`
  `self._registry.remove(entry.agent_id)`), and `test_should_keep_live_agents_resume_registered_dead_ones_and_start_the_rest_when_started`
  (`test_start_factory_usecase.py:610`) pins exactly that registry-only rule. No test or code path gives a
  shared Role a session-log fallback.
- **Missing verification:** a check of what Scenario 2 actually gets — the Role's id after stop→start is
  a new id, so the case must assert the hide rule (which also covers a new id), not same-id resume.
- **Demonstration:** run Scenario 2 on a court after the stop has finished. `start` launches `review-lead`
  with `resume_session_id=None`, `launch_session_handler.py:238` writes a fresh `session.started` with a
  new id, `tc-9102-session-after.txt` holds that new id, and the new Then fails while the product is
  correct. The unit suites cannot show this: `test_talk_controller.py:89-116` seeds
  `"resumed": True` for `CALLER.session_id`, a state `stop`→`start` never produces for a shared Agent
  (a `restart` does).
- **Consequence:** the Critical UAT for the Story cannot pass as written. The added line either blocks
  acceptance or gets waived, and the actual resumed-hide property is then evidenced only by fakes.
- **Disposition:** `patch` — delete the same-id line from Scenario 2, or move it to a restart-based
  scenario (the only path that keeps a shared id); keep `:136-138` in Scenario 3, where the code does
  resume the Lab Validator.

### V2 (high) — Scenario 2 starts the court before the stop has finished, so a valid start answers `CF602`

- **Changed surface:** `TC-9.1-01-a-stop-notice-ends-with-its-session.md:77`
  `celestia start "$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts" > "$RUN_DIR/evidence/tc-9102-start.txt" 2>&1`.
- **Impacted consumer:** Scenario 2's When, run immediately after Scenario 1's `celestia stop` at `:52`.
- **Existing test evidence:** no wait exists between the two; Scenario 3 does add one
  (`:117-123`, waits for the registry entry to disappear) but Scenario 2 does not. `celestia stop` answers
  at once (`stop_factory_usecase.py:23-28` "It answers at once"), and `StartFactoryUseCase.execute:125-133`
  raises `CF602` while `record.stopping` is true:
  `"A stop or restart is still running, and its sessions hold their ids"`.
- **Missing verification:** a `wait_until` gate on the stop finishing (`.sessions` empty, or
  `control.json` not stopping) before the Scenario 2 start.
- **Demonstration:** a court whose Agent needs its 180 s final-save window is the normal case (the stop
  cap is `FINAL_SAVE_TIMEOUT` 180 s). The start hits `stopping=True`, writes `CF602` into
  `tc-9102-start.txt`, and every subsequent Then reads a registry that still holds the old entries, so
  the case fails on correct behaviour. The case's own Given says "the stop from Scenario 1 has ended"
  (`:66`) but nothing verifies that.
- **Consequence:** Scenario 2 is timing-dependent and fails on the very behaviour it tests.
- **Disposition:** `patch` — before `start`, poll the same way Scenario 3 does: no `sessions` in
  `registry/sessions.json` (or `.stopping` false in `$FACTORY_HOME/registry/stop.json`).

### V3 (medium) — `_last_session_id`'s "newest" is untested: `min` keeps U1 green

- **Changed surface:** `runtime/celestia/modules/control/usecases/start_factory_usecase.py:420`
  `return str(max(started, key=lambda record: record.time).fields["session_id"])`.
- **Impacted consumer:** `celestia start` for an open Lab whose Validator log holds more than one
  `session.started` — the normal state after a resume, because every resume appends one
  (`launch_session_handler.py:230-251`).
- **Existing test evidence:** `test_start_factory_usecase.py:1032-1058` seeds exactly one
  `_validator_session(..., "s-val", ...)` and asserts `resume_session_id == "s-val"`; one record makes
  `max` and `min` identical, and any other pick policy inside the list too.
- **Missing verification:** a second, later `session.started` with a different id, and an assertion that
  the later id is the one resumed.
- **Demonstration:** replace `max` with `min` (verified in the scratch tree: U1 passes). After one
  stop/start cycle the log holds `s-old` and `s-new`; the next start resumes `s-old` — a transcript two
  runs stale — and every later start stays on it. No test fails.
- **Consequence:** the resume silently targets the oldest session of a Lab after the second cycle.
- **Disposition:** `patch` — in the U1 test, seed `s-old` at 08:00 and `s-new` at 09:00 with transcripts
  for both, and assert `resume_session_id == "s-new"`.

### V4 (medium) — the real-corruption half of the `labs.jsonl` `except` is still pinned by a fake

- **Changed surface:** `start_factory_usecase.py:338`
  `except (FactoryError, OSError, KeyError, TypeError, ValueError) as error:` — the `KeyError/TypeError/
  ValueError` members are what the shipped reader raises for a line that parses but is not a record.
- **Impacted consumer:** `celestia start` on a `labs.jsonl` whose line is `{"kind":"lab.created"}` (no
  envelope) or any non-object JSON.
- **Existing test evidence:** the old corrupt test (`test_start_factory_usecase.py:1220-1235`) still
  defines `BrokenRecords.records` raising `FactoryError`. The new
  `test_should_open_the_labs_problem_when_the_real_reader_skips_a_torn_line` (`:1242`) covers only the
  pre-read `_labs_has_torn_line` branch, not the `except`.
- **Missing verification:** a missing-envelope line written to `<home>/.factory/labs.jsonl` and read by
  the shipped `JsonlRecordRepository`.
- **Demonstration:** narrow the `except` at `:338` to `FactoryError` only (verified: all 51 start tests
  stay green). A real line `{"kind":"lab.created"}` makes `_read_records` raise `KeyError 'id'`
  (verified through `JsonlRecordRepository`), the start aborts after the shared Agents are up, and no
  `labs` health row exists. The spec's decided outcome for a file that does not read is not met.
- **Consequence:** the most common hand-made corruption crashes a partial start with the suite green.
- **Disposition:** `patch` — one test using the shipped reader and `{"kind":"lab.created"}\n`; assert
  `ROLES` launched and `health.open["labs"]` names the failure.

### V5 (medium) — a torn line beside a valid `lab.created` is unverified, and the health row says no Lab was checked

- **Changed surface:** `start_factory_usecase.py:346-355` opens the `labs` row with
  `"so no open Lab it names was checked"`, then `:363` (`for lab in live_labs(records)`) still launches
  every Lab the readable lines name.
- **Impacted consumer:** the usual crash: valid lines then a cut last line.
- **Existing test evidence:** `test_start_factory_usecase.py:1242-1259` writes only the torn line, so
  `records` is empty and the test cannot tell "checked nothing" from "launched the readable Labs".
- **Missing verification:** one valid `lab.created` plus a torn line, asserting the launch outcome and a
  message that matches it.
- **Demonstration:** with the valid line first, the Validator is launched while `celestia status` says
  "no open Lab it names was checked". Either behaviour may be right; today both the code and the text are
  unpinned, and the text is false.
- **Consequence:** the User is told no Lab was checked while a Validator was started; no test notices.
- **Disposition:** `patch` — add the two-line fixture; assert the launch and correct the sentence (or
  skip Labs when `torn`). The message is a defect on its own; keep it under review whichever outcome is
  chosen.

### V6 (low) — Scenario 4's allow check passes when the hook crashes

- **Changed surface:** `TC-9.1-01-a-stop-notice-ends-with-its-session.md:172-173`
  `$RUN_DIR/evidence/tc-9104-hook.txt holds no "permissionDecision":"deny"`.
- **Impacted consumer:** Scenario 4, the only AC-5 evidence in the plan.
- **Existing test evidence:** the hook prints nothing and exits 0 on allow; a traceback or a `CFnnn`
  error answer also prints no `deny`. The block redirects stdout+stderr into the file and does not keep
  the exit status.
- **Missing verification:** the exit status and an allow-shaped output, not the absence of one string.
- **Demonstration:** break `hook_app` (import error, bad `FACTORY_HOME`) and the file holds a traceback
  with no `deny`; the Then passes. The two "no alert" checks also pass, because a crash writes neither.
- **Consequence:** a non-working tripwire is recorded as an allowed call.
- **Disposition:** `patch` — append `printf '%s' $? > "$RUN_DIR/evidence/tc-9104-exit.txt"` and assert
  `0` and an empty/allow stdout.

### V7 (low) — Scenario 4 never runs the combined magic the code change adds

- **Changed surface:** `holdout_path.py:43-46` `EXCLUDE_MAGIC = re.compile(r":(?:!|\([^)]*\bexclude\b[^)]*\))")`
  and the spec bullet "any `:(…exclude…)` magic word".
- **Impacted consumer:** the AC-5 hook path; the UAT at `:168` uses only `':!…/holdouts/**'`.
- **Existing test evidence:** the unit suite covers both forms (`test_holdout_path.py` ids
  `exclude-and-glob`, `top-and-exclude`; `test_check_tool_use_usecase.py` combined case), so this is a
  UAT coverage gap only.
- **Missing verification:** one When with `':(exclude,glob).ai-aftifacts/planning-artifacts/holdouts/**'`
  through the hook.
- **Demonstration:** the UAT would pass with `EXCLUDE_MAGIC` reverted to `startswith((":!", ":(exclude)"))`
  because the single command uses `:!`, while the syntax the Story added stays unobserved end to end.
- **Consequence:** the shipped UAT cannot fail on the new magic-list branch.
- **Disposition:** `patch` — duplicate the When with the combined form, or change `:168` to it.

## Other findings

- `start_factory_usecase.py:348` and the launch loop at `:363` disagree: the health text says "no open
  Lab it names was checked", and the loop launches each Lab the readable lines name.
- `test_start_factory_usecase.py:1198` `bus.failures = [None] * 11 + [FactoryError(...)]` counts the
  command stream positionally. If a shared command is added or removed, the failure lands on a shared
  launch (whose wrap is already tested) and the Lab-wrap test silently stops covering the Lab branch.
