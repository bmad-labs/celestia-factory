"""Validate the example Claude Code settings files against the SchemaStore schema, plus Factory rules.

Usage: uv run --with jsonschema python tools/check_settings.py [file ...]
Default files: 05-claude-code-integration/settings/*.settings.json.
Factory rules on a Role file (one with env.FACTORY_ROLE): disableAllHooks is false; no bypassPermissions; the 9
Factory hook events are present; FileChanged is asyncRewake; the status line refreshes every 30 s; cleanupPeriodDays 30.
Exit 1 on any problem.
"""
import json
import pathlib
import sys

from jsonschema import Draft7Validator

ROOT = pathlib.Path(__file__).resolve().parent.parent
schema = json.loads((ROOT / "tools/vendor/claude-code-settings.meta.json").read_text())
validator = Draft7Validator(schema)
files = [pathlib.Path(a) for a in sys.argv[1:]] or sorted((ROOT / "05-claude-code-integration/settings").glob("*.settings.json"))
EVENTS = ["SessionStart", "CwdChanged", "PreToolUse", "PermissionRequest", "PostToolUse", "Stop", "PreCompact", "StopFailure", "FileChanged"]
problems = []
for f in files:
    doc = json.loads(f.read_text())
    for err in validator.iter_errors(doc):
        problems.append(f"{f.name} {list(err.absolute_path)}: {err.message[:160]}")
    if "FACTORY_ROLE" not in doc.get("env", {}):
        continue
    if doc.get("disableAllHooks") is not False:
        problems.append(f"{f.name}: disableAllHooks must be false (AD-9)")
    if doc.get("permissions", {}).get("defaultMode") == "bypassPermissions":
        problems.append(f"{f.name}: bypassPermissions is never used (AD-15)")
    for event in EVENTS:
        if event not in doc.get("hooks", {}):
            problems.append(f"{f.name}: hook {event} missing")
    bell = doc.get("hooks", {}).get("FileChanged", [{}])[0].get("hooks", [{}])[0]
    if not bell.get("asyncRewake"):
        problems.append(f"{f.name}: FileChanged must be asyncRewake (AD-12)")
    if doc.get("statusLine", {}).get("refreshInterval") != 30:
        problems.append(f"{f.name}: statusLine.refreshInterval must be 30 (AD-13)")
    if doc.get("cleanupPeriodDays") != 30:
        problems.append(f"{f.name}: cleanupPeriodDays must be 30 (AD-1)")
for p in problems:
    print(p)
print(f"files {len(files)}, problems {len(problems)}")
sys.exit(1 if problems else 0)
