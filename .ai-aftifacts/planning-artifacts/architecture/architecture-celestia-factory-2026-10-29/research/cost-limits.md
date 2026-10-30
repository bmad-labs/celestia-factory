# Research — cost, plan limits and transcripts

- **Date:** 2026-10-30
- **Claude Code:** 2.1.308, claude.ai **Team** login (shown as "Claude Team" in the session header)
- **Items:** R4, R5 / R26 / R53, R51 / R54, R7 / R10 / R15 / R41, R14 / R16 / R44
- **Method:** doc research (three parallel researchers, official pages only) plus small local tests with `claude-haiku-5-5`. The tests used a private tmux server (`tmux -L celestia-exp-cost`, now killed) and a `--settings` file only. Test files and the run memlog are in the lead's scratchpad folder `exp-cost/`.
- **Marks:** **TESTED** = seen on this Mac. **CODE** = read in the 2.1.308 binary (the JS bundle and its embedded changelog). **DOCS** = official docs or help center. **ESTIMATE** = our model with stated inputs.

## Summary

| Item | Status | One-line finding |
| --- | --- | --- |
| R4 | answered | `--autocompact <tokens>` sets the window per session and works in interactive sessions. `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` only lowers the threshold and is undocumented. Nothing raises it above about 967K on 1M models. **New:** idle compaction compacts 200K+ sessions after about 54 idle minutes. |
| R5 / R26 / R53 | answered | Status-line `cost.total_cost_usd` is per session and cumulative. It survives `--resume` and includes subagent cost. It matched a deduplicated transcript sum exactly. The status line does not run in `-p`. |
| R51 / R54 | answered | Transcripts are at `projects/<cwd-slug>/<session-id>.jsonl`, and subagents at `<session-id>/subagents/agent-<id>.jsonl` + `.meta.json`. Cleanup deletes by **file mtime**. Every entry has a UTC `timestamp`. Compaction leaves a `compact_boundary` entry and an `isCompactSummary` entry. |
| R7 / R10 / R15 / R41 | partly answered | **On this Team seat the status line DOES show `rate_limits` (5-hour, 7-day)**, although the docs say Pro and Max only. Limits are per member and shared by all sessions and chat. `CLAUDE_CODE_RETRY_WATCHDOG=1` waits out a limit. The `-p` exit signal on a real limit is still untested. Policy has no cap and no explicit permission. |
| R14 / R16 / R44 | answered (estimate) | On a plan, "money" is notional list price. Keep list-USD for the budget, and add the `rate_limits` percentage as the real stop. Start-up is about 18K tokens bare, plus about 150 tokens per skill. Estimate: about $8.6 list-USD per merged Story, ±2×, before cold-cache rewrites. |

---

## R4 — Per-Role compaction threshold

**Question.** How do we set a compaction threshold per Role? Does it work in interactive sessions? Can it raise the threshold?

**Method.** Docs. A binary read. One interactive test with `--autocompact 100000` and `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=55`, then reading two large files.

**Result.**

- There are four ways to set the **window**, highest priority first: `CLAUDE_CODE_AUTO_COMPACT_WINDOW`, then `--autocompact`, then `/autocompact`, then the `autoCompactWindow` setting. The range is 100,000 to 1,000,000. It is clamped to the model window and never raises it. Per-model `modelSettings.autoCompactWindow` exists from 2.1.288. **DOCS** [1]
- Native-1M models (Haiku 5.5, Sonnet 5+, Opus 4.7+) compact at about 967K by default. **DOCS** [1][2]
- A subagent can set its own window: `autoCompactWindow` in agent frontmatter and in `--agents` definitions (2.1.296). Plugin agents ignore it, so the agent must live in `.claude/agents/` or in `--agents`. **CODE** (embedded changelog and the plugin-agent warning text)
- `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` is not in the current docs or changelog. The code calls it `testPctOverride`. **CODE**
  - The threshold is "effective_window minus the summary buffer, lowered further by CLAUDE_AUTOCOMPACT_PCT_OVERRIDE when set". So it only lowers the threshold.
  - Forked sessions ignore it.
