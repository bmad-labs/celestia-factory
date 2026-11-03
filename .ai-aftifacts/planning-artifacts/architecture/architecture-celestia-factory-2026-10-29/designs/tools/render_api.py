"""Render 03-ingress-api from its source, _api.json.

Usage: python3 tools/render_api.py
Sources: 03-ingress-api/_api.json, _response.schema.json, 06-data-modeling/_common.schema.json,
01-project-structure/error-codes.md (names of codes).
Writes:
  rpc/openrpc.json                  OpenRPC 1.3 document of the runner control socket (agent.*, control.*, hook.*)
  rpc/<method>.schema.json          exchange schema: {request, response}, response limited to the method's error codes
  rpc/<method>.examples.json        the catalog examples
  rpc/<method>.md                   the readable doc
  README.md index, agent-commands.md Role table    between <!-- index:start --> and <!-- index:end -->
In _api.json, {"$ref": "common:<name>"} points to a $defs entry of _common.schema.json.
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOLDER = ROOT / "03-ingress-api"
OUT = FOLDER / "rpc"
COMMON = json.loads((ROOT / "06-data-modeling/_common.schema.json").read_text())["$defs"]
API = json.loads((FOLDER / "_api.json").read_text())
CODES = {m.group(2): (m.group(1), m.group(3)) for m in re.finditer(
    r"^\| (\w+) \| (CF\d{3}) \| `(\w+)` \|", (ROOT / "01-project-structure/error-codes.md").read_text(), re.M)}
ROLES = ["po", "architect", "delivery-manager", "review-lead", "operations-director", "dev", "validator"]


def walk(node, fn):
    if isinstance(node, dict):
        if "$ref" in node and node["$ref"].startswith("common:"):
            return fn(node)
        return {k: walk(v, fn) for k, v in node.items()}
    if isinstance(node, list):
        return [walk(v, fn) for v in node]
    return node


def ref_to(prefix):
    def fn(node):
        out = {"$ref": prefix + node["$ref"].split(":", 1)[1]}
        if "description" in node:
            out["description"] = node["description"]
        return out
    return fn


FILE_REF = ref_to("../../06-data-modeling/_common.schema.json#/$defs/")
COMPONENT_REF = ref_to("#/components/schemas/")


def exchange_schema(item):
    codes = [code for code, _ in item["errors"]]
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"{item['name']}.schema.json",
        "title": f"{item['name']} — request and result",
        "type": "object", "required": ["request", "response"], "additionalProperties": False,
        "if": {"properties": {"response": {"properties": {"status": {"const": "invalid"}}}}},
        "then": {"properties": {"request": {"type": "object"}}},
        "else": {"properties": {"request": walk(item["input"], FILE_REF)}},
        "properties": {
            "request": {"type": "object", "description": "Checked strictly unless the result is invalid (an example of bad input)"},
            "response": {"oneOf": [
                {"allOf": [{"$ref": "../_response.schema.json#/$defs/success"},
                           {"properties": {"data": walk(item["output"], FILE_REF)}}]},
                {"allOf": [{"$ref": "../_response.schema.json#/$defs/failure"},
                           {"properties": {"code": {"enum": codes}}}]},
            ]},
        },
    }


def result_schema(item):
    return {"type": "object", "required": ["status", "code", "message"],
            "properties": {"status": {"enum": ["ok", "invalid", "refused", "failed"]},
                           "code": {"type": "string", "pattern": "^CF[0-9]{3}$"},
                           "message": {"type": "string"}, "data": walk(item["output"], COMPONENT_REF)}}


def type_of(node):
    if "$ref" in node:
        name = node["$ref"].split(":", 1)[1]
        target = COMMON[name]
        if "enum" in target:
            return "string", ", ".join(f"`{v}`" for v in target["enum"])
        return f"{target.get('type', 'object')} ({name})", ""
    if "oneOf" in node:
        parts = [type_of(x) for x in node["oneOf"]]
        return " or ".join(p[0] for p in parts), " ".join(p[1] for p in parts if p[1])
    if "enum" in node:
        return "string", ", ".join(f"`{v}`" for v in node["enum"])
    if "const" in node:
        return "boolean" if isinstance(node["const"], bool) else "string", f"`{json.dumps(node['const'])}`"
    kind = node.get("type", "object")
    if kind == "array":
        return f"array of {type_of(node.get('items', {}))[0]}", ""
    return kind, ""


def describe(node):
    if node.get("description"):
        return node["description"]
    if "$ref" in node:
        return COMMON[node["$ref"].split(":", 1)[1]].get("description", "")
    return ""


def rows(schema, depth=0):
    out = []
    required = set(schema.get("required", []))
    for name, node in schema.get("properties", {}).items():
        kind, values = type_of(node)
        desc = describe(node)
        if values:
            desc = f"{desc}. Values: {values}" if desc else f"Values: {values}"
        out.append((depth, f"`{name}`", kind, "Yes" if name in required else "No", desc))
        child = node if "properties" in node else node.get("items", {})
        if isinstance(child, dict) and "properties" in child:
            out += rows(child, depth + 1)
    return out


def table(items, empty):
    if not items:
        return [empty]
    levels = max(d for d, *_ in items) + 1
    lines = ["| Field |" + " |" * (levels - 1) + " Type | Required | Description |", "|" + " --- |" * (levels + 3)]
    for depth, name, kind, req, desc in items:
        cells = [""] * levels
        cells[depth] = name
        lines.append("| " + " | ".join(cells) + f" | {kind} | {req} | {desc} |")
    return lines


def conditions(schema):
    out = []
    for rule in schema.get("allOf", []):
        tests = []
        for field, test in rule["if"]["properties"].items():
            values = test["enum"] if "enum" in test else [test["const"]]
            tests.append(f"`{field}` is " + " or ".join(f"`{v}`" for v in values))
        if absent := rule["if"].get("not", {}).get("required"):
            tests.append(" and ".join(f"`{field}` is absent" for field in absent))
        out.append(f"- When {' and '.join(tests)}: " + ", ".join(f"`{f}`" for f in rule["then"]["required"]) + " required.")
    for variant in schema.get("oneOf", []):
        if "properties" not in variant:
            out.append("- Give exactly one of these sets: " + ", ".join(f"`{f}`" for f in variant["required"]) + ".")
    return out


def callers_text(item):
    if item["callers"] == ROLES:
        return "every Role"
    return ", ".join(f"`{c}`" for c in item["callers"])


def markdown(item):
    command = item.get("command")
    lines = [f"# `{item['name']}`", "", "| Item | Value |", "| --- | --- |", f"| Method | `{item['name']}` |"]
    if command:
        lines.append(f"| Command | `{command}` (JSON on stdin; `{command} --help` prints this contract) |")
    lines += [f"| Description | {item['description']} |",
              f"| Group | {item['group']} |",
              f"| Called by | {callers_text(item)} |",
              f"| Handled by | `{item['module']}` · `{item['controller']}` → `{item['useCase']}` |",
              f"| Protocol file | [`openrpc.json`](openrpc.json) `{item['name']}` |",
              f"| Schema | [`{item['name']}.schema.json`]({item['name']}.schema.json) |",
              f"| Requirements | {item['requirements']} |", "", "## Request", ""]
    inp = item["input"]
    if "oneOf" in inp and "properties" not in inp:
        for n, variant in enumerate(inp["oneOf"], 1):
            lines += [f"Variant {n}:", ""] + table(rows(variant), "No fields.") + [""] + conditions(variant) + [""]
    else:
        lines += table(rows(inp), "No fields.")
        extra = conditions(inp)
        if extra:
            lines += ["", "Conditional rules:", ""] + extra
    lines += ["", "## Result", "", "Shape: [`_response.schema.json`](../_response.schema.json). `data` on success:", ""]
    lines += table(rows(item["output"]), "`data` is an empty object.")
    lines += ["", "## Errors", "", "In the order the handler checks them.", "",
              "| Status | Code | Name | When |", "| --- | --- | --- | --- |"]
    for code, when in item["errors"]:
        status, name = CODES[code]
        lines.append(f"| {status} | {code} | `{name}` | {when} |")
    lines += ["", "## Examples", ""]
    for ex in item["examples"]:
        lines += [f"### {ex['title']}", ""]
        if command:
            lines += ["**Command**", "", "```sh", f"{command} <<'JSON'", json.dumps(ex["request"], ensure_ascii=False), "JSON", "```", ""]
        lines += ["**On the socket**", "", "```json",
                  json.dumps({"jsonrpc": "2.0", "id": 7, "method": item["name"], "params": ex["request"]}, ensure_ascii=False),
                  "```", "", "**Result** (stdout, and the JSON-RPC `result`)", "", "```json",
                  json.dumps(ex["response"], indent=2, ensure_ascii=False), "```", ""]
    return "\n".join(lines)


def splice(path, body):
    text = path.read_text()
    start, end = "<!-- index:start -->", "<!-- index:end -->"
    head, rest = text.split(start)
    path.write_text(head + start + "\n" + "\n".join(body) + "\n" + end + rest.split(end)[1])


OUT.mkdir(exist_ok=True)
methods = []
for item in API:
    (OUT / f"{item['name']}.schema.json").write_text(json.dumps(exchange_schema(item), indent=2, ensure_ascii=False) + "\n")
    (OUT / f"{item['name']}.examples.json").write_text(json.dumps(
        [{"request": e["request"], "response": e["response"]} for e in item["examples"]], indent=2, ensure_ascii=False) + "\n")
    (OUT / f"{item['name']}.md").write_text(markdown(item))
    params = [{"name": k, "required": k in item["input"].get("required", []), "schema": walk(v, COMPONENT_REF)}
              for k, v in item["input"].get("properties", {}).items()]
    if "oneOf" in item["input"] and "properties" not in item["input"]:
        names = {}
        for variant in item["input"]["oneOf"]:
            names.update(variant["properties"])
        params = [{"name": k, "required": False, "schema": walk(v, COMPONENT_REF)} for k, v in names.items()]
    methods.append({"name": item["name"], "summary": item["description"], "paramStructure": "by-name",
                    "params": params, "result": {"name": "result", "schema": result_schema(item)}})

(OUT / "openrpc.json").write_text(json.dumps({
    "openrpc": "1.3.2",
    "info": {"title": "Celestia Factory runner control socket", "version": "2.0.0",
             "description": "JSON-RPC 2.0 over the Unix socket ~/.celestia/<repo>/registry/runner.sock, one JSON object per line. agent.* methods are called by the celestia CLI from inside an Agent session; the caller is bound by the socket peer's process tree (AD-2, D20)."},
    "methods": methods,
    "components": {"schemas": COMMON},
}, indent=2, ensure_ascii=False) + "\n")

agent = [t for t in API if t["name"].startswith("agent.")]
index = ["### Agent commands (`agent.*`)", "", "| Command | Method | Group | Called by | Use case | Doc |",
         "| --- | --- | --- | --- | --- | --- |"]
index += [f"| `{t['command']}` | `{t['name']}` | {t['group']} | {callers_text(t)} | `{t['useCase']}` | [doc](rpc/{t['name']}.md) |"
          for t in agent]
for title, prefix in (("User control (`control.*`)", "control."), ("Hook reports (`hook.*`)", "hook.")):
    index += ["", f"### {title}", "", "| Method | Called by | Use case | Doc |", "| --- | --- | --- | --- |"]
    index += [f"| `{t['name']}` | {', '.join(t['callers'])} | `{t['useCase']}` | [doc](rpc/{t['name']}.md) |"
              for t in API if t["name"].startswith(prefix)]
splice(FOLDER / "README.md", index)

per_role = ["| Role | Commands | Count |", "| --- | --- | --- |"]
for role in ROLES:
    names = [t["command"].replace("celestia ", "") for t in agent if role in t["callers"]]
    per_role.append(f"| `{role}` | {', '.join(f'`{n}`' for n in names)} | {len(names)} |")
splice(FOLDER / "agent-commands.md", per_role)
print(f"rendered {len(API)} methods ({len(agent)} agent commands)")
