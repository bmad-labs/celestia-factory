#!/bin/zsh
# Wait until the court does something worth a look, then print one line that names the signal.
#
# Usage: court_watch.sh <limit seconds> [pr number]
# Env:   FACTORY_HOME (required), FACTORY_REPO (owner/name, required),
#        CLAUDE_BIN (default ~/.celestia/tools/claude/2.1.308/claude),
#        STUCK_CALL_S (default 150), SILENCE_S (default 180), POLL_S (default 20).
# Run it in the guest login shell, so `gh` has the login token: zsh -lic 'tests/uat/harness/court_watch.sh 1500 38'
#
# Signals, first match wins, each printed as one line:
#   PR #<n> is <state>   the watched PR left OPEN
#   NEW #<n> <kind> ...  an issue or PR newer than the start appeared (an Escalation, a Story PR, a Setup PR)
#   STUCK <pid> ...      a `celestia` call lived past STUCK_CALL_S; the runner answers in seconds, so this is
#                        a call waiting on its own stdin (V1) or a runner that does not answer
#   WAITING <names>      an Agent is `waiting`: a permission prompt or a question in its own pane
#   STALLED <name> ...   an Agent is `busy`, but neither its transcript nor any subagent transcript grew for
#                        SILENCE_S. `busy` means the Agent or one of its subagents or background tasks still
#                        runs, so it is no proof of progress: a stuck background shell keeps it `busy` (V2)
#   SILENT <statuses>    no Agent busy and no new record for SILENCE_S: every Agent waits on another, or on
#                        a question nobody sees
# Exit 0 on a signal, 1 on timeout, 2 on bad usage.

set -u
LIMIT=${1:-}
PR=${2:-}
[[ "$LIMIT" == <-> ]] || { echo "usage: court_watch.sh <limit seconds> [pr number]"; exit 2; }
: "${FACTORY_HOME:?FACTORY_HOME is not set}" "${FACTORY_REPO:?FACTORY_REPO is not set}"
CLAUDE_BIN=${CLAUDE_BIN:-$HOME/.celestia/tools/claude/2.1.308/claude}
STUCK_CALL_S=${STUCK_CALL_S:-150}
SILENCE_S=${SILENCE_S:-180}
POLL_S=${POLL_S:-20}
RECORDS=$FACTORY_HOME/gate/state/.factory

start=$(date +%s)
newest=$(gh api "repos/$FACTORY_REPO/issues?state=all&per_page=1" --jq '.[0].number // 0')
last_activity=$start

statuses() {
  CLAUDE_CONFIG_DIR=$FACTORY_HOME/claude "$CLAUDE_BIN" agents --json 2>/dev/null \
    | python3 -I -c 'import json,sys; print(" ".join(a["name"]+":"+a["status"] for a in json.load(sys.stdin)))'
}

# A busy Agent whose own transcript and subagent transcripts all stopped growing; the Agent is found by
# its `claude` pid in the runner registry, and its subagents write under `<session_id>/` next to it.
# The program is a variable run with -c, so stdin stays free for the Agent list: `python3 - <<PY` would
# read the program from stdin and lose the piped data.
read -r -d '' STALLED_PY <<'PY'
import glob, json, os, sys, time
home, limit = sys.argv[1], int(sys.argv[2])
busy = [agent for agent in json.load(sys.stdin) if agent["status"] == "busy"]
registry = json.load(open(home + "/registry/sessions.json"))["sessions"]
for agent in busy:
    session = next((entry for entry in registry if entry.get("pid") == agent["pid"]), None)
    if session is None:
        continue
    sid = session["session_id"]
    files = glob.glob(f"{home}/claude/projects/*/{sid}.jsonl") + glob.glob(f"{home}/claude/projects/*/{sid}/**/*.jsonl", recursive=True)
    if not files:
        continue
    quiet = int(time.time() - max(os.path.getmtime(path) for path in files))
    if quiet > limit:
        print(f"STALLED {agent['name']} ({session['agent_id']}) busy, transcript quiet for {quiet}s")
PY
stalled_busy() {
  CLAUDE_CONFIG_DIR=$FACTORY_HOME/claude "$CLAUDE_BIN" agents --json 2>/dev/null \
    | python3 -I -c "$STALLED_PY" "$FACTORY_HOME" "$SILENCE_S"
}

while (( $(date +%s) - start < LIMIT )); do
  waited=$(( $(date +%s) - start ))
  if [[ -n "$PR" ]]; then
    state=$(gh pr view "$PR" -R "$FACTORY_REPO" --json state --jq .state 2>/dev/null)
    [[ -n "$state" && "$state" != "OPEN" ]] && { echo "PR #$PR is $state after ${waited}s"; exit 0; }
  fi
  new=$(gh api "repos/$FACTORY_REPO/issues?state=all&per_page=5" \
    --jq "[.[] | select(.number > $newest)] | map(\"NEW #\(.number) \(if .pull_request then \"PR\" else \"issue\" end) \(.title)\") | join(\"\n\")")
  [[ -n "$new" ]] && { echo "$new"; echo "after ${waited}s"; exit 0; }
  stuck=$(ps -axo pid=,etime=,command= | awk -v limit="$STUCK_CALL_S" '/cli_app\.py/ && !/awk/ {
    n = split($2, t, "[-:]"); s = 0; for (i = 1; i <= n; i++) s = s * 60 + t[i]
    if (s > limit) print "STUCK", $1, $2, substr($0, index($0, "cli_app.py") + 11, 80) }')
  [[ -n "$stuck" ]] && { echo "$stuck"; exit 0; }
  now=$(statuses)
  [[ "$now" == *":waiting"* ]] && { echo "WAITING $now"; exit 0; }
  stalled=$(stalled_busy)
  [[ -n "$stalled" ]] && { echo "$stalled"; exit 0; }
  fresh=$(find "$RECORDS" -name '*.jsonl' -newermt "-${POLL_S} seconds" 2>/dev/null | head -1)
  [[ "$now" == *":busy"* || -n "$fresh" ]] && last_activity=$(date +%s)
  (( $(date +%s) - last_activity > SILENCE_S )) && { echo "SILENT for ${SILENCE_S}s: $now"; exit 0; }
  sleep "$POLL_S"
done
echo "timeout after ${LIMIT}s"
exit 1
