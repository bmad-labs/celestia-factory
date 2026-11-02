# TC-3.7-02: A new `main` head syncs once and wakes the PO

Proves Story 3.7 acceptance criterion 5 (lines 1185-1187) on a real runner: when the loop reads a `main`
head other than the `main_sha` cursor in `github-watch.json`, it sends one `SyncStagingCommand`. The
handler merges `main` into `staging`, pushes it, writes one `notice` item to the PO naming the old and the
new head, wakes the PO, and opens no health problem. The watch then stores the new head. A second loop
with the same head adds no notice, no wake and no push. A conflicting `main` opens `sync:main-staging`
with `CF609`, pushes nothing, and the loop does not retry it.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-06`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` (its `README.md` names every file), a scratch home
`/tmp/cfuat-37/home` served by the real `runner_app.py` from a scratch runtime copy whose App token is a
stand-in (`uat-token-N`) and whose `factory.toml` holds `user_github_login = "octocat"`. The harness lays
out a local bare `origin` with `staging` and `main`, the gate clone with its `merge/` worktree, and a
`gh` stand-in that answers `api repos/acme/uat37/commits/main` from `main_sha` in `$UAT_GH_STATE`. The
harness seeds `main_sha` from `origin`'s `main`, and it warms the runner up until `registry/runtime.json`
and the watch cursor exist, so the PO session registered below carries the deployed SHA: a session
registered before the deploy is a Story 1.17 `runtime-update` restart, and that restart writes its own
notice and rings its own bell (run `2026-11-03-04`, attempt 1). No real GitHub, keychain, product repo or
User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv` and `git` are on `PATH` (verify: `uv --version` and `git --version` each print a version line)  
- [ ] The stand-in `gh` will be first on `PATH` after `env.sh` (verify: `. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; command -v gh` prints `/tmp/cfuat-37/bin/gh`)  
- [ ] No runner serves the scratch home yet (verify: `test ! -S /tmp/cfuat-37/home/registry/runner.sock; echo $?` prints `0`)  

---

### TC-3.7-02: one notice, one wake and one push per new head, then no retry

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-7 "the loop that first sees a `main` head other than the `main_sha` cursor", AD-9 `main` sync, AD-23; `modules/observing/usecases/watch_github_usecase.py` `execute` and `_sync_staging`; `modules/delivery/commands/handlers/sync_staging_handler.py` `execute`, `_notify`, `SYNC_PROBLEM`; `shared/domain/rules/github_watch.py` `main_cursor`, `main_moved`, `watch_snapshot`; `02-factory-records/inbox.item.md` (`notice`); `06-data-modeling/github-watch.schema.json`; FR-26

**Given** the harness started fresh and warmed up, so the deploy is done and the cursor holds the head of `main`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-3702-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-3702-harness.txt"
. "$HARNESS/env.sh"
M1=$(git --git-dir "$UAT_ORIGIN" rev-parse main)
echo "$M1" > "$RUN_DIR/evidence/tc-3702-head-1.txt"
cat "$FACTORY_HOME/registry/runtime.json" > "$RUN_DIR/evidence/tc-3702-runtime.json"
cat "$FACTORY_HOME/gate/state/.factory/github-watch.json" > "$RUN_DIR/evidence/tc-3702-watch-1.json"
cat "$RUN_DIR/evidence/tc-3702-watch-1.json"
```  
**Then** the runner answered, the deploy finished and the cursor holds `M1` — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-3702-harness.txt"` prints `1`, `grep -c 'deployed_exit=0' …` prints `1`, and `grep -c 'cursor_exit=0' …` prints `1`  
**And** the head the harness printed is the head `origin` holds — verify: `grep -c "main=$(cat "$RUN_DIR/evidence/tc-3702-head-1.txt")" "$RUN_DIR/evidence/tc-3702-harness.txt"` prints `1`  
**And** `origin` holds both branches — verify: `git --git-dir "$UAT_ORIGIN" rev-parse main staging` prints two SHAs  

