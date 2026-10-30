# Research Backlog — Celestia Factory architecture

Weak or unknown points found during the architecture run. Each item needs research before (or while) the spine binds it.

Status: `open` · `researching` · `answered` · `dropped`.

| # | Point | Why it matters | Blocks | Status |
| --- | --- | --- | --- | --- |
| R1 | Runner model: job-per-wake `claude -p` vs always-on interactive sessions in tmux vs mixed | Paradigm of the whole Factory; crash recovery, timeouts, cost tracking | Runner AD, FR-2, FR-34, FR-35 | answered → `research/runner-tradeoffs.md`; User chose always-on interactive sessions in tmux (B) for v1 observability |
| R2 | How a hook knows which Agent is calling (env var set by runner? can an Agent fake it?) | Channel write rules, holdout read block, Protected Files all depend on trusted identity | FR-9, FR-19, NFR-2 | superseded by AD-2 v3: identity bound at broker launch; verify in R46 |
| R3 | Can a read hook really hide Holdout Scenarios? `Bash` (`cat`, `grep`, `git show`) and subagents may bypass a `Read` matcher | Dev Agent must never see holdouts | FR-9, FR-15 | open |
| R4 | How to set a per-Role context compaction threshold in Claude Code (setting, env var, or not supported) | Agent Profiles promise it | FR-3 | partly answered: `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` (can only lower the threshold), tested in `-p` |
| R5 | How to measure tokens/money per session for the daily budget and SM-6 | Budget stop at 90 % / 100 % | NFR-3, SM-6 | partly answered: `total_cost_usd` + `usage` in `-p` JSON result; list-price estimate; cumulative on resume |
| R6 | `bmad-build-auto` (v6.12.4) unattended behavior: inputs, exit signal, where it writes status, how a runner detects `built` / `blocked` | Lab loop and Leader dispatch | FR-30, FR-31 | open |
| R7 | Rate limits / plan limits with 5–9 parallel Claude Code sessions | Max Labs setting, parallel Roles | FR-7 | partly answered: all parallel sessions share one account's limits; see R10, R15 |
| R8 | App Validator tooling to "use the app like a user" for web, CLI and API projects | App Validator and Holdout runs | FR-8, FR-32 | open |
| R9 | GitHub auth: one User token for all Roles; how Role names show on commits, PR comments, issues (trailer vs prefix) | Traceability, T11 | NFR-1, T11 | open |
| R10 | How a `-p` job exits when the 5-hour or weekly plan limit hits (exit code, `subtype`, `api_error_status`); does `CLAUDE_CODE_RETRY_WATCHDOG` make it wait for hours | Runner must tell "limit hit" from "job failed" | Runner, NFR-3 | open |
| R11 | Resume after a killed job: transcript intact? half-done tool call repeated? final save (FR-36) skipped? | No Story lost or done twice | FR-2, FR-36 | open |
| R12 | Resume does not restore `--settings`, `--add-dir`, permission mode. Prove a resumed job still blocks holdout reads, also via `Bash cat` | Holdout secrecy on every wake | FR-9, R3 | open |
| R13 | No Claude Code lock against resuming one session twice; runner needs its own lock per session id | Interleaved transcripts | FR-35, runner | open |
| R14 | NFR-3 "money" budget is notional on a plan (`costBasis: list`). Count tokens or list-price USD? How status shows it | Budget rule meaning | NFR-3 | open |
| R15 | Policy fit: claude.ai Team org; do terms allow ~5–12 unattended parallel `-p` jobs; does `claude setup-token` work for a Team seat | Could block the whole runtime | T1, FR-7 | open |
| R16 | Start-up cost per job with real Factory CLAUDE.md, skills, plugins (test wrote ~35k tokens of system-prompt cache) | Job-per-wake token efficiency | SM-6, NFR-3 | open |
| R17 | Mac sleep / shutdown during a running `-p` job: recovery path; require `caffeinate`? | Runs while User away | FR-2 | open |
| R18 | Claude Code changes fast: pin version + smoke test per upgrade (resume, hook block, compaction, cost fields) | One update broke send-keys before (2.1.119) | runner, NFR-2 | open |
| R19 | D1 prototype: one Lab step via Agent SDK with streaming input; compare with A on cost and on pushing a message into a running job | Future driver swap behind SessionDriver seam | runner | open |
| R20 | Cross-session messaging inbox socket: format for a script posting into a running session (only if no SDK) | Push-style input | runner | open |
| R21 | Claude Code Channels blocked on Team/Enterprise until Owner enables; custom channels need a "dangerous" dev flag | Only if push-style input is reconsidered | runner | open |
| R22 | How `bmad-build-auto` (v6.12.4) writes Story status in the story spec file, and whether it allows the Leader's final status-only `done` commit without a re-review loop | Status-in-PR rule | FR-30, FR-12 | open |
| R23 | Can a GitHub branch rule allow exactly one status-only commit after Supervisor approval while still forcing re-review for any other change | "Only reviewed version merges" | FR-12, FR-33 | open |
| R24 | iTerm2 tmux integration (`tmux -CC`) with 7–12 windows: layout, reattach after iTerm quits, does it keep sessions alive with iTerm closed | User's chosen way to watch all agents | Runner, FR-2 | open |
| R25 | Deliver work without typing it: Stop hook returns `decision: block` with inbox text so an agent picks up new messages at turn end; what wakes a fully idle session (short fixed nudge?) | Cuts send-keys fragility to one short nudge | Runner, FR-34 | open |
| R26 | Cost and tokens per Agent for interactive sessions: read `usage` from transcript JSONL? accuracy vs `-p` `total_cost_usd` | Budget stop needs it; B has no per-turn cost | NFR-3, SM-6 | partly answered: transcript format is internal; naive sum over-counts ~2.4x; use status-line JSON `cost.total_cost_usd` or OTel instead |
| R27 | User and runner both typing into one pane: detect User attached / typing, or a per-Agent "hold" flag | Clash garbles both messages | Runner | open |
| R28 | `claude agents --json` status (`busy` / `idle` / `waiting`) for sessions started inside tmux: reliable enough to gate nudges and the 5-min ladder? | Status without screen scraping | Runner, FR-27, FR-34 | open |
| R29 | Long-lived interactive sessions: memory growth, login expiry, auto-compaction behavior; safe restart cadence per Role | Always-on stability | FR-3, FR-35 | open |
| R30 | Cross-session `SendMessage` between independent named local sessions (`claude --name <id>`): any flag or setting needed; delivery to a busy session (queued to next turn?) and to an idle one (does it wake it?) | If it wakes idle sessions, the runner never needs `send-keys` | Runner, FR-34 | partly answered (reviews/review-versions.md): on by default, wakes idle sessions; bypassPermissions sessions hold messages for approval and drop them after 5 min unless `crossSessionInbound: "accept"` |
| R31 | Can a `PreToolUse` hook match `SendMessage`: read recipient + text, append to the Channel file, block recipients not in the sender's contacts | Keeps FR-19 written record and help-ladder rules | FR-19, FR-34, T3 | partly answered: `PreToolUse` on `SendMessage` tested, `tool_input` has `to`, `message`, `recipient`, `recipient_kind`; record outcome in `PostToolUse` (PreToolUse runs before delivery) |
| R32 | Sender identity on received messages: can a session fake its name? Are names unique on the machine (two sessions with one name)? | Trust in who asked; FR-18 relay rule | FR-18, R2 | partly answered: names are NOT unique; a same-name subagent wins over a session |
| R33 | Is `SendMessage` the agent-teams feature (ruled out: no nesting, no resume) or a separate local cross-session feature; does it survive a session restart / `--resume` | Picks the mechanism | Runner, FR-35 | answered: cross-session SendMessage is separate from agent teams; pin `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=0` |
| R34 | npm package `celestia-factory`: name free today (404 on 2026-10-29) — claim it early; how an npx installer ships Python + uv runtime files (bundle vs fetch) and checks uv is installed | Install path | Install AD | open |
| R35 | Lab session lifetime = one Epic, many Stories in one Dev Agent session: context growth across Stories, does `bmad-build-auto` assume a clean session | Always-on Labs | FR-7, FR-30 | open |
| R36 | Claude Code also loads project `.claude/settings*.json` from the cwd (story worktree). Does `--settings` override or merge? Can a write-block hook fully stop an Agent from loosening its own permissions? | AD-9 guard strength | NFR-2, FR-9 | answered: `--settings` and project settings MERGE; project `disableAllHooks: true` silences `--settings` hooks unless `--settings` pins `disableAllHooks: false`; settings reload mid-session; worktree sessions read `.claude/settings.local.json` from the User checkout |
| R37 | Claude Code OS sandbox on macOS: does it block the tmux socket, other unix sockets and the keychain; does a permission prompt in an unattended session hang or fail | AD-15 guard strength | AD-15, NFR-2 | open |
| R38 | Can a `PreToolUse` hook rewrite a `Bash` call (`updatedInput`) to stamp the verified agent id into `factory` commands; can it reliably detect `FACTORY_*` env changes | AD-2 identity | AD-2 | superseded by AD-2 v3 (broker), no input rewriting needed |
| R39 | `_bmad/custom/` override so `bmad-build-auto` (6.12.4) ends at `in-review` instead of writing `done`, and keeps only edge-case + verification-gap lenses | AD-6, AD-21 | FR-30 | open |
| R40 | GitHub rulesets on the User's plan: per-identity merge rights, required status check bound to the gate app, bot vs gate as two GitHub Apps; setup steps for the User | AD-7, AD-14 | FR-12, NFR-2 | open |
| R41 | Team plan: status line has no 5-hour / weekly window fields; how the runner sees plan limits before jobs fail | Budget and limits | NFR-3, R15 | open |
| R42 | Holdout encryption at rest (e.g. `age`): key in the locked runtime area, sandbox `denyRead` for all but the App Validator; how the app under test runs without key access | AD-10 | FR-9 | open |
| R43 | Flags that stop the User's global CLAUDE.md, plugins, MCP servers and hooks loading into Agent sessions (`--setting-sources`, `--strict-mcp-config`), without losing the Factory's own settings | AD-17 | NFR-2 | open |
| R44 | Real cost baseline per Role and per merged PR on the adopted Profiles; check the Haiku 200K window against the long-context price step (cost review says ~100K) | Cost model is ±2× | NFR-3, SM-6 | open |
| R45 | Long sessions that never clear (User choice): how quality and cost change after several Stories / Epics in one Lab or PO session; auto-compaction quality at 500K–1M | Never-clear decision | FR-3, AD-1 | open |
| R46 | Factory MCP broker: one server per session launched with a bound id via `--mcp-config` + `--strict-mcp-config`; can a session start its own MCP server or reach another session's broker? | AD-2, AD-5, AD-14 rest on it | AD-2 | open |
| R47 | Docker for Lab apps under the sandbox: rootless or per-Lab VM, or deny; which products need it | Lab isolation, AD-15 | FR-8 | open |
| R48 | Per-session `CLAUDE_CONFIG_DIR` with a Team-plan login: one login per config dir, or `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`; keep auth out of `Bash` children | AD-1, AD-10, AD-15 | T1 | open |
| R49 | GitHub App tokens expire after about 1 hour: refresh in the broker and the runner; App permissions for bot vs gate; ruleset bypass list | AD-14, AD-7 | NFR-2 | open |
| R50 | Sandbox rules on a shared work clone: deny writes to `.git/config`, `.git/hooks` and refs of other branches, while allowing own-branch commits | AD-8 guard strength | NFR-2 | open |
