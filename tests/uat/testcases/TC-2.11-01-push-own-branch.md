# TC-2.11-01: `celestia push` pushes the caller's own branch from its own worktree

Proves Story 2.11 acceptance criterion 1: `celestia push` pushes `HEAD:refs/heads/<own branch>` from the
caller's worktree, and a branch that is not the caller's own is refused with `CF206`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-15`)

**Host / environment**: a scratch home `/tmp/cfuat-211/home` served by the real `runner_app.py` from a
scratch runtime copy, whose App token is a stand-in (`uat-token-N`). The work clone and its Role worktrees
come from a local bare `origin` (`/tmp/cfuat-211/origin.git`); no GitHub, no keychain.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `ls -l "$FACTORY_HOME/registry/runner.sock"` prints the socket)
- [ ] The `po` worktree is on `plan/uat` (verify: `git -C "$FACTORY_HOME/work/po" branch --show-current` prints `plan/uat`)

---

### TC-2.11-01: the own branch reaches origin at the worktree HEAD

**Priority**: Critical
**Design Ref**: `04-egress-api/git.md` "Push an Agent branch"; AD-8; AD-14; `agent.push.md`

**Given** the `po` Agent in its own worktree on `plan/uat`, and a shell registered as `po`  
**When** it runs `celestia push` with its own branch  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia push <<'JSON' > "$RUN_DIR/evidence/tc-21101-push.json"
{"request_id": "po:push:uat:1", "branch": "plan/uat"}
JSON
cat "$RUN_DIR/evidence/tc-21101-push.json"
git -C /tmp/cfuat-211/origin.git rev-parse refs/heads/plan/uat > "$RUN_DIR/evidence/tc-21101-origin-sha.txt"
git -C "$FACTORY_HOME/work/po" rev-parse HEAD > "$RUN_DIR/evidence/tc-21101-head-sha.txt"
```
**Then** the answer is `ok` with the branch and the commit  
**And** origin's `plan/uat` is exactly the worktree HEAD — verify: `diff "$RUN_DIR/evidence/tc-21101-origin-sha.txt" "$RUN_DIR/evidence/tc-21101-head-sha.txt"` prints nothing  

### TC-2.11-01 (second part): another Role's branch is refused

**Priority**: Critical

**Given** the same `po` Agent  
**When** it names `retro/uat`, a Delivery Manager branch  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia push <<'JSON' > "$RUN_DIR/evidence/tc-21101-other-branch.json"
{"request_id": "po:push:uat:2", "branch": "retro/uat"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21101-other-branch-exit.txt"
cat "$RUN_DIR/evidence/tc-21101-other-branch.json"
```
**Then** the answer is `refused` with `CF206`, the exit code is `3`, and origin has no `retro/uat` — verify: `git -C /tmp/cfuat-211/origin.git rev-parse --verify refs/heads/retro/uat` fails  

### TC-2.11-01 (third part): a branch of her own kind that is not in her worktree is refused

**Priority**: High

**Given** the same `po` Agent, whose worktree holds `plan/uat` and not `plan/other`  
**When** it names `plan/other`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia push <<'JSON' > "$RUN_DIR/evidence/tc-21101-missing-branch.json"
{"request_id": "po:push:uat:3", "branch": "plan/other"}
JSON
cat "$RUN_DIR/evidence/tc-21101-missing-branch.json"
```
**Then** the answer is `refused` with `CF206` and names `git switch -c plan/other`  
**And** origin still holds one `plan/*` branch only — verify: `git -C /tmp/cfuat-211/origin.git for-each-ref refs/heads` lists `staging` and `plan/uat`  

**Cleanup**:
```bash
rm -f /tmp/cfuat-211/home/work/po/plan-other.md
```

## Observed

1. `celestia push {"branch": "plan/uat"}` answered `{"status": "ok", "code": "CF000", "data": {"branch":
   "plan/uat", "sha": "7211f53d…"}}`; origin's `plan/uat` held the same commit as the worktree HEAD.
2. `retro/uat` answered `refused`, `CF206`, exit `3`, with the message `You push only your own branch from
   your own worktree; check the branch AD-8 gives you`; origin gained no such branch.
3. `plan/other`, a branch of the PO's own kind that the worktree does not hold, answered `CF206` and named
   `git switch -c plan/other`.
4. No `gh` call was made by any of the three: a push is a git call with the token per call.
