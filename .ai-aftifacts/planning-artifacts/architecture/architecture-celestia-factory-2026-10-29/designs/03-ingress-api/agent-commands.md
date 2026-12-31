# Agent commands — the `celestia` CLI inside a session

Agents call the Factory by running `celestia <command>` in `Bash` (D20). There is no MCP server. Each command is one
JSON-RPC call to the runner control socket ([`runner-socket.md`](runner-socket.md)); the runner executes it. One doc
per command under [`rpc/`](rpc/); index in [`README.md`](README.md).

## How an Agent calls a command

| Item | Rule |
| --- | --- |
| Where | `Bash`, in the Agent's own session. `celestia` is on `PATH` through `~/.celestia/<repo>/bin/` (configuration) |
| Input | One JSON object on stdin (heredoc), exactly the method's `params`. Every field is also a flag: `--<field>` with `_` written as `-` (`celestia records tail --record diary --agent-id lab-1-dev --n 5`). With any flag, stdin is not read. With no flag, stdin is read only when it is ready at once — the CLI waits at most 0.2 s for the first byte and at most 5 s for the whole object; an open stdin with no data is `{}`, because Claude Code gives a command that holds a `<` character anywhere, a heredoc or a quoted `<title>` alike, an open stdin that never closes |
| Output | The [`_response.schema.json`](_response.schema.json) object on stdout, one line of JSON. Exit code `0` ok, `2` invalid, `3` refused, `1` failed |
| Learning a command | `celestia <command> --help` prints its description, input schema and errors, from the same source as these docs. The Role skill lists only the Role's commands (D19), so nothing else costs tokens |
| Identity | None in the input. The runner binds the caller from the socket peer's process tree to its registered `claude` session (AD-2). A process outside any Factory session gets `CF207` |
| Roles | The runner refuses a command not listed for the caller's Role with `CF201`. Table below |
| Writes | Every write command takes `request_id`. Retry after a cut call with the same `request_id`: the runner returns the first result (`CF104` if the input differs) |
| Long actions | `celestia request <action>` and `celestia board status` answer `accepted`; the outcome arrives as an inbox item |
| Size | Output stays under 25,000 tokens; read commands page with `n` / `limit`; `celestia session-log` writes slice files and returns their paths |
| Holdouts | The runner refuses any path or ref under the holdout folder (`CF103`) |
| Runner down | The CLI prints `CF601` and exits 1; the Agent tries again after a minute |

## Example

```sh
celestia diary add <<'JSON'
{"request_id": "delivery-manager:diary:0042", "entry": "decision",
 "text": "Re-dispatch Story 1-2 with the lock counter in the session store.",
 "reason": "Review finding 2 cites architecture §4.3.", "story_id": "1-2"}
JSON
```

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id": "0199a6f0-0002-7000-8000-000000000002"}}
```

## Commands per Role (D19)

Generated from `_api.json`.

<!-- index:start -->
| Role | Commands | Count |
| --- | --- | --- |
| `po` | `diary add`, `memory add`, `memory list`, `memory retire`, `handover write`, `final-save`, `turn done`, `wiki propose`, `channel create`, `channel add-member`, `channel post`, `inbox`, `help-request open`, `help-request reply`, `help-request move-up`, `decision record`, `worktree list`, `request`, `push`, `pr open`, `pr close`, `comment`, `issue open`, `records tail`, `records search`, `records show` | 26 |
| `architect` | `diary add`, `memory add`, `memory list`, `memory retire`, `handover write`, `final-save`, `turn done`, `wiki propose`, `channel create`, `channel add-member`, `channel post`, `inbox`, `help-request open`, `help-request reply`, `help-request move-up`, `decision record`, `worktree list`, `push`, `pr open`, `pr close`, `comment`, `issue open`, `records tail`, `records search`, `records show` | 25 |
| `delivery-manager` | `diary add`, `memory add`, `memory list`, `memory retire`, `handover write`, `final-save`, `turn done`, `wiki propose`, `wiki write`, `channel create`, `channel add-member`, `channel post`, `inbox`, `contacts set`, `help-request open`, `help-request reply`, `help-request move-up`, `escalation open`, `decision record`, `run set`, `worktree list`, `board status`, `request`, `push`, `pr open`, `pr show`, `pr close`, `comment`, `issue open`, `records tail`, `records search`, `records show` | 32 |
| `review-lead` | `diary add`, `memory add`, `memory list`, `memory retire`, `handover write`, `final-save`, `turn done`, `wiki propose`, `channel create`, `channel add-member`, `channel post`, `inbox`, `help-request open`, `help-request reply`, `help-request move-up`, `escalation open`, `decision record`, `run set`, `review verdict`, `worktree list`, `push`, `pr open`, `pr show`, `comment`, `issue open`, `records tail`, `records search`, `records show` | 28 |
| `operations-director` | `diary add`, `memory add`, `memory list`, `memory retire`, `handover write`, `final-save`, `turn done`, `wiki propose`, `wiki write`, `wiki decline`, `channel create`, `channel add-member`, `channel post`, `inbox`, `help-request open`, `help-request reply`, `help-request move-up`, `escalation open`, `decision record`, `worktree list`, `request`, `blueprint review`, `push`, `pr open`, `pr show`, `pr close`, `comment`, `issue open`, `records tail`, `records search`, `records show`, `session-log` | 32 |
| `dev` | `diary add`, `memory add`, `memory list`, `memory retire`, `handover write`, `final-save`, `turn done`, `wiki propose`, `wiki write`, `channel create`, `channel add-member`, `channel post`, `inbox`, `help-request open`, `help-request reply`, `help-request move-up`, `decision record`, `run set`, `push`, `pr open`, `comment`, `issue open`, `records tail`, `records search`, `records show` | 25 |
| `validator` | `diary add`, `memory add`, `memory list`, `memory retire`, `handover write`, `final-save`, `turn done`, `wiki propose`, `wiki write`, `channel create`, `channel add-member`, `channel post`, `inbox`, `help-request open`, `help-request reply`, `help-request move-up`, `decision record`, `run set`, `holdout result`, `push`, `pr open`, `comment`, `issue open`, `records tail`, `records search`, `records show` | 26 |
<!-- index:end -->
