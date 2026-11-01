---
title: 'Story 2.8: Channels'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '441fc37c7d36cbf06adef584123793cca3fcac47'
warnings: []
deferred:
  - summary: >-
      The design's own `channel.created` example puts shared Agent `delivery-manager` in the Lab Channel
      `lab-1-general`, while D24 and the Story say a Lab Channel's members are all in that Lab. This Story
      follows the AC: the name and the members' Labs must agree, or the call is `CF101`.
    evidence: |-
      `designs/02-factory-records/channel.created.md` "Lab 1 general" lists `delivery-manager`, `lab-1-dev`
      and `lab-1-validator`; `epics.md` Story 2.8 says "a Channel whose members are all in Lab n lives in
      `.factory/labs/lab-<n>/channels/`". `channel_file` maps a name's prefix to its folder, so a shared
      member in a `lab-<n>-` Channel would break the one path the reads use.
    location: .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/channel.created.md
    severity: medium
  - summary: >-
      `_api.json` answers `CF205` when a non-owner joins a private Channel; the Story AC says `CF201`.
      This Story follows the AC, and keeps `CF205` for a non-member's post, which is its design meaning.
    evidence: |-
      `designs/03-ingress-api/rpc/agent.channel.add-member.md` Errors lists `CF205` "Private Channel and you
      are not its owner"; `epics.md` Story 2.8 says "others are refused with `CF201`". `CF205` is
      `NOT_CHANNEL_MEMBER` and reads wrong for an add refusal.
    location: .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.channel.add-member.md
    severity: low
  - summary: >-
      A post's receivers are not checked against Channel membership; the design does not ask for it and the
      AC names only the sender. A member can therefore point an item at an Agent outside the Channel.
    evidence: |-
      `agent.channel.post` lists `CF205` for the caller only; `channel.message.to` is the field the item
      copies. Story 2.9's contacts rule is the next place this might be decided.
    location: runtime/celestia/modules/talk/usecases/post_to_channel_usecase.py
    severity: low
  - summary: >-
      The design gives no numeric limit for one ref. This Story refuses a ref over 2048 characters so a
      pasted file body cannot enter the record; a link or a macOS path is far shorter.
    evidence: |-
      `06-data-modeling/_common.schema.json` `refs.items` holds only `minLength: 1`. 2048 covers a long
      URL and an absolute path, and a pasted body is refused.
    location: runtime/celestia/shared/domain/rules/channel.py
    severity: low
  - summary: >-
      `add-member` appends a line even when the Agent already belongs; membership is a set, so the line is
      harmless. The design says "An Agent joined a Channel" and fixes no duplicate rule.
    evidence: |-
      `channel.member-added.md` has no duplicate case; the header `members` and later lines are merged by
      `members_of`. A repeat with the same request id still returns the first line.
    location: runtime/celestia/modules/talk/usecases/add_channel_member_usecase.py
    severity: low
  - summary: >-
      A record file removed by hand under a live runner is not recreated, because the record store's
      request-id index lives in memory for the runner's life (D20). A UAT rerun in the same home must
      restart the runner after such a cleanup.
    evidence: |-
      TC-2.8-03 deleted `labs/lab-1/channels/tc2803.jsonl` between runs; the next `channel create` answered
      success but wrote no file, and the post that followed answered `CF102`. After a runner restart the
      same create wrote the header. This is the store's documented one-writer design, not a Channel defect.
    location: runtime/celestia/shared/files/repositories/jsonl_record_repository.py
    severity: low
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/channel.created.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/channel.message.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/inbox.item.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.channel.post.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.channel.create.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.channel.add-member.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/wake.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Agents cannot hold a group conversation on the record. The three `celestia channel` commands are
in `_api.json` and the CLI's help, but the runner serves no `agent.channel.*` method, so a call answers
`CF999`; no production `inbox.item` exists either, so UAT 1.12-05/06 have nothing to wake for (FR-19).

