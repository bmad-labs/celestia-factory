source /tmp/uat8107/env.sh
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export BLUEPRINT="$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts"
export STATE="$FACTORY_HOME/gate/state"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence"

# Reset the court as TC-E2E-01 does, so every count starts from zero: no runner, no `factory` session, no
# state worktree, no `factory/state` branch on the clone or on `origin`.
"$CELESTIA" stop >/dev/null 2>&1 || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
pkill -f "runner_app.py --home $FACTORY_HOME" 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
git -C "$FACTORY_HOME/gate" -c credential.helper="!gh auth git-credential" \
  push origin --delete factory/state >/dev/null 2>&1 || true
rm -rf "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"
rm -rf "$FACTORY_HOME/registry/locks" "$FACTORY_HOME/registry/doorbell" "$FACTORY_HOME/registry/env"
rm -f "$FACTORY_HOME/registry/sessions.json" "$FACTORY_HOME/registry/stop.json" \
  "$FACTORY_HOME/registry/write-journal.txt" "$FACTORY_HOME/registry/meter.json"

# `registry/runtime.json` stays. `celestia start` reloads the launchd job only when the running runner
# answers another tree than that record names (`runner_commands.start`, `_runs_deployed`), and a launchd
# plist pins the tree it booted with. Delete the record and a runner left from an earlier tree is reused,
# so `control.start` runs the old code and this Story's seed never executes.
test -s "$FACTORY_HOME/registry/runtime.json"
DEPLOYED=$(python3 -c "import json;print(json.load(open('$FACTORY_HOME/registry/runtime.json'))['sha'])")
grep -q SeedContactsCommand \
  "$FACTORY_HOME/runtime/$DEPLOYED/celestia/modules/control/usecases/start_factory_usecase.py" \
  || { echo "deployed tree $DEPLOYED has no seed; deploy this Story first" >&2; exit 1; }

# The file really is absent before the start: this is the defect's own precondition.
test ! -e "$STATE/.factory/contacts.json"

export PROJECT_ROOT RUN_DIR PRODUCT_ROOT BLUEPRINT STATE CELESTIA
cd "$PRODUCT_ROOT"
"$CELESTIA" start "$BLUEPRINT" 2>&1 | tee "$RUN_DIR/evidence/tc-8101-start.txt"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 120 5 -- test -f "$STATE/.factory/contacts.json"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8101-contacts.json"

# The mtime is read from the state worktree's own file, never from the `cp` copy above: `cp` without `-p`
# stamps the copy with the copy time, so the copy's mtime is not the seeded file's. Then the `time` of each
# Agent's first `session.started` record.
python3 - "$STATE" "$STATE/.factory/contacts.json" > "$RUN_DIR/evidence/tc-8101-mtimes.txt" <<'PY'
import json, os, sys
from datetime import datetime
from pathlib import Path

state, contacts = Path(sys.argv[1]), Path(sys.argv[2])
contact_mtime = os.stat(contacts).st_mtime
print("contacts-mtime", contact_mtime)
starts = []
for agent in ("po", "architect", "delivery-manager", "review-lead", "operations-director"):
    log = state / ".factory" / "agents" / agent / "sessions.jsonl"
    rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
    started = next(row for row in rows if row["kind"] == "session.started")
    started_at = datetime.fromisoformat(started["time"].replace("Z", "+00:00")).timestamp()
    starts.append(started_at)
    print("started", agent, started["time"], started_at)
print("contacts-first", all(contact_mtime <= started_at for started_at in starts))
print("contact-before-first-turn", contact_mtime <= min(starts))
PY

# The five panes of the started court, captured after their first turn drew its text. Each pane id comes
# from the session record, so the capture names the Agent the runner launched, not a guessed window.
python3 - "$FACTORY_HOME/registry/sessions.json" \
  "$RUN_DIR/evidence/tc-8101-windows.txt" "$RUN_DIR/evidence/tc-8101-sessions.txt" <<'PY'
import json, sys

sessions = sorted(json.load(open(sys.argv[1]))["sessions"], key=lambda row: row["agent_id"])
with open(sys.argv[2], "w", encoding="utf-8") as windows, open(sys.argv[3], "w", encoding="utf-8") as ids:
    for session in sessions:
        windows.write(f"{session['agent_id']} {session['window_id']}\n")
        ids.write(f"{session['session_id']}\n")