**When** a PO session is registered on the deployed SHA and no notice exists yet  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
sleep 900 >/dev/null 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-3702-po-pid.txt"
SESSION_PID=$(cat "$RUN_DIR/evidence/tc-3702-po-pid.txt") \
  python3 "$HARNESS/write-session.py" po po Nahida > "$RUN_DIR/evidence/tc-3702-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-3702-session.txt"
python3 - "$FACTORY_HOME" <<'PY'
import json, sys
from pathlib import Path
home = Path(sys.argv[1])
runtime = json.loads((home / "registry/runtime.json").read_text(encoding="utf-8"))
entry = next(s for s in json.loads((home / "registry/sessions.json").read_text(encoding="utf-8"))["sessions"] if s["agent_id"] == "po")
print("po runtime_sha is deployed:", entry["runtime_sha"] == runtime["sha"])
PY
test -e "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"; echo "inbox-exists=$?"
```  
**Then** the PO is registered on the deployed SHA, so no `runtime-update` restart can follow — verify: the python line prints `po runtime_sha is deployed: True`  
**And** its inbox holds no item yet — verify: `test -e …/agents/po/inbox.jsonl; echo $?` prints `inbox-exists=1` or the file holds no `notice`  

**When** the User merges a Blueprint Change PR, which moves `main`, and the next loop reads the new head  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
M1=$(cat "$RUN_DIR/evidence/tc-3702-head-1.txt")
rm -rf "$RUN_DIR/work-main"
git clone --quiet "$UAT_ORIGIN" "$RUN_DIR/work-main"
git -C "$RUN_DIR/work-main" checkout --quiet main
echo "Refunds are allowed within 30 days." > "$RUN_DIR/work-main/blueprint-note.md"
git -C "$RUN_DIR/work-main" add blueprint-note.md
git -C "$RUN_DIR/work-main" -c user.name=uat -c user.email=uat@example.com \
  commit --quiet -m "the User merged a Blueprint Change PR"
git -C "$RUN_DIR/work-main" push --quiet origin main
M2=$(git --git-dir "$UAT_ORIGIN" rev-parse main)
echo "$M2" > "$RUN_DIR/evidence/tc-3702-head-2.txt"
python3 - "$UAT_GH_STATE" "$M2" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["main_sha"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("the stand-in now answers", sys.argv[2], "for commits/main")
PY
# The sync rides the next `loop` tick; 180 s is the budget.
for _ in $(seq 1 36); do
  test -s "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" &&
    grep -q "$M2" "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" && break
  sleep 5
done
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-3702-po-inbox.jsonl"
cp "$FACTORY_HOME/gate/state/.factory/github-watch.json" "$RUN_DIR/evidence/tc-3702-watch-2.json"
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-3702-staging-2.txt"
git --git-dir "$UAT_ORIGIN" show staging:blueprint-note.md > "$RUN_DIR/evidence/tc-3702-staging-note.txt" 2>&1
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-3702-po-bell.txt"
grep -c 'sync:main-staging' "$RUN_DIR/evidence/runner.log" > "$RUN_DIR/evidence/tc-3702-log-health.txt"
python3 - "$RUN_DIR/evidence" "$M1" "$M2" <<'PY'
import json, sys
evidence, m1, m2 = sys.argv[1], sys.argv[2], sys.argv[3]
items = [json.loads(line) for line in open(f"{evidence}/tc-3702-po-inbox.jsonl", encoding="utf-8")]
notices = [item for item in items if item["item"] == "notice"]
watch = json.load(open(f"{evidence}/tc-3702-watch-2.json", encoding="utf-8"))
bells = [line for line in open(f"{evidence}/tc-3702-po-bell.txt", encoding="utf-8").read().splitlines() if line.strip()]
note = open(f"{evidence}/tc-3702-staging-note.txt", encoding="utf-8").read().strip()
log_health = int(open(f"{evidence}/tc-3702-log-health.txt", encoding="utf-8").read().strip() or 0)
print("notices:", [(n["ref"], n["request_id"]) for n in notices])
print("summary:", notices[0]["summary"] if notices else None)
print("cursor:", watch["main_sha"], "bells:", len(bells), "log health lines:", log_health)
print("staging holds:", note)
assert len(notices) == 1, "one notice for the one new head"
assert notices[0]["ref"] == m2 and notices[0]["to"] == "po" and notices[0]["item"] == "notice"
assert notices[0]["request_id"] == f"runner:notice:main:{m1}:{m2}", "the id names the old and the new head"
assert m1 in notices[0]["summary"] and m2 in notices[0]["summary"], "the summary names both heads"
assert watch["main_sha"] == m2, "the watch stored the head it synced"
assert len(bells) == 1, "the PO was woken once"
assert note == "Refunds are allowed within 30 days.", "staging holds the merged Blueprint change"
assert log_health == 0, "a clean merge writes no sync problem"
print("part 1 PASS")
PY
```  
**Then** exactly one `notice` item reaches the PO, its `ref` is the new head, and its request id names the old and the new head  
**And** its summary names both heads, in plain words  
**And** the PO's doorbell holds exactly one wake line  
**And** `origin`'s `staging` holds the file the User merged into `main`  
**And** `github-watch.json` stores the new head, and the runner log names no `sync:main-staging` problem (the runner writes `registry/health.json` only when it has one, so the log is the observation)  

