---
id: '9.22'
title: 'The PR an Agent opened is a fact the court can read'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '19d73797'
deferred: []
---

# 9.22 The PR an Agent opened is a fact the court can read

Source: `epics.md:2741-2756`. Requirements: FR-8, FR-12. Spine: AD-3 (display names), AD-23 (Blueprint
Change row), AD-26. Proposal: `sprint-change-proposal-2026-12-08-journey-findings.md` section 4.4 (J1) and
section 10.2 (N7), decision D2. Design: `designs/02-factory-records/P_BUILD_RESULT.schema.json:44-47` (`pr`),
`designs/01-project-structure/shared-domain.md:67` (`message_recipient`), `designs/README.md` D31.

As the User,
I want the Story PR number in the build result and every Agent message delivered,
So that no Agent re-opens a PR that exists (FR-8, FR-12, AD-3; journey 2026-12-08-01, J1, N7).

## Story

Two journey runs lost time on a PR that existed but that the court could not see, and on a message that
nobody received.

- **J1, a PR nobody can read** (`tests/uat/run/2026-12-08-01/findings.md` J1). PR #137 opened 20:10:13 at
  `31754492`; `run.build-result` `in-review` 20:10:34. At 20:22:34 the Delivery Manager told the OD "There is
  no PR record", and the OD agreed. `pr open` writes no `.factory` record by design
  (`designs/09-story-pipeline/obligations.md`), and the build result names no PR, although the runner proved
  it: `read_build_result_usecase.py:572-609` `_pr_at_head` reads `find_pr(branch)` and `read_pr(number)` and
  answers only `bool`. Cost: one Lab loop, and the Review Lead asked 10 min late.
- **J1, a dropped message.** Health digest 20:13:59 (`evidence/run2/health-2033.jsonl`): `lab-1-dev messaged
  "a1f1fd86d406e0b51", but no Agent has that display name; the message is not recorded`.
  `record_sent_message_usecase.py:69` resolves `names.get(request.to) or self._session_agent(request.to)`,
  and `_session_agent` (`:122-130`) reads only a `uds:…/<pid>.sock` address
  (`shared/domain/rules/display_names.py:20-26`).
- **N7, a Blueprint PR the User never hears of** (`tests/uat/run/2026-12-08-02/log.md`, 03:13:55-03:14:20).
  Architect's Blueprint Change PR #157 to `main` had `assignees=[]`; the PO's #156 was assigned.
  `open_pr_usecase.py:118` passes `assignee=request.assignee` as the Role typed it.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a `run.build-result` with status `in-review` | the record holds `pr`, the number the runner proved, and the Delivery Manager's item names `PR #<n>` | `epics.md:2749-2750` |
| 2 | a `SendMessage` whose `to` is a display name, an `agent_id`, a `session_id` or a unique prefix of one | one `channel.message` is written to that Agent when the value matches, and a value that matches nothing keeps one health problem and rings the sender once to resend by display name | `epics.md:2752-2753` |
| 3 | a PR from a `blueprint/` branch to `main`, opened by any Role | it is assigned to the User's `user_github_login` | `epics.md:2755-2756` |

## Implementation Notes

### AC 1 — the proved PR number reaches the record and the ring

- `read_build_result_usecase.py:572` `_pr_at_head(...) -> bool | None` becomes a proof that keeps the number:
  the open PR's `pull.number` when `state.state == OPEN and state.head_sha == head` (`:609`), "absent" for
  every `return False` path, and `None` on a read fault (`:606-608`, unchanged).
- `_await_pr` (`:518-555`) passes the proof to `pr_wait_outcome` (`shared/domain/rules/build_result.py:94`)
  as today (found or not), and hands the number on with the outcome.
- `_write` (`:723-775`): when `outcome.status == IN_REVIEW` and a number exists, add `fields["pr"] = number`
  after `"dirty"` (`:752`). The record key (`:762`) does not change: the number follows the head.
- `_ring` (`:777-783`): the DM item text becomes `Story <id> build result: in-review at PR #<n>` when the
  record holds `pr`. The Validator item (`:799`) is unchanged.
- The schema already allows the field (`P_BUILD_RESULT.schema.json:44-47`, `prNumber`); copy nothing, the
  shipped copy was updated at `19d73797`.

### AC 2 — the recipient falls back in the design's order

- New pure rule `message_recipient(address, names, sessions) -> str | None` in
  `shared/domain/rules/display_names.py` (the `shared-domain.md:67` row). Order: the display-name map, then an
  exact `agent_id`, then an exact `session_id`, then the `uds:…/<pid>.sock` form (kept from
  `pid_of_socket`), then a unique prefix of an `agent_id` or a `session_id` (with or without the UUID's
  dashes). Two candidates for one prefix answer None.
- `record_sent_message_usecase.py:69` calls the rule with `self._registry.sessions()`; `_session_agent`
  (`:122-130`) folds into it. `_report_unnamed` (`:132-142`) keeps the one health problem for no match and
  rings the sender once with "the message was not delivered; resend by display name".

### AC 3 — every Blueprint Change PR is assigned to the User

- `open_pr_usecase.py:111-118`: when `request.kind == "blueprint"` (base `main`,
  `shared/domain/rules/github_writes.py:29`), pass `assignee=self._config.load().factory.user_github_login`
  whatever the Role typed. Every other kind keeps `request.assignee`.
- An existing PR (`:99-101`) returns before the open. For a `blueprint` kind the handler adds
  `user_github_login` to that PR, so a retried N7 open still assigns the User; every other kind is not
  re-assigned.

### Layers

`message_recipient` imports the standard library and domain types only (D18). The use cases read the registry
and the config.

### Design decisions

