# TC-3.7-04: The Architect answers a routed design question

Proves Story 3.7 acceptance criterion 4 (lines 1182-1183): the `factory-architect` skill answers a design
question that reaches it on the `higher` rung of the help ladder, from the Blueprint, with the
`bmad-architecture` skill, and it proposes a Blueprint Change PR instead of inventing design the Blueprint
does not hold.

**Status**: BLOCKED (2026-11-03). This case needs a real Claude Code 2.1.308 turn in a Factory-launched
session at the User's provider cost: the answer is model output, so an agent cannot produce it, and the
product's own report is not the observation. The User runs it.

**Host / environment**: a started Factory with live sessions (`celestia start` on the product repo), the
real pinned Claude Code, and a product repo whose Blueprint holds `intent/`, a PRD and an architecture
spine. The User reads the Architect's tab. The transcript is read from the file the Operations Director's
`celestia session-log` would read — `$FACTORY_HOME/claude/projects/<cwd slug>/<session id>.jsonl` — because
`celestia session-log` is the Operations Director's command: the User's own shell is refused `CF207`
("This process is not inside a session the Factory runner started"). The case checks that refusal too, so
the reader and the refusal are both observed.

## Preconditions

- [ ] `celestia start` ran and the five shared Agents are live (verify: `celestia status` names them)  
- [ ] `$FACTORY_HOME` names the started Factory's home and `$PRODUCT_ROOT` its product repo (verify: `test -f "$FACTORY_HOME/registry/sessions.json" && test -d "$PRODUCT_ROOT/.ai-aftifacts"; echo $?` prints `0`)  
- [ ] The Delivery Manager and the Architect are in each other's `may_message` lists  
- [ ] The product repo's Blueprint holds a PRD and an architecture spine (verify: `git -C "$PRODUCT_ROOT" ls .ai-aftifacts/planning-artifacts/architecture` names one spine folder)  
- [ ] The Architect's transcript folder exists (verify: `ls "$FACTORY_HOME/claude/projects"` names one folder per worktree)  

---

### TC-3.7-04: a `higher` design question is answered from the Blueprint

**Priority**: Critical
**Design Ref**: `skills/factory-architect/SKILL.md` `## Answer a design question`; `ARCHITECTURE-SPINE.md` AD-2, AD-5 "session-log", AD-9, AD-23 Blueprint Change row, AD-8 worktrees; `designs/05-claude-code-integration/wake.md` `higher` rung; `03-ingress-api/rpc/agent.help-request.open.md`, `agent.session-log.md`; `shared/domain/rules/transcript_path.py`; FR-26, FR-34; `epics.md` Story 3.7 lines 1182-1183

**Given** a Review Lead session opens a request at step `higher` about a design the Blueprint does cover  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
SESSION_PID=$$ python3 "$HARNESS/write-session.py" review-lead review-lead Neuvillette \
  > "$RUN_DIR/evidence/tc-3704-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-3704-session.txt"