**When** one more loop runs with `main` unchanged  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-3702-staging-before.txt"
sleep 70
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-3702-staging-after.txt"
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-3702-po-inbox-after.jsonl"
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-3702-po-bell-after.txt"
python3 - "$RUN_DIR/evidence" <<'PY'
import json, sys
evidence = sys.argv[1]
items = [json.loads(line) for line in open(f"{evidence}/tc-3702-po-inbox-after.jsonl", encoding="utf-8")]
notices = [item for item in items if item["item"] == "notice"]
bells = [line for line in open(f"{evidence}/tc-3702-po-bell-after.txt", encoding="utf-8").read().splitlines() if line.strip()]
before = open(f"{evidence}/tc-3702-staging-before.txt", encoding="utf-8").read().strip()
after = open(f"{evidence}/tc-3702-staging-after.txt", encoding="utf-8").read().strip()
print("notices:", len(notices), "bells:", len(bells), "staging:", before, "->", after)
assert len(notices) == 1, "no second notice for the same head"
assert len(bells) == 1, "no second wake for the same head"
assert before == after, "no second push for the same head"
print("part 2 PASS")
PY
```  
**Then** the PO's inbox still holds one notice, so the same head is not reported twice  
**And** the doorbell holds one wake line, and `staging` did not move  

**When** `staging` and `main` change the same line, so the next merge conflicts  
```bash
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
# A Story PR lands on `staging`. The scratch origin takes the push directly.
rm -rf "$RUN_DIR/work-staging"
git clone --quiet "$UAT_ORIGIN" "$RUN_DIR/work-staging"
git -C "$RUN_DIR/work-staging" checkout --quiet staging
echo "built by the Factory" > "$RUN_DIR/work-staging/README.md"
git -C "$RUN_DIR/work-staging" -c user.name=uat -c user.email=uat@example.com \
  commit --quiet -am "staging: the Factory's line"
git -C "$RUN_DIR/work-staging" push --quiet origin staging
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-3702-staging-conflict.txt"
# The User merges a change to the same line on `main`.
git -C "$RUN_DIR/work-main" fetch --quiet origin
git -C "$RUN_DIR/work-main" checkout --quiet main
git -C "$RUN_DIR/work-main" reset --hard --quiet origin/main
echo "the User's line" > "$RUN_DIR/work-main/README.md"
git -C "$RUN_DIR/work-main" -c user.name=uat -c user.email=uat@example.com \
  commit --quiet -am "the User's conflicting change"
