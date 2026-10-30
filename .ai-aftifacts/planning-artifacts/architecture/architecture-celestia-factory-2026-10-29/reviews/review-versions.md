---
title: 'Review — versions and feature reality check'
target: ../ARCHITECTURE-SPINE.md
lens: 'Was every committed decision web-researched or reality-checked? Are versions current? Does each named feature exist and fit as used?'
reviewed: '2026-10-29'
reused: '../research/runner-tradeoffs.md (verified 2026-10-29, not redone)'
---

# Review: versions and feature reality check

**Verdict:** The stack is mostly real and the Claude Code features exist. Four Stack rows are outdated or unpinned. Two committed rules do not hold as written. AD-9 has a guard hole, which a test confirmed. The BMAD status vocabulary is wrong.

**Method.** I ran local commands on this Mac, read the live Anthropic docs at code.claude.com, and checked the registries (npm, PyPI, nodejs.org, GitHub releases, the iTerm2 appcast). I also ran three cheap headless Claude Code tests with Haiku, about $0.017 in total, in a scratch directory outside the repo. The prior research mostly tested `-p` (job per wake, option A). The spine chose always-on interactive sessions (option B). So some of those `-p` results do not carry over directly. Each item below says where that matters.

Status key: **verified** = confirmed by docs, a registry or a local test · **outdated** = it exists, but a newer version is current · **unverified** = asserted with no evidence, or not pinned · **wrong** = contradicted by evidence.

## Summary table

| # | Item | Status |
|---|---|---|
| V1 | Claude Code CLI 2.1.308 pinned | verified |
| V2 | Python 3.14 | verified (3.15 is current) |
| V3 | uv 0.11 | **outdated** |
| V4 | tmux 3.6 | **outdated** |
| V5 | iTerm2 "current" + `tmux -CC` | **unverified** (not pinned; local copy is not current) |
| V6 | Node.js 24 LTS (installer) | **outdated** (moved to Maintenance LTS) |
| V7 | BMAD-METHOD 6.12.4 | verified |
| V8 | GitHub CLI "current" | **unverified** (not pinned) |
| F1 | Interactive sessions with `--name`, runner-set `--session-id` | verified |
| F2 | `--resume <id>` for interactive sessions (AD-1) | verified, with a gap |
| F3 | `SendMessage` between independent local sessions: agent teams or not? flags? | verified: a separate feature, on by default |
| F4 | `SendMessage` delivery and inbound rules fit AD-3 | **wrong as written** (missing `crossSessionInbound`) |
| F5 | `PreToolUse` hook matching `SendMessage` (AD-3) | verified (local test) |
| F6 | `PreToolUse` hook matching `Bash`, and hooks in subagents (AD-9, AD-10) | verified |
| F7 | Identity via runner-set env vars visible to hooks (AD-2) | verified (local test) |
| F8 | `--settings` with an absolute path, merged with project `.claude/settings.json` (AD-9) | **wrong as written**: merges, and the project file can switch the guards off (local test) |
| F9 | `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` (profiles `autocompact_pct`) | verified, with caveats |
| F10 | Transcript usage fields for the budget meter (AD-13) | **unverified / fragile** |
| F11 | Story status values "BMAD v6: … `built` …" and Leader-only `done` | **wrong** |
| F12 | iTerm2 `tmux -CC` keeps Agents alive (AD-1) | verified, with a trap |
| F13 | BMAD paths `.ai-aftifacts/planning-artifacts/`, `.ai-aftifacts/specs/spec-<slug>/` (AD-6) | verified |

---

## Stack versions

### V1 — Claude Code CLI 2.1.308 (pinned)
- **Claim:** Pin 2.1.308 and run a smoke test on each upgrade.
- **Status:** verified.
- **Evidence:** `claude --version` → `2.1.308 (Claude Code)`. `npm view @anthropic-ai/claude-code dist-tags` → `stable: 2.1.308, latest: 2.1.312, next: 2.1.312`. 2.1.308 was published on 2026-10-22, and 2.1.312 on 2026-10-27.
- **Fix:** None needed. Pinning to the npm `stable` tag is sound. Write "pinned to the npm `stable` tag (2.1.308 on 2026-10-29)" so the next upgrade has a rule. Note that two features documented today need 2.1.309 or later: the "Waiting to be delivered" transcript view for queued peer messages, and passing `--disallowedTools` to split-pane teammates. Neither is required.

