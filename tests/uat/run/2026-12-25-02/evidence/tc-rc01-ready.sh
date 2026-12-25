# One new commit on PR 51 that is ready for a real verdict: the seeded approval goes, the validated SHA comes.
SHA=$("$HARNESS/seed-silver.sh" plain "$1")
rm "$FACTORY_HOME/gate/state/.factory/reviews/51/$SHA.json"
python3 - "$FACTORY_HOME/gate/state/.factory/runs/5-8/state.jsonl" "$SHA" <<'PY'
import json, sys
path, sha = sys.argv[1:]
rows = open(path, encoding="utf-8").read().splitlines()
last = json.loads(rows.pop())
first = {**last, "id": last["id"][:-1] + "0", "request_id": f"seed:validating:{sha[:12]}", "agent": "lab-1-validator", "from": "building", "to": "validating"}
open(path, "w", encoding="utf-8").write("\n".join([*rows, json.dumps(first), json.dumps(last)]) + "\n")
PY
echo "$SHA"
