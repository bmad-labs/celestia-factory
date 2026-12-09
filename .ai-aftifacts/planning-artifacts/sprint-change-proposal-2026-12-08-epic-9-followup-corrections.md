---
title: Sprint change proposal — Epic 9 follow-up, three corrections from the 2026-12-08 probes
date: 2026-12-08
trigger: probe report 2026-12-08 (probes 1, 3, 4, 5) and the approved plan-9-26.md (Open Question 1)
mode: batch
status: proposed — not applied
owner: the build leader
writer: correct-course subagent
source tree: c3955cc1 (branch feat/epic-9-reliability)
---

# Sprint change proposal — three measured corrections

The 2026-12-08 probe report measured four things that no earlier document could settle. Three of them touch a
contract. This proposal states each one with its evidence, its exact OLD → NEW text, and what refusing costs.

| # | Change | Artifact | Tier | Blocks |
| --- | --- | --- | --- | --- |
| C1 | Story 9.22 AC 2 cannot be built as written: the 17-hex token is a Claude Code subagent id, and no registry field holds it | `epics.md:2752-2753`, `spec-9-22` | **approval** (AC direction) | 9.22 only, 6th in the build order |
| C2 | Two design rows describe the old push and merge behaviour Story 9.26 adds | `designs/01-project-structure/modules.md:342`, `designs/01-project-structure/shared-domain.md:134` | detail | 9.26 report only |
| C3 | Two `[ASSUMPTION]` markers are measured, and DQ-3 is settled | `designs/05-claude-code-integration/hooks.md:34,38,39`, `designs/README.md:258` | detail | nothing |

Contract: AD-3 (`ARCHITECTURE-SPINE.md`), AD-7 (`:261`), AD-23 (`:576`), AD-26, D6, D31, FR-8, FR-12, FR-27.
Intent: `.ai-aftifacts/planning-artifacts/intent/ai-software-factory/intent.md`. No clause below changes a
business decision in it: the factory still asks the User only when the documents and the team cannot answer
(`intent.md:23`), and every factory change still needs the User's approval (`intent.md:161`).

## 1. Issue summary

| # | What is wrong | Evidence |
| --- | --- | --- |
| C1 | AC 2 promises delivery for "an `agent_id`, a `session_id` or a unique prefix of one". The J1 token matches none of them, so the AC does not cure the dropped message it was written for. | `probe-report-2026-12-08-epic-9-followup.md:334-425`; `spec-9-22-…md:90-95` |
| C2 | Story 9.26 adds a push refusal and a new `GitApi` method; two design rows still state the old shape. | `plan-9-26.md:84-86,236-242,342-353` |
| C3 | `hooks.md` marks measured input fields as assumptions; `README.md` DQ-3 still asks a question the probe answered. | `probe-report-…md:92-106,315-330,233-241` |

Measured facts for C1, quoted:

- The token `a1f1fd86d406e0b51` (17 hex) appears **62 times** in `tests/uat/run/2026-12-08-01/`, in 4 files:
  `evidence/run2/health-final.jsonl` 57, `evidence/run2/health-2033.jsonl` 2, `log.md` 2, `findings.md` 1
  (`probe-report-…md:338-346`). Every health row is one problem: `lab-1-dev messaged "a1f1fd86d406e0b51", but
  no Agent has that display name; the message is not recorded` (`:350`).
- `claude agents --json` gives an `id` of 8 hex: `"id": "d77eff7a"`, and `"sessionId":
  "d77eff7a-9fab-475c-bf1f-b20080d2dcf6"`. The report states: "No field is a 17-hex string" (`:386`).
- The 17-hex form is Claude Code's `agentId`: "147 values match `"agentId":"[0-9a-f]{17}"`" in the guest court
  transcripts (`:406-407`).
- No registry field holds it: `shared/domain/entities/session.py:9-42` lists `agent_id`, `role`,
  `session_id`, `pid`, `display_name`, `window_id`, `marker`, `runtime_sha`, `started_at`, `status`,
  `compactions`, `compactions_unplanned`, `messaging_socket`, `messaging_token`, `profile`, `story_id`,
  `holdout_read`, `last_stop_at`, `last_outcome_at`, `turn_blocks`. The registry schema mirrors it
  (`designs/06-data-modeling/registry-sessions.schema.json:16-29` required, `:30-103` properties,
  `:104` `additionalProperties: false`).
