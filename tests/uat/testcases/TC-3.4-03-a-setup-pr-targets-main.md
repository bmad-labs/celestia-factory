# TC-3.4-03: A setup PR targets `main` and needs its Story id

Proves Story 3.4 acceptance criterion 4: a setup Story's PR targets `main`, never `staging`, so only the
User merges it (AD-23 Setup row); and the amended `agent.pr.open` refuses a setup PR that names no
`story_id`, because the runner writes that Story's `done` on the next `main` → `staging` sync.

**Status**: PASS 2026-11-02 (VM, run 2026-11-02-06)

**Host / environment**: TC-2.11-02's scratch home: the real runner from a scratch copy of `runtime/`
whose `AppTokenOnFirstUse` answers a stand-in token, a local bare `origin` with a work clone, a stand-in
`gh` first on `PATH` that records every call in `$UAT_GH_LOG`, and one registered shell per Agent
(`$RUN_DIR/env.sh`, `$RUN_DIR/write-session.py`). No GitHub, no keychain.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)  
- [ ] The work clone exists (verify: `test -d "$FACTORY_HOME/work/.git" && echo work-clone`)  
- [ ] The work clone has no `lab-1/story-3-4` worktree yet, because the When block creates it (verify: `git -C "$FACTORY_HOME/work" worktree list | grep -c 'story-3-4'` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  

---

### TC-3.4-03: The setup PR goes to `main`

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.pr.open.md` (conditional rules, Result); `ARCHITECTURE-SPINE.md` AD-23 Setup row; `01-project-structure/modules.md` `SyncStagingCommand` row

**Given** a Lab's Dev Agent in its own Story worktree, on branch `story/3-4-setup`  
**When** it opens a `setup` PR with its Story id  
```bash
. "$RUN_DIR/env.sh"
mkdir -p "$FACTORY_HOME/work/lab-1"
git -C "$FACTORY_HOME/work" worktree add -q -B story/3-4-setup \
  "$FACTORY_HOME/work/lab-1/story-3-4" origin/staging
python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab 1 Dev" >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-3403-setup-pr.json"
{"request_id": "lab-1-dev:pr:3-4", "kind": "setup", "branch": "story/3-4-setup", "title": "3-4: set the app start command", "summary": "The app starts with one command, so the App Validator can use it.", "body": "## Built\nCI, the PR template and the start command.", "story_id": "3-4", "explanation": {"headline": "The app starts with one command.", "before": ["Read the notes", "Run three commands"], "after": ["NEW: run one command"], "changes": [{"what": "One start command", "why": "The App Validator can start the app"}]}}
JSON
cat "$RUN_DIR/evidence/tc-3403-setup-pr.json"
grep '"story/3-4-setup"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3403-setup-calls.jsonl"
cat "$RUN_DIR/evidence/tc-3403-setup-calls.jsonl"
```  
**Then** the answer is `ok` with `base: main`  
**And** the `gh` call names `pr create --head story/3-4-setup --base main` — verify: the call log, which is JSONL argv, holds `"--base", "main"`  
**And** the body carries the Story id in its marker — verify: the body holds `key=pr:3-4:`  

### TC-3.4-03 (second part): a setup PR without a Story id is refused before any GitHub call

**Priority**: Critical

**Given** the same Dev Agent and branch  
**When** it opens a `setup` PR with no `story_id`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab 1 Dev" >/dev/null
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3403-creates-before.txt"
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-3403-no-story.json"
{"request_id": "lab-1-dev:pr:3-4-no-story", "kind": "setup", "branch": "story/3-4-setup", "title": "3-4: set the app start command", "summary": "The app starts with one command.", "body": "## Built\nCI.", "explanation": {"headline": "The app starts with one command.", "before": ["Read the notes", "Run three commands"], "after": ["NEW: run one command"], "changes": [{"what": "One start command", "why": "The App Validator can start the app"}]}}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3403-no-story.json"
cat "$RUN_DIR/evidence/tc-3403-no-story.json"
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3403-creates-after.txt"
```  
**Then** the answer is `invalid` with `CF101` and the message names `story_id`  
**And** the exit code is `2`  
**And** no `pr create` reached GitHub — verify: `diff "$RUN_DIR/evidence/tc-3403-creates-before.txt" "$RUN_DIR/evidence/tc-3403-creates-after.txt"` prints nothing  

**Cleanup**: remove the Dev Agent's worktree — verify: `git -C "$FACTORY_HOME/work" worktree remove --force "$FACTORY_HOME/work/lab-1/story-3-4"`.

## Observed

Not run yet.
