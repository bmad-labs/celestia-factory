# Runner control socket — transport rules

The only way into the runner (D2). Methods: [`rpc/openrpc.json`](rpc/openrpc.json); one doc per method under
[`rpc/`](rpc/); index in [`README.md`](README.md).

| Item | Rule |
| --- | --- |
| Address | Unix socket `~/.celestia/<repo>/registry/runner.sock`, mode `0600`, created by the runner app at start |
| Framing | JSON-RPC 2.0, one JSON object per line (`\n`), UTF-8. One request per connection; the server answers and closes |
| Params | By name (`params` is an object) |
| Result | Every Factory outcome travels in `result` as the [`_response.schema.json`](_response.schema.json) object. JSON-RPC `error` only for protocol faults: `-32700` parse error, `-32600` invalid request, `-32601` unknown method |
| Callers | `celestia` CLI: the User (`control.*`) and Agents (`agent.*`); hook scripts (`hook.*`). Caller binding by the peer's process tree: [`README.md`](README.md) "Identity and response shape" |
| Time limits | Client connect 1 s, answer 30 s. Every method answers within that time; GitHub writes (`agent.pr.open`, `agent.review.verdict`) take seconds; long work (`merge`, `grade`, `lab-create`) answers `accepted` and reports through a record and an inbox item |
| Concurrency | The server serves calls concurrently on one event loop; record appends take the file lock; privileged actions run one at a time (AD-16) |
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