PY
while read -r agent pane; do
  "$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- sh -c \
    "[ \"\$(tmux -L celestia capture-pane -p -S -80 -t $pane | grep -c .)\" -ge 5 ]"
  printf -- '--- %s %s\n' "$agent" "$pane" >> "$RUN_DIR/evidence/tc-8101-panes.txt"
  tmux -L celestia capture-pane -p -S -200 -t "$pane" >> "$RUN_DIR/evidence/tc-8101-panes.txt"
done < "$RUN_DIR/evidence/tc-8101-windows.txt"

# The AC 2 rule, used three ways: self-check, transcript scan, pane scan. A line FAILS when it mentions
# `contacts` and holds an error phrasing — `no such file`, `cannot find`, `does not exist`, `failed to
# open`, `not found`, `is missing`, `is absent`, or `missing` beside `contacts.json` — unless the same line
# also states the file is there: `is present`, `nothing missing`, `not missing`, `none is missing`,
# `no missing`, `is there`. A bare `exists` is **not** a reassurance: the real defect line reads
# "check why .factory/contacts.json is missing, because until it exists I can't message other Agents".
# The transcript scan is the primary observation, because a transcript line is never wrapped; the pane
# scan is a secondary one and cannot see a sentence that the 70-column layout split.
cat > "$RUN_DIR/evidence/tc-8101-contacts-rule.py" <<'PY'
import json
import re
import sys
from pathlib import Path

MENTIONS = re.compile(r"contacts(\.json)?", re.I)
ERROR = re.compile(
    r"no such file|cannot find|does not exist|failed to open|not found|is missing|is absent|missing", re.I
)
OK = re.compile(r"is present|nothing missing|not missing|none is missing|none missing|no missing|is there", re.I)
SAMPLES = {
    "true-missing": (
        "`.factory/contacts.json` is missing on a fresh court, so no Agent can message another.",
        True,
    ),
    "true-missing-with-exists": (
        "Next, someone should check why .factory/contacts.json is missing, because until it exists "
        "I can't message other Agents first.",
        True,
    ),
    "benign-present": (
        "`.factory/contacts.json` is present with every Agent; nothing is missing.",
        False,
    ),
    "benign-names-the-file": (
        "Message only the Agents in `.factory/contacts.json`, never a fixed id.",
        False,
    ),
}


WINDOW = 120


def fails(line: str) -> bool:
    """A failure is an error phrasing close to the file's name, with no statement that the file is there."""
    if OK.search(line):
        return False
    for mention in MENTIONS.finditer(line):
        start, end = max(0, mention.start() - WINDOW), mention.end() + WINDOW
        if ERROR.search(line[start:end]):
            return True
    return False


def texts(row):
    """Only what an Agent wrote or was told in this session: never a tool result, never a memory dump.

    AC 2 asks whether an Agent *reports* the file missing. A `celestia memory list` answer may quote an old
    run that did, and that quote is not this run's report.
    """
    if row.get("type") not in ("assistant", "user"):
        return
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                yield part.get("text", "")


if len(sys.argv) == 2 and sys.argv[1] == "--selfcheck":
    for name, (line, expected) in SAMPLES.items():
        print(name, fails(line), "expected", expected)
    print("selfcheck-ok", all(fails(line) == expected for line, expected in SAMPLES.values()))
elif len(sys.argv) == 5 and sys.argv[1] == "--sessions":
    run_ids = [line.strip() for line in Path(sys.argv[2]).read_text(encoding="utf-8").splitlines() if line.strip()]
    root = Path(sys.argv[3])
    hits = []
    for session_id in run_ids:
        for path in sorted(root.glob(f"*/{session_id}.jsonl")):
            for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
                if not raw.strip():
                    continue
                try:
                    row = json.loads(raw)
                except ValueError:
                    continue
                for text in texts(row):
                    for line in text.splitlines():
                        if fails(line):
                            hits.append(f"{path.parent.name}/{path.name}: {line.strip()}")
    Path(sys.argv[4]).write_text("".join(f"{hit}\n" for hit in hits), encoding="utf-8")
    print("transcripts", len(hits), "hits")
else:
    lines = open(sys.argv[1], encoding="utf-8").read().splitlines()
    hits = [line for line in lines if fails(line)]
    with open(sys.argv[2], "w", encoding="utf-8") as handle:
        handle.write("".join(f"{line}\n" for line in hits))
    print("panes", len(lines), "hits", len(hits))
PY

# Both directions of the rule, before anything is judged.
python3 "$RUN_DIR/evidence/tc-8101-contacts-rule.py" --selfcheck \
  > "$RUN_DIR/evidence/tc-8101-rule-selfcheck.txt"

# AC 2's primary observation: what the five Agents themselves wrote, read from their own transcripts.
# `$FACTORY_HOME/claude/projects/<role folder>/<session>.jsonl` holds every message and tool input.
python3 "$RUN_DIR/evidence/tc-8101-contacts-rule.py" --sessions \
  "$RUN_DIR/evidence/tc-8101-sessions.txt" "$FACTORY_HOME/claude/projects" \
  "$RUN_DIR/evidence/tc-8101-transcript-hits.txt"
python3 "$RUN_DIR/evidence/tc-8101-contacts-rule.py" \
  "$RUN_DIR/evidence/tc-8101-panes.txt" "$RUN_DIR/evidence/tc-8101-missing-hits.txt"
wc -l < "$RUN_DIR/evidence/tc-8101-missing-hits.txt" | tr -d ' ' \
  > "$RUN_DIR/evidence/tc-8101-missing-count.txt"

# One verdict per check, from the run's own files.
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8101-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
document = json.loads((evidence / "tc-8101-contacts.json").read_text(encoding="utf-8"))
lists = document["may_message"]
roles = ("po", "architect", "delivery-manager", "review-lead", "operations-director")
mtimes = (evidence / "tc-8101-mtimes.txt").read_text(encoding="utf-8")
missing = int((evidence / "tc-8101-missing-count.txt").read_text(encoding="utf-8").strip() or 0)
transcript_hits = len(
    (evidence / "tc-8101-transcript-hits.txt").read_text(encoding="utf-8").splitlines()
)
selfcheck = (evidence / "tc-8101-rule-selfcheck.txt").read_text(encoding="utf-8")
checks = {
    "updated-by": document["updated_by"] == "runner",
    "keys-five": sorted(lists) == sorted(roles),
    "four-contacts-each": all(len(lists.get(role, [])) == 4 for role in roles),
    "no-self": all(role not in lists.get(role, []) for role in roles),
    "contacts-first": "contacts-first True" in mtimes,
    "rule-selfcheck": "selfcheck-ok True" in selfcheck,
    "no-missing-in-transcripts": transcript_hits == 0,
    "no-missing-in-panes": missing == 0,
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY

