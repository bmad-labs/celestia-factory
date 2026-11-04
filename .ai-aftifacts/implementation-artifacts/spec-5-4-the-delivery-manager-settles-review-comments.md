---
title: '5.4 The Delivery Manager settles review comments'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '8048b0e'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.comment.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/review.verdict.md'
deferred:
  - summary: >-
      The DM cannot hear a thread answer: no watch turns a new review-comment reply into a DM inbox item,
      and `review_comments` is runner-internal. AC 2's reply and AC 4's ten-exchange count are therefore
      half-served until a reply reaches the DM.
    evidence: >-
      `review_comments` is a `GitHubApi` read the runner calls for one review (`github_api.py:102`), and
      `WatchGitHubUseCase` polls `pulls/<n>/comments` (issue comments) and reviews, never a reply in a
      review thread; no `inbox.item` kind names a review reply. Blocker:
      `02-factory-records/P_INBOX_ITEM.schema.json` needs a reply kind and `04-egress-api/github.md:45`
      needs the Story-PR scope. Severity: high.
  - summary: >-
      No record holds that every review thread of a PR is agreed, so "a PR with any thread not yet agreed
      does not get a grade" is the DM's reading of the thread text, and Story 5.6's `request grade` cannot
      check it.
    evidence: >-
      `02-factory-records/_catalog.json` holds 33 kinds and none is a thread or its answer; `P_VERDICT` carries
      the findings and no per-thread state; `epics.md:1577` makes "every thread is agreed" a precondition of
      the grade. Blocker: `02-factory-records/_catalog.json` must add a thread-agreement kind, or `epics.md`
      Story 5.6 must read the threads from GitHub itself. Severity: high.
  - summary: >-
      The DM learns of a verdict through an `inbox.item` of `item: verdict`, and no design row names the use
      case that writes it or what its `ref` holds.
    evidence: >-
      `02-factory-records/P_INBOX_ITEM.schema.json:17-35` already lists `verdict` in the enum and
      `review.verdict.md:12` says "Read by: the DM (inbox)", but `01-project-structure/modules.md:285` gives
      `SubmitVerdictUseCase` only the review and the file. Story 5.3 wrote neither. Blocker:
      `02-factory-records/review.verdict.md` "Read by", one clause that names the item and its `ref`.
      Severity: medium.
  - summary: >-
      A review GitHub refused with `HTTP 422` has no inline thread at all (Story 5.3 demoted every comment to
      a PR comment), so those findings are answered as PR comments, and no design row says so.
    evidence: >-
      `04-egress-api/github.md:32` gives the reply a review-comment id, `:85` the one retry that moves them,
      and `epics.md:1549` assumes a thread exists. Blocker: `01-project-structure/modules.md`, one clause on
      the demoted case. Severity: low.
  - summary: >-
      The DM's Story Handover Note is written to the DM's own log, and a Dev Agent's boot read reads its own,
      so the fix list reaches the Lab only when the Dev reads another Agent's note.
    evidence: >-
      `WriteHandoverUseCase` writes `record_source("handover", agent_id=<caller>)`, and
      `03-ingress-api/rpc/agent.handover.write.md:7` says "your next session reads it first". Story 4.8's
      skill wrote the fix list there and stated the fresh Dev reads it at boot; that read names no Agent.
      This Story gives the Dev one `--agent-id delivery-manager` read. Blocker:
      `03-ingress-api/rpc/agent.handover.write.md` must say a Role may read another Role's note for its
      Story, or the fix list needs a record of its own. Severity: medium.
  - summary: >-
      D12's read half is not built: no Agent session carries `GH_TOKEN` and `secrets/` is denied to every
      Role but the App Validator, so no Agent can run a `gh` read today.
    evidence: >-
      `designs/README.md:221` says agents read GitHub with `gh` and the token from `secrets/app-token`;
      `session_environment.py:36-40` drops every secret-looking name and `render_settings.py:60-67` denies
      `secrets/` to the other Roles, so 5.4 reads the thread from the record. Blocker: `designs/README.md`
      D12 and AD-22 must agree, one sentence each. Severity: medium.
  - summary: >-
      No total cap across threads is enforced: the per-thread 10 is text only, and nothing counts
      exchanges of any thread.
    evidence: >-
      `DISAGREEMENT_EXCHANGE_CAP` is a constant with no consumer (`timings.py:7`), and no record stores a
      thread or an exchange count. Blocker: a thread record or a GitHub thread read. Severity: low.
  - summary: >-
      A Lab destroyed while its fix list waits is not caught: the claim's `_check_lab` compares Lab ids and
      never checks that the Lab still exists.
    evidence: >-
      `SetRunStateUseCase._check_lab` (`set_run_state_usecase.py`) compares the run's `lab_id` with the
      request's and reads no Lab record, so a claim after `lab-destroy` is accepted. Blocker: the lab
      registry read in `delivery`. Severity: medium.
  - summary: >-
      `01-project-structure/shared-domain.md:123` still names no `review_comments` row, so the interface
      table does not carry the read this Story widens.
    evidence: >-
      `github_api.py:102` and `04-egress-api/github.md:31` carry the call; the interface table omits it.
      Story 5.3 carries the same deferral for `check_runs`, `find_review` and `create_review`. Blocker: the
      design package. Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 5.3 posts one review with one inline comment per finding and writes
