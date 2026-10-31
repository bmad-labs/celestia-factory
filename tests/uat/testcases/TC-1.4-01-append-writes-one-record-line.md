# TC-1.4-01: An append writes one schema-checked record line

Proves Story 1.4 acceptance criteria 1 and 2. A valid `session.started` append writes exactly one JSONL line with
the envelope `id`, `time`, `agent`, `kind`, `request_id` and the kind's fields. A record whose `model` is empty is
refused with `CF101`, and nothing reaches the file.

**Host / environment**: a scratch blackboard at `$RUN_DIR/state-1-4-01/.factory`, written by a driver script
`$RUN_DIR/tc-1-4-01.py`; no runner is needed. Commands run from `$PROJECT_ROOT` so `uv` uses the pinned Python 3.14.

## Preconditions

- [ ] The record schemas ship with the code (verify: `test -f "$PROJECT_ROOT/runtime/celestia/shared/files/repositories/schemas/02-factory-records/session.started.schema.json" && echo schemas` prints `schemas`)
- [ ] `uv` is on `PATH` (verify: `command -v uv` prints an absolute path)
- [ ] No blackboard is left by an earlier case (verify: `test ! -e "$RUN_DIR/state-1-4-01" && echo clean` prints `clean`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.4-01: A valid record becomes one line with the envelope

**Priority**: Critical
**Design Ref**: `02-factory-records/README.md` "Rules every record follows"; `02-factory-records/_envelope.schema.json`; `02-factory-records/session.started.md`; `06-data-modeling/README.md` "Write rules" (Append); code `JsonlRecordRepository.append` (`runtime/celestia/shared/files/repositories/jsonl_record_repository.py:63`)

**Given** no blackboard exists yet — verify: `test ! -e "$RUN_DIR/state-1-4-01" && echo clean` prints `clean`  
**And** the kind's payload schema ships with the code — verify: `test -f "$PROJECT_ROOT/runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_SESSION_STARTED.schema.json" && echo schema` prints `schema`  

**When** the writer appends one `session.started` record for `po`  
```bash
cat > "$RUN_DIR/tc-1-4-01.py" <<'PY'
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

factory_root = Path(os.environ["RUN_DIR"]) / "state-1-4-01/.factory"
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
repository.append(
    "agents/po/sessions.jsonl",
    Record.create("po", "session.started", "uat:session:01", fields, datetime.now(UTC)),
)
lines = (factory_root / "agents/po/sessions.jsonl").read_text(encoding="utf-8").splitlines()
document = json.loads(lines[0])
print(
    len(lines),
    sorted(document) == sorted(["id", "time", "agent", "kind", "request_id", *fields]),
    bool(re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", document["id"])),
    document["time"].endswith("Z"),
    document["agent"],
    document["kind"],
)
PY
cd "$PROJECT_ROOT"
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-4-01.py" \
  > "$RUN_DIR/evidence/tc-1-4-01.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-4-01.out"
```

**Then** the append exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-4-01.out"` prints `exit=0`  
**And** the file holds one line, the envelope plus the kind fields, a UUIDv7 `id`, a UTC `time` ending in `Z`, and the fixed writer id — verify: `head -1 "$RUN_DIR/evidence/tc-1-4-01.out"` prints `1 True True True po session.started`  
**And** the line is valid JSON with no trailing content — verify: `python3 -c 'import json,sys; lines=open(sys.argv[1]).read().splitlines(); print(len(lines), json.loads(lines[0])["kind"])' "$RUN_DIR/state-1-4-01/.factory/agents/po/sessions.jsonl"` prints `1 session.started`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-1-4-01.out"
```

---

### TC-1.4-01b: An invalid record is refused and nothing is written

**Priority**: Critical
**Design Ref**: `02-factory-records/README.md` "How a writer is checked"; `01-project-structure/error-codes.md` `CF101 INPUT_INVALID` row; code `JsonlRecordRepository._validate` (`runtime/celestia/shared/files/repositories/jsonl_record_repository.py:112`)

**Given** a fresh blackboard at `$RUN_DIR/state-1-4-01b` — verify: `test ! -e "$RUN_DIR/state-1-4-01b" && echo clean` prints `clean`  
**And** the record violates `P_SESSION_STARTED` because `model` is `""` — verify: `grep -c '"model": {' "$PROJECT_ROOT/runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_SESSION_STARTED.schema.json"` prints `1`  

**When** the writer appends that record  
```bash
cat > "$RUN_DIR/tc-1-4-01b.py" <<'PY'
import os
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.factory_error import FactoryError

factory_root = Path(os.environ["RUN_DIR"]) / "state-1-4-01b/.factory"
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
    "model": "",
    "effort": "high",
    "autocompact_window": 1000000,
    "runtime_sha": "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978",
    "transcript": "/tmp/uat/po/6f1c2d3e.jsonl",
}
try:
    repository.append(
        "agents/po/sessions.jsonl",
        Record.create("po", "session.started", "uat:session:02", fields, datetime.now(UTC)),
    )
except FactoryError as error:
    print(error.error_code.code, "model" in error.message)
else:
    print("no error")
PY
cd "$PROJECT_ROOT"
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-4-01b.py" \
  > "$RUN_DIR/evidence/tc-1-4-01b.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-4-01b.out"
```

**Then** the append is refused with `CF101` and the message names `model` — verify: `head -1 "$RUN_DIR/evidence/tc-1-4-01b.out"` prints `CF101 True`  
**And** nothing was written — verify: `test ! -e "$RUN_DIR/state-1-4-01b" && echo "no file"` prints `no file`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/state-1-4-01" "$RUN_DIR/state-1-4-01b"
rm -f "$RUN_DIR/tc-1-4-01.py" "$RUN_DIR/tc-1-4-01b.py" "$RUN_DIR/evidence/tc-1-4-01.out" "$RUN_DIR/evidence/tc-1-4-01b.out"
```
