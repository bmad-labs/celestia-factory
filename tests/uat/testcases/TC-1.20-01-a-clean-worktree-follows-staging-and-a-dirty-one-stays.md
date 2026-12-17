# TC-1.20-01: A clean Role worktree follows `staging`, a dirty one keeps its work

Proves Story 1.20 acceptance criteria 1 to 4 (`epics.md` Story 1.20, AD-8) on a real `celestia start`:
a clean Role worktree moves to the current `origin/staging` (AC 1); a worktree with an uncommitted change
or a commit `origin/staging` lacks keeps its `HEAD` and opens `worktree-stale:<role>` naming the path
(AC 2); a missing Role worktree is created on `origin/staging` (AC 3); a later start after the work is
gone or merged resets the worktree and removes the problem (AC 4), also when the runner squash-merged the
Agent's commit (decision 6 of `epic-1-close-decisions.md`).

**Status**: see `tests/uat/test-plan.md`.

**Harness gate**: Control YES — the agent runs the real `celestia` CLI against the real launchd runner in
the guest GUI session, and writes the worktree states with `git`. Observation YES — `git rev-parse`,
`git status`, the files in the worktrees, `registry/health.json`, the runner log and the start's printed
answer. No window is needed, so the VM boots headless.

**Host / environment**: the VM `factory-lab` (macOS 15). The product repo `bmad-labs/celestia-factory-test`
with the App installed, cloned at `$PRODUCT_ROOT`. The case runs on the demo Factory home
`$FACTORY_HOME` = `~/.celestia/bmad-labs-celestia-factory-test` and changes its state: it moves `work/po`,
`work/architect` and `work/review-lead` to `origin/staging`, pushes commits to `main` and `staging`, and
merges one PR. That state is scratch: the next demo fixture resets it. Every command runs in the guest
GUI session (`sudo launchctl asuser 501 sudo -u admin zsh -ilc "<cmd>"`), from `$PRODUCT_ROOT`.
After each start and its checks, the case stops the Factory at once, so the Agents only boot.

## Preconditions

- [ ] `PROJECT_ROOT` names the Factory checkout synced into the guest, `PRODUCT_ROOT` the product repo, and `RUN_DIR` this run's folder (verify: `test -d "$PROJECT_ROOT/runtime/celestia" && test -d "$PRODUCT_ROOT/.factory-runtime" && echo env-ok` prints `env-ok`)  
- [ ] The launchd job of the demo home's runner is installed (verify: `test -f "$HOME/Library/LaunchAgents/dev.celestia.bmad-labs-celestia-factory-test.runner.plist" && echo plist-ok` prints `plist-ok`). `celestia stop` boots the job out (`runner_commands.py:86`) and `celestia start` loads it, so a stopped Factory shows no loaded job  
- [ ] An earlier start built the work clone, so the six worktrees exist (verify: `ls -d "$FACTORY_HOME"/work/{staging,po,architect,delivery-manager,review-lead,operations-director} | wc -l` prints `6`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `mkdir -p "$RUN_DIR/evidence" && ls "$RUN_DIR/evidence"`)  

**Setup** — deploy the runtime under test to `main`, start twice so the runner loads it, and put the PO,
Architect and Review Lead worktrees on `origin/staging`:
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export BLUEPRINT=".ai-aftifacts/planning-artifacts"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export REPO="bmad-labs/celestia-factory-test"
# The App token goes in per-call config, as the runner does it: no file, no credential helper.
app_git() {
  git -c http.https://github.com/.extraheader="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$(cat "$FACTORY_HOME/secrets/app-token")" | base64)" "$@"
}
app_gh() { GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh "$@"; }
stop_factory() {
  "$CELESTIA" stop > "$RUN_DIR/evidence/tc-12001-stop-$1.out" 2>&1
  "$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 420 5 -- sh -c "'$CELESTIA' status | grep -Fq 'Stopped. No Agent runs.'"
}
cd "$PRODUCT_ROOT"
app_git ls-remote origin refs/heads/main refs/heads/staging > "$RUN_DIR/evidence/tc-12001-remote-before.txt"
# The demo checkout's `main` can lag GitHub: put the deploy commit on the current `origin/main`.
app_git fetch --quiet origin || exit 1
git switch --quiet main && git reset --quiet --keep origin/main || exit 1
rsync -a --delete --exclude __pycache__ --exclude '*.pyc' \
  "$PROJECT_ROOT/runtime/celestia/" "$PRODUCT_ROOT/.factory-runtime/celestia/"
