---
title: 'Story 2.4: Handover Notes'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '4ce7e1439c5be88705d601d2ddc767e3d5793409'
warnings: []
deferred:
  - summary: >-
      Story 2.4 writes the checkpoint but does not ring for one: the runner's `CompactSessionUseCase`
      (checkpoint doorbell, `checkpoint_wait_min`, restore message, `quiet_baseline_cost_usd`) is Story 2.5.
      This Story only gives the doorbell its door: a `record_id` the doorbell can name and a record the runner
      can find by `scope`.
    evidence: |-
      `designs/05-claude-code-integration/compaction.md` "Flow" step 1 says the runner rings and waits for
      `handover.written` with `scope: checkpoint`; no timer entry reads it yet. `_api.json` `agent.handover.write`
      answers `record_id`, and the record carries `agent` and `scope`, so 2.5 can tail the caller's handover log
      for a checkpoint newer than the last compaction.
    location: runtime/celestia/modules/memory/usecases/write_handover_usecase.py
    severity: low
  - summary: >-
      The boot read is `celestia records tail --record handover --n 1`, which answers the newest line of the
      caller's handover log whatever its kind. `handover/notes.jsonl` holds `handover.written` only today, so
      the newest line is the newest note; a second kind written to that file later would need a read that
      filters by kind, and `agent.records.tail` has no `kind` field.
    evidence: |-
      `record_files.record_source("handover", agent_id=…)` names one log per Agent
      (`handover/notes.jsonl`), and `JsonlRecordRepository.tail` pages lines, not fields. The catalog's
      `handover` entry lists one kind (`handover.written`), so no other kind can be in that file now.
    location: runtime/celestia/shared/domain/rules/record_catalog.py
    severity: low
  - summary: >-
      `celestia handover write --text "a\nb"` stores the two characters `\` and `n`; the CLI passes a flag
      value unchanged and no shell expands `\n` inside double quotes. A note with real line breaks goes in as
      JSON on stdin, which is the form `_api.json` and the record examples use.
    evidence: |-
      TC-2.4-01 wrote the checkpoint with `--text "## Doing\n- merging 2-4"` and
      `agents/po/handover/notes.jsonl` holds `"text":"## Doing\\n- merging 2-4"`. The same run's epic and story
      notes came over stdin and hold real `\n` escapes in JSON. Changing the CLI would touch Story 2.1's flag
      rule for every command, so this Story records the behaviour instead.
    location: runtime/celestia/shared/transports/cli/agent_command.py
    severity: low
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/handover.written.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.handover.write.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/compaction.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** an Agent's session ends, or its context is compacted, and the work in progress goes with it. The
Role skills name `celestia handover write` but no runner module serves `agent.handover.write`, so the call
answers `CF999`; and no Role skill says how to read the note its last session left (FR-35, D23).

**Approach:** the `memory` module gains `WriteHandoverUseCase`, one entry on the controller it already owns. The
write appends one schema-checked `handover.written` record to the caller's own `<agent-dir>/handover/notes.jsonl`,
stamped with the fixed id the socket bound (AD-2) and never with input. The seven Role skills read the newest
note as boot step 1, through Story 2.3's `celestia records tail --record handover --n 1`; no new read endpoint.
`celestia records show --record handover --id <id>` (Story 2.3) reads one note whole by its id.

## Boundaries & Constraints

**Always:** the record's `agent` is the caller's bound fixed id; a process outside every session is `CF207`.
`<agent-dir>` comes from `record_files`, so a Lab Agent writes its Lab folder (D25). Every append goes through
`RecordRepository`, so the schema check and `CF104` idempotency stay in one place. `scope` is `epic`, `story` or
`checkpoint`; a note with any other scope is `CF101`, as is an `epic` note without `work_unit` or a `story` note
without `story_id`. The latest note comes first at boot, before any other read.

**Never:** a hand-written `agents/<id>/` path; a new `agent.handover.*` read; a hand-edited generated command
block in a Role skill; rebuilding `records show`; editing `designs/`, `epics.md`, `_bmad/` or the installed skills.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Epic note | `handover write` with `scope` `epic`, `work_unit` `epic-2` | one `handover.written` line in `agents/po/handover/notes.jsonl`, carrying `work_unit` | — |
| Story note | `scope` `story`, `story_id` `2-4` | the line carries `story_id` | — |
| Checkpoint | `scope` `checkpoint` | the line carries neither `work_unit` nor `story_id` | — |
| Unknown scope | `scope` `chapter` | nothing written | `CF101`, message names `scope` and the three values |
| Epic note, no work unit | `scope` `epic` only | nothing written | `CF101`, message names `work_unit` |
| Story note, no story id | `scope` `story` only | nothing written | `CF101`, message names `story_id` |
| Lab Agent | a shell bound to `lab-1-dev` | `.factory/labs/lab-1/agents/lab-1-dev/handover/notes.jsonl` | — |
| Caller outside a session | `Caller()` | nothing written | `CF207` |
| Same request id, same fields | a repeat call | the first record id, one line | — |
| Same request id, other fields | a repeat with a new `text` | nothing written | `CF104` |
| Boot read | a `po` session starts | step 1 tails the newest note of `po` | — |
| Read one note | `records show --record handover --id <id>` | the record whole, from any Agent's folder | `CF102` for an id in no file |

</frozen-after-approval>

## Code Map

**Module — new files** `runtime/celestia/modules/memory/`
- `models/requests/write_handover_request.py` — `WriteHandoverRequest`: `request_id`, `scope`, `text`, optional
  `work_unit` and `story_id`; `from_params` takes the id from `bound_agent` (`CF207` outside a session).
- `usecases/write_handover_usecase.py` — `WriteHandoverUseCase.execute`: `record_source("handover", agent_id=…)`,
  `Record.create(agent_id, "handover.written", request_id, fields, now)`, `RecordRepository.append`, and the
  answer's `record_id`.

**Changed**
- `runtime/celestia/modules/memory/memory_controller.py:51` — `handover_write`, the module's fifth entry.
- `runtime/celestia/modules/memory/memory_module.py:15` — `"agent.handover.write": controller.handover_write`.
- `runtime/celestia/modules/memory/usecases/__init__.py:12` — `WriteHandoverUseCase` in `USE_CASES`.
- `runtime/celestia/apps/runner_app.py:409` — `WriteHandoverUseCase(records)` on the one record store.
- `skills/factory-<role>/SKILL.md` (seven) — boot step 1 reads the newest Handover Note; the Agent Memory read
  moves to step 2 and `ToolSearch` to step 5; the stale "arrives with Story 2.4" note is replaced by the three
  scopes. The generated command block is untouched.

**Read-only evidence**
- `runtime/celestia/shared/domain/rules/record_catalog.py:24` already holds the `handover` entry
  (`kinds: ("handover.written",)`, root `agent`, path `handover/notes.jsonl`).
- `runtime/celestia/shared/domain/rules/record_files.py:26` `record_source` and `:74` `agent_dir` name the file a
  bound Agent owns, including D25's Lab folder; `:58` `record_globs` finds every Agent's handover log for
  `records show`.
- `runtime/celestia/shared/files/repositories/jsonl_record_repository.py:63` `append` validates the kind's schema
  and the `P_HANDOVER` conditionals, returns the first record of a repeated request id, and refuses a changed one
  with `CF104`.
- `runtime/celestia/modules/reading/usecases/show_record_usecase.py:45` `_by_id` already scans every file of a
  record name, which is how a note is read without knowing its writer.
- `runtime/celestia/shared/domain/rules/agent_commands.py:34` and `agent_command_catalog.py` already carry
  `celestia handover write` → `agent.handover.write`, generated from `_api.json` by Story 2.1.

## Tasks & Acceptance

**Execution:**
- `runtime/celestia/modules/memory/models/requests/write_handover_request.py` — NEW — the call's five fields.
- `runtime/celestia/modules/memory/usecases/write_handover_usecase.py` — NEW — the append.
- `runtime/celestia/modules/memory/memory_controller.py`, `memory_module.py`, `usecases/__init__.py` — the entry.
- `runtime/celestia/apps/runner_app.py` — build and register the use case.
- `skills/factory-*/SKILL.md` — seven boot sections read the note first.
- `runtime/celestia/modules/memory/usecases/test_write_handover_usecase.py` — NEW — four cases.
- `runtime/celestia/modules/memory/test_memory_controller.py`, `test_memory_module.py` — the entry, three
  refusals, and one `records show` round trip on the real store.

**Acceptance Criteria:**
- Given an Agent runs `celestia handover write` with `scope` `epic`, `story` or `checkpoint`, when the runner
  answers, then one `handover.written` record is appended to its own `<agent-dir>/handover/notes.jsonl`, stamped
  with its bound fixed id; a scope outside the three, an `epic` note without `work_unit` and a `story` note
  without `story_id` are refused with `CF101` and write nothing.
- Given a new session of that Agent starts, then boot step 1 of its Role skill reads the latest Handover Note,
  before any other read.
- Given `celestia records show --record handover --id <id>`, then the Agent gets that note in full.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **How the boot reads the note.** `_api.json` holds no `agent.handover.list`/`latest`, and the leader accepts
   a new read only if it is needed. It is not: `celestia records tail --record handover --n 1` defaults
   `agent_id` to the caller (`TailRecordsRequest.from_params`), reads the caller's own log, and answers the
   record's whole `to_dict`, so the note arrives complete. Boot step 1 names that command, and no endpoint was
   added.
2. **Boot order.** The spine's order is Handover Note, Agent Memory, User Priorities, Blueprint terms. The
   Handover read now fills step 1, so the Memory read is step 2, the Priorities step 3, the terms step 4, and
   `SendMessage`'s `ToolSearch` moves to step 5; nothing else changes in the order. TC-2.2-05 asserted the
   Memory read in step 3 (true while the Handover read was a placeholder) and now asserts step 2.
3. **`scope` is the schema's.** `_api.json` holds the enum, so Story 2.1's input check answers `CF101` before the
   handler; the `P_HANDOVER` schema holds the same enum and the two conditionals, so the store answers `CF101`
   again for a call that reached the handler directly. No Python tuple of scopes is kept: a second copy would
   drift from the design.
4. **The checkpoint link.** The answer is `record_id`, the record carries `agent` and `scope`, and `compaction.md`
   needs exactly that: the doorbell names the id, the focus note carries it, and the restore message reads it
   back with `records show`. Story 2.5 adds nothing to the record.
5. **`work_unit` and `story_id` are written only when given.** The two schemas require them for `epic` and
   `story`; a `checkpoint` that omits both writes neither, which is the shape the design's checkpoint example
   shows.
6. **The boot prose teaches the three scopes.** The old "arrives with Story 2.4" sentence is gone; in its place
   the skill names `--scope epic`, `--scope story` and `--scope checkpoint`, because the checkpoint doorbell of
   Story 2.5 uses the flag form and the Agent must know which scope it is being asked for.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass
- `uv run --no-project tools/render_agent_commands.py --check` — expected: no output, exit 0

**UAT:** `tests/uat/testcases/TC-2.4-*.md`, run folder `tests/uat/run/2026-11-01-11`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 587 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1858 passed in 10.76s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail
- `uv run --no-project tools/render_agent_commands.py --check`: no output, exit 0

**Tests added (9):**
- `test_write_handover_usecase.py` (4): the epic note and its fields, the story note, the Lab Agent's
  checkpoint path, `CF207` outside a session.
- `test_memory_controller.py` (5 new): the story note on the real store, a checkpoint with no optional field, a
  bad scope as `CF101` with nothing written, an epic note without `work_unit` as `CF101`, and `records show`
  reading the note whole by its id.

**UAT (2026-11-01, `tests/uat/run/2026-11-01-11`):**
- TC-2.4-01 PASS: three writes answered `record_id`s and exit 0 and appended `epic` (with `work_unit`), `story`
  (with `story_id`) and `checkpoint` (neither) to `agents/po/handover/notes.jsonl`, every line `agent` `po`; a
  repeat answered the first id and added no line; `--scope chapter`, an `epic` note without `--work-unit` and a
  `story` note without `--story-id` answered `CF101`, exit 2, and wrote nothing.
- TC-2.4-02 PASS: a shell bound to `lab-1-dev` wrote
  `labs/lab-1/agents/lab-1-dev/handover/notes.jsonl`, no file under `agents/lab-1-dev/`, and its own
  `records tail --record handover --n 1` answered that note whole.
- TC-2.4-03 PASS: `records show --record handover --id` answered the `po` note and the Lab checkpoint whole,
  exit 0; an id in no file answered `CF102`, exit 2.
- TC-2.4-04 PASS: all seven Role skills read the Handover Note in step 1 with
  `celestia records tail --record handover --n 1`; the four reads keep the spine's order; the Memory read is step
  2; `tools/render_agent_commands.py --check` printed nothing and exited 0.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 3 findings — high 0, medium 0, low 1, false 0, maybe-false 0, accepted 3
- findings:
  - `[accepted]` **Long Parameter List:** `MemoryController.__init__` takes five use cases. The module's
    controller holds one entry per method (guide §7.6) and the composition root injects each use case, which is
    the pattern the four entries already used; a container or a dict would hide the wiring the runner shows in
    one place.
  - `[accepted]` **Duplicated Code:** `_fields` has the shape of `add_diary_entry_usecase._fields`. The four
    lines map a different contract (two optional keys with their own schema conditionals), and a shared mapper
    would hide the fields `--help` prints.
  - `[accepted]` **Data Clumps:** `WriteHandoverRequest` carries `agent_id` and `request_id` like the three write
    requests beside it. A base class would add a layer to four frozen dataclasses with no shared behaviour;
    Story 2.2 accepted the same shape.
  - `[accepted]` **Speculative Generality** check: no `handover` domain rule was written. The record schema owns
    the enum and the conditionals, and the boot reads Story 2.3's `records tail`; a rule module would hold one
    constant.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the leader
reviews the diff and commits.

Summary: `agent.handover.write` is served by the `memory` module. The write appends one `handover.written` record
to the caller's own `<agent-dir>/handover/notes.jsonl` with `scope` `epic`, `story` or `checkpoint`, stamped with
the id the socket bound, and answers `record_id`. The seven Role skills read the newest note first at boot with
`celestia records tail --record handover --n 1`; `celestia records show --record handover --id <id>` reads one
note whole. No new read endpoint was needed.

Files changed:
- `runtime/celestia/modules/memory/models/requests/write_handover_request.py` — new: the five fields.
- `runtime/celestia/modules/memory/usecases/write_handover_usecase.py` — new: the append.
- `runtime/celestia/modules/memory/memory_controller.py` — `handover_write`.
- `runtime/celestia/modules/memory/memory_module.py` — `agent.handover.write`.
- `runtime/celestia/modules/memory/usecases/__init__.py` — `USE_CASES`.
- `runtime/celestia/apps/runner_app.py` — build and register the use case.
- `skills/factory-<role>/SKILL.md` (seven) — boot step 1 reads the note.
- `runtime/celestia/modules/memory/usecases/test_write_handover_usecase.py`, `test_memory_controller.py`,
  `test_memory_module.py` — the tests above.
- `tests/uat/` — four cases, four plan rows, the harness row, the known-limitation note, TC-2.2-05's step number,
  and the run in `2026-11-01-11`.

Review findings: 0 patches applied, 0 rejected, 3 accepted with their reasons. No finding was high or medium, so
`followup_review_recommended` is `false`.

Residual risks: Story 2.5 must still ring for the checkpoint and find it by `scope` (deferred, low); the boot
read pages lines, not kinds, so a second kind in `handover/notes.jsonl` would need a new read (deferred, low); a
`--text` flag stores a literal `\n`, so a markdown note goes over stdin (deferred, low). No review subagent was
available in this harness, so the review pass is a self-review.
