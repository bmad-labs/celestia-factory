"""Check 03-ingress-api with real schemas and negative tests.

Usage: uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987 python tools/check_api.py
1. rpc/openrpc.json validates against the OpenRPC meta-schema.
2. Negative tests on every exchange schema: drop each required request field, add an unknown field, answer a failure
   with a code the item does not list, answer a failure with data, break each conditional rule.
Exit 1 on any problem.
"""
import copy
import json
import pathlib
import sys

from jsonschema import Draft7Validator, Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOLDER = ROOT / "03-ingress-api"
VENDOR = ROOT / "tools/vendor"
problems = []

# 2. OpenRPC
meta = json.loads((VENDOR / "openrpc-meta.meta.json").read_text())
meta["properties"]["openrpc"] = {"type": "string", "pattern": "^1\\.[0-9]+\\.[0-9]+$"}  # master holds a build placeholder (vendor/README.md)
js_meta = json.loads((VENDOR / "json-schema-tools-meta.meta.json").read_text())
registry = Registry().with_resources([
    ("https://meta.json-schema.tools", DRAFT7.create_resource(js_meta)),
    ("https://meta.json-schema.tools/", DRAFT7.create_resource(js_meta)),
])
openrpc = json.loads((FOLDER / "rpc/openrpc.json").read_text())
for err in Draft7Validator(meta, registry=registry).iter_errors(openrpc):
    problems.append(f"openrpc.json {list(err.absolute_path)}: {err.message[:160]}")

# 2. Negative tests on the exchange schemas
resources = {}
for f in ROOT.rglob("*.schema.json"):
    doc = json.loads(f.read_text())
    doc["$id"] = f.resolve().as_uri()
    resources[doc["$id"]] = Resource.from_contents(doc)
reg = Registry().with_resources(resources.items())
tried = 0
for item in json.loads((FOLDER / "_api.json").read_text()):
    path = (FOLDER / "rpc" / f"{item['name']}.schema.json").resolve().as_uri()
    v = Draft202012Validator(resources[path].contents, registry=reg, format_checker=FormatChecker())
    good = item["examples"][0]
    inp = item["input"]
    variant = inp if "properties" in inp else next(x for x in inp["oneOf"] if all(k in good["request"] for k in x["required"]))
    cases = []
    for field in variant.get("required", []):
        bad = copy.deepcopy(good)
        bad["request"].pop(field, None)
        cases.append((f"drop {field}", bad))
    cases.append(("unknown field", {**good, "request": {**good["request"], "surprise": 1}}))
    unlisted = next(c for c in ("CF999", "CF606", "CF207") if c not in [e[0] for e in item["errors"]])
    cases.append(("unlisted code", {**good, "response": {"status": "refused", "code": unlisted, "message": "x"}}))
    first = item["errors"][0][0]
    cases.append(("failure with data", {**good, "response": {"status": "refused", "code": first, "message": "x", "data": {}}}))
    for rule in variant.get("allOf", []):
        bad = copy.deepcopy(good)
        for field, test in rule["if"]["properties"].items():
            bad["request"][field] = test["enum"][0] if "enum" in test else test["const"]
        for field in rule["then"]["required"]:
            bad["request"].pop(field, None)
        cases.append(("conditional " + "/".join(rule["then"]["required"]), bad))
    for name, bad in cases:
        tried += 1
        if v.is_valid(bad):
            problems.append(f"NOT REJECTED {item['name']}: {name}")

for p in problems:
    print(p)
print(f"methods {len(openrpc['methods'])}, negative cases {tried}, problems {len(problems)}")
sys.exit(1 if problems else 0)