git add .factory-runtime/celestia
git diff --cached --quiet || git -c user.name=uat -c user.email=uat@example.com commit --quiet -m "chore: deploy the Story 1.20 runtime for TC-1.20-01"
app_git push --quiet origin HEAD:main || exit 1
# The first start loads the recorded runtime and deploys the new one (`runner_commands.py:137`);
# the second start finds the runner on another tree and reloads launchd onto the new deploy.
"$CELESTIA" start "$BLUEPRINT" > "$RUN_DIR/evidence/tc-12001-start-setup-1.out" 2>&1
stop_factory setup-1
"$CELESTIA" start "$BLUEPRINT" > "$RUN_DIR/evidence/tc-12001-start-setup-2.out" 2>&1
ps -axo command | grep '[r]unner_app.py' > "$RUN_DIR/evidence/tc-12001-ps-setup.txt"
cp "$FACTORY_HOME/registry/runtime.json" "$RUN_DIR/evidence/tc-12001-runtime-setup.json"
stop_factory setup-2
for role in po architect review-lead; do
  git -C "$FACTORY_HOME/work/$role" status --porcelain | wc -l      # prints 0 for each Role
  git -C "$FACTORY_HOME/work/$role" checkout --quiet --detach origin/staging
done
```
**And** the second start ran on the deployed tree — verify: `SHA=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$RUN_DIR/evidence/tc-12001-runtime-setup.json"); grep -c "runtime/$SHA/celestia/apps/runner_app.py" "$RUN_DIR/evidence/tc-12001-ps-setup.txt"` prints `1` or more, and both stops print `Stopped. No Agent runs.`  

---

### TC-1.20-01: Part A — a clean worktree follows `staging`, a missing one is created

**Priority**: Critical
**Design Ref**: `designs/01-project-structure/modules.md:41` `StartFactoryUseCase` row; AD-8; Story 1.20 AC 1 and AC 3

**Given** the Factory is stopped, `work/po` is clean, `work/review-lead` is gone, and `main` gets one new commit  
```bash
cd "$PRODUCT_ROOT"
git -C "$FACTORY_HOME/work/po" rev-parse HEAD > "$RUN_DIR/evidence/tc-12001-po-before.txt"
git -C "$FACTORY_HOME/work" worktree remove --force "$FACTORY_HOME/work/review-lead"
app_git clone --quiet "https://github.com/$REPO.git" "$RUN_DIR/evidence/push-a"
printf 'story 1.20 part A\n' > "$RUN_DIR/evidence/push-a/uat-12001.md"
git -C "$RUN_DIR/evidence/push-a" add uat-12001.md
git -C "$RUN_DIR/evidence/push-a" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "test(uat): 1.20 part A"
app_git -C "$RUN_DIR/evidence/push-a" push --quiet origin HEAD:main
rm -rf "$RUN_DIR/evidence/push-a"
```
**When** the User runs `celestia start` on the same Blueprint  
```bash
"$CELESTIA" start "$BLUEPRINT" > "$RUN_DIR/evidence/tc-12001-start-a.out" 2>&1; echo "exit=$?" >> "$RUN_DIR/evidence/tc-12001-start-a.out"
git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging > "$RUN_DIR/evidence/tc-12001-staging-a.txt"
for role in po review-lead; do git -C "$FACTORY_HOME/work/$role" rev-parse HEAD; done > "$RUN_DIR/evidence/tc-12001-heads-a.txt"
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-12001-health-a.json"
stop_factory a
```
**Then** the start exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-12001-start-a.out"` prints `exit=0`  
**And** `work/po` moved to the new `origin/staging` (AC 1) — verify: line 1 of `tc-12001-heads-a.txt` equals `tc-12001-staging-a.txt` and differs from `tc-12001-po-before.txt`  
**And** `work/po` holds the new `main` file — verify: `test -f "$FACTORY_HOME/work/po/uat-12001.md" && echo po-has-main` prints `po-has-main`  
**And** `work/review-lead` exists again on `origin/staging`, detached (AC 3) — verify: line 2 of `tc-12001-heads-a.txt` equals `tc-12001-staging-a.txt`, and `git -C "$FACTORY_HOME/work/review-lead" branch --show-current` prints an empty line  
**And** no `worktree-stale` problem is open — verify: `grep -c worktree-stale "$RUN_DIR/evidence/tc-12001-health-a.json"` prints `0`  

