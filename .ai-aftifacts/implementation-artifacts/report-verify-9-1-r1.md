# Verification report — Story 9.1, round 1

Verdict: **PASS**.

Object: branch `feat/9-1-stop-notice-session`, head `5b0b1067`, base `main` at `592cef8b`.
Story record `spec-9-1-a-stop-notice-ends-with-its-session.md`, plan `plan-9-1.md`, build report
`report-build-9-1.md`. Contract `epics.md:2218-2244`; CAP-1 `SPEC.md:31-42`; AD-1, AD-10; RD-4.

## Gates

Run on the head in the primary checkout; the falsification worktree is separate.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1141 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6380 passed, 0 failed (426 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Counts match the build report.

## Falsification in my own export

Export: `git worktree add --detach <tmp>/verify91 5b0b1067`; each mutation applied alone, the
affected tests run, then `git checkout -- .`. The worktree was removed after the run.

| Mutation | Red test | Failure |
| --- | --- | --- |
| M1: `notices.py` drops `fields["session_id"]` | `test_should_put_the_session_id_in_every_stop_notice_when_five_sessions_live` | `KeyError` at `test_stop_factory_usecase.py:82` |
| M2: `_visible` returns every waiting item | `test_should_hide_and_ack_a_shutdown_notice_older_than_the_callers_latest_start_when_the_session_resumes`, `...same_session_id_starts_again...` | 2 failed at `test_read_inbox_usecase.py:290` / `:312` |
| M3: the stale notice is acked in a second `inbox.acked` (combined ack kept last) | the resume test | line-count assert at `test_read_inbox_usecase.py:294` (one write) |
| M4: `running += self._launch_open_labs(pin)` removed | open-Lab resume, fresh Validator, corrupt-`labs.jsonl` tests | 3 failed |
| M5: `is_holdout(self.command)` instead of `is_holdout(readable)` | `:!` and `:(exclude)` allow tests | 2 failed at `test_check_tool_use_usecase.py:237`/`:252` |

Every mutation turned the intended test red; no mutation left the suite green.

## Acceptance criteria

| AC | Verdict | Evidence |
| --- | --- | --- |
| 1 | PASS | `stop_factory_usecase.py:69` passes `session_id=session.session_id`; `notices.py:29-30` writes it only when given; `rules/inbox.py:38-41`; restart `restart_on_signal_usecase.py:223`, epic `epic_restart_usecase.py:153`, single end `stop_session_usecase.py:99`. Pause/resume/budget pass none, as planned. |
| 2 | PASS | `read_inbox_usecase.py:32-50` takes `latest_session_start` of the caller's `session_id` and drops stale notices; `inbox.py:60-75` hides another id or an earlier time; ack lists every unacked id in one write (`read_inbox_usecase.py:36-37, 52-60`). Legacy no-id and no-start cases stay visible. |
| 3 | PASS | `inbox.py:73-75` returns a notice at or after the start; test `test_should_return_a_notice_written_after_the_latest_start_when_the_session_ends` (`test_read_inbox_usecase.py:332`). |
| 4 | PASS | `start_factory_usecase.py:161-163` calls `_launch_open_labs`; `:324-369` reads `labs.jsonl`, skips a live/held Validator, `relaunch_command` resumes with a transcript or starts fresh, keeps `validator_name`, and appends the name to the headline before `FactoryStatusPresenter.running`. |
| 5 | PASS | `check_tool_use_request.py:88-89` matches `is_holdout(strip_exclude_pathspecs(command))` for `Bash` only; `holdout_path.py:29-44` drops `:!` and `:(exclude)` words; `first_holdout` untouched. The mixed read still denies (`test_check_tool_use_usecase.py:255`). |

## Spot checks

- **Ack ordering.** The ack is written before the presenter returns, and it lists every unacked id,
  hidden ones included (`read_inbox_usecase.py:36-37`, `:58-60`). Request id is
  `<agent>:inbox-ack:<first-id>:<count>`; a retried identical read reuses it and appends no second
  record. Confirmed by `test_read_inbox_usecase.py:291-296`.
- **Resume.** `session.started` is written on every launch including a resume
  (`launch_session_handler.py:233-250`) to `agents/<agent>/sessions.jsonl`, the same source
  `record_source("sessions", agent_id=...)` returns (`read_inbox_usecase.py:44-47`). The rule takes
  the newest start, so a same-id resume hides the earlier notice (test at `:299`).
- **Corrupt `labs.jsonl`.** `start_factory_usecase.py:331-340` catches `FactoryError, OSError,
  KeyError, TypeError, ValueError`, opens health problem `labs`, and returns `[]`; the shared Agents
  stay launched. `labs` is the key the health digest uses for `labs.jsonl`
  (`run_health_digest_usecase.py:358-390`; digest test `:597`). Confirmed at
  `test_start_factory_usecase.py:1059-1078`.
- **Wiring.** `ReadInboxRequest.of` carries `Caller.session_id` (`read_inbox_request.py:19-24`), and
  the production caller binds it from the registry (`bind_caller.py:19`). `runner_app.py:1110` passes
  the record repository to `StartFactoryUseCase`.
- **No design edit needed.** `inbox.item.md:30` already declares `session_id` optional and required
  for a shutdown notice; J18 is decided.

## UAT and counts

- Case `tests/uat/testcases/TC-9.1-01-a-stop-notice-ends-with-its-session.md` exists: 3 Critical
  scenarios, Given/When/Then with trailing two spaces, commands use `$PROJECT_ROOT`/`$RUN_DIR`.
- Label: **NOT RUN (drivable, unscheduled)**; `tests/uat/test-plan.md` has its row. The record says
  no court was started and no `tests/uat/run/` folder was used. Correct: the live stop/start and the
  Agent turn that accepts the next item stay unproven.
- Story counts: 5 acceptance criteria in `epics.md:2224-2243`, 5 rows in the spec's AC table, 5 rows
  in the AC-to-test map. No `[POST-MVP]` item was built.

## Findings

1. **Minor, accepted.** The notice builder exists twice (`control/usecases/notices.py:28-31` and
   `shared/domain/rules/inbox.py:38-41`); both now carry the same conditional `session_id`. Two call
   sites require two functions, and the plan names both. No action.
2. **Minor, out of AC.** A parseable `lab.created` line with no `validator_name` passes `records()`
   and gives `names.get(lab) is None`, so `replace(command, display_name=None)` can put `None` in the
   headline. The record schema requires the field, so only a hand-edited file reaches it. Candidate
   for a later guard, not this Story.
3. **Residual risk, labelled.** "Within one clock tick" is proven at the use-case level (one
   synchronous read both returns and acks), not against a live runner tick. The UAT is `NOT RUN`, as
   the record states.
