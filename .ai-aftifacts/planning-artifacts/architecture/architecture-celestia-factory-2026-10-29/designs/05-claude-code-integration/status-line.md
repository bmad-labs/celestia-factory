# Status line — the cost meter

Every Agent session runs `~/.celestia/<repo>/bin/celestia-statusline` as its status line, with `refreshInterval: 30`
(AD-13). Claude Code sends the session's status JSON on stdin after each assistant message, on start and resume, after
compaction, and every 30 s. Owner reference: https://code.claude.com/docs/en/statusline.

## What the script does (`WriteMeterReadingUseCase`, status line app)

1. Reads stdin.
2. Writes the fields below to `~/.celestia/<repo>/meter/<session_id>.json`: write a temp file, then rename (atomic).
3. Prints the visible line: `<display name> · <Role> · <model> <effort> · <n> sub · $<cost> · ctx <used %> · 5h <used %>`.
   `<n> sub` is the number of subagents the session runs now, `0 sub` included; model and effort are the
   session's Profile, from its `session.started` record when the input lacks them (CAP-7, D19).

Shape: [`meter.schema.json`](meter.schema.json), example [`meter.example.json`](meter.example.json).

## Fields read

| Status-line field | Meter field | Used for |
| --- | --- | --- |
| `session_id` | `session_id` | the key: one file per session; a new id starts at $0 (AD-13) |
| `cost.total_cost_usd` | `cost_usd` | cumulative per session, includes subagents, survives `--resume` (R5) |
| `model.id` | `model` | the Profile check in the cost summary |
| `context_window.used_percentage` | `context_used_pct` | restart signals, the Operations Director's review |
| `context_window.current_usage` (input + cache creation + cache read tokens) | `context_tokens` | active compaction thresholds (D23, [`compaction.md`](compaction.md)) |
| `rate_limits.five_hour.used_percentage`, `.resets_at` | `five_hour` | the plan-limit guard (90 % stops claims, AD-13) |
| `rate_limits.seven_day.used_percentage`, `.resets_at` | `seven_day` | the plan-limit guard |
| `prompt_cache.cache_write_tokens`, `recache_tokens_if_cold` `[ASSUMPTION]` (R53, seen on 2.1.308) | `cache_write_tokens`, `recache_tokens_if_cold` | cold-wake waste in the daily review |
| — | `written_at` | the runner ignores readings older than 5 minutes for the plan windows only; every reading of today still counts toward the spend guard |

`rate_limits` and `prompt_cache` may be absent (before the first answer, or on some plans); the meter writes them only
when present, and the runner then falls back to the last value it saw.

## Answer handling

| Case | The script does |
| --- | --- |
| stdin is not JSON | prints `—` and writes nothing |
| the meter folder is missing | creates it |
| the write fails | prints the line anyway; the runner sees a stale `written_at` |
