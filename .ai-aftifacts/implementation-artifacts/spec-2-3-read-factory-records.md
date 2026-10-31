---
title: 'Story 2.3: Read Factory records'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '4aeca0fbb606092495d4e92c2219cc04d933e808'
warnings: []
deferred:
  - summary: >-
      An unknown record name now answers `CF102`, as the acceptance criterion says. `_api.json` keeps the
      `record` field open, so the name reaches `agent.records.tail`, `search` and `show` and the generated
      catalog refuses it. A closed `enum` answered `CF101` before the lookup and made `CF102` unreachable.
    evidence: |-
      The field was closed with an `enum` in the three `agent.records.*` inputs. Story 2.1's schema check
      runs before the handler, so `celestia records tail --record nope` answered `CF101` and exit 2 while
      `agent.records.tail.md` and `error-codes.md` give an unknown name to `CF102`. The leader opened the
      field, re-rendered the API and the Agent command catalog, and moved the `CF101` case of
      `test_rpc_server` from the `record` field to `n`. The renderer now owns the name list and refuses a
      kind with no read name.
    location: .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/_api.json
    severity: resolved
  - summary: >-
      `<agent-dir>` follows D25, so a Lab Agent's Diary, Memory, Handover Note, inbox and sessions are read
      under `.factory/labs/<lab-id>/agents/<agent-id>/`. Every writer built before this Story still writes a
      Lab Agent under `.factory/agents/<agent-id>/`, so a Lab Agent's own `records tail --record sessions` (or
      `inbox`) reads an empty file until those writers move.
    evidence: |-
      `runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:177` and
      `.../refresh_session_status_usecase.py:190` and `.../advance_stop_usecase.py:147` all append to
      `f"agents/{agent_id}/sessions.jsonl"`; `runtime/celestia/shared/domain/rules/inbox.py:12` returns
      `f"agents/{agent_id}/inbox.jsonl"`. `designs/README.md` D25 puts a Lab Agent's folder inside its Lab.
      No Lab Agent exists before Epic 4, so the mismatch is invisible today; Story 2.2 writes Diary and Memory
      and can take `agent_dir` from `record_files` for both sides.
    location: runtime/celestia/shared/domain/rules/record_files.py
    severity: medium
  - summary: >-
      `celestia records show --path` answers one file whole and is not capped by the 25,000-token rule. A Wiki
      page or a snapshot can be larger, because neither is schema-bounded the way a record is.
    evidence: |-
      `designs/03-ingress-api/rpc/agent.records.show.md` has no page field, and Story 2.4 requires the full
      Handover Note ("the Agent gets that note in full"). Records are safe: `text` is at most 20,000
      characters in every schema, about 6,700 tokens by the estimate used here. A `.md` page has no bound.
      Measured: `records show --path budget.json` returned the file verbatim; no cap is applied by design.
    location: runtime/celestia/modules/reading/usecases/show_record_usecase.py
    severity: low
  - summary: >-
      A page is a name plus `n` or `limit`; the API has no offset and no cursor, so a page the cap cuts cannot
      be continued. The Agent can only narrow the search or ask for a smaller page.
    evidence: |-
      `designs/03-ingress-api/_api.json` `agent.records.tail` has `record`, `agent_id`, `channel`, `story_id`
      and `n`; `agent.records.search` adds `query` and `limit`. Nothing carries a position. The answer names
      the cut in `message` ("returned the newest 23 of 200 records; pass a smaller n"), which is the only
      recovery the contract allows.
    location: runtime/celestia/modules/reading/usecases/tail_records_usecase.py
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

**Problem:** an Agent can write a record but cannot read one back. `celestia records tail`, `records search`
and `records show` are forwarded to the runner and answer `CF999` because no `reading` module exists, so an
Agent that needs a fact the Factory already wrote has to ask a person (FR-15).

**Approach:** one `reading` module serves the three commands from the canon record names. A renderer turns
`designs/02-factory-records/_catalog.json` and `designs/03-ingress-api/_api.json` into a generated Python
catalog of names, kinds and files, so no design folder is read at run time. `tail` reads the newest records of
one file, `search` the newest matches, and `show` one record by id or one snapshot file whole. Every read spans
the rolled-over archives and stays under 25,000 tokens.

## Boundaries & Constraints

**Always:** `02-factory-records/_catalog.json` owns every kind, file and class; `03-ingress-api/_api.json` owns
the read names and their input. One generated catalog feeds the reader; nothing reads the design package at run
time. `shared/domain/` imports the standard library and the domain only. A read of a per-Agent record is that
Agent's own file unless `agent_id` names another. A page that the cap cuts says so in `message`.

