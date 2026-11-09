---
title: '7.3 Daily review report'
type: 'feature'
created: '2026-11-07'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
baseline_commit: 'e8bddb4'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/inbox.item.md'
---

## Intent

**Problem:** the Operations Director has cost summaries, grades, health digests and Diaries, and no
reason to read them. Nothing in a day makes it compare what a Story cost with what a Story of the same
size cost, so waste — a context that grows too far before compaction, a document read five times, two
reviews of one PR — stays unseen.

**Approach:** the runner announces the day. On the first loop of each local day it appends one
`inbox.item` of `item: daily-review` to the Operations Director's inbox and wakes it once; a later loop of
the same day finds the day's request id and writes nothing. The Operations Director's own skill says what
to read, the page to write (`reports/<date>.md` in the Factory Wiki), the parts it holds, the waste to
name, and that the User is not told.

## Boundaries & Constraints

**Always:** one item per local day, keyed `runner:daily-review:<YYYY-MM-DD>`; the item's `ref` is the
Factory Wiki folder `wiki` and its summary names the day and `reports/<date>.md`; the wake follows the
write, never precedes it; a write that fails logs and wakes nothing, and the next loop retries; the local
day boundary is `now.astimezone().date()`; the report page is written through `celestia wiki write`, so
the Librarian's `CF201` and `CF101` rules hold unchanged.

**Never:** no new command, record kind, schema, error code or snapshot file; no design edit; no
`PublishWikiCommand` (Story 7.7 builds it); no message, Escalation or Channel post for the report; no
User notification.

## I/O & Edge-Case Matrix

| Input | Answer |
| --- | --- |
| The first loop of a day with no `daily-review` item | one item `runner:daily-review:<day>`, `to: operations-director`, `item: daily-review`, and one `WakeAgentCommand` |
| A later loop of the same day | no second item, no second wake |
| The first loop of the next day | a new item under the new day's key, and one wake |
| The append is refused or fails | nothing written, no wake, a warning logged; the next loop retries the day |
| The OD reads the skill's `## Daily review` section | every report part, the ten metrics with their targets, and every waste kind named, `celestia wiki write` named |
| The report exists | the User is not notified: no message, no Escalation, no Channel post, no GitHub text |

## Code Map

- `shared/domain/rules/daily_review.py` — `DAILY_REVIEW`, `daily_request_id`, `report_page`,
  `daily_review_item`
- `modules/knowledge/usecases/announce_daily_review_usecase.py` — `AnnounceDailyReviewUseCase`
- `modules/knowledge/knowledge_module.py` — the `knowledge.daily-review` loop entry
- `apps/runner_app.py` — the use case built and registered on `loop`
- `skills/factory-operations-director/SKILL.md` — the `## Daily review` section

## Tasks & Acceptance

- [x] AC 1: the first loop of a day with no `daily-review` item puts one in the Operations Director's
      inbox and wakes it.
- [x] AC 2: the Operations Director's skill names the day's records, the Diaries, the Channels, the latest
      Retrospective, `bmad-deep-recon`, and the page `reports/<date>.md` with SM-1 to SM-10 and their
      targets, what went well, what went wrong, and cost per merged PR and per Story by Role with rounds
      and Profiles, compared between Stories of similar size and kind.
- [x] AC 3: the same skill lists the waste: a model, effort or window that does not fit the work;
      contexts that grow large before compaction; the same documents read again and again; review work
      done twice; LLM turns a script could do; long help-ladder chats; idle sessions; cold-wake cache cost.
- [x] AC 4: the skill forbids notifying the User, and the runner writes no message, Escalation or Channel
      post for the report.

## Implementation Notes

