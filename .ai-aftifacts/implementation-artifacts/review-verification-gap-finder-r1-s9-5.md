# Review — Verification Gap Finder, Round 1, Story 9.5

Model `deepseek-v4.1-flash`, effort medium. Object `git diff c1b09141..8bd64c25` on
`feat/9-5-no-work-waits`. Story `epics.md:2324-2350`, CAP-5. Lens: verification gap only.
No files were edited.

## Checks with no gap

- **Record count.** `pytest -q` at `8bd64c25` passes **6225 in 397.28 s, 0 failed**;
  `pytest --collect-only -q` also collects 6225. The number `report-build-9-5.md` and the Story spec
  record is accurate. The four targeted files collect 86 and 86 pass.
- **AC1 one loop.** 60 s is asserted, not inferred. `runtime/celestia/shared/domain/constants/test_timings.py:30`
  pins `("RUNNER_LOOP_INTERVAL", timedelta(seconds=60))`, and
  `runtime/celestia/modules/clocks/test_clocks_module.py:51-56` pins `clocks.health-digest` to the `loop`
  entry. `test_should_write_a_digest_in_one_loop_when_a_building_run_has_no_live_validator` seeds a digest
  one minute old with one awake minute and asserts a new digest, so it exercises the not-due path.
- **AC1 names Lab and Story.** The rule test asserts the exact detail naming the Lab and the missing
  validator; the use-case test asserts the DM item and the wake.
- **AC5 both members.** `lab_lists` and `_add_lab_contacts` tests assert dev -> validator + manager,
  validator -> dev + manager, and manager -> dev + validator, and keep an existing list whole.

## Findings

### AC6's "one notice to the User" has no test

- **Severity:** high
- **Changed surface:** `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:219` —
  `*blocked_sessions(logs, sessions, self._locks, self._process, requests_from(help_records)),` feeding
  the `waiting` branch at `runtime/celestia/shared/domain/rules/health_digest.py:120-121` —
  `if session.status is SessionStatus.WAITING:`.
- **Impacted consumer or site:** the loop digest's item and wake at
  `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:142-147` — `digest_item`, then
  `inbox_log(DELIVERY_MANAGER)` — which G2 calls the User notice.
- **Existing test evidence:**
  `runtime/celestia/shared/domain/rules/test_health_digest.py:242-250` names itself
  `test_should_report_one_problem_and_one_user_notice_when_an_agent_is_waiting`, but it calls
  `blocked_sessions` only and asserts the returned `Problem`. It reads no digest, item, or wake.
  `grep -n "WAITING\|waiting" runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py`
  returns no line: no use-case test seeds a `waiting` session.
- **Missing verification:** one use-case assertion that a `waiting` session produces a digest with
  `blocked-session` and one DM `health` item plus one `WakeAgentCommand`, and none when the Agent resumes.
- **Demonstration:** filter the waiting session out in `_agent_rows` before the call
  (`sessions = [s for s in sessions if s.status is not SessionStatus.WAITING]`). The pure test still
  passes because it calls `blocked_sessions` directly; no use-case test observes the row. A run can then
  report nothing for a `waiting` Agent, and every test stays green.
- **Consequence:** the second half of AC6 — the User notice — can ship broken while the suite passes.
  The User sees no notice for the exact silent wait the Story exists to remove.
- **Disposition:** `patch` — add
  `test_should_write_a_digest_with_one_health_item_when_an_agent_is_waiting` in
  `test_run_health_digest_usecase.py`. Seed one `waiting` session and no previous digest; assert one
  `blocked-session` problem, one DM item, one `WakeAgentCommand`, and the digest record.

### AC2 is tested at the pure rule only; the use-case wiring is unpinned

- **Severity:** high
- **Changed surface:** `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:199` —
  `help_records, help_problems = self._read(HELP_LOG)` — and `:219`,
  `requests_from(help_records)`.
- **Impacted consumer or site:** the same digest row and DM item as AC6.
- **Existing test evidence:** the only test is
  `runtime/celestia/shared/domain/rules/test_health_digest.py:225-239`, which calls
  `unanswered_help_requests` with a hand-built `HelpRequest` and empty sessions. No use-case test seeds
  `HELP_LOG`; `grep -rn "unanswered_help_requests\|help request" runtime --include=test_*.py` shows
  only that one file.
