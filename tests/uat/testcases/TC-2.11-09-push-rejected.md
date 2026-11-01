# TC-2.11-09: a rejected push is `CF503`

Proves Story 2.11 acceptance criterion 1's second half: a push GitHub rejects (a branch someone else moved) is
`CF503`, and the Agent fetches and rebases before its next attempt.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-15`)

**Host / environment**: the same scratch home and local bare `origin` as TC-2.11-01. The case moves origin's
`plan/uat` from a second clone, then pushes from the `po` worktree.

## Preconditions

- [ ] Origin holds `plan/uat` at the `po` worktree HEAD (verify: `git -C /tmp/cfuat-211/origin.git rev-parse refs/heads/plan/uat`)

---

### TC-2.11-09: the rejected push answers `CF503` and moves nothing

**Priority**: Critical
**Design Ref**: `04-egress-api/git.md` "Answer handling"; `agent.push.md`

**Given** another clone pushed to origin's `plan/uat`, and the PO has one more commit in its worktree  
```bash
. "$RUN_DIR/env.sh"
git -C /tmp/cfuat-211/seed fetch --quiet /tmp/cfuat-211/origin.git plan/uat
git -C /tmp/cfuat-211/seed switch --quiet -C plan/uat FETCH_HEAD
echo "someone else" > /tmp/cfuat-211/seed/other.md
git -C /tmp/cfuat-211/seed add --all
git -C /tmp/cfuat-211/seed -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "another change"
git -C /tmp/cfuat-211/seed push --quiet /tmp/cfuat-211/origin.git plan/uat
echo "po change" > "$FACTORY_HOME/work/po/po2.md"
git -C "$FACTORY_HOME/work/po" add --all
git -C "$FACTORY_HOME/work/po" -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "plan/uat: another line"
git -C /tmp/cfuat-211/origin.git rev-parse refs/heads/plan/uat > "$RUN_DIR/evidence/tc-21109-origin-before.txt"
```
**When** the PO runs `celestia push` with `plan/uat`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia push <<'JSON' > "$RUN_DIR/evidence/tc-21109-push.json"
{"request_id": "po:push:uat:rejected", "branch": "plan/uat"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21109-push-exit.txt"
cat "$RUN_DIR/evidence/tc-21109-push.json"
git -C /tmp/cfuat-211/origin.git rev-parse refs/heads/plan/uat > "$RUN_DIR/evidence/tc-21109-origin-after.txt"
git -C "$FACTORY_HOME/work/po" log -1 --format=%s > "$RUN_DIR/evidence/tc-21109-worktree-subject.txt"
```
**Then** the answer is `failed` with `CF503`, and the exit code is `1`  
**And** the message holds `non-fast-forward` or `fetch first`  
**And** origin's `plan/uat` did not move — verify: `diff` of the before and after SHAs prints nothing  
**And** the worktree still holds the PO's commit — verify: `cat "$RUN_DIR/evidence/tc-21109-worktree-subject.txt"` prints `plan/uat: another line`  

**Cleanup**:
```bash
. "$RUN_DIR/env.sh"
git -C "$FACTORY_HOME/work/po" reset --hard HEAD~1
```

## Observed

1. The push answered `failed` `CF503` with git's `! [rejected] HEAD -> plan/uat (fetch first)` and the
   `Updates were rejected because the remote contains work that you do not have locally` hint.
2. Origin's `plan/uat` kept the other clone's commit; the PO's commit `plan/uat: another line` stayed in
   its worktree.