- **The design package places this use case elsewhere.** `modules.md:100,106-107` names
  `StartDailyReviewUseCase` in `clocks`, on a `daily` timer, sending `PublishWikiCommand` then the wake.
  No `daily` timer exists in this build (`apps/runner_app.py:766-770` registers `tick`, `loop` and
  `token`), `PublishWikiCommand` is Story 7.7's, and the Story's AC names the first `loop` of the day.
  This Story therefore ships `AnnounceDailyReviewUseCase` in `knowledge`, on `loop`, with no publish.
  `designs/` stays unedited; `modules.md` needs a `bmad-correct-course` fix that moves the row to
  `knowledge`, renames the use case and drops the `daily` timer.
- **The item kind is designed.** `P_INBOX_ITEM.schema.json:28` already allows `item: daily-review`, so the
  store validates the record with no schema change.
- **The dedupe key is the item's request id.** `find_by_request_id` answers the day's first record, so
  the loop needs no day file of its own and `registry/` keeps no new snapshot. A crash between the write
  and the wake leaves the item for `RewakeInboxesUseCase` on the next tick (D16).
- **The wake carries `daily-review`, not `notice`.** `may_wake` wakes a paused Factory for a `notice`
  only (`shared/domain/rules/wake_policy.py:8-12`), so a paused Factory keeps the item and rings nobody.
- **The wake follows the record.** `written.id != item.id` means the store answered an earlier record;
  the use case then wakes nobody, the pattern of `AnnounceReleaseUseCase`.
- **Evidence is required only under a Lesson heading.** `LessonEvidence.refusal` reads sections whose
  heading names a Lesson (`shared/domain/rules/wiki.py:152-173`), so the report page lands without one;
  the skill says so and TC-7.3-02 proves the `CF101` refusal.
- **No separate rule test beyond the two day-key cases.** The use case tests drive the rule through the
  real store and the `inbox.item` schema, which is stronger than a builder test in isolation.

## Verification

