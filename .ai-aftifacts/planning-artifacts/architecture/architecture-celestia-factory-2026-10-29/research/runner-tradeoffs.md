---
title: 'technical research: Celestia Factory background runner — how to drive Claude Code Role sessions'
type: 'technical'
shape: 'select'
topic: 'Background runner paradigm for Claude Code Role sessions in tmux'
decision: 'Pick how the background runner starts, feeds, watches and restarts each Role session (R1 in research-backlog.md)'
source: 'native run (bmad-deep-recon, headless) + local experiments on Claude Code 2.1.308'
status: complete
preset: 'standard'
validation: 'normal'
created: '2026-10-29'
updated: '2026-10-29'
claims_verified: 11
claims_unverified: 4
---

# Runner trade-offs: how the background runner drives Claude Code

**Decision this research serves:** how the Celestia Factory background runner drives each Role session (PO, Architect, Leader, Dev Agent, App Validator, Supervisor, Administrator) inside tmux. This is backlog item R1.

## Short summary (for a tired reader)

- **Use option A: one job per wake.** The runner is a plain script that runs in a loop and spends no tokens. When work is ready, it starts one headless `claude -p` job in a tmux window. The job does one loop step, writes its result, and exits.
- **Leader and Supervisor keep one conversation per Epic.** Each wake continues that conversation with `--resume <session-id>`. At the Epic boundary, the runner starts a new conversation with the Handover Note.
- **We tested this today on Claude Code 2.1.308. It works.** In `-p` mode, resume works, hooks fire (a PreToolUse hook blocked a file read), auto-compaction fires at a per-process threshold, and each job prints its cost and tokens as JSON.
- **Do not drive live sessions with `tmux send-keys` (option B).** It can work, but one Claude Code update (2.1.119) broke it completely. Live sessions also need scraping or extra hooks to show their state, they do not give a cost per turn, and long-lived sessions have reported memory growth and login expiry.
- **Option C (mixed) costs most to build.** It needs both drivers and fixes no problem that A has.
- **Keep a seam for the Claude Agent SDK.** The SDK runs the same Claude Code binary. It can also send a message into a running job. Put the `claude -p` call behind one small "session driver" interface so that you can change to the SDK later.
- **Biggest caveat:** headless jobs on a Claude plan use the plan's limits. Anthropic's terms say plan limits assume "ordinary, individual usage". Many parallel unattended jobs stretch that. Plan to move to an API key, or to the API credits that come with the plan, if limits or policy become a problem.

## Requirements frame

Taken from PRD FR-2, FR-3, FR-7, FR-8, FR-17, FR-27, FR-34, FR-35, FR-36, NFR-3 and NFR-4, addendum sections A, G and N, and confirm-tech T1. Nobody confirmed this frame with the User, because the run was unattended. The assumption is logged in the run memlog.

**Hard gates. A candidate must pass all of them:**

1. Each Role runs as its own Claude Code session inside **tmux** (T1).
2. Claude Code **hooks** run and can block actions: channel write rules and the holdout read block (T3, T6).
3. Work continues after the chat closes, with all state in committed files under `.factory/` (FR-2, NFR-4).
4. The candidate runs locally on a Mac, on the User's own files. This cuts cloud-only options.
5. The candidate must not depend on agent teams. They were already ruled out.

**Weighted criteria (weight 1–5):** crash or restart with no Story lost or done twice (5); hooks enforcement (5); budget stop and cost per session (4); robustness to Claude Code updates (4); 5-minute help-ladder and 15-minute health-check timing (3); pause and resume (3); per-Role model, effort and compaction threshold (3); per-Epic session with handover (3); build effort (3); token efficiency (3); what the User can watch (2).

## Candidates and screen

| Id | Candidate | Screen result |
|---|---|---|
| A | **Job per wake.** The runner loop (about every 30 s) reads `.factory/`. For each ready job, it runs `claude -p` in a tmux window. Leader and Supervisor continue their Epic conversation with `--resume`. | Finalist |
| B | **Always-on interactive.** One live interactive session per Role in tmux panes. The runner sends work with `tmux send-keys`. | Finalist |
| C | **Mixed.** Leader and Supervisor always-on (B). Labs and Administrator job per wake (A). | Finalist |
| D1 | **Agent SDK driver.** Same as A, but each job is a small TypeScript or Python script that uses `@anthropic-ai/claude-agent-sdk`, launched in a tmux window. | Finalist. Fits tmux only if each job script runs in its own tmux window. |
| E | **Native background sessions.** `claude --bg`, `claude agents --json`, `claude attach`. | Finalist, but it **conflicts with tmux**: sessions run under a Claude Code supervisor process, not in tmux panes. |
| — | `/loop` and session cron tools | Cut. They are session-scoped, stop when the session ends, and expire after 7 days [29]. |
| — | Cloud routines and cloud sessions | Cut. They run in Anthropic's cloud on a fresh clone, with no local files and a 1-hour minimum interval [29]. They fail gate 4. |
| — | Channels (MCP push into a session) | Cut for v1. It is a research preview. A custom channel needs `--dangerously-load-development-channels`. On claude.ai Team and Enterprise plans it stays blocked until an Owner enables it [13]. |
| — | Archon (YAML workflow engine) | Cut as the engine. It drives Claude Code through its CLI or SDK, but it has no tagged releases and brings its own state model ("attention items", event logs). That model overlaps with `.factory/` and with GitHub Escalations [28]. It is a useful pattern reference. |
| — | Gas Town, claude-squad, Ruflo and similar | Cut as engines. They are tmux or MCP orchestrators with their own state models. Their lessons are used below [18][30]. |