---

### TC-1.20-01: Part B — an uncommitted change and an unmerged commit keep the worktree

**Priority**: Critical
**Design Ref**: `designs/01-project-structure/modules.md:41`; AD-8; Story 1.20 AC 2

**Given** the Factory is stopped, `work/po` holds one uncommitted file, `work/architect` holds one commit that `origin/staging` lacks, and `main` gets another commit  
```bash
cd "$PRODUCT_ROOT"
printf 'the PO is still writing\n' > "$FACTORY_HOME/work/po/uat-dirty.txt"
git -C "$FACTORY_HOME/work/po" rev-parse HEAD > "$RUN_DIR/evidence/tc-12001-po-dirty-head.txt"
printf 'architect note for 1.20\n' > "$FACTORY_HOME/work/architect/uat-12001-architect.md"
git -C "$FACTORY_HOME/work/architect" add uat-12001-architect.md
git -C "$FACTORY_HOME/work/architect" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "docs: architect note for TC-1.20-01"
git -C "$FACTORY_HOME/work/architect" rev-parse HEAD > "$RUN_DIR/evidence/tc-12001-architect-commit.txt"
app_git clone --quiet "https://github.com/$REPO.git" "$RUN_DIR/evidence/push-b"
printf 'story 1.20 part B\n' > "$RUN_DIR/evidence/push-b/uat-12001b.md"
git -C "$RUN_DIR/evidence/push-b" add uat-12001b.md
git -C "$RUN_DIR/evidence/push-b" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "test(uat): 1.20 part B"
app_git -C "$RUN_DIR/evidence/push-b" push --quiet origin HEAD:main
rm -rf "$RUN_DIR/evidence/push-b"
```
**When** the User runs `celestia start` again  
```bash
"$CELESTIA" start "$BLUEPRINT" > "$RUN_DIR/evidence/tc-12001-start-b.out" 2>&1; echo "exit=$?" >> "$RUN_DIR/evidence/tc-12001-start-b.out"
for role in po architect; do git -C "$FACTORY_HOME/work/$role" rev-parse HEAD; done > "$RUN_DIR/evidence/tc-12001-heads-b.txt"
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-12001-health-b.json"
stop_factory b
```
**Then** the start exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-12001-start-b.out"` prints `exit=0`  
**And** `work/po` keeps its `HEAD` and its file — verify: line 1 of `tc-12001-heads-b.txt` equals `tc-12001-po-dirty-head.txt`, and `cat "$FACTORY_HOME/work/po/uat-dirty.txt"` prints `the PO is still writing`  
**And** `work/architect` keeps its commit — verify: line 2 of `tc-12001-heads-b.txt` equals `tc-12001-architect-commit.txt`  
**And** `registry/health.json` holds both problems with path, blocker and remedy — verify: `python3 - "$RUN_DIR/evidence/tc-12001-health-b.json" "$FACTORY_HOME" <<'PY'` prints `stale-problems-ok`  
```python
import json, sys
problems = {p["key"]: p["message"] for p in json.load(open(sys.argv[1]))["problems"]}
po, architect = problems["worktree-stale:po"], problems["worktree-stale:architect"]
assert f"{sys.argv[2]}/work/po was not reset to origin/staging" in po and "1 uncommitted change" in po, po
assert f"{sys.argv[2]}/work/architect" in architect and "a commit that origin/staging lacks" in architect, architect
assert "Push the commit and merge it" in architect, architect
print("stale-problems-ok")
PY
```
**And** the runner log warns for both — verify: `grep -c "work/po was not reset to origin/staging\|work/architect was not reset to origin/staging" "$FACTORY_HOME/logs/runner.err.log"` prints `2` or more  

---

### TC-1.20-01: Part C — a later start resets both after the work is gone or squash-merged

**Priority**: Critical
**Design Ref**: AD-8; AD-16 (`request.done` `merge:<pr>:<sha>`); Story 1.20 AC 4; `epic-1-close-decisions.md` row 6

