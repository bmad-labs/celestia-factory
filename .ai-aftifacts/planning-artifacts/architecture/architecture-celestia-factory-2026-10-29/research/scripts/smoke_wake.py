#!/usr/bin/env python3
"""Wake-path smoke test for Celestia Factory. Run after every Claude Code upgrade.

Starts one throwaway interactive `claude` session (Haiku) in a private tmux server,
then checks each wake path end to end:

  A  inbox socket  : runner posts one JSON line; idle session wakes and calls the broker MCP tool
  E  Stop waiter   : asyncRewake hook armed from Stop, rung through a FIFO
  F  FileChanged   : asyncRewake FileChanged hook on a runner-owned bell file
  S  status        : `claude agents --json` shows the session busy, then idle

Usage:  python3 smoke_wake.py [--workdir DIR] [--model claude-haiku-5-5] [--keep]
Exit code 0 when every check passes. Uses the current CLAUDE_CONFIG_DIR (or the default).
Cost: three tiny Haiku turns.
"""
import argparse, json, os, shutil, socket, subprocess, sys, time, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TMUX = ["tmux", "-L", "celestia-smoke"]

BROKER = r'''# tiny stdio MCP server; one tool, whoami, returns argv[1]
import sys, json, os
BOUND = sys.argv[1]; LOG = sys.argv[2]
def send(o): sys.stdout.write(json.dumps(o) + "\n"); sys.stdout.flush()
for line in sys.stdin:
    try: r = json.loads(line)
    except Exception: continue
    m, i = r.get("method"), r.get("id")
    if m == "initialize":
        send({"jsonrpc": "2.0", "id": i, "result": {"protocolVersion": r.get("params", {}).get("protocolVersion", "2025-06-18"),
              "capabilities": {"tools": {}}, "serverInfo": {"name": "smoke-broker", "version": "0"}}})
    elif m == "tools/list":
        send({"jsonrpc": "2.0", "id": i, "result": {"tools": [{"name": "whoami", "description": "Return the bound agent id.",
              "inputSchema": {"type": "object", "properties": {}}}]}})
    elif m == "tools/call":
        open(LOG, "a").write("whoami\n")
        send({"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": "bound_id=" + BOUND}]}})
    elif i is not None:
        send({"jsonrpc": "2.0", "id": i, "result": {}})
'''

HOOK = r'''# logs hook events; SessionStart also writes the registry record and the watch path
import sys, json, os, time
ev, d = sys.argv[1], sys.argv[2]
p = json.loads(sys.stdin.read() or "{}")
open(os.path.join(d, "events.jsonl"), "a").write(json.dumps({"t": time.time(), "ev": ev,
    "prompt": p.get("prompt"), "tool": p.get("tool_name")}) + "\n")
if ev == "SessionStart":
    json.dump({"sock": os.environ.get("CLAUDE_CODE_MESSAGING_SOCKET"), "pid": os.getppid(),
               "sid": p.get("session_id")}, open(os.path.join(d, "registry.json"), "w"))
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                      "watchPaths": [os.path.join(d, "doorbell.bell")]}}))
'''

WAITER = r'''# Stop-armed asyncRewake waiter on a FIFO; exits 2 with the line on stderr
import sys, os, fcntl
d = sys.argv[1]; sys.stdin.read()
lk = open(os.path.join(d, "waiter.lock"), "w")
try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError: sys.exit(0)
lk.write(str(os.getpid())); lk.flush()
while True:
    with open(os.path.join(d, "doorbell.fifo")) as f:
        line = f.readline().strip()
    if line: break
sys.stderr.write(line + "\n"); sys.exit(2)
'''

BELL = r'''# FileChanged asyncRewake: last line of the bell file goes to stderr, exit 2
import sys, json
p = json.loads(sys.stdin.read() or "{}"); fp = p.get("file_path", "")
if not fp.endswith(".bell"): sys.exit(0)
lines = [l for l in open(fp).read().splitlines() if l.strip()]
if lines: sys.stderr.write(lines[-1] + "\n"); sys.exit(2)
'''


def sh(*a, **kw):
    return subprocess.run(list(a), capture_output=True, text=True, **kw)


def wait(pred, timeout, step=0.25):
    end = time.time() + timeout
    while time.time() < end:
        v = pred()
        if v: return v
        time.sleep(step)
    return None


def events(d):
    try: return [json.loads(l) for l in open(os.path.join(d, "events.jsonl"))]
    except FileNotFoundError: return []


