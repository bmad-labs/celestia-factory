"""Render one record schema, one examples file and one Markdown doc per kind in 02-factory-records/_catalog.json.

Usage: python3 tools/render_records.py
Sources: 02-factory-records/_catalog.json, _envelope.schema.json, P_*.schema.json, 06-data-modeling/_common.schema.json.
Writes, per kind: <kind>.schema.json, <kind>.examples.json, <kind>.md. Never edit those by hand.

Records are flat (spine Conventions): the kind's fields sit next to the envelope fields. So payload schemas carry no
additionalProperties; each generated record schema closes the object with unevaluatedProperties: false.
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOLDER = ROOT / "02-factory-records"
COMMON = json.loads((ROOT / "06-data-modeling/_common.schema.json").read_text())["$defs"]
ENVELOPE = json.loads((FOLDER / "_envelope.schema.json").read_text())
CATALOG = json.loads((FOLDER / "_catalog.json").read_text())


def type_of(node):
    if "$ref" in node:
        name = node["$ref"].split("/")[-1]
        target = COMMON.get(name, {})
        if "enum" in target:
            return "string", ", ".join(f"`{v}`" for v in target["enum"])
        if "type" in target and target["type"] != "object":
            return f"{target['type']} ({name})", ""
        return name, ""
    if "oneOf" in node:
        parts = [type_of(option) for option in node["oneOf"]]
        return " or ".join(p[0] for p in parts), " ".join(p[1] for p in parts if p[1])
    if "enum" in node:
        return "string", ", ".join(f"`{v}`" for v in node["enum"])
    if "const" in node:
        return "string", f"`{node['const']}`"
    kind = node.get("type", "object")
    if kind == "array":
        return f"array of {type_of(node.get('items', {}))[0]}", ""
    return {"object": "object"}.get(kind, kind), ""


def describe(node):
    if node.get("description"):
        return node["description"]
    if "$ref" in node:
        return COMMON.get(node["$ref"].split("/")[-1], {}).get("description", "")
    return ""


def rows(schema, depth=0, extra_required=()):
    required = set(schema.get("required", [])) | set(extra_required)
    out = []
    for name, node in schema.get("properties", {}).items():
        kind, values = type_of(node)
        desc = describe(node)
        if values:
            desc = f"{desc}. Values: {values}" if desc else f"Values: {values}"
        out.append((depth, f"`{name}`", kind, "Yes" if name in required else "No", desc))
        if "properties" in node:
            out += rows(node, depth + 1)
        if "properties" in node.get("items", {}):
            out += rows(node["items"], depth + 1)
    return out


def table(items):
    levels = max(depth for depth, *_ in items) + 1
    lines = ["| Field |" + " |" * (levels - 1) + " Type | Required | Description |",
             "|" + " --- |" * (levels + 3)]
    for depth, name, kind, req, desc in items:
        cells = [""] * levels
        cells[depth] = name
        lines.append("| " + " | ".join(cells) + f" | {kind} | {req} | {desc} |")
    return lines


def record_schema(entry):
    kind_part = {"properties": {"kind": {"const": entry["kind"]}}}
    if entry.get("dataRequired"):
        kind_part["required"] = entry["dataRequired"]
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"{entry['kind']}.schema.json",
        "title": f"{entry['kind']} — {entry['name']}",
        "allOf": [{"$ref": "_envelope.schema.json"}, {"$ref": f"{entry['schema']}.schema.json"}, kind_part],
        "unevaluatedProperties": False,
    }


def conditions(payload):
    out = []
    for rule in payload.get("allOf", []):
        tests = []
        for field, test in rule["if"]["properties"].items():
            values = test["enum"] if "enum" in test else [test["const"]]
            tests.append(f"`{field}` is " + " or ".join(f"`{v}`" for v in values))
        needed = ", ".join(f"`{f}`" for f in rule["then"]["required"])
        out.append(f"- When {' and '.join(tests)}: {needed} required.")
    return out


def markdown(entry):
    payload = json.loads((FOLDER / f"{entry['schema']}.schema.json").read_text())
    lines = [
        f"# `{entry['kind']}` — {entry['name']}", "",
        "| Item | Value |", "| --- | --- |",
        f"| Kind | `{entry['kind']}` |",
        f"| File | `.factory/{entry['path']}` |",
        f"| Class | {entry['class']} |",
        f"| Writer | {entry['writer']} |",
        f"| Module | `{entry['module']}` |",
        f"| Schema | [`{entry['schema']}`]({entry['schema']}.schema.json); record schema [`{entry['kind']}.schema.json`]({entry['kind']}.schema.json) |",
        f"| Written when | {entry['when']} |",
        f"| Read by | {entry['readers']} |",
        f"| Requirements | {entry['requirements']} |",
        "", "## Fields", "",
    ]
    items = [(0, "**Envelope**", "", "", "[`_envelope.schema.json`](_envelope.schema.json)")]
    items += rows(ENVELOPE)
    items += [(0, f"**{entry['schema']}**", "", "", payload.get("description", ""))]
    items += rows(payload, 0, entry.get("dataRequired", []))
    lines += table(items)
    extra = conditions(payload)
    if extra:
        lines += ["", "Conditional rules:", ""] + extra
    lines += ["", "## Errors", "", "| Case | Handling | Code |", "| --- | --- | --- |"]
    lines += [f"| {case} | {handling} | {code} |" for case, handling, code in entry["errors"]]
    lines += ["", "## Examples", ""]
    for example in entry["examples"]:
        lines += [f"### {example['title']}", "", "```json", json.dumps(example["message"], indent=2, ensure_ascii=False), "```", ""]
    return "\n".join(lines)


for entry in CATALOG:
    kind = entry["kind"]
    (FOLDER / f"{kind}.schema.json").write_text(json.dumps(record_schema(entry), indent=2) + "\n")
    (FOLDER / f"{kind}.examples.json").write_text(
        json.dumps([example["message"] for example in entry["examples"]], indent=2, ensure_ascii=False) + "\n")
    (FOLDER / f"{kind}.md").write_text(markdown(entry))
readme = (FOLDER / "README.md").read_text()
start, end = "<!-- index:start -->", "<!-- index:end -->"
index = ["| Kind | Name | File (in `.factory/`) | Writer | Schema | Doc |", "| --- | --- | --- | --- | --- | --- |"]
index += [f"| `{e['kind']}` | {e['name']} | `{e['path'].split(' ')[0]}` | {e['writer']} | `{e['schema']}` | [{e['kind']}]({e['kind']}.md) |"
          for e in CATALOG]
head, rest = readme.split(start)
readme = head + start + "\n" + "\n".join(index) + "\n" + end + rest.split(end)[1]
(FOLDER / "README.md").write_text(readme)
print("rendered", len(CATALOG))
