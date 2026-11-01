---
title: 'Story 2.2: Agent Diary and Memory'
type: 'feature'
created: '2026-11-01'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '3dd7cb6038776296557f3cb7ca29be384bbb9649'
warnings: []
deferred:
  - summary: >-
      The launch, inbox and stop writers still write `agents/<id>/` for a Lab Agent, so a Lab Agent's
      `sessions.jsonl` and `inbox.jsonl` live in the shared folder while its Diary and Memory now live in
      its Lab folder. Story 2.2 writes both new files through `agent_dir` (D25), as the readers already read
      them; Epic 4 moves the older writers when Labs exist.
    evidence: |-
      `runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:177`,
      `.../usecases/refresh_session_status_usecase.py:190` and `.../usecases/advance_stop_usecase.py:147`
      append to `f"agents/{agent_id}/sessions.jsonl"`; `runtime/celestia/shared/domain/rules/inbox.py:12`
      returns `f"agents/{agent_id}/inbox.jsonl"`. This Story takes both paths from
      `record_source(..., agent_id=...)`, which is `record_files.agent_dir` plus the catalog path, so
      `lab-1-dev` writes `labs/lab-1/agents/lab-1-dev/{diary,memory}/entries.jsonl`; TC-2.2-04 measured it.
      Resolved by batch A (2026-11-03): the three session writers and `inbox_log` use `agent_dir`, with a
      test that a stop ends a Lab session into `labs/lab-1/agents/lab-1-dev/`.
      No Lab Agent exists before Epic 4, so the mismatch stays invisible. Story 2.3 carries the same item.
    location: runtime/celestia/shared/domain/rules/record_files.py
    severity: resolved
  - summary: >-
      `agent.memory.list` has no page field, so a Memory cut at the 25,000-token cap cannot be continued.
      The Agent gets the newest notes that fit and a message that names the cut.
    evidence: |-
      `designs/03-ingress-api/_api.json` `agent.memory.list` holds `input: {"properties": {}}`, so the call
      takes no `n` or `limit`. `_api.json` names no page cap either. The answer therefore uses Story 2.3's
      `OUTPUT_TOKEN_CAP` rule: TC-2.2-03 measured 23 of 200 notes returned, 71,945 characters of JSON,
      about 23,982 tokens by the documented three-characters-per-token estimate, with
      `Stopped at the 25,000-token cap: returned the newest 23 of 200 notes`.
    location: runtime/celestia/modules/memory/usecases/list_memory_usecase.py
    severity: low
  - summary: >-
      A decision without a reason is refused by the `_api.json` conditional schema, so its message is the
      schema's, not the sentence in `agent.diary.add.md`'s example. The code and the named field match.
    evidence: |-
      `_api.json` `agent.diary.add` carries `allOf: [{if: {entry: decision}, then: {required: [reason]}}]`;
      Story 2.1's input check runs before the handler, so the answer is
      `{"status": "invalid", "code": "CF101", "message": "'reason' is a required property; fix the named
      field and call again"}`, exit 2, and no record is written (TC-2.2-01). The design's example shows
      `reason is required for a decision; add it and call again`. Reaching that sentence would need either a
      design change (drop the conditional and let the handler refuse) or a Story 2.1 message change; neither
      is 2.2's to make, and the acceptance criterion asks only for `CF101` naming `reason`.
    location: .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/_api.json
    severity: low
  - summary: >-
      `designs/01-project-structure/modules.md` still lists four `memory` entries; `agent.memory.list` is
      the fifth. `_api.json` and the generated catalog carry it, and the Role skills list it, so the design
      subfolder is behind the API file. `designs/` is not edited during a build.
    evidence: |-
      `designs/01-project-structure/modules.md:224` names `agent.diary.add`, `agent.memory.add`,
      `agent.memory.retire` and `agent.handover.write` for `MemoryController`; `_api.json` now holds
      `agent.memory.list` with `useCase: ListMemoryUseCase`, which `MemoryController` serves. `designs/README.md`
      wins over a design subfolder, and the API file is the endpoint list, so the code follows it. Propose the
      `modules.md` row with `bmad-correct-course`.
    location: .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md
    severity: low
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/agent-commands.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/error-codes.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** an Agent forgets everything when its session ends. It cannot record what it did, why it decided
something, or what it learned, and it cannot keep a short lasting note that its next session reads. `celestia
diary add`, `celestia memory add`, `celestia memory list` and `celestia memory retire` are in the Role skills
but no runner module serves them, so every call answers `CF999` (FR-21, FR-36, NFR-6).

