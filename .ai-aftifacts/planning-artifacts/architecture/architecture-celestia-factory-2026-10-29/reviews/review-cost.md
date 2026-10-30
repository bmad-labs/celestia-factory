# Cost Review — Architecture Spine, Celestia Factory

Lens: tokens and list-price USD per merged PR (SM-6), daily budget (NFR-3), and plan-limit use on one claude.ai Team seat.
Reviewed: `ARCHITECTURE-SPINE.md` (draft), `.memlog.md` (to 23:05), `research/runner-tradeoffs.md`, `research-backlog.md`, PRD (FR-3, FR-6, FR-8 – FR-11, FR-23 – FR-27, FR-34, FR-35, NFR-3, SM-6) and addendum G, L, M; installed `bmad-build-auto`, `github-sync` and `bmad-deep-recon` skills; the User's `~/.claude` setup.
Other reviews are not repeated. Where a finding touches one, this review gives only the cost view and points to it.

## Verdict

**The spine as drafted would cost roughly $130 list-price per merged PR, about $780 per day at 6 PRs/day with two Labs. Most of it is avoidable without changing a [USER] decision.** About 80 % of the spend comes from four things the spine leaves at their defaults: every Role runs Opus 5.5 at high effort; contexts grow to about 967K tokens before they compact; the runner wakes LLM sessions on timers for work a script can do; and the same diff gets reviewed by four same-model lenses, then by the Supervisor, then again in every Review Cycle. With the changes below, the same output costs about **$25 per merged PR, about $150 per day**. Always-on sessions are not the cost problem in themselves. An idle session costs nothing. The cost comes from waking a session with a large context.

All numbers are a rough model (±2×), not measurements. Assumptions are in §2. R16 and R26 should replace them with measured values.

## 1. Prices and caching rules used (checked 2026-10-29)

| Model | Input | Cache write 5 m | Cache write 1 h | Cache read | Output |
| --- | --- | --- | --- | --- | --- |
| Opus 5.5 | $4 | $5 | $8 | **$0.20** (0.05×) | $20 |
| Sonnet 5.5 | $2 | $2.50 | $4 | **$0.10** (0.05×) | $10 |
| Haiku 5.5, prompt ≤ 100K | $0.10 | $0.125 | $0.20 | $0.01 | $0.50 |
| Haiku 5.5, prompt > 100K | $0.50 | $0.625 | $1 | $0.05 | $2.50 |

Per MTok, list price [P1]. Facts that drive this review:

- **1M context is the default** for Opus 5.5, Sonnet 5.5 and Haiku 5.5. **Sessions auto-compact at about 967K tokens** unless a smaller window is set [D3]. (Versions review F9 quotes a 200K boundary. That applies only with `CLAUDE_CODE_DISABLE_1M_CONTEXT=1`.)
- **`CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` is a percentage of the auto-compact window and can only lower it.** The absolute window is set with `CLAUDE_CODE_AUTO_COMPACT_WINDOW` or `--autocompact` (100K – 1M) [D3].
- **TTL on a subscription within plan usage:** the main conversation gets 1 h. Subagents, compaction and other helpers get 5 m. On usage credits or an API key, everything gets 5 m. You can set this with `promptCacheTtl` / `CLAUDE_CODE_PROMPT_CACHE_TTL` and `subagentPromptCacheTtl` [D2].
- **Cache scope is per directory and per model.** Switching models re-reads the whole conversation uncached. On the 5.5 models, **changing effort keeps the cache** [D2].
- **A delivered cross-session message to an idle session starts a new turn that sends the full context.** So does each `/loop` fire. Prompt suggestions add one more request after every response, mostly cache reads of the full context [D1, D4]. `crossSessionInbound` can be `accept`, `hold` or `refuse`. `SendMessage` `notify_when_idle` subscribes "without starting a turn or spending tokens" [D4].
- Thinking tokens bill as output. The 5.5 models default to `medium` effort in Claude Code. The User's global `effortLevel: high` and `modelSettings.claude-opus-5-5.effortLevel: high` raise every session unless the runner passes `--effort` [D3, local `~/.claude/settings.json`].
- `/usage` and status-line `cost.total_cost_usd` are list-price estimates. They **reset to $0 when `/clear` starts a new session** [D1, D5]. Status-line `rate_limits.five_hour/seven_day` appear **only for Pro and Max**, not Team [D5].
- Reference: Anthropic reports about **$13 per developer per active day** in enterprise use, under $30 for 90 % of users [D1].

