"""A stand-in inbox socket: it records every line a session's `$CLAUDE_CODE_MESSAGING_SOCKET` receives.

Usage: python3 socket-listener.py <socket path> <evidence file>
"""

import socket
import sys
from pathlib import Path

path, evidence = Path(sys.argv[1]), Path(sys.argv[2])
if path.exists():
    path.unlink()
evidence.write_text("", encoding="utf-8")
listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
listener.bind(str(path))
listener.listen(4)
print("listening", path, flush=True)
while True:
    connection, _ = listener.accept()
    with connection:
        data = b""
        while b"\n" not in data:
            chunk = connection.recv(65536)
            if not chunk:
                break
            data += chunk
        with evidence.open("a", encoding="utf-8") as sink:
            sink.write(data.decode("utf-8", "replace").strip() + "\n")