## Findings by question

### Q1. Does `claude -p` continue sessions across runs? Does compaction happen in `-p`?

- **Resume works across processes.** `claude -p --resume <session-id> "<prompt>"` continues the conversation. The docs show capturing `session_id` from `--output-format json` [3]. A local test on 2.1.308 confirmed it: the second process kept the same `session_id` and remembered the first answer [2]. Confidence: high.
- `--session-id <uuid>` sets the ID up front [4]. **The runner should create the UUID itself before it starts a job**, so that it knows the ID even if the job crashes before it writes any output.
- `--continue` picks the most recent conversation in the directory. `-p` sessions are hidden from the interactive picker, but `claude -p --continue` sees them [5]. Do not use `--continue` in the runner, because it is ambiguous when jobs run in parallel. Use explicit IDs.
- **Caveats** [5]:
  - Resume restores the model and agent. It does **not** restore `--settings`, `--mcp-config`, `--plugin-dir`, `--fallback-model` or `--add-dir`, so the runner must pass them again on every resume.
  - Under `-p`, the permission mode is not restored either, so pass it again.
  - Transcripts live in `~/.claude/projects/<cwd-slug>/<id>.jsonl`, so resume from the same working directory.
- **There is no lock against a double resume.** "If you resume the same session in two terminals without forking, messages from both interleave into one transcript" [5]. **The runner must hold a lock per session ID.**
- **Compaction happens in `-p`.** In a local test, `CLAUDE_CODE_AUTO_COMPACT_WINDOW=100000` and `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=50` were set on one `-p` run that read a 269 KB file. The run compacted itself. The hook log showed `PreCompact (trigger=auto)` → `SessionStart (source=compact)` → `PostCompact`, and the run ended with `success` [2]. The docs list the variables but do not say whether they apply in `-p` [6][7]. Confidence: high (docs plus a local test).

### Q2. Do hooks run in `-p` the same as interactive?

- **Yes, for the events that matter.** A local `-p` run passed hooks only through `--settings <json>`. SessionStart, PreToolUse, Stop and SessionEnd all fired. A PreToolUse hook that exits with code 2 blocked a `Read`, and the JSON result listed it under `permission_denials` [2].
- `-p` runs the project's `.claude/settings.json` hooks even in an untrusted folder, with no trust dialog [3][8].
- **Do not use `--bare`.** It skips hooks, CLAUDE.md, skills and plugins, and it needs an API key [3][4].
- Async hooks that are still running when a `-p` job ends are killed [8]. Hooks that must finish, such as a final-save check, must be synchronous.
- `Stop` fires at the end of each response. `StopFailure` fires on API errors such as `rate_limit` and `authentication_failed`. The Notification hook has `permission_prompt` (after about 6 s) and `idle_prompt` (after about 60 s) [14]. These signals matter most for B.

### Q3. Can each Role have its own configuration?

Yes. All of these settings are per process, so a job per wake gets them for free [4][7]:

| Profile field | How to set it per job |
|---|---|
| Model | `--model <alias or id>`, plus an optional `--fallback-model` |
| Effort | `--effort low\|medium\|high\|xhigh\|max`. The `CLAUDE_CODE_EFFORT_LEVEL` env var overrides the flag. |
| Compaction threshold | `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=<1–100>`: percent of the window. It can only lower the threshold. Or use `--autocompact <tokens>` or `CLAUDE_CODE_AUTO_COMPACT_WINDOW=<100k–1M>` for an absolute size [6][7]. Tested in `-p` [2]. |
| Tools and permissions | `--permission-mode`, `--allowedTools`, `--disallowedTools`, `--tools` |
| Hooks and settings | `--settings <file-or-json>` (up to 2 MiB), `--setting-sources` |
| Role prompt | `--agent <name>` or `--agents <json-or-file>`, `--append-system-prompt` |
| Role identity for hooks | Set an env var on the job process, for example `FACTORY_ROLE=lab-1-dev`. Hooks run as children of Claude Code and see the env. Whether an Agent can fake it is backlog item R2. |
| Spend cap | `--max-budget-usd <amount>`. It works in `-p` only, and spend can go slightly past the cap [4][9]. |