## 2. Cost model (baseline vs proposed)

Assumptions: two Labs; 6 merged PRs per day; 2 Supervisor review cycles per PR; about 3K new input tokens per request; output per request of 0.8K / 1.5K / 2.5K at low / medium / high effort; subscription TTLs. The baseline is the spine as written: no Profile values beyond the defaults (Team default model is Opus 5.5 [D3]); the User's global effort is high; the default 967K window; no `/clear`; and board sync and health check as LLM turns.

| Where tokens go | Baseline / PR | Proposed / PR |
| --- | --- | --- |
| Dev main session (context carries earlier Stories) | $9.8 | $2.6 |
| Dev implementation subagent | $11.9 | $5.9 |
| Dev review lenses (4 lenses × 1.5 passes) | $11.3 | $2.4 |
| Extra Review Cycle (`bmad-build-auto` again) | $19.8 | $3.3 |
| App Validator | $8.2 | $1.0 |
| Supervisor, 2 cycles | $12.3 | $6.3 |
| Leader: dispatch, comment threads | $3.1 | $0.7 |
| Leader: `github-sync` on each status change | $11.6 | $0 |
| Help ladder | $4.2 | $0.5 |
| **Story-driven subtotal** | **$92** | **$23** |

| Fixed daily cost | Baseline / day | Proposed / day |
| --- | --- | --- |
| Leader 15-min health check + "sync each loop" (96/day) | $118 | $1.8 |
| Cache re-warm after > 1 h idle (10/day) | $32 | $3.6 |
| Administrator daily run | $26 | $2.7 |
| Prompt suggestions on every turn end | $24 | $0 |
| Interviews, chatter, deep-recon, PO + Architect | $28 | $5.7 |
| **Fixed subtotal** | **$228** | **$14** |
| **All-in per merged PR** | **≈ $130** | **≈ $25** |

Savings per lever, each applied alone to the baseline: Role models 45 %, context discipline 31 %, timer wakes to scripts 23 %, review dedup 14 %, prompt suggestions off 3 %, scripted holdouts 3 %, ladder and chatter rules 3 %, Administrator digest 3 %. The levers overlap, so the shares do not add up. Applied in sequence they reach −81 %.

## 3. Findings, ranked by savings

### K1 — Every Role defaults to Opus 5.5 at high effort [≈ 45 %]

- **Where tokens go:** FR-3 promises Profiles, but the spine fixes no values. A Team login defaults to Opus 5.5. The User's global settings push effort to `high`. `bmad-build-auto` step-04 says "All review subagents must run at the same model capability as the current session", so the Dev model multiplies across 1 implementation and 4 review subagents per pass. The Dev Agent accounts for about 60 % of story-driven spend.
- **Size:** Opus → Sonnet halves every price (input, cache, output). Moving Dev, App Validator, Leader and Administrator to Sonnet 5.5 saves about $350/day at baseline context sizes.
- **Smallest change:** the proposed Profile table in §4 becomes the shipped default. The runner always passes `--model` and `--effort` explicitly, because an explicit value beats saved settings [D3]. **Dev Agent = Sonnet 5.5 and Supervisor = Opus 5.5** meets FR-9 ("Supervisor uses a different model") with the stronger model on the review side. Rubric L5's start check (refuse equal models) also covers this.
- **Trade-off:** Dev code quality may drop on hard Stories. Watch SM-5 (first-pass approval), SM-8 (holdout pass) and SM-3. The fallback, through an Administrator Proposal: Dev = Opus 5.5 medium and Supervisor = Fable 5.1. Reviews are a small share of spend, so a costlier reviewer is affordable. Do not use `opusplan` (each plan-mode toggle is a model switch and a cold cache [D2]). Do not use the experimental advisor tool on the Dev Agent in v1: an Opus advisor inside the Lab weakens the "different blind spots" reason for FR-9.
- **Plan limits:** spreading Roles across two model families also spreads load across the model-specific limits ("You've hit your Opus limit") [D1].