**Approach:** the `talk` module gains three use cases and one controller entry each. A Channel is one JSONL
file whose first line is `channel.created`; members are that header plus `channel.member-added` lines. A post
appends one `channel.message`, then one `inbox.item` per receiver pointing at the message id, then rings each
receiver with `WakeAgentCommand`. `control.start` sends an `EnsureGeneralChannelCommand` so the public
`general` Channel exists on the first start and never twice.

## Boundaries & Constraints

**Always:** the sender and creator are the caller's bound fixed id, never input; a process outside a session
is `CF207`. The Channel file path comes from `record_files.channel_file`, so D24's Lab folder is the same
path the reads use. `members` decides a Lab: every member in Lab `n` means a `lab-<n>-` name; a name and
members that disagree are `CF101`. Posts are members only (`CF205`); owner adds anyone, any Agent adds itself
to a public Channel, all other adds are `CF201`. A ref is one path or link: a line break, a ref over 2048
characters, or a holdout path is refused (`CF101`, `CF103`). The message is written before its items; every
wake runs after the records are written. `celestia inbox` and Story 2.3's `records tail` stay the only reads.

**Never:** a hand-built Channel path or a new Lab registry field; a new read command; `control.*` from an
Agent; a wake before the commit; edits to `designs/`, `epics.md`, `sprint-status.yaml`, `_bmad/`, installed
skills or `_input/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Shared Channel | create `general-2`, members include shared Agents | `channels/general-2.jsonl`, first line `channel.created` with members and visibility | — |
| Lab Channel | members `lab-1-dev`, `lab-1-validator`; name `lab-1-general` | `labs/lab-1/channels/general.jsonl` | — |
| Lab name without prefix | members all `lab-1-*`, name `standup` | nothing written | `CF101`, names `channel` and `lab-1-` |
| Prefix, mixed members | name `lab-1-general`, members include `po` | nothing written | `CF101`, names `channel` |
| Creator not a member | members omit the caller | nothing written | `CF101`, names `members` |
| Name taken | a header exists under another request id | nothing written | `CF302` |
| Owner adds | owner adds `architect` | one `channel.member-added` | — |
| Self-join public | `lab-2-dev` adds itself to `general` | one `channel.member-added` | — |
| Other joins private | not owner, member is another Agent | nothing written | `CF201` |
| Unknown Channel | add or post to `nope` | nothing written | `CF102` |
| Post | member posts with `to` two receivers | one `channel.message`, two `inbox.item`s with `ref` the message id, two wakes after | — |
| Non-member post | a `po` post to `lab-1-general` | nothing written | `CF205` |
| Ref with a line break | `refs: ["a.md\nbody"]` | nothing written | `CF101`, names `refs` |
| Ref over the limit | 2049 characters | nothing written | `CF101`, names `refs` |
| Holdout ref | `planning-artifacts/holdouts/x.md` | nothing written | `CF103` |
| Post defaults | `status` omitted | the line carries `open` | — |
| First start | no `general` file | public `general`, owner `delivery-manager`, five shared members, `agent` `runner` | — |
| Second start | `general` exists | no new line | — |
| Lab receiver inbox | post to `lab-1-dev` | `labs/lab-1/agents/lab-1-dev/inbox.jsonl` | — |

</frozen-after-approval>

## Code Map

**New — `runtime/celestia/shared/domain/rules/channel.py`**
- `header_of`, `members_of`, `owner_of`, `visibility_of` read the header and join lines.
- `common_lab(members)` uses `record_files.lab_of`; `name_problem(name, members)` compares `channel_file(name)`
  with that Lab; `ref_problem(refs)` refuses a line break or a ref over `REF_MAX_LENGTH` 2048.

**New — `runtime/celestia/modules/talk/`
- `models/requests/agent_call.py` — `bound_agent`, `CF207` outside a session.
- `models/requests/create_channel_request.py`, `add_channel_member_request.py`, `post_to_channel_request.py` —
  `from_params`; the post model validates refs and the holdout path (`CF101`, `CF103`), defaults `status`
  `open`, and builds fields with `via` `channel-post`.
- `models/presenters/channel_written_presenter.py` — `{"record_id": …}`; `channel_post_presenter.py` —
  `{"record_id": …, "delivered_to": […]}`.
- `usecases/create_channel_usecase.py`, `add_channel_member_usecase.py`, `post_to_channel_usecase.py`,
  `ensure_general_channel_usecase.py`.
- `commands/ensure_general_channel_command.py` and `commands/handlers/ensure_general_channel_handler.py`,
  `commands/__init__.py` — the start's one command.

**Changed**
- `runtime/celestia/modules/talk/talk_controller.py` — four use cases, four entries.
- `runtime/celestia/modules/talk/talk_module.py` — the three `agent.channel.*` methods.
- `runtime/celestia/modules/talk/usecases/__init__.py` — `USE_CASES`.
- `runtime/celestia/shared/domain/rules/inbox.py:14` — `inbox_log` uses `agent_dir`, so a Lab receiver's item
  is in its Lab folder (D25); `celestia inbox` and the wake read the same file. Its one literal test path is
  updated in `modules/metering/usecases/test_sum_meters_usecase.py:220`.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:96` — send
  `EnsureGeneralChannelCommand()` before the shared Agents launch.
- `runtime/celestia/apps/runner_app.py` — build the four use cases, register `TALK_COMMAND_HANDLERS`.

**Read-only evidence**
- `shared/domain/rules/record_files.py:80` `channel_file` already maps `lab-<n>-<rest>` to
  `labs/lab-<n>/channels/<rest>.jsonl`; `:74` `agent_dir` maps a Lab Agent's folder.
- `shared/domain/rules/inbox.py:23` `unacked` and `modules/talk/usecases/read_inbox_usecase.py:24` are the
  read the item must satisfy.
- `modules/sessions/commands/handlers/wake_agent_handler.py:101` reads the same inbox log and sends one rung
  per call; `modules/clocks/usecases/rewake_inboxes_usecase.py:45` is the lost-wake backstop.
- `shared/transports/rpc/rpc_server.py:212` already refuses a holdout path in any `agent.*` input, `CF103`.
- `shared/domain/rules/agent_command_catalog.py:295` already carries the three commands, their fields and the
  Placeholder Roles; the CLI needs no change.

## Tasks & Acceptance

**Execution:**
- `runtime/celestia/shared/domain/rules/record_files.py` — add `lab_of` — one Lab id rule beside the id regex.
- `runtime/celestia/shared/domain/rules/channel.py` — NEW — membership, Lab name and ref rules.
- `runtime/celestia/modules/talk/` — NEW requests, presenters, four use cases, one command and handler.
- `runtime/celestia/modules/talk/talk_controller.py`, `talk_module.py`, `usecases/__init__.py` — the entries.
- `runtime/celestia/shared/domain/rules/inbox.py` — `agent_dir` path — D25 for Lab receivers.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py` — ensure `general` — first start.
- `runtime/celestia/apps/runner_app.py` — wiring and `TALK_COMMAND_HANDLERS`.
- Tests beside each subject, plus `modules/talk/test_talk_controller.py`, `test_talk_module.py`,
  `modules/control/usecases/test_start_factory_usecase.py`, `apps/test_runner_app.py`.

**Acceptance Criteria:**
- Given an Agent runs `celestia channel create` with a name, members and visibility, when it answers, then the
  first line of the Channel file is `channel.created` with members and visibility, in `channels/` or the
  member Lab's `channels/` folder with the prefix dropped; a name and members that disagree are `CF101`, a
  taken name `CF302`.
- Given `celestia channel add-member`, then the owner may add anyone, any Agent may add itself to a public
  Channel, and any other add is `CF201`; an unknown Channel is `CF102`.
- Given a member runs `celestia channel post`, then one `channel.message` and one `inbox.item` per receiver
  are written, each receiver is woken after the writes, and a non-member is `CF205`; a ref is a path or link,
  never pasted content (`CF101`, `CF103`).
- Given the Factory's first start, then a public `general` Channel exists with every shared Agent; a second
  start writes nothing.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **Lab folder from the members, path from the name.** D24 drops a `lab-<n>-` prefix from the file name, and
   `channel_file` is the one place that maps name to path. The members choose the Lab; the name must carry
   the matching prefix, or the call is `CF101`. A name without the prefix could not be read back by
   `records tail --channel`, which is the read a receiver uses.
2. **`general`'s owner.** The header needs an owner and the design names none. `delivery-manager` owns it: it
   is the Agent that coordinates the team, and every shared Agent is a member. It is written by `runner`
   because `control.start` is the User's command.
3. **The item's writer and summary.** Each item's `agent` is the sender (the example in `inbox.item.md` names
   the causing Agent, not `runner`), `ref` is the message id, `item` is `message`, and `summary` is
   `New message in <channel> from <sender>: <topic>`, cut to the schema's 200 characters.
4. **A repeated post.** The item request id is derived from the first message id, so a retry with the same
   request id returns the message and its items, and no second line. A failure after the message leaves a
   retry able to finish the items.
5. **Wakes never fail the post.** Records are already written; one receiver's wake error is logged and the
   next receiver is rung, as `RewakeInboxesUseCase` does. The tick re-wakes an unacked item anyway (D16).
6. **`agent_dir` for the inbox.** `inbox_log` hard-coded `agents/<id>/`, which put a Lab receiver's item where
   `celestia inbox` looked but not where D25 says; the rule now uses `agent_dir`, the same folder the catalog's
   `record_source` already used.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-2.8-*.md`, run folder `tests/uat/run/2026-11-01-12`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 609 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1912 passed in 10.97s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail

**Tests added (41 functions, 65 cases):**
- `shared/domain/rules/test_channel.py` (6 functions): header and owner, no header, member merge, the common Lab,
  the name/member disagreement table, the ref table.
- `modules/talk/usecases/test_create_channel_usecase.py` (8): shared header, Lab path, idempotent repeat,
  `CF104`, `CF302`, `CF207`, the two `CF101` name/member refusals.
- `test_add_channel_member_usecase.py` (5 functions): owner on both visibilities, self-join, two `CF201`
  refusals, `CF102`.
- `test_post_to_channel_usecase.py` (8 functions): message then items then wakes with the item count at each
  wake, Lab inbox path, `CF205`, `CF102`, the optional fields, duplicate receivers, retry, the three ref refusals.
- `test_ensure_general_channel_usecase.py` (3): the five shared members and owner, no second line, the start
  command.
- `modules/talk/test_talk_controller.py` (8) and `test_talk_module.py` (2): the four entries and their responses.
- `modules/control/usecases/test_start_factory_usecase.py` (3 changed): the command runs after the sync and
  before the launches.

**UAT (2026-11-01, `tests/uat/run/2026-11-01-12`):**
- TC-2.8-01 PASS: a public `team-room` opened in `channels/` and a private `lab-1-general` opened in
  `labs/lab-1/channels/general.jsonl` with the prefix dropped; the second `team-room` create answered `CF302`
  and wrote nothing; a Lab name without the prefix and a prefixed name with a shared member answered `CF101`.
- TC-2.8-02 PASS: the owner added `architect` to its private Lab Channel, `architect` added itself to a public
  Channel, and the two other adds answered `CF201` while `nope` answered `CF102`.
- TC-2.8-03 PASS: the post answered the message id and `delivered_to`, the Lab inbox held one item whose `ref`
  is the message id with no text, the runner logged `lab-1-validator: no session to wake` 2 ms after the item
  write, `celestia inbox` read and acked it, `records tail --record channel --channel` read the Lab Channel,
  and `CF205`/`CF101`/`CF101`/`CF103` covered the non-member and three refs.