1. **The J1 token form is measured** (probe 5, 2026-12-08). `a1f1fd86d406e0b51` (17 hex digits) is a Claude
   Code subagent id: 62 occurrences in the 2026-12-08-01 evidence, all in health rows or prose; `claude agents
   --json` gives an 8-hex `id` and no 17-hex field; no registry field holds it. It names a helper, not a peer
   Agent. AC 2 keeps the five resolved forms and rings the sender once when nothing matches (User, C1 option
   B).

## Pre-build probes

On `factory-lab`, Claude Code 2.1.308, with a running court:

1. Run `CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CLAUDE_BIN" agents --json` and record every field of one
   entry. Then have one Agent `SendMessage` another by display name, and read the `to` value the `PostToolUse`
   hook receives (`hook-io` evidence). Record which registry or `agents --json` field the 17-hex form matches.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/delivery/usecases/test_read_build_result_usecase.py` — **first, from the run:** `test_should_write_pr_137_when_the_build_result_for_31754492_is_in_review`, then `test_should_name_the_pr_in_the_dm_item_when_the_result_is_in_review`, `test_should_write_no_pr_when_the_result_is_blocked`, `test_should_keep_the_record_key_when_the_pr_is_added` |
| 2 | `shared/domain/rules/test_display_names.py` — **first, from the run:** `test_should_answer_none_when_to_is_the_claude_subagent_id_a1f1fd86d406e0b51` (probe 5: no registry field holds the 17-hex id), then `test_should_resolve_a_session_id_when_it_is_given_whole`, `test_should_resolve_an_agent_id_when_it_is_given_whole`, `test_should_resolve_the_pid_when_the_address_is_a_socket`, `test_should_resolve_a_unique_prefix_when_one_session_matches`, `test_should_answer_none_when_a_prefix_matches_two_sessions`, `test_should_answer_none_when_the_socket_pid_is_unknown`, `test_should_prefer_the_display_name_when_a_name_and_an_id_match`; `modules/observing/usecases/test_record_sent_message_usecase.py` — `test_should_write_one_channel_message_when_to_is_a_session_id`, `test_should_ring_the_sender_once_when_to_matches_nothing`, `test_should_write_no_record_and_open_one_problem_when_the_name_maps_to_no_agent` |
| 3 | `modules/github_writes/usecases/test_open_pr_usecase.py` — **first, from the run:** `test_should_assign_the_user_when_the_architect_opens_blueprint_pr_157_with_no_assignee`, then `test_should_keep_the_typed_assignee_when_the_kind_is_plan`, `test_should_not_assign_when_the_kind_is_story` |

## UAT

`tests/uat/testcases/TC-9.22-01-the-pr-an-agent-opened-is-a-fact.md`. NOT RUN until the build.

## Verification

Implementation commit: `8e83784eeb4bda0c134007b236feb06c3f99495f` on
`story/9-22-the-pr-an-agent-opened-is-a-fact-the-court-can-read`.

**Probe 5: FAIL → C1=B.** `a1f1fd86d406e0b51` is a Claude Code subagent id (17 hex); no registry field and no
`agents --json` field holds it. AC 2 therefore keeps the five resolved forms and rings the sender once.
Not re-run here.

Red per AC, run before the code:

| AC | Test | Red |
| --- | --- | --- |
| 1 | `test_should_write_pr_137_when_the_build_result_for_31754492_is_in_review` | `KeyError: 'pr'` at the new assertion |
| 1 | `test_should_name_the_pr_in_the_dm_item_when_the_result_is_in_review` | summary `Story 4-5 build result: in-review` |
| 2 | `test_should_write_one_channel_message_when_to_is_a_session_id` | no channel record: `ValueError: not enough values to unpack (expected 1, got 0)` |
| 2 | `test_should_answer_none_when_to_is_the_claude_subagent_id_a1f1fd86d406e0b51` | `ImportError: cannot import name 'message_recipient'` |
| 2 | `test_should_ring_the_sender_once_when_to_matches_nothing` | empty sender inbox: `ValueError: not enough values to unpack (expected 1, got 0)` |
| 3 | `test_should_assign_the_user_when_the_architect_opens_blueprint_pr_157_with_no_assignee` | `assert ('main', None) == ('main', 'phanes')` |

Green after the code: the six red tests pass, and every existing test in the two suites passes.

Repo checks, run in order on the worktree:

| Check | Result |
| --- | --- |
| `ruff format --check` | `1182 files already formatted` (exit 0) |
| `ruff check` | `All checks passed!` (exit 0) |
| `pytest` | `7255 passed in 521.86s` (exit 0) |
| `node --test "installer/**/test_*.mjs"` | `37 pass, 0 fail` (exit 0) |
| Schema parity `diff -u` | no difference, exit 0; no copy and no renderer run |

Review fixes after the first commit added thirteen tests: two lost addresses in one session ring twice; the PO's
Blueprint PR asserts the User; a failing wake keeps the notice; an address that cannot be a `requestId` keys
the notice by a stable digest; an address of only dashes matches nothing; a late ring names the proved PR for
a pre-9.22 record; an existing Blueprint PR is assigned on a retry and a plan retry is not; two unsafe
addresses that collided in a 12-hex digest write two notices; the same address in two sessions rings twice; a
lone surrogate still keys the notice; a bool `pr` prints no number. The counts above include them.

**UAT: NOT RUN.** `tests/uat/testcases/TC-9.22-01-the-pr-an-agent-opened-is-a-fact.md` now holds Scenarios
1-4, including Scenario 4 (the sender ring). The case needs `factory-lab`; this build ran no VM.

UAT: the standalone case was not run in the batched pass; the RETRO-9-05 journey (`tests/uat/run/2026-12-10-01/`, verdict PASS) exercises this Story's shapes. The journey saw every Agent-opened PR and both plan amendments (#199, #206).
