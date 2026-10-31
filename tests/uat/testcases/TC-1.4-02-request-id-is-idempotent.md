# TC-1.4-02: A repeated request id is idempotent, a changed one is refused

Proves Story 1.4 acceptance criterion 3. A second append with a `request_id` already in the file returns the first
record and writes nothing. When the fields differ, the write is refused with `CF104`, so a call cut by a kill can be
repeated safely and a wrong repeat is caught.

**Host / environment**: two scratch blackboards, `$RUN_DIR/state-1-4-02/.factory` and
`$RUN_DIR/state-1-4-02b/.factory`, written by driver scripts under `$RUN_DIR`; no runner is needed. Commands run from
`$PROJECT_ROOT`.

## Preconditions

- [ ] The record schemas ship with the code (verify: `test -f "$PROJECT_ROOT/runtime/celestia/shared/files/repositories/schemas/02-factory-records/session.started.schema.json" && echo schemas` prints `schemas`)
- [ ] `uv` is on `PATH` (verify: `command -v uv` prints an absolute path)
- [ ] No blackboard is left by an earlier case (verify: `test ! -e "$RUN_DIR/state-1-4-02" && test ! -e "$RUN_DIR/state-1-4-02b" && echo clean` prints `clean`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.4-02: The same request id and fields write one record

**Priority**: High
**Design Ref**: `02-factory-records/README.md` "Rules every record follows" (`request_id` row); `06-data-modeling/README.md` "Lookups" (`request_id` → record); code `JsonlRecordRepository.append` and `Record.same_content` (`runtime/celestia/shared/files/repositories/jsonl_record_repository.py:74`, `runtime/celestia/shared/domain/entities/record.py:48`)

**Given** a fresh blackboard — verify: `test ! -e "$RUN_DIR/state-1-4-02" && echo clean` prints `clean`  

**When** the writer appends the same record twice, with the same `request_id` and fields  
```bash
cat > "$RUN_DIR/tc-1-4-02.py" <<'PY'
import os
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

factory_root = Path(os.environ["RUN_DIR"]) / "state-1-4-02/.factory"
repository = JsonlRecordRepository(
    factory_root,
    FileWriteJournal(factory_root.parent / "write-journal.txt"),
    JsonschemaValidator(),
)
fields = {
    "agent_id": "po",
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "resumed": False,
    "display_name": "Nahida",
    "cwd": "/tmp/uat/po",
    "model": "claude-opus-5-5",
    "effort": "high",
    "autocompact_window": 1000000,
    "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
    "transcript": "/tmp/uat/po/6f1c2d3e.jsonl",
}
first = repository.append(
    "agents/po/sessions.jsonl",
    Record.create("po", "session.started", "uat:session:repeat", fields, datetime(2026, 11, 2, 9, 0, tzinfo=UTC)),
)
second = repository.append(
    "agents/po/sessions.jsonl",
    Record.create("po", "session.started", "uat:session:repeat", fields, datetime(2026, 11, 2, 9, 5, tzinfo=UTC)),
)
lines = (factory_root / "agents/po/sessions.jsonl").read_text(encoding="utf-8").splitlines()
print(first.id == second.id, len(lines), second.request_id)
PY
cd "$PROJECT_ROOT"
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-4-02.py" \
  > "$RUN_DIR/evidence/tc-1-4-02.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-4-02.out"
```

**Then** the append exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-4-02.out"` prints `exit=0`  
**And** the first record comes back and the file still holds one line — verify: `head -1 "$RUN_DIR/evidence/tc-1-4-02.out"` prints `True 1 uat:session:repeat`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-1-4-02.out"
```

---

### TC-1.4-02b: The same request id with other fields is refused

**Priority**: High
**Design Ref**: `02-factory-records/README.md` "Rules every record follows" (`request_id` row); `01-project-structure/error-codes.md` `CF104 REQUEST_ID_REUSED` row; code `JsonlRecordRepository.append` (`runtime/celestia/shared/files/repositories/jsonl_record_repository.py:78`)

**Given** a fresh blackboard — verify: `test ! -e "$RUN_DIR/state-1-4-02b" && echo clean` prints `clean`  

**When** the writer appends one record, then the same `request_id` with another `display_name`  
```bash
cat > "$RUN_DIR/tc-1-4-02b.py" <<'PY'
import os
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.factory_error import FactoryError

factory_root = Path(os.environ["RUN_DIR"]) / "state-1-4-02b/.factory"
repository = JsonlRecordRepository(
    factory_root,
    FileWriteJournal(factory_root.parent / "write-journal.txt"),
    JsonschemaValidator(),
)
fields = {
    "agent_id": "po",
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "resumed": False,
    "display_name": "Nahida",
    "cwd": "/tmp/uat/po",
    "model": "claude-opus-5-5",
    "effort": "high",
    "autocompact_window": 1000000,
    "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
    "transcript": "/tmp/uat/po/6f1c2d3e.jsonl",
}
moment = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
repository.append(
    "agents/po/sessions.jsonl",
    Record.create("po", "session.started", "uat:session:reused", fields, moment),
)
try:
    repository.append(
        "agents/po/sessions.jsonl",
        Record.create(
            "po",
            "session.started",
            "uat:session:reused",
            {**fields, "display_name": "Someone Else"},
            moment,
        ),
    )
except FactoryError as error:
    lines = (factory_root / "agents/po/sessions.jsonl").read_text(encoding="utf-8").splitlines()
    print(error.error_code.code, len(lines))
else:
    print("no error")
PY
cd "$PROJECT_ROOT"
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-4-02b.py" \
  > "$RUN_DIR/evidence/tc-1-4-02b.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-4-02b.out"
```

**Then** the second append is refused with `CF104` — verify: `head -1 "$RUN_DIR/evidence/tc-1-4-02b.out"` prints `CF104 1`  
**And** the first record alone is in the file — verify: `grep -c 'uat:session:reused' "$RUN_DIR/state-1-4-02b/.factory/agents/po/sessions.jsonl"` prints `1`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/state-1-4-02" "$RUN_DIR/state-1-4-02b"
rm -f "$RUN_DIR/tc-1-4-02.py" "$RUN_DIR/tc-1-4-02b.py" "$RUN_DIR/evidence/tc-1-4-02.out" "$RUN_DIR/evidence/tc-1-4-02b.out"
```
