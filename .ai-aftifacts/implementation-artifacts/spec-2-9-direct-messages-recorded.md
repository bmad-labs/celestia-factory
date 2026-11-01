---
title: 'Story 2.9: Direct messages recorded'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/channel.message.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/hook.message-sent.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.contacts.set.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/hooks.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/contacts.schema.json'
warnings:
  - oversized
deferred:
  - summary: >-
      `modules.md` says `RecordSentMessageUseCase` maps display names to fixed ids through `contacts.json`;
      `epics.md` and this Story's instruction say the Term Set and `labs.jsonl`. This Story follows the AC:
      `contacts.json` has no reader in the MVP (the hook block is post-MVP), so it cannot map a name.
    evidence: |-
      `01-project-structure/modules.md:212` "Maps display names to fixed ids (`contacts.json`)";
      `epics.md` Story 2.9 "maps display names to fixed ids (Term Set and `labs.jsonl`)". `contacts.schema.json`
      describes the file as "MVP: guidance only; post-MVP a hook blocks other recipients".
    location: .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md
    severity: medium
  - summary: >-
      A direct message between two Agents of one Lab stays in `.factory/channels/`. D24 says a Lab folder holds
      "its channels … every member in that Lab", which could be read to move a Lab pair's DM; the `dm-` name has
      no `lab-<n>-` prefix, and `channel_file` is the one name-to-path rule.
    evidence: |-
      `README.md` D24; `02-factory-records/channel.message.md` File row `.factory/channels/<name>.jsonl`, and
      `channel` may be `dm-<id-a>-<id-b>`; `record_files.py:80` maps a name without the prefix to `channels/`.
      TC-2.9-02 observed no `labs/lab-1/channels/`.
    location: runtime/celestia/shared/domain/rules/record_files.py
    severity: medium
  - summary: >-
      A `SendMessage` delivered while the runner is down leaves no record. The hook logs it, and no spool line is
      written: `hook.message-sent` carries no request id, so a spool replay could write the same message twice.
      A design decision on an idempotency key is needed before FR-19 holds for a runner restart.
    evidence: |-
      `03-ingress-api/rpc/hook.message-sent.md` request holds `session_id`, `to`, `text` only, and the record's
      `request_id` is minted by the runner. `DrainSpoolUseCase` replays `hook.alert` only (modules.md).
    location: runtime/celestia/modules/guarding/usecases/report_message_sent_usecase.py
    severity: medium
  - summary: >-
      `channel.message.topic` is required and the `SendMessage` report carries no topic. This Story takes the
      text's first words, whitespace collapsed, cut to the schema's 80 characters (a whitespace-only text gives
      `direct message`).
    evidence: |-
      `P_CHANNEL_MESSAGE.schema.json` `topic` 1–80 characters; `hook.message-sent.md` has no topic field. The
      design's DM example shows `"topic": "PR 42"` beside different text, so the design allows a summary.
    location: runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py
    severity: low
  - summary: >-
      The `PostToolUse` hook is registered with the matcher `SendMessage`; the design's hooks row says `*`.
      Story 2.5's checkpoint note needs every tool, so 2.5 widens the matcher and the hook gains that branch.
    evidence: |-
      `05-claude-code-integration/hooks.md` PostToolUse matcher `*` (the checkpoint note). A `*` hook today would
      spawn a Python process on every tool call for no behaviour, so the MVP registers the one tool that reports.
    location: runtime/settings/po.json
    severity: low
  - summary: >-
      The request-id memory of `contacts set` lives in the runner process, as the record store's index does
      (D20). A retry after a runner restart rewrites the file with a new `updated_at` instead of returning the
      first answer.
    evidence: |-
      `json_snapshot_repository.py` keeps no request ids; `contacts.schema.json` has no field for one. The record
      store's own index is in memory too, so this matches D20's one-writer design.
    location: runtime/celestia/modules/talk/usecases/set_contacts_usecase.py
    severity: low
  - summary: >-
      The Role settings templates exist for the five shared Roles only; a Lab Agent has no `settings/dev.json`
      or `settings/validator.json`, so its session cannot run the hook until that gap closes.
    evidence: |-
      `runtime/settings/` holds `po`, `architect`, `delivery-manager`, `review-lead`,
      `operations-director`; `file_settings_repository.py:24` refuses a missing Role template. Pre-existing from
      Story 1.8; Epic 4 launches Lab Agents.
    location: runtime/settings
    severity: low
  - summary: >-
      A `SendMessage` text over 20,000 characters is refused by the record schema; the hook logs the refusal and
      the message is not recorded. The design fixes `text` at 20,000 and gives no cut rule.
    evidence: |-
      `06-data-modeling/_common.schema.json` `text.maxLength` 20000; the runner answers `CF101`, the hook logs
      `the SendMessage report was refused`. Cutting an Agent's words would change what was said.
    location: runtime/celestia/modules/observing/models/requests/record_sent_message_request.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** Agents can message each other with `SendMessage`, but no Factory record holds that talk. `hook.message-sent` is in `_api.json` and its design page, and the runner serves no such method, so a report would answer `CF999`; no `PostToolUse` hook exists at all. `celestia contacts set` is in the command catalog and its help, but `talk` serves no `agent.contacts.set`. FR-19 therefore holds for Channels only.