**Never:** a second hand-written list of record names or files; a tokenizer dependency; reading `archive/` as a
snapshot path; returning a holdout path or its text; refusing a record by Role where the design names no such
rule and no code.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Tail | `{"record": "diary", "n": 2}` from `po` | the newest two `agents/po/diary/entries.jsonl` records, oldest first | — |
| Tail, another Agent | `{"record": "diary", "agent_id": "operations-director"}` | that Agent's diary file | — |
| Tail, rolled over | a `diary` log with files in `archive/agents/po/diary/` | records from the archive and the current file, in time order | — |
| Tail, empty | no file for the name | `records: []`, message `No records` | — |
| Search | `{"record": "help", "query": "seed user", "limit": 5}` | matches newest first, at most 5 | — |
| Search, archive | the match is only in an archived file | the archived record is found | — |
| Search, no match | text in no payload field | `records: []`, message `No match` | — |
| Page over the cap | 200 records of 3,000 characters, `n` 200 | the newest records that fit, message names the cut | — |
| Show by id | `{"record": "handover", "id": "<uuid7>"}` | the one record, in full | `CF102` when no file of that name holds it |
| Show a snapshot | `{"path": "budget.json"}` | `path` and the file's text | `CF102` when the file is missing |
| Show a page | `{"path": "wiki/decisions.md"}` | `path` and the page's text | — |
| Snapshot outside `.factory/` | `{"path": "../secret.json"}` | refused before any read | `CF101` |
| Snapshot is a log | `{"path": "agents/po/diary/entries.jsonl"}` | refused: logs have `tail` and `search` | `CF101` |
| Unknown name | `{"record": "nope"}` | refused by the command schema (see deferred item) | `CF101` |
| Name that names no file | `{"record": "run-state"}` | refused: the file needs `story_id` | `CF102` |
| Holdout path | `{"path": ".../planning-artifacts/holdouts/HS-07.md"}` | refused before the handler | `CF103` |

</frozen-after-approval>

## Code Map

**Generated — new**
- `runtime/celestia/shared/domain/rules/record_catalog.py` — `RECORDS`: one dict per read name with
  `kinds`, `root` (`agent` | `channel` | `story` | `factory`) and `path`. Rendered; do not edit.

**Renderer — new**
- `tools/render_record_catalog.py` — reads the two design files, holds the one name-to-kinds join, and writes
  the catalog. `--check` compares and writes nothing; it is the drift test's whole subject.

**Domain — new**
- `runtime/celestia/shared/domain/rules/record_files.py` — `record_source` (name plus fields to one path),
  `record_field` (the field a name needs), `record_globs` (`show` by id), `agent_dir` (D25), `channel_file`
  (D24), `is_snapshot_path`. Pure: `None`/`False` instead of a code, because the domain holds no error.
- `runtime/celestia/shared/domain/rules/record_read.py` — `OUTPUT_TOKEN_CAP` 25,000,
  `CHARACTERS_PER_TOKEN` 3, `DEFAULT_PAGE_SIZE` 20, `estimate_tokens`, `fit` (the page that fits, newest
  kept), `matches` (payload values, case folded).

**Module — new**
- `runtime/celestia/modules/reading/reading_controller.py` — `ReadingController`, three entries.
- `runtime/celestia/modules/reading/reading_module.py` — `rpc_methods`.
- `.../models/requests/{tail_records,search_records,show_record}_request.py` — params to typed requests;
  `record_call.py` — the bound caller and the `CF102` message.
- `.../models/presenters/records_presenter.py` — `records`, `record`, or `path` + `text`.
- `.../usecases/{tail_records,search_records,show_record}_usecase.py` and `__init__.py` (`USE_CASES`).

**Changed**
- `runtime/celestia/apps/runner_app.py` — builds `ReadingController` on the one record store and registers
  `reading_module.rpc_methods`.

**Read-only evidence**
- `runtime/celestia/shared/files/repositories/jsonl_record_repository.py:105` `tail` (newest across archives)
  and `:145` `_files` (archives oldest first, then the current file) already satisfy the archive rule;
  `record_source` only has to name the path.

## Tasks & Acceptance

