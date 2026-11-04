---
title: '5.5 Rescue after five Review Cycles'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '12d34a9'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.escalation.open.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/escalation.opened.md'
deferred:
  - summary: >-
      `CF413`'s message names four readiness checks and not the three checks that also refuse a claim now,
      so an Agent that reads the code table cannot learn which check refused it.
    evidence: >-
      `01-project-structure/error-codes.md:41` lists `approved_by`, `depends_on`, `touches` and another Lab;
      `designs/README.md:163` lists the same four. `can_claim` answers three more details (`lab_loop` since
      Story 4.8, `parked` since 4.9, `review_cycle` now). Blocker: `01-project-structure/error-codes.md:41`
      and `designs/README.md:163`, one clause each, for `bmad-correct-course`; this Story may not edit the
      design package. It is the same fix the two earlier entries name (`deferred-work.md:235,247`).
      Severity: medium.
  - summary: >-
      Nothing reports a Story that sits in `reviewing` at the cap because the DM never claims again, so the
      fifth cycle can end in silence.
    evidence: >-
      The whole trigger is the DM's refused sixth claim: `health_digest.py` reports `stuck-lab` (`building`),
      `stale-claim` (`parked`), `staging-failing` and `health-problem` only, and `modules.md` names those four.
      Blocker: a `stuck-review` check in `01-project-structure/modules.md` and `shared/domain/rules/health_digest.py`,
      a design change at tier contract. Severity: medium.
  - summary: >-
      The `pr` field of an Escalation is described as a Silver review field, yet a rescue Escalation carries
      the Story's PR and the design's own example does so.
    evidence: >-
      `P_ESCALATION_OPENED.schema.json:60-62` and `escalation.opened.md:35` say "Silver review: the PR",
      while `escalation.opened.md` "Rescue after 5 cycles" holds `"pr": 42`. The code writes what the example
      shows. Blocker: one description clause in each of the two files, tier doc. Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `Run.review_cycle` counts every send-back and every Bronze grade (`run.py:46,114`), and
`REVIEW_CYCLE_CAP = 5` (`timings.py:8`) has no consumer: `grep -rn REVIEW_CYCLE_CAP runtime/celestia`
answers one constant, one test and no rule. So a PR can go round the review loop forever at full cost, no
Agent is told that the fifth round was the last, and the User never hears about the PR that the team cannot
fix (FR-11).

**Approach:** the claim that would spend a sixth Review Cycle is refused with the same code, place and
message shape the Lab-loop cap already uses (`CF413` from `can_claim`), and the Delivery Manager skill owns
what follows: one `rescue` Escalation whose `context` says what was tried and where the Review Lead and the
Lab disagree, with options and a recommendation, then one `to: parked` move, then the User's answer, then a
resume that spends no further cycle.

## Boundaries & Constraints

**Always:** the cap is read from the run that holds the Story, at the claim, before the move is written;
only a claim that `REVIEW_CYCLE_MOVES` counts is refused (`reviewing` and `grading`), and a
`parked → claimed` resume is refused until the Story holds an answered `rescue` Escalation, so a Lab-loop
re-dispatch, an `approve` and a rescued resume are never refused by it; the refusal is `CF413`
whose `detail` names the cap in words -- `review_cycle`, the number spent, `Review Cycles`, the cap and the
rescue -- because that message is the only way the DM learns to rescue; the Escalation is
`escalation_kind: rescue` with `story_id` and `pr`, `context` quoting the code inline, at least two
options, one recommendation, and `default_safe: false`; the park is the DM's `to: parked` with a `--reason`
that names the Escalation; the counter is never reset by any move; `shared/domain/` stays standard library
only.

**Never:** no new `CF<NNN>`; no new record kind; no new Escalation field; no runner-side Escalation (the
canon writer of `escalation.opened` is DM, Review Lead or Operations Director); no change to
`Run.move`, `REVIEW_CYCLE_MOVES`, `review.state-changed` fields or `agent.escalation.open`'s schema; no
automatic reset of `review_cycle` on resume; no change to the Lab-loop cap or the parked cap.

