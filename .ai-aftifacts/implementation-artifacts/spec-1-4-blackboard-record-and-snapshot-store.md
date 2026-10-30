---
title: 'Story 1.4: Blackboard record and snapshot store'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '5b69751d21b5e05aed3c98674cb53bd106758a29'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Every later Story writes `.factory/` records and snapshots, but no store exists. Without one format, one lock and one idempotency rule, a killed or repeated call can lose, split or double a record.

**Approach:** Add `JsonlRecordRepository` (schema-checked, locked, idempotent append with rollover and `tail`) and `JsonSnapshotRepository` (archive, temp file, `fsync`, rename) in `shared/files/repositories/`, behind domain interfaces, reusing `SchemaValidator`.

## Boundaries & Constraints

**Always:** Envelope `id` (UUIDv7), `time` (ISO-8601 UTC), `agent`, `kind`, `request_id` plus the kind fields, flat, one JSON object per line. Validate against the shipped `<kind>.schema.json` before any write (`CF101`). Append = `O_APPEND`, `flock`, one `write` of one line, `fsync`. Nothing is deleted or overwritten in `archive/`. D18: `shared/domain/` stays stdlib only.

**Decisions (agent, autonomous run 2026-10-31):**
- `Record` is a frozen entity in `shared/domain/entities/record.py`; `Record.create(agent, kind, request_id, fields, now)` mints `uuid.uuid7()` and a millisecond UTC `time` ending in `Z`. Reason: the caller owns the bound `agent` and the clock; Python 3.14 has `uuid7`.
- "Same fields" = every key but `id` and `time`. Reason: those two are minted per call.
- Failures raise `FactoryError(error_code, message)` from `celestia/utils/factory_error.py`; methods return `Record`, not `Result`. Reason: the domain import test forbids `celestia.utils` and `shared/common` in domain interfaces. Proposal `sprint-change-proposal-2026-10-31-record-store-contract.md` updates `shared-domain.md`.
- Lock wait 1 s (`RECORD_LOCK_WAIT`), polled `LOCK_NB` every 10 ms, then `CF301`. Reason: an append holds the lock for milliseconds; 1 s stays inside the runner's 2 s answer to a hook. Same proposal adds the row to `configuration.md`.
- After the lock, compare the open file's inode with the path; on a mismatch (rolled meanwhile) reopen. Reason: else a waiter appends into the archived file.
- `request_id` index: in memory per path, filled from the current and archived files at first use of that path (= rebuilt after a start). Reason: D20 one writer; 06 README "Lookups".
- Rollover: file size > 5 MiB before an append → rename to `archive/<path minus .jsonl>/<YYYYMMDDTHHMMSSffffffZ>.jsonl`; snapshot archive `archive/<name minus .json>/<time>.json`; a taken name gets `-<n>`. `tail(path, n)` reads newest first across the current file and its archives, returns oldest first.
- Schemas ship as copies: `shared/files/repositories/schemas/02-factory-records/` (`_envelope`, every `P_*`, every `<kind>.schema.json`) and `schemas/06-data-modeling/_common.schema.json`; a test compares each with the design. The repository bundles a kind's schema and its 3 linked files into one document (`$defs` with absolute `$id`), so `SchemaValidator.first_violation(document, schema)` is unchanged.
- `JsonschemaValidator` reports an `unevaluatedProperties` error only when it is the only error. Reason: a failed sub-schema makes every field "unevaluated" and hides the real field.
- A path must be relative, end in `.jsonl` (records) and hold no `..`; else `CF101`.
- Snapshot `replace(name, document)` has no `owner` argument, no lock and no schema check. Reason: no AC needs them; single owner plus rename is atomic; owners come in 1.14 and 1.15.

