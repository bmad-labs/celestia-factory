---
title: 'Story 2.13: The User''s answers become Decision Records'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/decision.recorded.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/escalation.answered.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/inbox.item.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.decision.record.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/github-watch.schema.json'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
deferred:
  - summary: >-
      The watch reads only open Escalations. `github-watch.json` keeps `silver_prs` empty and writes
      `issues_since` without reading it: the `user-review` item for a waiting Silver PR and the `user-issue`
      item for a new User issue (D21, FR-14) have no writer yet.
    evidence: |-
      `01-project-structure/modules.md` `WatchGitHubUseCase` names all three kinds; the Story's acceptance
      criterion names the Escalation comments only, and `04-egress-api/github.md` "GitHub watch" ships one
      command per kind.
    location: runtime/celestia/modules/observing/usecases/watch_github_usecase.py
    severity: medium
  - summary: >-
      An `inbox.item` points at a User comment by its URL, while `inbox.item.md` describes `ref` as "Record id
      or path". A GitHub comment has no record id in this Factory, and copying its text into the item would
      break "points to the record; never copies it".
    evidence: |-
      `02-factory-records/inbox.item.md` "Fields" (`ref`); `github_watch.reply_item` writes
      `ref=<comment url>`, and `06-data-modeling/github-watch.schema.json` keeps no body either.
    location: runtime/celestia/shared/domain/rules/github_watch.py
    severity: low
  - summary: >-
      `escalation.answered`'s request id names the decision id (`<agent>:escalation-answer:<decision-id>`),
      not the issue number the record's example shows. Two answers to one Escalation are a correction flow,
      and an issue-keyed request id would refuse the second with `CF104`.
    evidence: |-
      `02-factory-records/escalation.answered.md` "Examples" (`delivery-manager:escalation-answer:57`);
      `escalations_from` keeps the last answer per `escalation_id`, so a second answer must be a new record.
    location: runtime/celestia/shared/domain/rules/escalation.py
    severity: low
  - summary: >-
      `decision.recorded` is written after its copy, while `modules.md` lists the record first. `copy_url` is
      a required field of `P_DECISION`, so the copy has to exist before the record; a crash between them is
      healed by the retry, which finds the copy by its outside-action key.
    evidence: |-
      `01-project-structure/modules.md` `RecordDecisionUseCase` ("Writes `decision.recorded`; posts its copy");
      `02-factory-records/P_DECISION.schema.json` requires `copy_url`.
    location: runtime/celestia/modules/help/usecases/record_decision_usecase.py
    severity: low
  - summary: >-
      The command's error table omits `CF102` for an Escalation id no record holds and `CF101` for a call with
      no issue and no PR for the copy; the runner answers both.
    evidence: |-
      `03-ingress-api/rpc/agent.decision.record.md` "Errors" lists CF207, CF101 (schema), CF104, CF501, CF301;
      the copy has nowhere to go without `post_on`, an Escalation or a PR.
    location: runtime/celestia/modules/help/usecases/record_decision_usecase.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** the User can answer an Escalation, but nothing reads the answer. The runner never polls the
issue comments, so a "yes" on GitHub reaches no Agent; no record holds what the User said; a linked
Escalation keeps its deadline clock running after the User answered; and no Role skill says that a message
from another Agent is not the User's approval.

**Approach:** a `shared/domain/rules/github_watch.py` for the cursor and the item, and a
`WatchGitHubUseCase` on the `loop` timer that polls `gh issue view --json comments` for every open
Escalation, writes one `user-reply` item per new User comment for the opener, rings it, and moves
`github-watch.json`. A `shared/domain/rules/decision.py` for the record fields, the copy and the retry
comparison, and a `RecordDecisionUseCase` behind `agent.decision.record` that posts the copy through
`GitHubApi`, appends `decision.recorded`, then `escalation.answered` for a linked Escalation. `GitHubApi`
gains one read, `issue_comments`. Every Role skill gains the section that only a Decision Record counts.

## Boundaries & Constraints

**Always:** the item's writer is the runner and its `to` is the opener's fixed id; the opener is rung after
the item is written; the cursor moves only after the items (`04-egress-api/github.md` "GitHub watch"). The
`decision.recorded` writer is the caller's bound fixed id (AD-2), never a field of the request; the copy
carries the header and the marker of `github_writes.body_for`, and its key is
`outside_action_key("decision", <issue or PR>, request_id)`, so a retry finds the copy (AD-16). Only the
comments of `user_github_login` count.