`reviews/<pr>/<sha>.json`, and nothing tells the Delivery Manager that a verdict waits: the `verdict` inbox
kind exists (`P_INBOX_ITEM.schema.json:26`) and nobody writes it. The verdict file also holds no comment id,
so the DM can neither reply in a finding's own thread nor send the Lab a fix list that names one, and no
skill text says who settles a finding, when a grade may be asked for, or when talk is over (FR-10).

**Approach:** the runner tells the DM a verdict waits, one `inbox.item` of `verdict` pointing at the file,
and the file names each finding's own comment id so both Agents answer in the right thread with the
`in_reply_to` field `agent.comment` already has. The DM skill then owns the judgement: agree and send one
fix list, ask in the thread, hold the grade until every thread agrees, and escalate at ten exchanges. The
`reviewing → claimed` move stays the one that spends a Review Cycle.

## Boundaries & Constraints

**Always:** one `inbox.item` per written verdict, `item: verdict`, `to: delivery-manager`, `ref` the verdict
path, written after the file and followed by one `WakeAgentCommand`; every lined finding carries the id of
its own inline comment; a finding with no line carries none; a verdict whose finding has no `comment_id` --
an older file, or a review whose comment did not read -- is still written and answered, the defect carried by
the DM's PR-level fallback, never by a refusal; the reply is `celestia comment` with `in_reply_to` in the
thread and without it at PR level; `reviewing → claimed` is the only move that spends a Review Cycle and
nothing resets a counter; the escalation quotes the code inline; `shared/domain/` stays standard library only.

**Never:** no change to `Review`/`NewReview`, to `agent.comment`'s contract or to `PostCommentUseCase`; no
new `CF<NNN>`; no new record kind; no GitHub approval; no edit to `review.verdict`'s other fields; no
second verdict item for one file; no grade request while a thread is open.

**Design change, tier: contract.** AC 2 needs a thread id per finding, and the record cannot answer it:
`02-factory-records/P_VERDICT.schema.json:32-72` lists the finding's fields with
`additionalProperties: false`, `:71`, and `review.verdict.md:31-37` has the matching rows. The change is one
optional integer, `findings[].comment_id`, plus one row each; `01-project-structure/shared-domain.md` needs
`review_comments`'s wider answer. This Story may not edit the design package: the User approves it through
`bmad-correct-course` before the code task lands.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| VERDICT_ITEM | a new verdict file | one `inbox.item` `verdict` to the DM, `ref` `reviews/<pr>/<sha>.json`, then one wake | a failed wake keeps the item; the tick rings it again |
| APPROVE_ITEM | `approve`, no finding | the same one item, naming the verdict and 0 findings | N/A |
| ITEM_ONCE | a retry of the same call | the file's answer and no second item | N/A |
| THREAD_ID | two findings with a line | each `findings[]` entry holds the `id` of its own inline comment | N/A |
| NO_LINE_ID | one finding with no line | that entry holds no `comment_id` | N/A |
| ITEM_ON_FILE_ANSWER | the file exists with this input | the file's answer; a missing `verdict` item is written and woken, an existing one is not; no write to GitHub | N/A |
| NO_ID | the call's review answers no comment id | the file and the item are still written; the DM's PR-level fallback answers that finding | never `CF502` for the missing id alone |
| THREAD_READ_FAILED | the review's comments do not read after the post | no file is written; the retry adopts the review and writes it | `CF502` with GitHub's reason |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/apis/github_api.py:102-108` -- `review_comments` answers
  `(path, line, body)`; widen to `(id, path, line, body)`, the id 5.4 needs.
- `runtime/celestia/shared/api/impl/github_gh_api.py:278-287` -- the one adapter: add
  `_integer(entry, "id")`; the path and `_anchor_line` stay.
- `runtime/celestia/shared/domain/rules/review_verdict.py:42-50,108-110` -- `Finding.recorded` gains the
  optional `comment_id`; `verdict_path` is the item's `ref`; add `VERDICT_ITEM`, `verdict_item_summary`,
  `verdict_item_request_id` beside `comment_key`.
- `runtime/celestia/modules/story/usecases/submit_verdict_usecase.py:73-95,234-251` -- `_post`, then read
  the review's comments, then `_write` with their ids, then one item and one wake.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:257-273` -- `_ring` is the shape
  the verdict item copies: `Record.create(RUNNER, ITEM, ...)`, `inbox_log(DM)`, then `WakeAgentCommand`.
- `runtime/celestia/shared/domain/rules/inbox.py:19-27` -- `inbox_log` and `notice`.
- `runtime/celestia/apps/runner_app.py:623-636` -- `bus` is in scope; pass it to `SubmitVerdictUseCase`.
- `runtime/celestia/shared/domain/entities/run.py:43-46` -- `REVIEW_CYCLE_MOVES` already counts
  `reviewing → claimed`; change nothing.
- `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:137-142` -- a claim needs `--lab-id`.
- `runtime/celestia/shared/domain/constants/timings.py:7` -- `DISAGREEMENT_EXCHANGE_CAP = 10`, no consumer.
- `runtime/celestia/modules/reading/usecases/tail_records_usecase.py:18-27` -- `records tail` reads another
  Agent's file when `agent_id` names it; `runtime/celestia/modules/reading/usecases/show_record_usecase.py`
  serves the verdict through `--path` (`agent.records.show.md:7`).
- `skills/factory-delivery-manager/SKILL.md:108-137,139-155` -- `## Loop a failed Story` and `## Park a
  waiting Story`; the new `## Settle review comments` goes between them.
- `skills/factory-review-lead/SKILL.md:91-113` -- `## Post the verdict`; the new `## Answer in the thread`
  follows it.
- `skills/factory-dev/SKILL.md:15-29` -- `## Boot` step 1, where the DM's fix list is read.
- `runtime/celestia/shared/files/repositories/test_review_lead_skill_verdict.py:26-73` and
  `test_delivery_manager_skill_loop.py:103-127` -- the two wording-test shapes to copy.

## Tasks & Acceptance

**Execution:**
- [x] Design change, tier **contract**, approved by the User on 2026-11-05: the correct-course proposal
  `.ai-aftifacts/implementation-artifacts/sprint-change-proposal-2026-11-05-verdict-comment-id.md` and its
  source edit land before the use case task -- `02-factory-records/P_VERDICT.schema.json` gains an optional
  `findings[].comment_id` (integer, `minimum: 1`), `review.verdict.md:31-37` its row, and
  `01-project-structure/shared-domain.md` names `review_comments`'s wider answer -- the AC 2 thread id has
  no other carrier the DM can read.
- [x] `runtime/celestia/shared/domain/apis/github_api.py` -- `review_comments` answers
  `(id, path, line, body)` -- the interface the use case fakes.
- [x] `runtime/celestia/shared/api/impl/github_gh_api.py` -- the id from GitHub's answer -- the one place
  `gh` runs.
- [x] `runtime/celestia/shared/domain/rules/review_verdict.py` -- `comment_id` on a recorded finding, and the
  item's kind, summary and request id -- one pure place for the strings the call writes.
- [x] `runtime/celestia/modules/story/usecases/submit_verdict_usecase.py` and
  `runtime/celestia/apps/runner_app.py` -- read the review's comments after the post, give each lined finding
  its id, then write one item and wake the DM -- AC 1's trigger and AC 2's id.
- [x] `runtime/celestia/shared/domain/rules/test_review_verdict.py` -- the stored finding with and without
  an id, the item summary for both verdicts, the request id -- the rule rows.
- [x] `runtime/celestia/modules/story/usecases/test_submit_verdict_usecase.py` -- every matrix row, the two
  golden files with their `comment_id`s, and one item with its wake -- the whole behaviour, `NO_ID` included:
  a review that answers no id still writes the file and the item and answers `ok`.
- [x] `runtime/celestia/shared/api/impl/test_github_gh_api.py` and `apps/test_runner_app.py` -- the id the
  adapter reads, and the DM item the bound call writes.
- [x] `skills/factory-delivery-manager/SKILL.md` -- `## Settle review comments`: a `verdict` item means read
  the file at its `ref` with `celestia records show` `--path`; `approve` needs no fix list; an agreed
  `send-back` writes one fix list with `celestia handover write` `--scope story` naming every finding that
  stands and its number, file and line, then claims `to: claimed` with `--lab-id`, and that move spends one
  Review Cycle and is never made twice for one verdict; a finding you question is one `celestia comment`
  `--in-reply-to` reply in its own thread, then one `SendMessage` to the Review Lead naming the PR, the SHA
  and the finding number, with `celestia contacts set` first; a finding with no `comment_id` -- an older
  verdict, or a review whose comment the runner could not name -- is answered at PR level as one `celestia
  comment` with no `--in-reply-to`, naming the finding's number and its `path:line` so the Review Lead knows
  which one; no `celestia request` `grade` while one thread is not agreed; ten
  exchanges, or both sides agreeing that talk will not help, raise one `decision` Escalation whose `context`
  quotes the code inline in a fenced block and gives both views; never edit a verdict.
- [x] `skills/factory-review-lead/SKILL.md` -- `## Answer in the thread`: reply in the finding's own thread
  with `in_reply_to` from the verdict file, one point per comment, say whether the finding stands and quote
  its `cites`; a posted verdict never changes, so a withdrawn finding is said plainly and the DM sends what
  stands; never open a new PR comment where a thread exists.
- [x] `skills/factory-dev/SKILL.md` -- `## Boot` step 1 gains the read of the DM's note for a Story that came
  back: `celestia records tail` `--record handover` `--agent-id delivery-manager` `--n 5`, newest note whose
  `story_id` is yours -- the Lab must receive the fix list (AC 1).
- [x] `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_settle.py` and
  `test_review_lead_skill_thread.py` -- NEW: one assertion per clause above, the no-`comment_id` fallback and
  its `path:line`, each section's place, and the ten from `DISAGREEMENT_EXCHANGE_CAP` -- a model-driven step
  needs a text test.
- [x] `runtime/celestia/shared/files/repositories/test_dev_skill_boot.py` -- EDIT: the DM-note read.
- [x] `tests/uat/testcases/TC-5.4-*.md` and `tests/uat/test-plan.md` -- NEW: the four cases below.

**Acceptance Criteria:**
- Given a `send-back` verdict the DM agrees with, then one fix list naming every finding that stands reaches
  the Story's Handover Note, the Lab reads it at boot, and one claim records `review_cycle` +1 with no loop.
- Given a finding the DM questions, then `celestia comment` posts one reply on that finding's `comment_id`,
  and the Review Lead answers in the same thread with the id the verdict file holds; a finding whose
  `comment_id` is absent is answered at PR level naming its number and its `path:line`.
- Given any thread of a PR not yet agreed, then the DM sends no `request grade`.
- Given ten exchanges in one thread, or both sides agreeing that more talk will not help, then one
  `decision` Escalation carries both views with the code quoted inline.
- Given the runner writes a verdict, then the DM gets exactly one `verdict` item and one wake, and a retried
  call writes none.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