- **Interactive works.** **TESTED**
  - The test session started at about 47K tokens and grew to 84.8K after reading the files.
  - The screen showed "0% until auto-compact".
  - The next prompt compacted automatically: `compact_boundary` with `trigger: auto`, `preTokens: 84937`, `postTokens: 14931`, taking 22.5 s.
- **New: idle compaction** (2.1.290+, terminal sessions). "A 200K+ token conversation left idle for about 54 minutes is compacted before its one-hour prompt cache expires." `CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS` changes the 200K minimum. `"idleCompaction": false` in settings turns it off. **CODE** (embedded changelog)

**Verdict.**

- Map the Profile's "Compact window" to `--autocompact <tokens>` on every launch and every resume. Do not use `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`.
- To raise the threshold, raise the window, up to the model maximum. A "1M" Profile is simply the default.
- Idle compaction matters a lot for always-on Roles. The PO, Architect and Operations Director sit idle for hours, so without a decision they lose their full history about once an hour.

**Recommended spine change.**

- **Profiles table / Consistency Conventions:** `autocompact_window` → `--autocompact <tokens>`. Helper subagents get `autoCompactWindow` in their agent definition (see R44 for the Haiku 100K price step).
- **AD-1:** add a Profile field `idle_compaction: on|off`, passed as `"idleCompaction"` in the session's `--settings`. Replace "Sessions keep their full history until auto-compaction" with "…until auto-compaction or idle compaction (Profile)". This is a User decision; see the trade-off in R44.
- **R18 smoke test:** add `--autocompact` and the idle-compaction setting to the list.

---

## R5 / R26 / R53 — Metering cost from the status line

**Question.** Which cost and token fields exist? Are they cumulative? Do they survive `--resume`? Do they include subagents? How do they compare with `-p` `total_cost_usd`? How do we attribute cost to a Story?

**Method.**

- An interactive Haiku session with a `statusLine` command that appends every JSON input to a file.
- Three steps: one prompt, then one background subagent, then `/exit` and `--resume`.
- The status-line totals were checked against the transcript `usage`, priced from the list price table.
- Three `-p --output-format json` runs, for comparison.

**Result.**

- **Status-line fields (TESTED, 2.1.308):**
  - `session_id`, `transcript_path`, `session_name`, `model.id`, `effort.level`, `version`
  - `cost.{total_cost_usd, total_duration_ms, total_api_duration_ms, total_lines_added, total_lines_removed}`
  - `context_window.{total_input_tokens, total_output_tokens, context_window_size, used_percentage, remaining_percentage, current_usage.{input_tokens, output_tokens, cache_creation_input_tokens, cache_read_input_tokens}}`
  - `exceeds_200k_tokens`
  - `prompt_cache.{ttl, expires_at, warm, hit_ratio, cache_write_tokens, recache_tokens_if_cold, miss_causes, …}`
  - `rate_limits.{five_hour, seven_day}.{used_percentage, resets_at}`
  - The docs list the same fields [3].
- **Cost is cumulative per session.** **TESTED**
  - Readings were $0.0094 after prompt 1, then $0.0184 after the subagent.
  - After `--resume` the first reading was **$0.0184** (carried over), then $0.0278 after one more prompt.
  - Docs: `/clear` resets it to $0 [3]. Agents never clear (AD-1).
- **Subagent cost is included in the parent's `total_cost_usd`.** **TESTED**
  - Parent transcript, priced: $0.014434. Subagent transcript, priced: $0.003976. Sum: $0.018409.
  - Status line: $0.018409.
- **The transcript sum matches exactly when you deduplicate by `message.id`.** **TESTED**
  - Price each `usage` once. Use the `cache_creation.ephemeral_1h_input_tokens` / `ephemeral_5m_input_tokens` split.
  - The ~2.4× over-count in R26 came from counting one message's usage on every content-block line.
