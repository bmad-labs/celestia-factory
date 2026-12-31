# TC-4.5-08: `celestia pr open` sends one Story PR named for the Story and linked to its issue

Proves Story 4.5 acceptance criterion 6 (`epics.md:1322-1323`): on an `in-review` result the Dev Agent opens
one Story PR to `staging` whose title starts with the Factory Story id and whose body links the Story's
GitHub issue, which the board cache is the only source of (D6, `github.md:55-58`).

**Status**: PASS 2026-12-31 (VM, run `tests/uat/run/2026-12-31-03/`). The push lands on
the stand-in origin, one `gh pr create` goes to `staging`, the title is `4-5: read the build result`, and
the body holds the plain summary before `## Built`, then `## Decided`, then `Closes #40`.

**Host / environment**: the VM `factory-lab`, the shared harness with its `gh` stand-in on `PATH` (every call
is logged to `$UAT_GH_LOG`), a scratch home served by the real `runner_app.py`, and a pane registered as
`lab-1-dev`. No real GitHub, keychain or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.5-08: one `gh pr create`, a prefixed title and the issue link

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-23 (the Story row, the PR base);
`03-ingress-api/rpc/agent.pr.open.md`; `04-egress-api/github.md:29,55-58`;
`modules/github_writes/usecases/open_pr_usecase.py`; `shared/domain/rules/board.py` `story_issue`;
`epics.md` Story 4.5

**Given** a fresh harness home, a Story `4-5` worktree committed on `story/4-5-build`, a board cache that  
names issue `40` for the Story, and a pane registered as `lab-1-dev`
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4508-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4508-harness.txt"
. "$HARNESS/env.sh"
WORKTREE="$FACTORY_HOME/work/lab-1/story-4-5"
git clone --quiet "$UAT_ORIGIN" "$WORKTREE"
git -C "$WORKTREE" switch --quiet -c story/4-5-build
mkdir -p "$WORKTREE/.ai-aftifacts/implementation-artifacts"
printf -- '---\ntitle: Read the build result\nstatus: in-review\n---\n\n# Built\n' \
  > "$WORKTREE/.ai-aftifacts/implementation-artifacts/spec-4-5-build.md"
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$WORKTREE" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "build"
python3 - "$FACTORY_HOME/gate/state/.factory/board.json" <<'PY'
import json, sys
json.dump({"owner": "octocat", "project_number": 3,
           "items": [{"story_id": "4-5", "issue": 40, "item_id": "PVTI_uat"}]},
          open(sys.argv[1], "w"))
