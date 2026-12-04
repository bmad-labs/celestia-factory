# Plan — Story 9.11: The User's words reach the Agent

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** What the User writes on GitHub reaches the Agent that acts on it, and every question to the User
goes to GitHub, the only place the two meet (CAP-11, `SPEC.md:147-155`; `epics.md:2461-2480`; findings J5,
J6, J8, J24; RD-6).

**Done.** Each of the four criteria has a test that fails before the change; the four gates pass; three
design clauses (G1, G3, G4) are approved before their code is written.

## Current state

- The five item builders write `ref` + a 200-character `summary` and no `text`:
  `github_watch.py:183-196` (`reply_item`), `:198-207` (`plan_reply_item`), `:209-222` (`review_item`),
  `:224-234` (`silver_comment_item`), `:248-266` (`issue_item`). `P_INBOX_ITEM` already allows `text`
  (max 4000, `003bdec`), and the repository validates every record against it
  (`jsonl_record_repository.py:66,132`), so a longer string is refused at write time.
- The watch keeps no comment or review body on purpose: `github_objects.py:135-146` (`IssueComment`, "the
  watch keeps no body") and `:148-158` (`PullReview`). The adapters read only `url`/author/`createdAt`
  (`github_gh_api.py:179-189`, `:258-268`, `:270-...`), although `gh` already returns `body` in both reads.
- `AskUserQuestion` is not handled: `check_tool_use_usecase.py:50-61` checks write, holdout and `gh` only
  and allows everything else. The design already names the deny (`hooks.md:33`, `CF208` in
  `error-codes.md:25`); `render_settings.HOOK_PINS` (`:24`) already pins `PreToolUse` in every template.
- The Silver ask quotes the diff on the PR (`execute_request_usecase.py:547-570`) but its Escalation does
  not: `_escalate_silver` (`:572-591`) writes `flag at path` and the generic line "Read every flag; approve
  only when its risk is acceptable" — exactly what J24 recorded (issue #44).
- The PO is taught to ask in its own pane (`skills/factory-po/SKILL.md:32,73,394,435,449,500`); RD-6
  withdraws that rule.

## Gaps (flag, do not invent)

**G1 — the inbox answer cannot carry `text`.** `03-ingress-api/rpc/agent.inbox.schema.json` item object is
`additionalProperties: false` with `id`, `time`, `item`, `ref`, `summary`, and `agent.inbox.md` result table
lists the same five. `InboxItem.of` (`inbox_presenter.py:19-28`) copies those five, and D10 makes the answer
a pointer. A `text` on the record with no `text` in the answer leaves the Agent blind, which is J5.
Recommendation: add optional `text` to that item in the md and the schema, and to `InboxItem`; contract
tier. **Correct-course before the presenter half of AC1.**

**G2 — the watch reads no body.** Not a blocker: `gh pr view --json comments,reviews` and `gh issue view
--json comments` already return `body`, so the fix parses a field already fetched. `github_objects.py:138`
("the watch keeps no body") and the `github.md` reads column must be corrected; tier detail. Note it in the
same clause list; no contract change.

**G3 — `pr open` cannot draft or assign.** `04-egress-api/github.md:57-63` lists only `--title`, `--head`,
`--base` and the body; `agent.pr.open.md:20-24` has `kind`, `branch`, `title`, `summary`, `body`;
`NewPullRequest` (`github_objects.py:8-14`) has no draft or assignee, and `open_pr` builds no `--draft` or
`--assignee`. RD-6 needs both. Recommendation: add `draft` (boolean) and `assignee` (the User's login, set
by the runner, never chosen by the Agent) to the egress row, the request schema and the type; contract
tier. **Correct-course and the User's approval before AC3 code.**

**G4 — the `CF208` deny has no `guard.alert` rule.** `P_ALERT.schema.json` closes `rule` to
`protected-path`, `holdout-read`, `gh-write`, `not-factory-session`, `runtime-mismatch`; `hooks.md:33` says
the hook "reports each deny". Recommendation: deny with `CF208` and write no `guard.alert` until a
`pane-question` rule is added (contract tier), so the Story is not blocked on an alert value nobody reads.
Say so in the Story record.

## Files

| File | Change |
| --- | --- |
| `shared/domain/types/github_objects.py` | `IssueComment.body` and `PullReview.body` (G2). |
| `shared/api/impl/github_gh_api.py` | Parse `body` at `:179-189`, `:258-268` and the reviews read. |
| `shared/domain/rules/github_watch.py` | A `user_words(text)` cap at 4000 beside `summary`; `text` on the five builders. |
| `modules/talk/models/presenters/inbox_presenter.py` | `InboxItem.text: str \| None`, on the answer (G1). |
| `modules/guarding/usecases/check_tool_use_usecase.py` | `AskUserQuestion` → `HookDecisionResponse.denied(ErrorCode.PANE_QUESTION_DENIED)` before the write branch (G4: no alert). |
| `execute_request_usecase.py` | `_grade` computes `quotes` once (`:556-559`) and passes them to `_escalate_silver`; escalation context quotes each flag's code and gives a per-flag recommendation. `pr open` passes `draft`/`assignee` (after G3). |
| `shared/domain/rules/silver_review.py` | `recommendation(flag)` per code and `escalation_context(pr, sha, flags, quotes)`; `_flag_line` keeps the PR-comment format. |
| `skills/factory-po/SKILL.md` | The pane question becomes a draft Plan PR: read-back, then the question at the top, assigned to the User (RD-6). |
| Tests | `test_github_watch.py`, `test_silver_review.py`, `test_read_inbox_usecase.py`/`test_talk_controller.py`, `test_check_tool_use_usecase.py`, `test_execute_request_usecase.py`, `test_render_settings.py`. |

No new dependency; no settings template edit (the hook is already pinned).

## First failing test

`runtime/celestia/shared/domain/rules/test_github_watch.py`:

`test_should_carry_the_users_words_in_text_when_a_reply_item_is_written`

Arrange: the exact words from `tests/uat/run/2026-12-03-journey/evidence/uj2-escalation-44.txt`, an
`IssueComment` whose `body` holds them. Act: `reply_item(44, comment, opener, now)`. Assert:
`fields["text"] == words`, `fields["ref"] == comment.url`, `len(fields["text"]) <= 4000`. It fails today
because `reply_item` (`github_watch.py:183-196`) has no `text` key. It also rewrites
`test_should_point_at_the_comment_and_copy_none_of_it_when_the_reply_item_is_written` (`:164`), which
encodes the old rule.

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 reply/review/issue → `text` holds the words, `ref` the link | first test; `test_should_carry_a_body_excerpt_in_text_when_an_issue_item_is_written`; one `user-review` case from a review body; one cap case at 4000 and one at 4001; `test_read_inbox_usecase.py` — the answer holds `text` (after G1) |
| 2 `AskUserQuestion` denied `CF208` | `test_should_deny_cf208_when_the_agent_asks_the_user_a_question` in `test_check_tool_use_usecase.py`; `test_render_settings.py` proves every template keeps `PreToolUse` (`HOOK_PINS`) |
| 3 PO opens the split as a draft Plan PR with the read-back and question at the top, assigned to the User | `test_should_open_a_draft_plan_pr_assigned_to_the_user_when_a_split_is_asked` in `test_execute_request_usecase.py` (blocked by G3); a skill-text test on `factory-po/SKILL.md` that no pane question remains |
| 4 Silver Escalation quotes each flag's code and recommends | `test_should_quote_each_flags_code_and_recommend_a_next_step_when_a_silver_escalation_opens` in `test_silver_review.py` + the `_escalate_silver` case in `test_execute_request_usecase.py` |

## Behaviour to build

- **`text`.** `user-reply` and `user-review` take the comment or review `body`; `user-issue` takes the
  issue `body`. Cap with the same rule as `summary` but at 4000, and never truncate `ref`. A review with no
  body leaves `text` absent (the field is optional).
- **Deny.** The check runs before `is_write`/holdout so a question is refused for every Role and every
  path, with `CF208`'s message ("Ask the User on GitHub: `celestia escalation open`, or the Plan PR for the
  split"). No `guard.alert` (G4).
- **Silver.** The Escalation context becomes: one numbered line per flag with `flag` and `path`, a fenced
  quote of that path's changed lines (`quoted`, `QUOTE_LINES` 12), then a recommendation tied to the flag:
  `always-review` read the area's logic; `unplanned-dependency` confirm the package and its licence;
  `major-upgrade` run the product's checks against the new major; `breaking-schema`/`breaking-api` check the
  migration and every caller. The recommendation is one line each, never the generic sentence.
- **PO.** Replace the pane question at every site with: open the Plan PR as a draft (`kind: plan`), body
  starting with the read-back of the split and then the question, assigned to the User; wait for the
  `user-reply` item. Keep the "a Plan PR inside an approved unit needs no split answer" rule.

## Risks

- **The watch cursor.** A re-read must not write a second item: every builder already keys its request id
  on the comment, review or issue id (`github_watch.py:196,207,222,234`), so `text` must not change the key.
  A body edit by the User is not a new item; say so.
- **The 4000 cap.** The runtime refuses a longer field, so cap in the rule, not in the presenter. A test at
  4001 proves the record still writes.
- **Draft PR idempotency.** `request_id` makes `pr open` idempotent; a retry after the PR exists must find
  it with `find_pr` and return it, never open a second. Assigning the User afterwards is an edit
  (`gh pr edit --add-assignee`), so the retry after a create-then-crash would need that edit too; keep the
  existing create path's "found by branch" rule and test the retry.
- **Skill text is a contract for Agents.** The PO/Silver changes are read by the model; a management-text
  test should pin the new sentences, and the old pane sentence must be gone, not merely weakened.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: the honest case is the next journey run on `factory-lab` (a User comment answered without the operator
pasting it). If a UAT is wanted now it is BLOCKED until a court exists; the product's own report is never
the observation.
