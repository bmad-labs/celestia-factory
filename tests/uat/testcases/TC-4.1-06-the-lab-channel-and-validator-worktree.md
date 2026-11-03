# TC-4.1-06: The Lab `general` Channel holds the three members, and the Validator folder is a worktree

Proves Story 4.1 acceptance criterion 1, the two structural writes (`epics.md:1236`): the Lab `general`
Channel is the private `lab-1-general`, owned by the Delivery Manager, and its header names the Dev
Agent, the App Validator and the DM (D24); and `work/lab-1/validator/` is a real git worktree of the
product repo, detached at `origin/staging`, not a plain folder.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`, with a local bare `origin` holding `staging` and `main`. The pinned `claude` is replaced
by a stand-in that answers `--version` and `agents --json` from the harness's own script and then sleeps,
so the launch accepts; no real Claude Code turn is spent. No real GitHub, keychain, product repo or User
tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The harness home `/tmp/cfuat-37` does not exist yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-4.1-06: one private Channel with three members, one detached worktree

**Priority**: High
**Design Ref**: `designs/README.md` D24 (Lab Channel, Lab folder), `:102` (Channel catalog row);
`shared/domain/rules/channel.py` `common_lab`; `modules/talk/usecases/ensure_lab_channel_usecase.py`;
`ARCHITECTURE-SPINE.md` AD-7 (worktree per Lab), AD-20; `02-factory-records/channel.created.md`;
`epics.md` Story 4.1

**Given** a fresh harness home whose runner answers, and one Lab opened by a real `lab-create`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4106-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4106-harness.txt"
python3 - "$HARNESS" <<'PY'
import pathlib, sys
harness = pathlib.Path(sys.argv[1])
path = pathlib.Path("/tmp/cfuat-37/tools/claude/2.1.308/claude")
path.write_text(f'''#!/bin/sh
case "$1" in
  --version) echo "2.1.308 (Claude Code)"; exit 0 ;;
  agents) exec python3 "{harness}/claude-stand-in.py" "$@" ;;
esac
exec sleep 3600
''')
path.chmod(0o755)
print("stand-in written:", path)
PY
. "$HARNESS/env.sh"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<'JSON' > "$RUN_DIR/evidence/tc-4106-create.json" 2>&1
{"request_id": "delivery-manager:request:lab-create:epic-1", "action": "lab-create", "lab_id": "lab-1", "work_unit": "epic-1", "names": {"lab": "Liyue", "dev": "Keqing", "validator": "Ganyu"}}
JSON
cat "$RUN_DIR/evidence/tc-4106-create.json"
cp "$FACTORY_HOME/gate/state/.factory/labs/lab-1/channels/general.jsonl" \
  "$RUN_DIR/evidence/tc-4106-channel.jsonl" 2>&1
cat "$RUN_DIR/evidence/tc-4106-channel.jsonl"
test -e "$FACTORY_HOME/gate/state/.factory/channels/lab-1-general.jsonl"
echo "shared-folder-exit=$?" > "$RUN_DIR/evidence/tc-4106-shared-folder.txt"
cat "$RUN_DIR/evidence/tc-4106-shared-folder.txt"
git -C "$FACTORY_HOME/work" worktree list --porcelain > "$RUN_DIR/evidence/tc-4106-worktrees.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4106-worktrees.txt"
test -f "$FACTORY_HOME/work/lab-1/validator/.git"
echo "dot-git-file-exit=$?" > "$RUN_DIR/evidence/tc-4106-dot-git.txt"
cat "$RUN_DIR/evidence/tc-4106-dot-git.txt"
git -C "$FACTORY_HOME/work/lab-1/validator" rev-parse --abbrev-ref HEAD \
  > "$RUN_DIR/evidence/tc-4106-branch.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4106-branch.txt"
git -C "$FACTORY_HOME/work/lab-1/validator" rev-parse HEAD \
  > "$RUN_DIR/evidence/tc-4106-worktree-head.txt" 2>&1
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-4106-staging-head.txt"
# The work clone's own idea of `origin/staging`: a worktree at a different commit than `origin` holds
# means the clone never fetched, which is the mechanism the failing assertion below must name.
git -C "$FACTORY_HOME/work" rev-parse refs/remotes/origin/staging \
  > "$RUN_DIR/evidence/tc-4106-work-clone-origin-staging.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4106-worktree-head.txt" "$RUN_DIR/evidence/tc-4106-staging-head.txt" \
  "$RUN_DIR/evidence/tc-4106-work-clone-origin-staging.txt"
```  
**Then** the Lab opened — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["data"]; print(d["state"])' "$RUN_DIR/evidence/tc-4106-create.json"` prints `accepted`  
**And** the Channel is the private `lab-1-general`, owned by the Delivery Manager — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["kind"], r["channel"], r["owner"], r["visibility"])' "$RUN_DIR/evidence/tc-4106-channel.jsonl"` prints `channel.created lab-1-general delivery-manager private`  
**And** its members are the Dev Agent, the App Validator and the DM, once each — verify: `python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); print(r["members"])' "$RUN_DIR/evidence/tc-4106-channel.jsonl"` prints `['lab-1-dev', 'lab-1-validator', 'delivery-manager']`  
**And** the Channel file lives in the Lab's own folder, not the shared `channels/` one — verify: `cat "$RUN_DIR/evidence/tc-4106-shared-folder.txt"` prints `shared-folder-exit=1`  
**And** `work/lab-1/validator/` is a git worktree of the Agents' `work` clone — verify: `grep -c '/tmp/cfuat-37/home/work/lab-1/validator' "$RUN_DIR/evidence/tc-4106-worktrees.txt"` prints `1`  
**And** it is a worktree, not a plain folder — verify: `cat "$RUN_DIR/evidence/tc-4106-dot-git.txt"` prints `dot-git-file-exit=0`  
**And** its HEAD is detached — verify: `cat "$RUN_DIR/evidence/tc-4106-branch.txt"` prints `HEAD`  
**And** it holds the commit `origin/staging` pointed at when the Lab opened — verify: `diff "$RUN_DIR/evidence/tc-4106-worktree-head.txt" "$RUN_DIR/evidence/tc-4106-staging-head.txt"; echo $?` prints `0`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```

## Observed

Run `2026-11-03-07` (VM): the Channel was the private `lab-1-general` with its three members in
the Lab folder (`evidence/tc-4106-channel.jsonl`), and `work/lab-1/validator` was a detached git worktree
(`tc-4106-worktrees.txt`, `tc-4106-dot-git.txt`, `tc-4106-branch.txt`). Two assertions failed. One was case
text: the answer was read at `data.state`. The other is a **product finding**: the worktree sits at
`826f7c5`, the `work` clone's stale `origin/staging`, while `origin` staging was `f385493`
(`tc-4106-worktree-head.txt`, `tc-4106-staging-head.txt`, `tc-4106-state-log.txt`); `lab-create` detached
from the clone without fetching first. The assertion stays as AD-7 states it, and the case now records the
work clone's own `origin/staging` (`tc-4106-work-clone-origin-staging.txt`) so the next run names the
mechanism. This case is corrected but cannot pass until the product fetches before it adds the worktree.