**Never:** `search`, `show` (Story 2.3); write journal or commit (Story 1.5); `review.verdict` JSON files; wiring in an app (Story 1.6); edit design files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Append | valid `session.started` | one line with envelope + fields, `fsync` called, record returned | N/A |
| Invalid | `model = ""` | nothing written, message names `model` | `CF101` |
| Unknown kind | `kind = "foo.bar"` | nothing written | `CF101` |
| Repeat same | same `request_id`, same fields | first record returned, file unchanged | N/A |
| Repeat different | same `request_id`, other `display_name` | nothing written | `CF104` |
| Rollover | file > 5 MiB | old file in `archive/…/<time>.jsonl`, new file with 1 line, `tail` spans both, repeat still found | N/A |
| Lock busy | other descriptor holds `flock` | fails after the wait; retry after release writes once | `CF301` |
| Snapshot | `control.json` exists | old copy in `archive/control/<time>.json`, new content in place, no `.tmp` left | N/A |
| Bad path | `../x.jsonl` | nothing written | `CF101` |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/apis/schema_validator.py`, `shared/api/impl/jsonschema_validator.py` -- reuse; only the error choice changes
- `runtime/celestia/shared/config/test_schemas.py` -- pattern for the schema-copy equality test
- `runtime/celestia/utils/error_codes.py` -- `INPUT_INVALID`, `REQUEST_ID_REUSED`, `LOCK_TIMEOUT` exist
- `runtime/celestia/shared/domain/constants/timings.py` + `test_timings.py` -- add `RECORD_LOCK_WAIT`
- `designs/02-factory-records/*.schema.json`, `designs/06-data-modeling/_common.schema.json` -- sources to copy; `*.examples.json` give valid records for tests
- `runtime/celestia/shared/domain/test_domain_imports.py` -- must stay green

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/utils/factory_error.py` -- `FactoryError(error_code, message)`
- [x] `runtime/celestia/shared/domain/entities/record.py` -- `Record`, `create`, `from_dict`, `to_dict`, `same_content`
- [x] `runtime/celestia/shared/domain/repositories/{record,snapshot}_repository.py` -- Protocols: `append`, `tail`, `find_by_request_id`; `read`, `replace`
- [x] `runtime/celestia/shared/domain/constants/timings.py` -- `RECORD_LOCK_WAIT`
- [x] `runtime/celestia/shared/files/repositories/schemas/**` -- schema copies
- [x] `runtime/celestia/shared/files/repositories/jsonl_record_repository.py`, `json_snapshot_repository.py` -- implementations; constructor takes `.factory/` root, `SchemaValidator`, clock, lock wait
- [x] `runtime/celestia/shared/api/impl/jsonschema_validator.py` -- prefer the specific error
- [x] `test_*.py` beside each file -- one test per matrix row, schema copies equal design, `Record` round trip
- [x] `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-record-store-contract.md` -- proposal

**Acceptance Criteria:**
- Given each matrix row, when its test runs, then the code and the file state match the row.
- Given the code tree, when the domain import test runs, then it passes.

## Implementation Notes

- `shared/files/repositories/factory_files.py` holds the path check (`relative_path`) and the archive naming (`free_archive_path`) that both repositories share. A taken archive name moves the stamp on by 1 µs, so names stay fixed width and sort in time order.
- Schema bundling resolves every `$ref` file recursively (`_linked_files`), not a fixed list of 3 files. Bundles are cached per kind.
- Snapshot archive copy opens with `O_EXCL` and `fsync`s it before the new version is written; the parent folder is `fsync`ed after the rename. Snapshots are written with `indent=2` for readable `factory/state` diffs.
- Tests prove they can fail: removing the inode check, the `fsync` or the same-content check each turns a test red.
- A line cut by a crash is skipped on read; the next append first writes `\n` so the new record starts its own line. `write_all` loops over short writes. Record lines use `allow_nan=False` (`nan`/`inf` give `CF101`). The folder is `fsync`ed after a new log, a rollover rename and a snapshot archive copy. A snapshot is serialized before the old version is archived.
- Not handled, on purpose: thread safety of the in-memory index (the runner's threading arrives in Story 1.6; it must call one repository from one thread or add a lock).
- Smells accepted: Duplicated Code, `FactoryError` at `utils/factory_error.py:4` has the shape of `ConfigError` at `shared/config/load_config.py:31` (pre-existing; merging it is not in scope). Speculative Generality, `find_by_request_id` has no caller outside tests yet; it is in the design interface and `append` uses the same index.

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | blind, edge-case | Torn last line after a crash breaks every later read; the next append glues onto it | high | `_read_all` and `tail` run `json.loads` on every line; Story goal is "nothing half-written" | patch |
| 2 | blind, edge-case | `os.write` short write ignored (log and snapshot) | medium | Return value unchecked | patch |
| 3 | blind, edge-case | No directory fsync after a new log, a rollover rename, or a snapshot archive copy | medium | Snapshot path already fsyncs its own folder; direct calls | patch |
| 4 | blind, edge-case | Non-serializable snapshot archived before `json.dumps` fails | low | Direct reorder | patch |
| 5 | edge-case | `Archive/` passes the `archive/` refusal on case-insensitive APFS | medium | Probe resolved `ARCHIVE` to `archive` | patch |
| 6 | edge-case | `nan`/`inf` written as non-JSON tokens | low | Direct `allow_nan=False` | patch |
| 7 | verification-gap | Index rebuilt from `archive/` after a restart untested; JSON round-trip repeat untested; default lock wait unpinned | medium | Pre-verified mutations stay green | patch |
| 8 | blind | Rollover-race test does not assert the thread finished | low | Direct assertion | patch |
| 9 | blind | Design-copy test passes with an empty list if the folder moves | low | Direct assertion | patch |
| 10 | blind, edge-case | Index not refreshed under the lock, so a second process can double a record | false | The runner is the only writer of `.factory/` (AD-5); the spool is a different file in a later Story | rejected |
| 11 | blind | Cold index load reads archives inside the lock | low | Archives roll at 5 MiB; a cold read happens once per path per start | rejected |
| 12 | blind, edge-case | `tail` reads without the lock; rollover rename can race it; index not thread-safe | medium | Needs a single-thread contract or a lock in Story 1.6 wiring | defer |
| 13 | blind, edge-case | `fsync` failure after write leaves the line out of the index | low | Needs a failing `fsync`; fix changes durability order | rejected |
| 14 | blind, edge-case | `Record` freeze is shallow; `hash()` raises | low | No caller mutates nested values or hashes a record | rejected |
| 15 | blind, edge-case | Missing envelope field or corrupt snapshot raises a raw error | low | Only a foreign writer makes such a file | rejected |
| 16 | blind | Archive name check then `rename` can replace | false | Both run under the file lock with one writer | rejected |
| 17 | blind | Fixed `.tmp` name left after a crash | low | The next replace truncates it | rejected |
| 18 | edge-case | Rollover can wait twice the lock time | low | Needs a lock held across a rollover | rejected |
| 19 | edge-case | Clock stepping back reorders archive names | low | Needs an NTP step during a rollover | rejected |
| 20 | edge-case | Naive `now` taken as UTC | low | All callers pass the clock's aware time | rejected |
| 21 | edge-case | Lock timeout after `O_CREAT` leaves an empty log | low | Empty file is harmless | rejected |

## Verification

**Commands:**
- the 4 commands of `AGENTS.md` §9 -- expected: all pass