- **Main-session cache writes use a 1-hour TTL. Subagent writes use 5 minutes.** **TESTED**
  - `ephemeral_1h` in the parent, `ephemeral_5m` in the subagent.
  - A 1-hour write costs 2× base input, and a 5-minute write costs 1.25× [7]. `costBasis: "list"`.
- **The status line refreshes** at start and resume, after each assistant message, after `/compact`, and on `refreshInterval` (≥1 s, 2.1.97+), with a 300 ms debounce **DOCS** [3]. In the test it also refreshed about every 10 s while idle. **TESTED**
- **Context counters reset after compaction, and cost does not.** After compaction `total_input_tokens` read 0 and cost kept rising. **TESTED**
- **The status line does not run in `-p`.** No status-line call came from the three `-p` sessions. **TESTED**
- **`-p` JSON** has `total_cost_usd`, `usage`, `modelUsage.<model>.{costUSD, contextWindow, costBasis:"list"}`, `subtype`, `is_error`, `api_error_status`, `terminal_reason`, `stop_reason` and a new `subagent_stats` object. **TESTED**
- **OTel** `claude_code.cost.usage` carries `session.id`, `model` and `query_source` (`main` | `subagent` | `auxiliary`). It is the only documented per-subagent split [4]. **DOCS**

**Verdict.** The status line is a correct, complete per-session meter for interactive sessions. Per-Story attribution by diffing readings works, because the reading is cumulative and survives resume.

**Recommended metering method.**

1. **One status-line script in every `--settings` file.**
   - It writes the latest JSON atomically to `.factory-runtime/meter/<session_id>.json`, then prints the visible line.
   - Set `refreshInterval: 30` so long subagent runs and idle periods still update.
   - Keep the script under 100 ms. It runs on every refresh.
2. **Story cost from reading diffs.** At every run-state change (AD-11), the runner reads the latest meter file for each relevant session. It appends `{ts, session_id, state, total_cost_usd}` to `.factory/runs/<story-id>/cost.jsonl`. Story cost for a Lab Agent = the reading at `merged` or `parked` minus the reading at `claimed`.
3. **Reset rules.**
   - Key every reading by `session_id`. A new session id starts at $0.
   - If a reading drops for the same id (`/clear`, which should not happen), treat it as a new baseline and log it.
4. **Review Lead's reviewer subagent.**
   - Its cost is inside the Review Lead's total, so the diff across `reviewing` includes it.
   - If the Review Lead overlaps two PRs, split exactly by pricing that PR's `subagents/agent-<id>.jsonl`. Join `.meta.json` → `toolUseId` and `description`, and deduplicate by `message.id`.
   - Treat this as a per-upgrade smoke-test item, because the transcript format is internal [5].
5. **Accuracy.** A reading can lag one in-flight request: the debounce, or a running background subagent. That error is a few cents per state change. It is fine for per-Story and daily budgets.

**Recommended spine change.**

- **AD-13:** replace "reports `cost.total_cost_usd` per session" with the method above: meter files keyed by `session_id`, `refreshInterval: 30`, diffs at run-state changes, and a reset rule on a new `session_id`.
- **AD-13:** add "subagent cost is inside the parent reading (tested 2.1.308). The Review Lead's per-PR reviewer cost is split from the subagent transcript only when PRs overlap."
- Mark R26's transcript-sum approach as a fallback, with deduplication by `message.id`.

---

## R51 / R54 — Transcripts: location, cleanup, slicing by Story

**Question.** Where do transcripts live? How are subagents and compactions stored? Does `cleanupPeriodDays` go by age or by last write? How do we slice a transcript by Story?

**Method.** Docs. A read of the 2.1.308 cleanup code. A structure-only survey of existing transcripts (field names, never content). The two test sessions.

**Result.**

