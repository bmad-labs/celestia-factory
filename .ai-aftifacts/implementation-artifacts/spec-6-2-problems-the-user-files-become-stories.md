---
title: '6.2 Problems the User files become Stories'
type: 'feature'
created: '2026-11-06'
status: 'in-progress'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'dc1e91d'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
deferred:
  - summary: >-
      No `agent.issue.read` RPC: the DM cannot read an issue's body through the Factory.
    evidence: >-
      The DM needs the User's problem to ask the PO for a fix Story. `03-ingress-api/rpc/` lists no
      issue read entry, and the tier contract does not let the DM read the issue any other way. The
      `user-issue` item's summary carries the title and a body excerpt, and its `ref` is the issue URL,
      which is what the ask needs. Blocker: one new RPC entry in `03-ingress-api/` (tier: design).
      Severity: low; the excerpt is enough for the PO to write the Story, and the DM never closes the
      issue.
  - summary: >-
      The issue cursor is one global `issues_since` time, not one cursor per issue.
    evidence: >-
      `github-watch.json` holds one `issues_since`, and the read is `--limit 50`, so more than 50 new
      issues in one loop would move the cursor past the unread tail. The plan accepts the cap:
      `issues_since` and `watch_document` already exist for it. Blocker: one schema and rule change for
      a per-issue cursor or pagination (tier: code). Severity: low; 50 issues a minute is far beyond a
      single User.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** the User can only describe a problem; FR-14 asks the Factory to turn each issue the User
files against a Release into a Story that runs through the normal loop, so the User never drives the
fix. Nothing watches the User's issues today.

**Approach:** the `loop` GitHub watch reads the issues the User filed since its cursor and writes one
`inbox.item` (`user-issue`) to the DM; the DM asks the PO for one `kind: fix` Story, which the PO adds
by Plan PR inside the current work unit and the normal Lab loop runs. When that Story's merge lands,
the DM comments on the User's issue with what changed and how to check it, and leaves closing to the
User.

## Boundaries & Constraints

**Always:** one item per issue, keyed `runner:user-issue:<number>`, `ref` the issue URL, summary the
title plus a body excerpt that fits the 200-character cap; an issue whose body carries the Factory
marker `<!-- factory-agent=` is the Factory's own and writes no item; the cursor (`issues_since`) moves
after the write; a failed issue list keeps the cursor; the item's request id returns the item it
already wrote, so a second loop writes no second item; the fix Story title is
`fix: <issue title> (#<n>)`; the DM comments once on the issue and never closes it.

**Never:** no new record kind; no edit under `.ai-aftifacts/planning-artifacts/`; no `issue close` from
any Agent; no reworded `(#<n>)` suffix, because the DM recovers the issue number from the Story title;
no second GitHub call to read the issue body (the excerpt is what the item carries).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| NEW | one unmarked issue newer than the cursor | one `inbox.item` `user-issue` to the DM, one wake, cursor at the newest issue time | N/A |
| OLD | an issue at or before the cursor | nothing written | N/A |
| FACTORY | an issue whose body carries `<!-- factory-agent=` | nothing written, cursor still moves past it | N/A |
| REPEAT | the same loop runs twice | one item, one wake | N/A |
| TWO | two new issues | two items, two DM wakes, keys by number | N/A |
| LONG | a title and body longer than the cap | summary cut to 200 characters, one line | N/A |
| LIST_FAILS | `gh issue list` raises | cursor kept, no item | the error raises when nothing else read this loop |
| ENTRY_BROKEN | one entry has no number, URL, title or time | the other entries still read | the broken entry is skipped |
| APPEND_FAILS | the inbox append raises | cursor kept | the error raises; the next loop retries |
| WAKE_FAILS | the item is written, the wake fails | the item stays | one warning |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/types/github_objects.py` -- new `UserIssue`.
- `runtime/celestia/shared/domain/apis/github_api.py` -- `user_issues(login)`.
- `runtime/celestia/shared/api/impl/github_gh_api.py` -- the `gh issue list --author` read.
- `runtime/celestia/shared/domain/rules/github_watch.py` -- `USER_ISSUE`, `ISSUE_HINT`,
  `FACTORY_MARKER`, `new_issues`, `issue_item`, `last_issue_seen`.
- `runtime/celestia/modules/observing/usecases/watch_github_usecase.py` -- `_watch_issues` and the
  cursor in `_save`; the presenter names the first item's kind.
- `runtime/celestia/modules/observing/usecases/fakes.py` -- `FakeGitHub.user_issues`.
- `runtime/celestia/modules/github_writes/usecases/fakes.py` -- `user_issues` on the write tests' fake.
- `skills/factory-delivery-manager/SKILL.md` -- `## A problem the User filed`.
- `skills/factory-po/SKILL.md` -- the User's issue paragraph in `### Fix Stories first`.
- `tests/uat/harness/story-3-7/fake-gh.py` -- `issue list --author` with title, time and author.
- `tests/uat/testcases/TC-6.2-01…03`, `tests/uat/test-plan.md` -- the user-visible proof.

