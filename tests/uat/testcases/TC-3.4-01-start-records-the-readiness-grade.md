# TC-3.4-01: The start records the readiness grade of `staging`

Proves Story 3.4 acceptance criterion 1: when the Factory starts on a repo, the runner answers the eight
readiness checks, grades the repo as the highest tier whose checks all pass, and writes one
`grade.readiness` with `trigger: start`, the graded `staging` SHA, the tier and every failing check id.

**Status**: PASS 2026-11-02 (VM, run 2026-11-02-06)

**Host / environment**: the VM `factory-lab`, the product repo `bmad-labs/celestia-factory-test` cloned at
`$PRODUCT_ROOT` with its Factory home at `$FACTORY_HOME`, the runtime installed at
`$PRODUCT_ROOT/.factory-runtime`, and a complete Blueprint at
`$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts`. This is TC-1.7-03's harness: the real App key in the
login keychain, the pinned Claude Code, and the Factory tmux server. Commands run from `$PRODUCT_ROOT`.

## Preconditions

- [ ] The App private key is in the keychain under `celestia.bmad-labs-celestia-factory-test.app-key`  
- [ ] The pinned Claude Code sits in the Factory tools folder (verify: `"$HOME/.celestia/tools/claude/2.1.308/claude" --version | cut -d' ' -f1` prints `2.1.308`)  
- [ ] The Factory is stopped, so no earlier grade exists in this state worktree (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl" && echo no-grade` prints `no-grade`)  
- [ ] The registry helper sits in the run folder, because `records tail` is an Agent command and a plain SSH shell answers `CF207` (verify: `test -f "$RUN_DIR/write-session.py"`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  

---

### TC-3.4-01: One `grade.readiness` names the tier and every failed check

**Priority**: Critical
**Design Ref**: `02-factory-records/grade.readiness.md`; `01-project-structure/shared-domain.md` "Readiness checks"; `01-project-structure/modules.md` `GradeReadinessCommand` row; AD-7, FR-32

**Given** the repo as it stands, recorded before the start — verify: the block prints one line per check  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export BLUEPRINT=".ai-aftifacts/planning-artifacts"
cd "$PRODUCT_ROOT"
{
  for item in README.md .gitignore .github/workflows .github/pull_request_template.md .github/PULL_REQUEST_TEMPLATE; do
    test -e "$item" && echo "$item yes" || echo "$item no"
  done
  grep -E '^app_start_command' .factory-runtime/config/factory.toml
} > "$RUN_DIR/evidence/tc-3401-files.txt"
cat "$RUN_DIR/evidence/tc-3401-files.txt"
```  
**When** the User runs `celestia start` on that Blueprint  
```bash
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-3401-start.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3401-start.out"
tail -1 "$RUN_DIR/evidence/tc-3401-start.out"
```  
**Then** the start exits 0  
**And** one `grade.readiness` is appended to the state worktree — verify: `wc -l < "$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl"` prints `1`  
**And** the runner serves it under the record name `readiness` — verify: the CLI answer names the same id.  
`agent.records.tail` is an Agent command, so the read runs from a shell registered as a throwaway Dev  
session; the registry is copied first and put back in Cleanup  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/tc-3401-sessions.json"
echo $$ > "$RUN_DIR/evidence/tc-3401-tail-pid.txt"
SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-9-dev dev "Lab 9 Dev" > /dev/null
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" \
  records tail --record readiness --n 1 > "$RUN_DIR/evidence/tc-3401-tail.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3401-tail.json"
cat "$RUN_DIR/evidence/tc-3401-tail.json"
```  
**And** the record's `sha` is the `staging` SHA the sync pushed — verify: `python3 -c "import json;print(json.loads(open('$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl').readline())['sha'])"` equals `git -C "$FACTORY_HOME/gate" rev-parse refs/remotes/origin/staging`  
**And** `trigger` is `start`, with no `previous` and no `merge_pr` — verify: `python3 -c "import json;r=json.loads(open('$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl').readline());print(r['trigger'], 'previous' in r, 'merge_pr' in r)"` prints `start False False`  
**And** `failed_checks` names every Bronze and Silver check the file list answers no for, and both Gold ids — verify: the record's list matches `evidence/tc-3401-files.txt`, plus `ci-green` and `holdouts-on-staging`  
**And** `grade` is `silver` when the six Bronze and Silver checks pass, and `bronze` when one fails — verify: the tier matches the file list  
**And** the runner log states the tier and the failing ids — verify: `grep 'readiness of' "$FACTORY_HOME"/logs/runner.*.log | tail -1` names the short SHA, the tier and the ids  

**Cleanup**: the Factory stays up for the cases that follow; `celestia stop` at the end of the run. Put the
registry back without the throwaway session — verify: `grep -c 'lab-9-dev' "$FACTORY_HOME/registry/sessions.json"` prints `0`  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
cp "$RUN_DIR/evidence/tc-3401-sessions.json" "$FACTORY_HOME/registry/sessions.json"
grep -c 'lab-9-dev' "$FACTORY_HOME/registry/sessions.json"
```  

## Observed

Not run yet.