**Design change, tier: contract.** The cap is a claim check and neither the canon claim row nor `CF413`'s
message names it: `designs/README.md:163` and `error-codes.md:41`. This Story may not edit the design
package, so the first `deferred:` entry carries it for `bmad-correct-course`. The code does not wait for it:
the refusal is correct without the clause, and the doc gap costs one line each.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| FIFTH_CYCLE | `reviewing`, `review_cycle` 4, DM claim | the move lands, the record holds `review_cycle` 5 | N/A |
| SIXTH_REFUSED | `reviewing`, `review_cycle` 5, DM claim | no record; `CF413`, detail names `review_cycle`, 5 and `rescue` | `refused`, exit 3 |
| BRONZE_CAP | `grading`, `review_cycle` 5, DM claim | the same refusal; `grading` spends a cycle too | `refused` |
| APPROVED_AT_CAP | `reviewing`, `review_cycle` 5, verdict `approve` | the runner still moves `reviewing → grading`; the cap never blocks a merge | N/A |
| LOOP_AT_CAP | `building` or `validating`, `review_cycle` 5 | the claim is allowed; the Lab-loop cap bounds it | N/A |
| RESUME_AT_CAP | `parked`, `review_cycle` 5, User answered | the claim lands and keeps `review_cycle` 5; the next send-back asks the User again | N/A |
| BOTH_CAPS | `validating` at `lab_loop` 4 and `review_cycle` 5 | `CF413` names the Lab loops, which is checked first | `refused` |
| RESCUE_OPEN | 5 cycles spent, no approval | one `rescue` issue assigned to the User and one `escalation.opened` with `story_id` and `pr` | `CF502` on a GitHub refusal, retried by the same id |
| PARK_WAITS | the Escalation is open | one `run.state-changed` `reviewing → parked`, counters unchanged, worktree `parked: true`, one `parked` slot of the Lab spent | N/A |
| ANSWER_BACK | User comments on the issue | one `user-reply` item to the DM and one wake; the Decision Record then allows the resume | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/can_claim.py:29-30,88-98` -- `LOOP_STATES`, `LAB_LOOP_LIMIT` and the
  Lab-loop check are the shape to copy: a `REVIEW_STATES` tuple derived from `REVIEW_CYCLE_MOVES`, one
  `next(...)` over the runs, one `ClaimRefusal(STORY_NOT_READY, detail)`.
- `runtime/celestia/shared/domain/entities/run.py:46,65,117` -- `REVIEW_CYCLE_MOVES`, `review_cycle` and
  `cycles()`; import the moves, change nothing here.
- `runtime/celestia/shared/domain/constants/timings.py:8` -- `REVIEW_CYCLE_CAP`; the new reader.
- `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:144-157,182-198` -- `_moved` moves first,
  then `_check_claim`; `CODES["CF413"]` and `refusal.detail` already reach the caller's message. No change.
- `runtime/celestia/modules/delivery/usecases/park_story_usecase.py:40-63` -- the park ends a Dev session
  when one holds the Story and marks the worktree; a `reviewing` Story has none, so the mark alone lands.
- `runtime/celestia/shared/domain/rules/escalation.py:33-58,61-63,104-118` -- `EscalationAsk`,
  `may_escalate` and `ask_fields`: the DM is an allowed writer and every field AC 2 needs already exists.
- `runtime/celestia/modules/help/usecases/open_escalation_usecase.py:55-95` -- the issue first, the record
  second, the outside-action key for the retry.
- `runtime/celestia/shared/domain/rules/github_watch.py:21,132-143` and
  `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:86-87,128-132,215-241` -- the answer
  path to the DM: one `user-reply` item to the Escalation's opener, then one wake.
- `skills/factory-delivery-manager/SKILL.md:108-137,139-167,168-185` -- `## Loop a failed Story`,
  `## Settle review comments`, `## Park a waiting Story`; the new section goes after the second.
- `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_loop.py:28-70,103-117` -- the
  wording-test shape to copy, including the constant-drift test.
