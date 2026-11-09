#!/usr/bin/env python3
"""Per-run facts straight from the PO transcript and the skills the PO and the product hold."""
import json
import sys
from collections import Counter
from pathlib import Path

transcript = Path(sys.argv[1])
rows = [json.loads(line) for line in transcript.read_text().splitlines() if line.strip()]
models = Counter(
    row["message"]["model"]
    for row in rows
    if row.get("type") == "assistant" and isinstance(row.get("message"), dict) and row["message"].get("model")
)
print("transcript-rows", len(rows))
print("assistant-model-rows", dict(models))
print("error-rows", sum(1 for row in rows if row.get("type") == "error"))
print("user-wake-rows", [row["timestamp"] for row in rows if row.get("type") == "user" and "factory-wake" in json.dumps(row)])