- **Path.** `$CLAUDE_CONFIG_DIR/projects/<cwd-slug>/<session-id>.jsonl`.
  - The slug is the cwd with non-alphanumerics replaced by `-`. Past 200 characters it is truncated and a hash is added [5][6]. **DOCS**
  - The status line gives the exact `transcript_path`. **TESTED**
- **Subagents.** `projects/<cwd-slug>/<session-id>/subagents/agent-<agentId>.jsonl`, plus `agent-<agentId>.meta.json`.
  - The meta file has `agentType`, `description`, `toolUseId`, `model`, `spawnDepth` and `finished`. **TESTED**
- **Entry types seen:**
  - `user`, `assistant` (with `message.usage` and `message.id`), `system`, `attachment`, `api-request`, `api-request-shape`, `api-request-blob`, `queue-operation`, `file-history-snapshot`, `last-prompt`, `custom-title`, `agent-name`, `permission-mode`, `mode`.
  - Every message entry has `timestamp` (ISO UTC), `uuid`, `parentUuid`, `sessionId` and `version`. **TESTED**
- **Compaction inside a transcript.** **TESTED**
  - A `type: system, subtype: compact_boundary` entry with `compactMetadata.{trigger, preTokens, postTokens, cumulativeDroppedTokens, durationMs, preservedSegment, preservedMessages}`.
  - Next to it, a `type: user, isCompactSummary: true` entry with the summary text and `summarizedTurnPromptUuids`.
  - Older entries stay in the file. The file is append-only.
- **Size.** Four tiny turns made a 442 KB file: 62 % `attachment` entries and 31 % `api-request-*` entries. **TESTED**
  - Long-lived sessions will grow to many MB per day. An ESTIMATE, not measured over time.
- **Format stability.** "The entry format is internal to Claude Code and changes between versions, so scripts that parse these files directly can break on any release" [5]. **DOCS**
- **Cleanup goes by file mtime.** **CODE**
  - The cutoff is `now − cleanupPeriodDays × 24 h`. Each file is `stat`-ed and deleted when `mtime < cutoff`. Session folders use the folder's mtime.
  - A live transcript gets a new mtime on every write, so it is safe while it is in use.
  - Risks:
    - A session idle for more than 30 days is deletable.
    - Old `subagents/agent-*.jsonl` files are deleted one by one while the parent file stays.
  - The sweep runs at process start [4]. Any process sharing the config folder sweeps it.
  - `0` is rejected. The minimum is 1 [6].
- **Cleanup trap.** **CODE**
  - "Skipping retention cleanup: userSettings source is disabled (--setting-sources) and no enabled source provides cleanupPeriodDays."
  - If AD-17 drops the `user` source, keep `cleanupPeriodDays` in the `--settings` file. AD-1 already does this.
  - Cleanup also pauses when any settings file fails to parse.

**Verdict.**

- 30-day keeping is safe for active sessions.
- `sessions.jsonl` (AD-1) must outlive transcripts, as planned.
- Slicing by timestamp is easy and does not depend on fragile fields.

**How to slice by Story (sketch for `factory_session_log --story`).**

1. Take the Story's run-state windows from `.factory/runs/<story-id>/` (AD-11). Each window is `[t_claimed, t_next_state)`, in UTC.
2. For each session of the Agent (`sessions.jsonl` → `transcript` path), stream the file and keep entries with `timestamp` inside a window. Use only `user`, `assistant` and `system` entries. Drop `attachment` and `api-request-*`. Those are about 90 % of the bytes.
3. Add subagent files whose `.meta.json` `toolUseId` appears in a kept `assistant` tool call.
4. If a `compact_boundary` falls inside the window, keep its `isCompactSummary` text as the "before" context, and mark the slice `compacted: true`.
   - If the Story started before a compaction, its early turns exist only as raw entries before the boundary. They are still in the file, so the slice is complete.
