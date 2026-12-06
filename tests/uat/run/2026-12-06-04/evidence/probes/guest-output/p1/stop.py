import json, os, sys, time
body = sys.stdin.read()
try:
    document = json.loads(body)
except ValueError:
    document = {"raw": body}
with open(os.environ["P1_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"time": time.time(), "input": document}) + "\n")
print('{"decision":"block","reason":"PROBE: say BLOCKED and stop"}')