- What the token is, in the report's words: "The token is a Claude Code subagent id, which the Factory never
  stores" (`:411-412`). A subagent is a helper file, `agent-<id>.jsonl`
  (`runtime/celestia/shared/files/repositories/claude_transcript_repository.py:15,23-25`), not a peer Agent.

That last fact matters more than the missing field. The token names a helper that one Agent started with the
Task tool, not a court Agent. Even a stored field would map it to the wrong receiver.

## 2. Impact analysis

### Epic and Stories

Epic 9 is not re-sliced. C2 and C3 change no Story. C1 changes one AC of 9.22, or moves it to a new Story.

Build order today: 9.26, 9.27, 9.21, 9.23, 9.28, **9.22**, 9.24, 9.25
(`current-situation-epic-9-reliability.md:9`). 9.22 is sixth.

| Story | Depends on 9.22 AC 2? | Evidence |
| --- | --- | --- |
| 9.26 | No | push path only; `epics.md:2811-2831` |
| 9.27 | No | `PermissionRequest` hook only |
| 9.21 | No | claims, dispatch, obligations |
| 9.23 | No | restart, deaf wake, survey env |
| 9.28 | No | `StopFailure` login pause |
| 9.24 | No | Setup `depends_on`, grade |
| 9.25 | No | Silver ask wording |
| 9.22 | **Yes, AC 2 only** | AC 1 and AC 3 are independent (`probe-report-…md:425`) |

No other Story writes `SendMessage`/`channel.message` text (`epics.md` grep: only `:154`, `:1052`,
`:1067-1068`, `:2752-2753`). Story 9.10 is closed and its AC does not mention a prefix.

### Artifacts that go stale

| Artifact | Now | With C1 |
| --- | --- | --- |
| `epics.md:2752-2753` | AC 2 as quoted below | OLD → NEW per the chosen option |
| `spec-9-22-…md:47` | AC 2 row | same wording |
| `spec-9-22-…md:66-74` | "AC 2 — the recipient falls back in the design's order" | list kept; the unmatched branch changes |
| `spec-9-22-…md:90-95` | Design decision 1: "stop and run `bmad-correct-course` for a registry field" | replaced by the measured result |
| `spec-9-22-…md:110` | `test_should_resolve_the_token_a1f1fd86d406e0b51_…` | cannot pass; renamed per option |
| `designs/01-project-structure/shared-domain.md:67` | `message_recipient` row | one clause on the unmatched branch (B) or an added id form (A) |
| `tests/uat/testcases/TC-9.22-01-…md:80-87` | sends a `session_id` prefix | still valid under B and C (prefix kept) |

### Technical impact

- C1-B and C1-C: no schema, entity, repository or launch-path change.
- C1-A: registry field set, entity, repository, the report path that would learn the id, and `message_recipient`.
- C2: no code; the code is Story 9.26's and is already planned.
- C3: no code; three doc rows and one open item.

## 3. Recommended approach

### C1 — options

**Where the registry field set is stated.** `designs/06-data-modeling/registry-sessions.schema.json` is the
contract: `:7-10` required top level, `:16-29` required per session, `:30-103` properties, `:104`
`additionalProperties: false`. Its annotated twin is `registry-sessions.jsonc:3-22`; the example is
`registry-sessions.example.json`; the file is listed at `06-data-modeling/README.md:33`; the entity row is
`01-project-structure/shared-domain.md:16`; the only writer is
`runtime/celestia/shared/files/repositories/json_registry_repository.py:37-48` (`save`) and `:74-111`
(`_session`/`_entry`). Precedent for a field-set change:
`sprint-change-proposal-2026-12-07-9-19-registry-turn-fields.md` G1.

#### (A) Registry session record gains the Claude Code agent id; `message_recipient` matches it last