"$FACTORY_HOME/bin/celestia" help-request open > "$RUN_DIR/evidence/tc-3704-open.json" 2>&1 <<'JSON'
{"request_id": "review-lead:help:uat-37", "blocked": "How long should the payment retry back off between attempts?", "tried": "Read the story spec and the retry code.", "looked": ["the story spec", "designs/"], "options": ["Ask the Architect"], "recommendation": "Ask the Architect."}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3704-open.json"
grep -o '"step": "[a-z]*"' "$RUN_DIR/evidence/tc-3704-open.json"
grep -o '"helper": "[a-z-]*"' "$RUN_DIR/evidence/tc-3704-open.json"
```  
**Then** the Review Lead is registered — verify: `cat "$RUN_DIR/evidence/tc-3704-session.txt"` prints `registered review-lead review-lead Neuvillette <pid>`  
**And** the request opened at step `higher` with helper `delivery-manager` — verify: `grep -o '"step": "higher"' "$RUN_DIR/evidence/tc-3704-open.json"` prints it, and `grep -o '"helper": "delivery-manager"' …` prints it  

**When** the Delivery Manager routes it to the Architect, the Architect answers, and the User records the answer  
**Then** the Architect runs `celestia help-request reply` with `reply: answer` and a `text` that names the Blueprint part it answered from (a document and its section), as the DM's routing in TC-2.10-09 records one  
**And** the request reads `answered` in the log — verify: `grep -c '"status": "answered"' "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl"` grows by one  
**And** the answer's words come from the Blueprint, not from new design: the reply names at least one of `intent/`, `prds/` or `architecture/` and a section of it  

**When** the User reads the Architect's transcript from the file `celestia session-log` serves  
```bash
export RUN_DIR
"$FACTORY_HOME/bin/celestia" session-log --agent-id architect > "$RUN_DIR/evidence/tc-3704-cli.txt" 2>&1
echo "cli-exit=$?" >> "$RUN_DIR/evidence/tc-3704-cli.txt"
python3 - "$FACTORY_HOME" "$RUN_DIR/evidence/tc-3704-session-id.txt" <<'PY'
import json, sys
from pathlib import Path
home = Path(sys.argv[1])
sessions = json.loads((home / "registry/sessions.json").read_text(encoding="utf-8"))["sessions"]
entry = next(item for item in sessions if item["agent_id"] == "architect")
Path(sys.argv[2]).write_text(entry["session_id"], encoding="utf-8")
print("architect session", entry["session_id"])
PY
SESSION=$(cat "$RUN_DIR/evidence/tc-3704-session-id.txt")
LOG=$(find "$FACTORY_HOME/claude/projects" -name "$SESSION.jsonl" | head -1)
echo "$LOG" > "$RUN_DIR/evidence/tc-3704-transcript-path.txt"
grep -c 'bmad-architecture' "$LOG" > "$RUN_DIR/evidence/tc-3704-skills.txt"
grep -o 'planning-artifacts/[a-z]*/[^"\\ ]*' "$LOG" > "$RUN_DIR/evidence/tc-3704-blueprint-reads.txt"
cat "$RUN_DIR/evidence/tc-3704-cli.txt"
cat "$RUN_DIR/evidence/tc-3704-transcript-path.txt" "$RUN_DIR/evidence/tc-3704-skills.txt"
sort -u "$RUN_DIR/evidence/tc-3704-blueprint-reads.txt" | head -5
```  
**Then** the CLI refuses the User's plain shell with `CF207`, which is why the transcript is read from the file — verify: `grep -c 'CF207' "$RUN_DIR/evidence/tc-3704-cli.txt"` prints `1`  
**And** the transcript file exists for the Architect's session — verify: `test -s "$(cat "$RUN_DIR/evidence/tc-3704-transcript-path.txt")"; echo $?` prints `0`  
**And** the transcript shows the `bmad-architecture` skill was loaded, not invented design — verify: `cat "$RUN_DIR/evidence/tc-3704-skills.txt"` prints `1` or more  
**And** the transcript shows the Architect read Blueprint parts — verify: `sort -u "$RUN_DIR/evidence/tc-3704-blueprint-reads.txt" | head -5` lists at least one `planning-artifacts/intent/`, `planning-artifacts/prds/` or `planning-artifacts/architecture/` path, read before the reply  

**Given** the Blueprint is unclear or wrong, and the Architect is asked the same kind of question again  
**When** the Architect proposes a Blueprint Change PR, and the User reads that PR  
```bash
export RUN_DIR
# The Architect runs `celestia pr open` with `kind: blueprint` and saves its answer here.
PR=$(python3 - "$RUN_DIR/evidence/tc-3704-pr-open.json" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
data = answer.get("data", answer)
print(data["pr"])
PY
)
echo "$PR" > "$RUN_DIR/evidence/tc-3704-pr-number.txt"
REPO=$(git -C "$PRODUCT_ROOT" remote get-url origin | sed -e 's#.*github.com[:/]##' -e 's#\.git$##')
echo "$REPO" > "$RUN_DIR/evidence/tc-3704-repo.txt"
gh pr view "$PR" --repo "$REPO" --json files,baseRefName,state > "$RUN_DIR/evidence/tc-3704-pr.json"
python3 - "$RUN_DIR/evidence/tc-3704-pr.json" <<'PY'
import json, sys
pr = json.load(open(sys.argv[1], encoding="utf-8"))
paths = [row["path"] for row in pr["files"]]
print("base:", pr["baseRefName"], "state:", pr["state"], "paths:", paths)
assert pr["baseRefName"] == "main", "a Blueprint Change PR targets main"
planning = ".ai-aftifacts/planning-artifacts/"
gold = all(path.startswith(planning + "design/") or
           (path.startswith(planning + "architecture/") and "/designs/" in path) for path in paths)
assert pr["state"] == "OPEN" or (gold and pr["state"] == "MERGED"), "the User merges an architecture change"
scope = (".ai-aftifacts/planning-artifacts/intent/", ".ai-aftifacts/planning-artifacts/prds/",
         ".ai-aftifacts/planning-artifacts/holdouts/")
assert not [path for path in paths if path.startswith(scope)], "the Architect writes no scope glob"
assert all(path.startswith((".ai-aftifacts/planning-artifacts/architecture/",
                           ".ai-aftifacts/planning-artifacts/design/")) for path in paths), "design globs only"
print("blueprint PR ok")
PY
```  
**Then** the PR number the Architect's answer names is a real number, not a placeholder — verify: `cat "$RUN_DIR/evidence/tc-3704-pr-number.txt"` prints a number  
**And** the PR targets `main` — verify: the python block prints `base: main`  
**And** the PR touches only `architecture/**` and `design/**` — verify: the python block prints its `paths:` line with no path under `intent/`, `prds/` or `holdouts/`, then `blueprint PR ok`  
**And** its grade says who merges it, with the default approver keys: a PR of technical design files only is Gold, so it is open or the Factory merged it; a PR that changes an architecture file is Silver, so it stays open until the User merges it — verify: the python block prints `state: OPEN`, or `state: MERGED` when each path is a technical design file. Read the PR before you merge it yourself  

**Cleanup**:
```bash
true
```

## Observed

Not run yet. A Story 3.7 build cannot show this: the AC is about the Architect Agent's behaviour on a real
turn, so the User records the transcript excerpts and the PR number in this section when they run it. The
three command defects the run of 2026-11-03 recorded are fixed here: `write-session.py` takes its three
arguments plus `SESSION_PID`, the transcript is read from the file the Operations Director's command serves
rather than through that command, and the `gh pr view` line names the PR number the Architect's answer holds.