- `runtime/celestia/shared/domain/rules/test_can_claim.py:268-320` -- the Lab-loop rows to mirror.
- `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py:1005-1060` -- the seeded-run
  helper and the refusal test to mirror.
- `tests/uat/harness/story-3-7/` and `tests/uat/testcases/TC-5.4-01-*.md` -- the harness and the case shape.
- Do not change: `apps/runner_app.py` (no new use case, so no new wiring), `review_packet.py`,
  `submit_verdict_usecase.py`, `execute_request_usecase.py`, the `parked` cap, the `lab_loop` cap, any
  record schema, `error_codes.py`.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/can_claim.py` -- add `REVIEW_STATES` (the two `from` states of
      `REVIEW_CYCLE_MOVES` whose target is `claimed`), import `REVIEW_CYCLE_CAP`, and add one check after
      the Lab-loop check and before the parked cap: a run in `REVIEW_STATES` with `review_cycle >=
      REVIEW_CYCLE_CAP` refuses `CF413` with the detail `` `review_cycle`: Story <id> has spent <n> Review
      Cycles, the cap of <cap>; raise a `rescue` Escalation and wait for the User's answer `` -- the same
      sentence shape as the Lab-loop refusal (`can_claim.py:92-98`), and AC 1's message in words -- the
      fifth cycle must not become a sixth, in the order the criterion already fixes.
- [x] `runtime/celestia/shared/domain/rules/test_can_claim.py` -- EDIT: the FIFTH_CYCLE, SIXTH_REFUSED,
      BRONZE_CAP, LOOP_AT_CAP, RESUME_AT_CAP and BOTH_CAPS rows -- the pure rule's whole table.
- [x] `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py` -- EDIT: one record at the
      fifth cycle, the `CF413` and no record at the sixth with `Review Cycles` in its message, the resume
      that keeps 5 -- the refusal as the DM's call sees it.
- [x] `skills/factory-delivery-manager/SKILL.md` -- new `## Rescue a reviewed PR` after
      `## Settle review comments`: a `CF413` that names `review_cycle` means the PR spent its five cycles;
      read the count with `celestia records tail` `--record run-state` `--story-id <story_id>` `--n 1`, whose
      newest record holds `review_cycle`; read your own Handover Notes for what was tried, and the newest
      verdict file at the `verdict` item's `ref` for the finding that stands; open one `escalation open`
      with `escalation_kind: rescue`, the `story_id` and the `pr`, a `context` that says in plain words
      what was tried and where the Review Lead and the Lab disagree with the code quoted inline, at least
      two options, your recommendation, the default "the Story waits; other Stories go on" and
      `default_safe: false`; then `celestia run set` `to: parked` with a `--reason` naming the Escalation
      and take the next ready Story; when the User answered, record the Decision Record and claim
      `to: claimed` with the same `--lab-id`, which spends no Review Cycle, and know that a further
      send-back asks the User again. Add one pointer line in `## Loop a failed Story` -- AC 1, AC 2, AC 3.
- [x] `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_rescue.py` -- NEW: one
      assertion per clause above, the command that reads the count, the numbers read from
      `REVIEW_CYCLE_CAP`, the section's place, and the pointer from `## Loop a failed Story` -- a
      model-driven step needs a text test.
- [x] `tests/uat/testcases/TC-5.5-*.md` and `tests/uat/test-plan.md` -- NEW: the three cases below.
- [x] review round 1 -- `can_claim.py` and `set_run_state_usecase.py`: the escape D10, a
      `parked → claimed` claim at the cap refused while the Story holds no `rescue` Escalation, the log
      handed in as `escalations`; tests in both files for the refused and the allowed resume.
- [x] review round 1 -- `skills/factory-delivery-manager/SKILL.md`: `request_id` and `question` named in
      the rescue's `escalation open` (D11), and the pointer moved from `## Loop a failed Story` to
      `## Settle review comments` where the refusal fires; asserted in the rescue, settle and loop tests.