- **Missing verification:** a use-case test with an open help request and no live helper, asserting the
  digest row; a negative case with a live helper.
- **Demonstration:** replace `requests_from(help_records)` with `()` at `:219`. The pure test still
  passes; no use-case test would fail, so the AC2 row never reaches the digest.
- **Consequence:** work addressed to an absent Agent can stay invisible, which is the Story's purpose.
- **Disposition:** `patch` — add
  `test_should_write_a_health_problem_naming_the_help_agent_when_the_helper_has_no_live_session` in
  `test_run_health_digest_usecase.py`, seeding `HELP_LOG`; and a live-helper negative.

### AC3's "oldest child command" is never exercised

- **Severity:** medium
- **Changed surface:** `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:236-246`
  — `for pid in self._process.children(session.pid):` returns the first child with a command.
  `ProcessApi.children` (`runtime/celestia/shared/domain/apis/process_api.py:15-17`) promises only "the
  direct children", no order; the POSIX implementation returns `ps` order
  (`runtime/celestia/shared/api/impl/posix_process_api.py:28-45`).
- **Impacted consumer or site:** the `hung-session` detail at
  `runtime/celestia/shared/domain/rules/health_digest.py:172-176`.
- **Existing test evidence:**
  `runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py:884` and `:924` each pass
  exactly one child: `FakeProcess(children_of={PID: [9001]}, ...)`. The pure test injects
  `{"po": "claude -p build"}` directly and never calls `_oldest_child`.
- **Missing verification:** two child pids whose `children()` order is not their age, assert the older
  child's command.
- **Demonstration:** change `_oldest_child` to return the last child (`children[-1]`). The one-child
  tests pass unchanged; the Digest still prints a command, so no test fails.
- **Consequence:** the DM can be told the newest child command, not the oldest. On a busy Agent the
  newest child may be a short helper, not the stuck shell the AC asks to name.
- **Disposition:** `patch` — add a two-child case to
  `test_should_name_the_oldest_item_and_child_command_without_killing_when_a_busy_agent_stalls`, with
  children in reverse age order, and assert the older command.

### AC3's "oldest item" clock is not separated from transcript growth

- **Severity:** medium
- **Changed surface:** `runtime/celestia/shared/domain/rules/health_digest.py:165-168` —
  `oldest = items[0]`, `moment = _moment(oldest.time) or session.started_at`, `growth = ...`,
  `since = max(moment, growth)`.
- **Impacted consumer or site:** the `hung-session` row, and the docstring promise "a fresh item is never
  blamed early" at `:154-156`.
- **Existing test evidence:** all three cases set the item age equal to the transcript age:
  `test_health_digest.py:253-277` (12/12), `:280-296` (item 12, growth 1 — expects nothing), and
  `test_run_health_digest_usecase.py:909` (3/3). No case has a fresh item over an old transcript, so
  `max(moment, growth)` is never distinguished from `growth` alone.
- **Missing verification:** item 1 minute old, transcript growth 30 minutes old, threshold 5 — no row;
  and item 30 minutes old, growth 1 minute — no row.
- **Demonstration:** replace `since = max(moment, growth)` with `since = growth` (or `since = moment`).
  All three existing cases keep their expected result.
- **Consequence:** a fresh inbox item can be reported as hung because the transcript is old, or a fresh
  transcript can hide an old unacked item. The row can blame the wrong thing, which the AC names.
- **Disposition:** `patch` — add the two differing-age cases to `test_health_digest.py`.

### AC4's test reads the fix-Story section, not the in-Epic Plan PR section

- **Severity:** medium
- **Changed surface:** `skills/factory-po/SKILL.md:388-392` — the `### The Plan PR` paragraph:
  `User is not asked. Ask the Review Lead to review that head and wait on its \`verdict\` inbox item; never`
  `recheck on a timer.`
- **Impacted consumer or site:** an in-Epic Plan PR, the case AC4 names. Its rule lives in `### The Plan
  PR`, not in `### Fix Stories first`.
