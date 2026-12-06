#!/bin/bash
# Story 9.19 pre-build probes on factory-lab, Claude Code 2.1.308.
set -u
CLAUDE="$HOME/.celestia/tools/claude/2.1.308/claude"
CONFIG="$HOME/.claude"
OUT="/tmp/probe-9-19"
rm -rf "$OUT"
mkdir -p "$OUT/p1" "$OUT/p2" "$OUT/p3"
: > "$OUT/p1/hook.jsonl"
: > "$OUT/p3/bell.txt"
tmux -L probe19 kill-server 2>/dev/null || true

# ---------------- Probe 1: Stop block feeds the reason back, and the cap ----------------
cat > "$OUT/p1/stop.py" <<'PY'
import json, os, sys, time
body = sys.stdin.read()
try:
    document = json.loads(body)
except ValueError:
    document = {"raw": body}
with open(os.environ["P1_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"time": time.time(), "input": document}) + "\n")
print('{"decision":"block","reason":"PROBE: say BLOCKED and stop"}')
PY
cat > "$OUT/p1/settings.json" <<JSON
{"hooks":{"Stop":[{"hooks":[{"type":"command","command":"P1_LOG=$OUT/p1/hook.jsonl python3 $OUT/p1/stop.py","timeout":5}]}]}}
JSON
ls -t "$CONFIG"/projects/*/*.jsonl 2>/dev/null | head -20 > "$OUT/p1/transcripts-before.txt"
tmux -L probe19 new-session -d -s p1 -c "$HOME" "$CLAUDE --settings $OUT/p1/settings.json --setting-sources project"
sleep 8
tmux -L probe19 send-keys -t p1 -l "say hello"
tmux -L probe19 send-keys -t p1 Enter
sleep 45
tmux -L probe19 capture-pane -p -t p1 -S -4000 > "$OUT/p1/pane-45s.txt"
wc -l < "$OUT/p1/hook.jsonl" > "$OUT/p1/hook-count-45s.txt"
sleep 15
tmux -L probe19 capture-pane -p -t p1 -S -4000 > "$OUT/p1/pane-60s.txt"
wc -l < "$OUT/p1/hook.jsonl" > "$OUT/p1/hook-count-60s.txt"
ls -t "$CONFIG"/projects/*/*.jsonl 2>/dev/null | head -1 > "$OUT/p1/transcript-path.txt"
TR=$(cat "$OUT/p1/transcript-path.txt" 2>/dev/null)
[ -n "${TR:-}" ] && cp "$TR" "$OUT/p1/transcript.jsonl"
tmux -L probe19 list-sessions > "$OUT/p1/sessions.txt" 2>&1 || true

# ---------------- Probe 2: --disallowedTools AskUserQuestion ----------------
ls "$CONFIG"/projects/*/*.jsonl 2>/dev/null > "$OUT/p2/transcripts-before.txt"
tmux -L probe19 new-session -d -s p2 -c "$HOME" "$CLAUDE --disallowedTools AskUserQuestion --setting-sources project"
sleep 8
tmux -L probe19 send-keys -t p2 -l "Use the AskUserQuestion tool to ask me to pick red or blue."
tmux -L probe19 send-keys -t p2 Enter
sleep 18
"$CLAUDE" agents --json > "$OUT/p2/agents-18s.json" 2>&1 || true
sleep 25
tmux -L probe19 capture-pane -p -t p2 -S -4000 > "$OUT/p2/pane.txt"
"$CLAUDE" agents --json > "$OUT/p2/agents-43s.json" 2>&1 || true
ls "$CONFIG"/projects/*/*.jsonl 2>/dev/null > "$OUT/p2/transcripts-after.txt"
comm -13 "$OUT/p2/transcripts-before.txt" "$OUT/p2/transcripts-after.txt" > "$OUT/p2/new-transcripts.txt"
TR=$(head -1 "$OUT/p2/new-transcripts.txt" 2>/dev/null)
[ -n "${TR:-}" ] && cp "$TR" "$OUT/p2/transcript.jsonl"

# ---------------- Probe 3: FileChanged asyncRewake loop risk ----------------
cat > "$OUT/p3/hook.py" <<'PY'
import json, os, sys, time
event, out, bell = sys.argv[1], sys.argv[2], sys.argv[3]
body = sys.stdin.read()
try:
    document = json.loads(body)
except ValueError:
    document = {"raw": body}
with open(os.path.join(out, event + "-input.jsonl"), "a", encoding="utf-8") as log:
    log.write(json.dumps({"time": time.time(), "input": document}) + "\n")
if event in ("session-start", "cwd-changed"):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "watchPaths": [bell]}}))
elif event == "file-changed":
    lines = [line for line in open(bell, encoding="utf-8").read().splitlines() if line.strip()]
    print(lines[-1] if lines else "", file=sys.stderr)
    sys.exit(2)
PY
cat > "$OUT/p3/settings.json" <<JSON
{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"python3 $OUT/p3/hook.py session-start $OUT/p3 $OUT/p3/bell.txt","timeout":10}]}],"FileChanged":[{"hooks":[{"type":"command","command":"python3 $OUT/p3/hook.py file-changed $OUT/p3 $OUT/p3/bell.txt","asyncRewake":true,"timeout":30}]}]}}
JSON
ls "$CONFIG"/projects/*/*.jsonl 2>/dev/null > "$OUT/p3/transcripts-before.txt"
tmux -L probe19 new-session -d -s p3 -c "$HOME" "$CLAUDE --settings $OUT/p3/settings.json --setting-sources project"
sleep 8
tmux -L probe19 send-keys -t p3 -l "Reply with exactly: ready"
tmux -L probe19 send-keys -t p3 Enter
sleep 10
# Phase A: ten distinct bell lines, one a second.
for i in $(seq 10); do echo "probe $i" >> "$OUT/p3/bell.txt"; sleep 1; done
sleep 25
tmux -L probe19 capture-pane -p -t p3 -S -4000 > "$OUT/p3/pane-a.txt"
cp "$OUT/p3/file-changed-input.jsonl" "$OUT/p3/file-changed-a.jsonl" 2>/dev/null || true
# Phase B: the same content written back, five times.
printf 'probe same\n' > "$OUT/p3/bell.txt"
sleep 2
for i in $(seq 5); do printf 'probe same\n' > "$OUT/p3/bell.txt"; sleep 1; done
sleep 20
tmux -L probe19 capture-pane -p -t p3 -S -4000 > "$OUT/p3/pane-b.txt"
ls "$CONFIG"/projects/*/*.jsonl 2>/dev/null > "$OUT/p3/transcripts-after.txt"
comm -13 "$OUT/p3/transcripts-before.txt" "$OUT/p3/transcripts-after.txt" > "$OUT/p3/new-transcripts.txt"
TR=$(head -1 "$OUT/p3/new-transcripts.txt" 2>/dev/null)
[ -n "${TR:-}" ] && cp "$TR" "$OUT/p3/transcript.jsonl"
tmux -L probe19 list-sessions > "$OUT/p3/sessions.txt" 2>&1 || true
echo PROBES_DONE
