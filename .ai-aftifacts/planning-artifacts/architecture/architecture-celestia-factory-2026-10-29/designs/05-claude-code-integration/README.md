# 05 — Claude Code integration

Claude Code is the one outside party that calls the Factory back. The Factory starts each Agent as a `claude` session
([`../04-egress-api/claude-cli.md`](../04-egress-api/claude-cli.md)); the session then calls Factory scripts through
hooks and its status line, and the runner rings it through its inbox socket or a watched file. Model calls and web
search go from Claude Code to the Anthropic API; the Factory never calls that API itself.

Pinned version: Claude Code `2.1.308` (AD-22). Owner references: https://code.claude.com/docs/en/hooks,
https://code.claude.com/docs/en/statusline, https://code.claude.com/docs/en/settings.

| Exchange | Direction | Doc | Machine contract |
| --- | --- | --- | --- |
| `--settings` per Role | runner → Claude Code (at launch) | this page, below | [`settings/dev.settings.json`](settings/dev.settings.json), [`settings/project.settings.json`](settings/project.settings.json), checked against the SchemaStore Claude Code settings schema |
| Hooks (9 events) | Claude Code → hook script → runner | [`hooks.md`](hooks.md) | [`hook-io.schema.json`](hook-io.schema.json) + [`hook-io.examples.json`](hook-io.examples.json) |
| Status line (meter) | Claude Code → status-line script → meter file → runner | [`status-line.md`](status-line.md) | [`meter.schema.json`](meter.schema.json) + [`meter.example.json`](meter.example.json) |
| Wake | runner → session (inbox socket, file doorbell, `send-keys`, resume) | [`wake.md`](wake.md) | doorbell text pattern in `hook-io.schema.json` |
| Active compaction | runner → session (checkpoint doorbell, then `/compact`), hooks read the state file | [`compaction.md`](compaction.md) | [`compaction-state.schema.json`](compaction-state.schema.json) + example |
| `SendMessage` between Agents | session → session, seen by the `PostToolUse` hook | [`hooks.md`](hooks.md) | `hook-io.schema.json` (`PostToolUse`) |

## `--settings` per Role

The runner renders one file per Agent at each launch, from the Role template in `.factory-runtime/settings/<role>.json` (placeholders `{{home}}`, `{{marker}}`, `{{agent_id}}`, `{{role}}`, and `{{holdouts}}`, the `factory.toml` `[layout]` holdouts folder), into `~/.celestia/<repo>/settings/<agent-id>.json`, mode `0600`. The Dev Agent file is
the worked example ([`settings/dev.settings.json`](settings/dev.settings.json)); the others differ only in:

| Role | Difference from the Dev Agent file |
| --- | --- |
| App Validator | no holdout `Read` deny; `Stop` hook absent (no Lab run result to read) |
| PO, Architect, DM, Review Lead, Operations Director | `Read(//<home>/.celestia/<repo>/work/lab-*/**)` allowed (AD-8); `Stop` hook absent |
| every Role | its own `FACTORY_SETTINGS_MARKER` (launch nonce), `FACTORY_AGENT_ID`, `FACTORY_ROLE`; the pending-login `Read` deny of `registry/login.json` (AD-25) |

Pinned in every file (AD-1, AD-9, AD-13): `disableAllHooks: false`, `crossSessionInbound: accept`,
`cleanupPeriodDays: 30`, the status line with `refreshInterval: 30`, the 9 hooks, never `bypassPermissions`. Full list
of settings and environment: [`../01-project-structure/configuration.md`](../01-project-structure/configuration.md).

## Rules (what Claude Code must keep doing; the upgrade smoke test checks each)

| Rule | Why | Spine |
| --- | --- | --- |
| `--settings` hooks run even with project settings present, and `disableAllHooks: false` in `--settings` wins | the guards cannot be switched off by a worktree file | AD-9, R36 |
| A `PreToolUse` deny JSON on exit 0 cancels the tool call | Protected Files, holdouts, `gh` writes | AD-9, AD-10 |
| `FileChanged` with `asyncRewake` and exit 2 wakes an idle session; `SessionStart` and `CwdChanged` set `watchPaths` | wake step 2 | AD-12, R66 |
| A line on `$CLAUDE_CODE_MESSAGING_SOCKET` arrives as a user turn | wake step 1 | AD-12, R20, R61 |
| `cost.total_cost_usd` in the status line is cumulative per session | the budget | AD-13, R5 |
| `claude agents --json` shows `idle`, `busy`, `waiting` | wake gates, blocked Agents | AD-12, R28 |

## Files and checks

| File | Check |
| --- | --- |
| `settings/*.settings.json` | `uv run --with jsonschema python tools/check_settings.py` (SchemaStore schema + Factory rules; a negative copy fails) |
| `hook-io.schema.json`, `hook-io.examples.json` | `V <skill>/scripts/validate_json.py 05-claude-code-integration .`; `V tools/check_hooks_negative.py` (10 broken answers rejected) |
| `meter.schema.json`, `meter.example.json`, `compaction-state.schema.json`, `compaction-state.example.json` | `V <skill>/scripts/validate_json.py 05-claude-code-integration .` |

What these checks cannot prove: that Claude Code 2.1.308 sends exactly these input fields (DQ-3) and behaves as the
Rules table says. Only the smoke test on the pinned version proves that (R18, R61).
