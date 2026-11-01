"""The gap in seconds between the two `gh` calls of a log extract."""

import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    records = [json.loads(line) for line in handle if line.strip()]
print(f"{records[1]['time'] - records[0]['time']:.2f}")