- [x] review round 2 -- `entities/run.py`, `can_claim.py`, `rules/escalation.py` and
      `set_run_state_usecase.py`: the rescue matches by `story_id` or the run's `pr` (D12, `Run.pr` read
      from the log), the Escalation log is a callable read only on the capped-resume path and skips a line
      it cannot rebuild (D13); tests for the `pr` fallback, the answered and closed rescue, the unread log
      and the damaged line.
- [x] review round 3 -- `can_claim.py`: only a rescue that is **not open** unlocks the capped resume, so
      `open` refuses `CF413` (D12); `set_run_state_usecase.py`: an unreadable log answers `CF413` naming
      the rescue (D13); `skills/factory-delivery-manager/SKILL.md`: the claim, the park and the resume name
      `--pr <pr>`, and an `open` Escalation never lets the Story resume. Tests for the open refusal, the
      `default-used` unlock, the park's unchanged counters and the unreadable log; the three UAT cases
      repaired.

**Acceptance Criteria:**
- Given a Story at `review_cycle` 4 in `reviewing`, when the DM claims, then one `run.state-changed` holds
  `review_cycle` 5; when the DM claims again at 5, then no record is written and the answer is `CF413`
  naming `review_cycle`, the five cycles and the rescue.
- Given the same Story parked, when the User answered and the DM claims, then the move lands with
  `review_cycle` 5 and no cycle is spent.
- Given five cycles and no approval, then one `rescue` Escalation assigned to the User carries what was
  tried, both views with the code quoted inline, options, a recommendation and an unsafe default.
- Given that Escalation is open, then the Story's run is `parked`, its counters are unchanged, and its
  worktree entry reads `parked: true`.

## Implementation Notes

## Spec Change Log

- 2026-11-04, review round 1, by the User: `BOTH_CAPS` names `validating`, not `reviewing`. The Lab-loop
  check reads the two loop states only (`LOOP_STATES`, FR-8, D3), so `reviewing` cannot reach it. The code
  was right; the row was wrong.
- 2026-11-04, review round 1, by the User: the park-and-resume escape joined the frozen block as D10, and
  the skill's missing `request_id` and `question` as D11. The `Always` clause that made a `parked → claimed`
  resume unconditionally allowed is narrowed to a rescued resume, so the block no longer contradicts D10.

- 2026-11-05, review round 2, by the User: D12 and D13 join the block -- a rescue matches by `story_id` or
  by the run's `pr`, the Escalation's status is deliberately not read, and the log is read lazily with a
  damaged line skipped (`Run` gained a `pr` field for the fallback). The task list carries both rounds.

- 2026-11-05, review round 3, by the User: the rescue must be *not open* -- `open` refuses, `answered`,
  `closed` and `default-used` unlock (D12); the log read answers `CF413` when it fails (D13); the DM's
  `run set` names `--pr`, which `agent.run.set.md` accepts, so the `pr` fallback stays.
  `Always` narrowed to an answered rescue. The three UAT cases lose the defects run `2026-11-05-07` found
  and are marked rerun-pending.

## Review Triage Log

## Design Notes

**D1 -- the cap reads the counter, not the merge.** `Run.review_cycle` (`run.py:65`) is written by
`Run.move` on `REVIEW_CYCLE_MOVES` (`:46,114`), and `cycles()` (`:117`) answers it. A merge is Story 5.7 and
an approval at this SHA is the `review.verdict` file (Story 5.3). The cap therefore reads the counter, which
is what the AC names ("counted by `Run.cycles`"), and it needs no GitHub read.