5. Return the cost of the slice from the status-line diffs (R5), not from re-pricing.
6. The digest helper (Haiku) reads the trimmed slice. Keep each digest input under 100K tokens; see the Haiku price step in R44. Split a larger slice into chunks.

**Recommended spine change.**

- **AD-5:** `factory_session_log --story` slices by entry `timestamp` against the run-state windows, filters to `user` / `assistant` / `system` plus linked subagent files, and flags slices that cross a `compact_boundary`. Digest chunks stay under 100K tokens.
- **AD-1:** add "cleanup is by file mtime. An Agent session idle for 30 days or more can lose its transcript. The runner copies a transcript to `.factory/agents/<id>/transcripts/` at session end, if the User wants 'never delete' (FR-23, NFR-4)." This is a User choice, because it costs disk space.
- **R18 smoke test:** add the transcript entry types listed above.

---

## R7 / R10 / R15 / R41 — Plan limits with many parallel sessions

**Question.** How do the 5-hour and weekly limits apply on one Team seat? How does a session signal a hit limit? Does the status line show limits? Does anything wait? Is unattended parallel use allowed?

**Method.** Help center, docs and terms. The local status-line dump. A binary read. We did **not** try to hit a real limit.

**Result.**

- **Limits are per member, not per team.** "Usage limits on Team plans are per-member, rather than applied to the team as a whole" [8].
  - A standard seat gets "1.25x the Pro plan's per-session usage allowance". A premium seat gets "6.25x". Both have a weekly limit across all models [8].
  - Opus and Sonnet also have their own family limits. "Switching models doesn't restore access" [9]. **DOCS**
- **All sessions and chat share one budget.**
  - One subscription covers the apps and Claude Code [10]. `-p` and the Agent SDK "still draw from your subscription limits" [11].
  - The docs also warn: "A single burst of heavy activity, such as a large workflow fanout, can exhaust the weekly allowance" [9]. **DOCS**
- **Status line `rate_limits` works on Team.** **TESTED**
  - It is present on this Team seat, from the first API response: `five_hour.used_percentage: 10 → 12`, `seven_day.used_percentage: 83`.
  - `resets_at` is in Unix seconds: 5-hour reset 2026-10-30 09:00 UTC, 7-day reset 2026-11-04 11:00 UTC.
  - The docs say "only for claude.ai Pro and Max subscribers" [3]. That is out of date for 2.1.308.
  - It is a seat-level number, so every session shows the same value.
  - It is missing until the first response after start or resume.
- **Note for the User:** this seat is at **83 % of its weekly limit**, with four days left before the reset.
- **Limit messages** are "You've hit your session limit · resets 3:45pm", "You've hit your weekly limit · resets …" and "You've hit your Opus limit · resets …". The warning at 85 % is "You've used 85% of your session limit" [9]. **DOCS**
- **Signals.**
  - The `StopFailure` hook has the matcher `rate_limit`, with the error text in `last_assistant_message`. It has no decision control [12].
  - `-p` exits non-zero on failure [13]. The JSON result has `is_error`, `api_error_status`, `subtype` and `terminal_reason`. **DOCS** + **TESTED** (on success only)
  - The exact values on a real usage limit are **still untested**.
- **Waiting.**
  - `CLAUDE_CODE_RETRY_WATCHDOG=1` is meant "for unattended sessions". It backs off until the limit resets. It fails fast on a spend-limit or credit 429 (2.1.239+) [14].
  - Its knobs are `…_MAX_WAIT_MS`, `…_MAX_USAGE_LIMIT_WAIT_MS` and `…_USAGE_LIMIT_RECHECK_MS` (60,000–10,800,000; 2.1.305+) [14] **DOCS**, **CODE**.
  - Interactive sessions also have the setting `autoContinueAtUsageLimit` ("Continue automatically at usage limit"), on by default where it is shown. **CODE**
