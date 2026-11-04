# TC-5.1-03: A not-set check fails the gate

Proves Story 5.1 acceptance criterion 4 (`epics.md:1484-1485`, D28): given a check whose `command = ""`,
that check run fails with "not set" and `factory-quality` fails, so no PR is Gold until the setup Story sets
it.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-15/`), 5/5 checks

**Host / environment**: the VM `factory-lab`, the Factory checkout at `$PROJECT_ROOT`, and a scratch git
tree under `$RUN_DIR` whose head contract leaves `checks.types.command` empty, as the `other` preset ships
it. No real GitHub, product repo, keychain or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/quality_app.py"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `git` and `uv` answer (verify: `git --version; uv --version` prints both versions)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.1-03: `factory-quality/types` fails "not set" and the gate fails

**Priority**: Critical
**Design Ref**: `shared/domain/rules/quality_contract.py` `verdict` (NOT_SET); `apps/quality_app.py` `_gate_verdict`; D28; AD-18

**Given** a scratch git tree whose head contract sets `types.command = ""`  
```bash
export RUN_DIR PROJECT_ROOT
WORK="$RUN_DIR/work-5103"
mkdir -p "$RUN_DIR/evidence"
rm -rf "$WORK"
mkdir -p "$WORK/head/.factory-runtime/config"
cd "$WORK/head"
git init -q -b main
cat > .factory-runtime/config/quality.toml <<'TOML'
[checks.lint]
command = "true"
rule = "zero"

[checks.types]
command = ""
rule = "zero"
TOML
echo '{"name": "scratch", "version": "1.0.0", "scripts": {"test": "true"}}' > package.json
git add -A
git -c user.email=uat@example.com -c user.name=UAT commit -qm base
git worktree add -q "$WORK/base" HEAD
git -c user.email=uat@example.com -c user.name=UAT commit -q --allow-empty -m head
grep -n 'command = ""' .factory-runtime/config/quality.toml | tee "$RUN_DIR/evidence/tc-5103-blank.txt"
```  
**When** the Quality Contract app runs over both worktrees  
```bash
export RUN_DIR PROJECT_ROOT
WORK="$RUN_DIR/work-5103"
SHA=$(git -C "$WORK/head" rev-parse HEAD)
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/quality_app.py" \
  --worktree "$WORK/head" --base-worktree "$WORK/base" --sha "$SHA" --out "$WORK/out" \
  > "$RUN_DIR/evidence/tc-5103-app.out" 2>&1
echo "exit=$?" | tee -a "$RUN_DIR/evidence/tc-5103-app.out"
cp -r "$WORK/out" "$RUN_DIR/evidence/tc-5103-out"
cat "$RUN_DIR/evidence/tc-5103-app.out"
```  
**Then** the app exits 1, because the gate failed — verify: `grep -qx 'exit=1' "$RUN_DIR/evidence/tc-5103-app.out"` prints nothing and `echo $?` prints `0`  
**And** `factory-quality/types` is `failure` with "not set" — verify: the python block prints `types failure` and `types reason not set`  
**And** `factory-quality` is `failure` and names that check — verify: the python block prints `gate failure` and `failed: factory-quality/types`  
```bash
python3 - "$RUN_DIR/evidence/tc-5103-out" <<'PY'
import json, sys
from pathlib import Path

bodies = {path.stem: json.loads(path.read_text()) for path in sorted(Path(sys.argv[1]).glob("*.json"))}
types = bodies["factory-quality-types"]
gate = bodies["factory-quality"]
print("types", types["conclusion"], "reason", types["output"]["title"])
print("gate", gate["conclusion"], gate["output"]["title"])
assert types["conclusion"] == "failure"
assert types["output"]["title"] == "not set"
assert gate["conclusion"] == "failure"
assert gate["output"]["title"] == "failed: factory-quality/types"
PY
```  

**Cleanup**:
```bash
git -C "$RUN_DIR/work-5103/head" worktree remove --force "$RUN_DIR/work-5103/base" 2>/dev/null || true
rm -rf "$RUN_DIR/work-5103"
```
