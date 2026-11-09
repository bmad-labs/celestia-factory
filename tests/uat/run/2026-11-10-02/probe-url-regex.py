#!/usr/bin/env python3
"""Read the stand-in's PTY output once and match both regexes against it.

Proves the D1 fix is falsifiable: `\\S*` runs across the OSC-8 BEL into the duplicate URL, the shipped
class stops at the first control character.
"""
import os
import pty
import re
import select
import subprocess
import time

URL = "https://claude.com/cai/oauth/authorize?code=true&client_id=cfuat-standin&state=cfuat-standin"
OLD = re.compile(r"https://claude\.com/cai/oauth/authorize\S*")
NEW = re.compile(r"https://claude\.com/cai/oauth/authorize[^\s\x00-\x1f]*")

master, slave = pty.openpty()
process = subprocess.Popen(
    ["/tmp/cfuat-19/tools/claude/2.1.308/claude", "auth", "login"],
    stdin=slave,
    stdout=slave,
    stderr=slave,
    start_new_session=True,
)
os.close(slave)
text = ""
deadline = time.monotonic() + 15
while time.monotonic() < deadline:
    ready, _written, _failed = select.select([master], [], [], 0.2)
    if not ready:
        continue
    chunk = os.read(master, 4096)
    if not chunk:
        break
    text += chunk.decode("utf-8", "replace")
    if NEW.search(text) is not None:
        break
os.close(master)
process.kill()
process.wait()

for name, pattern in (("old_\\S*", OLD), ("new_control_stop", NEW)):
    match = pattern.search(text)
    value = match.group(0) if match else None
    print(f"{name}: length={len(value) if value else 0} copies={value.count('https://claude.com') if value else 0} "
          f"control_bytes={[hex(ord(c)) for c in value if ord(c) < 0x20 or ord(c) == 0x7f] if value else []}")
    print(f"{name}_equals_clean_url={value == URL}")
has_esc = "\x1b" in text
has_bel = "\x07" in text
print(f"expected_url={URL!r}")
print(f"pty_output_contains_esc={has_esc} pty_output_contains_bel={has_bel}")