- **Extra usage.** Team admins can turn on usage credits so members keep working after the limits [10]. The monthly API credits (October 2026) work only with an API key, not with a Claude Code plan login [11][15]. **DOCS**
- **Policy.**
  - Team is under the Commercial Terms. We found no ban on automated use there. "Customer is responsible for all activity under its account" [16].
  - The Claude Code legal page says OAuth "is intended exclusively for purchasers of Claude Free, Pro, Max, Team, and Enterprise subscription plans and is designed to support ordinary use", and "Advertised usage limits for Pro and Max plans assume ordinary, individual usage of Claude Code and the Agent SDK" [17].
  - The Consumer Terms (Pro and Max, not Team) ban "automated or non-human means" except with an API key [18].
  - We found **no cap and no explicit permission** for 7–12 parallel unattended sessions. **DOCS** (absence)

**Verdict.**

- The runner can see the limits **before** jobs fail. Read `rate_limits` from the meter files (R5).
- Real limit-hit signals still need one controlled observation. Do not provoke it on purpose. Record it the first time it happens naturally.
- The bigger risk is capacity, not policy. Seven to twelve sessions with four Opus Roles on one seat will likely run into the weekly limit. This seat is at 83 % today from normal use.
- Policy is a grey zone. Unattended use of the real `claude` binary on a commercial seat is not forbidden. "Ordinary use" is undefined.

**Recommended spine change.**

- **AD-13:** add a second budget guard, `rate_limits`.
  - At `five_hour.used_percentage ≥ 90` or `seven_day ≥ 90`, the runner refuses new claims. At 100, or on a `StopFailure` with `rate_limit`, it pauses all Agents until the earliest `resets_at`.
  - Log the seat state into `budget.json`.
- **AD-12:** every session's env sets `CLAUDE_CODE_RETRY_WATCHDOG=1`. The runner treats `StopFailure: rate_limit` as "wait", never as "crash".
- **AD-1 / T1:** record the seat type (standard or premium) and whether Team usage credits are on as User settings (AD-22). Recommend a premium seat for 7–12 sessions.
- Keep R10 open only for the exact `-p` fields on a real limit. Close R41 (answered: `rate_limits` is present on Team).

---

## R14 / R16 / R44 — Money unit, start-up cost, baseline per merged Story

**Question.** Is "money" on a plan notional? Should the budget count tokens or list-USD? What does a session cost to start? What does a merged Story cost per Role?

**Method.** Docs and price pages. Three `-p` runs with different load. One interactive start. A cost model with stated inputs.

**Result — money unit.**

- On a plan login, cost is a client-side list-price estimate: `costBasis: "list"` **TESTED**.
  - The `/usage` figure "is an estimate", and for Pro and Max "isn't relevant for billing purposes" [4]. **DOCS**
  - The seat price is fixed: Team standard $20–25, premium $100–125 per month [19].
- Raw tokens are a poor unit. In a long session 90 %+ of the tokens are cache reads, which cost 0.05× base on Opus and Sonnet 5.5 [7]. Counting tokens would over-weight cheap reads and hide expensive writes and Opus output.
- List-USD weights model, cache type and output correctly. The real constraint on a plan is the `rate_limits` percentage (R41).

**Result — prices (USD per million tokens)** [7], **DOCS**:

| Model | Input | Cache write 5 min | Cache write 1 h | Cache read | Output |
| --- | --- | --- | --- | --- | --- |
| Opus 5.5 | 4 | 5 | 8 | 0.20 | 20 |
| Sonnet 5.5 | 2 | 2.50 | 4 | 0.10 | 10 |
| Haiku 5.5, prompt ≤ 100K | 0.10 | 0.125 | 0.20 | 0.01 | 0.50 |
| Haiku 5.5, prompt > 100K | 0.50 | 0.625 | 1 | 0.05 | 2.50 |

- **Long-context step.**
  - Opus 5.5 and Sonnet 5.5 have **no** surcharge above 200K. The full 1M window is at standard price.
  - **Haiku 5.5 has a step at 100K**: 5× on every category for the whole request. Cache reads count toward the 100K.
  - All three have a GA 1M window [7][20]. **DOCS**