**Never:** a second `gh` adapter; a `gh` call before `CF207`, `CF104`, `CF102` or `CF101`; an item that
copies the comment's words; a wake before its item; a request id that a correction would collide with; edits
to `epics.md`, `sprint-status.yaml`, `designs/`, `_bmad/`, `.claude/skills/`, `.agents/skills/` or
`_input/`; a hand edit inside the generated command block of a Role skill.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| The User answers | one comment by `user_github_login` after the cursor | one `user-reply` item, one wake, the cursor at the comment time | — |
| The Factory's own copy | one comment by the App bot | nothing | — |
| A comment in the same second as the cursor | GitHub times are whole seconds | the comment is read again, its item is found by request id, nothing is written | — |
| A loop dies before its write | items written, cursor not | the next loop re-reads, writes no item, rings nobody | — |
| No cursor for an issue | a newly opened Escalation | every User comment of the issue is unread | — |
| An Escalation answered | `escalation.answered` on disk | no poll, no item | — |
| One issue unreadable | `gh` answers 404 or 5xx | the other issues are still polled | the first error when none read |
| The config does not load | a bad `factory.toml` | no poll, no item | logged as a warning |
| The cursor did not move | the same comments | no snapshot write, so no `archive/` growth | — |
| The Agent heard the User | on the issue, or in its tab | `decision.recorded` with the words, the where and the copy URL | — |
| A linked Escalation | `subject: escalation`, `escalation_id` | `escalation.answered` after the record, so the deadline stops | — |
| Same request id again | same fields | the first decision id and copy URL, no second comment | — |
| Same request id, other words | changed `user_words` | nothing written | `CF104` |
| No place for the copy | `blueprint-reading`, no `post_on` | nothing posted | `CF101` naming `post_on` |
| An Escalation id no record holds | a uuid7 | nothing posted | `CF102` |
| A shell outside a session | no registry pid | nothing | `CF207` |
| `gh` refused or slow | 401, rate limit, timeout | 2.11's answers, unchanged | `CF501`, `CF502` |

</intent-contract>

## Code Map

**New — domain**
- `shared/domain/rules/github_watch.py` — `WATCH`, `USER_REPLY`, `cursor`, `issues_since`,
  `watch_document`, `new_comments`, `last_seen`, `reply_item`.
- `shared/domain/rules/decision.py` — `DECISIONS_LOG`, `DECISION`, `copy_text`, `decision_fields`,
  `same_decision`, `LINK_FIELDS`, `COPY_TITLE`, `COPY_WHERE`.
- `shared/domain/types/github_objects.py:52` — `IssueComment` (`id`, `author`, `created_at`, `url`).

**New — `observing` module**
- `models/requests/watch_github_request.py`, `usecases/watch_github_usecase.py`.

**New — `help` module**
- `models/requests/record_decision_request.py`, `models/presenters/decision_presenter.py`,
  `usecases/record_decision_usecase.py`.

**Changed**
- `shared/domain/apis/github_api.py:48` — `issue_comments`.
- `shared/api/impl/github_gh_api.py:161` — `issue_comments`: `gh issue view <n> --json comments`; `:318`
  `_login`, `:324` `_moment`.
- `shared/domain/rules/escalation.py:144` — `answered_record`.
- `shared/domain/rules/github_writes.py:92` — `issue_or_pr_number`.
- `modules/observing/observing_module.py:18` — `timer_entries`, the `observing.watch-github` loop entry.
- `modules/help/help_controller.py:58` — `agent_decision_record`; `modules/help/help_module.py:17` — the
  `agent.decision.record` entry.
- `apps/runner_app.py:442`, `:458` — the watch on the timer, the decision use case on the controller.
- `skills/factory-*/SKILL.md` — `## Record the User's answer` (7), before `## Commit trailers`.

**New — tests**
- `shared/domain/rules/test_github_watch.py`, `shared/domain/rules/test_decision.py`,
  `modules/observing/usecases/test_watch_github_usecase.py`,
  `modules/help/usecases/test_record_decision_usecase.py`.
- `tests/uat/testcases/TC-2.13-01` … `TC-2.13-05`, the run in `tests/uat/run/2026-11-01-17/`.

**Read-only evidence**
- `modules/talk/usecases/post_to_channel_usecase.py:63` — the item-then-wake rule the watch follows.
- `modules/clocks/usecases/apply_escalation_deadlines_usecase.py` — the loop entry that reads, writes and
  rings in that order.
- `modules/help/usecases/open_escalation_usecase.py` — the key, the lookup and the record-after-write order.
- `modules/metering/usecases/sum_meters_usecase.py:216` — the snapshot write only when the document changed.

## Tasks & Acceptance

**Execution:**
- `shared/domain/types/github_objects.py`, `apis/github_api.py`, `api/impl/github_gh_api.py` — the read.
- `shared/domain/rules/github_watch.py`, `rules/decision.py`, `rules/escalation.py` — the shapes.
- `modules/observing/…` — the request, the use case, the loop entry.
- `modules/help/…` — the request, the presenter, the use case, the controller and module entries.
- `apps/runner_app.py` — the wiring.
- `skills/factory-*/SKILL.md` — the section; leave the generated block.
- Tests beside each subject, the UAT cases and this run.

