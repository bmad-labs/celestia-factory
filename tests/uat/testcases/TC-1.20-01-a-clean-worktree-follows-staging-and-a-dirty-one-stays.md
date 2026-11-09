# TC-1.20-01: A clean Role worktree follows `staging`, a dirty one keeps its work

Proves Story 1.20 acceptance criteria 1 to 4 (`epics.md` Story 1.20 — write the entry before the run; the
criteria are recorded in `spec-1-20-worktree-refresh.md` — AD-8): on a later
`celestia start`, `work/po` moves to the current `origin/staging` when it holds nothing of its own; when it
holds an uncommitted change it keeps its `HEAD` and its file, the start logs at warning, opens health
problem `worktree-stale:po` naming the path, and the summary of that start names it.

**Status**: PENDING — written for the Story 1.20 VM run

**Host / environment**: the VM `factory-lab` (macOS 15), the product repo `bmad-labs/celestia-factory-test`
with the App installed, cloned at `$PRODUCT_ROOT`; its Factory home at
`~/.celestia/bmad-labs-celestia-factory-test`; the runtime deployed under `$PRODUCT_ROOT/.factory-runtime`;
a complete Blueprint at `$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts`. Commands run from
`$PRODUCT_ROOT`. This is the environment of `TC-1.7-03`, whose start builds the work clone.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout and `PRODUCT_ROOT` the product repo (verify: `test -d "$PRODUCT_ROOT/.factory-runtime" && echo runtime-ok` prints `runtime-ok`)  
- [ ] An earlier start built the work clone, so the six worktrees exist (verify: `ls -d "$FACTORY_HOME"/work/{staging,po,architect,delivery-manager,review-lead,operations-director} | wc -l` prints `6`)  
- [ ] `work/po` is clean (verify: `git -C "$FACTORY_HOME/work/po" status --porcelain | wc -l` prints `0`; when it does not, stop the Factory and move the PO's own work aside first — this case never discards it)  
- [ ] The product repo has `main` and `staging` (verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh api "repos/bmad-labs/celestia-factory-test/branches/staging" --jq .name` prints `staging`)  
- [ ] No `worktree-stale` problem is open before Part A (verify: `python3 -c 'import json,sys; print([p["key"] for p in json.load(open(sys.argv[1]))["problems"] if p["key"].startswith("worktree-stale")])' "$FACTORY_HOME/registry/health.json"` prints `[]`; a key here means a Role's work is at risk, so stop and let its Agent push or discard it first)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `mkdir -p "$RUN_DIR/evidence" && ls "$RUN_DIR/evidence"`)

---

### TC-1.20-01: Part A — the clean PO worktree advances with the start

**Priority**: Critical
**Design Ref**: `designs/04-egress-api/git.md:26` Role worktree row; `designs/01-project-structure/modules.md:41` `StartFactoryUseCase` row; AD-8; Story 1.20 AC 1 and 5

**Given** the Factory is stopped, the PO worktree is clean, and `main` gets one new commit  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export BLUEPRINT=".ai-aftifacts/planning-artifacts"
cd "$PRODUCT_ROOT"
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" stop \
  > "$RUN_DIR/evidence/tc-12001-stop-a.out" 2>&1
git -C "$FACTORY_HOME/work/po" status --porcelain | wc -l
git -C "$FACTORY_HOME/work/po" rev-parse HEAD > "$RUN_DIR/evidence/tc-12001-po-before.txt"
git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging > "$RUN_DIR/evidence/tc-12001-staging-before.txt"
# The App token goes in per-call config, as the runner does it: no file, no credential helper.
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0="http.https://github.com/.extraheader"
export GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$(cat "$FACTORY_HOME/secrets/app-token")" | base64)"
git clone --quiet "$(git -C "$FACTORY_HOME/gate" remote get-url origin)" "$RUN_DIR/evidence/push-a"
printf 'story 1.20 part A\n' > "$RUN_DIR/evidence/push-a/uat-12001.md"
git -C "$RUN_DIR/evidence/push-a" add uat-12001.md
git -C "$RUN_DIR/evidence/push-a" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "test(uat): 1.20 part A"
git -C "$RUN_DIR/evidence/push-a" push --quiet origin HEAD:main
rm -rf "$RUN_DIR/evidence/push-a"
```
**And** `main` now differs from `staging` — verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh api "repos/bmad-labs/celestia-factory-test/compare/staging...main" --jq .status` prints `ahead`  

**When** the User runs `celestia start` again on the same Blueprint  
```bash
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-12001-start-a.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-12001-start-a.out"
```

**Then** the start exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-12001-start-a.out"` prints `exit=0`  
**And** `staging/` moved to the new `origin/staging` — verify: `test "$(git -C "$FACTORY_HOME/work/staging" rev-parse HEAD)" != "$(cat "$RUN_DIR/evidence/tc-12001-staging-before.txt")" && echo staging-moved` prints `staging-moved`  
**And** `work/po` now sits at `origin/staging` — verify: `test "$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)" = "$(git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging)" && echo po-at-staging` prints `po-at-staging`  
**And** `work/po` holds the new `main` file — verify: `test -f "$FACTORY_HOME/work/po/uat-12001.md" && echo po-has-main` prints `po-has-main`  
**And** no `worktree-stale` problem is open — verify: `python3 -c 'import json,sys; print([p["key"] for p in json.load(open(sys.argv[1]))["problems"]])' "$FACTORY_HOME/registry/health.json" | grep -c worktree-stale` prints `0`  
**And** the summary names no stale worktree — verify: `grep -Fc 'was not reset to origin/staging' "$RUN_DIR/evidence/tc-12001-start-a.out"` prints `0`  

---

### TC-1.20-01: Part B — the dirty PO worktree stays and records the problem

**Priority**: Critical
**Design Ref**: `designs/04-egress-api/git.md:26` Role worktree row; AD-8; Story 1.20 AC 2, 3 and 4

**Given** the Factory is stopped, `work/po` holds one uncommitted file, and `main` gets another commit  
```bash
cd "$PRODUCT_ROOT"
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" stop \
  > "$RUN_DIR/evidence/tc-12001-stop-b.out" 2>&1
printf 'the PO is still writing\n' > "$FACTORY_HOME/work/po/uat-dirty.txt"
git -C "$FACTORY_HOME/work/po" rev-parse HEAD > "$RUN_DIR/evidence/tc-12001-po-dirty-head.txt"
git clone --quiet "$(git -C "$FACTORY_HOME/gate" remote get-url origin)" "$RUN_DIR/evidence/push-b"
printf 'story 1.20 part B\n' > "$RUN_DIR/evidence/push-b/uat-12001b.md"
git -C "$RUN_DIR/evidence/push-b" add uat-12001b.md
git -C "$RUN_DIR/evidence/push-b" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "test(uat): 1.20 part B"
git -C "$RUN_DIR/evidence/push-b" push --quiet origin HEAD:main
rm -rf "$RUN_DIR/evidence/push-b"
```

**When** the User runs `celestia start` again  
```bash
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-12001-start-b.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-12001-start-b.out"
```

**Then** the start exits 0 and the Agents still run — verify: `grep -Fc 'Agents running:' "$RUN_DIR/evidence/tc-12001-start-b.out"` prints `1`  
**And** `work/po` keeps its `HEAD` — verify: `test "$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)" = "$(cat "$RUN_DIR/evidence/tc-12001-po-dirty-head.txt")" && echo po-kept-head` prints `po-kept-head`  
**And** the uncommitted file is still there — verify: `cat "$FACTORY_HOME/work/po/uat-dirty.txt"` prints `the PO is still writing`  
**And** `registry/health.json` holds `worktree-stale:po` naming the path — verify: `python3 - "$FACTORY_HOME/registry/health.json" "$FACTORY_HOME/work/po" <<'PY'` prints `stale-problem-ok`  
```python
import json, sys
problems = json.load(open(sys.argv[1]))["problems"]
[found] = [p for p in problems if p["key"] == "worktree-stale:po"]
assert sys.argv[2] in found["message"] and "uncommitted change" in found["message"], found["message"]
print("stale-problem-ok")
PY
```
**And** the summary of that start names the problem — verify: `grep -Fc "was not reset to origin/staging" "$RUN_DIR/evidence/tc-12001-start-b.out"` prints `1`  
**And** the runner log warns — verify: `grep -Fc "was not reset to origin/staging" "$FACTORY_HOME/logs/runner.err.log"` prints `1` or more  

**Cleanup** — remove the case's own file, then prove the next start closes the problem:  
```bash
rm "$FACTORY_HOME/work/po/uat-dirty.txt"
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-12001-start-c.out" 2>&1
python3 -c 'import json,sys; print([p["key"] for p in json.load(open(sys.argv[1]))["problems"]])' \
  "$FACTORY_HOME/registry/health.json" | tee "$RUN_DIR/evidence/tc-12001-health-after.txt"
```
`tee` prints `[]`, and `work/po` sits at `origin/staging` again. Then run `celestia stop`.

## Notes

- Part A needs one pushed commit on `main`, because `staging` only moves when `main` moves (AD-7). The
  case pushes it with the App token's clone, never with the User's own credentials.
- Part B must not run before Part A: Part A proves the reset, Part B proves the block that follows a real
  `origin/staging` move.
- The dirty file is the case's own (`uat-dirty.txt`). The case never writes over a PO file it did not make.
- The two marker files `uat-12001.md` and `uat-12001b.md` stay on `main` and reach `staging` through the
  start's own sync. They are the proof that `staging` moved, and a later case may leave them in place.