**Given** the Factory is stopped, the PO's file is removed, and the Architect's commit reached `staging` through a squash merge at its head SHA  
```bash
cd "$PRODUCT_ROOT"
rm "$FACTORY_HOME/work/po/uat-dirty.txt"
ARCH_SHA="$(cat "$RUN_DIR/evidence/tc-12001-architect-commit.txt")"
app_git -C "$FACTORY_HOME/work/architect" push --quiet origin "${ARCH_SHA}:refs/heads/uat/1-20-squash"   # braces: zsh reads `$ARCH_SHA:r` as a modifier
PR="$(app_gh pr create --repo "$REPO" --base staging --head uat/1-20-squash \
  --title "docs: architect note for TC-1.20-01" --body "UAT TC-1.20-01 squash-merge step." | sed 's#.*/##')"
app_gh pr merge "$PR" --repo "$REPO" --squash --match-head-commit "$ARCH_SHA" --delete-branch
app_gh pr view "$PR" --repo "$REPO" --json state,mergeCommit > "$RUN_DIR/evidence/tc-12001-pr.json"
# Stand-in for the runner's bookkeeping: the request.done line the runner writes after this merge
# (`execute_request_usecase.py`, `merge_key`). This step does not observe the runner write it.
uv run --no-project --python 3.14 python - "$FACTORY_HOME/gate/state/.factory/requests.jsonl" "$PR" "$ARCH_SHA" <<'PY' | tee "$RUN_DIR/evidence/tc-12001-seeded-record.json"
import json, sys, uuid
from datetime import UTC, datetime
path, pr, sha = sys.argv[1], int(sys.argv[2]), sys.argv[3]
ref = str(uuid.uuid7())
line = {"id": str(uuid.uuid7()), "time": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "agent": "runner", "kind": "request.done", "request_id": f"runner:request-done:{ref}", "request_ref": ref,
        "action": "merge", "outcome": f"PR {pr} squash-merged to staging with uat approved by uat",
        "outside_key": f"merge:{pr}:{sha}"}
with open(path, "a", encoding="utf-8") as log:
    log.write(json.dumps(line, separators=(",", ":")) + "\n")
print(json.dumps(line))
PY
```
**When** the User runs `celestia start` again  
```bash
"$CELESTIA" start "$BLUEPRINT" > "$RUN_DIR/evidence/tc-12001-start-c.out" 2>&1; echo "exit=$?" >> "$RUN_DIR/evidence/tc-12001-start-c.out"
git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging > "$RUN_DIR/evidence/tc-12001-staging-c.txt"
for role in po architect; do git -C "$FACTORY_HOME/work/$role" rev-parse HEAD; done > "$RUN_DIR/evidence/tc-12001-heads-c.txt"
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-12001-health-c.json"
stop_factory c
```
**Then** the start exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-12001-start-c.out"` prints `exit=0`  
**And** the merge was a squash: the Architect's commit is not an ancestor of `origin/staging` — verify: `git -C "$FACTORY_HOME/work" merge-base --is-ancestor "$ARCH_SHA" origin/staging || echo squashed` prints `squashed`  
**And** both worktrees sit at `origin/staging` — verify: both lines of `tc-12001-heads-c.txt` equal `tc-12001-staging-c.txt`  
**And** `work/architect` holds the merged note — verify: `test -f "$FACTORY_HOME/work/architect/uat-12001-architect.md" && echo merged-note` prints `merged-note`  
**And** both problems are removed — verify: `grep -c worktree-stale "$RUN_DIR/evidence/tc-12001-health-c.json"` prints `0`  

**Cleanup**:
```bash
app_git push --quiet origin --delete uat/1-20-squash 2>/dev/null || true   # already gone after --delete-branch
app_git ls-remote origin refs/heads/main refs/heads/staging > "$RUN_DIR/evidence/tc-12001-remote-after.txt"
tail -200 "$FACTORY_HOME/logs/runner.err.log" > "$RUN_DIR/evidence/tc-12001-runner-err-tail.txt"
tmux -L celestia ls 2>&1    # prints no server running: the stop booted the runner job out
```
The case leaves its commits on `main` and `staging` (the runtime deploy, `uat-12001.md`, `uat-12001b.md`,
the squashed Architect note) and one merged PR. The next demo fixture resets them.

## Notes

- Part A needs one pushed commit on `main`, because `staging` only moves when `main` moves (AD-7).
- The parts run in order: Part B starts from Part A's worktrees, Part C from Part B's problems.
- The case writes only its own files (`uat-12001*.md`, `uat-dirty.txt`, `uat-12001-architect.md`).
- Part C seeds the `request.done` record by hand: a real runner merge needs a Review Lead verdict and a
  User decision. Unit tests cover the writer through `merge_key` (`shared/domain/rules/test_merge_record.py`).
