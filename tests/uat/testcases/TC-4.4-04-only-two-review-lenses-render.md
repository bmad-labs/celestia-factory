# TC-4.4-04: The rendered `bmad-build-auto` runs only two self-review lenses

Proves Story 4.4 acceptance criterion 3 (`epics.md:1302`, AD-21): the installed
`_bmad/custom/bmad-build-auto.toml` blanks the `blind-hunter` and `intent-alignment` layers, so the review
step a Lab session loads holds only `Edge Case Hunter` and `Verification Gap Reviewer`, and the two
persistent facts and the `FACTORY_RESULT` hand-off are rendered into the workflow it follows.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-14/`), 13/13 checks. The corrected
`epic context missing` check reads each section on its own and expects `2` in the raw workflow. No
Claude Code turn, no GitHub, no keychain.

The `epic context missing` check reads each section on its own: one match in the persistent facts and one in
the completion step. A raw workflow count of `2` is correct, because the fact and the `on_complete` text both
name the condition.

**Host / environment**: the VM `factory-lab` and a scratch product under `$RUN_DIR/product`, installed from
this checkout by the real installer, so the override is the one the installer copies to `_bmad/custom/`.
The installer ships no BMAD engine of its own, so the case adds this checkout's `_bmad/scripts`,
`_bmad/config.toml` and `.claude/skills/bmad-build-auto`, then runs BMAD's own `render_skill.py` with the
product as its project root. Nothing outside `$RUN_DIR` is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/installer/cli.mjs"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `node`, `npm` and `uv` are on `PATH` (verify: `node --version`, `npm --version` and `uv --version` each print a version line)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.4-04: two lenses render, both facts land, and the hand-off names `FACTORY_RESULT`

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-6, AD-21, AD-9 (`_bmad/custom/**` is Protected);
`research/bmad-flows.md` R39 (empty `instruction` disables a layer); `.claude/skills/bmad-build-auto/customize.toml:54-119`;
`bmad-custom/bmad-build-auto.toml`; `epics.md` Story 4.4

**Given** a scratch product installed from this checkout  
```bash
export RUN_DIR
mkdir -p "$RUN_DIR/evidence" "$RUN_DIR/product"
git -C "$RUN_DIR/product" init --quiet
cd "$RUN_DIR/product" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack other \
  > "$RUN_DIR/evidence/tc-4404-install.txt" 2>&1
echo "install_exit=$?" >> "$RUN_DIR/evidence/tc-4404-install.txt"
cat "$RUN_DIR/evidence/tc-4404-install.txt"
```  
**Then** the installer exits 0 — verify: `grep -c '^install_exit=0$' "$RUN_DIR/evidence/tc-4404-install.txt"` prints `1`  
**And** the override lands at `_bmad/custom/bmad-build-auto.toml` with the package's bytes — verify: `cmp -s "$RUN_DIR/product/_bmad/custom/bmad-build-auto.toml" "$PROJECT_ROOT/bmad-custom/bmad-build-auto.toml"; echo $?` prints `0`  

**When** BMAD renders `bmad-build-auto` for that product  
```bash
export RUN_DIR
PRODUCT="$RUN_DIR/product"
cp -R "$PROJECT_ROOT/_bmad/scripts" "$PRODUCT/_bmad/scripts"
cp "$PROJECT_ROOT/_bmad/config.toml" "$PRODUCT/_bmad/config.toml"
mkdir -p "$PRODUCT/.claude/skills"
cp -R "$PROJECT_ROOT/.claude/skills/bmad-build-auto" "$PRODUCT/.claude/skills/bmad-build-auto"
test -f "$PRODUCT/_bmad/custom/bmad-build-auto.toml"
echo "override_present_exit=$?" > "$RUN_DIR/evidence/tc-4404-override.txt"
uv run --no-cache "$PRODUCT/_bmad/scripts/render_skill.py" --project-root "$PRODUCT" \
  --skill "$PRODUCT/.claude/skills/bmad-build-auto" > "$RUN_DIR/evidence/tc-4404-render.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4404-render.txt"
STEP_DIR=$(sed -n 's/^read and follow //p' "$RUN_DIR/evidence/tc-4404-render.txt" | xargs dirname)
grep '^#### ' "$STEP_DIR/step-04-review.md" > "$RUN_DIR/evidence/tc-4404-lenses.txt" 2>&1
cp "$STEP_DIR/workflow.md" "$RUN_DIR/evidence/tc-4404-workflow.md"
awk '/^### Step 2: Load Persistent Facts/{fact=1} fact && /^## /{exit} fact' \
  "$RUN_DIR/evidence/tc-4404-workflow.md" > "$RUN_DIR/evidence/tc-4404-fact-section.txt"
awk '/^### On Complete/{done=1} done && /^## /{exit} done' \
  "$RUN_DIR/evidence/tc-4404-workflow.md" > "$RUN_DIR/evidence/tc-4404-complete-section.txt"
```  
**Then** the render printed one workflow path — verify: `grep -c '^read and follow ' "$RUN_DIR/evidence/tc-4404-render.txt"` prints `1` and `cat "$RUN_DIR/evidence/tc-4404-override.txt"` prints `override_present_exit=0`  
**And** the review step holds exactly two lenses — verify: `grep -c '^#### ' "$RUN_DIR/evidence/tc-4404-lenses.txt"` prints `2`  
**And** they are `Edge Case Hunter` and `Verification Gap Reviewer` — verify: `grep -c '^#### Edge Case Hunter ' "$RUN_DIR/evidence/tc-4404-lenses.txt"` prints `1` and `grep -c '^#### Verification Gap Reviewer ' "$RUN_DIR/evidence/tc-4404-lenses.txt"` prints `1`  
**And** neither blanked lens appears — verify: `grep -c 'Blind Hunter\|Intent Alignment Auditor' "$RUN_DIR/evidence/tc-4404-lenses.txt"` prints `0`  
**And** the workflow names `epic context missing` once in the persistent facts and once in the completion step — verify: `grep -c 'epic context missing' "$RUN_DIR/evidence/tc-4404-fact-section.txt"` prints `1`, `grep -c 'epic context missing' "$RUN_DIR/evidence/tc-4404-complete-section.txt"` prints `1`, and `grep -c 'epic context missing' "$RUN_DIR/evidence/tc-4404-workflow.md"` prints `2`  
**And** the second fact and the hand-off line render — verify: `grep -c 'Read only the entry of your own Story there' "$RUN_DIR/evidence/tc-4404-workflow.md"` prints `1` and `grep -c 'FACTORY_RESULT status=' "$RUN_DIR/evidence/tc-4404-workflow.md"` prints `1`  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/product"
```
