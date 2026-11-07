# TC-7.3-02: The day's report page lands in the Factory Wiki, and a lesson without evidence is refused

Proves Story 7.3 acceptance criteria 2, 3 and 4 (`epics.md:1847-1855`, FR-23): the Operations Director
writes the day's report as a Factory Wiki page `reports/<date>.md` through `celestia wiki write`, so
`index.md`, `log.md` and the page land as the Wiki contract says; a section whose heading names a Lesson
and carries no evidence is refused `CF101` before any write; and the write opens no Escalation, sends no
`message`, posts to no Channel and makes no GitHub write, because AC 4 says the report notifies nobody.
The report's content is the model's own work, so this case proves the write path and the silence, not the
prose.

**Status**: NOT RUN — runnable on the VM for the write and refusal; the prose is BLOCKED

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the real
`runner_app.py`. One long-lived subshell is registered as the `operations-director` session and runs the
real `celestia wiki write` twice. No real GitHub, keychain, product repo, Claude Code turn or User tmux
server is touched.

**Harness gate**: Control YES — the real CLI writes through the real runner. Observation YES — the pages,
`index.md`, `log.md` and the two response objects are read back. BLOCKED — the report's analysis needs a
live Operations Director turn, which no harness runs.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-7.3-02: the report page lands, the index and the log name it, and a lesson without evidence is refused

**Priority**: Critical
**Design Ref**: `designs/03-ingress-api/rpc/agent.wiki.write.md` (`CF101`, `CF201`);
`02-factory-records/wiki.proposed.md`; `shared/domain/rules/wiki.py` `lesson_sections`, `page_problem`;
`skills/factory-operations-director/SKILL.md` `## Daily review`; `epics.md:1847-1855`

**Given** a fresh harness home and an idle Operations Director shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7302-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7302-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
# The day's own item must be there first: the counts below are a delta, and the readers that count an
# absent kind prove nothing. One loop is 60 s.
for _ in $(seq 1 36); do
  test -f "$FACTORY/agents/operations-director/inbox.jsonl" &&
    grep -q '"item":"daily-review"' "$FACTORY/agents/operations-director/inbox.jsonl" && break
  sleep 5
done
python3 - "$RUN_DIR/evidence" "$FACTORY" "$UAT_GH_LOG" <<'PY'
import datetime, json, pathlib, sys
evidence, factory, gh_log = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
day = datetime.date.today().isoformat()
report = f"""# Daily review {day}

## SM-1 to SM-10

| Metric | Target | Today |
| --- | --- | --- |
| SM-1 | every Story merges | 2 of 2 |
| SM-2 | Gold or Silver PRs | Gold |
| SM-3 | no Escalation needed | 0 |
| SM-4 | CI green on the first push | 2 of 2 |
| SM-5 | one Review Cycle | 1.0 |
| SM-6 | cost per Story | $4.10 |
| SM-7 | Help Requests answered in 5 min | all |
| SM-8 | App Validator passed first time | 2 of 2 |
| SM-9 | no holdout leak | 0 |
| SM-10 | no missed final save | 0 |

## What went well

Both Stories merged Gold on the first push; see https://github.com/acme/uat37/pull/12.

## What went wrong

Story 6-6 read the Blueprint three times before it wrote a line; decision
0199a6f0-0100-7000-8000-000000000100 records the reading rule that follows.

## Cost

Cost per merged PR was $4.10, split by Role: dev $2.80 over 3 Lab loops, validator $0.90,
review-lead $0.40 over 1 Review Cycle, each on its recorded Profile. Story 6-6 and Story 6-7 are the
same size and kind, so their cost is comparable: $4.10 against $4.60.

## Waste

- a model, effort or window that does not fit the work: the Review Lead ran at high effort for one file
- contexts that grow large before compaction: the dev context reached 140K before its first compaction
- the same documents read again and again: the PRD was read three times by one session
- review work done twice: two reviewers opened the same finding
- LLM turns a script could do: the cost table was summed by hand
- long help-ladder chats: one help request took four replies
- idle sessions: a validator tab waited 40 minutes
- cold-wake cache cost: one resume re-read 60K of cache
"""
lesson = "# Daily review lesson\n\n## Lesson: read each document once\n\nRead every document once.\n"
(evidence / "tc-7302-report.md").write_text(report, encoding="utf-8")
(evidence / "tc-7302-lesson.md").write_text(lesson, encoding="utf-8")
requests = {
    "tc-7302-refused.json": {
        "request_id": f"operations-director:report:{day}:lesson",
        "wiki": "factory",
        "page": f"reports/{day}-lesson.md",
        "text": lesson,
        "log_line": f"{day}: lesson without evidence",
    },
    "tc-7302-report.json": {
        "request_id": f"operations-director:report:{day}",
        "wiki": "factory",
        "page": f"reports/{day}.md",
        "text": report,
        "log_line": f"{day}: daily report",
    },
}
for name, body in requests.items():
    (evidence / name).write_text(json.dumps(body) + "\n", encoding="utf-8")
