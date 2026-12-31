# TC-9.6-01: A missing skill stops the start

Proves Story 9.6 (`epics.md:2352-2372`; CAP-6 `SPEC.md:93-100`; D3; FR-1, FR-42; AD-22) and Story 11.4 acceptance criterion 5:
a product with no `bmad-build-auto` makes `celestia install-check` exit 3 with `CF614`, one sentence names the skill, the product
path and `npx bmad-method@6.12.4 install`, `celestia start` refuses before any Agent or pane exists, the declared fallback
`bmad-build` satisfies the need when it is present, and a product with no `bmad-deep-recon` is refused by name.

**Status**: PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-07/`)

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/` with
`UAT_INSTALLED=1` and `UAT_REAL_LAUNCHD=1`: a scratch product whose origin is a local folder, a scratch Factory home and the
real runner. The product of the guest, its registry and its settings are not touched. `claude` in the scratch home is the
stand-in; `install-check` asks the pinned install of the guest for its version only.

**Harness gate**: Control YES: the case moves skill folders in the scratch product and runs the real `celestia` CLI. Observation
YES: the response object, the exit code, the folder list, the tmux panes and the `session.started` records are read.

**Priority**: Critical.

**Design ref**: `epics.md:2352-2372`, Story 11.4; CAP-6 (`SPEC.md:93-100`); D3; FR-1, FR-42; AD-22;
`designs/01-project-structure/error-codes.md` `CF614`; `skills/factory-*/SKILL.md` `requires-skills`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` starts with `tart-box: factory-lab is running`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] The checkout holds the BMAD skills (verify: `test -f "$PROJECT_ROOT/.claude/skills/bmad-build-auto/SKILL.md"; echo $?` prints `0`)  

---

### Scenario 1: the complete product passes, and each checked need prints one line

**Priority**: Critical
**Design Ref**: `epics.md:2371-2372`; G1

**Given** a scratch product with a pushed Blueprint and the seven Role skills, and with the BMAD skills in its checkout only  
```bash
export RUN_DIR UAT_INSTALLED=1 UAT_REAL_LAUNCHD=1
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"; E="$RUN_DIR/evidence"; mkdir -p "$E"
W="$PROJECT_ROOT/tests/uat/harness/wait_until.sh"
"$HARNESS/start-harness.sh" fresh > "$E/tc-9601-harness.txt" 2>&1
. "$HARNESS/env.sh"
python3 - "$HARNESS" <<'PY'
import json, pathlib, sys
harness = pathlib.Path(sys.argv[1])
folder = pathlib.Path("/tmp/cfuat-37/tools/claude/2.1.308")
(folder / "claude").write_text(f'''#!/bin/sh
if [ "$1" = auth ]; then echo '{{"loggedIn": true, "authMethod": "oauth"}}'; exit 0; fi
exec python3 "{harness}/claude-stand-in.py" "$@"
''')
(folder / "claude").chmod(0o755)
# The stand-in cannot pass the smoke test of a real Claude Code, so the scratch home holds a passed one.
(folder / "smoke-test.jsonl").write_text(json.dumps({"pin": "2.1.308", "passed": True}) + "\n")
PY
PRODUCT=/tmp/cfuat-37/product; SKILLS="$PRODUCT/.claude/skills"; OFF=/tmp/cfuat-37/skills-off; mkdir -p "$OFF"
git clone --quiet --branch staging "$UAT_ORIGIN" "$PRODUCT"
P="$PRODUCT/.ai-aftifacts/planning-artifacts"
mkdir -p "$P/intent" "$P/prds" "$P/architecture/designs"
echo '# Intent' > "$P/intent/intent.md"; echo '# PRD' > "$P/prds/prd.md"
echo '# Spine' > "$P/architecture/spine.md"; echo '# Design' > "$P/architecture/designs/design.md"
git -C "$PRODUCT" add .ai-aftifacts
git -C "$PRODUCT" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "the Blueprint"
git -C "$PRODUCT" push --quiet origin staging
cp -R "$PROJECT_ROOT"/.claude/skills/bmad-* "$SKILLS/"
# The stand-in `gh` answers no `--version`, so the tool check reads the real one; it makes no GitHub call.
check() { (cd "$PRODUCT" && PATH="/opt/homebrew/bin:$PATH" /tmp/cfuat-37/bin/celestia install-check "$@"); }
folders() { find "$SKILLS" -maxdepth 1 -mindepth 1 -type d | sort; }
```  
**When** the real `celestia install-check` runs in the product  
```bash
check > "$E/tc-9601-s1.txt" 2>&1; echo "exit=$?" > "$E/tc-9601-s1-exit.txt"
grep '^factory-' "$E/tc-9601-s1.txt" > "$E/tc-9601-s1-needs.txt"
```  
**Then** it exits 0 (verify: `cat "$E/tc-9601-s1-exit.txt"` prints `exit=0`)  
**And** one line exists per need of the seven Role skills: Architect 3, Delivery Manager 2, Dev 2, Operations Director 1, PO 6, Review Lead 1, App Validator 1 (verify: `grep -c ' ok$' "$E/tc-9601-s1-needs.txt"` prints `16`)  
**And** each of the seven names the research skill (verify: `grep -c ': bmad-deep-recon ok$' "$E/tc-9601-s1-needs.txt"` prints `7`)  

---

### Scenario 2: `install-check` refuses with `CF614` and names the skill, the path and the command

**Priority**: Critical
**Design Ref**: `epics.md:2360-2362, 2367-2369`; `error-codes.md` `CF614`; G4

**Given** `bmad-build-auto` and its fallback `bmad-build` are moved out of the product  
```bash
mv "$SKILLS/bmad-build-auto" "$SKILLS/bmad-build" "$OFF/"
folders > "$E/tc-9601-s2-before.txt"
```  
**When** the real `celestia install-check` runs in the product  
```bash
check --json > "$E/tc-9601-s2.json" 2> "$E/tc-9601-s2-err.txt"; echo "exit=$?" > "$E/tc-9601-s2-exit.txt"
folders > "$E/tc-9601-s2-after.txt"
```  
**Then** it exits 3 with `CF614` (verify: `cat "$E/tc-9601-s2-exit.txt"; jq -r .code "$E/tc-9601-s2.json"` prints `exit=3` and `CF614`)  
**And** one sentence names the skill, its fallback, the product path and the BMAD command (verify: `jq -r .message "$E/tc-9601-s2.json"` holds `bmad-build-auto (fallback bmad-build)`, `/tmp/cfuat-37/product` and `npx bmad-method@6.12.4 install`)  
**And** the Factory installs nothing (verify: `diff "$E/tc-9601-s2-before.txt" "$E/tc-9601-s2-after.txt"` prints nothing)  

---

### Scenario 3: the fallback satisfies the need

**Priority**: Critical
**Design Ref**: `epics.md:2364-2365, 2371-2372`; G1

**Given** `bmad-build` is back and `bmad-build-auto` stays absent  
```bash
mv "$OFF/bmad-build" "$SKILLS/"
```  
**When** the real `celestia install-check` runs in the product  
```bash
check > "$E/tc-9601-s3.txt" 2>&1; echo "exit=$?" > "$E/tc-9601-s3-exit.txt"
```  
**Then** it exits 0 (verify: `cat "$E/tc-9601-s3-exit.txt"` prints `exit=0`)  
**And** the line of the Dev names the fallback (verify: `grep -c '^factory-dev: bmad-build-auto (fallback bmad-build) ok$' "$E/tc-9601-s3.txt"` prints `1`)  

---

### Scenario 4: a product without the research skill is refused by name

**Priority**: Critical
**Design Ref**: `epics.md` Story 11.4, criterion 5; D34

**Given** only `bmad-deep-recon` is missing  
```bash
mv "$OFF/bmad-build-auto" "$SKILLS/"; mv "$SKILLS/bmad-deep-recon" "$OFF/"
```  
**When** the real `celestia install-check` runs in the product  
```bash
check --json > "$E/tc-9601-s4.json" 2> "$E/tc-9601-s4-err.txt"; echo "exit=$?" > "$E/tc-9601-s4-exit.txt"
```  
**Then** it exits 3 with `CF614` (verify: `cat "$E/tc-9601-s4-exit.txt"; jq -r .code "$E/tc-9601-s4.json"` prints `exit=3` and `CF614`)  
**And** the sentence names `bmad-deep-recon` one time and no other skill (verify: `jq -r .message "$E/tc-9601-s4.json" | grep -o 'missing [^;]*;'` prints `missing bmad-deep-recon;`)  

---

### Scenario 5: `start` refuses before any Agent or pane exists

**Priority**: Critical
**Design Ref**: `epics.md:2364-2365`; CAP-6; AD-22

**Given** the checkout holds every skill again, but nobody pushed the BMAD skills to `staging`, and no Agent runs  
```bash
mv "$OFF/bmad-deep-recon" "$SKILLS/"
check --json | jq -r .code > "$E/tc-9601-s5-check.txt"
git --git-dir "$UAT_ORIGIN" ls-tree --name-only staging .claude/skills/ > "$E/tc-9601-s5-pushed.txt"
```  
**When** the real `celestia start` runs in the product  
```bash
(cd "$PRODUCT" && celestia start --json) > "$E/tc-9601-s5.json" 2> "$E/tc-9601-s5-err.txt"; echo "exit=$?" > "$E/tc-9601-s5-exit.txt"
tmux -L celestia list-panes -a -F '#{pane_id} #{window_name}' > "$E/tc-9601-s5-panes.txt" 2>&1 || true
find "$FACTORY_HOME/gate/state/.factory" -name sessions.jsonl > "$E/tc-9601-s5-sessions.txt" 2>/dev/null || true
test ! -e "$FACTORY_HOME/registry/claude-argv.jsonl"; echo "no_launch=$?" > "$E/tc-9601-s5-launch.txt"
```  
**Then** it refuses with `CF614` and exit 3 (verify: `cat "$E/tc-9601-s5-exit.txt"; jq -r .code "$E/tc-9601-s5.json"` prints `exit=3` and `CF614`)  
**And** the sentence names the product and what to do (verify: `jq -r .message "$E/tc-9601-s5.json"` holds `/tmp/cfuat-37/product`, `bmad-deep-recon`, `commit and push` and `origin/staging`, and does not hold `work/staging`)  
**And** no Agent has a pane, a session record or a launch (verify: `grep -c '^%' "$E/tc-9601-s5-panes.txt"` prints `0`, `test ! -s "$E/tc-9601-s5-sessions.txt"; echo $?` prints `0`, and `cat "$E/tc-9601-s5-launch.txt"` prints `no_launch=0`)  

**Cleanup**:
```bash
"$HARNESS/stop-harness.sh"
```
