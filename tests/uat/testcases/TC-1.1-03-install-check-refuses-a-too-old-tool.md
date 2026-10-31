# TC-1.1-03: `install-check` refuses a tool below its minimum

Proves Story 1.1 acceptance criterion 3. The Mac reports `uv 0.10.9`, below the `0.11` minimum. The check names
`uv`, prints the `brew install uv` line, calls no installer, and fails with `CF607` and exit 3.

**Host / environment**: the Agent's own Mac; `$PROJECT_ROOT` is the Factory checkout; a shim folder
`$RUN_DIR/fakebin` stands in front of `PATH` and holds a fake `uv` and a fake `brew`.

## Preconditions

- [ ] The real `uv` answers (verify: `command -v uv` prints an absolute path)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No shim folder was left by an earlier case (verify: `test ! -e "$RUN_DIR/fakebin" && echo clean` prints `clean`)

---

### TC-1.1-03: A too-old tool fails with CF607 and nothing is installed

**Priority**: High
**Design Ref**: `01-project-structure/error-codes.md` `CF607 TOOL_CHECK_FAILED` row and status map; `01-project-structure/configuration.md` Stack minimums; code `_failure_message` (`runtime/celestia/shared/transports/cli/install_check.py:87`)

**Given** a `uv` that reports `0.10.9` and a `brew` that records any call — verify: the block prints `shims ready`  
```bash
mkdir -p "$RUN_DIR/fakebin"
printf '#!/bin/sh\necho "uv 0.10.9"\n' > "$RUN_DIR/fakebin/uv"
printf '#!/bin/sh\ntouch "$(dirname "$0")/brew-was-called"\n' > "$RUN_DIR/fakebin/brew"
chmod +x "$RUN_DIR/fakebin/uv" "$RUN_DIR/fakebin/brew"
"$RUN_DIR/fakebin/uv" --version
echo "shims ready"
```
**And** the fake `uv` is first on `PATH` while the real `uv` still answers by absolute path — verify: `PATH="$RUN_DIR/fakebin:$PATH" command -v uv` prints `$RUN_DIR/fakebin/uv`, and `test -x "$(command -v uv)" && echo real` prints `real`  

**When** the User runs the check with the shim folder first on `PATH`  
```bash
cd "$PROJECT_ROOT"
real_uv="$(command -v uv)"
PATH="$RUN_DIR/fakebin:$PATH" "$real_uv" run --no-project \
  runtime/celestia/apps/cli_app.py install-check \
  > "$RUN_DIR/evidence/tc-1-1-03.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-1-03.out"
```

**Then** the check exits 3 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-1-03.out"` prints `exit=3`  
**And** it names `uv` with the found version, the minimum and the brew line — verify: `grep -Fx 'uv: found 0.10.9, minimum 0.11, too old. Install: brew install uv' "$RUN_DIR/evidence/tc-1-1-03.out"` prints that line  
**And** the four passing tools still report `ok` — verify: `grep -c ', ok$' "$RUN_DIR/evidence/tc-1-1-03.out"` prints `4`  
**And** it says nothing was installed — verify: `sed -n '6p' "$RUN_DIR/evidence/tc-1-1-03.out"` prints `Nothing was installed. Run the install lines above, then run the check again.`  
**And** no `brew` call happened — verify: `test ! -e "$RUN_DIR/fakebin/brew-was-called" && echo "no brew call"` prints `no brew call`  
**And** the response object carries `refused` and `CF607` — verify: the block prints `refused CF607`  
```bash
cd "$PROJECT_ROOT"
real_uv="$(command -v uv)"
PATH="$RUN_DIR/fakebin:$PATH" "$real_uv" run --no-project \
  runtime/celestia/apps/cli_app.py install-check --json \
  > "$RUN_DIR/evidence/tc-1-1-03.json" 2>&1
python3 -c 'import json, sys; document = json.load(open(sys.argv[1])); print(document["status"], document["code"])' \
  "$RUN_DIR/evidence/tc-1-1-03.json"
```

**Cleanup**:
```bash
rm -rf "$RUN_DIR/fakebin"
rm -f "$RUN_DIR/evidence/tc-1-1-03.out" "$RUN_DIR/evidence/tc-1-1-03.json"
```