- The cost review's "~100K" for Haiku is right. The Profile's "Haiku 200K" window crosses the step.

**Result — start-up tokens** (`-p`, Haiku, one-word reply), **TESTED**:

| Load | Input tokens at start | Note |
| --- | --- | --- |
| Empty folder, `--setting-sources project`, `--strict-mcp-config` | 18,340 | 11,922 were cache reads already warm from other sessions |
| Same, plus this repo's 42 skills | 24,690 | about 150 tokens per skill listing |
| This repo, with the User's full setup (plugins, hooks, global CLAUDE.md) | 30,667 | |
| Same setup, interactive session | 46,779 | interactive start adds about 16K |

- This repo has no CLAUDE.md, so a CLAUDE.md was not measured on its own. Count about 1 token per 4 characters. ESTIMATE
- A Factory session with AD-17 isolation, a ~3K-token Factory CLAUDE.md, ~10 Role skills and the broker MCP tools should start at **about 25–30K tokens**. ESTIMATE
- A cold start then costs about $0.22 on Opus and $0.11 on Sonnet (1-hour cache write). ESTIMATE

**Result — baseline per merged Story** (list-USD, Profiles as adopted). **ESTIMATE ±2×**:

| Role | Model | API requests | Avg cached context | New tokens cached | Output | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| Dev Agent | Sonnet | 80 | 150K | 200K | 40K | $2.40 |
| App Validator | Sonnet | 40 | 150K | 100K | 15K | $1.15 |
| Review Lead (main) | Opus | 10 | 200K | 40K | 6K | $0.84 |
| Reviewer subagent | Opus | 25 | 80K | 120K (5 min) | 15K | $1.30 |
| Delivery Manager | Sonnet | 15 | 150K | 30K | 5K | $0.40 |
| PO share | Opus | 8 | 300K | 30K | 5K | $0.82 |
| Architect share | Opus | 8 | 300K | 30K | 5K | $0.82 |
| Operations Director share | Opus | 8 | 300K | 30K | 5K | $0.82 |
| Haiku helpers | Haiku | 10 | 60K | 80K (5 min) | 10K | $0.02 |
| **Total** | | | | | | **≈ $8.6** |

- Each extra Review Cycle adds about $3–4 (Dev, Validator and Reviewer again).
- **Cold-cache rewrites are the hidden cost.** A main session's cache lives 1 hour (TESTED). When a session wakes after more than an hour idle, its whole context is written again at the 1-hour write price:
  - Opus at 1M: **$8.00** per cold wake. A warm read of the same context costs $0.20.
  - Opus at 300K: $2.40 (warm $0.06).
  - Sonnet at 500K: $2.00 (warm $0.05).
- Idle compaction (R4) exists to avoid this cost, but it drops history. Three choices for idle Opus Roles:
  1. **Idle compaction on (default):** cheap. The history is summarized about once an hour.
  2. **Idle compaction off, plus a runner keep-warm ping every 50 minutes:** about $0.06–0.20 per ping, so $1.7–5.8 per day per idle Opus session. Full history kept.
  3. **Idle compaction off, no ping:** full price on each cold wake, $2–8.
- `prompt_cache.recache_tokens_if_cold` and `expires_at` in the status line let the runner price this choice live. **TESTED** (fields present)

**Verdict.**

- Keep list-USD as the budget unit. Add the plan percentage as the hard stop.
- Expect about $5–20 list-USD per merged Story. Expect the four always-on Opus Roles to dominate idle cost, unless idle compaction stays on.
- Change the Haiku helper window: 200K crosses the 5× step at 100K.

**Recommended spine change.**