## Tasks & Acceptance

**Execution:**
- [x] Type, API and adapter: `UserIssue`, `user_issues(login)`, the `gh` read that skips a broken entry.
- [x] Rules and their tests: `new_issues`, `issue_item`, `last_issue_seen`, `ISSUE_HINT`.
- [x] The watch use case and its tests: `_watch_issues`, the cursor, a failed list.
- [x] The fake, the two skills and their tests.
- [x] The harness, the three UAT cases and the test plan rows.

**Acceptance Criteria:**
- Given a new repo issue with no Factory marker by `user_github_login`, when the loop polls, then one
  `inbox.item` (`user-issue`) waits for the DM and `issues_since` moves.
- Given the DM reads that item, then it asks the PO for a `fix` Story linked to the issue, and the PO
  adds it by Plan PR in the current work unit; the Story then runs through the normal loop.
- Given the fix Story merges, then the DM comments on the User's issue with what changed and how to
  check it, and closes nothing.

## Implementation Notes

- `UserIssue.excerpt` is the body's head, collapsed and cut to 140 characters. `github_gh_api` reads
  `--state open` and marks a body carrying the Factory marker `factory: true`; `new_issues` drops that
  flag from the items while `last_issue_seen` counts it, so the cursor passes a Factory issue instead of
  replaying it.
- The watch looks the issue item's request id up before it appends: the cursor at an issue's whole
  second lists the issue again, and an edited title or body would otherwise answer `CF104` every tick.
  The lookup returns the first item, so the edited issue writes nothing and the cursor still advances.
- The failure rule is the plan watch's rule: the cursor stays, and the error raises only when the whole
  loop read nothing (`read + silver_read + plan_read + issue_read == 0`).
- AC 3 triggers on the fix merge, which the DM reads as a `request-outcome` item. The issue number comes
  from the Story title's `(#<n>)` suffix; the Story id comes from the outcome record. No record kind
  carries the link, so the title is the link and its suffix is not reworded.
- `ObservePresenter.kind` is the item kind of the first record the loop wrote (`user-issue`,
  `user-review`, `user-reply`), and `user-reply` only when it wrote nothing: a caller reads what the
  loop found from one field.
- `issue_item` shares the 200-character summary between the hint and the excerpt: the excerpt gets
  `200 - len(hint) - 3`, and a title that would leave less than 20 characters is trimmed, so a long
  title never pushes the body out of the item.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `973 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4981 passed` (baseline 4946 plus 35 tests of this Story).
- `node --test "installer/**/test_*.mjs"` -- 36 tests, 36 pass, unchanged.

**Falsifiability:**
- `test_should_mark_an_issue_when_its_factory_marker_lies_past_the_excerpt` fails with
  `assert False is True` when `github_gh_api.user_issues` marks an issue on `_excerpt(body)` instead of
  the full `body`; restored, the 86 adapter tests pass. This is what keeps an AD-16 Release report, whose
  marker sits at the end, from becoming a `user-issue`.
- `test_should_write_no_second_item_when_the_user_edited_the_issue` fails with `CF104` at
  `jsonl_record_repository.py:78` when the pre-append `find_by_request_id` lookup is removed; restored,
  the 55 watch tests pass.
- `test_should_write_one_user_issue_item_and_move_the_cursor_when_the_user_files_an_issue` fails with
  `assert '2026-11-02T08:00:00Z' == '2026-11-02T08:30:00Z'` when `_watch_issues` returns `since` instead
  of `last_issue_seen(issues, since)`; restored, the same 55 tests pass.

**UAT:** three cases run on the Tart VM `factory-lab`; two legs are BLOCKED because the harness has no live Claude turn.

| Case | Result | Checks | Run |
| --- | --- | --- | --- |
| `TC-6.2-01` | PASS | item + cursor + author filter | `tests/uat/run/2026-11-06-05/` |
| `TC-6.2-02` | PASS (PO leg) / BLOCKED (DM ask) | plan + Plan PR | `tests/uat/run/2026-11-06-06/` |
| `TC-6.2-03` | PASS (acts) / BLOCKED (merge trigger) | one comment, no close | `tests/uat/run/2026-11-06-06/` |

The blocked legs are the DM's `SendMessage` ask in `TC-6.2-02` and the merge trigger in `TC-6.2-03`; both
need a live Claude turn, which the harness cannot provide.
