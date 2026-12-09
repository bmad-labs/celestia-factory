# Review 9.22 — Verification gap, round 1

Lens: is every acceptance criterion and every new branch covered by a test that fails when the line is
wrong?

- Range: `37b5ebaf...b961fdbf`. Read at `b961fdbf`; the product code is in `8e83784e`.
- Method: own worktree at `$TMPDIR/celestia-review-gap-9-22/tree`, detached at `b961fdbf`. Every mutant
  applied alone, then `git checkout --`. After restore `git status` is clean and the four changed product
  files hash to the tree's blobs (`read_build_result_usecase.py` `223a22d1`,
  `record_sent_message_usecase.py` `fe06e2b8`, `display_names.py` `c094af6f`, `open_pr_usecase.py`
  `07ffe9f9`).
- Baseline: 237 passed over the five test files the plan names.
- No UAT, no VM, no planning edit, no product edit outside the copy.

**Verdict: FAIL.** 0 high, 2 medium, 1 low. Each AC has its headline test, but two changes can regress
with the whole suite green: the sender notice only pins one address per session, and the Blueprint
assignee is pinned only for the Architect.

## Mutants

| # | Area | Mutation | Result | Killing test |
| --- | --- | --- | --- | --- |
| 1 | AC 1, PR proof | `read_build_result_usecase.py:616`: drop `and state.head_sha == head` — an open PR anywhere proves the head | 1 failed, 105 passed | `test_should_write_no_result_when_the_branch_holds_head_and_the_pr_names_another` (`test_read_build_result_usecase.py:861`) |
| 2 | AC 2, notice key | `record_sent_message_usecase.py:143`: key becomes `f"runner:dm-recipient:{sender}"` — session and address dropped | 19 passed | **none** — finding 1 |
| 3 | AC 2, prefix tie | `display_names.py:72`: `next(iter(prefix)) if prefix else None` — a tie answers one candidate | 1 failed, 16 passed | `test_should_answer_none_when_a_prefix_matches_two_sessions` (`test_display_names.py:212`) |
| 4 | AC 3, assignee | `open_pr_usecase.py:121`: `request.kind != BLUEPRINT` | 5 failed, 49 passed | `test_should_assign_the_user_when_the_architect_opens_blueprint_pr_157_with_no_assignee` (`test_open_pr_usecase.py:158`), plus the plan and story guards |
| 5 | AC 3, assignee axis | `open_pr_usecase.py:121`: `request.role.value == "architect"` — the Role replaces the kind | 54 passed | **none** — finding 2 |
| 6 | AC 2, prefix branch | `display_names.py:69`: drop `or session.session_id.startswith(address)` | 17 passed | none — redundant, see Other findings |

Mutant 1 also shows the closed-PR half is pinned: `test_should_write_no_result_when_the_pr_is_closed_at_head`
(`:873`) fails if `state.state == OPEN` is dropped. Mutant 4 kills five tests because the inverted branch
also assigns the User to every plan and story PR.

## Branch inventory

Every branch the change adds, and the test that fails when it is wrong.