**Approach:** one `memory` module serves the four commands, one entry per JSON-RPC method. Each write appends
one schema-checked record to the caller's own `<agent-dir>` log, stamped with the fixed id the socket bound
(AD-2) and never with input. `memory list` answers the notes a later retirement has not named, newest first,
under the 25,000-token cap. The seven Role skills name `celestia memory list` in the boot section, third in
the spine's read order.

## Boundaries & Constraints

**Always:** the record's `agent` is the caller's bound fixed id. `<agent-dir>` comes from
`record_files.agent_dir`, the same rule the readers use. Every append goes through `RecordRepository`, so the
schema check and `CF104` idempotency stay in one place. `memory retire` appends; nothing deletes a note. A
retired id the log does not hold is still recorded, because the reader ignores it.

**Never:** a hand-written `agents/<id>/` path; a tokenizer dependency; a hand-edited generated command block in
a Role skill; editing `designs/`, `epics.md`, `_bmad/` or the installed skills.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Journal entry | `diary add --entry journal --text …` from `po` | one `diary.journal` line in `agents/po/diary/entries.jsonl` | — |
| Decision | `--entry decision --reason … --story-id 2-2` | one `diary.decision` line carrying reason and story | — |
| Decision without reason | `--entry decision`, no `reason` | nothing written | `CF101`, message names `reason` |
| Lesson | `--entry lesson --refs '["…"]'` | one `diary.lesson` line carrying `refs` | — |
| Memory note | `memory add --topic … --text …` | one `memory.added` line in `agents/<id>/memory/entries.jsonl` | — |
| Retire a note | `memory retire --retires <uuid7> --reason …` | one `memory.retired` line; the note stays | — |
| Retire an unknown id | `--retires` an id of this log or of none | still appends the retirement | — |
| Retire another Agent's note | `--retires` an id in another Agent's Memory log | nothing written | `CF303` |
| Active Memory | two notes, one retired | one entry: `id`, `topic`, `text`, `time` | — |
| Long Memory | 200 notes of 3,000 characters | the newest notes that fit, message names the cut | — |
| Empty Memory | no log, or every note retired | `entries: []`, message `No notes` | — |
| Lab Agent | a shell bound to `lab-1-dev` | `.factory/labs/lab-1/agents/lab-1-dev/…` | — |
| Caller outside a session | `Caller()` | nothing written or read | `CF207` |
| Same request id, same fields | a repeat call | the first record id, one line | — |
| Same request id, other fields | a repeat with a new `topic` | nothing written | `CF104` |

</frozen-after-approval>

## Code Map

**Domain — new**
- `runtime/celestia/shared/domain/rules/agent_memory.py` — `ADDED`, `RETIRED`, `active_notes`: the added
  notes no `memory.retired` names, newest first, skipping a note with no `topic` or `text`. Pure.

**Module — new** `runtime/celestia/modules/memory/`
- `memory_controller.py` — `MemoryController`, four entries: `diary_add`, `memory_add`, `memory_list`,
  `memory_retire`.
- `memory_module.py` — `rpc_methods`: `agent.diary.add`, `agent.memory.add`, `agent.memory.list`,
  `agent.memory.retire`, in the API's order.
- `models/requests/agent_call.py` — `bound_agent`: the caller's fixed id, `CF207` outside a session.
- `.../add_diary_entry_request.py` — the call's fields and `kind` (`diary.journal` | `diary.decision` |
  `diary.lesson`); `add_memory_request.py`, `retire_memory_request.py`, `list_memory_request.py`.
- `models/presenters/record_written_presenter.py` — `{"record_id": …}`; `memory_presenter.py` —
  `{"entries": [{id, topic, text, time}]}` and `No notes`.
- `usecases/{add_diary_entry,add_memory,list_memory,retire_memory}_usecase.py` and `__init__.py`
  (`USE_CASES`).

**Changed**
- `runtime/celestia/apps/runner_app.py` — build `MemoryController` on the one record store and the Factory
  root, and register `memory_module.rpc_methods`.
- `skills/factory-<role>/SKILL.md` (seven) — boot step 3 runs `celestia memory list`; the trailing note now
  says only the Handover Note arrives later. The generated command block is untouched.

**Read-only evidence**
- `runtime/celestia/shared/domain/rules/record_files.py:26` `record_source` and `:74` `agent_dir` already
  name the file a bound Agent owns, including D25's Lab folder; `:58` `record_globs` finds every Agent's
  Memory log for the `CF303` check.