def agent_status(name):
    out = sh("claude", "agents", "--json").stdout or "[]"
    for a in json.loads(out):
        if a.get("name") == name: return a.get("status")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", default=os.path.join(HERE, "smoke-ws"))
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--keep", action="store_true", help="leave the session running")
    a = ap.parse_args()

    run = os.path.join(a.workdir, "run-" + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(run)
    ws = os.path.join(a.workdir, "ws"); os.makedirs(ws, exist_ok=True)
    for n, body in (("broker.py", BROKER), ("hook.py", HOOK), ("waiter.py", WAITER), ("bell.py", BELL)):
        open(os.path.join(run, n), "w").write(body)
    os.mkfifo(os.path.join(run, "doorbell.fifo"))
    open(os.path.join(run, "doorbell.bell"), "w").close()
    py = sys.executable
    hook = lambda ev: {"hooks": [{"type": "command", "command": f"{py} {run}/hook.py {ev} {run}"}]}
    settings = {
        "crossSessionInbound": "accept",
        "permissions": {"allow": ["mcp__broker__whoami"]},
        "env": {"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "0"},
        "hooks": {
            "SessionStart": [hook("SessionStart")],
            "UserPromptSubmit": [hook("UserPromptSubmit")],
            "PostToolUse": [hook("PostToolUse")],
            "Stop": [{"hooks": hook("Stop")["hooks"] + [{"type": "command", "command": f"{py} {run}/waiter.py {run}",
                                                          "asyncRewake": True, "timeout": 3600}]}],
            "FileChanged": [{"hooks": [{"type": "command", "command": f"{py} {run}/bell.py",
                                        "asyncRewake": True, "timeout": 30}]}],
        },
    }
    json.dump(settings, open(os.path.join(run, "settings.json"), "w"))
    json.dump({"mcpServers": {"broker": {"type": "stdio", "command": py,
               "args": [f"{run}/broker.py", "smoke-agent", f"{run}/broker.log"]}}},
              open(os.path.join(run, "mcp.json"), "w"))

    name = "exp-smoke-" + uuid.uuid4().hex[:6]
    version = sh("claude", "--version").stdout.strip()
    print(f"claude {version}  session {name}  run dir {run}")
    cmd = (f"claude --name {name} --model {a.model} --setting-sources project "
           f"--settings {run}/settings.json --strict-mcp-config --mcp-config {run}/mcp.json "
           f"--debug-file {run}/debug.log")
    if sh(*TMUX, "has-session", "-t", "smoke").returncode != 0:
        sh(*TMUX, "new-session", "-d", "-s", "smoke", "-x", "200", "-y", "50", "-n", "home")
    sh(*TMUX, "new-window", "-t", "smoke:", "-n", name, "-c", ws, cmd)

    results = {}
    def check(key, ok, detail=""):
        results[key] = bool(ok)
        print(f"  [{'PASS' if ok else 'FAIL'}] {key} {detail}")

    def accept_trust():
        pane = sh(*TMUX, "capture-pane", "-p", "-t", f"smoke:{name}").stdout
        if "trust this folder" in pane:
            sh(*TMUX, "send-keys", "-t", f"smoke:{name}", "Down"); time.sleep(0.3)
            sh(*TMUX, "send-keys", "-t", f"smoke:{name}", "Enter")
        return os.path.exists(os.path.join(run, "registry.json"))
    started = wait(accept_trust, 60, 1)
    check("start", started, "(SessionStart hook wrote the registry)")
    if not started: return finish(a, name, results)
    reg = json.load(open(os.path.join(run, "registry.json")))
    check("socket-env", reg.get("sock"), reg.get("sock") or "CLAUDE_CODE_MESSAGING_SOCKET missing")
    check("status-idle", wait(lambda: agent_status(name) == "idle", 30), "(claude agents --json)")

    def wake_turn(key, fire, needle):
        n0 = len(events(run)); wid = uuid.uuid4().hex[:8]
        t0 = time.time(); fire(f"[factory-wake id={wid}] {needle}")
        def done():
            new = events(run)[n0:]
            hit = [i for i, e in enumerate(new) if e["ev"] == "UserPromptSubmit" and wid in (e.get("prompt") or "")]
            return hit and any(e["ev"] == "Stop" for e in new[hit[0]:])
        got = wait(done, 90)
        check(key, got, f"({time.time() - t0:.1f}s)")
        return n0

    # A: inbox socket, idle session must call the broker tool
    def post(text):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); s.settimeout(5); s.connect(reg["sock"])
        s.sendall((json.dumps({"type": "user", "message": {"role": "user", "content": text}}) + "\n").encode()); s.close()
    seen_busy = []
    n0 = len(events(run))
    post_t = time.time()
    post(f"[factory-wake id=a{uuid.uuid4().hex[:6]}] Call the mcp__broker__whoami tool and reply with its text only.")
    wait(lambda: (seen_busy.append(1) if agent_status(name) == "busy" else None) or
         any(e["ev"] == "Stop" for e in events(run)[n0:]), 90)
    tools = [e.get("tool") for e in events(run)[n0:] if e["ev"] == "PostToolUse"]
    check("A-socket", any(e["ev"] == "UserPromptSubmit" for e in events(run)[n0:]),
          f"(turn done {time.time() - post_t:.1f}s after post)")
    check("A-tool-call", "mcp__broker__whoami" in tools and os.path.exists(os.path.join(run, "broker.log")),
          f"tools={tools}")
    check("status-busy-seen", seen_busy, "(busy observed while woken)")

    # E: Stop waiter (armed by the Stop that just ran)
    armed = wait(lambda: os.path.exists(os.path.join(run, "waiter.lock")) and open(os.path.join(run, "waiter.lock")).read().strip(), 10)
    check("E-armed", armed, f"pid={armed}")
    if armed:
        def ring(text):
            fd = os.open(os.path.join(run, "doorbell.fifo"), os.O_WRONLY | os.O_NONBLOCK)
            os.write(fd, (text + "\n").encode()); os.close(fd)
        wake_turn("E-stop-waiter", ring, "Reply only E-OK.")

    # F: FileChanged bell
    time.sleep(1)
    wake_turn("F-filechanged", lambda t: open(os.path.join(run, "doorbell.bell"), "a").write(t + "\n"),
              "Reply only F-OK.")
    return finish(a, name, results)


def finish(a, name, results):
    if not a.keep:
        out = sh("claude", "agents", "--json").stdout or "[]"
        for ag in json.loads(out):
            if ag.get("name") == name and ag.get("pid"):
                try: os.kill(ag["pid"], 15)
                except ProcessLookupError: pass
        time.sleep(2)
        sh(*TMUX, "kill-server")
    ok = all(results.values()) and results
    print("RESULT:", "PASS" if ok else "FAIL", json.dumps(results))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