As worded in the request, the id comes from `claude agents --json`. **The probe refutes that source**: no
entry field is 17 hex (`probe-report-…md:386`). The only measured source is the transcript's `agentId` or the
`agent-<id>.jsonl` file name, and that value names a subagent (`:406-412`;
`claude_transcript_repository.py:15,23-25`). A peer Agent never receives a 17-hex id; its id is the
`session_id` UUID and its fixed `agent_id`.

- Files that would change: `shared/domain/entities/session.py`; `json_registry_repository.py:74-111`;
  the report or launch path that learns the id (`hook.session-start` handler or the transcript reader);
  `shared/domain/rules/display_names.py` (`message_recipient`); tests
  `shared/domain/rules/test_display_names.py`, `shared/files/repositories/test_json_registry_repository.py`
  (or its peer), `shared/files/repositories/test_claude_transcript_repository.py`.
- Design clauses that change: `registry-sessions.schema.json:30-103` (one property; and `:16-29` if
  required), `registry-sessions.jsonc:5-19`, `registry-sessions.example.json`,
  `06-data-modeling/README.md:33` (no text), `01-project-structure/shared-domain.md:16` (Session row) and
  `:67` (recipient row), `05-claude-code-integration/hooks.md:31` (SessionStart reads),
  `03-ingress-api/rpc/hook.session-start.md:18-27` (request fields), and `epics.md:2752-2753`.
- Cost: one schema field + entity + repository + report path + rule + 3 test files; approval tier, because it
  changes the technical design contract. **It still is not an exact J1 cure**, because the token names a
  helper, not a peer. Delivering to the helper's parent would be a guess.
- Cost of refusal: none beyond what B or C cost; the field is not needed for either.

#### (B) Keep the fallback list; an unmatched value rings the sender once

The value is tried as a display name, an `agent_id`, a `session_id`, the `uds:…/<pid>.sock` form, then a
unique prefix (the list `shared-domain.md:67` and spec `:68-72` already state). A value that matches nothing
writes the one `dm-recipient` health problem it writes today, and rings the sender once with "the message was
not delivered; resend by display name". No `channel.message` is written.

- Files: `modules/observing/usecases/record_sent_message_usecase.py` (`execute` at `:68-73`,
  `_report_unnamed` at `:132-142`, one ring call as `_ring` at `:85-107` does), and its test
  `modules/observing/usecases/test_record_sent_message_usecase.py`. `display_names.py` keeps the rule from
  the spec; no registry field.
- Design clause that changes: `01-project-structure/shared-domain.md:67` (one clause, quoted in section 4).
- Contract: no record kind, no schema, no RPC input/output. One health problem stays one per unmatched value.
- Cost: the original message is still not delivered; the sender hears once and can resend by display name.
  A sender that is itself a subagent may not act on the notice, but every court Agent can.
- Cost of refusal: the J1 class stays silent to the sender; the court still learns one health row per token.

#### (C) Build AC 1 and AC 3 now; defer AC 2 to a new Story

- Files: `epics.md:2741-2756` (remove AC 2, add a new Story block), `spec-9-22-…md` (drop the AC 2 row,
  notes, decision and test), `tests/uat/testcases/TC-9.22-01-…md` (drop scenario 2).
- Cost: 9.22's title "every Agent message delivered" becomes false; the dropped message stays uncured until
  the new Story; one more Story slot and one more UAT case. No contract change.
- Cost of refusal: 9.22 stays blocked on AC 2, which is the current state.

### Recommendation for C1

**Option B.** It is the smallest clause that resolves the measured issue, it needs no registry change, and it
keeps every behaviour AC 2 can actually prove: the display name, the fixed `agent_id`, the `session_id`, the
socket address and the unique prefix all still deliver. Option A cannot be built from the source it names,
and even a corrected source would map a helper id to a peer Agent, which is a wrong delivery rather than a
cure. Option C is safe but leaves the J1 class silent and weakens the Story title for no gain. B tells the
sender the one fact it needs (the value named nothing; resend by display name) and keeps one health problem,
which is what AC 2's unmatched branch already promises.

### C2 and C3

Both are detail: the row exists, and only its text changes. The leader may apply them without a User
decision; the User approves the proposal as a whole.

