# Runner control socket — transport rules

The only way into the runner (D2). Methods: [`rpc/openrpc.json`](rpc/openrpc.json); one doc per method under
[`rpc/`](rpc/); index in [`README.md`](README.md).

| Item | Rule |
| --- | --- |
| Address | Unix socket `~/.celestia/<repo>/registry/runner.sock`, mode `0600`, created by the runner app at start. The path must fit in 103 bytes (macOS `sun_path`); a longer one gives `CF101` in the CLI, and the runner exits 2 |
| Framing | JSON-RPC 2.0, one JSON object per line (`\n`), UTF-8, at most 1 MiB. One request per connection; the server answers and closes. Every request carries an `id` (string or integer); a notification gets `-32600` |
| Params | By name (`params` is an object) |
| Result | Every Factory outcome travels in `result` as the [`_response.schema.json`](_response.schema.json) object. JSON-RPC `error` only for protocol faults: `-32700` parse error, `-32600` invalid request, `-32601` unknown method |
| Callers | `celestia` CLI: the User (`control.*`) and Agents (`agent.*`); hook scripts (`hook.*`). Caller binding by the peer's process tree: [`README.md`](README.md) "Identity and response shape" |
| Binding | The peer pid (`getsockopt(SOL_LOCAL, LOCAL_PEERPID)`) and its parent chain (`ps -A -o pid=,ppid=`). Nearest pid in `registry/sessions.json` → that session's fixed id and Role. No such pid → the User. For a hook report the runner reads the chain when the call arrives, before the call waits for the worker, so it keeps the report of a hook that left. `hook.turn-check` and every other method read the chain on the worker. A peer that exited before binding gets `CF207` for every method. The User on a non-`control.*` method: `CF207`; a session on `control.*`: `CF201` |
| Time limits | Client connect 1 s, answer 30 s. Every method answers within that time; GitHub writes (`agent.pr.open`, `agent.review.verdict`) take seconds; long work (`merge`, `grade`, `lab-create`) answers `accepted` and reports through a record and an inbox item |
| Concurrency | One event loop reads and writes the socket; every controller call, from the socket or a timer, runs on one worker thread, so the stores are used from one thread and a state commit sees no write mid-way. A call waits while a loop entry runs, except a read-only method (`control.status`), which reads files only and runs beside it. Every timer runs first one interval after start, so the first `control.start` never waits behind a clone. Privileged actions run one at a time (AD-16) |
| One runner | The runner holds an exclusive `flock` on `registry/runner.lock` while it serves; a second runner for the same home logs the reason and exits 1, and never removes the live socket |
| Runner down | CLI: prints `CF601` ("the Factory runner is not running") and exits 1; an Agent tries again later. Hook: deny hooks decide locally; report hooks append to `spool/hooks.jsonl`, drained at the next start (D13) |
| Versioning | `info.version` in `openrpc.json`; a breaking change is a Proposal PR that updates runner, CLI and hooks in one locked deploy |

## Method groups

| Group | Methods | Owner modules |
| --- | --- | --- |
| control | `control.start`, `control.status`, `control.pause`, `control.resume`, `control.stop`, `control.hold` | `control` |
| agent | `agent.*`, one per `celestia` command ([`agent-commands.md`](agent-commands.md)) | `memory`, `knowledge`, `talk`, `help`, `story`, `github_writes`, `reading`, `delivery`, `sessions` |
| hook | `hook.session-start`, `hook.message-sent`, `hook.alert`, `hook.stop`, `hook.pre-compact`, `hook.stop-failure` | `sessions`, `observing`, `delivery`, `metering` |

## Example on the wire

```text
→ {"jsonrpc":"2.0","id":1,"method":"control.status","params":{}}
← {"jsonrpc":"2.0","id":1,"result":{"status":"ok","code":"CF000","message":"Done","data":{"state":"running", …}}}
```