**D2 -- five cycles happen, the sixth is refused.** The move that spends a cycle is also the move that
re-dispatches the fix (`designs/README.md:171`: "Verdict `send-back`; the DM sends the fix list (one Review
Cycle)"). A cap checked at `>= 5` refuses the claim that would *be* the sixth, so five rounds run and
the PR reaches its fifth Review Cycle, exactly as `epics.md` Story 5.5 and the Epic 5 goal ("the User is
pulled in only when five Review Cycles cannot fix a PR") say. The Lab-loop cap counts the same way
(`can_claim.py:30,92`).

**D3 -- the check keys on the move, not on the Story.** `can_claim` filters runs by state already
(`:89`), so `REVIEW_STATES` is the two `from` states of `REVIEW_CYCLE_MOVES`. Three cases follow and each is
required: a `building → claimed` Lab-loop re-dispatch at `review_cycle` 5 is allowed, because it spends a
Lab loop and not a cycle (the loop cap still bounds it); an `approve` never passes `can_claim`, so the cap
can never block a grade or a merge; and `parked → claimed` is allowed, so the User's answer buys one more
round. Without the last one the rescue would be a trap: the Story could never leave `parked` while
`review_cycle` stayed 5, and nothing in the canon resets a counter.

**D4 -- `CF413`, in `can_claim`, after the Lab-loop check.** `CF413`'s message already "names the failed
check" (`error-codes.md:41`), the Lab-loop cap answers the same way, and both are Story facts rather than
Factory facts, which is the order `can_claim`'s docstring states. A new `CF414` would need a design row and
would buy nothing: the message, not the code, tells the DM which cap fired. That message is the DM's whole
trigger, so it must read in words -- `review_cycle`, the number, `Review Cycles`, the cap, the rescue -- and
both tests assert the phrase, not only the code.

**D5 -- the fifth cycle does not refuse the *review*.** `validating → reviewing` belongs to the Review Lead
and reads `CF304` only; the cap is a claim check, so a review may start and a `send-back` may be posted.
Only the DM's claim is refused, and only after the Reviewer has said send-back again.

**D6 -- the park stays the DM's, and the parked cap cannot block the rescue.** The canon row
`claimed, building, validating, reviewing → parked | An Escalation on this Story is open | DM`
(`designs/README.md:180`) is the move, and `set_run_state_usecase.py:110-111,125-135` already sends
`ParkStoryCommand` and ends the Dev session. The parked cap is a claim check on *other* Stories
(`can_claim.py:100-110`), so parking never refuses and never frees a slot early; a Lab that reaches 2 parked
Stories idles until one resumes, which AD-20 accepts.

**D7 -- who hears.** The User: one GitHub issue assigned to the User with label `factory:escalation`
(`escalation.py:23`, `open_escalation_usecase.py:83-95`, built in Story 2.12). The DM: the User's comment
on that issue becomes one `user-reply` item through `watch_github_usecase.py:128-132`, so the answer needs
no new path. The canonical example carries `pr` and `story_id` on a rescue.

**D8 -- the DM reads the count with a command it already calls.** The `CF413` sentence is not the only
carrier: `review_cycle` is a field of every `run.state-changed` (`P_RUN_STATE.schema.json:51`, written at
`set_run_state_usecase.py:274`), and `celestia records tail` `--record run-state` `--story-id <id>` `--n 1`
answers those records whole (`RecordsPresenter.to_data` returns `record.to_dict()`; `agent.records.tail.md`
names `story_id` for `run-state`). The DM skill already makes exactly that call for `lab_loop`
(`SKILL.md:111-112`), so no new command is needed and no deferral is owed. At the refusal the newest record
is the `validating → reviewing` move that keeps `review_cycle` at 5, so `--n 1` shows the count, and
TC-5.5-01 asserts that answer.

**D9 -- code or skill text.** Code owns what the model must not be trusted with: the cap, its order and its
refusal (AC 1's second half). Skill text owns judgement: what was tried, where the two Agents disagree,
which options to offer, that the count is read from the `run-state` tail, and that the park and the resume
happen (AC 1's first half, AC 2, AC 3). Each skill clause has a test in
`test_delivery_manager_skill_rescue.py`, because a model-driven step with no test is a wish.

**D10 -- the park cannot buy a free Review Cycle.** A park spends no counter and a resume spends none, so a
cap keyed only on the claim's `from` state would let the DM park and resume at 5 for ever, with nobody told
(review round 1). The canon already names the missing precondition: a Story is parked only while an
Escalation on it is open (`designs/README.md:180`). The rule therefore refuses a `parked → claimed` claim at
the cap while the Story has no `rescue` Escalation. Below the cap nothing changes, so Story 4.9's park keeps
working. The rule reads the log the caller hands it, so `shared/domain/` stays I/O free.

**D12 -- a rescue matches the Story, or the PR it does not name, and only an answered one unlocks.**
`story_id` is optional on `agent.escalation.open`, so a rescue the DM opened without one would park the
Story and then refuse the resume for ever: a rescue matches on `story_id`, or, when it names none, on the
pull request the run recorded, which `Run.from_records` reads from `pr` and every DM `run set` now names
with `--pr` (`agent.run.set.md` carries the field, and the catalog generates the flag). The status is read,
and an `open` rescue never unlocks the resume (review round 3): the DM opens the Escalation and parks in the
same breath, so a status-blind match would resume the Story with no User answer, and one old rescue would
unlock every later capped resume. `answered` -- the User replied -- and `closed`, or a recorded
`default-used`, unlock; `open` answers `CF413`. The AC says the Story waits.

**D13 -- the Escalation log is read last, answers on failure, and a bad line is skipped.** The log is a
callable like `budget`, so only the one claim it decides -- a `parked` Story at the cap -- reads it; every
other claim pays nothing. A log that cannot be read answers `CF413` naming the rescue, the way `_budget`
answers `CF408` for a broken `budget.json`, so a damaged store never crashes a claim (review round 3), and
`escalations_from` skips an `escalation.opened` line it cannot rebuild, so one bad record leaves the same
refusal.

**D11 -- the skill names the two fields the call demands.** A `celestia escalation open` without
`request_id` or `question` answers `CF101` (`agent.escalation.open.md:21,23`), so the rescue section names
both. The pointer to that section sits where the refusal fires, in `## Settle review comments`, not in
`## Loop a failed Story`, whose claims are `building`/`validating`.

## Verification

**Commands (run after the last task, from the repo root):**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `939 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4376 passed` at baseline `12d34a9` (`4301 passed`). The 75 new tests: 18 in `test_can_claim.py`, 11 in
  `test_set_run_state_usecase.py`, 37 in `test_delivery_manager_skill_rescue.py`, 2 in
  `test_escalation.py`, and 1 each in `test_delivery_manager_skill_settle.py`,
  `test_delivery_manager_skill_loop.py`; `test_run.py` gained one assertion, not a test.
- `node --test "installer/**/test_*.mjs"` -- `36` pass.

**Matrix rows, and the test that proves each:**
- FIFTH_CYCLE -- `test_can_claim.py::test_should_allow_the_fifth_review_cycle_when_the_story_spent_four`;
  `test_set_run_state_usecase.py::test_should_record_the_fifth_review_cycle_when_the_dm_sends_a_reviewing_story_back`
  (record `review_cycle` 5, `lab_loop` 0).
- SIXTH_REFUSED and BRONZE_CAP -- the parametrized
  `test_should_refuse_cf413_naming_the_cycles_the_cap_and_the_rescue_when_the_cap_is_spent` over
  `reviewing` and `grading`; the use case's `..._when_the_sixth_claim_comes` (message holds
  `has spent 5 Review Cycles`, `review_cycle` and the rescue, no record) and
  `..._when_a_bronze_grade_left_five_cycles`.
- APPROVED_AT_CAP -- the cap is a claim check: `SetRunStateUseCase._plan_check` returns a Story only for
  `claimed`, so `reviewing → grading` never reaches it. The reachable half is
  `test_should_write_the_reviews_move_when_the_story_already_spent_five_cycles`: a non-claim move at 5 lands
  and keeps 5. The runner's grade path itself is Story 5.6 and does not exist yet.
- LOOP_AT_CAP -- `test_should_allow_a_loop_claim_when_a_story_holds_five_review_cycles`, over `building`
  and `validating`.
- RESUME_AT_CAP -- `test_should_allow_the_resume_when_a_parked_story_at_the_cap_has_its_rescue`,
  `test_should_allow_the_resume_when_the_rescue_was_answered_or_closed` (`answered`, `closed` and
  `default-used` unlock) and `test_should_allow_the_resume_when_a_parked_story_is_below_the_cap`, plus the
  use case's `test_should_keep_the_five_review_cycles_when_the_dm_resumes_the_answered_rescue` over the
  three statuses (record keeps `review_cycle` 5 and `lab_loop` 0).
- RESUME_WAITS -- `test_should_refuse_the_resume_while_the_rescue_is_still_open` and the use case's
  `..._while_the_rescue_is_still_open`: an `open` rescue answers `CF413` and writes nothing, so the Story
  waits for the User (D12).
- PARK_AT_CAP -- `test_should_keep_the_five_cycles_when_the_dm_parks_a_reviewing_story`: the park from
  `reviewing` at 5 writes only the state, keeping `review_cycle` 5 and `lab_loop` 0.
- RESCUE_WITHOUT_STORY_ID -- `test_should_allow_the_resume_when_the_rescue_names_the_runs_pull_request_instead`
  and the refused `(_rescue(story_id=None, pr=43),)` row: a rescue that names no `story_id` matches the
  run's `pr` (D12).
  The escape D10 closes: `test_should_refuse_cf413_naming_the_rescue_when_a_parked_story_resumes_at_the_cap`
  (parametrized over no Escalation, another Story's rescue, a `decision` Escalation and another PR's rescue)
  and the use case's `..._when_a_parked_story_at_the_cap_has_none`.
- LOG_READ_LAST -- `test_should_refuse_the_capped_claim_without_reading_the_escalations` hands the rule a
  callable that raises: a `reviewing` or `grading` claim never reads the log (D13).
- DAMAGED_LINE -- `test_should_allow_the_resume_when_a_damaged_line_sits_beside_the_rescue` and
  `test_should_refuse_cf413_when_the_log_holds_only_damaged_lines`; `test_escalation.py`'s
  `test_should_skip_a_damaged_line_when_the_log_holds_one` and `..._when_every_line_is_damaged`. An
  unreadable log answers rather than raises: `..._when_the_escalation_log_cannot_be_read` asserts `CF413`
  naming the rescue and no record.
- BOTH_CAPS -- `test_should_name_the_lab_loops_before_the_review_cycles_when_both_caps_are_spent`, at
  `validating` as the corrected matrix row now says: the Lab-loop check reads the two loop states only
  (`LOOP_STATES`, FR-8, D3), so `reviewing` can never reach it.
- RESUME_ORDER -- `test_should_name_the_review_cycles_before_the_parked_cap_when_both_are_spent`: the
  cycle check sits before the parked-Stories cap, so a Lab at 2 parked Stories still hears the real reason.
- RESCUE_OPEN -- UAT `TC-5.5-02`; the skill's own clauses, `request_id` and `question` included, are
  asserted by `test_delivery_manager_skill_rescue.py`.
- PARK_WAITS and ANSWER_BACK -- UAT `TC-5.5-03`; the park itself is the code `set_run_state_usecase.py`
  already ships (`ParkStoryCommand`), so no test is added for it here.

**What runs, and what is only text:**
- Runs: the cap's whole table (`test_can_claim.py`), and the DM's call at the fifth cycle, the sixth with
  `Review Cycles` in its message, the bronze grade, the resume (an `open` rescue refuses; `answered`,
  `closed` or `default-used` allows), the park at the cap, the damaged log and the unreadable log, and the
  review at the cap (`test_set_run_state_usecase.py`).
- Text only: the rescue's content, the park and the resume as the DM does them --
  `test_delivery_manager_skill_rescue.py`, and the pointer the settle section carries
  (`test_delivery_manager_skill_settle.py`, `test_delivery_manager_skill_loop.py`).
- Not covered: a DM that never claims again (the second `deferred:` entry), and a sixth cycle the User
  approves by hand, which no record can express.

### UAT

Run `tests/uat/run/2026-11-05-08/` on the VM `factory-lab`, headless: 3 PASS, 0 FAIL, 0 BLOCKED; 46 of
46 checks passed. No product defect. No real GitHub, product repo or User keychain was touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-5.5-01 | PASS | `tests/uat/run/2026-11-05-08/` | The fifth claim answered `ok` and wrote `reviewing claimed lab-1` with `review_cycle 5`; the sixth answered `refused CF413` at exit `3` with the run log unchanged at 4 lines, and `records tail --story-id 5-5 --n 1` read `tail-count: 5` (19/19) |
| TC-5.5-02 | PASS | `tests/uat/run/2026-11-05-08/` | The rescue answered `ok` with `issue: 60`; the `gh issue create` call carried `--label factory:escalation` and `--assignee octocat`, and the record read `escalation.opened delivery-manager rescue` with `link: 5-5 55`, `options: 2` and `default: … False` (12/12) |
| TC-5.5-03 | PASS | `tests/uat/run/2026-11-05-08/` | The park wrote `reviewing parked` with `counters: 5 0` and `parked: True story/5-5-rescue`; the User's comment raised one `user-reply` item to the DM and one wake; the resume wrote `parked claimed lab-1` with `counters: 5 0` (15/15) |

Run `tests/uat/run/2026-11-05-07/` ran the same three cases first: 0 PASS, 3 FAIL, and every failure sat
in the case material, not the product — a `json.loads` on a file the case had just appended an `exit=` line
to (TC-5.5-01), a grep for one scalar where the case prints a Python list (TC-5.5-02), and a grep for spaced
JSON where the writer emits compact separators (TC-5.5-03). Run `2026-11-05-08` repeats none of them.

**AC coverage:** AC 1 by TC-5.5-01 for the fifth-cycle record, the `CF413` and the count the DM reads; AC 2 by
TC-5.5-01's resume and its `test_set_run_state_usecase.py` counterpart; AC 3 by TC-5.5-02 for the issue and
the `escalation.opened` fields; AC 4 by TC-5.5-03 for the park, the unchanged counters and the worktree mark.

**What stays unproven:** a Story left at `reviewing` at the cap is reported by nothing, because the whole
trigger is the DM's refused sixth claim (the second `deferred:` entry, no `stuck-review` health check), so a
DM that never claims again fails in silence; and the skill's rescue, park and resume wording is string-proved
by `test_delivery_manager_skill_rescue.py`, not by a Claude Code turn.

## Deferred

The three `deferred:` entries above: the `CF413` message and the canon claim row that do not name the
caps, the missing `stuck-review` health check, and `pr`'s Silver-only description. Each names its
`Blocker:`. No entry here is fixed by this Story; the register also holds the two older entries on the
same claim-row clause (`deferred-work.md:235,247`), which this Story does not duplicate. The build mirrors
these three into `.ai-aftifacts/implementation-artifacts/deferred-work.md`.

## UAT cases

- `tests/uat/testcases/TC-5.5-01-the-fifth-review-cycle-is-allowed-and-the-sixth-is-refused.md` -- Given a
  Story at `review_cycle` 4 in `reviewing`, then the DM's claim writes `review_cycle` 5, and the next claim
  answers `CF413` whose message says `Review Cycles` and names the rescue, writing no record; and one
  `celestia records tail` `--record run-state` `--story-id 5-5` `--n 1` shows `review_cycle: 5` in the newest
  record, which is the count the DM reads before it rescues.
- `tests/uat/testcases/TC-5.5-02-the-rescue-escalation-reaches-the-user.md` -- Given five spent cycles, then
  `celestia escalation open` with `escalation_kind: rescue` logs one issue create with the
  `factory:escalation` label and the User as assignee, and one `escalation.opened` whose `story_id`, `pr`,
  `context`, options, recommendation and `default_safe: false` match the AC.
- `tests/uat/testcases/TC-5.5-03-the-parked-story-waits-and-resumes-after-the-answer.md` -- Given the open
  rescue Escalation, then the park writes `reviewing → parked` with both counters unchanged and
  `parked: true`; the User's issue comment raises one `user-reply` item to the DM; and the resume after the
  Decision Record lands as `parked → claimed` with `review_cycle` still 5.
