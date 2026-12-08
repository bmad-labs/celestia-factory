# Build plan: Story 9.22 — The PR an Agent opened is a fact the court can read

**Approved by the build leader, 2026-12-09.** Checks pass against `epics.md:2741-2756` (AC 2 as corrected by
C1=B), AD-3, AD-23, AD-26, D2, D31, and probe 5. Leader decisions: **Q1** yes, split the AC 2 test map by layer
(pure rule vs use case); **Q2** the sender notice is keyed per (sender, session_id, address); **Q3** the later
health-digest item is not a second ring — a different fact. No new RPC; the `pr` field is D2.

Source: `spec-9-22-the-pr-an-agent-opened-is-a-fact-the-court-can-read.md`, status `ready-for-dev`.
Contract: `epics.md:2741-2756` (AC 2 now carries the sender ring), proposal `sprint-change-proposal-2026-12-08-journey-findings.md` 4.4 (J1), 10.2 (N7), D2, `designs/README.md` D31, spine AD-3, AD-23, AD-26.

Baseline: every product file below was read with `git show 37b5ebaf:<path>`, the current epic head. The
working tree is on `story/9-27-no-agent-waits-on-a-permission-prompt` at `0caf001f`; its copy of the 9.22 spec
is the pre-C1 text, so the spec was read at `37b5ebaf` too. Cut `story/9-22-<slug>` from
`feat/epic-9-reliability` at `37b5ebaf`. The spec's `baseline_commit: 19d73797` is the design commit; it is
not the code baseline.

Probe 5 (`probe-report-2026-12-08-epic-9-followup.md:334-425`) settled the J1 token: `a1f1fd86d406e0b51` is a
Claude Code subagent `agentId` (17 hex). No registry field and no `agents --json` field holds it. AC 2 keeps
the five resolved forms and rings the sender once when nothing matches (User, C1 option B).

## Drift check

Every `file:line` the spec cites, against `37b5ebaf`.

| Spec cites | Current | Symbol, or the quoted line | Verdict |
| --- | --- | --- | --- |
| `epics.md:2741-2756` | 2741-2756 | Story 9.22; AC 2 at 2752-2753 ends "rings the sender once to resend by display name" | OK |
| `P_BUILD_RESULT.schema.json:44-47` | 44-47 | `"pr": {"$ref": ".../#/$defs/prNumber"}` | OK |
| `shared-domain.md:67` | 67 | `message_recipient` row: name, `agent_id`, `session_id`, unique prefix; none keeps `dm-recipient` and rings the sender | OK |
| `designs/README.md` D31 | 248 | D31 names `run.build-result` carries `pr` and the address fallback | OK (no line cited) |
| Proposal 4.4 | 263 | J1 cause and the three clauses | OK |
| Proposal D2 | 420 | "Does `run.build-result` gain a `pr` field?" → Yes | OK |
| Proposal 10.2 N7 | 604-606 | Blueprint PR to `main` gets `user_github_login` | OK |
| Spine AD-3 | 153-172 | `SendMessage` by display name; the runner records the delivered message | OK |
| Spine AD-23 | 560-590 | Blueprint Change row: target `main`, merged by the User | OK |
| Spine AD-26 | 612-631 | Runner moves that record a fact (a build result, a PR assignment) are not routing | OK |
| `read_build_result_usecase.py:572-609` | 572-609 | `_pr_at_head`, `return state.state == OPEN and state.head_sha == head` at 609 | OK |
| `read_build_result_usecase.py:518-555` | 518-555 | `_await_pr`; `_pr_at_head` at 542 | OK |
| `read_build_result_usecase.py:606-608` | 606-608 | read fault → `None` | OK |
| `read_build_result_usecase.py:723-775` | 723-775 | `_write`; `"dirty": dirty` at 752; key at 762 | OK |
| `read_build_result_usecase.py:777-783` | 777-783 | `text = f"Story {story_id} build result: {outcome.status}"` | OK |
| `read_build_result_usecase.py:799` | 799 | Validator text, unchanged | OK |
| `record_sent_message_usecase.py:69` | 69 | `receiver = names.get(request.to) or self._session_agent(request.to)` | OK |
| `record_sent_message_usecase.py:122-130` | 122-130 | `_session_agent` reads only `pid_of_socket` | OK |
| `record_sent_message_usecase.py:132-142` | 132-142 | `_report_unnamed`: one `dm-recipient` problem, no ring | OK |
| `display_names.py:20-26` | 20-26 | `SOCKET_ADDRESS` at 20; `pid_of_socket` 23-26 | OK |
| `open_pr_usecase.py:111-118` | 111-118 | `NewPullRequest(..., assignee=request.assignee)` at 118 | OK |
| `open_pr_usecase.py:99-101` | 99-101 | existing PR returns before the open | OK |
| `github_writes.py:29` | 29 | `"blueprint": "main"` | OK |
| `build_result.py:94` | 94 | `pr_wait_outcome(outcome, pr_at_head: bool, ...)` | OK |

