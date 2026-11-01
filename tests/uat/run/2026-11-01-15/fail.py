"""Queue one answer of the stand-in `gh`: a failure it must give before it says yes.

Usage: python3 fail.py '{"match": ["issue", "comment"], "status": 1, "message": "HTTP 401: Bad credentials"}'
"""

import json
import os
import sys

path = os.environ["UAT_GH_STATE"]
with open(path, encoding="utf-8") as handle:
    state = json.load(handle)
state["failures"] = [json.loads(sys.argv[1])]
with open(path, "w", encoding="utf-8") as handle:
    json.dump(state, handle, indent=2)
