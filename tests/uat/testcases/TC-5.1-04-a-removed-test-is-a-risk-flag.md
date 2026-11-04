# TC-5.1-04: A removed test is a risk flag

Proves Story 5.1 acceptance criterion 2 for the test half (`epics.md:1478-1479`, AD-18 `:499`): given a
test file at the merge base that the head commit deletes, the app posts `quality-weakened` as `neutral` with
one `weakened-test` line naming the path, and the gate is unchanged.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-15/`), 5/5 checks

**Host / environment**: the VM `factory-lab`, the Factory checkout at `$PROJECT_ROOT`, and a scratch git
tree under `$RUN_DIR` whose base commit holds `tests/test_b.py` and whose head commit removes it. No real
GitHub, product repo, keychain or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/quality_app.py"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `git` and `uv` answer (verify: `git --version; uv --version` prints both versions)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.1-04: the carrier names the removed test path

**Priority**: Critical
**Design Ref**: `shared/domain/rules/quality_contract.py` `test_weakenings`; `apps/quality_app.py` `_test_inventory`; AD-18

**Given** a scratch git tree whose base commit holds two test files and whose head commit holds one  
```bash
export RUN_DIR PROJECT_ROOT
WORK="$RUN_DIR/work-5104"
mkdir -p "$RUN_DIR/evidence"
rm -rf "$WORK"
mkdir -p "$WORK/head/.factory-runtime/config" "$WORK/head/tests"
cd "$WORK/head"
git init -q -b main
cat > .factory-runtime/config/quality.toml <<'TOML'
[checks.lint]
command = "true"
rule = "zero"
TOML
echo '{"name": "scratch", "version": "1.0.0", "scripts": {"test": "true"}}' > package.json
printf 'def test_one():\n    pass\n' > tests/test_a.py
printf 'def test_two():\n    pass\n' > tests/test_b.py
git add -A
git -c user.email=uat@example.com -c user.name=UAT commit -qm base
git worktree add -q "$WORK/base" HEAD
git rm -q tests/test_b.py
git -c user.email=uat@example.com -c user.name=UAT commit -qm removed
ls "$WORK/base/tests" "$WORK/head/tests" | tee "$RUN_DIR/evidence/tc-5104-tests.txt"
```  
**When** the Quality Contract app runs over both worktrees  
```bash
export RUN_DIR PROJECT_ROOT
WORK="$RUN_DIR/work-5104"
SHA=$(git -C "$WORK/head" rev-parse HEAD)
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/quality_app.py" \
  --worktree "$WORK/head" --base-worktree "$WORK/base" --sha "$SHA" --out "$WORK/out" \
  > "$RUN_DIR/evidence/tc-5104-app.out" 2>&1
echo "exit=$?" | tee -a "$RUN_DIR/evidence/tc-5104-app.out"
cp -r "$WORK/out" "$RUN_DIR/evidence/tc-5104-out"
cat "$RUN_DIR/evidence/tc-5104-app.out"
```  
**Then** the app exits 0, because a weakening never fails CI — verify: `grep -qx 'exit=0' "$RUN_DIR/evidence/tc-5104-app.out"` prints nothing and `echo $?` prints `0`  
**And** `quality-weakened` is `neutral` with one `weakened-test` line naming the path — verify: the python block prints `carrier neutral` and `weakened-test: tests/test_b.py removed`  
**And** the gate is still `success` — verify: the python block prints `gate success`  
```bash
python3 - "$RUN_DIR/evidence/tc-5104-out" <<'PY'
import json, sys
from pathlib import Path

bodies = {path.stem: json.loads(path.read_text()) for path in sorted(Path(sys.argv[1]).glob("*.json"))}
carrier = bodies["quality-weakened"]
lines = carrier["output"]["summary"].splitlines()
print("carrier", carrier["conclusion"])
print("lines:", lines)
print("gate", bodies["factory-quality"]["conclusion"])
assert carrier["conclusion"] == "neutral"
assert lines == ["weakened-test: tests/test_b.py removed"]
assert bodies["factory-quality"]["conclusion"] == "success"
PY
```  

**Cleanup**:
```bash
git -C "$RUN_DIR/work-5104/head" worktree remove --force "$RUN_DIR/work-5104/base" 2>/dev/null || true
rm -rf "$RUN_DIR/work-5104"
```
