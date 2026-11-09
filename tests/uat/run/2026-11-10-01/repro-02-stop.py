#!/usr/bin/env python3
"""Repro of the `celestia login --code` CF999: `stop()` after a verified code."""
import os
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, "/Users/admin/celestia-factory/tests/uat/run/2026-11-10-01/runtime-login")
from celestia.shared.api.impl.claude_auth_api import ClaudeAuthProcessApi  # noqa: E402

root = Path("/tmp/cfuat-19")
state = root / "state"
(state / "logged-in").unlink(missing_ok=True)
os.environ["CFUAT19_STATE"] = str(state)

api = ClaudeAuthProcessApi(root / "tools" / "claude", root / "home" / "claude")
attempt = api.start_login("2.1.308", timedelta(minutes=1))
print(f"url={attempt.url}")
api.submit_code(attempt, "example-code")
print(f"status={api.status('2.1.308')}")
child = attempt.child
print(f"pid={child._process.pid} poll_before_stop={child._process.poll()}")
try:
    api.stop(attempt)
    print("stop=ok")
except OSError as error:
    print(f"stop raised {type(error).__name__} errno={error.errno}: {error}")
print(f"poll_after_stop={child._process.poll()}")