- `runtime/celestia/shared/domain/rules/record_read.py:38` `fit` and `:25` `OUTPUT_TOKEN_CAP` already hold
  the size rule Story 2.3 built; `:48` `matches` is not reused here.
- `runtime/celestia/shared/files/repositories/jsonl_record_repository.py:63` `append` already validates the
  kind's schema, returns the first record of a repeated request id, and refuses a changed one with `CF104`.

## Tasks & Acceptance

**Execution:**
- `runtime/celestia/shared/domain/rules/agent_memory.py` — NEW — the active-set rule.
- `runtime/celestia/modules/memory/` — NEW — controller, module, four requests, two presenters, four use
  cases, `USE_CASES`.
- `runtime/celestia/apps/runner_app.py` — build and register the controller.
- `skills/factory-*/SKILL.md` — seven boot sections name `celestia memory list`.
- `runtime/celestia/shared/domain/rules/test_agent_memory.py` — NEW — the rule, six cases.
- `runtime/celestia/modules/memory/usecases/test_*.py`, `test_memory_controller.py`,
  `test_memory_module.py` — NEW — the four use cases, their refusals, and one round trip on the real store.

**Acceptance Criteria:**
- Given an Agent runs `celestia diary add` with `entry` `journal`, `decision` or `lesson`, when the runner
  answers, then one `diary.*` record is appended to its own `<agent-dir>/diary/entries.jsonl`, stamped with
  its bound fixed id; a `decision` without `reason` is refused with `CF101` naming `reason` and writes
  nothing.
- Given an Agent runs `celestia memory add` or `celestia memory retire`, then a `memory.added` or
  `memory.retired` record is appended to its own `<agent-dir>/memory/entries.jsonl`; retiring appends and the
  note stays.
- Given a shared Agent, `<agent-dir>` is `.factory/agents/<id>/`; for a Lab Agent it is
  `.factory/labs/<lab-id>/agents/<id>/`.
- Given an Agent starts a session, its Role skill loads its active Memory (added minus retired) as part of
  the boot read order: `celestia memory list`, after the Handover Note and before the User Priorities.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **Where `memory list` lives.** The leader added `agent.memory.list` to `_api.json` and the generated
   catalog, because the boot read needs the active set and `records tail --record memory` answers the raw
   log. `modules.md` names no fifth entry for `MemoryController` (deferred item 4, a design-doc gap).
2. **How the active set is computed.** `active_notes` reads one log oldest first, collects the ids under
   `memory.retired`, and answers the `memory.added` records not in that set, newest first. A retirement of an
   id the log does not hold changes nothing, which is what keeps `memory retire` of a foreign id harmless.
3. **The cap.** `agent.memory.list` has no page field, so the 25,000-token rule of `agent-commands.md` is the
   only bound. `fit` measures each `Record`, which carries the envelope the answer drops, so the estimate is
   conservative. The message names the cut without offering a page, because the call has none.
4. **`CF303` on retire.** The API names it for a note another Agent owns. The check scans every other Agent's
   Memory log through `record_globs("memory")` and refuses when the id is there; an id in no log is still
   recorded, as the acceptance criterion requires.
5. **`<agent-dir>`.** Both writes take their path from `record_source("diary" | "memory", agent_id=…)`, so the
   folder rule and the file name come from the catalog and `record_files`, never from a literal string.
6. **The response key.** `_api.json` answers `record_id`, while `talk`'s `RecordWrittenPresenter` answers
   `id`; the memory module has its own presenter for the API's key rather than reusing `talk`'s.
7. **The decision rule is the schema's.** The `allOf` conditional in `_api.json` refuses a decision without a
   reason before the handler runs, so Story 2.1's input check decides (`CF101`), and the message is the
   schema's rather than the design example's sentence (deferred item 3).
