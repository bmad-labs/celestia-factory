# TC-1.4-03: A log rolls over and a snapshot keeps its old version

Proves Story 1.4 acceptance criteria 4 and 5. A log over 5 MB moves to `archive/` and a new file starts, while
`tail` reads across both and nothing is deleted. A snapshot replace copies the old version to `archive/` and leaves
the new one in place, with no temp file behind.

**Host / environment**: two scratch blackboards, `$RUN_DIR/state-1-4-03/.factory` and
`$RUN_DIR/state-1-4-03b/.factory`, written by driver scripts under `$RUN_DIR`; no runner is needed. Commands run from
`$PROJECT_ROOT`.

## Preconditions

- [ ] The record schemas ship with the code (verify: `test -f "$PROJECT_ROOT/runtime/celestia/shared/files/repositories/schemas/02-factory-records/session.started.schema.json" && echo schemas` prints `schemas`)
- [ ] `uv` is on `PATH` (verify: `command -v uv` prints an absolute path)
- [ ] No blackboard is left by an earlier case (verify: `test ! -e "$RUN_DIR/state-1-4-03" && test ! -e "$RUN_DIR/state-1-4-03b" && echo clean` prints `clean`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.4-03: A log over 5 MB rolls to archive and `tail` reads both files

**Priority**: High
**Design Ref**: `06-data-modeling/README.md` "Write rules" (Rollover); `02-factory-records/README.md` "Rules every record follows"; code `JsonlRecordRepository.append` and `tail` (`runtime/celestia/shared/files/repositories/jsonl_record_repository.py:83`, `:98`)

**Given** no blackboard exists yet — verify: `test ! -e "$RUN_DIR/state-1-4-03" && echo clean` prints `clean`  
**And** the rollover size is 5 MiB — verify: `grep -c 'ROLLOVER_SIZE_BYTES = 5 \* 1024 \* 1024' "$PROJECT_ROOT/runtime/celestia/shared/files/repositories/jsonl_record_repository.py"` prints `1`  

**When** the writer fills a log past 5 MB and appends the next record  
```bash
cat > "$RUN_DIR/tc-1-4-03.py" <<'PY'
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

factory_root = Path(os.environ["RUN_DIR"]) / "state-1-4-03/.factory"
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
path = "agents/po/sessions.jsonl"
log = factory_root / path
log.parent.mkdir(parents=True, exist_ok=True)
base = Record.create("po", "session.started", "uat:filler:000000", fields, datetime.now(UTC)).to_dict()
filler = "\n".join(
    json.dumps({**base, "request_id": f"uat:filler:{index:06d}"}, separators=(",", ":"))
    for index in range(20000)
)
log.write_text(filler + "\n", encoding="utf-8")
size = log.stat().st_size
repository.append(path, Record.create("po", "session.started", "uat:session:rollover", fields, datetime.now(UTC)))
archived = sorted((factory_root / "archive/agents/po/sessions").glob("*.jsonl"))
current = log.read_text(encoding="utf-8").splitlines()
print(
    size > 5 * 1024 * 1024,
    len(archived),
    len(archived[0].read_text(encoding="utf-8").splitlines()),
    len(current),
    [record.request_id for record in repository.tail(path, 3)],
)
PY
cd "$PROJECT_ROOT"
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-4-03.py" \
  > "$RUN_DIR/evidence/tc-1-4-03.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-4-03.out"
```

**Then** the append exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-4-03.out"` prints `exit=0`  
**And** the old log moved whole to one archive file, the new file holds only the new record, and `tail` crosses both — verify: `head -1 "$RUN_DIR/evidence/tc-1-4-03.out"` prints `True 1 20000 1 ['uat:filler:019998', 'uat:filler:019999', 'uat:session:rollover']`  
**And** the archive file sits under `archive/<path>/<time>.jsonl` — verify: `find "$RUN_DIR/state-1-4-03/.factory/archive/agents/po/sessions" -name '*.jsonl' | wc -l` prints `1`  
**And** nothing was deleted — verify: `cat "$RUN_DIR/state-1-4-03/.factory/agents/po/sessions.jsonl" "$RUN_DIR/state-1-4-03/.factory/archive/agents/po/sessions/"*.jsonl | wc -l` prints `20001`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-1-4-03.out"
```

---

### TC-1.4-03b: A snapshot replace archives the old version

**Priority**: High
**Design Ref**: `06-data-modeling/README.md` "Write rules" (Snapshot); `06-data-modeling/control.jsonc`; code `JsonSnapshotRepository.replace` (`runtime/celestia/shared/files/repositories/json_snapshot_repository.py:39`)

**Given** a fresh blackboard — verify: `test ! -e "$RUN_DIR/state-1-4-03b" && echo clean` prints `clean`  

**When** the writer replaces `control.json` twice  
```bash
cat > "$RUN_DIR/tc-1-4-03b.py" <<'PY'
import json
import os
from pathlib import Path

from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository

factory_root = Path(os.environ["RUN_DIR"]) / "state-1-4-03b/.factory"
snapshots = JsonSnapshotRepository(
    factory_root,
    FileWriteJournal(factory_root.parent / "write-journal.txt"),
)
snapshots.replace("control.json", {"paused": False, "version": 1})
snapshots.replace("control.json", {"paused": True, "version": 2})
archived = sorted((factory_root / "archive/control").glob("*.json"))
leftovers = sorted(path.name for path in factory_root.glob("*.tmp"))
print(
    len(archived),
    json.loads(archived[0].read_text(encoding="utf-8")),
    snapshots.read("control.json"),
    leftovers,
)
PY
cd "$PROJECT_ROOT"
PYTHONPATH="$PROJECT_ROOT/runtime" \
uv run --no-project --python 3.14 --with jsonschema python "$RUN_DIR/tc-1-4-03b.py" \
  > "$RUN_DIR/evidence/tc-1-4-03b.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-4-03b.out"
```

**Then** the replace exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-4-03b.out"` prints `exit=0`  
**And** the old version is in `archive/control/`, the new one is in place, and no temp file is left — verify: `head -1 "$RUN_DIR/evidence/tc-1-4-03b.out"` prints `1 {'paused': False, 'version': 1} {'paused': True, 'version': 2} []`  
**And** the archive keeps one file per replaced version — verify: `find "$RUN_DIR/state-1-4-03b/.factory/archive/control" -name '*.json' | wc -l` prints `1`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/state-1-4-03" "$RUN_DIR/state-1-4-03b"
rm -f "$RUN_DIR/tc-1-4-03.py" "$RUN_DIR/tc-1-4-03b.py" "$RUN_DIR/evidence/tc-1-4-03.out" "$RUN_DIR/evidence/tc-1-4-03b.out"
```
