# TC-5.1-02: A loosened threshold is a risk flag

Proves Story 5.1 acceptance criterion 2 (`epics.md:1478-1479`, AD-18 `:498-499`): given a head contract
whose `min` threshold is lower than the merge base's, the app posts `quality-weakened` as `neutral` with one
`loosened-quality` line, and the gate is unchanged.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-15/`), 5/5 checks

**Host / environment**: the VM `factory-lab`, the Factory checkout at `$PROJECT_ROOT`, and a scratch git
tree under `$RUN_DIR` whose base commit carries `threshold = 80` and whose head commit carries
`threshold = 60`. No real GitHub, product repo, keychain or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/quality_app.py"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `git` and `uv` answer (verify: `git --version; uv --version` prints both versions)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.1-02: the carrier is neutral and the gate stays green

**Priority**: Critical
**Design Ref**: `shared/domain/rules/quality_contract.py` `weakenings`, `Weakening.line`; AD-18; `epics.md:1478-1479`

**Given** a scratch git tree whose base contract sets `threshold = 80` and whose head contract sets `60`  
```bash
export RUN_DIR PROJECT_ROOT
WORK="$RUN_DIR/work-5102"
mkdir -p "$RUN_DIR/evidence"
rm -rf "$WORK"
mkdir -p "$WORK/head/.factory-runtime/config"
cd "$WORK/head"
git init -q -b main
cat > .factory-runtime/config/quality.toml <<'TOML'
[checks.lint]
command = "true"
rule = "zero"

[checks.coverage-changed-lines]
command = "echo 85"
rule = "min"
threshold = 80
TOML
echo '{"name": "scratch", "version": "1.0.0", "scripts": {"test": "true"}}' > package.json
git add -A
git -c user.email=uat@example.com -c user.name=UAT commit -qm base
git worktree add -q "$WORK/base" HEAD
sed -i '' 's/^threshold = 80$/threshold = 60/' .factory-runtime/config/quality.toml
git add -A
git -c user.email=uat@example.com -c user.name=UAT commit -qm loosened
grep '^threshold' "$WORK/base/.factory-runtime/config/quality.toml" "$WORK/head/.factory-runtime/config/quality.toml" \
  | tee "$RUN_DIR/evidence/tc-5102-thresholds.txt"
```  
**When** the Quality Contract app runs over both worktrees  
```bash
export RUN_DIR PROJECT_ROOT
WORK="$RUN_DIR/work-5102"
SHA=$(git -C "$WORK/head" rev-parse HEAD)
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/quality_app.py" \
  --worktree "$WORK/head" --base-worktree "$WORK/base" --sha "$SHA" --out "$WORK/out" \
  > "$RUN_DIR/evidence/tc-5102-app.out" 2>&1
echo "exit=$?" | tee -a "$RUN_DIR/evidence/tc-5102-app.out"
cp -r "$WORK/out" "$RUN_DIR/evidence/tc-5102-out"
cat "$RUN_DIR/evidence/tc-5102-app.out"
```  
**Then** the app exits 0, because a weakening never fails CI — verify: `grep -qx 'exit=0' "$RUN_DIR/evidence/tc-5102-app.out"` prints nothing and `echo $?` prints `0`  
**And** `quality-weakened` is `neutral` with one `loosened-quality` line — verify: the python block prints `carrier neutral` and `loosened-quality: coverage-changed-lines 80 -> 60`  
**And** the gate is still `success` — verify: the python block prints `gate success`  
```bash
python3 - "$RUN_DIR/evidence/tc-5102-out" <<'PY'
import json, sys
from pathlib import Path

bodies = {path.stem: json.loads(path.read_text()) for path in sorted(Path(sys.argv[1]).glob("*.json"))}
carrier = bodies["quality-weakened"]
lines = carrier["output"]["summary"].splitlines()
print("carrier", carrier["conclusion"])
print("lines:", lines)
print("gate", bodies["factory-quality"]["conclusion"])
assert carrier["conclusion"] == "neutral"
assert lines == ["loosened-quality: coverage-changed-lines 80 -> 60"]
assert bodies["factory-quality"]["conclusion"] == "success"
PY
```  

**Cleanup**:
```bash
git -C "$RUN_DIR/work-5102/head" worktree remove --force "$RUN_DIR/work-5102/base" 2>/dev/null || true
rm -rf "$RUN_DIR/work-5102"
```
