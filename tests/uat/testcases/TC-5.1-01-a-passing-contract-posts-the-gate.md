# TC-5.1-01: A passing contract posts the gate

Proves Story 5.1 acceptance criterion 1 (`epics.md:1474-1476`, AD-18 `:494-500`): given a contract that
lists five checks with `command` and `threshold`, the app runs the tests and every check, compares them
with the merge base, and writes one check-run body per result on the PR head SHA, with `factory-quality` as
the gate.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-15/`), 6/6 checks

**Host / environment**: the VM `factory-lab`, the Factory checkout at `$PROJECT_ROOT`, and a scratch git
tree under `$RUN_DIR` with two commits and a base worktree. No real GitHub, product repo, keychain or
Claude Code turn is touched: the app writes JSON bodies and prints a summary, and the workflow that would
post them is not run (`AGENTS.md` §15).

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/quality_app.py"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `git` and `uv` answer (verify: `git --version; uv --version` prints both versions)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.1-01: eight bodies name the head SHA and the gate passes

**Priority**: Critical
**Design Ref**: `shared/domain/rules/quality_contract.py` `verdict`, `check_run_body`; `apps/quality_app.py`; `04-egress-api/github.md:36-37`; AD-18, NFR-5

**Given** a scratch git tree whose base commit and head commit both carry the five-check contract  
```bash
export RUN_DIR PROJECT_ROOT
WORK="$RUN_DIR/work-5101"
mkdir -p "$RUN_DIR/evidence"
rm -rf "$WORK"
mkdir -p "$WORK/head/.factory-runtime/config" "$WORK/head/tests"
cd "$WORK/head"
git init -q -b main
cat > .factory-runtime/config/quality.toml <<'TOML'
[checks.lint]
command = "true"
rule = "zero"

[checks.types]
command = "true"
rule = "zero"

[checks.coverage-changed-lines]
command = "echo 85"
rule = "min"
threshold = 80

[checks.duplication]
command = "echo 3"
rule = "no-new"

[checks.architecture]
command = "true"
rule = "zero"
TOML
echo '{"name": "scratch", "version": "1.0.0", "scripts": {"test": "true"}}' > package.json
printf 'def test_one():\n    pass\n' > tests/test_a.py
git add -A
git -c user.email=uat@example.com -c user.name=UAT commit -qm base
git worktree add -q "$WORK/base" HEAD
git -c user.email=uat@example.com -c user.name=UAT commit -q --allow-empty -m head
SHA=$(git rev-parse HEAD)
echo "base=$(git -C "$WORK/base" rev-parse HEAD) head=$SHA" | tee "$RUN_DIR/evidence/tc-5101-shas.txt"
```  
**When** the Quality Contract app runs over both worktrees for that head SHA  
```bash
export RUN_DIR PROJECT_ROOT
WORK="$RUN_DIR/work-5101"
SHA=$(git -C "$WORK/head" rev-parse HEAD)
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/quality_app.py" \
  --worktree "$WORK/head" --base-worktree "$WORK/base" --sha "$SHA" --out "$WORK/out" \
  > "$RUN_DIR/evidence/tc-5101-app.out" 2>&1
echo "exit=$?" | tee -a "$RUN_DIR/evidence/tc-5101-app.out"
cp -r "$WORK/out" "$RUN_DIR/evidence/tc-5101-out"
cat "$RUN_DIR/evidence/tc-5101-app.out"
```  
**Then** the app exits 0 — verify: `grep -qx 'exit=0' "$RUN_DIR/evidence/tc-5101-app.out"` prints nothing and `echo $?` prints `0`  
**And** it wrote eight bodies — verify: `ls "$RUN_DIR/evidence/tc-5101-out"/*.json | wc -l` prints `8`  
**And** every body names the head SHA, the gate passed and no weakening was posted — verify: the python block prints `gate success`, `carrier success`, `every check passed` and its own assertions pass  
```bash
python3 - "$RUN_DIR/evidence/tc-5101-out" "$(git -C "$RUN_DIR/work-5101/head" rev-parse HEAD)" <<'PY'
import json, sys
from pathlib import Path

bodies = {path.stem: json.loads(path.read_text()) for path in sorted(Path(sys.argv[1]).glob("*.json"))}
sha = sys.argv[2]
print("bodies:", len(bodies), sorted(bodies))
print("shas:", sorted({body["head_sha"] for body in bodies.values()}))
print("gate", bodies["factory-quality"]["conclusion"])
print("carrier", bodies["quality-weakened"]["conclusion"])
print(bodies["factory-quality"]["output"]["title"])
assert len(bodies) == 8
assert {body["head_sha"] for body in bodies.values()} == {sha}
assert bodies["factory-quality"]["conclusion"] == "success"
assert bodies["quality-weakened"]["conclusion"] == "success"
assert bodies["factory-quality"]["output"]["title"] == "every check passed"
assert bodies["factory-quality-tests"]["conclusion"] == "success"
PY
```  

**Cleanup**:
```bash
git -C "$RUN_DIR/work-5101/head" worktree remove --force "$RUN_DIR/work-5101/base" 2>/dev/null || true
rm -rf "$RUN_DIR/work-5101"
```
