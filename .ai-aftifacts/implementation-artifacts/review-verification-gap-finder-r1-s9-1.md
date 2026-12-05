# Review — Verification Gap Finder — Round 1 — Story 9.1

- Object: `git diff 592cef8b..5b0b1067` on `feat/9-1-stop-notice-session`
- Story: `epics.md:2218-2244`, CAP-1; spec `.ai-aftifacts/implementation-artifacts/spec-9-1-a-stop-notice-ends-with-its-session.md`
- Lens: verification gaps only. No source edited.
- AC coverage read: AC1, AC3, AC5 each have a test that fails on a wrong branch. AC2 and AC4 have gaps below.
- Record count: spec says `6380 passed` (spec line 87). Verified: `6380 passed in 423.40s`; the six
  changed unit test files alone give `180 passed`. Count is correct.

## Findings

### F1 (high) — the caller-to-request boundary is not tested, so AC2 can regress with the suite green

- **Changed surface:** `runtime/celestia/modules/talk/models/requests/read_inbox_request.py:24`
  `return cls(caller.agent_id, caller.session_id)`.
- **Impacted consumer:** `TalkController.agent_inbox` at `runtime/celestia/modules/talk/talk_controller.py:48`
  `presenter = self._read_inbox.execute(ReadInboxRequest.of(caller))` — every real `celestia inbox` call.
- **Existing test evidence:** every new test builds the request directly, e.g.
  `test_read_inbox_usecase.py:287` `target.execute(ReadInboxRequest(REVIEW_LEAD, session_id=RESUMED))`.
  The controller tests at `test_talk_controller.py:66,104,129` pass `CALLER` with a session id, but the
  fake store holds no `sessions.jsonl`, so `_visible` (`read_inbox_usecase.py:41-43`) answers
  `latest is None` and returns `waiting` unchanged. The result is identical whether `of` forwards the
  id or not.
- **Missing verification:** an assertion that a request built by `of(caller)` carries
  `caller.session_id`, observed through a seeded session log.
- **Demonstration:** revert line 24 to the pre-change `return cls(caller.agent_id)`. Every unit test
  still passes; in production `agent.inbox` never knows the caller's session, `_visible` always returns
  `waiting`, and a resumed Agent re-reads the stop notice forever — the exact bug this Story fixes.
- **Consequence:** AC2 ships broken while 6380 tests are green.
- **Disposition:** `patch` — in `test_talk_controller.py`, seed
  `record_source("sessions", agent_id=CALLER.agent_id)` with a `session.started` at 08:20 after an old
  `notice` (08:19, `session_id=EARLIER`), call `agent_inbox(CALLER, {})`, and assert the old notice is
  absent, the ack `items` names it, and the dispatch is returned.

### F2 (medium) — no test puts an older non-notice item in the inbox, so a widened stale rule silently eats unread work

- **Changed surface:** `runtime/celestia/modules/talk/usecases/read_inbox_usecase.py:50`
  `[item for item in waiting if not is_stale_shutdown(item, request.session_id, latest)]`, with
  `runtime/celestia/shared/domain/rules/inbox.py:67`
  `if record.kind != ITEM or record.fields.get("item") != NOTICE: return False`.
- **Impacted consumer:** the same read path, for any unacked item older than the caller's latest
  `session.started`: a `story-dispatch`, `help-reply`, `user-reply` or `message`.
- **Existing test evidence:** the only items older than the latest start in the new tests are shutdown
  notices (`test_read_inbox_usecase.py:265-276`, `:298-311`). The dispatch in
  `test_should_hide_and_ack_...` is written at 08:31, *after* the 08:20 start. `test_inbox.py` exercises
  `is_stale_shutdown` only with `_notice(...)` records.
- **Missing verification:** a test with a non-notice item older than the latest start, asserting it is
  returned and its id is in the ack.
- **Demonstration:** simplify the rule to `return _moment(record.time) < latest_start` (drop the
  `kind`/`item` guard). All new tests pass; an unread dispatch handed to the Role before the stop is
  hidden and acked unseen. Because the ack covers `waiting`, it is permanently lost, not merely hidden.