The flag `--effort` and the env var `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` give PRD FR-3 a real mechanism. **FR-3's "compaction threshold" maps to `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`, which can only lower the default threshold.** This partly answers backlog item R4.

Important `-p` permission fact: since 2.1.302, `-p` starts in Manual mode when nothing else sets a mode, and **any call that needs approval is denied, not left waiting** [3]. So a headless job never hangs on a permission prompt. It fails visibly instead. Each Role profile must name its mode and its allowed tools.

### Q4. Cost and token reporting

- `--output-format json` prints one result object [2][3][9]. Fields seen in the local test:
  - Outcome: `type=result`, `subtype` (`success`, `error_max_budget_usd`, `error_during_execution`, `error_max_turns`), `is_error`, `api_error_status`, `terminal_reason`, `result`.
  - Size and timing: `num_turns`, `duration_ms`, `duration_api_ms`.
  - Cost: `session_id`, `total_cost_usd`, `usage` (input, output, cache read and cache write tokens), and `modelUsage.<model>` with `costUSD`, `contextWindow` and `costBasis`.
  - Also `permission_denials`.
- `stream-json` streams events and ends with the same `result` line. Per-message `output_tokens` is a placeholder until the final result [9]. **Recommendation:** run each job with `--output-format stream-json --verbose`, write it to a log file that the tmux window shows, and parse the last line.
- **On resume, `total_cost_usd` is cumulative for the session** (2.1.277+) [9]. The budget ledger must record the change from the previous result, not the sum of all results. The local resume test agreed: $0.0074, then $0.0078 [2].
- **`total_cost_usd` is an estimate, not a bill.** It is computed from a price table on the client [9]. Our test showed `costBasis: "list"` even on a claude.ai plan login [2]. On a plan, "money" is therefore notional list-price spend. **NFR-3's budget should count tokens, or list-price USD, from this field.** That answers backlog item R5 for the CLI path.
- OpenTelemetry is an extra option: `CLAUDE_CODE_ENABLE_TELEMETRY=1` exports `claude_code.cost.usage` and `claude_code.token.usage` [10]. Not needed for v1.

### Q5. How reliable is driving interactive sessions with `tmux send-keys` and `capture-pane`?

- **Sending text is fragile across updates.** On Claude Code 2.1.119 (April 2026), every way of submitting inside a tmux pane failed: 18 key strategies, including Enter, C-m, bracketed paste and paste-buffer. The same binary worked under a plain PTY [15]. We could not confirm which version fixed it. Confidence: medium.
- **Working setups all build the same workaround.** They send literal text with `-l`, wait about 500 ms, send Enter as a separate call, then check `capture-pane` and send Enter again until the text leaves the input box [16][17][32]. One production orchestrator reports that "`send-keys -l <long msg>` often leaves the text UNSENT" without this loop [16].
- A single local trial on 2.1.308 (`send-keys -l`, a 0.5 s wait, then `Enter`) submitted on the first try [2]. That is one trial, not proof.
- **Status no longer needs screen scraping.** `claude agents --json` lists interactive sessions too, with `status` (`busy`, `idle` or `waiting`) and `waitingFor`, for example `"input needed"`. We saw this locally [2][11]. claude-squad still hashes `capture-pane` output and matches prompt text by substring, which breaks when the UI wording changes [18].
- **"Stuck" still has no signal.** A session that stays `busy` too long needs a runner timeout in every option.
- **Long-lived sessions degrade:**
  - Memory growth is reported in long or idle sessions: several GB over hours [19]. Current status is unverified.
  - Idle sessions get 401 errors, or "Please run /login" every few hours, when the OAuth refresh fails [20].
  - An unattended background session "stops making progress once the credential expires" [21].
  - The common workaround is a watchdog that restarts and resumes the session [16]. That brings B back to A's recovery path anyway.
- **A cleaner way to send text exists, but it is unproven.** Cross-session messaging (2.1.224+) gives every session, `-p` included, a Unix inbox socket. A script may post to it. An idle session starts a new turn, and a busy session reads the message between tool calls [12]. The message format past the auth line is not documented. This is a spike, not a plan.

### Q6. Plan login or API key for many parallel headless sessions?