## 4. Detailed change proposals

### C1 — approval

**`epics.md:2752-2753`**

OLD:

```
**Given** a `SendMessage` whose `to` is a display name, an `agent_id`, a `session_id` or a unique prefix of one
**Then** one `channel.message` is written to that Agent, and a value that matches nothing keeps one health problem
```

NEW (option B):

```
**Given** a `SendMessage` whose `to` is a display name, an `agent_id`, a `session_id` or a unique prefix of one
**Then** one `channel.message` is written to that Agent when the value matches, and a value that matches nothing keeps one health problem and rings the sender once to resend by display name
```

**`designs/01-project-structure/shared-domain.md:67`**

OLD (last sentence):

```
The value is tried in order as a display name, an `agent_id`, a `session_id`, then a unique prefix of an `agent_id` or a `session_id`; none keeps the existing `dm-recipient` health problem. A display name stays the documented form
```

NEW:

```
The value is tried in order as a display name, an `agent_id`, a `session_id`, then a unique prefix of an `agent_id` or a `session_id`; none keeps the existing `dm-recipient` health problem and rings the sender once with "the message was not delivered; resend by display name". A display name stays the documented form
```

**`spec-9-22-…md`** — the AC 2 row (`:47`) takes the epics wording; `:66-74` keeps the order and names the
unmatched branch; `:90-95` is replaced by: "The probe measured the token: a Claude Code subagent id, which no
registry field holds and `claude agents --json` does not carry. It names a helper, not a peer Agent. AC 2
keeps the five resolved forms and rings the sender once when nothing matches." `:110` renames
`test_should_resolve_the_token_a1f1fd86d406e0b51_when_it_names_a_registered_session` to
`test_should_ring_the_sender_once_when_to_is_a_claude_subagent_id`, and keeps the five resolution tests.

**`tests/uat/testcases/TC-9.22-01-…md`** — no change. Scenario 2 uses a `session_id` prefix (`:80-87`), which
B keeps.

Tier: **approval**. It changes a Story's acceptance criterion, so the User decides.

### C2 — detail

**`designs/01-project-structure/modules.md:342`**

OLD:

```
| `PushOwnBranchUseCase` | `agent.push` | Own branch only (`CF206`); `HEAD:refs/heads/<branch>`; appends one `branch.pushed` keyed by the call's `request_id` | `PushResponse` |
```

NEW:

```
| `PushOwnBranchUseCase` | `agent.push` | Own branch only (`CF206`); on a `setup/` branch a commit that touches a Ticket Tree path is refused (`CF202`), and a branch with no `origin/main` is refused (`CF604`), with no `branch.pushed`; `HEAD:refs/heads/<branch>`; appends one `branch.pushed` keyed by the call's `request_id` | `PushResponse` |
```

**`designs/01-project-structure/shared-domain.md:134`** (fragment of the `GitApi` row)

OLD:

```
`merge(path, ref, author) -> list[str]` (conflicting paths after an abort; empty when merged), `worktree_remove(path)`
```

NEW:

```
`merge(path, ref, author) -> list[str]` (conflicting paths after an abort; empty when merged), `merge_keeping_ours(path, ref, paths, author) -> list[str]` (keeps `HEAD`'s side of each named path; the paths still conflicting after an abort; empty when merged), `worktree_remove(path)`
```

Tier: **detail**. `modules.md:342` exists and names `PushOwnBranchUseCase`; only its "Does" cell changes.
`shared-domain.md:134` exists and names `GitApi`; one method joins its list. Both rows become false in Story
9.26 (`plan-9-26.md:236-242`); no test reads either row.

Cost of keeping them: a reader of the design package does not learn that a setup push can be refused, and
`GitApi` lacks a method the sync calls. The rows contradict AD-7 (`ARCHITECTURE-SPINE.md:261`),
`04-egress-api/git.md:42`, `modules.md:195` and D31. Cost of the change: two lines, no code.

### C3 — detail

**`designs/05-claude-code-integration/hooks.md:34`**

OLD (Reads-from-input cell):

```
`tool_name`, `tool_input` `[ASSUMPTION]` (probe 1 of the 2026-12-08 proposal, 2.1.308)
```