(evidence / "tc-7302-day.txt").write_text(day + "\n", encoding="utf-8")

# The day's records that would tell the User about the report. AC 4 says none of them appears, so the
# case counts them before the write and after it. A record line is compact JSON, so every count is a
# parse, never a grep over the writer's separator.
WRITES = (
    ("pr", "create"), ("pr", "merge"), ("pr", "comment"), ("pr", "edit"), ("pr", "close"),
    ("pr", "review"), ("pr", "ready"), ("pr", "reopen"),
    ("issue", "create"), ("issue", "comment"), ("issue", "edit"), ("issue", "close"),
    ("label", "create"), ("release", "create"), ("repo", "edit"),
    ("project", "item-add"), ("project", "item-edit"), ("project", "field-create"),
)
METHODS = ("POST", "PATCH", "PUT", "DELETE")

def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []

def is_github_write(argv):
    if tuple(argv[:2]) in WRITES:
        return True
    return any(
        word in ("-X", "--method") and index + 1 < len(argv) and argv[index + 1].upper() in METHODS
        for index, word in enumerate(argv)
    )

def counts():
    inboxes = list((factory / "agents").glob("*/inbox.jsonl"))
    channels = list((factory / "channels").glob("*.jsonl"))
    return {
        "escalations": sum(
            1 for row in rows(factory / "escalations.jsonl")
            if str(row.get("kind", "")).startswith("escalation.")
        ),
        "messages": sum(
            1 for path in inboxes for row in rows(path)
            if row.get("kind") == "inbox.item" and row.get("item") == "message"
        ),
        "channel-posts": sum(
            1 for path in channels for row in rows(path) if row.get("kind") == "channel.message"
        ),
        "github-writes": sum(1 for row in rows(gh_log) if is_github_write(row.get("argv", []))),
        # Controls: the same readers must see records that do exist, or a zero above proves nothing.
        "daily-review-items": sum(
            1 for path in inboxes for row in rows(path)
            if row.get("kind") == "inbox.item" and row.get("item") == "daily-review"
        ),
        "github-calls": len(rows(gh_log)),
    }