- **A plan login works for `-p` and the SDK. Jobs use the plan's limits.** Anthropic paused the changes it had announced for SDK and `-p` usage from 15 June 2026. The latest notice is dated 7 October 2026 [22]. Verified by a direct read.
- `claude setup-token` creates a one-year OAuth token for `CLAUDE_CODE_OAUTH_TOKEN`, meant for "CI pipelines and scripts" [21]. This avoids the login-expiry problem in Q5. **Use it for the runner.**
- **Terms risk:** OAuth is for "ordinary use of Claude Code and other native Anthropic applications". "Advertised usage limits for Pro and Max plans assume ordinary, individual usage of Claude Code and the Agent SDK". Anthropic may enforce "without prior notice" [24]. Running the unmodified `claude` binary yourself is in the intended zone. A dozen parallel unattended Roles is a grey area (our inference).
- **Limits:** plans have a 5-hour session limit and a weekly limit, shared across Claude and Claude Code, plus model-family limits [23][25].
  - Parallel sessions add up: "running ten agents in parallel uses quota roughly ten times as fast" [11].
  - When a limit hits, Claude Code blocks requests until the reset. Automatic wait-and-continue is documented only for interactive plan sessions [25].
  - `CLAUDE_CODE_RETRY_WATCHDOG=1` retries 429 and 529 errors without end in unattended sessions [25].
  - **How a `-p` job exits on a plan limit is not documented.** That needs a spike.
- **With an API key,** `ANTHROPIC_API_KEY` wins over a plan login in `-p` [21]. Opus-class Start tier allows 1,000 RPM, 2M ITPM and 400k OTPM, and cached reads do not count toward ITPM [26]. Max and Team plans include monthly API credits that work only through an API key from the linked Console org [31].
- Local fact: this machine logs in with a claude.ai **Team** organization [2]. On Team, Channels are blocked by default [13], and the Consumer-terms limits for Pro and Max do not apply directly. Check the Team usage terms (spike).

## Trade-off table

Scores run from 1 (poor) to 5 (strong). Weights come from the requirements frame. The scores are the lead's judgment from the evidence above, and you can change the weights.

| Criterion (weight) | A Job per wake | B Always-on + send-keys | C Mixed | D1 SDK driver | E Native `--bg` |
|---|---|---|---|---|---|
| **Gate: in tmux** | Pass: each job runs in a tmux window | Pass | Pass | Pass only if each job script has its own tmux window | **Fail**: runs under the Claude supervisor, not tmux. `claude attach` can be viewed from a pane. |
| **Gate: hooks enforce** | Pass, tested in `-p` [2] | Pass | Pass | Pass: settings hooks plus in-process callbacks [27] | Pass |
| Crash, no Story lost or doubled (5) | **5**: the runner owns the job state, the session ID is set before start, one job is one loop step, and the job is resumed or re-run | 3: process death, memory growth and login expiry need a watchdog and resume, plus screen state | 3: both paths | **5**: same as A | 3: research preview with heavy churn. Idle processes stop after about 1 h but resume on reply [11]. |
| Help ladder 5 min, health check 15 min (3) | 4: about 30 s poll plus a few seconds of job start. The helper "working on it" reply comes from a short job. | 4: instant if idle. A busy helper sees the text only after its turn. | 4 | **5**: same as A, and streaming input can push a Help Request into a running job [27] | 3: no scripted send to a running session [11] |
| Pause and resume (3) | **5**: stop spawning. A running job finishes its step, which matches FR-2 exactly. | 3: stop sending. A mid-turn stop needs an Esc key press. | 3 | **5** | 3 |
| Budget stop and cost per session (4) | **5**: `total_cost_usd` and tokens per job, plus a `--max-budget-usd` cap per job | 2: no per-turn result. Needs OTel or transcript parsing. | 3 | **5**: `total_cost_usd` per result, plus `maxBudgetUsd` [27] | 2 |
| Per-Role model, effort, compaction (3) | **5**: flags and env per process, tested [2] | 5: set at launch | 5 | 5 | 4: per-dispatch flags. Env vars come from the supervisor. |
| Per-Epic session and handover (3) | 4: `--resume` per wake. Flags must be passed again. New ID at the Epic boundary. | 4: restart the pane | 4 | **5**: `resume` or `sessionId` options, and a typed API | 4 |
| Robust to Claude Code updates (4) | 4: documented flags and JSON | 2: TUI keystroke handling broke in 2.1.119 [15] | 2 | 4: the SDK bundles a CLI build that matches its version [27] | 2: research preview |
| Build effort (3) | 4: shell or Python loop, plus flags | 2: send, retry and verify loops, plus status hooks and a watchdog | 1: two drivers | 3: a Node or Python dependency and more code | 4 |
| Token efficiency (3) | 3: each fresh job writes about 35k tokens of system-prompt cache. Resumes read the cache, and the 1-hour cache TTL covers a 15-minute cadence [2]. | 4: warm context, but contexts grow | 4 | 4: a long-lived streaming job can stay warm | 4 |
| What the User can watch (2) | 3: a stream-json log tail in each tmux window | **5**: the live TUI | 4 | 2: logs only, unless the script renders them | 4: agent view |
| **Weighted total (max 190)** | **167 (88%)** | 132 (69%) | 131 (69%) | 171 (90%) | 130 (68%), fails the tmux gate |

