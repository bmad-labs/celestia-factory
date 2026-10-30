"""Check 06-data-modeling: TOML and YAML examples against their schemas, plus negative tests for every example.

Usage: uv run --with jsonschema --with referencing --with rfc3339-validator --with ruamel.yaml python tools/check_data.py
1. Each <name>.example.toml / <name>.example.yaml is parsed with tomllib / ruamel.yaml and validated against
   <name>.schema.json (the JSON examples are covered by the skill's validate_json.py).
2. For every example (JSON, TOML, YAML), dropping each required top-level field, or adding an unknown one, must fail.
Exit 1 on any problem.
"""
import copy
import json
import pathlib
import sys
import tomllib

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from ruamel.yaml import YAML

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOLDER = ROOT / "06-data-modeling"
resources = {}
for f in ROOT.rglob("*.schema.json"):
    doc = json.loads(f.read_text())
    doc["$id"] = f.resolve().as_uri()
    resources[doc["$id"]] = Resource.from_contents(doc)
registry = Registry().with_resources(resources.items())


def load(path):
    if path.suffix == ".toml":
        return tomllib.loads(path.read_text())
    if path.suffix == ".yaml":
        return json.loads(json.dumps(YAML(typ="safe").load(path.read_text()), default=str))
    return json.loads(path.read_text())


problems, negatives = [], 0
for example in sorted(FOLDER.glob("*.example.*")):
    stem = example.name.split(".example.")[0]
    schema = resources[(FOLDER / f"{stem}.schema.json").resolve().as_uri()].contents
    v = Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())
    doc = load(example)
    if example.suffix != ".json":
        for err in v.iter_errors(doc):
            problems.append(f"{example.name} {list(err.absolute_path)}: {err.message[:160]}")
    cases = [{k: x for k, x in doc.items() if k != field} for field in schema.get("required", [])]
    cases.append({**copy.deepcopy(doc), "surprise": 1})
    for case in cases:
        negatives += 1
        if v.is_valid(case):
            problems.append(f"NOT REJECTED {example.name}: {sorted(set(doc) ^ set(case))}")
for p in problems:
    print(p)
print(f"examples {len(list(FOLDER.glob('*.example.*')))}, negative cases {negatives}, problems {len(problems)}")
sys.exit(1 if problems else 0)