print("board cached")
PY
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4508)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4508-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-dev dev "Ganyu" \
  > "$RUN_DIR/evidence/tc-4508-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4508-session.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4508-harness.txt"` prints `3`)  
**And** the worktree holds the Story branch (verify: `git -C "$FACTORY_HOME/work/lab-1/story-4-5" rev-parse --abbrev-ref HEAD` prints `story/4-5-build`)  
**And** the branch is not on the stand-in origin yet, because the push is the Dev Agent's (verify: `git --git-dir "$UAT_ORIGIN" rev-parse --verify refs/heads/story/4-5-build > /dev/null; echo $?` prints `128`, this git's code for a ref that does not exist)  
**And** no PR exists yet (verify: `test -f "$UAT_GH_LOG"; echo $?` prints `1` or `grep -c '"pr", "create"' "$UAT_GH_LOG"` prints `0`)  

**When** the pane pushes and opens the Story PR  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4508-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
echo '{"request_id": "lab-1-dev:push:4-5", "branch": "story/4-5-build"}' \
  > "$RUN_DIR/tc-4508-push.json"
python3 - "$RUN_DIR/tc-4508.json" <<'PY'
import json, sys
json.dump(
    {
        "request_id": "lab-1-dev:pr:4-5",
        "kind": "story",
        "branch": "story/4-5-build",
        "title": "read the build result",
        "summary": "The runner now reads the build from the worktree and never from the model's words.",
        "body": "## Built\nOne result read behind hook.stop and the loop.\n\n## Decided\n"
        "A blocked result is the send-back.",
        "story_id": "4-5",
        "explanation": {
            "headline": "The Factory trusts the files of a build, not the report about them.",
            "before": ["The build ends", "The runner reads the report"],
            "after": ["The build ends", "NEW: the runner reads the files"],
            "changes": [{"what": "The runner reads the files", "why": "A report can be wrong"}],
        },
    },
    open(sys.argv[1], "w"),
)
print("request written")
PY
cat > "$RUN_DIR/tc-4508.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$CLI" push < "$RUN_DIR/tc-4508-push.json" > "$RUN_DIR/evidence/tc-4508-push.json" 2> "$RUN_DIR/evidence/tc-4508-push.err"
echo "push_exit=\$?" > "$RUN_DIR/evidence/tc-4508-push.exit"
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=dev FACTORY_AGENT_ID=lab-1-dev "$CLI" pr open < "$RUN_DIR/tc-4508.json" > "$RUN_DIR/evidence/tc-4508-pr.json" 2> "$RUN_DIR/evidence/tc-4508-pr.err"
echo "pr_exit=\$?" > "$RUN_DIR/evidence/tc-4508-pr.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4508.sh" Enter
for _ in $(seq 1 40); do
  test -f "$RUN_DIR/evidence/tc-4508-pr.exit" && break
  sleep 1
done
cp "$UAT_GH_LOG" "$RUN_DIR/evidence/tc-4508-gh-calls.jsonl" 2>/dev/null || true
cat "$RUN_DIR/evidence/tc-4508-push.exit" "$RUN_DIR/evidence/tc-4508-push.json" \
    "$RUN_DIR/evidence/tc-4508-pr.exit" "$RUN_DIR/evidence/tc-4508-pr.json" \
    "$RUN_DIR/evidence/tc-4508-gh-calls.jsonl"
```
**Then** the push answered and the branch is on the stand-in origin (verify: `cat "$RUN_DIR/evidence/tc-4508-push.exit"` prints `push_exit=0` and `git --git-dir "$UAT_ORIGIN" rev-parse --verify refs/heads/story/4-5-build > /dev/null; echo $?` prints `0`)  
**And** the CLI answered one PR on `staging` (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], sorted(d["data"]))' "$RUN_DIR/evidence/tc-4508-pr.json"` prints `ok ['base', 'pr', 'url']` and the `base` value is `staging`)  
**And** the stand-in saw exactly one `pr create` (verify: `grep -c '"pr", "create"' "$RUN_DIR/evidence/tc-4508-gh-calls.jsonl"` prints `1`)  
**And** its title starts with the Story id (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; c=[r for r in rows if r["argv"][:2]==["pr","create"]][-1]; print(c["argv"][c["argv"].index("--title")+1])' "$RUN_DIR/evidence/tc-4508-gh-calls.jsonl"` prints `4-5: read the build result`)  
**And** its body closes the Story's issue (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; c=[r for r in rows if r["argv"][:2]==["pr","create"]][-1]; print("Closes #40" in c["stdin"])' "$RUN_DIR/evidence/tc-4508-gh-calls.jsonl"` prints `True`)  
**And** the body says what was built and what was decided, plain summary first (verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; c=[r for r in rows if r["argv"][:2]==["pr","create"]][-1]; body=c["stdin"]; print("The runner now reads the build" in body, body.index("The runner now reads") < body.index("## Built") < body.index("## Decided"))' "$RUN_DIR/evidence/tc-4508-gh-calls.jsonl"` prints `True True`)  

**Cleanup**:
```bash
tmux -L celestia kill-window -t uat-4508 2>/dev/null || true
rm -f "$RUN_DIR/tc-4508.sh" "$RUN_DIR/tc-4508.json"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