Code and test drift the spec does not name:

1. **Two existing observing tests assert no record at all.** With the sender ring, the unmatched path writes
   one `inbox.item`:
   - `test_should_write_no_record_and_open_one_problem_when_the_name_maps_to_no_agent`
     (`test_record_sent_message_usecase.py:227`), `assert records.appended == []` at 236.
   - `test_should_open_the_problem_and_record_nothing_when_the_socket_pid_is_unknown` (same file, 299),
     `assert records.appended == []` at 310.
   Both must assert "no `channel.message`" instead, and may assert the one notice. Section 3 of AGENTS.md
   allows this: the change directly invalidates the assertion.

2. **One existing delivery test pins the old DM summary.** `test_should_ring_the_dm_with_one_build_result_item_when_the_result_is_written`
   (`test_read_build_result_usecase.py:692`) asserts `f"Story {STORY} build result: in-review"`. The default
   `FakeBuildGitHub(pull=42)` now adds `at PR #42`; update the literal.

3. **The spec's AC2 first test is in the wrong layer.** `test_should_ring_the_sender_once_when_to_is_a_claude_subagent_id`
   is named in `shared/domain/rules/test_display_names.py`, but `message_recipient` is pure and cannot write
   an item or a wake. Planned split:
   - rules test: `test_should_answer_none_when_to_is_the_claude_subagent_id_a1f1fd86d406e0b51`;
   - use-case test: `test_should_ring_the_sender_once_when_to_matches_nothing`.
   The spec's `test_should_raise_one_health_problem_when_to_matches_nothing` duplicates the existing
   `test_should_write_no_record_and_open_one_problem_when_the_name_maps_to_no_agent`; keep the existing test
   and let the ring test assert the same one problem.

4. **The proposal's line citations are older than the code.** 4.4 cites `_pr_at_head` at `:542`, `_write` at
   746-753 and `_ring` at `:783`; those are the lines at the proposal's commit. At `37b5ebaf` the spec's
   lines are right. The proposal is a planning artifact; report, do not edit.

5. **The schema copy is byte-identical.** `diff -u` between
   `designs/02-factory-records/P_BUILD_RESULT.schema.json` and
   `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_BUILD_RESULT.schema.json` exits 0
   at `37b5ebaf`. The `$ref` target `06-data-modeling/_common.schema.json#/$defs/prNumber` exists in both
   trees (`type: integer`, `minimum: 1`). No copy, no render.

## Decisions this plan makes

- **The proof type.** `_pr_at_head(...) -> PrProof | None`. `PrProof(present: bool, number: int | None = None)`
  is a frozen dataclass beside `BuildOutcome`. `PrProof(False)` means absent; `None` stays the read fault;
  `PrProof(True, 137)` is the proved PR. A sentinel `0` or `False` is rejected: `False == 0` and PR numbers
  start at 1, but the type would be unreadable.
