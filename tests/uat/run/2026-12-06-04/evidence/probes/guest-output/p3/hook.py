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