**Code or skill text.** Code owns what the model cannot know or must not be trusted with: the item and its
wake (AC 1's trigger, AC 5's "exactly one"), the thread id (AC 2's `in_reply_to`), and the counter (already
built). The skill owns judgement: agreement, which findings stand, whether a thread is agreed, and when ten
exchanges are spent (AC 1, 3, 4).

**Why the record carries the id, and not `gh`.** No Agent command answers a PR's review comments: the
method is a `GitHubApi` one the runner calls (`github_api.py:102`), and an Agent's `gh` carries no token
(`session_environment.py:36-40` drops every secret-looking name; `render_settings.py:60-67` denies
`secrets/`). So option (a) of the Story's brief has no carrier today, and the last `deferred:` entry is the
design conflict behind it. The runner already reads those comments after every post, in `_complete`; the id
is the one field it throws away, so taking it costs one tuple member and one optional record field.

**Order: post, read, write, comment.** Story 5.3 wrote the file before any PR comment so a failed comment
post kept the file. The ids come before the file now, so a failed *read* answers `CF502` with no file, and
the retry adopts the review by `commit_id` and body and writes the file then. The PR comments still come
last, so their failure still finds the file in place.

**A missing id never refuses the call.** The field is optional because a verdict file written before it
exists has none and a review answer may name no comment. A verdict the Review Lead posted is a fact even
then, so the file and the item are written and the DM answers at PR level, naming the finding's number and
its `path:line`. The defect costs one thread, never a verdict.

**The item is keyed by the verdict and the call, in a bounded key.** The key is
`runner:verdict:<sha12>:<digest16>`, where the digest is the first 16 hex of a SHA-256 over the Story, PR,
SHA, verdict and `request_id`. The readable prefix stays short and the whole key stays far under the
schema's 128-character `requestId` cap, which a long Story id plus a 128-character caller id would
otherwise overrun after the review and file exist. A retry that adopts the review finds the same key, so it
rings once; a verdict file deleted and re-issued under a new `request_id` gets a different digest and rings
again. A file answer checks the DM's inbox for that key: when the item is missing, a cut between the file
and its item is repaired there; when it exists, the stored verdict rings nothing.

**Ten exchanges is a constant, not a record.** `DISAGREEMENT_EXCHANGE_CAP` has no consumer, exactly as
`LAB_LOOP_CAP` had none before Story 4.8; the skill states the number and its test reads the constant, so
drift fails a test. Counting exchanges is the model's reading of the thread: nothing stores a thread.

## Verification

**Commands (run after the last task, from the repo root):**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `938 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4301 passed in 124.31s`; baseline was 4223, so 78 new tests, no failure.
- `node --test "installer/**/test_*.mjs"` -- `tests 36`, `pass 36`, `fail 0`.

**What runs, and what is only text:**
- Runs: the verdict item and its wake, the ids in the file, the `CF502` of a failed read, the file
  answer's repair of a missing item, a failed wake that keeps the item, and a review comment with no id --
  `test_submit_verdict_usecase.py`; the adapter's id and its absence -- `test_github_gh_api.py`; the bound
  call -- `test_runner_app.py`.
- Text only: the DM's four judgements, its no-`comment_id` fallback, the Review Lead's answer and the Dev's
  read -- the three skill tests.
- Not covered: a thread whose root comment a person deleted (GitHub answers `404`, the reply is `CF502`),
  and the demoted-review case (the third `deferred:` entry).

### UAT

Run `tests/uat/run/2026-11-05-06/` on the VM `factory-lab`, headless: 4 PASS, 0 FAIL, 0 BLOCKED; 34 of
34 assertions passed. No product defect. No real Claude Code turn ran and no real GitHub, product repo or
User keychain was touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-5.4-01 | PASS | `tests/uat/run/2026-11-05-06/` | The verdict answered `ok` with `verdict_path reviews/42/<sha>.json`; the DM inbox held one `verdict` item whose `ref` is that path, the bell one wake, and the claim moved `reviewing → claimed` in `lab-1` with `cycles 1 0` (11/11) |
| TC-5.4-02 | PASS | `tests/uat/run/2026-11-05-06/` | The Dev's `celestia records tail --record handover --agent-id delivery-manager --n 5` answered one `story 4-2 handover.written` note naming both findings with number, file and line (7/7) |
| TC-5.4-03 | PASS | `tests/uat/run/2026-11-05-06/` | `celestia comment --in-reply-to 1001` answered `comment id 3001`, logged one `POST repos/acme/uat37/pulls/42/comments/1001/replies` and no issue comment, body starting `**[Nahida · Delivery Manager]**` (8/8) |
| TC-5.4-04 | PASS | `tests/uat/run/2026-11-05-06/` | The file held `first id 1001` and `second id absent`; the comment with no `in_reply_to` logged one `issue comment 42` and no `/replies`, naming `Finding 2` and `src/auth/lock.py:7` (8/8) |