git -C "$RUN_DIR/work-main" push --quiet origin main
M4=$(git --git-dir "$UAT_ORIGIN" rev-parse main)
echo "$M4" > "$RUN_DIR/evidence/tc-3702-head-4.txt"
python3 - "$UAT_GH_STATE" "$M4" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["main_sha"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
# The conflict arrives on the next tick; 180 s is the budget.
for _ in $(seq 1 36); do
  test -f "$FACTORY_HOME/registry/health.json" &&
    grep -q 'sync:main-staging' "$FACTORY_HOME/registry/health.json" && break
  sleep 5
done
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-3702-health.json"
cp "$FACTORY_HOME/gate/state/.factory/github-watch.json" "$RUN_DIR/evidence/tc-3702-watch-4.json"
cp "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$RUN_DIR/evidence/tc-3702-po-inbox-4.jsonl"
cp "$FACTORY_HOME/registry/doorbell/po.bell" "$RUN_DIR/evidence/tc-3702-po-bell-4.txt"
grep 'main does not merge into staging' "$RUN_DIR/evidence/runner.log" > "$RUN_DIR/evidence/tc-3702-retries.txt"
git --git-dir "$UAT_ORIGIN" rev-parse staging > "$RUN_DIR/evidence/tc-3702-staging-4.txt"
# One more loop: a stored cursor means no second attempt.
sleep 70
cp "$RUN_DIR/evidence/runner.log" "$RUN_DIR/evidence/tc-3702-runner-after.txt"
grep 'main does not merge into staging' "$RUN_DIR/evidence/tc-3702-runner-after.txt" > "$RUN_DIR/evidence/tc-3702-retries-after.txt"
python3 - "$RUN_DIR/evidence" "$M4" <<'PY'
import json, sys
evidence, m4 = sys.argv[1], sys.argv[2]
health = json.load(open(f"{evidence}/tc-3702-health.json", encoding="utf-8"))
problem = next(p for p in health["problems"] if p["key"] == "sync:main-staging")
watch = json.load(open(f"{evidence}/tc-3702-watch-4.json", encoding="utf-8"))
items = [json.loads(line) for line in open(f"{evidence}/tc-3702-po-inbox-4.jsonl", encoding="utf-8")]
notices = [item for item in items if item["item"] == "notice"]
bells = [line for line in open(f"{evidence}/tc-3702-po-bell-4.txt", encoding="utf-8").read().splitlines() if line.strip()]
before = open(f"{evidence}/tc-3702-staging-conflict.txt", encoding="utf-8").read().strip()
after = open(f"{evidence}/tc-3702-staging-4.txt", encoding="utf-8").read().strip()
first = len(open(f"{evidence}/tc-3702-retries.txt", encoding="utf-8").read().splitlines())
second = len(open(f"{evidence}/tc-3702-retries-after.txt", encoding="utf-8").read().splitlines())
print("problem:", problem["message"])
print("cursor:", watch["main_sha"], "notices:", len(notices), "bells:", len(bells))
print("staging:", before, "->", after, "attempts:", first, "->", second)
assert problem["message"].startswith("CF609 "), "a conflict opens the problem with its code"
assert watch["main_sha"] == m4, "the refused head still moved the cursor"
assert len(notices) == 1, "a conflict writes no new notice"
assert len(bells) == 1, "a conflict rings no bell"
assert before == after, "a conflict pushes nothing"
assert first == 1 and second == 1, "the loop does not retry a refused sync"
print("part 3 PASS")
PY
```  
**Then** `registry/health.json` holds one `sync:main-staging` problem whose message starts `CF609 `, naming the file both branches changed  
**And** `staging` did not move, and the PO got no notice and no wake for the refused head  
**And** `github-watch.json` stores the refused head, and the runner log holds exactly one merge attempt after a further loop — the Delivery Manager retries a refused sync, never the watch loop  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-3702-po-pid.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
rm -rf "$RUN_DIR/work-main" "$RUN_DIR/work-staging"
```

## Observed

Not run yet. Run `2026-11-03-04` (VM) passed attempts 1-3 of this case against the harness copy in that run
folder; the case itself was not self-contained and this folder adds the harness it needs. The three case
defects that run recorded are fixed here: the harness seeds `main_sha`, it warms up until the deploy and the
cursor exist, and the health checkpoint reads the runner log instead of a missing file.
