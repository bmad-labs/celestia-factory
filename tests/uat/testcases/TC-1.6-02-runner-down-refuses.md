# TC-1.6-02: A command without a runner refuses with CF601 and exit 1

Proves Story 1.6 acceptance criterion 5. No runner serves the home, so `celestia status` cannot reach a socket.
The CLI prints "the Factory runner is not running" and exits 1, in plain form and in `--json` form. Only `start`
may bring a runner up; this case never calls it.

**Host / environment**: a scratch Factory home at `/tmp/cfuat-tc-1-6-02/home` with no `registry/runner.sock`; the
code at `$PROJECT_ROOT/runtime`. No install, no GitHub, no tmux. Commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] `uv` is on `PATH` (verify: `command -v uv` prints an absolute path)
- [ ] The CLI app ships with the code (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" && echo cli` prints `cli`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No runner socket exists for this home (verify: `test ! -e /tmp/cfuat-tc-1-6-02/home/registry/runner.sock && echo down` prints `down`)

---

### TC-1.6-02: The refusal is the plain sentence, the exit is 1, and `--json` carries CF601

**Priority**: Critical
**Design Ref**: `03-ingress-api/runner-socket.md` Runner down row; `01-project-structure/error-codes.md` `CF601 RUNNER_UNAVAILABLE` row and `EXIT_CODES`; code `RUNNER_NOT_RUNNING` (`runtime/celestia/shared/api/impl/runner_rpc_api.py:11`), `call_runner` (`runtime/celestia/shared/transports/cli/runner_commands.py:68`)

**Given** a scratch home with no socket — verify: the block prints `down`  
```bash
export FACTORY_HOME="/tmp/cfuat-tc-1-6-02/home"
mkdir -p "$FACTORY_HOME"
test ! -S "$FACTORY_HOME/registry/runner.sock" && echo down
```
**And** no runner process serves it — verify: `pgrep -fl 'runner_app.py --home /tmp/cfuat-tc-1-6-02'` prints nothing  

**When** the User runs `celestia status`, then `celestia status --json`  
```bash
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" status \
  > "$RUN_DIR/evidence/tc-1-6-02-plain.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-6-02-plain.out"
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" status --json \
  > "$RUN_DIR/evidence/tc-1-6-02-json.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-6-02-json.out"
```

**Then** the plain run exits 1 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-6-02-plain.out"` prints `exit=1`  
**And** it prints exactly the runner sentence — verify: `head -1 "$RUN_DIR/evidence/tc-1-6-02-plain.out"` prints `The Factory runner is not running; run the command again in a minute`  
**And** the JSON run exits 1 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-6-02-json.out"` prints `exit=1`  
**And** the object carries `failed` and `CF601` and no `data` — verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline()); print(d["status"], d["code"], "data" in d)' "$RUN_DIR/evidence/tc-1-6-02-json.out"` prints `failed CF601 False`  
**And** no socket was created by the CLI — verify: `test ! -e "$FACTORY_HOME/registry/runner.sock" && echo still-down` prints `still-down`  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-tc-1-6-02
rm -f "$RUN_DIR/evidence/tc-1-6-02-plain.out" "$RUN_DIR/evidence/tc-1-6-02-json.out"
```