### K2 — Contexts grow to ~967K before compaction; nothing clears at task boundaries [≈ 31 %]

- **Where tokens go:** every request re-reads the whole context. In a long session that compacts only at 967K, the average context is about 490K. On Opus that is about $0.10 of cache reads per request, before any new work. The heaviest cases are:
  - the Dev Agent and App Validator, which run many Stories in one session (memlog, [USER] session lifetime; R35);
  - the Supervisor, which reviews many PRs in one Epic session;
  - the Leader, woken 96 times a day;
  - the Administrator, which is never restarted.

  The same large context makes two other costs worse. A re-warm after more than 1 h idle rewrites the whole context at the 1 h write rate ($8/MTok on Opus, so ≈ $3.20 at 400K). Each prompt suggestion reads the whole context again.
- **Size:** cutting the average context from about 450K to about 70–120K saves about $240/day on its own.
- **Smallest change (within the [USER] always-on decision; no process stops):**
  1. **Profile field `autocompact_window` (tokens) is required.** Map it to `CLAUDE_CODE_AUTO_COMPACT_WINDOW`. Keep `autocompact_pct` as a percentage of that window. Versions F9 proposed the field for clarity; the cost reason is that a percentage of 1M is far too high.
  2. **Convention: `/clear` at each task boundary, after the FR-36 final save.**
     - Dev Agent and App Validator: before each Story.
     - PO Agent and Architect Agent: after each Plan PR or Blueprint Change PR.
     - Administrator: at the start of each daily run.
     - Supervisor: each PR review runs in a **fresh subagent** (`model: opus`). The main Supervisor session holds only threads and cycle counts. This also closes reconcile A6 (review isolation) at no extra cost.
     - Leader: compacts at its window and restarts per Epic (FR-35).
  3. **AD-1 addendum:** `/clear` gives the conversation a new session id. A `SessionStart` hook (`source=clear`) reports the new id to the runner's session registry, so `--resume <id>` targets the live conversation.
- **Trade-off:** in-session memory is lost at each boundary. The FR-36 save, the Lab Wiki and Diaries must carry it. This is already the PRD's intent: FR-35 restarts the Leader and Supervisor for the same reason. Compaction itself is cheap while the cache is warm [D2].
- **Haiku trap:** a Haiku 5.5 prompt over 100K tokens costs 5× more. Any Haiku Profile must use `autocompact_window = 100000` (the minimum) and `pct ≤ 80`. The runner should refuse a Haiku Profile with a larger window.

### K3 — Timer-driven LLM turns: health check every 15 min, `github-sync` "each runner loop" and on every status change [≈ 23 %]

- **Where tokens go:**
  - FR-27 plus memlog "Leader runs github-sync … when the runner asks each loop" means at least 96 Leader wakes per day, each at the Leader's full context.
  - The `github-sync` skill is an 18 KB interactive workflow. Its rule 1 is "Never sync automatically … waiting for explicit approval". Its rule 4 is "Read the file. Write the body. No shortcuts", which means the LLM reads every Story file. It also runs on each of about 5 status changes per Story.
  - The deferred wake options (`/loop` inside a session) would add a full-context turn per fire [D1].
- **Size:** about $120/day at baseline from timers alone, plus about $70/day from sync per status change.
- **Smallest change — new AD-14, "No timer-driven LLM turns":** the runner wakes an Agent only for an event that needs judgment. These become scripts the runner runs:
  - **Health digest (FR-27):** stuck claims, claims with no progress, CI red on staging, merged Blueprint or Proposal PRs, Help Requests past their clock. The Leader is woken only when the digest is not empty. If FR-27 must be read as "the Leader looks every 15 min", send a one-line digest. That costs about $0.03 per check at a 100K Sonnet context.
  - **Board status:** a `factory board set-status <story> <status>` script (`gh project item-edit`). The runner calls it whenever a status changes in `stories/*.md` on staging or in `.factory/runs/`. `github-sync` (an LLM turn) runs only after a Plan PR merges, to create or refresh issue bodies.
  - **Waits:** CI waits use `gh run watch` in the runner. "Tell me when X is done" uses `notify_when_idle`, not polling.
- **Trade-off:** less LLM judgment in routine checks, and the digest must cover every FR-27 condition. FR-6 already deviates (memlog). The PRD should say that "the board syncs" is a script.