**Approach:** the `guarding` hook gains one `PostToolUse` use case that reports a delivered `SendMessage` as `hook.message-sent`. The `observing` module gains `RecordSentMessageUseCase`: it binds the sender from the socket's process tree (AD-2), maps the receiver's display name to a fixed id from the Term Set and `labs.jsonl`, and appends one `channel.message` with `via` `send-message` to `dm-<id-a>-<id-b>` (ids sorted). The `talk` module gains `SetContactsUseCase` for the Delivery Manager, which replaces `.factory/contacts.json` whole with the new `may_message` lists.

## Boundaries & Constraints

**Always:** the sender is the caller bound by its process tree, never a field of the report; the report's `session_id` must be the bound session (`CF207` otherwise). The DM file is `channel_file("dm-…")` = `.factory/channels/dm-<id-a>-<id-b>.jsonl`, written by the runner with `agent` `runner` and `from` the sender. A display name that maps to no Agent appends no record and opens one health problem, so the next `celestia status` names it. `contacts set` is the Delivery Manager only (`CF201`), replaces the file by temp file, `fsync` and rename, and never merges. Every Role skill says: message only your contacts, never reply to a runner doorbell. The MVP has no hook block: the hook only reports, it never denies.

**Never:** a record of a `SendMessage` from a target name that is not in the Term Set or `labs.jsonl`; a receiver id from the report; a `dm-*` file in a Lab folder; `contacts.json` written by any other Role; a membership or contacts check that blocks a send (post-MVP, AD-3); a new CLI command; edits to `designs/`, `epics.md`, `sprint-status.yaml`, `_bmad/`, installed skills, `.claude/skills/`, `.agents/skills/` or `_input/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Delivered DM | `SendMessage` to `Neuvillette` from `delivery-manager` | one `channel.message` in `channels/dm-delivery-manager-review-lead.jsonl`, `via` `send-message`, `agent` `runner`, `from` `delivery-manager`, `to` `["review-lead"]` | — |
| Ids sorted | sender `review-lead`, receiver maps to `delivery-manager` | the same file name; `from` and `to` keep their own roles | — |
| Lab pair | `lab-1-dev` to `Kokomi` (`lab-1-validator`) | `channels/dm-lab-1-dev-lab-1-validator.jsonl`, not the Lab folder | — |
| Self message | sender names itself | `channels/dm-po-po.jsonl` | — |
| Unknown name | `to` matches no Term Set or Lab name | no record; one health problem `dm-recipient`; answer `recorded: 0` | runner logs, hook proceeds |
| Mismatched session | params `session_id` is not the bound session | nothing written | `CF207` |
| Other tool | `PostToolUse` of `Read` | no report to the runner | — |
| DM sets contacts | `celestia contacts set` with two Agents | `contacts.json` replaced with `updated_at`, `updated_by` `delivery-manager`, `may_message` | — |
| Old lists gone | the file held a third Agent | the new document holds only the two given Agents | — |
| Other Role | `celestia contacts set` as `po` | nothing written | `CF201` |
| Same request id, same input | retry | the first answer, no second write | — |
| Same request id, other input | retry with a changed list | nothing written | `CF104` |
| Bad input | `to` missing in the hook input | no report, no record | hook logs and allows |

</intent-contract>

## Code Map

**New — hook side (`guarding`)**
- `modules/guarding/models/requests/report_message_sent_request.py` — `PostToolUse` input → `session_id`, `to`, `text`; `None` for a tool that is not `SendMessage`.
- `modules/guarding/usecases/report_message_sent_usecase.py` — `hook.message-sent`; a report-only hook that always allows (AD-9).

**New — runner side (`observing`)**
- `shared/domain/rules/display_names.py` — `display_name_index(term_set, lab_records)`: display name → fixed id, from the Term Set and the open `lab.created` records.
- `modules/observing/models/requests/record_sent_message_request.py` — the three reported fields; `CF101` names the missing one.
- `modules/observing/usecases/record_sent_message_usecase.py` — the DM record, the health problem and `ObservePresenter`.

**New — runner side (`talk`)**
- `modules/talk/models/requests/set_contacts_request.py`, `models/presenters/contacts_presenter.py`.
- `modules/talk/usecases/set_contacts_usecase.py` — the DM check, the document, the atomic replace, the in-memory request-id guard.

**Changed**
- `shared/domain/rules/channel.py:50` — `dm_channel(a, b)` joins the sorted ids.
- `modules/guarding/guarding_controller.py`, `guarding_module.py` — the `post_tool_use` entry; `post-tool-use` joins `REPORT_EVENTS`.
- `apps/hook_app.py` — the `post-tool-use` event.
- `modules/observing/observing_controller.py`, `observing_module.py`, `usecases/__init__.py` — `hook.message-sent`.
- `modules/talk/talk_controller.py`, `talk_module.py`, `usecases/__init__.py` — `agent.contacts.set`.
- `apps/runner_app.py:412`, `:418` — the DM use case on the one record store; `SetContactsUseCase` on the snapshot store.
- `shared/domain/rules/render_settings.py:18` — `PostToolUse` joins `HOOK_PINS`.
- `runtime/settings/*.json` (5) — `PostToolUse` → `celestia-hook post-tool-use`.
- `skills/factory-*/SKILL.md` (7) — the contacts and doorbell line, outside the generated block.

**Read-only evidence**
- `shared/domain/entities/config.py:96` `TermSet.display_name` is the forward map; Lab names are generated (D14), hence `labs.jsonl`.
- `shared/domain/rules/record_files.py:80` `channel_file("dm-…")` → `channels/dm-….jsonl` (no Lab prefix).
- `shared/files/repositories/json_snapshot_repository.py:34` `replace` = archive, temp, `fsync`, rename.
- `shared/transports/rpc/rpc_server.py:208` validates `agent.*` params and refuses other Roles with `CF201`.
- `modules/talk/usecases/post_to_channel_usecase.py:52` is the message write the DM record mirrors.
- `shared/files/repositories/json_health_problem_repository.py:34` is the health list `celestia status` prints.

## Tasks & Acceptance

**Execution:**
- `shared/domain/rules/channel.py` — add `dm_channel` — the one name rule, beside `channel_file`.
- `shared/domain/rules/display_names.py` — new — Term Set plus `labs.jsonl` to a name index.
- `modules/guarding/…` — the request, the use case, the controller entry and the event.
- `runtime/settings/*.json` — register the `PostToolUse` hook for `SendMessage`; `render_settings.py` pins it.
- `modules/observing/…` — the request, the use case, the controller entry.
- `modules/talk/…` — the request, the presenter, the use case, the controller entry.
- `apps/runner_app.py` — wiring; one record store for the DM.
- `skills/factory-*/SKILL.md` — the contacts and doorbell line.
- Tests beside each subject, plus the controller tests and a UAT case folder.

**Acceptance Criteria:**
- Given an Agent sends a `SendMessage` to another session by display name, when the `PostToolUse` hook runs, then the runner appends one `channel.message` to `channels/dm-<id-a>-<id-b>.jsonl` with the ids sorted, `agent` `runner`, `from` the bound sender, `to` the mapped receiver, `via` `send-message`, and a display name that maps to no Agent opens one health problem and writes no record.
- Given the Delivery Manager runs `celestia contacts set`, then `.factory/contacts.json` is replaced with the new `may_message` lists by an atomic write, and any other Role is refused with `CF201`.
- Given a Role skill, then it tells the Agent to message only its contacts and never to reply to a runner doorbell, and the generated command block is unchanged.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **The name map.** Records keep fixed ids; an Agent types a display name. The Term Set names the five shared
   Agents (and the User and the Factory, which are filtered out: only an Agent can receive). A Lab's member
   names are generated per Lab and never reused (D14), so the open Labs' `lab.created` lines are their source;
   a `lab.destroyed` line takes its names away. `contacts.json` is not consulted: it has no reader in the MVP.
2. **The sender.** `hook.message-sent` carries `session_id` but no sender, and the design names `CF207` "Unknown
   session". The controller refuses a report whose `session_id` is not the bound session, then writes `from` the
   caller's fixed id (AD-2). A hook cannot record a message as another Agent.
3. **An unmappable name is a health problem.** A `guard.alert` cannot carry it: its `rule` is a closed enum of
   four guard rules, and it is written for a deny. The runner's health list (`registry/health.json`) is the
   runner's own place for a problem and `celestia status --json` prints its message, so the key is
   `dm-recipient` and the message names the sender and the name. Nothing is recorded, and the hook still exits 0.
4. **A Lab pair's DM stays shared.** D24's Lab folder is for a Channel whose members are all in one Lab, and its
   file name drops a `lab-<n>-` prefix. A `dm-<id-a>-<id-b>` name has no prefix, and `channel.message.md` puts a
   `dm-*` Channel in `.factory/channels/`; `channel_file` is the one mapping, so the read path and the write path
   agree (TC-2.9-02).
5. **The topic.** The schema requires one and the report has none, so the text's first words are the topic,
   whitespace collapsed, cut to 80; a whitespace-only text gives `direct message`. The design's DM example shows
   a short summary beside longer text.
6. **`contacts set` idempotency.** The catalog validates the request, so the use case builds the document from
   the map and writes it whole. The request-id memory is in the process, as the record store's is (D20): a
   retry with the same lists answers again, a changed one is `CF104`.
7. **The replace.** `JsonSnapshotRepository.replace` archives the old file, then writes a temp file, `fsync`s and
   renames; `contacts.json` therefore never reads half-written, and the old version stays in
   `archive/contacts/`. The AC's "replaced, never merged" holds: the new document is the whole `may_message` map.
8. **The hook registration.** `PostToolUse` is registered with the matcher `SendMessage` and pinned by
   `render_settings.HOOK_PINS`, so a Role's `--settings` file without it fails its check. Story 2.5 widens the
   matcher to `*` for the checkpoint note.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass
- `uv run --no-project tools/render_agent_commands.py --check` — expected: no drift

**UAT:** `tests/uat/testcases/TC-2.9-*.md`, run folder `tests/uat/run/2026-11-01-13`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 626 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1954 passed in 11.73s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail
- `uv run --no-project tools/render_agent_commands.py --check`: exit 0, no output

**Tests added (37 functions, 42 cases):**
- `shared/domain/rules/test_display_names.py` (5): the shared names, the User and Factory left out, the Lab
  names, a destroyed Lab, an unknown name.
- `modules/observing/models/requests/test_record_sent_message_request.py` (3 functions, 5 cases): the three
  fields, each missing field, a field of the wrong type.
- `modules/observing/usecases/test_record_sent_message_usecase.py` (8): the record and presenter, the sorted
  names, the Lab pair in the shared folder, the topic cut, a self message, the unknown name and its problem, a
  config that does not load, and the line the real record store accepts.
- `modules/observing/test_observing_controller.py` (3 added): the DM from the bound sender, the mismatched
  session `CF207`, the User refused.
- `modules/talk/usecases/test_set_contacts_usecase.py` (6): the document and its path, the old list dropped, the
  other Role `CF201`, the unbound caller `CF207`, the same request id, a changed list `CF104`.
- `modules/talk/test_talk_controller.py` (2 added) and `test_talk_module.py` (1 changed): the entry and the
  refusal.
- `modules/guarding/models/requests/test_report_message_sent_request.py` (3 functions, 6 cases): the three
  fields, another tool, the four incomplete inputs.
- `modules/guarding/usecases/test_report_message_sent_usecase.py` (5): the report, another tool, an incomplete
  send, the runner down, the runner's refusal.
- `apps/test_hook_app.py` (2 added): the `post-tool-use` report and another tool.
- `shared/domain/rules/test_render_settings.py` (changed): the pinned `PostToolUse` entry.

**UAT (2026-11-01, `tests/uat/run/2026-11-01-13`):**
- TC-2.9-01 PASS: the hook exited 0 with no output; `channels/dm-delivery-manager-review-lead.jsonl` held one
  `channel.message` with `agent` `runner`, `from` `delivery-manager`, `to` `["review-lead"]`, `via`
  `send-message`; `records tail --channel` read the same line.
- TC-2.9-02 PASS: `Kokomi` mapped to `lab-1-validator` from Lab 1's `lab.created`; the file was
  `channels/dm-lab-1-dev-lab-1-validator.jsonl`, and `labs/lab-1/channels/` stayed absent.
- TC-2.9-03 PASS: no record and no new file; one health problem `dm-recipient` naming `delivery-manager` and
  `Sucrose`; `celestia status` counted it and `--json` carried the message.
- TC-2.9-04 PASS: the DM's call answered `{"path": "contacts.json"}`, the old `po` entry was gone, the old
  version was in `archive/contacts/`; the PO's call answered `CF201`, exit 3, and the file's checksum held.
- TC-2.9-05 PASS: all seven skills hold the two sentences; the renderer's `--check` exited 0.
- TC-2.9-06 BLOCKED: needs a Factory-launched Claude Code session, the User's GitHub App, keychain and product
  repo. TC-2.9-01 runs the same hook process against the real runner, which proves the report, the binding, the
  mapping and the record, not Claude Code's own call.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the leader
reviews the diff and commits.

Summary: a delivered `SendMessage` is now recorded. The `guarding` hook reports it as `hook.message-sent`; the
runner binds the sender from its process tree, maps the receiver's display name with the active Term Set and the
open Labs' `lab.created` lines, and appends one `channel.message` with `via` `send-message` to
`channels/dm-<id-a>-<id-b>.jsonl` (ids sorted). A name that maps to no Agent writes no record and opens one
`dm-recipient` health problem. The Delivery Manager's `celestia contacts set` replaces `.factory/contacts.json`
whole through the snapshot store; another Role is `CF201`. Every Role skill gains one line: message only your
contacts, never reply to a runner doorbell.

Files changed:
- `runtime/celestia/shared/domain/rules/channel.py:50` — `dm_channel`.
- `runtime/celestia/shared/domain/rules/display_names.py` — new: Term Set and Lab names to fixed ids.
- `runtime/celestia/shared/domain/rules/render_settings.py:18` — `PostToolUse` pinned.
- `runtime/celestia/modules/guarding/models/requests/report_message_sent_request.py` — new.
- `runtime/celestia/modules/guarding/usecases/report_message_sent_usecase.py` — new.
- `runtime/celestia/modules/guarding/guarding_controller.py:69`, `guarding_module.py:20`, `:39` — the entry.
- `runtime/celestia/apps/hook_app.py:36`, `:99` — the event.
- `runtime/celestia/modules/observing/models/requests/record_sent_message_request.py` — new.
- `runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py` — new.
- `runtime/celestia/modules/observing/observing_controller.py:36`, `observing_module.py:10`, `usecases/__init__.py`.
- `runtime/celestia/modules/talk/models/requests/set_contacts_request.py`, `models/presenters/contacts_presenter.py` — new.
- `runtime/celestia/modules/talk/usecases/set_contacts_usecase.py` — new.
- `runtime/celestia/modules/talk/talk_controller.py:51`, `talk_module.py:16`, `usecases/__init__.py`.
- `runtime/celestia/apps/runner_app.py:412`, `:418` — the wiring; the DM shares the one record store.
- `runtime/settings/*.json` (5) — the `PostToolUse` hook.
- `skills/factory-*/SKILL.md` (7) — the contacts and doorbell line.
- `tests/uat/` — six cases, the plan rows, the harness rows, the run in `2026-11-01-13`.

Review findings: no review subagent is available in this harness, so the pass is a self-review; the smells read
on the diff are listed in the Review Triage Log.

Residual risks: the `modules.md` mapping sentence disagrees with the AC (deferred, medium); a Lab pair's DM stays
shared (deferred, medium); a DM sent while the runner is down is not recorded (deferred, medium); the topic is
derived from the text (deferred, low); the hook matcher is `SendMessage` until Story 2.5 widens it (deferred,
low); `contacts set` request ids live in memory (deferred, low); Lab Roles have no settings template yet
(pre-existing, low); a text over 20,000 characters is refused (deferred, low). A real Agent's `SendMessage`
remains the User's UAT.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 4 findings — high 0, medium 0, low 4, false 0, maybe-false 0, accepted 4
- findings:
  - `[accepted]` **Duplicated Code:** the guarding and observing request models both name `session_id`, `to`
    and `text`. They validate two different surfaces with two error vocabularies (the hook's input and the
    RPC's params), and the guarding one lives in the hook app, which imports no runner module.
  - `[accepted]` **Long Parameter List:** `RecordSentMessageUseCase.__init__` takes the record store, the config,
    the health list and two injectable callables. `RecordAlertUseCase` has the same shape; the defaults keep the
    tests short.
  - `[accepted]` **Primitive Obsession:** the sender and receiver stay `str` agent ids. The canon says records
    keep fixed ids as strings, and every rule and repository in the tree reads them that way.
  - `[accepted]` **Speculative Generality:** `contacts.json` has no reader in the MVP. AD-3 makes the block
    post-MVP and the schema says "guidance only"; the story's third AC puts the rule in the Role skills, and the
    file is what that rule points at.