- TC-2.8-04 BLOCKED: `control.start` needs the User's GitHub App, keychain and product repo. Unit tests cover
  the header and the start's command order.
- TC-2.8-05 BLOCKED: a live wake needs a Factory-launched Claude session. The real runner's wake attempt and
  the real handler's bell rung were observed with a stand-in; a real Agent going `busy` and acking was not.
  TC-1.12-05/06 stay BLOCKED for the same reason.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the leader
reviews the diff and commits.

Summary: the `talk` module serves `agent.channel.create`, `agent.channel.add-member` and `agent.channel.post`.
A Channel is one JSONL file whose first line is its header; a Lab Channel's members all sit in one Lab and its
file drops the `lab-<n>-` prefix. A post writes one `channel.message`, one `inbox.item` per receiver pointing
at the message id, then rings each receiver through `WakeAgentCommand`. `control.start` sends
`EnsureGeneralChannelCommand`, so the public `general` Channel exists on the first start and never twice. The
inbox rule now uses `agent_dir`, so a Lab receiver's item is where D25 and `celestia inbox` say.

Files changed:
- `runtime/celestia/shared/domain/rules/channel.py` — new: header, members, owner, Lab name and ref rules.
- `runtime/celestia/shared/domain/rules/record_files.py:80` — `lab_of`.
- `runtime/celestia/shared/domain/rules/inbox.py:13` — `inbox_log` uses `agent_dir` (D25).
- `runtime/celestia/modules/talk/models/requests/` — four new request models (`agent_call`, create, add, post).
- `runtime/celestia/modules/talk/models/presenters/` — `channel_written_presenter.py`, `channel_post_presenter.py`.
- `runtime/celestia/modules/talk/usecases/` — four new use cases and their tests.
- `runtime/celestia/modules/talk/commands/` — new command and handler for `general`.
- `runtime/celestia/modules/talk/talk_controller.py:15`, `talk_module.py:9`, `usecases/__init__.py`.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:98` — the ensure command.
- `runtime/celestia/apps/runner_app.py:411` and `:506` — the use cases and the handler.
- `tests/uat/` — five cases, five plan rows, the harness rows, the 1.12 status notes, the run in
  `2026-11-01-12`.

Review findings: no review subagent is available in this harness, so the pass is a self-review; the smells
read on the diff are listed in the Review Triage Log.

Residual risks: the design's Lab Channel example includes a shared member, which this Story refuses per the AC
(deferred, medium); the add refusal code differs from `_api.json` per the AC (deferred, low); receivers are not
membership-checked (deferred, low); the ref length is this Story's number (deferred, low); a duplicate join
line is harmless (deferred, low); a record file deleted under a live runner is not recreated (deferred, low).
A live wake and a real `control.start` remain the User's UAT.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 4 findings — high 0, medium 0, low 4, false 0, maybe-false 0, accepted 4
- findings:
  - `[accepted]` **Long Method:** `PostToChannelUseCase.execute` reads the Channel, checks membership, writes the
    message, writes the items, and rings. The five steps are the Story's order (constraint 1) and each helper is
    one line of that order; splitting the checks into a second object would hide the order the tests assert.
  - `[accepted]` **Duplicated Code:** `channel_file` and `lab_of` both parse `lab-<n>-`; they come from the same
    rule module and one existing regex, and a single accessor would not remove the regex.
  - `[accepted]` **Data Clumps:** the three write requests repeat `agent_id` and `request_id`; the four frozen
    dataclasses in `memory` already have this shape, and a base class would add a layer with no behaviour.
  - `[accepted]` **Speculative Generality:** no Channel close/summarize path and no new read command were
    written; the design names the owner's duty but gives it no call, and Story 2.3's `records tail` reads a Lab
    Channel (TC-2.8-03 verified it).