- **Existing test evidence:**
  `runtime/celestia/shared/files/repositories/test_plan_review_request.py:29-32` reads only
  `_prose("### Fix Stories first", "factory-po")`. The phrase it asserts,
  `"Ask the Review Lead to review that head"`, also appears at `skills/factory-po/SKILL.md:366` in that
  fix-Story section.
- **Missing verification:** an assertion over `_prose("### The Plan PR", "factory-po")` for the
  in-Epic Plan PR rule.
- **Demonstration:** delete the sentence at `SKILL.md:391-392` from `### The Plan PR`. The test still
  passes because the fix-Story text at `:366` holds the same phrase, so a PO reading the Plan PR section
  no longer asks the Review Lead — and no test fails.
- **Consequence:** AC4's PO behavior is unverified for the PR kind it names. A later edit can remove it
  silently.
- **Disposition:** `patch` — change the PO case to read `### The Plan PR`, or add one assertion that the
  unique sentence at `SKILL.md:391` is in that section. (This is a text assertion; the skill text is the
  deliverable, so the smallest fit is the section-scoped check.)

### UAT is labelled NOT RUN while the Story is done and the harness gate passes

- **Severity:** medium
- **Changed surface:** `.ai-aftifacts/implementation-artifacts/spec-9-5-no-work-waits-on-an-agent-that-cannot-take-it.md:4`
  — `status: 'done'`; `:122` — `**UAT:** \`TC-9.5-01\` is \`NOT RUN\``; `tests/uat/test-plan.md:631`
  records `NOT RUN`.
- **Impacted consumer or site:** the user-visible ACs on the real court: AC1's one-loop digest, AC2's
  help row, AC3's busy row, and AC6's notice. The case's own harness gate at
  `tests/uat/testcases/TC-9.5-01-a-silent-wait-becomes-one-health-problem.md:15` says
  `Control PASS ... Observation PASS`, and `:9` says the case `is drivable on factory-lab`.
- **Existing test evidence:** no `tests/uat/run/` folder for Story 9.5 and no guest run in the record.
  The unit tests cover the rules and the use case, but not a live court's runner, transcript mtime, or
  DM notice.
- **Missing verification:** one run of `TC-9.5-01` on `factory-lab`, with the evidence folder.
- **Demonstration:** the agent can run the case (its harness gate passes) but does not. A wiring fault
  that only appears with a real runner and a real `sessions.json` (for example a wrong `HELP_LOG` path or
  a transcript path the `ClaudeTranscriptRepository` cannot resolve) ships with every unit test green.
- **Consequence:** the Story is marked done while the user-visible behavior has never been observed. The
  section 15 rule says a host run is not evidence; this is not even a host run.
- **Disposition:** `patch` — start `factory-lab`, run `TC-9.5-01`, and record
  `tests/uat/run/<date>-<nn>/`; if it cannot run, the label is `BLOCKED` with the missing harness, not
  `NOT RUN`, and the Story is not `done`.

## Other findings

- **Resolved rows linger in the record (medium).** In the not-due path,
  `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:117-119` builds
  `dedupe((*problems_in(previous), *agents))`. `problems_in` re-adds every problem the previous digest
  named, even when the condition cleared. A `waiting` Agent that resumes keeps its `blocked-session` row
  in the newest digest until the next 15-minute digest. The one-minute path is deliberately additive; no
  test asserts removal. Not one of this Story's ACs, but it changes what the DM sees after a recovery.
- **`lab_lists` ignores its `term_set` parameter (low).**
  `runtime/celestia/shared/domain/rules/contacts_seed.py:5` takes `term_set: TermSet` and never reads it;
  the caller at `execute_request_usecase.py:1640-1642` passes it. A speculative parameter adds a false
  contract to the rule. No behavior gap, but the smallest closing change is to drop it or use it.

## Counts

- Findings: 6 — 2 high, 4 medium.
- Other findings: 2 (medium, low).
- Highest: AC6 — the "one notice to the User" has no test that a `waiting` Agent reaches the DM item and
  wake; the pure test named for it asserts only the rule tuple.