- **Consequence:** resume loses queued work while the suite stays green.
- **Disposition:** `patch` — one use case test: old `story-dispatch` (08:15) plus old notice (08:19),
  start 08:20; assert the dispatch is returned, the notice is not, the ack names both.

### F3 (medium) — the corrupt-`labs.jsonl` test fakes an exception the real store never raises for the usual corruptions

- **Changed surface:** `runtime/celestia/modules/control/usecases/start_factory_usecase.py:331-340`
  `except (FactoryError, OSError, KeyError, TypeError, ValueError) as error:` … `self._health.add(LAB_PROBLEM, ...)`.
- **Impacted consumer:** `celestia start` on a product whose `.factory/labs.jsonl` is damaged.
- **Existing test evidence:** `test_start_factory_usecase.py:1060-1065` defines
  `class BrokenRecords(FakeRecords): def records(self, path): raise FactoryError(...)`. The real
  `JsonlRecordRepository.records` (`jsonl_record_repository.py:220-229`) never raises `FactoryError`
  on read: a line that fails `json.loads` is silently skipped, and a JSON line missing an envelope key
  raises `KeyError` in `Record.from_dict` (`record.py:34`). The test pins a fabricated error type and
  never touches `_real_target`'s real repository.
- **Missing verification:** a real corrupt file through `JsonlRecordRepository`, and a decision
  assertion for the torn-line case.
