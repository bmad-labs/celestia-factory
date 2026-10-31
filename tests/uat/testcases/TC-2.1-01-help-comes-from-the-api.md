# TC-2.1-01: `celestia <command> --help` prints the contract from the API

Proves Story 2.1 acceptance criterion 1 on the real CLI: the help of an Agent command is its description,
input schema and errors from `designs/03-ingress-api/_api.json`, and it needs no runner and no Factory
session. Two commands are checked: one every Role may call, and one only the Operations Director may call.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-08`).

**Host / environment**: the real `celestia` CLI at `$FACTORY_HOME/bin/celestia`, run from an empty folder
that is not a git checkout. No runner, no session, no repo.

## Preconditions

- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] The working folder is empty and is not a git checkout (verify: `git -C "$EMPTY" rev-parse --show-toplevel` fails, after `export EMPTY="$(mktemp -d)"`)
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-2.1-01: The help is the API's description, schema and errors

**Priority**: Critical
**Design Ref**: `03-ingress-api/agent-commands.md` "Learning a command"; `03-ingress-api/_api.json` `agent.records.tail`; `03-ingress-api/rpc/agent.records.tail.md`; `ARCHITECTURE-SPINE.md` D19

**Given** an empty folder, no runner and no Factory session  
**When** the Agent runs `celestia records tail --help`  
```bash
export EMPTY="$(mktemp -d)"
cd "$EMPTY"
"$FACTORY_HOME/bin/celestia" records tail --help > "$RUN_DIR/evidence/tc-2101-help.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-2101-help.txt"
"$FACTORY_HOME/bin/celestia" session-log --help > "$RUN_DIR/evidence/tc-2101-help-session-log.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-2101-help-session-log.txt"
```  
**Then** it exits 0 and names the command and its method — verify: `head -1 "$RUN_DIR/evidence/tc-2101-help.txt"` prints `celestia records tail — agent.records.tail`  
**And** it prints the description of `_api.json` — verify: `grep -c "Read the last records of one record file." "$RUN_DIR/evidence/tc-2101-help.txt"` prints `1`  
**And** it prints the input schema with the enum and the bounds — verify: `grep -c '"staging-holdouts"' "$RUN_DIR/evidence/tc-2101-help.txt"` prints `1`, and `grep -c '"maximum": 200'` prints `1`  
**And** it names every field as a flag — verify: `grep -c -- "--agent-id" "$RUN_DIR/evidence/tc-2101-help.txt"` prints `1`  
**And** it prints the four errors in the API's order — verify: `sed -n '/^Errors:/,$p' "$RUN_DIR/evidence/tc-2101-help.txt" | grep -o "CF[0-9]*" | tr '\n' ' '` prints `CF207 CF101 CF102 CF103 `  
**And** the block is the one in `_api.json` — verify:  
```bash
PYTHONPATH="$PROJECT_ROOT/runtime" python3 - "$RUN_DIR" <<'PY'
import json, os, sys
from pathlib import Path
run = Path(sys.argv[1])
design = Path(os.environ["PROJECT_ROOT"]) / (
    ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    "/designs/03-ingress-api/_api.json"
)
api = {method["name"]: method for method in json.loads(design.read_text())}
text = (run / "evidence/tc-2101-help.txt").read_text()
source = api["agent.records.tail"]
print(
    source["description"] in text,
    all(code in text for code, _ in source["errors"]),
    '"maximum": 200' in text,
)
PY
```
prints `True True True`  

**When** the Agent asks for a command of another Role  
```bash
"$FACTORY_HOME/bin/celestia" session-log --help > "$RUN_DIR/evidence/tc-2101-help-session-log.txt" 2>&1
```  
**Then** the same help is printed and it exits 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2101-help-session-log.txt"` prints `celestia session-log — agent.session-log`, and the last line prints `exit=0`  

**Cleanup**:
```bash
rm -rf "$EMPTY"
```

## Observed (2026-11-01)

`celestia records tail --help` printed 69 lines and exited 0; the description, the enum, the `n` bounds,
each flag and the four errors `CF207`, `CF101`, `CF102`, `CF103` all came from `_api.json`. No runner and
no git checkout were needed. `celestia session-log --help` printed the same kind of contract, so the help
of a command the caller may not call is still served.