8. **The boot wording.** Step 3 stays "Read your Agent Memory" and adds the command, so the read order stays
   readable and the Agent knows which call answers it. The old "arrive with later Stories" note now names only
   the Handover Note (Story 2.4).

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-2.2-*.md`, run folder `tests/uat/run/2026-11-01-10`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 583 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1849 passed
- `node --test "installer/**/test_*.mjs"`: 36 passed

**UAT (2026-11-01, `tests/uat/run/2026-11-01-10`):**
- TC-2.2-01 PASS: three calls answered `record_id` and exit 0; `agents/po/diary/entries.jsonl` held
  `diary.journal`, `diary.decision` (with `reason` and `story_id` `2-2`) and `diary.lesson`, every `agent`
  `po`; a decision without `--reason` answered `CF101` naming `reason`, exit 2, and wrote no line.
- TC-2.2-02 PASS: two `memory.added` and two `memory.retired` lines in
  `agents/po/memory/entries.jsonl`; the retired note's line stayed; the retirement of an unknown id was
  recorded.
- TC-2.2-03 PASS: `memory list` as `po` answered the one note the retirement did not name; as
  `operations-director` over 200 notes of 3,000 characters it answered 23 entries newest first, 71,945
  characters, with `Stopped at the 25,000-token cap: returned the newest 23 of 200 notes`.
- TC-2.2-04 PASS: a shell bound to `lab-1-dev` wrote
  `labs/lab-1/agents/lab-1-dev/{diary,memory}/entries.jsonl` and no file under `agents/lab-1-dev/`.
- TC-2.2-05 PASS: all seven Role skills name `celestia memory list` in step 3 and keep the order Handover
  Note, Agent Memory, User Priorities, Blueprint terms; `tools/render_agent_commands.py --check` found no
  drift.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 6 findings — high 0, medium 0, low 2, false 0, maybe-false 0, accepted 4
- findings:
  - `[low]` `[patch]` **`MemoryPresenter.of_notes` had one caller.** The use case already holds a list;
    the classmethod and its `Iterable` conversion bought nothing and are gone.
  - `[low]` `[patch]` **The list's `_message` repeated Story 2.3's sentence.** It now names the cut without
    `pass a smaller n`, because the call has no page to shrink, and the spec records the different wording.
  - `[accepted]` **Duplicated Code:** `bound_agent` is four lines that `reading`'s `record_call.caller_agent`
    already holds, and `talk`'s `ReadInboxRequest.of` holds again. Each module refuses `CF207` in its own
    request model, which is the pattern Stories 1.12 and 2.3 set; a shared home would couple two modules for
    one `if`.
  - `[accepted]` **Duplicated Code:** the four `from_params` bodies read similarly. They map four different
    contracts; a generic mapper would hide the fields `--help` prints.
  - `[accepted]` **Data Clumps:** the three write requests carry `agent_id` and `request_id`. A base class
    would add a layer to three frozen dataclasses with no shared behaviour.
  - `[accepted]` **Speculative Generality** check: `USE_CASES` has no caller yet, but the design names it as
    every module's export, and `reading` ships the same list.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the
leader reviews the diff and commits.

Summary: four `agent.*` methods are served by a new `memory` module. `diary add` appends one `diary.journal`,
`diary.decision` or `diary.lesson` record, `memory add` one `memory.added`, `memory retire` one
`memory.retired`, all in the caller's own `<agent-dir>` from `record_files`, stamped with the id the socket
bound. `memory list` answers the notes no retirement names, newest first, under Story 2.3's 25,000-token cap.
The seven Role skills run `celestia memory list` third in the boot read order.

Files changed:
- `runtime/celestia/shared/domain/rules/agent_memory.py` — new: `active_notes`.
- `runtime/celestia/modules/memory/` — new: controller, module, four requests, one `bound_agent` helper, two
  presenters, four use cases, `USE_CASES`.
- `runtime/celestia/apps/runner_app.py` — build `MemoryController` and register its four methods.
- `skills/factory-<role>/SKILL.md` (seven) — boot step 3 names `celestia memory list`.
- Tests: `test_agent_memory.py` (6), `test_add_diary_entry_usecase.py` (9),
  `test_add_memory_usecase.py` (3), `test_list_memory_usecase.py` (7), `test_retire_memory_usecase.py` (5),
  `test_memory_controller.py` (6), `test_memory_module.py` (3).
- `tests/uat/` — five cases, five test-plan rows, the harness row, the run in `2026-11-01-10`.

Review findings: 2 patches applied (the one-call presenter seam, the list's cut message),
0 rejected, 4 accepted with their reasons. No patch was high or medium, so `followup_review_recommended` is
`false`.

Residual risks: a Lab Agent's older session and inbox files stay in the shared folder until Epic 4 (deferred,
medium); a Memory cut at the cap cannot be paged, because the API gives the call no page field (deferred,
low); the decision-without-reason message is the schema's, not the design example's (deferred, low);
`modules.md` does not list the fifth `memory` entry (deferred, low). No review subagent was available in this
harness, so the review pass is a self-review.
