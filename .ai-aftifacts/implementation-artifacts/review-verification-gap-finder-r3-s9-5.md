# Review — Verification Gap Finder, round 3, Story 9.5

Head `c466acc2`; base `90d8138d`; context `c1b09141`. One lens: verification gap.

Method: read the diff and `triage-9-5-r2.md`; copy `git archive c466acc2` to a scratch folder; run the
named tests there and one-line mutations; restore each file after the run. `pytest --collect-only -q` at
`c466acc2` collects **6257** tests. Targeted tests pass; the full 6-minute suite was not rerun here.

## Findings

### 1. HIGH — the Z5 non-due tests never observe the early pass; the W2 label regression keeps 43 tests green

- **Changed surface:** `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:126` —
  `return self._write(problems, now, scheduled=False, new=new)`.
- **Impacted site:** the `loop` timer's AC2 and AC6 rows, through
  `runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py:1124`
  (`test_should_write_the_blocked_session_row_on_a_non_due_pass`) and `:1144`
  (`test_should_write_the_help_request_row_on_a_non_due_pass`). Both seed
  `{"health.jsonl": [_digest(minutes_ago=14)]}`, `:1128` / `:1154`, so the input is non-due.
- **Existing test evidence:** both tests discard `checks` and assert only that the row is present:
  `:1127` `records, _, _, target = _case(` and `:1138-1141`
  `assert ("blocked-session", "po") in [ ... ]`; `:1153` and `:1162-1165`. Neither test reads
  `saved.request_id`, so neither tells an early write from a scheduled one.
- **Missing verification:** the early label and the skipped scheduled checks. Add
  `assert saved.request_id.startswith("runner:health-early:")` and `assert checks.asked == []` in both.
  Keep `checks` from `_case` instead of `_`.
- **Demonstration:** two mutations leave every test in the file green.
  - `scheduled=False` -> `scheduled=True` at `:126`: `43 passed` in
    `test_run_health_digest_usecase.py`. Every early write becomes the 15-minute clock, so
    `last_scheduled_digest` resets and the `staging`, run and recorded checks starve. This is the W2
    regression the round-2 finding named.
  - `if not digest_due(scheduled, self._clock):` -> `if False:`: the two new tests still pass, so the
    non-due branch itself is not pinned.
- **Consequence:** a green suite ships a digest that only runs the four scheduled checks after an early
  Agent-row write; the Delivery Manager stops hearing about a failing `staging` SHA and stale runs.
- **Disposition:** `patch` — the two assertions above in both new tests.

### 2. MEDIUM — the Z2 test passes when the refused `help-request open` leg is put back

- **Changed surface:** `skills/factory-po/SKILL.md:394` — `Ask the Review Lead to review that head with
  one `SendMessage` to its display name;`.
- **Impacted site:** the Plan PR review ask, pinned by
  `runtime/celestia/shared/files/repositories/test_plan_review_request.py:45`
  (`test_should_address_the_review_request_to_the_review_lead_not_the_delivery_manager`).
- **Existing test evidence:** the test asserts two fragments, not the ask:
  `:50` `addressed = "`SendMessage` to its display name" in plan`, `:51`
  `warns = "`celestia help-request open` from you starts at the Delivery Manager" in plan`, `:54`
  `assert (addressed, warns) == (True, True)`. The sibling parameter at `:23`
  `"Ask the Review Lead to review that head"` pins the addressee, not the mechanism.
- **Missing verification:** the review-ask sentence itself: that it uses `SendMessage` and not
  `help-request open`.
- **Demonstration:** reinsert the old leg after the sentence:
  `... one `SendMessage` to its display name, or with `celestia help-request open` when the review is
  the blocker;`. All 24 cases in `test_plan_review_request.py` pass. The round-2 Z2 path returns: a PO
  `help-request open` starts at the Delivery Manager (`help_ladder.py:43-45`; `START_STEP["po"]`), the
  Review Lead is not a helper at that step (`:60-64`), and the PO waits for a route the skill no longer
  describes.
- **Consequence:** the skill can again tell the PO to use a path the ladder routes away from the Review
  Lead, with the test suite green.
- **Disposition:** `patch` — assert the exact sentence
  `"Ask the Review Lead to review that head with one `SendMessage` to its display name"`, or assert
  `"help-request open"` appears only in the warning sentence. Do the same for the Fix Stories section.

### 3. MEDIUM — the reviewed head still holds the broken TC-9.5-01; the record calls it drivable

- **Changed surface:** the Story record and its UAT case, not runtime code:
  `tests/uat/testcases/TC-9.5-01-a-silent-wait-becomes-one-health-problem.md:9` — `**Status**:
  **NOT RUN** — ... The case is drivable on `factory-lab``; `:15` — `**Harness gate**: Control PASS`;
  `:79` — `**Given** an Agent session whose registry `status` is `waiting``; `:82` —
  `jq -c '.[] | select(.status == "waiting")' "$FACTORY_HOME/registry/sessions.json"`.
  Also `tests/uat/test-plan.md:631` — `NOT RUN — ... the case is drivable on `factory-lab``, and the
  spec at `.ai-aftifacts/implementation-artifacts/spec-9-5-no-work-waits-on-an-agent-that-cannot-take-it.md:123`
  — `the case is drivable on `factory-lab``.