before = counts()
(evidence / "tc-7302-quiet-before.json").write_text(json.dumps(before) + "\n", encoding="utf-8")
print("quiet-before", json.dumps(before))
print("day", day)
PY
# One long-lived subshell runs both calls: the runner binds a caller by its process tree (AD-2), and the
# second call waits for the first so the refusal is observed before the page lands.
(
  while [ ! -e "$RUN_DIR/evidence/tc-7302-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7302-refused.json" \
    > "$RUN_DIR/evidence/tc-7302-refused-out.json" 2>&1
  : > "$RUN_DIR/evidence/tc-7302-go-2"
  while [ ! -e "$RUN_DIR/evidence/tc-7302-go-3" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7302-report.json" \
    > "$RUN_DIR/evidence/tc-7302-report-out.json" 2>&1
  sleep 3600
) & OD_SHELL=$!
printf '%s\n' "$OD_SHELL" > "$RUN_DIR/evidence/tc-7302-od-pid.txt"
SESSION_PID=$OD_SHELL python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7302-od-session.txt" 2>&1
: > "$RUN_DIR/evidence/tc-7302-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7302-refused-out.json" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-7302-refused-out.json" "$RUN_DIR/evidence/tc-7302-od-session.txt"
```  
**Then** the Operations Director is registered from its own shell (verify: `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7302-od-session.txt"` prints `1`)  
**And** the lesson write is refused `CF101` (verify: `grep -c '"code": "CF101"' "$RUN_DIR/evidence/tc-7302-refused-out.json"` prints `1`)  
**And** the refusal names the evidence kinds (verify: `grep -c 'has no evidence' "$RUN_DIR/evidence/tc-7302-refused-out.json"` prints `1`)  
**And** the refused page does not exist (verify: `test ! -e "$FACTORY/wiki/reports/$(cat "$RUN_DIR/evidence/tc-7302-day.txt")-lesson.md"; echo $?` prints `0`)  

**When** the day's report page is written through the real command  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
: > "$RUN_DIR/evidence/tc-7302-go-3"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7302-report-out.json" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-7302-report-out.json"
cp "$FACTORY/wiki/index.md" "$RUN_DIR/evidence/tc-7302-index.md"
cp "$FACTORY/wiki/log.md" "$RUN_DIR/evidence/tc-7302-log.md"
cp "$FACTORY/wiki/reports/$(cat "$RUN_DIR/evidence/tc-7302-day.txt").md" "$RUN_DIR/evidence/tc-7302-page.md" 2>/dev/null || true
python3 - "$RUN_DIR/evidence" "$FACTORY" "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7302-facts.txt" <<'PY'
import datetime, json, pathlib, sys
evidence, factory, gh_log = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
day = datetime.date.today().isoformat()
page = factory / f"wiki/reports/{day}.md"
text = page.read_text(encoding="utf-8") if page.exists() else ""
index = (factory / "wiki/index.md").read_text(encoding="utf-8")
log = (factory / "wiki/log.md").read_text(encoding="utf-8").splitlines()
parts = ["SM-1", "SM-10", "What went well", "What went wrong", "Cost per merged PR", "by Role",
         "a model, effort or window that does not fit the work", "contexts that grow large before compaction",
         "the same documents read again and again", "review work done twice", "LLM turns a script could do",
         "long help-ladder chats", "idle sessions", "cold-wake cache cost"]

WRITES = (
    ("pr", "create"), ("pr", "merge"), ("pr", "comment"), ("pr", "edit"), ("pr", "close"),
    ("pr", "review"), ("pr", "ready"), ("pr", "reopen"),
    ("issue", "create"), ("issue", "comment"), ("issue", "edit"), ("issue", "close"),
    ("label", "create"), ("release", "create"), ("repo", "edit"),
    ("project", "item-add"), ("project", "item-edit"), ("project", "field-create"),
)
METHODS = ("POST", "PATCH", "PUT", "DELETE")

def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []

def is_github_write(argv):
    if tuple(argv[:2]) in WRITES:
        return True
    return any(
        word in ("-X", "--method") and index + 1 < len(argv) and argv[index + 1].upper() in METHODS
        for index, word in enumerate(argv)
    )

def counts():
    inboxes = list((factory / "agents").glob("*/inbox.jsonl"))
    channels = list((factory / "channels").glob("*.jsonl"))
    return {
        "escalations": sum(
            1 for row in rows(factory / "escalations.jsonl")
            if str(row.get("kind", "")).startswith("escalation.")
        ),
        "messages": sum(
            1 for path in inboxes for row in rows(path)
            if row.get("kind") == "inbox.item" and row.get("item") == "message"
        ),
        "channel-posts": sum(
            1 for path in channels for row in rows(path) if row.get("kind") == "channel.message"
        ),
        "github-writes": sum(1 for row in rows(gh_log) if is_github_write(row.get("argv", []))),
        "daily-review-items": sum(
            1 for path in inboxes for row in rows(path)
            if row.get("kind") == "inbox.item" and row.get("item") == "daily-review"
        ),
        "github-calls": len(rows(gh_log)),
    }

before = json.loads((evidence / "tc-7302-quiet-before.json").read_text(encoding="utf-8"))
after = counts()
for kind in ("escalations", "messages", "channel-posts", "github-writes"):
    print(f"quiet-{kind}", before[kind] == after[kind])
print("quiet-controls", after["daily-review-items"] >= 1 and after["github-calls"] >= 1)
print("page", page.exists())
print("parts-ok", all(part in text for part in parts))
print("index-ok", f"- [reports/{day}.md](reports/{day}.md)" in index)
print("log-ok", bool(log) and log[-1].endswith(f" {day}: daily report"))
print("log-lines", sum(1 for line in log if line.endswith(f" {day}: daily report")))
PY
cat "$RUN_DIR/evidence/tc-7302-facts.txt"
```  
**Then** the command answers ok and names the page (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7302-report-out.json"` prints `1` and `grep -c "\"path\": \"wiki/reports/$(cat "$RUN_DIR/evidence/tc-7302-day.txt").md\"" "$RUN_DIR/evidence/tc-7302-report-out.json"` prints `1`)  
**And** the page is on disk with every part the report holds (verify: `grep -c '^page True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1` and `grep -c '^parts-ok True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1`)  
**And** `index.md` lists the page (verify: `grep -c '^index-ok True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1`)  
**And** `log.md` ends with one line for the write (verify: `grep -c '^log-ok True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1` and `grep -c '^log-lines 1$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1`)  
**And** the report opened no Escalation (verify: `grep -c '^quiet-escalations True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1`)  
**And** it sent the User no message (verify: `grep -c '^quiet-messages True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1`)  
**And** it posted to no Channel (verify: `grep -c '^quiet-channel-posts True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1`)  
**And** it made no GitHub write (verify: `grep -c '^quiet-github-writes True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1`)  
**And** those four counts are real, because the same readers saw the day's item and the runner's own `gh` calls (verify: `grep -c '^quiet-controls True$' "$RUN_DIR/evidence/tc-7302-facts.txt"` prints `1` and `test -s "$RUN_DIR/evidence/tc-7302-quiet-before.json"; echo $?` prints `0`)  
**And** the report's analysis prose is the Operations Director's own turn (verify: the page's SM values and findings come from a live model turn, which no harness runs)  

**Cleanup**:
```bash
export RUN_DIR
kill "$(cat "$RUN_DIR/evidence/tc-7302-od-pid.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