**Gates**, re-run by the verifier on `feat/7-3-daily-report` over the working tree, 2026-11-07, and
again by the builder after fix round 1:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1051 files already formatted (the builder's first row said 1050; one file arrived after that run) |
| `ruff check` | All checks passed |
| `pytest` | 5518 passed, 0 failed (4 m 30 s, after fix round 1). Baseline `e8bddb4` collected in a clean worktree: 5456 tests, so 62 new cases |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail (Node 26) |

The 62 new cases sit in three files: `test_announce_daily_review_usecase.py` 7,
`test_daily_review.py` 2, `test_operations_director_skill_daily.py` 53. The two edited test files change
lines only; no case was added there. Fix round 1 added 18 of them: the local-day case and 17 skill cases
(ten metrics, three targets, four places the report must not write).

**Falsification.** Each mutation was applied to the working tree, the named tests run, then the file
restored from a copy. `git status` after the round matches the tree the builder left.

| Mutation | Result |
| --- | --- |
| Delete the day-key lookup, `announce_daily_review_usecase.py:44-45` | No test fails (10 passed). No second item appears either: the store answers the first record under the same request id, so the line alone proves nothing |
| Delete the wake, `:55` | 3 fail: `test_should_wake_the_operations_director_when_the_notice_is_written`, `test_should_write_no_second_notice_when_the_same_day_runs_again`, `test_should_write_a_new_notice_on_the_next_day_when_the_first_loop_runs` |
| Delete the `written.id != item.id` return, `:51-52` | No test fails (6 passed), because the lookup at `:44` returns first |
| Delete both `:44-45` and `:51-52` | 1 fails: `test_should_write_no_second_notice_when_the_same_day_runs_again` — a second loop rings a second wake |
| Drop the page from the summary, `daily_review.py:32` | 1 fails: `test_should_name_the_report_page_in_the_daily_review_notice` |
| Cut report part 4 from `SKILL.md` | 4 fail: `[Cost per merged PR]`, `[by Role]`, `[rounds]`, `[similar size and kind]` |
| Swap `now.astimezone().date()` for `now.date()` | No test fails (58 passed): `NOW` is 09:00 UTC and the host is UTC+7, so both dates agree. **Round 2 closed this gap**: the same swap now fails `test_should_key_the_daily_review_on_the_local_day_when_utc_is_still_yesterday` (1 failed, 6 passed) |
| Round 2: delete the `SM-8, holdout pass rate` line from `## Daily review` | 1 fails: `[SM-8, holdout pass rate]` (1 failed, 52 passed) |
| Round 2: delete the "no `message` … no GitHub text" sentence | 4 fail: the four place cases (4 failed, 49 passed) |

**AC to test.** The Gap column is the verifier's reading of what a named test cannot catch.

| AC | Seam | Named tests | Gap |
| --- | --- | --- | --- |
| 1 | `announce_daily_review_usecase.py:40-59` `execute`, `:42` the day key, `:44` the existing read, `:48` the append, `:55` the wake; `daily_review.py:20` `daily_request_id`, `:25` `report_page`, `:30` `daily_review_item` | `test_should_write_one_daily_review_notice_when_the_day_has_none`, `test_should_wake_the_operations_director_when_the_notice_is_written`, `test_should_write_no_second_notice_when_the_same_day_runs_again`, `test_should_write_a_new_notice_on_the_next_day_when_the_first_loop_runs`, `test_should_wake_nothing_when_the_notice_cannot_be_written`, `test_should_name_the_report_page_in_the_daily_review_notice`, `test_should_key_the_daily_review_on_the_local_day_when_utc_is_still_yesterday`, `test_should_hold_the_whole_day_in_the_key_when_the_daily_item_is_built`, `test_should_keep_two_days_apart_when_the_report_pages_are_named`, `test_should_run_the_wiki_lint_and_the_daily_review_on_the_loop_when_the_timers_are_read` | The two duplicate guards mask each other (V2). The local day is fixed (V1 closed in round 2) |
| 2 | `skills/factory-operations-director/SKILL.md` `## Daily review` | `test_should_name_every_daily_report_part_when_the_od_reads_the_daily_section` (45 cases: inputs, page, SM-1 to SM-10 each with its short name and target, well, wrong, cost by Role, rounds, Profile, similar size and kind, the whole waste list, `CF101`) | none for the ten metrics (V3 closed in round 2); a wrong target sentence still passes if the metric name stays |
| 3 | same section | the eight waste wordings of the same parametrized test | none: each wording fails alone |
| 4 | same section, and `test_should_wake_the_operations_director_when_the_notice_is_written` for the runner half | `test_should_forbid_notifying_the_user_when_the_od_reads_the_report_rule` (4 cases) and `test_should_name_every_place_the_report_must_not_write_when_the_od_reads_the_notify_rule` (4 cases: `message`, Escalation, Channel post, GitHub text) | none for the four places (V4 closed in round 2) |

**Wiring.** `test_should_register_publishing_entries_when_config_is_valid` and
`test_should_close_the_config_problem_and_add_publishing_entries_when_a_start_finds_the_config_fixed`
name `knowledge.daily-review` in the runner's loop list; the loop-firing test
`test_should_commit_journaled_write_and_reject_stray_inside_state_worktree_when_loop_runs` now reads the
day's `inbox.jsonl` in the journal, which is the entry writing on a real tick.

**UAT**, cases `TC-7.3-01` and `TC-7.3-02`, indexed in `tests/uat/test-plan.md`. Both ran on the VM in
`tests/uat/run/2026-11-07-13/`. Both carry the harness gate line, so both are runnable.

| Case | Proves | Status |
| --- | --- | --- |
| `TC-7.3-01` | AC 1 through the real runner and its real `loop`: one `daily-review` item keyed `runner:daily-review:<day>` with `ref: wiki` and the page in its summary, one bell ring, and two later loops of the same day that add no item and ring no second bell | PASS 2026-11-07 (run 2026-11-07-13), 15/15 |
| `TC-7.3-02` | AC 2-4 through the real `celestia wiki write`: the page `reports/<date>.md` lands, `index.md` and `log.md` take it, a Lesson without evidence is refused `CF101` before any write, and the write adds no Escalation, no `message` item, no Channel post and no GitHub write | PASS 2026-11-07 (run 2026-11-07-13), 17/17 mechanical; the analysis prose is BLOCKED (no harness runs a live Operations Director turn) |

**Case machinery, proven on a fixture.** The two new checks were run against a scratch home on the host,
not the VM, so what is proven is the counting code, not the product:

- `TC-7.3-01:131-136` counts `[factory-wake id=` lines in the bell copy taken before the two loops and in
  the one taken after. A fixture with one ring prints `bell-still True`; a second ring prints
  `bell-still False`. `bell-before [1-9]` guards the vacuous zero.
- `TC-7.3-02:127-173` and `:230-279` parse each record line with `json.loads` — never a separator
  `grep` — and count escalations, `item: message` items, `channel.message` records and GitHub writes.
  A fixture with one of each counts 1 and the write predicate ignores the `gh api` read; appending one
  new record of each kind flips all four to `False`. `quiet-controls` requires the day's
  `daily-review` item and at least one `gh` call, so a wrong glob or a dead log cannot pass as silence.

**RETRO-5-04 by hand**, its four pre-run defects checked against both cases:

| Check | Result |
| --- | --- |
| A seeded Story id no schema accepts | None: neither case seeds a Story id, and `write-session.py` is called with three arguments, so the entry carries no `story_id` |
| A `grep` that cannot match the writer's separator | Record lines are compact (`separators=(",", ":")`, `jsonl_record_repository.py:182`), and the two record greps use `"item":"daily-review"`; CLI answers use `json.dumps` defaults, and the answer greps use `": "`. Every record count added here is a parse, not a grep |
| An answer field read outside `data` | None: no case parses an answer. `path` sits in `data` (`WikiPagePresenter.to_data`) and is grepped as raw text, so nesting cannot mislead it |
| A seed written after the runner loaded its journal | `TC-7.3-01:47-58` stops the runner, drops the line and journals the path before it restarts; `TC-7.3-02` writes nothing under `.factory` by hand — the page, the log line and the index come from the command, and `registry/sessions.json` is outside the committed tree |

The shape matches `TC-6.4-01` … `-04`: `**Harness gate**: Control YES / Observation YES`, the shared
`tests/uat/harness/story-3-7/`, `$PROJECT_ROOT` and `$RUN_DIR` only, Preconditions, Cleanup, and
Given/When/Then lines ending in two spaces. `TC-7.2-0n` predate the harness gate line.

**Design check.** `designs/` is unedited, and the code diverges from it on purpose. Stale text, quoted
for the `bmad-correct-course` proposal:

- `01-project-structure/modules.md:89` `ClocksController`: timers `loop` (60 s), `tick` (inbox re-wake part), `daily` — no `daily` timer exists; `apps/runner_app.py:766-770` registers `tick`, `loop`, `token`.
- `modules.md:100` `| StartDailyReviewUseCase | timer daily | Sends PublishWikiCommand, then WakeAgentCommand with a daily-review item to the Operations Director (FR-23). …` — the code has `AnnounceDailyReviewUseCase` in `knowledge`, on `loop`, with no publish, and `PublishWikiCommand` is not built.
- `modules.md:107` `| PublishWikiCommand | publishing | daily review |` — no publish happens on the daily review.
- `modules.md:237` `Writes` row names `inbox.item` as lint notices only, and the `usage` table at `:243-245` has no daily-review row.

No new command, record kind, error code or snapshot file: the wake is `WakeAgentCommand`, the record is
`inbox.item` with the pre-designed `item: daily-review`
(`P_INBOX_ITEM.schema.json:28`, unchanged, and the same text in the runtime copy), no `CF<NNN>` is added,
and `registry/` gains no file.

**Not verified.** No VM run; no live Operations Director turn, so the report's content is proven only as
the skill text the model reads. No AC is marked done by this round.

## Review Triage Log

| Round | Finding id | Finding | Change | file:line |
| --- | --- | --- | --- | --- |
| 1 | V1 | **Closed in round 2.** The local day boundary was untested. Swapping `now.astimezone().date()` for `now.date()` left 58 cases green, because `NOW` is 09:00 UTC and the host and VM run at UTC+7. On a user's Mac at UTC+7 that swap files the report under the wrong day from 17:00 UTC, and a loop at 00:10 local writes the day before | `test_should_key_the_daily_review_on_the_local_day_when_utc_is_still_yesterday` runs the session at `TZ=Pacific/Kiritimati` (UTC+14) with a `now` of `2026-11-02T23:30Z`, asserts the local date is `2026-11-03`, and pins the key to it. The same swap now fails the case | `announce_daily_review_usecase.py:42`; `test_announce_daily_review_usecase.py:25-32`, `:166-180` |
| 1 | V2 | **Open, Low.** The two duplicate guards mask each other: deleting `:44-45` or `:51-52` alone leaves every case green; deleting both costs one case. So no case pins either line, and AC 1's "no second item" rests on the store's request-id index rather than on this code | Accepted as written: `AnnounceReleaseUseCase` has the same pair. Say so in the Implementation Notes, or drop `:51-52` | `announce_daily_review_usecase.py:44`, `:51`; `announce_release_usecase.py:77`, `:89` |
| 1 | V3 | **Closed in round 2.** AC 2 asks for "SM-1 to SM-10 with their targets". The section stated the range and never named a metric or a target, and no file the Operations Director can read in a product repo defines them — the ten sit only in the PRD. The `SM-1` case could not catch this either, because `SM-1` is a substring of `SM-10` | `## Daily review` now lists SM-1 to SM-10, each with its PRD §7 short name and target (three have a number, SM-3 and SM-6 say falling, the rest say "none fixed" because the PRD gives none). Ten new cases assert each metric line, three more assert the numeric targets. Deleting any one line fails its case | `skills/factory-operations-director/SKILL.md:171-189`; `test_operations_director_skill_daily.py:40-51`; `prd.md:473-484` |
| 1 | V4 | **Closed in round 2.** Two of the four AC 4 wordings were one sentence, so the case proved the same sentence twice | One explicit sentence, "The report writes no `message`, no Escalation, no Channel post and no GitHub text.", and a four-case test that fails when it is deleted | `test_operations_director_skill_daily.py:103-114`; `SKILL.md:202-205` |
| 1 | V5 | **Closed.** `TC-7.3-01` checked the second loop added no item but not that it rang no second bell, which the I/O matrix requires | The case copies the bell before and after the 130 s the two loops take, counts `[factory-wake id=` lines in both, and requires the same count; `bell-before [1-9]` stops a zero from passing as silence. The counting was run on a fixture: one ring reads `bell-still True`, a second `False` | `TC-7.3-01-…md:115-119`, `:128-136`, `:142-143` |
| 1 | V6 | **Closed.** `TC-7.3-02` proved the page and the refusal, and never read the day's logs for an Escalation, message, Channel post or GitHub write, which AC 4's runner half forbids | The case counts the four before the write and after it, parses each record line with `json.loads`, and requires each count unchanged; `quiet-controls` proves the same readers saw the day's `daily-review` item and a `gh` call. On a fixture, one new record of each kind flips exactly its own line to `False` | `TC-7.3-02-…md:49`, `:124-173`, `:228-279`, `:288-293` |
| 1 | V7 | **Open, design.** `modules.md` still places the use case in `clocks` on a `daily` timer with `PublishWikiCommand` | Propose a `bmad-correct-course` change for `:89`, `:100`, `:107`, `:237`, `:243-245`. Not edited here | `01-project-structure/modules.md:89`, `:100`, `:107`, `:237` |
| 1 | V8 | **Closed.** The gates row said 1050 files; the verifier measured 1051, because a file arrived after that run | The row above now reads 1051 with the note | `spec-7-3-daily-report.md:106` |
