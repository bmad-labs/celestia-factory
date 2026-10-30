"""Negative tests for 02-factory-records: every broken record must be rejected.

Usage: uv run --with jsonschema --with referencing --with rfc3339-validator python3 tools/check_records_negative.py
For each kind, from its first example: drop each required field (envelope, payload, dataRequired), add an unknown
field, change the kind, and break each conditional rule. Exit 1 if any broken record passes.
"""
import copy
import json
import pathlib
import sys

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOLDER = ROOT / "02-factory-records"
resources = {}
for f in ROOT.rglob("*.schema.json"):
    doc = json.loads(f.read_text())
    doc["$id"] = f.resolve().as_uri()
    resources[doc["$id"]] = Resource.from_contents(doc)
registry = Registry().with_resources(resources.items())
envelope = json.loads((FOLDER / "_envelope.schema.json").read_text())

passed_bad, tried = [], 0
for entry in json.loads((FOLDER / "_catalog.json").read_text()):
    kind = entry["kind"]
    schema = resources[(FOLDER / f"{kind}.schema.json").resolve().as_uri()].contents
    v = Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
    payload = json.loads((FOLDER / f"{entry['schema']}.schema.json").read_text())
    good = entry["examples"][0]["message"]
    cases = []
    for field in envelope["required"] + payload["required"] + entry.get("dataRequired", []):
        bad = copy.deepcopy(good)
        bad.pop(field, None)
        cases.append((f"drop {field}", bad))
    cases.append(("unknown field", {**good, "surprise": 1}))
    cases.append(("wrong kind", {**good, "kind": "diary.journal" if kind != "diary.journal" else "diary.lesson"}))
    for rule in payload.get("allOf", []):
        bad = copy.deepcopy(good)
        for field, test in rule["if"]["properties"].items():
            bad[field] = test["enum"][0] if "enum" in test else test["const"]
        for field in rule["then"]["required"]:
            bad.pop(field, None)
        cases.append(("conditional " + "/".join(rule["then"]["required"]), bad))
    for name, bad in cases:
        tried += 1
        if v.is_valid(bad):
            passed_bad.append(f"{kind}: {name}")

for line in passed_bad:
    print("NOT REJECTED", line)
print(f"negative cases {tried}, wrongly accepted {len(passed_bad)}")
sys.exit(1 if passed_bad else 0)