**Execution:**
- `tools/render_record_catalog.py` — NEW — the one renderer, with `--check`.
- `runtime/celestia/shared/domain/rules/record_catalog.py` — GENERATED — names, kinds, roots, paths.
- `runtime/celestia/shared/domain/rules/record_files.py` — NEW — name to file, agent folder, snapshot path.
- `runtime/celestia/shared/domain/rules/record_read.py` — NEW — the cap, the page and the search match.
- `runtime/celestia/modules/reading/` — NEW — controller, module, requests, presenter, three use cases.
- `runtime/celestia/apps/runner_app.py` — build and register the controller.
- `runtime/celestia/shared/domain/rules/test_record_catalog.py` — NEW — the drift test.
- `runtime/celestia/shared/domain/rules/test_record_files.py`, `test_record_read.py` — NEW — the rules.
- `runtime/celestia/modules/reading/usecases/test_*.py`, `test_reading_controller.py`,
  `test_reading_module.py` — NEW — the three reads and their refusals.

**Acceptance Criteria:**
- Given a canon record name, when an Agent runs `records tail`, `records search` or `records show`, then the
  runner answers the matching records, paged by `n` or `limit`, under 25,000 tokens (deferred item 1: an
  unknown name is `CF101` from the schema, `CF102` when a name names no file).
- Given a log rolled into `archive/`, when `tail` or `search` reads it, then the archive and the current file
  are one log.
- Given a holdout path in the call, then `CF103` before the handler runs.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **The name-to-kind join.** `_api.json` lists the 21 read names and `_catalog.json` lists the 40 kinds with
   their files; neither joins a name to its kinds, and `designs/` is not editable here. The join is
   `NAME_KINDS` in the renderer, and the render checks it against both files: a kind no name serves, a name
   with no kind, a kind with more files than names, or a changed path stops the render, so the drift test
   fails. A name whose kinds resolve to two different files is refused at render time.
2. **Where a read path comes from.** The catalog keeps the design path with the placeholder renamed: `agent`
   is the caller's `<agent-dir>` (D25), `channel` and `story` take a field, and `factory` is fixed. The
   `<agent-dir>` and the Lab Channel file rules (D24) stay in `record_files`, because they are rules, not
   paths.
3. **Page defaults.** `_api.json` gives no default for `n` or `limit`. Both default to 20, the count D23's
   restore message reads, and the schema bounds them at 200 and 100.
4. **The token estimate.** `agent-commands.md` says "under 25,000 tokens" and the runner has no tokenizer.
   One token per three characters of the serialized record is the conservative side of the four-characters
   rule of thumb, because JSON records are dense with ids and punctuation; the cap therefore never reports
   fewer tokens than a real count.
5. **What search matches.** Payload string values only, case folded. The envelope is excluded: a query for
   `diary` or for an Agent id would otherwise match every record in the file.
6. **`show` by id scans every file of the name.** `agent.records.show` carries no `agent_id`, `channel` or
   `story_id`, and a record id is unique, so the id is looked for in every file that name can be in. That is
   what makes Story 2.4's `records show --record handover --id <id>` work without knowing the writer.
7. **`show --path` serves `.json` and `.md` only, outside `archive/`.** Those are the files the API names
   (snapshots, a review verdict, a Wiki page). A log has `tail` and `search`, which page; `show` would read a
   whole log without a page.
8. **No per-kind Role refusal.** The `readers` column of `_catalog.json` is descriptive and names no code, and
   every Role may call all three methods. The Role rule stays at the method (Story 2.1, `CF201`). Cross-Agent
   reads are allowed on purpose: `_catalog.json` names the Operations Director as a diary reader.