| File:line | Branch | Killing test, or none |
| --- | --- | --- |
| `read_build_result_usecase.py:545` | proof read fault answers `None` | `test_should_keep_waiting_and_write_nothing_when_the_pr_read_fails` (`:975`) |
| `:548-550` | `proof.present` fed to `pr_wait_outcome` | `test_should_write_a_blocked_result_naming_the_head_when_build_pr_wait_min_passes_with_no_pr` (`:886`) |
| `:556-557` | number set on an `in-review` outcome | `test_should_write_pr_137_when_the_build_result_for_31754492_is_in_review` (`:398`) |
| `:556` | `proof.number is not None` / `outcome.status == IN_REVIEW` sub-guards | none — unreachable: the proof reaches here only for an `in-review` outcome with a present proof, and a present proof always carries a number |
| `:590-591` | detached checkout and no recorded branch | none — pre-existing path, unchanged answer |
| `:601-602`, `:603-604` | setup record mismatch, branch not this Story's | pre-existing tests (`:2290`, `:848`) |
| `:607` | remote branch must name the head | `test_should_write_no_result_when_the_remote_branch_lags_head_even_with_an_open_pr` (`:836`) |
| `:610` | no open PR | `test_should_write_a_blocked_result_naming_the_head_when_build_pr_wait_min_passes_with_no_pr` (`:886`) |
| `:616` | `OPEN` and `head_sha == head` | `:861` and `:873` (mutant 1) |
| `:646-648` | late ring needs a present proof | `test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head` (`:1254`); a 3-wake list fails |
| `:766-767` | `pr` written only for `in-review` with a number | `:398`; the `status` half is unreachable (a blocked outcome carries `pr=None`) and `:416` is a guard only |
| `:796-797` | DM text names an `int` `pr` | `:459` (137) and `:759` (`at PR #42`); the non-`int` half is unreachable |
| `display_names.py:51-53` | display name wins | `test_should_resolve_a_display_name_when_only_the_name_matches` (`:145`), `test_should_prefer_the_display_name_when_a_name_and_an_id_match` (`:223`) |
| `:55-57` | socket pid, and unknown pid answers `None` | `:179`, `:245` |
| `:58-64` | exact `agent_id` / exact `session_id` | `:157`, `:168` |
| `:63` | exact-match tie answers `None` | none — unreachable: one `session_id` per agent, so a duplicate adds no second `agent_id` |
| `:67-71` | unique prefix of `agent_id`, of `session_id` with dashes, without dashes | `:190`, `:201` (no-dash); `:69` is unkillable (mutant 6) |
| `:72` | prefix tie answers `None` | `:212` (mutant 3) |
| `record_sent_message_usecase.py:72` | recipient from the rule | `test_should_write_one_channel_message_when_to_is_a_session_id` (`:302`) |
| `:73-75` | no match reports and returns | `test_should_write_no_record_and_open_one_problem_when_the_name_maps_to_no_agent` (`:228`), `:341` |
| `:127-131` | reason names the pid when the address is a socket | `:341`; the name branch by `:228` |
| `:137` | the unmatched path rings the sender | `:228` (`item == "notice"`), `:317` |
| `:143` | notice key: sender, session, address | none for the key's scope — finding 1 |
| `:149-150` | a replayed notice writes no second item or wake | `:317` (two calls, one wake) |
| `:152-155` | wake, and a failed wake is logged | wake by `:317` (`bus.commands == [...]`); the `except` path by none — finding 3 |
| `open_pr_usecase.py:121` | Blueprint PR gets `user_github_login` | `:158` (mutant 4) |
| `:121` | non-Blueprint kinds keep the typed assignee | `:171` (plan), `:184` (story) |
| `:121` | the clause holds for every Role that may open a Blueprint PR | none — finding 2 |

## AC to test

The spec's Q1 split holds: the pure rule proves the `None`, the use case proves the notice.

| AC | Test | Verdict |
| --- | --- | --- |
| 1 record holds `pr` | `test_should_write_pr_137_when_the_build_result_for_31754492_is_in_review` | red before (`KeyError: 'pr'`), kills the dropped write |
| 1 DM item names `PR #n` | `test_should_name_the_pr_in_the_dm_item_when_the_result_is_in_review` | red before, asserts the exact summary |
| 1 key does not move | `test_should_keep_the_record_key_when_the_pr_is_added` | guard only; the key assertion is `:442` |
| 1 blocked carries no `pr` | `test_should_write_no_pr_when_the_result_is_blocked` | guard only; cannot fail while `outcome.pr` is `None` for blocked |
| 2 five resolved forms | the five rule tests (`:145`, `:157`, `:168`, `:190`, `:201`) plus `:302` | pass; one form per test |
| 2 two-candidate prefix | `test_should_answer_none_when_a_prefix_matches_two_sessions` | kills mutant 3 |
| 2 no match | `test_should_answer_none_when_to_is_the_claude_subagent_id_a1f1fd86d406e0b51`, `:228`, `:341` | pass |
| 2 sender ring once | `test_should_ring_the_sender_once_when_to_matches_nothing` | **weak** — one address only, finding 1 |
| 3 Blueprint → User | `test_should_assign_the_user_when_the_architect_opens_blueprint_pr_157_with_no_assignee` | pass |
| 3 other kinds keep the typed field | `:171`, `:184` | pass |
| 3 any Role | `test_should_open_a_blueprint_pr_on_main_with_the_summary_first_when_the_po_asks` (`:206`) | **missing** — no assignee assertion, finding 2 |

## Findings

### The sender-notice test pins one address, so a coarser key leaves a second lost message silent

- **Changed surface:** the notice request key at `record_sent_message_usecase.py:143`:
  `f"runner:dm-recipient:{sender}:{request.session_id}:{request.to}"`. This is decision Q2 in the plan
  (`plan-9-22.md:394-400`): one notice per (sender, session_id, address).
- **Impacted consumer or site:** a second `SendMessage` in the same session whose `to` also matches
  nothing, at `record_sent_message_usecase.py:73-75` → `_report_unnamed` → `_ring_sender`
  (`:139-155`). Also a first lost message of a resumed or restarted session.
- **Existing test evidence:** `test_should_ring_the_sender_once_when_to_matches_nothing`
  (`test_record_sent_message_usecase.py:317-338`) calls `execute` twice with the **same** address
  `a1f1fd86d406e0b51` and asserts one item and one wake. It never sends a second address, and never a
  second session id.
- **Missing verification:** a second unmatched address in one session must write a second notice; a
  notice written again in a new session id must also be new.