- **The number travels on the outcome.** `BuildOutcome` gains `pr: int | None = None`. `_await_pr` replaces
  the outcome with `pr=proof.number` only when `proof.present` and the outcome is `IN_REVIEW`. `_write` already
  receives the outcome, so its signature does not change. `pr_wait_outcome` keeps `pr_at_head: bool` and
  answers as today; the caller passes `proof.present`.
- **The record key does not change.** It stays
  `f"{RUNNER}:build:{story_id}:{head_sha[:12]}:{claim_id}"` (`:762`). The number follows the head and the claim.
- **The `pr` write.** After the `"dirty"` entry, when `outcome.status == IN_REVIEW and outcome.pr is not None`:
  `fields["pr"] = outcome.pr`. A blocked result never carries `pr`.
- **The DM text.** `Story <id> build result: in-review at PR #<n>`. With a reason (blocked only), the reason
  still follows `; <reason>`; the Validator text at `:799` is unchanged.
- **The recipient order.** `message_recipient(address, names, sessions) -> str | None`: display name, exact
  `agent_id`, exact `session_id`, the `uds:…/<pid>.sock` pid form, then a unique prefix of an `agent_id` or a
  `session_id` (session-id prefixes compare with and without the UUID's dashes). The answer is the recipient's
  `agent_id`. Zero matches or more than one distinct `agent_id` answer `None`; two sessions of one `agent_id`
  are one candidate. A socket address whose pid is unknown answers `None` and does not fall through to prefix.
- **The sender ring.** `_report_unnamed` keeps the one `dm-recipient` health problem and adds one `notice`
  item to the sender: `ref="registry/health.json"`, summary
  `"the message was not delivered; resend by display name"`, `session_id=request.session_id`, request key
  `f"runner:dm-recipient:{sender}:{request.session_id}:{request.to}"`. One `WakeAgentCommand(sender, "notice")`
  only when the append wrote a new item. The health problem itself writes no wake; the digest owns the DM
  ring. So this path writes one immediate ring, to the sender, and one problem.
- **The Blueprint assignee.** When `request.kind == "blueprint"`, pass
  `self._config.load().factory.user_github_login` to `NewPullRequest` whatever the Role typed; every other
  kind keeps `request.assignee`. The existing-PR return at `:99-101` is before the open, so no re-assignment.

## Tasks

Each task is TDD: write the named test, run it red, then the code. Test names are
`test_should_<outcome>_when_<condition>`; bodies split `# Arrange` / `# Act` / `# Assert`; the subject is
`target`, fakes `mock_<name>`.

### 1. AC 1 — the proof keeps the number, and the record gets `pr`

- `runtime/celestia/shared/domain/rules/build_result.py`: add `PrProof` beside `BuildOutcome` (`:33-39`), and
  `pr: int | None = None` as the third field of `BuildOutcome`.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py`:
  - import `replace` from `dataclasses`.
  - `_pr_at_head` (`:572`) returns `PrProof | None`: `PrProof(False)` at every absent path (`:584`, `:595`,
    `:597`, `:601`, `:604`, and the final non-proof), `None` at `:608`, and
    `PrProof(True, pull.number)` when `state.state == OPEN and state.head_sha == head` (`:609`).
  - `_await_pr` (`:518-555`): `proof = self._pr_at_head(...)`; `None` returns `None`; pass `proof.present` to
    `pr_wait_outcome`; after the outcome is not `None`, `replace(outcome, pr=proof.number)` when
    `proof.present and proof.number is not None and outcome.status == IN_REVIEW`.
  - `_ring_late` (`:637`): read the proof once; `return` when `proof is None or not proof.present`.
  - `_write` (`:723-775`): after the `"dirty"` entry at `:752`, add `fields["pr"] = outcome.pr` under the
    `IN_REVIEW` and non-`None` guard. The key at `:762` is untouched.
- `runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py`:
  - add `RUN_PR = "31754492fb4f0e47e9d4caf351d63e4dd9a5c104"` and `RUN_PR_NUMBER = 137`.
  - first test from the run: `test_should_write_pr_137_when_the_build_result_for_31754492_is_in_review`:
    `_dev(tmp_path, git=_read_git(head=RUN_PR), github=FakeBuildGitHub(pull=137, head=RUN_PR))`; run
    `execute(SESSION)` + `execute_loop()`; assert `result.fields["pr"] == 137`, `result.fields["head"] ==
    RUN_PR`, and the status is `in-review`.
  - `test_should_write_no_pr_when_the_result_is_blocked`: `_dev(tmp_path, status="blocked")`; assert
    `"pr" not in result.fields`.
  - `test_should_keep_the_record_key_when_the_pr_is_added`: assert `result.request_id ==
    f"runner:build:{STORY}:{RUN_PR[:12]}:{_claim_id(case)}"`.
- Contract: AC 1; AD-6; D2; D31. Pure layer: `build_result.py` imports the standard library only (D18).

### 2. AC 1 — the Delivery Manager's item names the PR

- `read_build_result_usecase.py` `_ring` (`:777-783`): after `text = f"Story {story_id} build result:
  {outcome.status}"`, when `isinstance(record.fields.get("pr"), int)`, set
  `text = f"{text} at PR #{record.fields['pr']}"`; the `outcome.reason` suffix stays after it.
- `test_read_build_result_usecase.py`:
  - `test_should_name_the_pr_in_the_dm_item_when_the_result_is_in_review`: same `RUN_PR`/137 setup; `[item] =
    case.records.paths[DM_INBOX]`; assert `item.fields["summary"] ==
    f"Story {STORY} build result: in-review at PR #137"`.
  - update `test_should_ring_the_dm_with_one_build_result_item_when_the_result_is_written` at `:692` to
    `f"Story {STORY} build result: in-review at PR #42"` (the default fake).
- Contract: AC 1; the Validator item at `:799` is unchanged.

### 3. AC 2 — the pure `message_recipient` rule

- `runtime/celestia/shared/domain/rules/display_names.py`:
  - import `Mapping` from `collections.abc` and `Session` from
    `celestia.shared.domain.entities.session`.
  - add after `display_name_index`:
    `def message_recipient(address: str, names: Mapping[str, str], sessions: Iterable[Session]) -> str | None`.
    Implement the order in "Decisions" above. Use `pid_of_socket` for the socket branch. For prefixes,
    `agent_id.startswith(address)`, and `session_id.startswith(address)` or
    `session_id.replace("-", "").startswith(address.replace("-", ""))`. Collect `agent_id`s in a set; answer
    the one element only when `len == 1`.
  - keep `display_name_index` and `pid_of_socket` unchanged.
- `runtime/celestia/shared/domain/rules/test_display_names.py`: add `message_recipient`, `SimpleNamespace`
  (or `make_session` with `Role.DEV`) and:
  - `test_should_resolve_a_display_name_when_only_the_name_matches`
  - `test_should_resolve_an_agent_id_when_it_is_given_whole`
  - `test_should_resolve_a_session_id_when_it_is_given_whole`
  - `test_should_resolve_the_pid_when_the_address_is_a_socket`
  - `test_should_resolve_a_unique_prefix_when_one_session_matches`
  - `test_should_answer_none_when_a_prefix_matches_two_sessions` (`lab-1-` matches `lab-1-dev` and
    `lab-1-validator`)
  - `test_should_prefer_the_display_name_when_a_name_and_an_id_match` (a name mapping to `po` and a session
    whose `agent_id` is that same name)
  - `test_should_answer_none_when_to_is_the_claude_subagent_id_a1f1fd86d406e0b51` (the probe value; no
    session matches)
  - `test_should_answer_none_when_the_socket_pid_is_unknown`
- Contract: AC 2; `shared-domain.md:67`; AD-3. The rule imports the standard library and domain types only.

### 4. AC 2 — the use case resolves by the rule

- `runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py`:
  - import `message_recipient`. Keep `pid_of_socket`: `_report_unnamed` still uses it for the pid reason.
  - `execute` (`:65-72`): `receiver = message_recipient(request.to, names, self._registry.sessions())`.
  - delete `_session_agent` (`:122-130`); its socket branch is in the rule.
  - update the class docstring: the receiver is a display name, an `agent_id`, a `session_id` (whole or a
    unique prefix), or the inbox socket address.
- `test_record_sent_message_usecase.py`:
  - `test_should_write_one_channel_message_when_to_is_a_session_id`: session from
    `SimpleNamespace(agent_id="review-lead", session_id=SESSION, pid=48211)`; `to=SESSION`; assert the channel
    record's `to == ["review-lead"]` and one item/wake.
  - keep the existing name, socket and one-problem tests; they now pass through the rule. The socket tests at
    `:283` and `:299` must still pass.
- Contract: AC 2; `shared-domain.md:67`; AD-3.

### 5. AC 2 — the sender ring

- `record_sent_message_usecase.py`:
  - import `NOTICE` and `notice` from `celestia.shared.domain.rules.inbox`.
  - add `HEALTH_RECORD = "registry/health.json"`.
  - `_report_unnamed(self, sender: str, request: RecordSentMessageRequest)`; keep the reason text and the
    `health.add(UNNAMED_PROBLEM, ...)` call; then call `self._ring_sender(sender, request)`.
  - `_ring_sender`: build `notice(sender, f"runner:dm-recipient:{sender}:{request.session_id}:{request.to}",
    HEALTH_RECORD, summary("the message was not delivered; resend by display name"), self._now(),
    session_id=request.session_id)`; append to `inbox_log(sender)`; return when `written.id != item.id`;
    `self._bus.execute(WakeAgentCommand(sender, NOTICE))` in the same guarded `try` as `_ring`.
  - call site at `:71`: `self._report_unnamed(sender, request)`.
- `test_record_sent_message_usecase.py`:
  - `test_should_ring_the_sender_once_when_to_matches_nothing`: use a `JsonlRecordRepository` (mirror
    `test_should_write_no_second_item_or_wake_when_the_same_message_is_reported_again` at `:153`) so the
    second call sees the first item; `to="a1f1fd86d406e0b51"`, sender `lab-1-dev`; call twice; assert:
    one `inbox.item` in `inbox_log("lab-1-dev")` with `item == "notice"`, `ref == "registry/health.json"`,
    the exact summary and `session_id == SESSION`; one `WakeAgentCommand("lab-1-dev", "notice")`; one
    `dm-recipient` problem and no `channel.message`.
  - update `test_should_write_no_record_and_open_one_problem_when_the_name_maps_to_no_agent` (`:227`): replace
    `assert records.appended == []` with "no channel record" and assert the one notice; keep the health
    assertions. Rename to `..._and_write_no_channel_message_when_the_name_maps_to_no_agent` if the leader
    allows test renames.
  - update `test_should_open_the_problem_and_record_nothing_when_the_socket_pid_is_unknown` (`:299`) the same
    way: no channel record, one notice, one problem.
- Contract: AC 2; `epics.md:2753`; `shared-domain.md:67`; C1=B. One notice, one wake, one health problem; the
  health problem writes no wake.

### 6. AC 3 — every Blueprint Change PR is assigned to the User

- `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py`:
  - add `BLUEPRINT = "blueprint"` beside `PLAN`/`PROPOSAL`.
  - in `execute` (`:111-119`), compute
    `assignee = self._config.load().factory.user_github_login if request.kind == BLUEPRINT else request.assignee`
    and pass `assignee=assignee`.
  - the existing-PR return at `:99-101` stays before the open.
- `test_open_pr_usecase.py`:
  - first from the run: `test_should_assign_the_user_when_the_architect_opens_blueprint_pr_157_with_no_assignee`:
    `_target(tmp_path, github, role="architect")`; `_request(ARCHITECT, kind="blueprint",
    branch="blueprint/design", title="Blueprint Change")`; assert `opened.base == "main"` and
    `opened.assignee == "phanes"` (the `FakeConfig` default).
  - `test_should_keep_the_typed_assignee_when_the_kind_is_plan`: `_request(PO, assignee="octocat")`; assert
    `opened.assignee == "octocat"`. This is a guard; it passes today.
  - `test_should_not_assign_when_the_kind_is_story`: a lab Dev worktree (`work/lab-1/story-1-2`), branch
    `story/1-2-login`, `kind="story"`, `story_id="1-2"`, no assignee; assert `opened.assignee is None`. Add
    `refs/heads/story/1-2-login` to the fake refs or a small `_dev_target` helper. This is a guard.
- Contract: AC 3; AD-23 Blueprint Change row; proposal 10.2 N7.

### 7. UAT — add the sender-ring scenario

- `tests/uat/testcases/TC-9.22-01-the-pr-an-agent-opened-is-a-fact.md`: add Scenario 4:
  - Given the PO pane and a value that matches nothing (`a1f1fd86d406e0b51`);
  - When the User asks the PO to send one `SendMessage` to it;
  - Then the PO's `inbox.jsonl` holds one `item: "notice"` with the exact summary and `ref ==
    "registry/health.json"`, `registry/health.json` holds one `dm-recipient` problem naming the value, and no
    `channel.message` with the text is written.
  - The wake is not a pass condition; the notice is the observation. Cleanup: none.
- Scenario 1 already asserts the record `pr` and the DM summary; Scenario 2 uses a 12-character session-id
  prefix; Scenario 3 uses the Architect's Blueprint PR. No other UAT edit.

### 8. Gates and verification

- Run the four commands in order (AGENTS.md 9).
- Run the schema parity check; expect no difference.
- Run the targeted files first, then the full suite.
- UAT on `factory-lab` (AGENTS.md 15): `tart-box start`, sync the guest, run `TC-9.22-01`, copy evidence,
  `celestia stop`, `tart-box stop`. Record PASS/FAIL/BLOCKED in the spec's `## Verification`.
- Record the probe result (Probe 5 FAIL → C1=B) in `## Verification`; do not re-run the probe.

## First failing test per AC

| AC | Test | File | Red proof |
| --- | --- | --- | --- |
| 1 | `test_should_write_pr_137_when_the_build_result_for_31754492_is_in_review` | `modules/delivery/usecases/test_read_build_result_usecase.py` | `fields` at `:746-753` has six entries; `result.fields["pr"]` raises `KeyError` |
| 1 | `test_should_name_the_pr_in_the_dm_item_when_the_result_is_in_review` | same | `:783` text is `… in-review`; no `at PR #` |
| 2 | `test_should_write_one_channel_message_when_to_is_a_session_id` | `modules/observing/usecases/test_record_sent_message_usecase.py` | `_session_agent` (`:122-130`) returns `None` for a UUID; no channel record |
| 2 | `test_should_answer_none_when_to_is_the_claude_subagent_id_a1f1fd86d406e0b51` | `shared/domain/rules/test_display_names.py` | `message_recipient` does not exist: `ImportError` at collection |
| 2 | `test_should_ring_the_sender_once_when_to_matches_nothing` | `modules/observing/usecases/test_record_sent_message_usecase.py` | `_report_unnamed` (`:132-142`) writes only the health problem; no notice or wake |
| 3 | `test_should_assign_the_user_when_the_architect_opens_blueprint_pr_157_with_no_assignee` | `modules/github_writes/usecases/test_open_pr_usecase.py` | `:118` passes `request.assignee`, which is `None`; `opened.assignee` is `None` |

Guards that pass before and after (not red proofs):

| Test | File | Why |
| --- | --- | --- |
| `test_should_write_no_pr_when_the_result_is_blocked` | delivery test | the new write is `IN_REVIEW` only |
| `test_should_keep_the_record_key_when_the_pr_is_added` | delivery test | the key at `:762` must not move |
| `test_should_keep_the_typed_assignee_when_the_kind_is_plan` | open-PR test | every non-blueprint kind keeps the typed field |
| `test_should_not_assign_when_the_kind_is_story` | open-PR test | same |
| `test_should_write_no_second_item_or_wake_when_the_same_message_is_reported_again` | observing test | the existing message dedupe must survive the rule |

Missing from the spec map and added here: the plain display-name rule test, the socket rule test, the
unknown-pid rule test, and the two existing-test updates at `:236` and `:310`.

## Proof each check can go red

- **AC 1 record.** `test_should_write_pr_137…` fails on the current code because `_write` builds exactly
  `story_id`, `status`, `spec_path`, `head`, `baseline_revision`, `dirty` (`:746-753`); `pr` is absent.
- **AC 1 ring.** `test_should_name_the_pr…` fails because `:783` is
  `text = f"Story {story_id} build result: {outcome.status}"`; there is no `at PR #`.
- **AC 2 session id.** The current `receiver` expression is `names.get(request.to) or
  self._session_agent(request.to)` (`:69`); `_session_agent` reads `pid_of_socket` only (`:122-130`), so a
  whole UUID answers `None`, `_report_unnamed` runs, and no `channel.message` is written.
- **AC 2 rule.** The rule is absent; the test file fails to import it. The use-case test above is the
  behavioral red; the rules test is the structural red.
- **AC 2 ring.** `_report_unnamed` (`:132-142`) only calls `self._health.add`; no `inbox.item` and no
  `WakeAgentCommand`. The new test sees an empty sender inbox and an empty bus.
- **AC 3 assignee.** `:118` is `assignee=request.assignee`; the request carries `None`; `FakeGitHub` records
  `NewPullRequest(assignee=None)`. The test expects `"phanes"`.

## Test plan

| AC | Level | Command |
| --- | --- | --- |
| 1 | unit | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/shared/domain/rules/test_build_result.py runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py -q` |
| 2 | unit | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/shared/domain/rules/test_display_names.py runtime/celestia/modules/observing/usecases/test_record_sent_message_usecase.py -q` |
| 3 | unit | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py -q` |
| schema | parity | `diff -u .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/P_BUILD_RESULT.schema.json runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_BUILD_RESULT.schema.json` (expect exit 0) |
| all | four gates | `uv run --no-project --with ruff==0.17.3 ruff format --check`; `uv run --no-project --with ruff==0.17.3 ruff check`; `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`; `node --test "installer/**/test_*.mjs"` |
| UAT | live court on `factory-lab` | `tests/uat/testcases/TC-9.22-01-the-pr-an-agent-opened-is-a-fact.md`, Scenarios 1-4 |

The build agent must not run the full suite during planning. The commands above are for the build.

## Contract check

- **`pr` field.** Approved by D2 (`sprint-change-proposal-2026-12-08-journey-findings.md:420`) and recorded
  in D31 (`designs/README.md:248`). The schema already allows it (`P_BUILD_RESULT.schema.json:44-47`); the
  runtime copy is identical. This is a record field, not a new record kind.
- **The sender ring.** Approved by C1=B (spec decision 1; `epics.md:2753`; `shared-domain.md:67`). It uses the
  existing `inbox.item` kind `notice` and the existing `WakeAgentCommand`; no new record kind.
- **No new RPC.** `hook.message-sent` keeps `session_id`, `to`, `text`; `agent.pr.open` keeps its fields; no
  endpoint, no error code, no config key. `user_github_login` already exists and the config schema validates
  it.
- **AD-3.** A display name stays the documented form. The fallback is a tolerance; the sender ring tells a
  sender to use the display name.
- **AD-23.** A Blueprint Change PR targets `main` and the User merges it; the assignee is the User's login.
  No new write path.
- **AD-26.** The runner writes a fact (the record and the PR assignment); it does not choose the next Agent.
- **Layer rule (D18).** `message_recipient` imports the standard library and domain types only. The use cases
  read the registry and the config. The git/GitHub calls stay behind their APIs.

## Schema parity

At `37b5ebaf` the design schema and the shipped copy are byte-identical; the `pr` property and the
`prNumber` definition are in both. No copy and no `tools/render_records.py` run. If a later commit changes
the design file, re-run the renderer; never hand-edit the shipped copy. The parity command above is the gate.

## UAT

`tests/uat/testcases/TC-9.22-01-the-pr-an-agent-opened-is-a-fact.md` gains Scenario 4 (the sender ring).
Scenarios 1-3 already match AC 1-3. The case needs the VM: `tart-box start`, sync the guest, run the four
scenarios, copy the evidence to the host before any host-to-guest sync, `celestia stop`, `tart-box stop`.
Record the result in the spec's `## Verification`; do not edit the spec now.

## Risks

- **Two observing tests change their meaning.** `:236` and `:310` assert no record; the sender notice is a
  record. The plan changes them to "no channel message"; the one problem and the one notice are asserted.
- **The DM as sender.** If the DM sends an unmatched message, the DM gets the immediate notice and, later,
  the health digest's item for `dm-recipient`. These are two facts: "resend by display name" and "a message
  was lost". The use case itself writes one wake; the digest is a separate path. The UAT observes one notice.
- **A short unique prefix routes.** There is no minimum prefix length; a one-character prefix that matches
  one Agent resolves. The AC says "unique prefix"; the UAT uses 12 characters. The 17-hex subagent id
  matches nothing, so the ring fires.
- **Late ring on an old record.** `_ring_late` reads the record's `pr`; a record written before 9.22 has no
  `pr`, so its late DM item names no PR. Records are append-only; no backfill. Every new `in-review` result
  has `pr`.
- **`BuildOutcome` equality.** The new `pr` field defaults to `None`; the pure `pr_wait_outcome` tests compare
  outcomes with `pr=None` and stay green. The use-case tests assert record fields, not the dataclass.
- **`pull.number` vs `state.number`.** The proof records the number `find_pr` returned. The state is read by
  that number; GitHub cannot return another. If it did, the state read is the proof and the number is the
  lookup's.
- **The schema copy is a copy.** No edit here. A later design commit that changes `P_BUILD_RESULT` must be
  rendered; the parity command catches a missed copy.

## Open questions

**Q1. May the build correct the AC 2 test map's layer?**
The spec names `test_should_ring_the_sender_once_when_to_is_a_claude_subagent_id` in
`shared/domain/rules/test_display_names.py`. A pure rule cannot ring. The plan splits it into the rule's
`…answer_none…` test and the use-case `…ring_the_sender_once…` test. This is a one-line spec test-map
correction; the spec itself is not rewritten by this plan.

- (a) **Approve the split in the build** (recommended). The pure rule proves the None; the use case proves the
  one notice and wake.
- (b) Keep the spec name in the rules file and assert only `is None`; the name then describes an effect the
  test does not observe. Not recommended.

**Q2. How coarse is the sender notice key?**
The plan keys one notice per `(sender, session_id, addressed value)`: a retry of the same bad send writes
nothing new, and two different bad addresses in one session get one notice each.

- (a) **Keep this key** (recommended). "Once" per bad address; no text in the key.
- (b) Add a digest of the message text, so two different lost messages to the same bad address get two
  notices. More precise, more records.

**Q3. Is the health digest's later DM item a forbidden second ring?**
When the sender is the DM, the digest can write a DM item for `dm-recipient` after the immediate sender
notice.

- (a) **No; it is a different fact** (recommended). The notice says "resend"; the digest says "a message was
  lost". The use case writes one wake.
- (b) Skip the sender wake when `sender == DM` and rely on the digest. One wake, but the digest does not tell
  the DM to resend; the message stays lost until the next digest. Not recommended.