- **AD-13:** keep "The unit is list-price USD (R14)". Add "it is notional on a plan (`costBasis: list`). The binding limit is `rate_limits` (R41)". Store `cache_write_tokens` and `recache_tokens_if_cold` per reading, so the Operations Director can find cold-wake waste.
- **Profiles table:** Haiku helpers → `autoCompactWindow: 100000` (the minimum allowed). Helper inputs, including Operations Director digest chunks, stay under 100K tokens.
- **AD-1 / Profiles:** add the idle-compaction choice above (option 1 is my default). Record it per Role.
- **AD-17:** the start-up load is about 150 tokens per listed skill. Give each Role only its own skills.

---

## Open items left

- **R10:** the exact `-p` / `StopFailure` values on a real usage limit. Record them the first time a limit hits naturally. Do not provoke one.
- **R15:** no Anthropic statement for or against 7–12 unattended sessions on one Team seat. If the User wants certainty, ask Anthropic support.
- **R45 (related):** idle compaction changes the "never clear" quality question. Test summary quality on a real Role session.
- Transcript growth over months is not measured (only 442 KB for 4 turns).

## Sources

All accessed 2026-10-30. The publisher is Anthropic unless noted. Most pages are undated (live).

| # | Claim area | Source |
| --- | --- | --- |
| [1] | Compaction window precedence, range, `modelSettings` | https://code.claude.com/docs/en/model-config |
| [2] | Context window defaults | https://code.claude.com/docs/en/context-window |
| [3] | Status-line JSON schema, refresh, `rate_limits` "Pro and Max" note, `/clear` reset | https://code.claude.com/docs/en/statusline |
| [4] | `/usage` estimate, cleanup at startup, OTel metrics | https://code.claude.com/docs/en/costs, https://code.claude.com/docs/en/monitoring-usage |
| [5] | Transcript path, internal format | https://code.claude.com/docs/en/sessions |
| [6] | Config-folder layout, `cleanupPeriodDays` scope, minimum 1 | https://code.claude.com/docs/en/claude-directory |
| [7] | List prices, Haiku 100K step, 1M at standard price | https://platform.claude.com/docs/en/about-claude/pricing |
| [8] | Team per-member limits, 1.25× / 6.25× of Pro | https://support.claude.com/en/articles/9266767-what-is-the-team-plan |
| [9] | Limit messages, model-family limits, fan-out warning | https://code.claude.com/docs/en/errors |
| [10] | Claude Code included in Team seats, usage credits | https://support.claude.com/en/articles/11845131-use-claude-code-with-your-team-or-enterprise-plan |
| [11] | `-p` and SDK draw plan limits; June change paused; Oct 7 update | https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan |
| [12] | `StopFailure` matcher `rate_limit` | https://code.claude.com/docs/en/hooks |
| [13] | `-p` exit codes | https://code.claude.com/docs/en/headless |
| [14] | `CLAUDE_CODE_RETRY_WATCHDOG` and knobs | https://code.claude.com/docs/en/env-vars |
| [15] | Monthly API credits for Team, API key only | https://support.claude.com/en/articles/17154008 |
| [16] | Commercial Terms | https://www.anthropic.com/legal/commercial-terms |
| [17] | OAuth "ordinary use", "ordinary, individual usage" | https://code.claude.com/docs/en/legal-and-compliance |
| [18] | Consumer Terms, automated access | https://www.anthropic.com/legal/consumer-terms |
| [19] | Team seat prices | https://claude.com/pricing |
| [20] | 1M GA for all 5.5 models | https://platform.claude.com/docs/en/build-with-claude/context-windows |
| T | Local tests and code reads, 2.1.308 | Status-line dumps, `-p` JSON, transcripts, a binary strings read (cleanup `mtime < cutoff`, `testPctOverride`, embedded changelog: idle compaction 2.1.290, `autoCompactWindow` frontmatter 2.1.296) |

**Re-check by 2026-11-30** (version-compat window, 1 month). Re-check `rate_limits` on Team, subagent cost in the parent, the cleanup mtime rule, idle compaction, and the transcript entry types on each Claude Code upgrade (R18).