**Acceptance Criteria:**
- Given open Escalations, when each loop polls their comments, then each new comment by
  `user_github_login` becomes one `inbox.item` (`user-reply`) for the opener, the opener is woken, and the
  cursor in `github-watch.json` moves; a lost loop re-reads from the same cursor and writes no duplicate.
- Given an Agent heard the User answer, when it runs `celestia decision record` with the question, the
  words and where they were said, then `decision.recorded` is appended to `.factory/decisions.jsonl` with
  the bound Agent id, the runner posts a copy on the related issue or PR, and a linked Escalation gets
  `escalation.answered`.
- Given a message between Agents that says "the User said yes", then it is not approval; only a
  `decision.recorded` counts, and every Role skill says so.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **The cursor shape.** `06-data-modeling/github-watch.schema.json` names it: `issues_since`,
   `escalations[].{issue, seen_until}`, `silver_prs[].{pr, seen_until}`, `updated_at`. This Story writes the
   Escalation list and keeps `silver_prs` empty; `issues_since` starts at the first watch.
2. **The first read of an issue.** No entry means no comment was read, so every User comment of that issue
   counts. Report only those at or after `opened_at` was the alternative, and it loses a comment that shares
   the record's second, which is exactly what the UAT hit.
3. **Same-second comments.** GitHub `createdAt` is whole seconds, so a comment may share the second of the
   cursor. It counts as new and the item's request id (`runner:user-reply:<comment id>`) makes the second
   read write nothing and ring nobody. That is also the lost-loop rule: the cursor is written after the
   items, so a loop that dies loses no comment.
4. **The item's `ref`.** A User comment has no record id, so the item points at its URL and its summary
   names the issue and the next command; the words stay on GitHub. Recorded as deferred against
   `inbox.item.md`'s "Record id or path".
5. **One wake per opener per loop.** A loop may raise several items for one Agent, and `celestia inbox`
   returns them all; the watch rings once, after the cursor is written.
6. **The copy comes first.** `copy_url` is required, so `gh issue comment` runs before `decision.recorded`;
   a retry finds the copy by `outside_action_key("decision", <number>, request_id)`, as an Escalation finds
   its issue.
7. **Where the copy goes.** `post_on`, else the Escalation's issue, else `pr`. A call that names none is
   `CF101` on `post_on`, because a Decision Record with no copy is one the User cannot correct.
8. **`escalation.answered`'s request id.** It names the decision id, not the issue: a correction by the User
   is a second decision, and an issue-keyed id would answer `CF104`.
9. **Who may record.** The design names no Role rule for `agent.decision.record`, and every Role hears the
   User in its own tab, so no extra rule is added; the record's `agent` is the bound id either way.
10. **The retry comparison.** `same_decision` leaves out `copy_url`, which is minted on GitHub, so a retry
    matches and only other words are `CF104`.
11. **A read that fails.** One unreadable issue is logged and skipped so it never hides the others; when
    every open Escalation fails, the timer's own health problem reports GitHub.
12. **The snapshot write.** The cursor is replaced only when a document other than `updated_at` changed,
    because every snapshot version is kept in `.factory/archive/`.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass
- `uv run --no-project tools/render_agent_commands.py --check` — expected: no drift

**UAT:** `tests/uat/testcases/TC-2.13-*.md`, run folder `tests/uat/run/2026-11-01-17`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 741 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 2187 passed in 12.33s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail
- `uv run --no-project tools/render_agent_commands.py --check`: exit 0, no output

**UAT (2026-11-01, `tests/uat/run/2026-11-01-17`):**
- TC-2.13-01 PASS: one `user-reply` item for the opener pointing at
  `…#issuecomment-2001`, the bot's comment wrote none, one bell line `w-1`, `github-watch.json` with its
  four fields and `seen_until` equal to the comment time, and the next loop grew neither count.
- TC-2.13-02 PASS: with the older cursor restored, the second loop left the item count at 1 and the bell at
  two lines, and the cursor moved again.
- TC-2.13-03 PASS: `gh issue comment 62 --body-file -` with the header, the words quoted first and the
  `decision:62:` marker; one `decision.recorded`, one `escalation.answered`; the retry did not grow the
  comment count and kept one record; a shell outside a session got `CF207`, exit 3.
- TC-2.13-04 PASS: `CF101` on `post_on`, `CF102`, `CF104`, each exit 2, and no comment on the `CF101` call.
- TC-2.13-05 PASS: the section in all seven skills, the approval sentence once in each, the renderer exit 0.