D1 scores a little higher than A. D1 only fits tmux under a looser reading of T1, though, and it adds a dependency and more code. The two options share the same state model, so you can start with A and change to D1 later at low cost.

## Recommendation

**Choose A, job per wake, built behind a small `SessionDriver` seam. D1 (the Agent SDK) is the named runner-up.** Confidence: high for A's mechanics, which the local tests confirmed. Confidence is medium for the plan-limit behaviour, which is unverified.

How A meets each requirement:

1. **Runner loop (no tokens).** A plain script, about every 30 s:
   - It reads `.factory/` and computes ready jobs: Story steps, Help Requests waiting for a helper, Leader health check due, Administrator daily review, budget state.
   - It writes a job record `.factory/runner/jobs/<job-id>.json` with the fields `role`, `story`, `step`, `session_id` (a UUID it created), `state=starting` and `attempt`.
   - It runs `tmux new-window -n <role>-<job> "claude -p … --session-id <uuid> | tee <log>"`. A resume job uses `--resume <id>` instead.
2. **No Story lost or done twice (FR-2, FR-7).**
   - Claim a Story by an atomic file operation plus a commit before the job starts.
   - One job is one loop step.
   - On runner start, any job left in `starting` or `running` with no result line is either resumed (same `session_id`, prompt "continue from your last saved state") or marked failed and re-run, according to an idempotent step rule.
   - Keep one lock per `session_id`, because Claude Code has none [5].
3. **Help ladder (FR-34).** A new Help Request becomes a short job for the helper Role within one poll. The job either answers or writes "working on it, need N min". The runner checks the 5-minute deadline against channel timestamps and moves the request up a step. Time is kept by the script, not by an Agent.
4. **Health check (FR-27).** Every 15 minutes the runner builds a cheap health digest (stuck claims, stale jobs, CI status). Then it resumes the Leader's Epic conversation with that digest. The 1-hour prompt-cache TTL keeps a 15-minute cadence cheap [2].
5. **Per-Epic sessions (FR-35, FR-36).**
   - Leader and Supervisor each have one `session_id` per Epic, stored in `.factory/`.
   - At the Epic boundary, the runner sends one last "write Handover Note and final save" job on the old ID.
   - Then it starts a new ID whose first prompt is "read your Handover Note first".
6. **Budget (NFR-3).**
   - The runner adds up the change in tokens or list-USD from each job's final result.
   - At 90%, it starts no new Story jobs. At 100%, it starts no new jobs, and running jobs end at their step boundary.
   - Each job also gets `--max-budget-usd` set to the remaining amount as a hard stop.
7. **Per-Role profile (FR-3).** `.factory/profiles/<role>.json` maps to `--model`, `--effort`, `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`, `--permission-mode`, `--allowedTools`, `--settings` (hooks) and `--agent`. The runner passes all of them again on every resume.
8. **Auth.** Use `claude setup-token` → `CLAUDE_CODE_OAUTH_TOKEN` in the runner env, and set `CLAUDE_CODE_RETRY_WATCHDOG=1`. Keep an API-key profile ready as a fallback.

**When D1 wins instead:**
- You need to push messages into a running job: a Help Request answer, or a pause signal in the middle of a step.
- Or per-wake start-up cost proves too high.
- Or you want typed results without parsing JSON lines.

The `SessionDriver` interface makes the change local. It has four calls: `start(profile, prompt, session_id)`, `resume(session_id, prompt)`, `status(job)` and `stop(job)`.

**The strongest argument against A:** a live Leader reacts at once and keeps a warm context. A cold `-p` job pays start-up time and a cache write on each fresh start, and nobody can talk to it mid-step. Answer: the Leader's work in the PRD is event-driven with 5- and 15-minute bounds, so a 30-second poll is well inside them. The resumed conversation keeps the context, and the prompt cache keeps it cheap.

**Cheapest hedge:** build the `SessionDriver` seam first. Then run the spike list below on one Lab before you add the second Lab.

## Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Plan limits or policy tighten for unattended `-p` or SDK use [22][24] | The Factory stops, or the account gets flagged | Use the token budget. Keep an API-key profile ready and switch the driver env. Keep the number of parallel jobs low (v1 has 1–2 Labs). |
| Double resume of one session | Two transcripts mix, and the Story is done twice | A runner lock per `session_id`. Never use `--continue`. |
| Flags are not restored on resume [5] | Hooks or permissions are missing on later wakes, and the holdout block fails open | The driver always builds the full flag set from the profile. Test that a resumed job still blocks a holdout read. |
| `-p` exit behaviour on a plan limit is undocumented | The runner treats a limit as a crash and retries in a tight loop | Read `is_error`, `api_error_status` and a `StopFailure` hook. Back off until the reset time. |
| Notional "money" on a plan | The User reads list-price USD as real spend | Label the budget "tokens / list-price USD" in status and the Inbox. |
| Claude Code release churn (many behaviour fixes per month in agent view [11]) | Flags or JSON fields change | Pin the Claude Code version for the Factory. A smoke test on each upgrade runs resume, the hook block, compaction and the cost fields. |
| Mac sleep or shutdown | Jobs stop | Run the runner under `caffeinate`. Crash recovery on wake follows rule 2. |

## Verified facts (source and date)

All web sources were accessed on 2026-10-29. Anthropic doc pages are live and undated. Local tests ran on Claude Code 2.1.308, macOS, tmux 3.6b.

| Fact | Status | Sources |
|---|---|---|
| `claude -p --resume <id>` continues one conversation across processes | verified (docs plus local test) | [2][3] |
| Hooks fire in `-p`, and a PreToolUse exit 2 blocks a tool, even with hooks passed only through `--settings` | verified (local test plus docs) | [2][8] |
| Auto-compaction fires inside `-p`. Per-process env thresholds work. PreCompact and PostCompact fire. | verified (local test plus docs) | [2][6][7] |
| `--effort`, `--model`, `--autocompact`, `--max-budget-usd`, `--session-id`, `--agents` and `--settings` exist in 2.1.308 | verified (local `--help` plus docs) | [1][4] |
| The JSON result has `total_cost_usd`, `usage`, `modelUsage.costBasis`, `num_turns`, `subtype` and `is_error`. Cost is a list-price estimate and is cumulative on resume. | verified | [2][9] |
| `claude agents --json` shows interactive and background sessions with `status` busy, idle or waiting | verified (local plus docs) | [2][11] |
| `-p` starts in Manual mode, and calls that need approval are denied rather than left waiting | single source | [3] |
| `-p` and the SDK on a plan use plan limits. The June 2026 change is paused. | verified (lead re-read) | [22] |
| Agent view (`--bg`) is a research preview. It has no scripted send. Idle unattached processes stop after about 1 h. It needs workspace trust. | verified (docs plus local) | [2][11] |
| Cross-session inbox sockets exist for interactive and `-p` sessions | single source; wire format unknown | [12] |
| tmux send-keys submission broke in 2.1.119 | unverified (issue mirror, fix version unknown) | [15] |
| Long-lived sessions grow memory to many GB | unverified (issue reports; current status unknown) | [19] |
| Bounded Enter-retry loops make send-keys reliable in production | single source | [16][17] |

## Unknowns that need a spike

1. **Plan-limit behaviour in `-p`:** the exit code, `subtype` and `api_error_status` when the 5-hour or weekly limit hits, and whether `CLAUDE_CODE_RETRY_WATCHDOG` makes a `-p` job wait for hours.
2. **Resume after a killed job:** `kill -9` a `-p` job in the middle of a tool call, then `--resume` it. Check whether the transcript is complete, whether the half-done tool repeats, and whether `SessionEnd` or the final save is skipped (as FR-36 expects).
3. **Hooks on resume:** check that a resumed job with the profile's `--settings` still blocks holdout reads, including through `Bash cat` (R3).
4. **Per-wake overhead:** measure the tokens and seconds a fresh job and a resumed Leader job cost with the real Factory CLAUDE.md, skills and plugins loaded. The test here was about 35k cache-write tokens for a minimal job.
5. **Policy fit:** check whether the Team plan's usage terms allow about 5–12 unattended parallel `-p` jobs from one seat. Also check whether `setup-token` works for a Team seat.
6. **SDK seam:** a one-day D1 prototype. One Lab step through `@anthropic-ai/claude-agent-sdk` with streaming input. Push a message mid-step and compare the cost result with A.
7. **Cross-session socket:** the message format for a script posting into a running session. This is only needed if mid-step injection is ever wanted without the SDK.
8. **Mac sleep:** what happens to a running `-p` job and its API call across sleep, and whether to require `caffeinate`.

## Cross-dimension insights

- The feature that makes B look better (a live session you can watch) is cheap to add to A: tail each job's stream-json log in its tmux window. The features that make A better (a cost per job, clean exits, no keystroke races) are hard to add to B.
- Long-lived sessions need scheduled restarts anyway (memory, login expiry, Epic handover). So "always-on" in practice means "restart plus resume on a timer", which is A with extra steps.
- The plan-versus-API-key question does not change the paradigm. It only changes env vars in the driver. The paradigm decides how easy it is to stop on budget, and A is the easiest.

## Source appendix

