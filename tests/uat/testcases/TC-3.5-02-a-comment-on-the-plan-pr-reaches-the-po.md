# TC-3.5-02: The User's comment on a waiting Plan PR reaches the PO

Proves Story 3.5 acceptance criterion 2: the runner's GitHub watch finds the open `plan/*` PRs, turns
each new comment by `user_github_login` into one `inbox.item` of `user-reply` for the PO, moves the
`plan_prs` cursor, and writes nothing the second time; the PO records the answer with
`celestia decision record` and the record carries the PR, the SHA and the work unit.

**Status**: PASS (run `2026-11-02-09`)

**Host / environment**: the TC-3.5-01 harness. The stand-in `gh` also answers
`pr list --state open --json number,headRefName,headRefOid`, `pr view <n> --json comments`, and
`issue comment <n> --body-file -`, and holds the comments a case seeds.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)  
- [ ] A Plan PR 51 on `plan/epic-3` sits in the stand-in's open list, its head being the pushed branch SHA  
- [ ] The state worktree exists (verify: `test -d "$FACTORY_HOME/gate/state/.factory"` exits 0)  
- [ ] `$RUN_DIR/write-session.py` registers a throwaway session for this case's shell pid  

---

### TC-3.5-02: one `user-reply` item for the PO, and the plan cursor moves

**Priority**: Critical
**Design Ref**: `01-project-structure/modules.md` `WatchGitHubUseCase`; `06-data-modeling/github-watch.schema.json`;
`designs/README.md` D21; `04-egress-api/github.md` "Watch open Plan PRs"; FR-18; `epics.md` Story 3.5

**Given** an open Plan PR 51 and one comment by `octocat` on it  
**When** the runner's `loop` timer polls the Plan PRs  
```bash
. "$RUN_DIR/env.sh"
HEAD=$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)
python3 - "$UAT_GH_STATE" "$HEAD" <<'PY'
import json, sys
from datetime import UTC, datetime
state = json.load(open(sys.argv[1], encoding="utf-8"))
now = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
state["pulls"] = [{"number": 51, "headRefName": "plan/epic-3", "headRefOid": sys.argv[2]}]
state.setdefault("comments", {})["51"] = [
    {"id": 2001, "url": "https://github.com/acme/uat35/pull/51#issuecomment-2001",
     "body": "yes", "author": {"login": "octocat"}, "createdAt": now},
    {"id": 2002, "url": "https://github.com/acme/uat35/pull/51#issuecomment-2002",
     "body": "the Factory's own copy", "author": {"login": "celestia-factory[bot]"}, "createdAt": now},
]
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("seeded PR 51 with a User comment and a bot comment")
PY
sleep 65
cat "$FACTORY_HOME/gate/state/.factory/github-watch.json" > "$RUN_DIR/evidence/tc-3502-watch.json"
grep -h '"ref":"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-3502-items.jsonl"
cat "$RUN_DIR/evidence/tc-3502-items.jsonl"
python3 - "$RUN_DIR/evidence/tc-3502-items.jsonl" "$RUN_DIR/evidence/tc-3502-watch.json" <<'PY'
import json, sys
items = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
watch = json.load(open(sys.argv[2], encoding="utf-8"))
mine = [item for item in items if "pull/51" in item["ref"]]
print("plan-items:", len(mine), [(item["item"], item["to"], item["ref"]) for item in mine])
print("plan-prs:", watch.get("plan_prs"))
print("fields:", sorted(watch))
PY
```  
**Then** exactly one item names the User's comment, and none names the bot's  
**And** the item is `user-reply` for `po` and points at the comment URL  
**And** `github-watch.json` holds `issues_since`, `escalations`, `silver_prs`, `plan_prs` and `updated_at`  
**And** its one `plan_prs` entry names PR 51 and the User's comment time as `seen_until`  

### TC-3.5-02 (second part): a second loop writes nothing, a closed PR leaves the cursor

**Priority**: High

**Given** the item and the moved cursor  
**When** the loop runs again, and then once more after PR 51 leaves the open list  
```bash
. "$RUN_DIR/env.sh"
sleep 65
grep -h '"ref":"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \
  > "$RUN_DIR/evidence/tc-3502-items-again.jsonl"
python3 - "$UAT_GH_STATE" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pulls"] = []
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("PR 51 merged in the stand-in")
PY
sleep 65
python3 - "$RUN_DIR/evidence/tc-3502-items.jsonl" "$RUN_DIR/evidence/tc-3502-items-again.jsonl" \
  "$FACTORY_HOME/gate/state/.factory/github-watch.json" <<'PY'
import json, sys
before = open(sys.argv[1], encoding="utf-8").read().splitlines()
after = open(sys.argv[2], encoding="utf-8").read().splitlines()
watch = json.load(open(sys.argv[3], encoding="utf-8"))
print("items:", len(before), "->", len(after))
print("plan-prs-now:", watch.get("plan_prs"))
PY
```  
**Then** the item count did not grow  
**And** `plan_prs` is empty, because the PR is no longer open  

### TC-3.5-02 (third part): the PO records the answer against the PR and the head SHA

**Priority**: Critical

**Given** the User's "yes" reported to the PO  
**When** the PO runs `celestia decision record`  
```bash
. "$RUN_DIR/env.sh"
HEAD=$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia decision record <<JSON > "$RUN_DIR/evidence/tc-3502-decision.json"
{"request_id": "po:decision:plan-51", "subject": "split", "approves": true, "question": "Approve the Epic 3 plan?", "user_words": "yes", "where": "https://github.com/acme/uat35/pull/51", "pr": 51, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3502-decision.json"
grep '"kind":"decision.recorded"' "$FACTORY_HOME/gate/state/.factory/decisions.jsonl" | tail -1 \
  > "$RUN_DIR/evidence/tc-3502-decision-record.jsonl"
cat "$RUN_DIR/evidence/tc-3502-decision-record.jsonl"
```  
**Then** the answer is `ok` with a `decision_id` and a `copy_url`  
**And** the record holds `subject: split`, `pr: 51`, the head SHA and `work_unit: epic-3`  
**And** the copy is posted on PR 51 by the stand-in `gh`  

**Cleanup**:
```bash
true
```

## Observed

Run `2026-11-02-09`, `factory-lab`, VM stopped after the run. One `inbox.item`
(`#issuecomment-2001`); the bot's own comment was ignored; `plan_prs` held one entry with
`seen_until` at the comment time; a second loop wrote no second item; the merged PR left the cursor;
the decision record carried `pr 51`, the head SHA and `work_unit: epic-3`. The PO wake was not
asserted: the registered shell had exited. Evidence in `tests/uat/run/2026-11-02-09/evidence/tc-3502-*`.
