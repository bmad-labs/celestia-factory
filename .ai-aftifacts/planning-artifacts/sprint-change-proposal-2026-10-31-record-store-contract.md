# Sprint Change Proposal — record store contract

- Date: 2026-10-31
- Status: Applied by the lead agent, 2026-10-31 (User authorized auto-apply when not against intent)
- Trigger: Story 1.4 planning (`.ai-aftifacts/implementation-artifacts/spec-1-4-blackboard-record-and-snapshot-store.md`)
- Mode: Batch
- Scope: Minor

## 1. Issue Summary

Two gaps block an exact build of Story 1.4:

1. **No lock wait time.** Story 1.4 says a write fails with `CF301` when "the lock cannot be taken in time". No design document gives that time.
2. **Interface types the domain cannot import.** `shared-domain.md` gives `RecordRepository.append(path, record) -> Result` and `SnapshotRepository.replace(name, doc, owner) -> Result`. `Result` lives in `shared/common/models/seedwork/`, and error codes live in `utils/`. Both are outside `shared/domain/`, which imports the standard library only (D18, domain import test). So a domain interface cannot name `Result`. `owner` has no use in any AC: each snapshot has one owner, and the runner is the only writer (D20).

## 2. Impact Analysis

- **Epic 1:** Story 1.4 only. Callers (1.5, 1.8, 1.12–1.15) use the store as it is built.
- **Design:** `configuration.md` (one new row), `shared-domain.md` (two signatures).
- **PRD and spine:** no change.
- **Intent:** no change. The intent asks that nothing is lost, duplicated or half-written; this keeps that.

## 3. Recommended Approach

Direct Adjustment. Record the built values in the design. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `designs/01-project-structure/configuration.md` — "Fixed timings and limits", new row after "GitHub watch"

```
| Record lock wait | 1 s, then `CF301` | D16 `[ASSUMPTION]`: an append holds the file lock for milliseconds; 1 s keeps a write inside the runner's 2 s answer to a hook |
```

### 4.2 `designs/01-project-structure/shared-domain.md` — "Repository interfaces"

OLD:
```
| `RecordRepository` | `JsonlRecordRepository` | `append(path, record) -> Result`, `tail(path, n)`, `search(path, query)`, `show(path, record_id)`, `find_by_request_id(path, request_id)` |
| `SnapshotRepository` | `JsonSnapshotRepository` | `read(name)`, `replace(name, doc, owner) -> Result` (old version to `archive/`) |
```
NEW:
```
| `RecordRepository` | `JsonlRecordRepository` | `append(path, record) -> Record` (the first record on a same-field repeat), `tail(path, n)`, `search(path, query)`, `show(path, record_id)`, `find_by_request_id(path, request_id)`. A refusal raises `FactoryError` (`utils/`) with `CF101`, `CF104` or `CF301` |
| `SnapshotRepository` | `JsonSnapshotRepository` | `read(name)`, `replace(name, doc)` (old version to `archive/`) |
```

## 5. Implementation Handoff

- **Scope:** Minor. The developer applies the two edits. Story 1.4 code already follows them.
- **Success:** the design matches `runtime/celestia/shared/domain/repositories/` and `RECORD_LOCK_WAIT` in `shared/domain/constants/timings.py`.