**Tests added (40 new test functions; the suite grew from 2147 to 2187 cases):**
- `shared/domain/rules/test_github_watch.py` (9): the cursor by issue, a document that does not read, the
  first `issues_since`, the four fields, only the User's comments, the same-second comment, an issue with no
  cursor, the kept cursor, the item's fields and pointer.
- `shared/domain/rules/test_decision.py` (5): the fields with and without links, the copy's order, the retry
  that differs only in `copy_url`, another Agent and other words.
- `modules/observing/usecases/test_watch_github_usecase.py` (11): the item and the wake, the document
  against the design schema, the lost loop, the saved cursor, the bot's comment, an answered Escalation, a
  config that does not load, the dropped entry, the quiet snapshot, the error when nothing read, one issue
  that fails while another answers.
- `modules/help/usecases/test_record_decision_usecase.py` (10): the copy and the record, the answered link,
  the retry, the found copy, `CF104`, `CF207`, `CF102`, `CF101`, the Silver PR, `post_on`.
- `shared/domain/rules/test_github_writes.py` (1): the number of an issue or PR URL.
- `shared/api/impl/test_github_gh_api.py` (1): `issue_comments` with its author, time and URL.
- `modules/help/test_help_controller.py` (2) and `test_help_module.py` (1, renamed): the method, its refusal
  and the five-method list.
- `apps/test_runner_app.py` (1 new, 4 updated): `agent.decision.record` over the socket, and the loop's
  entries.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the leader
reviews the diff and commits.

Summary: the runner's `loop` now reads the User's comments on every open Escalation and turns each one into
one `user-reply` item for the opener, rings it, and moves the `github-watch.json` cursor; a loop that dies
before its write loses nothing and repeats nothing. Any Role that hears the User answer records it with
`celestia decision record`, which writes `decision.recorded`, posts a copy the User can correct, and marks a
linked Escalation answered; every Role skill says that only a Decision Record counts.

Files changed:
- `runtime/celestia/shared/domain/{types,apis,rules}/…` — the comment type, the port, the two rule modules,
  `answered_record`, `issue_or_pr_number`.
- `runtime/celestia/shared/api/impl/github_gh_api.py` — `issue_comments`.
- `runtime/celestia/modules/observing/…` — the request, the use case, the loop entry.
- `runtime/celestia/modules/help/…` — the request, the presenter, the use case, the controller and module.
- `runtime/celestia/apps/runner_app.py` — the wiring.
- `skills/factory-*/SKILL.md` (7) — `## Record the User's answer`.
- `runtime/celestia/**/test_*.py` — 40 new test functions; `tests/uat/` — five cases, the plan rows, the run
  in `2026-11-01-17`.

Review findings: no review subagent is available in this harness, so the pass is a self-review; the smells
read on the diff are in the Review Triage Log.

Residual risks: the watch covers Escalations only, so a Silver PR review and a new User issue raise no item
yet (deferred, medium); an item points at a comment by URL where `inbox.item.md` says record id or path
(deferred, low); `escalation.answered`'s request id follows the decision id, not the example's issue number
(deferred, low); the copy precedes the record, the reverse of `modules.md`'s list, because `copy_url` is
required (deferred, low); the command's error table omits `CF102` and the `CF101` on `post_on` (deferred,
low).

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 6 findings — high 0, medium 0, low 4, false 0, maybe-false 1, accepted 5
- findings:
  - `[accepted]` **Long Method:** `WatchGitHubUseCase.execute` is 35 lines: the poll, the per-issue failure
    count and the wake loop read as one pass over the open Escalations, and each helper it calls is named
    for one step; splitting it would hide the order the lost-loop rule depends on.
  - `[accepted]` **Duplicated Code:** `new_comments` and `last_seen` each name the same "the User wrote it"
    rule once, and `reply_item` is the one place the item's request id is built; the second copy of that id
    a caller would need does not exist.
  - `[accepted]` **Primitive Obsession:** the cursor stays `dict[int, datetime]` and the document stays
    `dict[str, Any]`, like every other snapshot reader; the design's JSON schema is the closed set, and the
    observer test validates the written document against it.
  - `[accepted]` **Feature Envy:** `_copy_target` reads `request.post_on`, `request.pr` and the Escalation's
    issue to pick one number. The three live on the request and the entity, and the rule belongs to the use
    case that owns both.
  - `[accepted]` **Data Clumps:** `issue` plus `comment` plus `opener` in `reply_item` are the item's whole
    content, and the call site holds all three already; a parameter object would rename the fields the
    design already names.
  - `[maybe-false]` **Shotgun Surgery:** the seven Role skills change together with the renderer untouched.
    The block is generated and the prose is not, so one sentence in seven files is the shape D19 gives a
    shared rule; the renderer's `--check` stays clean.
