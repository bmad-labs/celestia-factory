# TC-9.6-01: A missing skill stops the start

Proves Story 9.6 (`epics.md:2352-2372`; CAP-6 `SPEC.md:93-100`; D3; FR-1, FR-42; AD-22): a product with
no `bmad-build-auto` makes `celestia install-check` exit 3 with `CF614`, one sentence names the skill, the
product path and `npx bmad-method@6.12.4 install`, `celestia start` refuses before any Agent or pane
exists, and the declared fallback `bmad-build` satisfies the need when it is present.

**Status**: **NOT RUN** — drivable on `factory-lab` once this branch is deployed to the runtime, not
scheduled. No block below has run.

**Host / environment**: the VM `factory-lab`, its installed scratch product
`/Users/admin/uat/celestia-factory-test`, its Factory home and the `celestia` CLI shim. The host is not the
test bed.

**Harness gate**: Control FULL — the agent moves two skill folders in the product and runs the real
`celestia` CLI. Observation FULL — the response object, the exit code, the skill folder listing, the
tmux pane list and the `session.started` records are read back; the case never treats the printed summary
alone as the observation. The gate is unmeasured until the case runs.

**Priority**: Critical.

**Design ref**: `epics.md:2352-2372`; CAP-6 (`SPEC.md:93-100`); D3; FR-1, FR-42; AD-22;
`designs/01-project-structure/error-codes.md` `CF614`; `skills/factory-dev/SKILL.md` `requires-skills`.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export PRODUCT="${PRODUCT:-/Users/admin/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
export CELESTIA="${CELESTIA:-$FACTORY_HOME/bin/celestia}"
export BLUEPRINT="${BLUEPRINT:?export BLUEPRINT to the product Blueprint path}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The product holds BMAD skills and the Role skills: `test -f "$PRODUCT/.claude/skills/bmad-build/SKILL.md"`
  and `test -f "$PRODUCT/.claude/skills/factory-dev/SKILL.md"`  
- [ ] The untouched product passes: `cd "$PRODUCT" && "$CELESTIA" install-check` exits 0  
- [ ] No Agent runs before the case: `"$CELESTIA" stop` answers `Stopped.` and
  `tmux -L celestia list-panes -a -F '#{pane_id}'` prints nothing  
- [ ] This branch's check is the one the shim runs:
  `grep -c "SKILL_MISSING" "$FACTORY_HOME/runtime/$(jq -r .sha "$FACTORY_HOME/registry/runtime.json")/celestia/shared/domain/rules/skill_check.py"`
  prints `1`  
- [ ] The two skills are not committed on `main`:
  `git -C "$PRODUCT" cat-file -e main:.claude/skills/bmad-build 2>/dev/null` fails, so the checkout and
  `origin/staging` can differ  
- [ ] The guest's user-level skills hold no BMAD skill:
  `ls "$HOME/.claude/skills" 2>/dev/null | grep -c '^bmad-'` prints `0`, so only the product tree can
  satisfy the check  
- [ ] The product's Role skills carry this branch's declaration:
  `grep -l '^requires-skills:' "$PRODUCT"/.claude/skills/factory-*/SKILL.md | wc -l` prints `5`  

---

### Scenario 1: `install-check` refuses with `CF614` and names the skill, the path and the command

**Priority**: Critical
**Design Ref**: `epics.md:2360-2362, 2367-2369`; `error-codes.md` `CF614`; G4

**Given** the product's `bmad-build-auto` and its fallback `bmad-build` are moved out of `.claude/skills`  
```bash
export PRODUCT CELESTIA RUN_DIR
mv "$PRODUCT/.claude/skills/bmad-build-auto" "$PRODUCT/.claude/skills/.bmad-build-auto.off" 2>/dev/null || true
mv "$PRODUCT/.claude/skills/bmad-build" "$PRODUCT/.claude/skills/.bmad-build.off" 2>/dev/null || true
find "$PRODUCT/.claude/skills" -maxdepth 1 -mindepth 1 -type d | sort > "$RUN_DIR/evidence/tc-9601-skills-before.txt"
cd "$PRODUCT"
"$CELESTIA" install-check --json > "$RUN_DIR/evidence/tc-9601-s1.json" 2> "$RUN_DIR/evidence/tc-9601-s1-err.txt"
echo "exit=$?" > "$RUN_DIR/evidence/tc-9601-s1-exit.txt"
find "$PRODUCT/.claude/skills" -maxdepth 1 -mindepth 1 -type d | sort > "$RUN_DIR/evidence/tc-9601-skills-after.txt"
```  
**When** the real `celestia install-check` runs in the product  
**Then** it exits 3 with `CF614 SKILL_MISSING`  
(verify: `cat "$RUN_DIR/evidence/tc-9601-s1-exit.txt"` prints `exit=3`, and
`jq -r '.code' "$RUN_DIR/evidence/tc-9601-s1.json"` prints `CF614`)  

**And** one sentence names `bmad-build-auto`, its fallback, the product path and the BMAD command  
(verify: `jq -r '.message' "$RUN_DIR/evidence/tc-9601-s1.json"` holds `bmad-build-auto (fallback bmad-build)`,
`$PRODUCT` and `npx bmad-method@6.12.4 install`)  