Run `tests/uat/run/2026-11-05-05/` ran the same four cases first: 1 PASS, 3 FAIL, and all three failures
sat in the case material, not the product — a `json.loads` on a path plus a flat-record read (TC-5.4-01),
a guessed `handover` kind where the catalog holds `handover.written` (TC-5.4-02), and a body-prefix guess
that missed the design's `**[Nahida · Delivery Manager]**` header (TC-5.4-03). Run 2026-11-05-06 repeats
none of them.

**AC coverage:** AC 1 by TC-5.4-01 and TC-5.4-02; AC 5 by TC-5.4-01 for one item and one wake, and by
`test_submit_verdict_usecase.py` for a retried call that writes no second item; AC 2 by TC-5.4-03 for a
finding with a `comment_id` and by TC-5.4-04 for one without. AC 3 and AC 4 have text proof only: "no grade
while a thread is open" and the ten-exchange Escalation are the skill tests
(`test_delivery_manager_skill_settle.py`), because no record carries thread agreement. AC 2's second half
— the Review Lead's answer in the same thread — is text only too (`test_review_lead_skill_thread.py`).

**Gap:** the reply intake is the first `deferred:` entry: no watch turns a thread answer into a DM inbox
item, so AC 2 and AC 4 are half-served until it lands.

## Deferred

The `deferred:` frontmatter now opens with the reply gap: the DM cannot hear a thread answer, so AC 2's
reply and AC 4's cap are half-served until it lands -- the code writes the id and the skill names the call,
but no answer reaches the DM. The next five items are the Story's original deferrals -- AC 3's thread
agreement is the first of them -- followed by the missing total cap, the destroyed-Lab claim, and the
`shared-domain` row. Each names its `Blocker:`. The build mirrors them into
`.ai-aftifacts/implementation-artifacts/deferred-work.md`. The second `deferred:` entry of
`spec-5-3-one-verdict-one-inline-comment-per-finding.md` (`deferred-work.md:347-349`) is now worked around,
not fixed: the DM reads the thread from `comment_id`, so the entry narrows to "the record owes the id that
Story 5.4 now writes".

## UAT cases

Every case is settled from a record, a file or the Story 3.7 `gh` stand-in; no case needs `cua-vm`.

- `tests/uat/testcases/TC-5.4-01-a-send-back-wakes-the-dm-and-spends-one-review-cycle.md` -- Given a `send-back` verdict, then the DM's inbox holds one `verdict` item whose `ref` is `reviews/42/<sha>.json`, and the DM's claim writes one `run.state-changed` with `review_cycle: 1` and `lab_loop` unchanged.
- `tests/uat/testcases/TC-5.4-02-the-fix-list-reaches-the-lab.md` -- Given the DM's `handover write --scope story` with every finding, then the note a Lab Agent reads at `--agent-id delivery-manager --n 5` names each finding and its `story_id`.
- `tests/uat/testcases/TC-5.4-03-a-reply-lands-in-the-findings-own-thread.md` -- Given a verdict file whose finding 1 holds `comment_id: 1001`, then `celestia comment --in-reply-to 1001` logs exactly one `POST repos/.../pulls/42/comments/1001/replies` and answers the new comment id.
- `tests/uat/testcases/TC-5.4-04-a-finding-with-no-thread-is-answered-at-pr-level.md` -- Given a verdict file whose finding holds no `comment_id`, then the DM's `celestia comment` with no `in_reply_to` logs one `issue comment 42` naming the finding's number and `path:line`.
