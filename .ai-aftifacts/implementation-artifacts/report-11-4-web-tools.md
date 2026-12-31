# Story 11.4: web tools on Claude Code 2.1.308

Early test, 2026-12-30, on VM `factory-lab`.

## Answer

**Yes.** With `"WebSearch"` and `"WebFetch"` in `permissions.allow`, no call was refused: not in main session, not in subagent. Without entries, every call that reached the permission check was refused with `CF201`.

One fact changes the skill text: with a claude.ai sign-in, **main session has no `WebFetch` tool**. It reads a page through built-in subagent `web-fetch`. This is Claude Code behavior, not a permission refusal.

## Results

Evidence is the tool result in the session transcript.

| Tool | Where | Allow entry | Result | Evidence |
| --- | --- | --- | --- | --- |
| `WebSearch` | main | no | Refused | `CF201 WebSearch prompted for a permission this Role does not hold (AD-23)` |
| `WebSearch` | main | yes | Works (Sonnet 5.6, Opus 5.6, Haiku 5.5) | `Web search results for query: "semantic versioning rules"` |
| `WebSearch` | subagent `general-purpose` | no | Refused | `CF201 WebSearch prompted for a permission …` |
| `WebSearch` | subagent `general-purpose` | yes | Works | `Web search results for query: "semantic versioning rules"` |
| `WebFetch` | main, default setup | yes | **Tool absent** | `No such tool available: WebFetch. WebFetch is not available directly in this context — use the Agent tool with subagent_type: "web-fetch"` |
| `WebFetch` | main, `web-fetch` subagent turned off | no | Refused, both domains | `CF201 WebFetch prompted for a permission …` |
| `WebFetch` | main, `web-fetch` subagent turned off | yes | Works, both domains | `The page title is **"Example Domains"**.` |
| `WebFetch` | subagent `web-fetch` | no | Refused, all three domains | `CF201 WebFetch prompted for a permission …` |
| `WebFetch` | subagent `web-fetch` | yes | Works | `Fetched https://www.iana.org/help/example-domains (HTTP 200 OK, text/html, 1996 characters).` |
| `WebFetch` | subagent `web-fetch`, second domain | yes | Works | `Fetched https://www.rfc-editor.org/ (HTTP 200 OK, text/html, 7423 characters).` |
| `WebFetch` | subagent `general-purpose` | no | Refused, all three domains | `CF201 WebFetch prompted for a permission …` |
| `WebFetch` | subagent `general-purpose` | yes | Works | `The page title is **"Example Domains."**` |
| `WebFetch` | subagent `general-purpose`, second domain | yes | Works | `The page title is **"RFC Editor"**.` |

- `WebSearch` has no domain, so it has no second-domain row.
- Permission hook was set in every session. It was called only in sessions without the entries. In sessions with them, no permission prompt reached it.
- `https://example.com` failed in the subagents with the entries: `getaddrinfo ENOTFOUND example.com`. This is guest name lookup, not permission. `curl` in guest failed on the same name. Without the entries, the same address gave `CF201`. `www.iana.org` and `www.rfc-editor.org` stand in for it.

## Setup

- Claude Code `2.1.308`, the Factory's pinned binary. Interactive sessions in a private tmux server, started by launchd.
- Flags, same as `runtime/celestia/shared/api/impl/claude_cli_process_api.py` `launch_argv`:

```
claude --session-id <id> --name <name> --settings <file> --setting-sources project
  --strict-mcp-config --disallowedTools AskUserQuestion --permission-mode acceptEdits
  --model claude-sonnet-5-6 --effort high --autocompact 500000 <prompt>
```

- `<file>`: rendered copy of `runtime/settings/dev.json`. "Allow entry: yes" adds the two bare names `"WebSearch"`, `"WebFetch"`.
- `--model` was `claude-opus-5-6` or `claude-haiku-5-5` for the extra `WebSearch` rows.
- "Turned off" rows add `"Agent(web-fetch)"` to `permissions.deny`.
- Factory hooks `PermissionRequest` and `PreToolUse` were set, from this worktree's code, with a scratch Factory home. Other hooks and status line were left out: they need a registered Agent.
- Sign-in: the guest's own Factory config folder, a claude.ai team login. It was **not** the LiteLLM key that `AGENTS.md` section 15 names.

## The 2.1.347 repair

Changelog text:

> Fixed `WebFetch` allow rules not covering pages that Claude reads through a subagent: auto mode reviewed each one, and an `ask` rule for `Agent` made them ask, or fail in `claude -p`

It names two triggers: `auto` mode, and an `ask` rule for `Agent`. This setup has neither: mode is `acceptEdits`, and `dev.json` has no `ask` list. The tests agree. No other rule form is needed on 2.1.308.

## Meaning for the design of 11.4

1. Add `"WebSearch"` and `"WebFetch"` to `permissions.allow` of the seven Role files. No upgrade of Claude Code and no `WebFetch(domain:*)` form needed.
2. Skill text must not say "call `WebFetch`" as the only way. Say: search with `WebSearch`; read a page with `WebFetch`, or with subagent `web-fetch` when the session has no `WebFetch` tool.
3. Do not add `Agent` to `ask` or `deny`, and do not move a Role to `auto` mode on 2.1.308. Both `ask` and `auto` meet the 2.1.347 bug.
4. A VM case must accept a page read through a subagent. A check that looks for `WebFetch` in the main transcript fails on correct behavior.
5. The Claude Code docs say that the `web-fetch` subagent starts without `CLAUDE.md`. A rule about what may go into a web address must therefore bind the Agent that writes the subagent prompt. This matters for the Holdout Scenario rule of the App Validator.

## Not proven

- Other six Role files: only `dev.json` was run.
- Sign-in through LiteLLM or another gateway: not tested. Per docs, `web-fetch` subagent needs a claude.ai sign-in, so the main session can have its own `WebFetch` there.
- A session started by the runner, with all hooks and a registered Agent.
- `bmad-deep-recon` end to end, and a subagent started by a subagent.
- `auto` mode and an `ask` rule for `Agent`: read from the changelog, not reproduced.