**And** the Factory installs nothing: the skill folders are the same before and after the check  
(verify: `diff "$RUN_DIR/evidence/tc-9601-skills-before.txt" "$RUN_DIR/evidence/tc-9601-skills-after.txt"`
prints nothing)  

---

### Scenario 2: `start` refuses before any Agent or pane exists

**Priority**: Critical
**Design Ref**: `epics.md:2364-2365`; CAP-6; AD-22

**Given** the checkout holds both skills again but they were never committed or pushed, so the
`origin/staging` worktree lacks them, and no Agent runs  
```bash
export PRODUCT CELESTIA BLUEPRINT FACTORY_HOME RUN_DIR
mv "$PRODUCT/.claude/skills/.bmad-build-auto.off" "$PRODUCT/.claude/skills/bmad-build-auto" 2>/dev/null || true
mv "$PRODUCT/.claude/skills/.bmad-build.off" "$PRODUCT/.claude/skills/bmad-build" 2>/dev/null || true
git -C "$PRODUCT" status --porcelain .claude/skills > "$RUN_DIR/evidence/tc-9601-s2-checkout.txt"
"$CELESTIA" stop > "$RUN_DIR/evidence/tc-9601-s2-stop.txt" 2>&1 || true
tmux -L celestia list-panes -a -F '#{pane_id}' > "$RUN_DIR/evidence/tc-9601-s2-panes-before.txt" 2>&1 || true
"$CELESTIA" start "$BLUEPRINT" --json > "$RUN_DIR/evidence/tc-9601-s2.json" 2> "$RUN_DIR/evidence/tc-9601-s2-err.txt"
echo "exit=$?" > "$RUN_DIR/evidence/tc-9601-s2-exit.txt"
tmux -L celestia list-panes -a -F '#{pane_id}' > "$RUN_DIR/evidence/tc-9601-s2-panes-after.txt" 2>&1 || true
find "$FACTORY_HOME/gate/state/.factory/agents" -name sessions.jsonl -newer "$RUN_DIR/evidence/tc-9601-s1.json" \
  > "$RUN_DIR/evidence/tc-9601-s2-new-sessions.txt" 2>/dev/null || true
```  
**When** the real `celestia start` runs  
**Then** it refuses with `CF614` and exit 3  
(verify: `cat "$RUN_DIR/evidence/tc-9601-s2-exit.txt"` prints `exit=3`, and
`jq -r '.code' "$RUN_DIR/evidence/tc-9601-s2.json"` prints `CF614`)  

**And** the sentence names the product repo root, not the staging worktree, and says commit and push  
(verify: `jq -r '.message' "$RUN_DIR/evidence/tc-9601-s2.json"` holds `$PRODUCT`, holds
`commit and push`, holds `origin/staging`, and does not hold `work/staging`)  

**And** no pane opened  
(verify: `grep -c '^%' "$RUN_DIR/evidence/tc-9601-s2-panes-after.txt"` prints `0`, since a pane id
starts with `%` and the `no server running` line does not)  

**And** no `session.started` record was written by this start  
(verify: `test ! -s "$RUN_DIR/evidence/tc-9601-s2-new-sessions.txt"`)  

---

### Scenario 3: the fallback satisfies the need and every group prints one line

**Priority**: Critical
**Design Ref**: `epics.md:2364-2365, 2371-2372`; G1

**Given** `bmad-build` is restored while `bmad-build-auto` stays absent  
```bash
export PRODUCT CELESTIA RUN_DIR
mv "$PRODUCT/.claude/skills/.bmad-build.off" "$PRODUCT/.claude/skills/bmad-build"
cd "$PRODUCT"
"$CELESTIA" install-check > "$RUN_DIR/evidence/tc-9601-s3.txt" 2>&1
echo "exit=$?" > "$RUN_DIR/evidence/tc-9601-s3-exit.txt"
grep '^factory-' "$RUN_DIR/evidence/tc-9601-s3.txt" > "$RUN_DIR/evidence/tc-9601-s3-groups.txt" || true
```  
**When** the real `celestia install-check` runs  
**Then** it exits 0  
(verify: `cat "$RUN_DIR/evidence/tc-9601-s3-exit.txt"` prints `exit=0`)  

**And** the Dev's line names the fallback  
(verify: `grep -c '^factory-dev: bmad-build-auto (fallback bmad-build) ok$' "$RUN_DIR/evidence/tc-9601-s3-groups.txt"`
prints `1`)  

**And** one line exists per checked skill group  
(verify: `wc -l < "$RUN_DIR/evidence/tc-9601-s3-groups.txt"` prints `10`, the five Role skills' declared
needs: Architect 2, Delivery Manager 1, Dev 1, Operations Director 1, PO 5)  

## Cleanup

- [ ] Put `bmad-build-auto` back if it was moved:
  `mv "$PRODUCT/.claude/skills/.bmad-build-auto.off" "$PRODUCT/.claude/skills/bmad-build-auto" 2>/dev/null || true`  
- [ ] Confirm the product passes again: `cd "$PRODUCT" && "$CELESTIA" install-check` exits 0  
- [ ] Leave the product `/Users/admin/uat/celestia-factory-test` unchanged, apart from the restored folders.  
- [ ] Keep the run's evidence folder.  
- [ ] Stop the VM with `tart-box stop`, then write the result after `tart-box status` says it is off.  