| # | Supports | Publisher | Pub date | Accessed | Confidence |
|---|---|---|---|---|---|
| [1] | CLI flags and subcommands in 2.1.308 (`--help`, `agents`, `attach`, `logs`, `respawn`, `stop`) | [Local CLI output, Claude Code 2.1.308 (cli-reference)](https://code.claude.com/docs/en/cli-reference) | 2026-10-29 | 2026-10-29 | high |
| [2] | Local experiments E1–E7: hooks in `-p`, resume, compaction in `-p`, JSON cost fields, `--bg`, `agents --json`, a send-keys trial, the auth method | [Local tests by the research lead (headless docs for context)](https://code.claude.com/docs/en/headless) | 2026-10-29 | 2026-10-29 | high (send-keys trial: low, n=1) |
| [3] | Headless resume example, hooks in `-p`, `--bare`, Manual mode in `-p` | [Anthropic — Headless mode](https://code.claude.com/docs/en/headless) | undated (live) | 2026-10-29 | high |
| [4] | Flags: `--session-id`, `--effort`, `--max-budget-usd`, `--agents`, `--settings` | [Anthropic — CLI reference](https://code.claude.com/docs/en/cli-reference) | undated (live) | 2026-10-29 | high |
| [5] | Transcript path, what resume does not restore, interleaving without a lock | [Anthropic — Sessions](https://code.claude.com/docs/en/sessions) | undated (live) | 2026-10-29 | high |
| [6] | `CLAUDE_CODE_AUTO_COMPACT_WINDOW` and `--autocompact` precedence | [Anthropic — Model configuration](https://code.claude.com/docs/en/model-config) | undated (live) | 2026-10-29 | high |
| [7] | `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`, `CLAUDE_CODE_EFFORT_LEVEL`, `CLAUDE_CONFIG_DIR` | [Anthropic — Environment variables](https://code.claude.com/docs/en/env-vars) | undated (live) | 2026-10-29 | high |
| [8] | Hook events, `-p` behaviour, async hooks killed at teardown | [Anthropic — Hooks reference](https://code.claude.com/docs/en/hooks) | undated (live) | 2026-10-29 | high |
| [9] | `total_cost_usd` is an estimate and cumulative on resume; `--max-budget-usd` behaviour; result subtypes | [Anthropic — Agent SDK cost tracking](https://code.claude.com/docs/en/agent-sdk/cost-tracking) | undated (live) | 2026-10-29 | high |
| [10] | OTel metrics `claude_code.cost.usage` and `claude_code.token.usage` | [Anthropic — Monitoring usage](https://code.claude.com/docs/en/monitoring-usage) | undated (live) | 2026-10-29 | high |
| [11] | `--bg` agent view: research preview, supervisor, 1-hour idle stop, no scripted send, quota scaling, version churn | [Anthropic — Agent view](https://code.claude.com/docs/en/agent-view) | undated (live; history to v2.1.299) | 2026-10-29 | high |
| [12] | Cross-session inbox socket, `-p` sessions bind it, scripts may post | [Anthropic — Cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging) | undated (live; v2.1.224+) | 2026-10-29 | medium |
| [13] | Channels: research preview, Team and Enterprise blocked by default, dev flag for custom channels | [Anthropic — Channels](https://code.claude.com/docs/en/channels) | undated (live) | 2026-10-29 | high |
| [14] | Notification matcher timings, Stop and StopFailure | [Anthropic — Hooks guide](https://code.claude.com/docs/en/hooks-guide) | undated (live) | 2026-10-29 | high |
| [15] | 2.1.119 ignored all tmux submit keys | [claudeissues.com mirror of anthropics/claude-code#52812](https://claudeissues.com/issue/52812-bug-v2-1-119-repl-ignores-all-submit-keystrokes-when-stdin-is-a-tmux-pane) | 2026-04-24 | 2026-10-29 | medium |
| [16] | send-keys leaves text unsent; Enter-retry loop; watchdog with resume | [autonomic.zone — cc-ci-orchestrator](https://git.autonomic.zone/recipe-maintainers/cc-ci-orchestrator/src/commit/71a4a1fea421b01a64d6875afe2162e5da52c6d2) | 2026-05-30 | 2026-10-29 | medium |
| [17] | Nudge protocol: literal text, 500 ms wait, Escape, Enter with retry | [GitHub — nmelo/gasnudge](https://github.com/nmelo/gasnudge) | undated | 2026-10-29 | medium |
| [18] | claude-squad scrapes `capture-pane` and matches prompt substrings | [GitHub — smtg-ai/claude-squad tmux.go](https://raw.githubusercontent.com/smtg-ai/claude-squad/main/session/tmux/tmux.go) | undated (main branch) | 2026-10-29 | high |
| [19] | Memory growth in long or idle sessions (#18859, #33380 and others) | [GitHub — anthropics/claude-code issue #33380](https://github.com/anthropics/claude-code/issues/33380) | 2025-10 to 2026-03 | 2026-10-29 | low |
| [20] | OAuth refresh failure and "Please run /login" every few hours | [GitHub — anthropics/claude-code issue #54443](https://github.com/anthropics/claude-code/issues/54443) | ~2026-04 | 2026-10-29 | medium |
| [21] | `setup-token` and `CLAUDE_CODE_OAUTH_TOKEN`; credential precedence; expiry stops unattended sessions | [Anthropic — Authentication](https://code.claude.com/docs/en/authentication) | undated (live) | 2026-10-29 | high |
| [22] | `-p` and SDK use plan limits; June 2026 changes paused | [Anthropic Support — Use the Claude Agent SDK with your Claude plan](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan) | 2026-10-07 (latest notice) | 2026-10-29 | high |
| [23] | Plan 5-hour and weekly limits shared with Claude | [Anthropic Support — Use Claude Code with your Pro or Max plan](https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-or-max-plan) | updated Oct 2026 | 2026-10-29 | high |
| [24] | OAuth "ordinary use"; limits assume "ordinary, individual usage"; enforcement without notice | [Anthropic — Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance) | undated (live) | 2026-10-29 | high |
| [25] | Limit error messages; block until reset; `CLAUDE_CODE_RETRY_WATCHDOG` | [Anthropic — Errors](https://code.claude.com/docs/en/errors) | undated (live) | 2026-10-29 | high |
| [26] | API tier RPM, ITPM and OTPM; cached reads not counted | [Anthropic — API rate limits](https://platform.claude.com/docs/en/api/rate-limits) | undated (live) | 2026-10-29 | high |
| [27] | SDK runs the CLI binary; resume, hooks, effort and `maxBudgetUsd` options; streaming input | [Anthropic — Agent SDK TypeScript reference](https://code.claude.com/docs/en/agent-sdk/typescript) | undated (live) | 2026-10-29 | high |
| [28] | Archon: YAML workflows, attention items, drives Claude Code, no tagged releases | [GitHub — coleam00/Archon](https://github.com/coleam00/Archon) | live repo | 2026-10-29 | medium |
| [29] | `/loop` scope and 7-day expiry; cloud routines 1-hour minimum with no local files | [Anthropic — Scheduled tasks](https://code.claude.com/docs/en/scheduled-tasks) | undated (live) | 2026-10-29 | high |
| [30] | Gas Town: tmux-based orchestrator of many Claude Code agents | [heise online — Gas Town](https://www.heise.de/en/background/Full-Control-Gas-Town-Orchestrates-Ten-or-More-Coding-Agents-11178824.html) | 2026 | 2026-10-29 | medium |
| [31] | Max and Team monthly API credits, usable only through an API key | [Anthropic Support — Monthly API credits for Max and Team plans](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-and-team-plans) | undated (recent) | 2026-10-29 | high |
| [32] | Bracketed paste and clear-before-insert races in a tmux front end | [casehub.org — Claudony blog](https://casehub.org/claudony/blog/2026/04/09/the-compose-took-five-tries/) | 2026-04-09 | 2026-10-29 | medium |

## Staleness map

Re-check dates come from `recon_kit.py staleness` with these windows: version-compat 1 month, policy and limits 3 months, ecosystem 6 months, pattern 24 months.

| Claim | Class | Pub date | Re-check by |
|---|---|---|---|
| `-p` resume, hooks, compaction and flags (2.1.308) | version-compat | 2026-10-29 | 2026-11-29 |
| JSON cost fields, cumulative cost on resume | version-compat | 2026-10-29 | 2026-11-29 |
| Agent view `--bg` behaviour | version-compat | 2026-10-29 | 2026-11-29 |
| Cross-session inbox socket | version-compat | 2026-10-29 | 2026-11-29 |
| `-p` and SDK use plan limits; June 2026 change paused | policy | 2026-10-07 | 2027-01-07 |
| Plan and API limits | limits | 2026-10-29 | 2027-01-29 |
| tmux send-keys broke in 2.1.119 | ecosystem | 2026-04-24 | **stale now** (2026-10-24) |
| Long-session memory growth | ecosystem | 2026-03 | **stale now** (2026-09-01) |
| Job-per-wake versus always-on pattern | pattern | 2026-10-29 | 2028-10-29 |

Two claims against option B are already past their window. They are flagged unverified above, and B loses on other criteria without them. The earliest forward re-check is **2026-11-29**. On that date, run the smoke test (resume, hook block, compaction, cost fields) on the current Claude Code version. A selection report older than two quarters (after 2027-04-29) needs a Refresh before anyone acts on it.
