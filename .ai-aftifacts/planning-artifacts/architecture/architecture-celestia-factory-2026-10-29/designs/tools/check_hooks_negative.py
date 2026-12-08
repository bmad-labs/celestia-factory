"""Negative tests for 05-claude-code-integration/hook-io.schema.json: broken hook answers must be rejected.

Usage: uv run --with jsonschema python tools/check_hooks_negative.py
"""
import copy
import json
import pathlib
import sys

from jsonschema import Draft202012Validator

FOLDER = pathlib.Path(__file__).resolve().parent.parent / "05-claude-code-integration"
validator = Draft202012Validator(json.loads((FOLDER / "hook-io.schema.json").read_text()))
examples = json.loads((FOLDER / "hook-io.examples.json").read_text())
first = {}
for ex in examples:
    first.setdefault((ex["event"], "stdout" in ex), ex)


def broken(event, has_stdout, change):
    case = copy.deepcopy(first[(event, has_stdout)])
    change(case)
    return case


cases = {
    "PreToolUse deny turned into allow": broken("PreToolUse", True, lambda c: c["stdout"]["hookSpecificOutput"].update(permissionDecision="allow")),
    "PreToolUse deny without a CF code": broken("PreToolUse", True, lambda c: c["stdout"]["hookSpecificOutput"].update(permissionDecisionReason="no")),
    "PreToolUse blocks by exit 2 (JSON would be ignored)": broken("PreToolUse", True, lambda c: c.update(exit_code=2)),
    "PermissionRequest with no decision (the prompt reaches the pane)": broken("PermissionRequest", True, lambda c: c.pop("stdout")),
    "PermissionRequest asks the User": broken("PermissionRequest", True, lambda c: c["stdout"]["hookSpecificOutput"].update(decision={"behavior": "ask"})),
    "PermissionRequest deny without a CF code": broken("PermissionRequest", True, lambda c: c["stdout"]["hookSpecificOutput"].update(decision={"behavior": "deny", "message": "no"})),
    "FileChanged exits 0 (no wake)": broken("FileChanged", False, lambda c: c.update(exit_code=0)),
    "FileChanged doorbell with other text": broken("FileChanged", False, lambda c: c.update(stderr="wake up")),
    "SessionStart without watchPaths": broken("SessionStart", True, lambda c: c.pop("stdout")),
    "SessionStart stop without CF207": broken("SessionStart", True, lambda c: c.update(stdout={"continue": False, "stopReason": "no"})),
    "PostToolUse answers a decision": broken("PostToolUse", False, lambda c: c.update(stdout={"decision": "block"})),
    "Stop answers a decision": broken("Stop", False, lambda c: c.update(stdout={"decision": "block"})),
    "PostToolUse note with other text": broken("PostToolUse", True, lambda c: c["stdout"]["hookSpecificOutput"].update(additionalContext="please save")),
    "missing session_id": broken("Stop", False, lambda c: c["input"].pop("session_id")),
}
wrong = [name for name, case in cases.items() if validator.is_valid(case)]
for name in wrong:
    print("NOT REJECTED", name)
print(f"negative cases {len(cases)}, wrongly accepted {len(wrong)}")
sys.exit(1 if wrong else 0)