NEW:

```
`tool_name`, `tool_input`, `permission_mode`, `permission_suggestions` (probe 1, 2026-12-08, 2.1.308)
```

**`designs/05-claude-code-integration/hooks.md:38`**

OLD:

```
`error` `[ASSUMPTION]` (DQ-3)
```

NEW:

```
`error` (`authentication_failed`, `server_error`), `last_assistant_message` (probe 4, 2026-12-08, 2.1.308)
```

**`designs/05-claude-code-integration/hooks.md:39`** (the same probe settles it; proposed for completeness)

OLD:

```
`file_path` `[ASSUMPTION]` (DQ-3)
```

NEW:

```
`file_path`, `event` (probe 3, 2026-12-08, 2.1.308)
```

**`designs/README.md:258`**

OLD:

```
| DQ-3 | Input field names Claude Code 2.1.308 sends to `StopFailure` (the failure kind) and `FileChanged` (the changed path) | agent | `[ASSUMPTION]` `error` and `file_path`; the smoke test logs one real input of each and the hook adapter maps them ([`05-claude-code-integration/hooks.md`](05-claude-code-integration/hooks.md)) |
```

NEW:

```
| DQ-3 | Input field names Claude Code 2.1.308 sends to `StopFailure` (the failure kind) and `FileChanged` (the changed path) | agent | Settled 2026-12-08, 2.1.308: `error` (`authentication_failed`, `server_error`) and `last_assistant_message`; `file_path` and `event`; `PermissionRequest` also carries `tool_name`, `tool_input`, `permission_mode`, `permission_suggestions` ([`05-claude-code-integration/hooks.md`](05-claude-code-integration/hooks.md)) |
```

Tier: **detail**. Each row exists and already names the event; the edit removes an `[ASSUMPTION]` that the
probe measured, and closes an open item. Stories 9.27 (`PermissionRequest`), 9.28 (`StopFailure`) and 9.23
(`FileChanged` doorbell) read these fields; no test reads the design row, so nothing goes red. Cost of
keeping them: a later implementer may code a field name the design still calls unproven.

## 5. Implementation handoff

Scope: **minor for C2 and C3** (doc edits, agent), **moderate for C1** (one AC and one design row; the leader
applies after the User approves, then the 9.22 spec is updated before that Story starts).

| Step | Who | Check |
| --- | --- | --- |
| 1. User approves C1; leader applies the C1 epics and design clause | User, then leader | the new `epics.md:2752-2753` text is present once |
| 2. Leader updates `spec-9-22-…md` rows `:47`, `:66-74`, `:90-95`, `:110` | leader | the AC-to-test map names no test that cannot pass |
| 3. Leader applies C2 and C3 | leader | `git diff` shows only the five quoted lines |
| 4. Story 9.26 report cites C2 as done | leader | `plan-9-26.md:236-242` no longer reports stale rows |
| 5. Story 9.22 starts after 9.28 | leader | build order unchanged |

Success: no document says the 17-hex token is a peer id; the design names `merge_keeping_ours` and the push
refusal; `hooks.md` holds no `[ASSUMPTION]` on a measured field; DQ-3 is closed.

## 6. Evidence conflicts found while writing this

1. **Option A's source does not carry the value.** The request words A as reading the id from
   `claude agents --json`. That command's entry has no 17-hex field (`probe-report-…md:386`).
2. **The token is a subagent id, not a peer session id.** `claude_transcript_repository.py:15,23-25` places
   helpers at `…/<session_id>/subagents/agent-<id>.jsonl`; the 17-hex form is that `<id>`. A registry field
   could hold it, but delivering to it is not delivery to a court Agent.
3. **The fallback list is not in `display_names.py` today.** That file has `pid_of_socket` (`:23-26`) and
   `display_name_index` (`:29-38`) only; `message_recipient` does not exist in `runtime/`. The list exists in
   `shared-domain.md:67`; 9.22 creates the rule (`spec-9-22-…md:68`).
4. **The 62 occurrences are consistent with the report** (`:338-346`): 57 + 2 + 2 + 1. No conflict there.
