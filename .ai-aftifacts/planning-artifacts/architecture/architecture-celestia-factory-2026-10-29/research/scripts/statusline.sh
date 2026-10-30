#!/bin/bash
# Dump status-line JSON input, one line per call, with a UTC timestamp.
exec python3 -c '
import sys,json,datetime
raw=sys.stdin.read()
ts=datetime.datetime.now(datetime.timezone.utc).isoformat()
with open("/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-celestia-factory/315ce485-3701-4a11-99e6-d23de20d8995/scratchpad/exp-cost/out/statusline.jsonl","a") as f:
    f.write(json.dumps({"ts":ts,"raw":raw})+"\n")
try:
    d=json.loads(raw); print("cost=%s" % d.get("cost",{}).get("total_cost_usd"))
except Exception: print("cost=?")
'