- **Impacted site:** the Story's only user acceptance path. The registry is
  `{"sessions": [...]}` (`json_registry_repository.py:43`), so `.[]` yields no entry. `_status` maps
  Claude's `waiting` to `blocked` before the write (`session_health.py:53-59`), so the Given cannot be
  produced.
- **Existing test evidence:** no test reads the case; no `tests/uat/run/` folder for Story 9.5 exists in
  `c466acc2`. The harness gate says `Control PASS` although no court was started.
- **Missing verification:** a corrected, runnable case, and a gate that says `PARTIAL` or `BLOCKED`.
  Commit `63d7a225` (`test(uat): correct the 9.5 case commands and its gate`) holds the correction
  (`blocked`, `.sessions[]`, `Control PARTIAL`), but it is on `feat/9-4`, not in `c466acc2`.
- **Demonstration:** a User runs Scenario 2 as written. The Given cannot be produced, and the `jq`
  command replaces the evidence file with nothing. The record still says the case is drivable.
- **Consequence:** the reviewed Story claims a runnable UAT while its only case cannot start; the
  correction exists but is not in the head under review.
- **Disposition:** `patch` — merge or cherry-pick `63d7a225` into the 9-5 branch and update the spec's
  UAT line, then run the case on `factory-lab`, or mark it `BLOCKED` with the corrected gate.

### 4. LOW — the Z3 test does not pin the help-item condition

- **Changed surface:** `skills/factory-review-lead/SKILL.md:92-93` — `answer that asker: `celestia
  help-request reply` when its item is a help request, otherwise one `SendMessage`.`
- **Impacted site:** the Review Lead's answer path, pinned by
  `runtime/celestia/shared/files/repositories/test_plan_review_request.py:103-104` (`"`celestia
  help-request reply`"`, `"otherwise one `SendMessage`"`).
- **Existing test evidence:** the parameters name both actions, but not the condition `when its item is
  a help request`.
- **Missing verification:** the condition that decides which action to use.
- **Demonstration:** drop the condition — `answer that asker: `celestia help-request reply`, otherwise
  one `SendMessage`.` All 24 cases pass. The Review Lead can then answer a help item with
  `SendMessage`, which leaves the help request open; the 5-minute move-up ends in a User Escalation.
- **Consequence:** the round-2 Z3 failure returns with a green suite.
- **Disposition:** `patch` — add the parameter ``"`celestia help-request reply` when its item is a help
  request"`` to `test_should_answer_the_asker_and_keep_the_verdict_for_the_dm_when_the_review_lead_reads_the_review_section`.

## Answers to the asked checks

| Check | Answer |
| --- | --- |
| Z1: second new Agent row and acked scheduled row? | Yes. The test adds a new `blocked-session po` Agent row beside the acked `stale-claim` scheduled row (`test_run_health_digest_usecase.py:1078-1121`). It has one new Agent row, which is the H1 case. Reverting the fix makes it fail (`1 failed`). |
| Z2: actual `SendMessage` target? | No. It is prose only (`test_plan_review_request.py:50-54`); finding 2. The sibling parameter pins "Ask the Review Lead to review that head", not the send mechanism. |
| Z4: stale registry entry and a live one? | The two new tests use stale entries only (`FakeLocks()` and `FakeProcess()`, so `is_live` is false); the live counterparts are `test_should_write_one_blocked_session_row_and_one_dm_item_when_an_agent_is_blocked` (`:999`, `locks=FakeLocks(held={SESSION})`) and the live busy tests. Reverting the liveness check fails both new tests (`2 failed`). |
| Z5: non-due pass for AC2/AC6? | The inputs are non-due, but the assertions do not show it; finding 1. `scheduled=True` on the early write passes 43/43. |
| Z6: two children with different start times? | Yes. `test_should_list_the_oldest_child_first_when_start_time_disagrees_with_pid_order` uses `09:00:00` and `08:00:00` (`test_posix_process_api.py:33-40`). Reverting the sort fails it (`1 failed`). |
| Record count 6257? | Yes. `pytest --collect-only -q` at `c466acc2` collects 6257; base `90d8138d` collects 6245, and the 12 new node ids account for the difference. |
| UAT case corrected? | Not in `c466acc2`. The corrected case is `63d7a225` on `feat/9-4`; finding 3. |

## Other findings

- `PosixProcessApi.children` now treats an unparseable `lstart` as `datetime.max`, so those rows sort
  after every parsed row, not "keeps pid order" as the docstring says
  (`runtime/celestia/shared/api/impl/posix_process_api.py:41-46`, `:92-98`). No test covers that branch.
  Low risk on macOS; not counted as a gap.