- **Demonstration:** mutant 2 replaces the key with `f"runner:dm-recipient:{sender}"`. All 19 tests in
  the file pass. With two different addresses the second `Record` has byte-identical content (every field
  comes from `sender`, the constant summary and `ref`, and `session_id`), so
  `jsonl_record_repository.py:75-78` returns the first record; `_ring_sender:150` sees
  `written.id != item.id` and returns before the wake. The sender gets no item for the second message.
- **Consequence:** the second lost message in a session is silent: no notice, no wake, one health problem
  that names only the first address. This is the J1 failure the story exists to remove, one address later.
- **Disposition:** `patch` — in the same test, add a third call with a different unmatched `to` and assert
  two items and two wakes (or add a sibling test). Keep the same-address retry assertion, so the dedupe
  stays pinned.

### The Blueprint assignee is pinned for the Architect only, so a Role-keyed rule passes

- **Changed surface:** `open_pr_usecase.py:119-123`:
  `assignee=self._config.load().factory.user_github_login if request.kind == BLUEPRINT else request.assignee`.
- **Impacted consumer or site:** a Blueprint Change PR opened by the PO. `shared/domain/rules/github_writes.py:37`
  allows both `Role.PO` and `Role.ARCHITECT`, and the PO path exists and is tested for base and body at
  `test_open_pr_usecase.py:206-222`.
- **Existing test evidence:** `test_should_assign_the_user_when_the_architect_opens_blueprint_pr_157_with_no_assignee`
  (`:158-168`) asserts `("main", "phanes")`. The plan guard `:171` and story guard `:184` assert the other
  kinds. The PO Blueprint test `:206-222` asserts `opened.base` and `opened.body`, and never
  `opened.assignee`; its `_request` carries no `assignee`, so the field is `None`.
- **Missing verification:** the PO Blueprint test must assert the assignee.
- **Demonstration:** mutant 5 keys the branch on the Role instead of the kind
  (`request.role.value == "architect"`). All 54 tests pass. A PO-opened Blueprint PR is then opened with
  `assignee=None`.
- **Consequence:** a PO Blueprint Change PR to `main` lands with `assignees=[]` — N7 itself — while the
  suite is green. The AC says "opened by any Role".
- **Disposition:** `patch` — one assertion in `test_should_open_a_blueprint_pr_on_main_with_the_summary_first_when_the_po_asks`,
  after `test_open_pr_usecase.py:220`: `assert opened.assignee == "phanes"`. Mutant 5 then fails.

### The notice wake failure path has no test

- **Changed surface:** `record_sent_message_usecase.py:152-155`, the `try/except` around
  `self._bus.execute(WakeAgentCommand(sender, NOTICE))`.
- **Impacted consumer or site:** the `hook.message-sent` call for an unmatched address when the wake
  handler raises. `FakeBus` already supports this through `failures` (`control/usecases/fakes.py:83-89`),
  and the delivery module uses it at `test_read_build_result_usecase.py:1856`; the observing test file
  never does.
- **Existing test evidence:** `test_should_ring_the_sender_once_when_to_matches_nothing` (`:317`) proves
  the wake is sent, on a bus that never fails. No observing test sets `bus.failures`.
- **Missing verification:** a failing wake must keep the notice item and log one warning, and the call
  must not raise.
- **Demonstration:** deleting the `try/except` leaves all 19 tests green; no test exercises it. The guard
  cannot be distinguished from `pass`.
- **Consequence:** a broken wake handler turns a recoverable, logged condition into a raised hook error
  after the notice is written, which the sender's Agent reads as a failed tool call.
- **Disposition:** `patch` — one test with `bus.failures = [LookupError("no handler")]`, asserting the
  notice is still in `inbox_log(sender)` and one warning names the sender.

## Other findings

- Redundant condition at `display_names.py:69`: `or session.session_id.startswith(address)` is subsumed
  by the dashless compare at `:70`. Mutant 6 removes it and all 17 rule tests pass; a prefix of a dashed
  UUID strips to a prefix of the stripped UUID, so no input changes answer. It is dead code under
  AGENTS.md 10, not a missing test. Either delete it or keep it with the docstring stating why.
- `_ring` treats `bool` as an `int` (`isinstance(pr, int)` at `:797`), so a hand-written `pr: true`
  record would read `at PR #True`. No code path writes a bool; noted, not filed.

## Not reported

- `_await_pr:556` and `_write:766` internal guards that no input can falsify (see the branch inventory).
  They are belt-and-braces, not behaviour.
- The guard-only tests the plan already labels as such (`:416`, `:428`, `:171`, `:184`). A guard that
  cannot fail is by design here; the plan says so at `plan-9-22.md:287-296`.
- Schema parity and the record schema: `P_BUILD_RESULT.schema.json` is unchanged in this range and its
  `pr` / `prNumber` definitions pre-date it (`plan-9-22.md:347-351`).
