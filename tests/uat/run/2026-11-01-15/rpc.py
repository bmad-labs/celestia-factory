"""One raw JSON-RPC call to the runner socket, with the wait the case needs.

The CLI stops after 30 s (`RUNNER_ANSWER_TIMEOUT`); a `gh` timeout answers just after its own 30 s, so the
timeout case reads the runner's own answer here instead.
"""

import json
import socket
import sys

socket_path, method, params, timeout = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), float(sys.argv[4])
with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
    client.settimeout(timeout)
    client.connect(socket_path)
    line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}) + "\n"
    client.sendall(line.encode("utf-8"))
    print(client.recv(1_048_576).decode("utf-8").strip())