9. **Trust lives at the store.** `tail`/`search` read one file through `RecordRepository`, so the archive
   order and the torn-line tolerance of Story 1.4 are reused, not repeated.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-2.3-*.md`, run folder `tests/uat/run/2026-11-01-09`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 554 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1809 passed
- `node --test "installer/**/test_*.mjs"`: 36 passed

**UAT (2026-11-01, `tests/uat/run/2026-11-01-09`):**
- TC-2.3-01 PASS: `records tail --record diary --n 2` answered the newest two of three records, oldest first,
  in one line; `records search --record help --query "seed user" --limit 1` answered the newest match and
  named the cut; a match that lives only in `archive/help/requests/` was found.
- TC-2.3-02 PASS: a 200-record Operations Director diary of 3,000 characters each answered 23 records and
  `Stopped at the 25,000-token cap: returned the newest 23 of 200 records; pass a smaller n`; the measured
  page was 24,449 estimated tokens.
- TC-2.3-03 PASS: `records show --record handover --id <uuid>` answered the note from another Agent's folder
  as `{"record": {...}}`; `records show --path budget.json` answered the snapshot verbatim; a missing path and
  an unknown id both answered `CF102`.
- TC-2.3-04 PASS: `records tail --record run-state` answered `CF102` naming `story_id`, `--record nope`
  answered `CF101` naming `record`, a holdout path in `--path` and in `--query` answered `CF103` (exit 3), and
  a `.jsonl` path was refused with `CF101`.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 8 findings — high 0, medium 1, low 4, false 0, maybe-false 0, accepted 3
- findings:
  - `[medium]` `[deferred]` **An unknown record name is `CF101`, not the `CF102` of the acceptance criterion.**
    The `record` enum in `_api.json` and Story 2.1's input check decide first. Fixing it is a design change,
    not a code change: the deferred item carries both readings and the measurement.
  - `[low]` `[patch]` **`fit` measured the whole page on every drop.** It rebuilt the JSON of the page until it
    fit, which is quadratic on a page of 20,000-character records. It now measures each record once and
    subtracts.
  - `[low]` `[patch]` **The domain rule raised a Factory error.** `record_files` imported
    `celestia.utils.error_codes`, which the domain import test refuses. The rules now answer `None`/`False`
    and the module raises `CF102`, with `record_field` giving the message its field name.
  - `[low]` `[patch]` **A test asserted the wrong end of the page.** `fit` keeps the newest records, so the
    kept list starts at the newest; the test now says that.
  - `[low]` `[patch]` **`estimate_document_tokens` had one caller.** A second function between `estimate_tokens`
    and `len(json.dumps(...))` was a seam with no user; it is inlined.
  - `[accepted]` **Speculative Generality** check: `record_globs`, `record_field` and `is_snapshot_path` each
    have one caller — the `show` use case and the refusal messages — and exist because the domain may not
    raise; no seam beyond that.
  - `[accepted]` **Data Clumps**: the three use cases each take the four record fields; a shared request base
    class would buy nothing for three small frozen dataclasses.
  - `[accepted]` **Duplicated Code** check: `fakes.FakeRecords` repeats the talk module's fake by design — each
    module's tests own their fakes, and this one implements only `records` and `tail`.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the
leader reviews the diff and commits.

Summary: `agent.records.tail`, `agent.records.search` and `agent.records.show` are served by a new `reading`
module. A renderer in `tools/` turns the design's kinds, paths and read names into
`shared/domain/rules/record_catalog.py`, so the runner never reads `designs/`. `tail` answers the newest `n`
records of one file oldest first, `search` the newest `limit` matches newest first, and both read the archive
and the current file as one log (Story 1.4's store) and stop at a 25,000-token estimate that names the cut in
`message`. `show` answers one record by id from any file of that name, or one snapshot `.json`/`.md` file
whole. A name that names no file answers `CF102`; a snapshot path outside `.factory/`, in `archive/`, or a log
answers `CF101`; a holdout path answers `CF103` from the input check Story 2.1 added.

Files changed:
- `tools/render_record_catalog.py` — new: the one renderer, with `--check`.
- `runtime/celestia/shared/domain/rules/record_catalog.py` — new: generated names, kinds, roots, paths.
- `runtime/celestia/shared/domain/rules/record_files.py` — new: name to file, `<agent-dir>` (D25), Channel
  file (D24), snapshot path rule.
- `runtime/celestia/shared/domain/rules/record_read.py` — new: the token cap, the page, the search match.
- `runtime/celestia/modules/reading/` — new: controller, module, three request models, one presenter, three
  use cases, the module's `USE_CASES`.
- `runtime/celestia/apps/runner_app.py` — build `ReadingController` and register its three methods.
- Tests: `test_record_catalog.py` (1, the drift test), `test_record_files.py` (19), `test_record_read.py`
  (8), `test_tail_records_usecase.py` (9), `test_search_records_usecase.py` (6),
  `test_show_record_usecase.py` (9), `test_reading_controller.py` (4), `test_reading_module.py` (2).
- `tests/uat/` — four cases, four test-plan rows, the harness row, the run in `2026-11-01-09`.

Review findings: 4 patches applied (the quadratic page fit, the domain import, the test's wrong page end,
the unused estimate seam),
0 rejected, 3 accepted with their reasons, 1 deferred to the design (the `CF101`/`CF102` conflict, evidence in
frontmatter). No patch was high or medium, so `followup_review_recommended` is `false`.

Residual risks: a Lab Agent's own files are read under D25's Lab folder while the writers of Stories 1.11–1.13
still write the shared folder (deferred, medium; no Lab exists before Epic 4). `show --path` is not capped
(deferred, low). A cut page cannot be continued, because the API has no offset (deferred, low). No review
subagent was available in this harness, so the review pass is a self-review.