### V2 — Python 3.14
- **Claim:** Python 3.14.
- **Status:** verified (supported, but not the newest).
- **Evidence:** The python.org release API lists 3.15.2 and 3.14.10, both on 2026-10-25. The local copy is `Python 3.14.6`. BMAD's own scripts need `>=3.11` (`_bmad/scripts/render_skill.py`, `# requires-python = ">=3.11"`).
- **Fix:** Optional. Write `>=3.14` in the runner's `requires-python` and let `uv` provide it. Moving to 3.15 is not needed.

### V3 — uv 0.11
- **Claim:** uv 0.11.
- **Status:** **outdated.**
- **Evidence:** PyPI shows `uv` at 0.13.6 (recent releases 0.13.2–0.13.6). Homebrew stable is 0.13.6. The local copy is `uv 0.11.21 (Homebrew 2026-06-11)`, which is the only reason "0.11" looks current.
- **Fix:** Change the row to `uv >= 0.11` as the minimum, tested on 0.13.x. Have the installer check `uv --version` against that minimum (see R34).

### V4 — tmux 3.6
- **Claim:** tmux 3.6.
- **Status:** **outdated.**
- **Evidence:** GitHub releases show tmux 3.8 (2026-09-09), 3.7c, 3.7b and 3.7. Homebrew stable is 3.8. The local copy is `tmux 3.6b`. tmux 3.8 changes control mode, the mode iTerm2's `-CC` uses: it fixes control clients hanging on exit, queues notifications outside `%begin/%end`, and bounds memory for a client that stops reading. It also moves layouts to a JSON format, though control clients still get the old layouts unless they opt in. And the `mouse` option now defaults to on. Source: [tmux 3.8 CHANGES](https://raw.githubusercontent.com/tmux/tmux/3.8/CHANGES).
- **Fix:** Write `tmux >= 3.6b, tested on 3.8`. Add "iTerm2 `-CC` attach, detach and reattach with N windows" to the upgrade smoke test (R18, R24).

