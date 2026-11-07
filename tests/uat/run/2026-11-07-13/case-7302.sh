#!/bin/bash
# Generated from TC-7.3-02-the-day-s-report-page-lands-in-the-factory-wiki.md; blocks verbatim.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-13
cd "$PROJECT_ROOT" || exit 1
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p "$RUN_DIR/evidence"

snap() {
  local tag="$1"
  local dir="$RUN_DIR/evidence/$tag"
  mkdir -p "$dir/factory-wiki" "$dir/agents" "$dir/channels" "$dir/doorbell" "$dir/registry"
  cp -R "$FACTORY/wiki/." "$dir/factory-wiki/" 2>/dev/null
  cp "$FACTORY"/agents/*/inbox.jsonl "$dir/agents/" 2>/dev/null
  cp "$FACTORY/escalations.jsonl" "$dir/escalations.jsonl" 2>/dev/null
  cp -R "$FACTORY/channels/." "$dir/channels/" 2>/dev/null
  cp "$FACTORY_HOME"/registry/doorbell/*.bell "$dir/doorbell/" 2>/dev/null
  cp "$UAT_GH_LOG" "$dir/gh-calls.jsonl" 2>/dev/null
  cp "$FACTORY_HOME/registry/sessions.json" "$dir/registry/sessions.json" 2>/dev/null
  cp "$FACTORY_HOME/registry/write-journal.txt" "$dir/registry/write-journal.txt" 2>/dev/null
  echo "snap $tag"
}

echo '===== block 1 (case line 40) ====='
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
echo "--- verify case line 198: Then** the Operations Director is registered from its own sh"
_out=$( grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7302-od-session.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 198 PASS expected=1"; else echo "VERIFY 198 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 199: And** the lesson write is refused CF101"
_out=$( grep -c '"code": "CF101"' "$RUN_DIR/evidence/tc-7302-refused-out.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 199 PASS expected=1"; else echo "VERIFY 199 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 200: And** the refusal names the evidence kinds"
_out=$( grep -c 'has no evidence' "$RUN_DIR/evidence/tc-7302-refused-out.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 200 PASS expected=1"; else echo "VERIFY 200 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 201: And** the refused page does not exist"
_out=$( test ! -e "$FACTORY/wiki/reports/$(cat "$RUN_DIR/evidence/tc-7302-day.txt")-lesson.md"; echo $? 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "0" ]; then echo "VERIFY 201 PASS expected=0"; else echo "VERIFY 201 FAIL expected=0 observed=$_out rc=$_rc"; fi
snap 7302-after-1

echo '===== block 2 (case line 205) ====='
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
echo "--- verify case line 286: Then** the command answers ok and names the page"
_out=$( grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7302-report-out.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 286 PASS expected=1"; else echo "VERIFY 286 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 286: Then** the command answers ok and names the page"
_out=$( grep -c "\"path\": \"wiki/reports/$(cat "$RUN_DIR/evidence/tc-7302-day.txt").md\"" "$RUN_DIR/evidence/tc-7302-report-out.json" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 286 PASS expected=1"; else echo "VERIFY 286 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 287: And** the page is on disk with every part the report holds"
_out=$( grep -c '^page True$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 287 PASS expected=1"; else echo "VERIFY 287 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 287: And** the page is on disk with every part the report holds"
_out=$( grep -c '^parts-ok True$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 287 PASS expected=1"; else echo "VERIFY 287 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 288: And** index.md lists the page"
_out=$( grep -c '^index-ok True$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 288 PASS expected=1"; else echo "VERIFY 288 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 289: And** log.md ends with one line for the write"
_out=$( grep -c '^log-ok True$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 289 PASS expected=1"; else echo "VERIFY 289 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 289: And** log.md ends with one line for the write"
_out=$( grep -c '^log-lines 1$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 289 PASS expected=1"; else echo "VERIFY 289 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 290: And** the report opened no Escalation"
_out=$( grep -c '^quiet-escalations True$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 290 PASS expected=1"; else echo "VERIFY 290 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 291: And** it sent the User no message"
_out=$( grep -c '^quiet-messages True$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 291 PASS expected=1"; else echo "VERIFY 291 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 292: And** it posted to no Channel"
_out=$( grep -c '^quiet-channel-posts True$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 292 PASS expected=1"; else echo "VERIFY 292 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 293: And** it made no GitHub write"
_out=$( grep -c '^quiet-github-writes True$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 293 PASS expected=1"; else echo "VERIFY 293 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 294: And** those four counts are real, because the same readers s"
_out=$( grep -c '^quiet-controls True$' "$RUN_DIR/evidence/tc-7302-facts.txt" 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "1" ]; then echo "VERIFY 294 PASS expected=1"; else echo "VERIFY 294 FAIL expected=1 observed=$_out rc=$_rc"; fi

echo "--- verify case line 294: And** those four counts are real, because the same readers s"
_out=$( test -s "$RUN_DIR/evidence/tc-7302-quiet-before.json"; echo $? 2>&1 )
_rc=$?
echo "  out: $_out"
echo "  rc: $_rc"
if [ "$_out" = "0" ]; then echo "VERIFY 294 PASS expected=0"; else echo "VERIFY 294 FAIL expected=0 observed=$_out rc=$_rc"; fi
snap 7302-after-2

echo '===== block 3 (case line 299) ====='
export RUN_DIR
kill "$(cat "$RUN_DIR/evidence/tc-7302-od-pid.txt")" 2>/dev/null || true
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