- **Demonstration:** narrow the `except` to `FactoryError` only. The test still passes; a real
  `labs.jsonl` line `{"kind":"lab.created"}` raises `KeyError` and `celestia start` aborts *after* the
  shared Agents are up. Separately, a torn last line raises nothing, so no `labs` health problem opens
  and the open Lab's Validator is silently not relaunched — the spec's decided outcome ("a corrupt file
  opens one health problem", spec line 95) is not met for the most likely corruption.
- **Consequence:** a broken Labs log either crashes a partial start or is ignored without a health
  problem; neither is caught.
- **Disposition:** `patch` — use `_real_target(config, home, origin)` and write a corrupt line into
  `<home>/.factory/labs.jsonl`; assert the shared launches happened and `health.open["labs"]` exists.
  Add the torn-line case and either accept "silently skipped, no problem" in the spec or make the read
  report it.

### F4 (medium) — `start` is never tested with a Validator session whose transcript is gone, so an unconditional resume passes

- **Changed surface:** `runtime/celestia/modules/control/usecases/start_factory_usecase.py:358-365`
  `session.session_id if session is not None else ""` handed to `relaunch_command`.
- **Impacted consumer:** `celestia start` for an open Lab whose stopped Validator left no transcript.
- **Existing test evidence:** `test_should_launch_the_app_validator_of_an_open_lab_when_start_runs`
  sets `FakeClaudeConfig(transcripts={"s-val"})` and asserts `resume_session_id == "s-val"`.
  `test_should_start_the_app_validator_fresh_when_an_open_lab_has_no_session` has no registry entry at
  all. Neither covers "registry entry exists, transcript absent".
- **Missing verification:** a launch command with `resume_session_id is None` for an existing session
  with no transcript.
- **Demonstration:** replace the `relaunch_command(...)` call with
  `LaunchSessionCommand(..., resume_session_id=session.session_id if session else None)`. Both new tests
  pass; a Validator whose transcript was pruned is resumed with a dead id and `claude --resume` fails,
  start after start. (`test_relaunch.py:26-37` pins the helper, not this call site.)
- **Consequence:** AC4's "resumed when its transcript exists" is pinned, but its complement is not; the
  start loop can regress to a dead `--resume` with the suite green.
- **Disposition:** `patch` — one case: registry session `s-val`, `FakeClaudeConfig()` (no transcripts),
  open Lab; assert the launch's `resume_session_id is None` and `cwd == work/lab-1/validator`.

### F5 (medium) — the UAT is not run, and even when run it does not assert the resumed session id or cover AC5

- **Changed surface:** `spec-9-1-...md:90` "**UAT:** `TC-9.1-01` is written and **NOT RUN** … Run
  folder: none."; `tests/uat/test-plan.md:636` `NOT RUN (drivable, unscheduled)`.
- **Impacted consumer:** the real socket `Caller` binding, real transcript resume, and real Validator
  launch — all faked by the unit suite. These are the only evidence an end-to-end run can give, and none
  was produced. The label is consistent between spec and plan (the plan defines `NOT RUN` as "runnable,
  not yet run"), so the finding is the missing run plus the case's own gaps.
- **Existing test evidence:** Scenario 2 (`TC-9.1-01…:64-110`) captures `OLD_SESSION` into
  `tc-9102-old-notice.txt` but never compares it with the session id after `start`; a fresh session with a
  new id would satisfy every Then (the different-id branch hides the old notice too). Scenario 3
  (`:112-160`) checks only display name and pane, not `session_id ==` the pre-stop id. No scenario
  covers AC5's exclude pathspec.
- **Missing verification:** a run folder, a same-id check after resume, and an AC5 scenario.
- **Demonstration:** a resume that silently starts a new session (new id) passes the written case; the
  "resumed Agent ignores the old notice" property is then never observed.
- **Consequence:** the Story is accepted on fakes only, and the case that would prove the core property
  cannot fail if the property is absent.
- **Disposition:** `patch` — run `TC-9.1-01` on `factory-lab` with a run folder; add
  `test "$OLD_SESSION" = "$(after-start id)"` to Scenarios 2 and 3; add a scenario for
  `git diff -- ':!…/holdouts/**'` asserting exit 0, no `guard.alert` record.

### F6 (low) — the lock-held liveness branch for an open Lab is untested

- **Changed surface:** `start_factory_usecase.py:354-357`
  `session.session_id in live or self._lock_held(agent_id, session.session_id)`.
- **Impacted consumer:** `celestia start` with a Validator whose `claude agents` entry is momentarily
  absent but whose lock is held (mirrors the shared-Agent rule at `:308-311`, tested with
  `FakeLocks({"s-dm"})` at `test_start_factory_usecase.py:631`).
- **Existing test evidence:** the "live Validator" case (`:11xx`) supplies only a live `AgentStatus`;
  no new test holds a lock without a live process.
- **Missing verification:** no launch when `FakeLocks(["s-val"])` holds the lock.
- **Demonstration:** delete the `or self._lock_held(...)` clause. All new tests pass; a second launch
  of a live Validator becomes possible during a listing gap.
- **Consequence:** duplicate Validator launches, unobserved.
- **Disposition:** `patch` — registry `s-val`, `FakeLocks({"s-val"})`, no live claude; assert
  `_validator_launch(bus) is None`.

### F7 (low) — "every open Lab" is only tested with one Lab, while AD-20 allows two

- **Changed surface:** `start_factory_usecase.py:324-365` — the loop over `live_labs(records)` and the
  `names` dict keyed per Lab.
- **Impacted consumer:** `celestia start` with two open Labs.
- **Existing test evidence:** every new start test seeds one `lab.created` (`test_start_factory_usecase.py:1000-1080`).
- **Missing verification:** two open Labs, one with a session and one without, produce two launches with
  the right names and worktrees.
- **Demonstration:** `for lab in live_labs(records)[:1]` passes all new tests; the second Lab's Validator
  stays down.
- **Consequence:** a second parked Lab silently loses its Validator after every stop.
- **Disposition:** `patch` — add a second `lab.created` (`lab-2`) and assert both launch commands.

## Other findings

- `is_stale_shutdown`'s docstring and `P_INBOX_ITEM.schema.json` say `session_id` is "Required when the
  notice text is a shutdown", but the schema does not require it and the legacy test
  (`test_should_return_a_notice_with_no_session_id_when_the_session_resumes`) deliberately returns such
  a notice. The invariant is unenforced; a writer that forgets the id is silent.
- The corrupt-`labs.jsonl` behaviour (health problem, no refusal) is a new cross-cutting `start`
  decision recorded only in the story spec, not in the spine or `designs/`. Policy says a design
  decision belongs in a register; propose it with `bmad-correct-course` if it is meant to stand.