### V5 — iTerm2 "current" with `tmux -CC`
- **Claim:** iTerm2 "current".
- **Status:** **unverified** (not pinned).
- **Evidence:** The appcast [final_modern.xml](https://iterm2.com/appcasts/final_modern.xml) lists 3.7.6 (2026-10-15) and 3.6.11. This Mac runs 3.6.10, so "current" is not even true here. Claude Code's own docs name `tmux -CC` in iTerm2 as "the suggested entrypoint into tmux" ([agent-teams](https://code.claude.com/docs/en/agent-teams)), so the choice itself is sound.
- **Fix:** Pin a minimum, for example `iTerm2 >= 3.6.10, tested on 3.7.x`. See F12 for a behaviour trap.

### V6 — Node.js 24 LTS (installer only)
- **Claim:** Node 24 LTS.
- **Status:** **outdated** (minor).
- **Evidence:** In [nodejs/Release schedule.json](https://raw.githubusercontent.com/nodejs/Release/main/schedule.json), v24 has `maintenance: 2026-10-20` and `end: 2028-04-30`, and v26 has `lts: 2026-10-28`. [nodejs.org/dist/index.json](https://nodejs.org/dist/index.json) shows v26.13.0 (2026-10-28) as LTS and v24.22.2 as the newest 24. The local copy is `v24.16.0`.
- **Fix:** Write `Node >= 24 (24 is Maintenance LTS; 26 is Active LTS since 2026-10-28)`. Set `engines.node: ">=24"` in the `celestia-factory` package and test `npx` on 26.

### V7 — BMAD-METHOD 6.12.4
- **Claim:** BMAD-METHOD 6.12.4.
- **Status:** verified.
- **Evidence:** `npm view bmad-method dist-tags` → `latest: 6.12.4` (published 2026-10-14), `next: 6.12.3-next.1`. The repo's `_bmad/_config/manifest.yaml` has `version: 6.12.4`. `.claude/skills/bmad-build-auto/` and `.claude/skills/github-sync/` exist.
- **Fix:** None for the version. The status values the spine attributes to BMAD are a separate problem (F11).

### V8 — GitHub CLI "current"
- **Claim:** `gh` "current".
- **Status:** **unverified** (not pinned).
- **Evidence:** The newest release is v2.103.3 (2026-10-26), per the GitHub API. The local copy is `gh version 2.103.0 (2026-10-21)`. `gh project --help` says "The minimum required scope for the token is: `project`". The local token has `project, repo, workflow, read:org …`.
- **Fix:** Pin a minimum (`gh >= 2.103`). Have FR-1 setup check `gh auth status` for the `project` and `repo` scopes. The Progress Board (`github-sync`) needs them.

---

## Claude Code features the ADs depend on

### F1 — Interactive sessions with `--name`, runner-set session id (AD-1, AD-3)
- **Claim:** The runner starts `claude --name <display name>` as an interactive session and "sets the session id before start".
- **Status:** verified.
- **Evidence:** `claude --help` on 2.1.308 includes `-n, --name <name>  Set a display name for this session (shown in the prompt box, /resume picker, and terminal title)` and `--session-id <uuid>  Use a specific session ID for the conversation`. The second is not limited to `--print`. [Sessions docs](https://code.claude.com/docs/en/sessions): "At startup | `claude -n auth-refactor`". [Cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging): "A session answers to the name you set with the `/rename` command or the `--name` flag."
- **Fix:** Name the flag `--session-id <uuid>` in AD-1. Limit Term Set display names to `[A-Za-z0-9_-]`. The docs say a name with spaces or other characters needs double quotes in mentions.

### F2 — `--resume <id>` for interactive sessions (AD-1)
- **Claim:** The runner "restarts a dead session with `--resume <id>`".
- **Status:** verified, with a gap.
- **Evidence:** [Sessions](https://code.claude.com/docs/en/sessions) documents `claude --resume <session-id>` and `<name>` for interactive use. "Interrupted tool calls: a tool that was still running … doesn't get rerun when you resume". "If the session depended on `--mcp-config`, `--settings`, `--plugin-dir`, `--fallback-model`, or directories added with `--add-dir`, pass them again when you resume". A session that ended in `bypassPermissions` resumes in "The permission mode a new session would start in". And: "If you resume the same session in two terminals without forking, messages from both interleave into one transcript." Also `claude --help`: `--system-prompt-snapshot … every later request and resume sends the record as-is, even when a later launch passes different text, until the conversation is compacted.`
- **Fix:** In AD-1, state that the runner rebuilds the full launch line on every resume: `--settings`, `--add-dir`, `--permission-mode`, `--model`, `--effort`, the `FACTORY_*` env vars, and `--name` again. Name persistence across resume is not documented, so passing it again is the safe choice. Keep one runner lock per session id. Expect a profile's appended Role prompt to stay frozen on resume until the next compaction.

### F3 — Is cross-session `SendMessage` the agent-teams feature? Flags? (AD-3, R30, R33)
- **Claim:** Agents talk to each other with `SendMessage` between independent named local sessions.
- **Status:** verified. It is **not** agent teams, and nothing needs to be enabled.
- **Evidence:** [Cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging): "requires Claude Code v2.1.224 or later on macOS and Linux … When a session meets the requirements, messaging is on with nothing to enable." `ListAgents` lists "Your other local sessions: Claude Code sessions running on the same machine … A session appears only when it binds an inbox socket." "Over a per-session socket … never through Anthropic servers." [Agent teams](https://code.claude.com/docs/en/agent-teams) is a different feature. It needs `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, and the agent-teams page lists cross-session messaging as a separate, lighter option. Both use the same `SendMessage` tool: "Denying `SendMessage` also removes messaging to subagents and agent-team teammates, since the same tool serves both." It survives restart because routing is by session name, but "Plain text only".
- **Fix:** Answer R33 in the spine. Also add this to the `--settings` payload: `"env": {"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "0"}`. With teams on, "a subagent that Claude names launches as a teammate". Pinning it off keeps the "no agent teams" gate from the research.

### F4 — Delivery and inbound rules fit AD-3
- **Claim:** AD-3: Agents message each other by display name, and the hook records and filters. AD-12 and the Deferred section treat waking an idle session as open.
- **Status:** **wrong as written.** The mechanism exists, but the spine leaves out a required setting and some limits.
- **Evidence ([cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging); the `SendMessage` tool description in 2.1.308):**
  - Wake-up: "The receiving Claude reads the message between tool calls during an active turn … When the receiving session is idle, Claude Code starts a new turn with the message." This answers most of R30 and part of the Deferred "how the runner wakes an idle session".
  - **Inbound hold:** "When no value applies, Claude Code decides per message from the two sessions' permission modes … The receiving session bypasses permission prompts: Claude Code holds each message for your approval." A held message's dialog expires after `dialogExpiry`, "five minutes" by default, and the message is then dropped. The tool description says: "a session running in a different permission mode than yours holds cross-session messages for its user's approval (and may let them expire)". Unattended Agents in `bypassPermissions` mode would silently lose messages.
  - Project files can only make it stricter: "`crossSessionInbound` | A stricter value from `.claude/settings.json` or `.claude/settings.local.json` … Honored over managed, `--settings`, and user values" ([settings](https://code.claude.com/docs/en/settings)). A Dev Agent that writes `"crossSessionInbound": "refuse"` into its worktree's settings file stops receiving messages.
  - Names are not unique: "Several sessions share the name … Claude adds a short identifier". A bare name that matches an in-process agent, such as a subagent the sender named `leader`, "always wins". The receiver sees the sender as `<cross-session-message from="...">`, and that is the session's own name, which `/rename` can change.
  - Limits: messages are capped at about 1M characters; rapid bursts are refused at the sender; identical repeats are dropped; at most 50 accepted messages are queued; the receiving Claude is told a peer message "can't approve anything" and "can't change configuration".
- **Fix:**
  1. Add `"crossSessionInbound": "accept"` to every Agent's `--settings` payload. Also run every Agent in the same permission-mode class.
  2. Add `.claude/settings*.json` in every worktree to the Protected paths.
  3. In the Channel hook, reject any `to` that is not in contacts **and** any `to` that matches a subagent name.
  4. Record the outcome in `PostToolUse` as well. `PreToolUse` fires before delivery, and a send can still fail: the local test returned `{"success":false,"message":"No agent named 'factory-test-nobody' is reachable."}`.
  5. Mark R30 answered: an idle session wakes on delivery. What remains open is how the token-free runner itself sends (socket wire format, R20).

### F5 — `PreToolUse` hook matching `SendMessage` (AD-3, R31)
- **Claim:** A `PreToolUse` hook on `SendMessage` blocks recipients that are not in contacts and appends the message to the Channel file.
- **Status:** verified (local test, 2.1.308).
- **Evidence:** [Tools reference](https://code.claude.com/docs/en/tools-reference): "The tool names are the exact strings you use in … hook matchers." Local test: `claude -p --model haiku --settings <abs>/settings.json` with `{"matcher":"SendMessage", … exit 2}`. The hook received `"tool_name":"SendMessage","tool_input":{"to":"factory-test-nobody","summary":"…","message":"hello from test","type":"message","recipient":"factory-test-nobody","recipient_kind":"name","content":"hello from test"}`, and the result listed the call under `permission_denials` with the hook's stderr shown to the model. Cost was $0.0067. Note that `SendMessage` is a deferred tool: the model first called `ToolSearch select:SendMessage`.
- **Fix:** None to the rule. Write down the input fields the hook reads: `to` or `recipient`, `message` or `content`, and `recipient_kind`. The test ran in `-p` mode; the hook engine is the same in interactive mode, but add an interactive check to the R18 smoke test.

### F6 — `PreToolUse` on `Bash`, and hooks inside subagents (AD-9, AD-10)
- **Claim:** Hooks block `Bash`, `Read`, `Grep`, `Glob` and subagent calls that name holdout or Protected paths.
- **Status:** verified (that the mechanism exists; whether the guard is strong enough is R3).
- **Evidence:** [Hooks](https://code.claude.com/docs/en/hooks): matchers filter on tool name, and `Bash` is a standard matcher. "When a subagent calls a tool, tool events such as `PreToolUse` and `PostToolUse` fire the same configured hooks as in the main conversation, and the input carries the `agent_id` and `agent_type`." "Exit 2 blocks even when your hook prints JSON". A timed-out `PreToolUse` hook "doesn't block the tool call" unless `onFailure: "block"` is set. The prior research tested a `Read` block in `-p`.
- **Fix:** Set `onFailure: "block"` on every guard hook. A slow guard otherwise fails open.

### F7 — Identity from runner-set env vars (AD-2)
- **Claim:** Hooks read `FACTORY_AGENT_ID` and `FACTORY_ROLE` from the environment.
- **Status:** verified (that hooks inherit the env; whether an Agent can fake it is still R2).
- **Evidence:** [Hooks](https://code.claude.com/docs/en/hooks): "A hook process inherits the parent environment, apart from the `OTEL_*` exporter variables … and, when `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` is set to `1`, the variables it strips." In the local test, `FACTORY_AGENT_ID=lab-1-dev claude -p …` produced a hook log with `"agent":"lab-1-dev"`.
- **Fix:** Do not set `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1`, or check that it keeps `FACTORY_*`. Note that a settings-file `env` block can also set env vars, and a project file in a worktree could set `FACTORY_ROLE` this way. That is another reason to Protect `.claude/settings*.json` (F8).

### F8 — `--settings` absolute path versus project `.claude/settings.json` (AD-9, R36)
- **Claim:** AD-9: passing `--settings` with an absolute path to the staging copy keeps the guards out of the Dev Agent's reach.
- **Status:** **wrong as written.** `--settings` adds to the project files rather than replacing them, and the project file in the story worktree can switch the guards off.
- **Evidence:**
  - [Settings](https://code.claude.com/docs/en/settings) precedence: managed > command line (`--settings`) > project local > shared project > user. But "When you set the same list key, such as `permissions.allow`, in more than one file, Claude Code combines the lists". [Hooks](https://code.claude.com/docs/en/hooks): "Hook entries merge across settings levels". "Claude Code reads the shared `.claude/settings.json` from the session's primary working directory", which is the story worktree. "In a worktree, it uses the [`.claude/settings.local.json`] file at the main checkout's root", which is the User's checkout. "Claude Code watches your settings files and reloads them when they change … including edits to `permissions`, `hooks`". The page does not list the `--settings` file among the watched files, so whether it is reloaded is unverified.
  - **Local test 1:** both the `--settings` hook and a project `.claude/settings.json` hook fired on the same `SendMessage` call. The two sources merged.
  - **Local test 2:** after I added `"disableAllHooks": true` to the project `.claude/settings.json`, the `--settings` guard hook **did not fire** (0 log lines), and `SendMessage` ran, returning "No agent named … is reachable". Cost $0.0053.
  - **Local test 3:** the same run with `"disableAllHooks": false` added to the `--settings` file brought the guard back (1 log line, 1 `permission_denial`). Cost $0.0047.
- **Fix:**
  1. Every `--settings` payload must set `"disableAllHooks": false`, `"crossSessionInbound": "accept"` and `"env": {"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "0"}`.
  2. Add `**/.claude/settings.json`, `**/.claude/settings.local.json` and the User checkout's `.claude/settings.local.json` to the Protected paths, including writes done through `Bash`.
  3. Evaluate `--setting-sources user`, which skips project and local settings, or `--restricted`, which "ignores user, project and local settings files (managed settings and --settings still apply)". Either one drops the project files completely. Test first whether project skills in `.claude/skills/` still load (unverified).
  4. Note in AD-8 that Claude Code itself reads and writes the User checkout's `.claude/settings.local.json` for sessions in `.worktrees/*`, so the User's checkout is not fully untouched.
  5. Do not rely on a change to the staging copy reaching running sessions. Restart them.

### F9 — `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` (Agent Profiles `autocompact_pct`, R4)
- **Claim:** The profile field `autocompact_pct` maps to `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`.
- **Status:** verified, with caveats.
- **Evidence:** [Env vars](https://code.claude.com/docs/en/env-vars): "Set the percentage (1-100) of the auto-compact window at which auto-compaction triggers … the variable can't raise the threshold, so values above the default percentage are ignored. It applies only in sessions that compact before the model's context limit. Applies to both main conversations and subagents." The prior research tested it in `-p`. It has not been tested in a long interactive session. [Model config](https://code.claude.com/docs/en/model-config): `--autocompact <tokens>` (100k–1M) is a documented per-launch flag (also in `claude --help`), and on 1M-context models "sessions compact at the 200K boundary".
- **Fix:** Document that the field can only lower the threshold. Consider a `autocompact_window` (tokens) field mapped to `--autocompact`, which is easier to reason about. Add an interactive compaction check to the R29 spike.

### F10 — Budget from transcript usage fields (AD-13, R26)
- **Claim:** "The runner sums usage per session from Claude Code transcripts."
- **Status:** **unverified and fragile.**
- **Evidence:**
  - [Sessions](https://code.claude.com/docs/en/sessions): "The entry format is internal to Claude Code and changes between versions, so scripts that parse these files directly can break on any release."
  - Local check of a 2.1.308 transcript: assistant entries carry `message.usage` with `input_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `output_tokens`, `cache_creation.ephemeral_1h/5m`, `iterations` and others. But **116 assistant entries share only 48 `requestId`s, with identical usage repeated**, so a naive sum over-counts about 2.4×. Subagent transcripts live in a separate `<session-id>/subagents/` folder.
  - Documented alternatives: the status line JSON gives `cost.total_cost_usd` ("Estimated session cost in USD, computed client-side at list price"), `context_window.*` tokens and `session_id` to a command on every update, and that command can be set through `--settings` ([statusline](https://code.claude.com/docs/en/statusline)). OpenTelemetry gives `claude_code.cost.usage` and `claude_code.token.usage` with `session.id` and `type` (`input`, `output`, `cacheRead`, `cacheCreation`) ([monitoring-usage](https://code.claude.com/docs/en/monitoring-usage)).
- **Fix:** In AD-13, change the source to the status-line JSON. A `statusLine` command in the `--settings` payload writes `{session_id, cost, tokens}` to `.factory-runtime/` per Agent. OTel is the second choice. If transcripts are still used, dedupe by `requestId` / `message.id`, include `subagents/`, and add the parser to the R18 smoke test. Label the result "list-price estimate" (R14).

### F11 — Story status values and who writes `done` (Conventions, AD-6, AD-11, R22)
- **Claim:** "Story statuses | BMAD v6 values: `ready-for-dev`, `in-progress`, `in-review`, `built`, `blocked`, `done`". The Dev Agent (`bmad-build-auto`) sets status up to `built`, and only the Leader sets `done`.
- **Status:** **wrong.**
- **Evidence:** In the installed BMAD 6.12.4, `.claude/skills/bmad-build-auto/spec-template.md` has `status: 'draft' # draft | ready-for-dev | in-progress | in-review | done | blocked`. There is no `built`. `step-04-review.md`: "If version control is available, write `status: done` into `{spec_file}` frontmatter, then: 1. Commit any reviewed-diff files … HALT with status `done`." `step-01-clarify-and-route.md` HALTs on an "unrecognized status in existing story file", so a `built` value written into a spec would make the next build-auto run stop as `blocked`.
- **Fix:** Either (a) use the real BMAD values, add `draft`, treat build-auto's own `done` as "built by the Lab", and keep the Factory's "merged" state in `.factory/runs/`, or (b) customise build-auto through `customize.toml` / bmad-customize so step-04 stops at `in-review`, and record that override in the spine. Leave R22 open until one of these is chosen, and remove "BMAD v6 values" next to `built`.

### F12 — iTerm2 `tmux -CC` keeps Agents alive (AD-1, R24)
- **Claim:** All Agents are shown in one iTerm2 window through `tmux -CC`. Sessions stay on until the Factory stops.
- **Status:** verified, with a trap.
- **Evidence:** [iTerm2 tmux integration](https://iterm2.com/documentation-tmux-integration.html): "when iTerm2 quits or the ssh session is lost, tmux keeps running." Reattach with `tmux -CC attach`. But closing a session, tab or window "Kills the tmux session or window", and "Windows are never larger than the smallest attached client."
- **Fix:** In AD-1 and the User guide, say that the User detaches (Shell > tmux > Detach) and never closes an Agent tab. The runner treats a missing tmux window as a dead session and resumes it (F2). Mark R24 partly answered.

### F13 — BMAD paths (AD-6)
- **Claim:** The Ticket Tree lives at `.ai-aftifacts/planning-artifacts/` and `.ai-aftifacts/specs/spec-<slug>/`.
- **Status:** verified.
- **Evidence:** `_bmad/bmm/config.yaml`: `planning_artifacts: "{project-root}/.ai-aftifacts/planning-artifacts"`, `output_folder: "{project-root}/.ai-aftifacts"`. `.claude/skills/bmad-spec/SKILL.md` uses `{output_folder}/specs/spec-{slug}/`. `bmad-build-auto` reads `{spec_folder}/stories.yaml`, `SPEC.md` and `stories/*.md`. ("aftifacts" is the repo's real folder name.)
- **Fix:** None. Say in AD-6 that these paths come from each product repo's BMAD config, not from fixed strings.

---

## Carry-over note on the prior research

`research/runner-tradeoffs.md` verified resume, hooks, compaction, cost JSON and `--max-budget-usd` **in `-p` mode** for option A. The spine adopted option B, always-on interactive sessions. The following do not carry over:
- `--max-budget-usd` works "only … with --print".
- `total_cost_usd` exists only in the `-p` JSON result, hence F10.
- Compaction through the env var is tested only in `-p` (F9).
- The research gate "must not depend on agent teams" still holds (F3), but the spine should say so explicitly and pin the env var off.

## Sources

- Local: `claude --version`, `claude --help` (2.1.308); `uv --version` (0.11.21); `tmux -V` (3.6b); `gh --version` (2.103.0); `gh auth status`; `node --version` (v24.16.0); `python3 --version` (3.14.6); the iTerm2 Info.plist (3.6.10); `npm view @anthropic-ai/claude-code`; `npm view bmad-method`; three Haiku `-p` hook tests in the scratchpad (total ≈ $0.017).
- https://code.claude.com/docs/en/cross-session-messaging
- https://code.claude.com/docs/en/agent-teams
- https://code.claude.com/docs/en/tools-reference
- https://code.claude.com/docs/en/hooks
- https://code.claude.com/docs/en/settings
- https://code.claude.com/docs/en/sessions
- https://code.claude.com/docs/en/env-vars
- https://code.claude.com/docs/en/model-config
- https://code.claude.com/docs/en/statusline
- https://code.claude.com/docs/en/monitoring-usage
- https://iterm2.com/documentation-tmux-integration.html , https://iterm2.com/appcasts/final_modern.xml
- https://pypi.org/pypi/uv/json , https://nodejs.org/dist/index.json , https://raw.githubusercontent.com/nodejs/Release/main/schedule.json
- https://api.github.com/repos/tmux/tmux/releases , https://raw.githubusercontent.com/tmux/tmux/3.8/CHANGES
- https://api.github.com/repos/cli/cli/releases/latest
- https://www.python.org/api/v2/downloads/release/