### K4 — The same diff is reviewed three or four times, and again on every Review Cycle [≈ 14 %]

- **Where tokens go:**
  - `bmad-build-auto` runs 4 review subagents per pass (`customize.toml`): Blind Hunter, Edge Case Hunter, Verification Gap, Intent Alignment. Blind Hunter must "find at least N issues" (N = ⌊√kB + 1⌋, up to 10), and the main session then verifies every finding by reading code.
  - Then the Supervisor reviews every line (FR-9), and the App Validator re-checks the ACs.
  - Each Review Cycle (up to 5, FR-11) sends the Story back through the Lab. If that is a full `bmad-build-auto` run, all 4 lenses run again.
  - Intent Alignment duplicates the Supervisor's Story and Blueprint check, and a same-model lens adds less than the different-model Supervisor.
- **Size:** about $110/day.
- **Smallest change:**
  1. Add `_bmad/custom/bmad-build-auto.toml` (a config override; the skill is not edited, and the file is Protected). Keep `edge-case-hunter` and `verification-gap`. Set `blind-hunter` and `intent-alignment` to an empty `instruction`, which "disables" them (per the file's own comments).
  2. Review-Cycle fixes use the FR-8 **lighter loop**: the Dev patches against the open threads, runs only the verification-gap lens, and the App Validator re-runs the affected ACs plus all holdouts. It never skips the App Validator or the Supervisor.
  3. Option for the User (it changes how FR-9 reads): from cycle 2 on, the Supervisor reviews the diff since the last reviewed SHA plus the open threads, not the whole PR again.
- **Trade-off:** fewer adversarial findings before the PR. The different-model Supervisor covers them. If SM-5 drops, the Administrator can re-enable a lens by Proposal.

### K5 — Session defaults that burn tokens in unattended sessions [≈ 3 %, trivial to fix]

- **Where tokens go:**
  - Prompt suggestions: one more request per turn end, reading the full context [D1].
  - Away summaries.
  - The main-conversation TTL silently drops to 5 m if the seat moves onto usage credits [D2]. The Dev main session waits on its subagents for longer than 5 min, so it would re-warm after every wait.
- **Smallest change:** the Factory `--settings` payload sets:
  - `promptSuggestionEnabled: false` and `awaySummaryEnabled: false`;
  - `promptCacheTtl: "1h"` for Leader, Supervisor and Dev; `"5m"` for PO, Architect and Administrator (their gaps are hours, so 1 h writes buy nothing and cost 60 % more);
  - `crossSessionInbound: "accept"` (versions F4 notes that it must be set for delivery; it is in the cost list because a `hold` default would need the User to approve messages).

  Check `idleCompaction` for PO, Architect and Administrator: compacting while the cache is warm makes the next wake cheaper. Its exact trigger is not in the fetched docs.
- **Trade-off:** none for unattended sessions.

### K6 — The User's global setup loads into every session and every subagent [≈ 2 %, plus unknown behavior cost]

- **Where tokens go:**
  - The runner research measured about 35K tokens of system-prompt cache per fresh start in this repo.
  - The skill listing alone is about 15K tokens: 14 enabled plugins with about 90 skills, commands and agents, plus 47 project and user skills.
  - Many MCP servers and connector instructions load (Figma, Google Drive, M365, Miro, Context7, CAD).
  - Behavior costs on top: the `superpowers` SessionStart hook ("MUST invoke skill before any response") makes extra Skill calls; `rules/context7.md` makes an MCP lookup for every library mention; the caveman hooks and the ELI5 output style change the length of every reply.
  - Every subagent writes its own prefix. Those are 5 m writes, and `bmad-build-auto` alone spawns about 6–9 subagents per Story.
- **Size:** about $1–2 per Story on Opus from prefix writes. The behavior cost is unmeasured and may be larger.
- **Smallest change:** rubric H9's isolated config (`CLAUDE_CONFIG_DIR` / `--setting-sources project`, `--strict-mcp-config`, a plugin allowlist) is the fix. The cost reason adds two things:
  - Ship a small Factory skill set per Role, so the Leader does not list CAD skills.
  - Set `includeGitInstructions: false` where Factory rules replace the built-in commit and PR text.
- **Measure** with R16 using `/context` per Role.

### K7 — SendMessage chatter, help ladder and interviews wake receivers at full context [≈ 3 %]

- **Where tokens go:**
  - Each delivered message to an idle session is a new turn, and the reply is another one.
  - Claude "can send a message on its own when it sees the need" [D4]. With 7–12 sessions, unsolicited FYI messages add up.
  - FR-24 interviews by `SendMessage` would wake every Role daily, although T9 already says "Roles answer in their next session".
  - FR-15's "receiver rejects a question without a look-up record" costs a receiver turn to say no.
- **Smallest change (Role-skill conventions plus scripts):**
  - `SendMessage` only for ladder steps, answers and Leader dispatch. No status FYIs: status lives in `.factory/`. Use one message per Help Request, with refs, not pasted content.
  - The `factory help open` script refuses a Help Request with empty `tried` or `looked` fields, so no LLM turn is spent.
  - Interview questions go to the Factory Channel. The runner adds "pending interview questions: N" to the Role's next natural wake.
  - "Are you done?" uses `notify_when_idle`.
- **Trade-off:** slightly slower interview answers, which is within T9.

### K8 — Administrator daily run reads everything and runs a standard deep-recon [≈ 3 %]

- **Where tokens go:**
  - FR-23 reads history, Diaries, Channels and metrics in an always-on session that is never cleared.
  - `bmad-deep-recon` defaults to `preset = "standard"`: 3 researcher subagents, 8 sources per round and 2 rounds per dimension, with researchers on the lead's model.
  - On an API key, web search is $10 per 1,000 searches plus the result tokens [P1].
- **Smallest change:**
  - A `factory metrics digest` script computes SM-1 – SM-8, Help Request stats and cost per Role and per Story (K11). The Administrator reads the digest and only the refs it flags.
  - Run deep-recon with `preset = "quick"` and `subagent_models = ["sonnet"]`, on one topic per day, picked from a regressed metric or a recurring Help Request topic. Use Refresh on an existing run folder rather than starting a new one.
  - The Wiki Proposal sorting (Librarian) can run in a Haiku 5.5 subagent kept under 100K.
- **Trade-off:** narrower daily research, still daily as FR-23 says.

### K9 — Blueprint and Ticket Tree re-reading grows with the Epic [≈ 1–2 %, grows with project size]

- **Where tokens go:**
  - In folder+id dispatch, `bmad-build-auto` step-01 loads **every other story spec file in the spec folder, whatever its status**, each time. Over an Epic of n Stories this is O(n²) tokens. Story files grow, because each one carries its triage log and Auto Run Result.
  - The Supervisor reads the whole Blueprint for every review. Once each review runs in a fresh subagent (K2), that is about 40–80K tokens written and then re-read on each of about 40 requests.
- **Smallest change:**
  - PO convention: one spec folder per Epic, at most about 10 Stories.
  - The Supervisor review prompt gets the Blueprint sections the Story traces to (FR-4 already requires the trace), the Blueprint terms (FR-28) and the Blueprint index. It opens other sections on demand.
- **Size:** about $0.5 per review on Opus at a 50K Blueprint; about $0.7 per Story in Dev context by mid-Epic.
- **Trade-off:** the Supervisor may miss a cross-section contradiction unless it follows the index. Keep "always review" areas (FR-33) in the default load.

### K10 — The App Validator re-does by LLM what a script could run [≈ 3 %]

- **Where tokens go:**
  - Holdouts and ACs are executed by an LLM driving the app.
  - Screenshots add image tokens. When images pile up, Claude Code drops a batch, which invalidates the cache from the earliest dropped message onward [D2].
  - Holdouts are re-run on SHAs that did not change.
- **Smallest change:**
  - Holdouts that can be expressed as executable checks (CLI and API products, many web flows) are scripts that the runner runs and records by PR SHA. The App Validator handles only exploratory or UI-judgment scenarios.
  - Prefer DOM or text snapshots (`playwright-cli` snapshot) over screenshots.
  - Never re-run on an unchanged SHA.
- **Trade-off:** holdout authors must write scripts. Holdout secrecy rules still apply to the script files (AD-10 and security S-9 cover access).

### K11 — Metering per Role and per Story is not defined (enabler for SM-6, NFR-3)

Versions F10 already moves the meter source to the status-line JSON. Cost-specific additions to AD-13:

- **Key by `session_id`, not by fixed id alone.** Cost resets to $0 on `/clear` [D1]. With K2 there will be many session ids per Agent.
- **Price 1 h and 5 m writes separately** (`cache_creation.ephemeral_1h_input_tokens` / `_5m_`). They differ by 60 %.
- **Per-Story attribution:**
  - Lab sessions: 100 % to the claimed Story between `claimed` and `built`.
  - Supervisor review subagent: named `review-<story>-<cycle>`, so its transcript is attributable.
  - Leader, PO, Architect and Administrator: an overhead pool.
  - SM-6 = Story-direct + overhead ÷ merged PRs in the period.

  Record it in `.factory/budget.json` per (`date`, `fixed id`, `role`, `story` | `overhead`).
- **Plan limits on Team:** `rate_limits` is Pro/Max-only, so the runner cannot read the 5-hour or weekly window on this seat. Add research R41 (below). Until then the NFR-3 budget is the only gate. Note also that `--max-budget-usd` works only in `-p` (runner research).

### K12 — Scale versus one seat (risk, not a saving)

- At baseline, the Factory would consume about 60 average developer-days of usage per calendar day ($780 against $13 per active day [D1]). Even the proposed $150/day is about 12×. That stresses a single Team seat's 5-hour and weekly windows. It also stresses the "ordinary, individual usage" terms risk (runner research, R15).
- The FR-7 default of 5 Labs does not fit one seat.
- **Smallest change:** v1 ships the NFR-3 setup prompt with a calibration hint ("about $25 list per merged PR; start with 1 Lab"). The runner starts a second Lab only after the first Feature, as FR-7 already says for v1.

## 4. Proposed default Agent Profiles

`.factory-runtime/profiles/<role>.json` gains `autocompact_window` (tokens, mapped to `CLAUDE_CODE_AUTO_COMPACT_WINDOW`) and `cache_ttl`. `autocompact_pct` (`CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`) is a percentage of that window. The runner always passes `--model` and `--effort`.

| Role | Model | Effort | Autocompact window / % | Cache TTL | Reason |
| --- | --- | --- | --- | --- | --- |
| PO Agent | Opus 5.5 | high | 300K / 85 % | 5 m | The split quality gates every Story; runs are rare, so the price hardly matters; the whole Blueprint must fit. |
| Architect Agent | Opus 5.5 | high | 300K / 85 % | 5 m | Rare, design-critical Blueprint Change PRs; needs the whole Blueprint in view. |
| Leader | Sonnet 5.5 | medium (`ultrathink` on replan, contest and Escalation turns; effort changes keep the cache) | 200K / 80 % | 1 h | Mostly routing over script digests; judgment turns raise effort only when needed. |
| Supervisor | Opus 5.5 | high | main 150K / 80 %; review subagent per PR | 1 h main, 5 m subagent | Different model from the Dev Agent (FR-9), and the stronger one sits on the independent check. |
| Administrator | Sonnet 5.5 | high | 200K / 80 % | 5 m | Works from the daily digest; Sonnet deep-recon researchers; Librarian sorting in a Haiku subagent. |
| Dev Agent | Sonnet 5.5 | high | 250K / 80 % | 1 h | Largest spender; the model is inherited by the implementation and review subagents; must differ from the Supervisor. |
| App Validator | Sonnet 5.5 | medium | 150K / 80 % | 1 h | Runs scenarios and judges pass/fail; scripted holdouts carry the deterministic part. |
| (Helper subagents: Librarian sorting, digest summaries) | Haiku 5.5 | low | 100K / 80 % | 5 m | 40× cheaper than Opus; must stay under the 100K price step. |

Fallback if Dev quality drops (SM-5, SM-8, SM-3): Dev = Opus 5.5 medium and Supervisor = Fable 5.1 high, through a Proposal.

## 5. Turn these into scripts, not LLM turns

1. Health digest (FR-27); wake the Leader only on findings (K3).
2. Board status fields (`gh project item-edit`); `github-sync` only after a Plan PR merges (K3).
3. CI waits, and "tell me when done" via `notify_when_idle` (K3, K7).
4. The FR-15 look-before-asking check inside `factory help open` (K7).
5. Help ladder clocks and move-up (already AD-12).
6. The Leader's status-only `done` commit; main→staging sync (AD-6, AD-7). Neither needs reasoning.
7. PR Grade and Readiness Grade (already scripts per FR-32 and FR-33).
8. Daily metrics, budget per Role and per Story digest (K8, K11).
9. Executable holdouts and AC checks, cached by SHA (K10).
10. Interview question delivery on the next natural wake (K7).

## 6. Proposed spine changes (smallest form)

- **AD-1 addendum:** `/clear` at task boundaries after the FR-36 save. The runner re-registers the session id from `SessionStart(source=clear)`. Each Supervisor PR review runs in a fresh subagent.
- **New AD-14 — No timer-driven LLM turns:** periodic checks, board status, waits and record validation are runner scripts. An Agent is woken only for an event that needs judgment. No `/loop` inside Agent sessions.
- **AD-13 amendment:** meter keyed by `session_id`; 1 h and 5 m writes priced separately; per-Story attribution with an overhead pool; label the figure "list-price estimate".
- **Conventions, Agent Profiles row:** fields `model`, `effort`, `autocompact_window`, `autocompact_pct`, `cache_ttl`. The §4 defaults ship. The runner refuses Supervisor model = Dev model, and refuses a Haiku window above 100K.
- **Conventions, new row "Session settings":** `promptSuggestionEnabled: false`, `awaySummaryEnabled: false`, `crossSessionInbound: accept`, `promptCacheTtl` per Profile.
- **Conventions, new row "Lab review layers":** the `_bmad/custom/bmad-build-auto.toml` override (2 lenses); Review-Cycle fixes use the lighter loop.
- **Role-skill conventions:** SendMessage usage rules (K7); Supervisor loads only the traced Blueprint sections (K9); one spec folder per Epic with at most about 10 Stories (K9).

## 7. New research items

| # | Point | Why it matters |
| --- | --- | --- |
| R41 | Team seat: any programmatic read of 5-hour and weekly usage (status-line `rate_limits` is Pro/Max only) | The runner cannot throttle Labs to plan windows |
| R42 | Measure one real Story end to end per Role (`/usage`, `/context`, status-line cost) with the §4 Profiles, against all-Opus | Replaces this model's ±2× guesses; sets the SM-6 baseline |
| R43 | `idleCompaction` trigger and cost; `/clear` session-id change visible to hooks and `claude agents --json` | K2 and K5 depend on it |
| R44 | `bmad-build-auto` quality with 2 lenses on Sonnet vs 4 lenses on Opus on 5 sample Stories | Confirms the K4 trade-off before v1 |

## Sources

- [P1] Anthropic — Pricing, https://platform.claude.com/docs/en/about-claude/pricing (read 2026-10-29)
- [P2] Anthropic — Prompt caching (API), https://platform.claude.com/docs/en/build-with-claude/prompt-caching (read 2026-10-29)
- [P3] Anthropic — Models overview, https://platform.claude.com/docs/en/about-claude/models/overview (read 2026-10-29)
- [D1] Claude Code — Manage costs, https://code.claude.com/docs/en/costs (read 2026-10-29)
- [D2] Claude Code — Prompt caching, https://code.claude.com/docs/en/prompt-caching (read 2026-10-29)
- [D3] Claude Code — Model configuration, https://code.claude.com/docs/en/model-config (read 2026-10-29)
- [D4] Claude Code — Cross-session messaging, https://code.claude.com/docs/en/cross-session-messaging (read 2026-10-29)
- [D5] Claude Code — Status line, https://code.claude.com/docs/en/statusline (read 2026-10-29)
- [D6] Claude Code — Advisor tool, https://code.claude.com/docs/en/advisor; Permission modes (auto-mode classifier), https://code.claude.com/docs/en/permission-modes (read 2026-10-29)
- Local: `.claude/skills/bmad-build-auto/{customize.toml,step-01-clarify-and-route.md,step-04-review.md}`, `.claude/skills/github-sync/SKILL.md`, `.claude/skills/bmad-deep-recon/{references/run.md,customize.toml}`, `~/.claude/settings.json`, `~/.claude/plugins/installed_plugins.json`
