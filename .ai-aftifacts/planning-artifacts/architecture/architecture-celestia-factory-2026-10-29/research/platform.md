---
title: 'Platform and tooling research (R8, R17, R18, R19, R21, R24, R29, R34, R45, R47, R65)'
date: '2026-10-30'
method: 'bmad-deep-recon, technical, run headless; web fetch of primary docs plus small local tests'
tested_on: 'macOS (Darwin 25.6), tmux 3.6b, uv 0.11.21, Claude Code 2.1.308 (Homebrew cask)'
---

# Platform and tooling research

Labels: **TESTED** = I ran it here. **DOCS** = official docs, read today. **REPORT** = user-filed bug report or blog (weak). **BELIEF** = my own knowledge, not checked this run.

Access date for all sources: 2026-10-30. Source list is at the end.

## Big findings first

1. **Headless Chromium may not start inside the Claude Code Bash sandbox on macOS.** A bug report says the Seatbelt profile blocks Chromium's `bootstrap_check_in` [S11]. This breaks the Playwright CLI path for the App Validator. It changes R8.
2. **Docker is "incompatible with the sandbox" per the docs** [S2]. The only official fix is `excludedCommands`, which AD-15 forbids. Allow-listing the Docker socket is root-equivalent [S12]. So: deny.
3. **Sleep can break the broker.** An open report says stdio MCP servers stop answering after sleep and wake, and only a full session restart fixes it [S16]. Each session's broker is a stdio MCP server. The runner needs a wake-recovery pass.
4. **Closing an iTerm2 tab kills the tmux window** [S6]. Quitting iTerm2 does not. This is a User-error risk for AD-1.
5. **A one-year token exists for Team plans** (`claude setup-token`) [S5]. It may fix login expiry for always-on sessions. Not tested.

---

## R8 — App Validator tooling (web, CLI, API)

**Question.** Which tool lets the App Validator "use the app like a user", inside the Claude Code sandbox?

**Findings.**
- Playwright's own docs say coding agents with a shell should use the CLI plus skills. They say MCP is better for long, stateful loops [S7, S8]. Vendor numbers say CLI uses about 4x fewer tokens (25K vs 115K) [S9, REPORT].
- Playwright CLI is a Bash command. Playwright MCP is a separate server process. Chrome DevTools MCP is also an MCP server [S7, S8, S10].
- DOCS: the sandbox isolates the Bash tool [S2]. A process that a mod starts runs outside it [S14]. BELIEF (not checked in docs): an MCP server process also runs outside the Bash sandbox.
- REPORT: headless Chromium fails in the macOS Bash sandbox with `bootstrap_check_in ... Permission denied (1100)`. `allowMachLookup` does not fix it. The workaround is `excludedCommands` [S11]. I could not run this test here (no browser install allowed, and I may not start `claude`).
- DOCS: Chromium under the sandbox needs `--no-sandbox` when `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1` [S2]. AD-15 sets that variable.
- DOCS: a sandboxed command cannot reach a local server unless `network.allowLocalBinding` is true on macOS [S2].
- Playwright MCP has `--headless`, `--isolated` (profile in memory), `--allowed-origins`. Its docs say origin lists are **not a security boundary** [S8].
- Chrome DevTools MCP supports Chrome only. It sends usage statistics by default. Opt out with `--no-usage-statistics` and `--no-performance-crux` [S10]. It is strong for traces and network debugging, not needed for holdouts.
- Computer use (CLI): macOS only, **not on Team or Enterprise plans**, interactive only, one session at a time on the whole machine, and it controls the real desktop, outside the Bash sandbox [S13]. It cannot serve 1–4 Validators.
- CLI apps: `tmux` is denied to sessions by AD-15, so tmux-style driving is out. A PTY driver (`pexpect` or `expect`) inside sandboxed Bash is the natural fit. BELIEF: PTYs work under Seatbelt. Not tested.
- API apps: `curl` and `httpx` use the proxy variables and work once the host is allowed; localhost needs `allowLocalBinding` [S2].

**Verdict.** Partly answered. Web is decided by the sandbox problem, not by token cost.

| App type | Default | Why |
| --- | --- | --- |
| Web | **Playwright MCP**, headless, isolated, launched by the runner per Lab next to the broker | Runs outside the Bash sandbox, so Chromium starts. Keeps page state across steps. Playwright CLI is cheaper but needs `excludedCommands`. |
| CLI | `pexpect` (or `expect`) in sandboxed Bash | No tmux needed. Stays in the sandbox. |
| API | `httpx` or `curl` in sandboxed Bash, with `allowLocalBinding` | Simple and sandboxed. |

Rejected: Chrome DevTools MCP as default (Chrome-only, telemetry), computer use (plan and lock limits).

**Risk to log.** An unsandboxed browser can reach any host. Playwright says origin lists are not a boundary [S8]. A browser that holds holdout text could leak it. Suggest the runner start Playwright MCP with `--proxy-server` pointing at a runner-owned allowlist proxy (design idea, not tested).

**Spine change.**
- **AD-15:** add a rule. The only process allowed outside the Bash sandbox is the runner-launched Playwright MCP of the App Validator. State its flags: `--headless --isolated --allowed-origins <lab app origin>` plus the proxy. Keep "no `excludedCommands`".
- **AD-17:** `--strict-mcp-config` lists the broker, plus Playwright MCP for the App Validator only.
- **AD-10:** Playwright output (traces, video, screenshots) goes outside the holdout path and is deleted when the run ends.
- **Deferred "App Validator tooling":** replace with the table above. Re-run the Chromium test once in FR-1 setup (see R18 smoke test).

---

## R17 — Mac sleep or shutdown while sessions run

**Question.** What do sleep, wake and shutdown do to the runner, tmux and sessions? What rule should the runner follow?

**Findings.**
- DOCS [S17]: `caffeinate -i` stops idle system sleep. `-s` stops system sleep but "only when system is running on AC power". `-d` keeps the display on. `-w <pid>` ties the assertion to a process.
- TESTED: `caffeinate -i -w <pid>` and `caffeinate -s -w <pid>` each created an assertion, visible in `pmset -g assertions`. The `-s` assertion also appeared on battery. Whether it holds on battery is not proven (docs say no). The assertion vanished when the watched pid exited.
- TESTED: this Mac is on battery now, with `sleep 1`, `hibernatemode 3`, `standby 1`, `powernap 1`, `womp 0`. Two `caffeinate` processes already hold sleep off.
- DOCS [S18]: `pmset` needs root to change settings. I found no `disablesleep` text on that page (not confirmed).
- BELIEF: closing the lid on battery sleeps the Mac even with `caffeinate -i`. Clamshell mode needs AC and an external display. Not tested.
- DOCS [S19, old man page]: launchd has no sleep or wake events. Timed jobs that were missed are merged into one event on wake. KeepAlive only restarts a process that exited.
- BELIEF: sleep freezes all user processes. tmux and `claude` are not killed. A LaunchAgent only runs while the User is logged in, so a reboot needs a login (and FileVault unlock).
- REPORT [S16]: Claude Code 2.1.126 fixed the "Stream idle timeout" error after waking mid-request (third-party blog). Open report (2.1.258): stdio MCP servers stop responding after sleep and wake. Reconnect via `/mcp` was not enough. Another umbrella issue lists 100+ sleep and network-drop reports [S16].
- AD-12 computes Help Request ages from timestamps. A sleep makes requests look old. This would cause false Escalations.

**Verdict.** Answered enough to set the rule. Tests of real sleep were not done (it would sleep this Mac).

**Recommended runner rule.**
1. While the Factory is running and not paused, the runner holds `caffeinate -i -m -s -w <runner pid>`. It releases it on pause or stop.
2. On battery, the runner warns once and records it. It does not promise to stay awake.
3. Each loop, the runner compares wall clock to its monotonic clock. A gap over 60 s means a sleep. The runner logs the gap in `.factory/` as a `sleep` interval.
4. After a sleep, the runner runs a recovery pass: ping each broker, check each `claude` pid and `claude agents --json` status, restart sessions with a dead broker using `--resume`, and re-arm the wake hook (R63).
5. Clocks skip logged sleep intervals (Help ladder, Escalation deadlines, daily run).
6. On a cold start (reboot), the runner adopts nothing and resumes all (AD-1 already says this).

**Spine change.**
- **AD-12:** add rules 3–5 (sleep gap, recovery pass, clocks skip sleep).
- **AD-1:** add rule 1–2 (caffeinate hold, battery warning) and the cold-start note.
- **Deferred "Deployment":** replace "Mac sleep handling is R17" with this rule. Add: "needs AC power for long unattended runs".

---

## R18 — Pin the Claude Code version, smoke-test each upgrade

**Question.** How to pin Claude Code and upgrade safely?

**Findings.**
- DOCS [S1]: native installs auto-update in the background. Homebrew and WinGet do not. npm installs do auto-update when npm can write the global dir.
- DOCS [S1]: `autoUpdatesChannel` is `latest` (default) or `stable` (about one week old, skips major regressions). `minimumVersion` only sets a floor.
- DOCS [S1]: `DISABLE_AUTOUPDATER=1` (in `env` of settings) stops only the background check. `claude update` still works. `DISABLE_UPDATES` blocks every update path. Managed settings `requiredMinimumVersion` and `requiredMaximumVersion` make `claude` refuse to start outside a range.
- DOCS [S1]: install an exact version with `curl -fsSL https://claude.ai/install.sh | bash -s 2.1.308`. npm: `npm install -g @anthropic-ai/claude-code@<version>`.
- DOCS [S1]: the native installer keeps only the launcher target, running versions and the two newest; it deletes the rest. An in-place `npm install -g` upgrade deletes the old binary, and a running session reads its executable from disk as it works.
- TESTED: `npm view @anthropic-ai/claude-code dist-tags` gives `stable: 2.1.308`, `latest: 2.1.314`. The spine's "2.1.308 (npm stable)" is correct today.
- TESTED: the User's `claude` here is `/opt/homebrew/bin/claude` (Homebrew cask), version 2.1.308. No native install found under `~/.local`.
- The legacy `autoUpdates: false` key is not in the current setup doc. A bug report says the settings reference did not list it at 2.1.131 [S1b, REPORT]. Do not use it.

**Verdict.** Answered.

**Recommended practice.**
- The Factory owns its own copy, apart from the User's: `npm install -g --prefix ~/.celestia/tools/claude/<version> @anthropic-ai/claude-code@<version>`. One directory per version. The runner launches `…/<version>/bin/claude` by absolute path. A User's own update can never delete it.
- Every `--settings` file sets `env.DISABLE_UPDATES=1` (also `DISABLE_AUTOUPDATER=1`). Note: `DISABLE_UPDATES` is the strong one.
- The pin lives in `factory.toml` (`claude_code_version`) as AD-22 says. Upgrade = a Proposal PR that changes the pin.
- **Smoke test per upgrade** (runner script, scratch worktree, private tmux server, never touches live sessions):
  1. `claude --version` equals the pin.
  2. Start with `--resume` after a kill; transcript intact.
  3. A `PreToolUse` hook blocks a `Read` of a fake holdout, also via `Bash cat`.
  4. `disableAllHooks: false` pin holds when the worktree has `disableAllHooks: true`.
  5. Sandbox: write outside worktree denied; Docker socket and tmux socket not reachable; Chromium launch under Playwright MCP works.
  6. Inbox socket wake works (R61); `UserPromptSubmit` drops an unknown wake id (R62).
  7. Auto-compaction fires at the set window; the status line reports `cost.total_cost_usd`.
  8. `SendMessage` between two named sessions in one `CLAUDE_CONFIG_DIR`.
  9. `CLAUDE_CODE_OAUTH_TOKEN` session starts (if adopted, see R29).
- Roll back by pointing the pin at the old directory.

**Spine change.**
- **AD-1:** launch command uses the Factory-owned binary path. Add "update env pinned off".
- **AD-22:** `claude_code_version` stays. Add `claude_code_bin` path rule.
- **Stack table:** change "(npm `stable`; …)" to "installed per version under `~/.celestia/tools/claude/<version>/`; updates off".

---

## R19 — Agent SDK streaming input as a future driver

DOCS [S3]: streaming input is the SDK's recommended mode. It is a long-lived process that takes queued user messages, handles interruption, surfaces permission requests and keeps context. TypeScript and Python are both supported. Pitfalls: a failing message generator ends the TypeScript stream with a misleading `Claude Code process aborted by user`, and in Python it stalls silently [S3]. Mods and hooks also run in `claude -p` and the Agent SDK [S14]. Open: whether the SDK may use a Team-plan login for unattended parallel use (same question as R15 and R41); the auth doc says SDK logins verify `forceLoginOrgUUID`, so a claude.ai login exists for it [S5], but plan terms were not checked. **Status: partly answered (state only, as asked).** No spine change. Keep it in Deferred.

---

## R21 and R65 — Channels and mods

**Channels.** DOCS [S4]: research preview. On Team and Enterprise, channels are **blocked until an Owner enables them**. `--channels` accepts only plugins on an Anthropic allowlist (Telegram, Discord, iMessage, fakechat); a custom one needs `--dangerously-load-development-channels`. The flags may change. Permission relay lets a channel approve tool use. **Verdict: not worth adopting.** The inbox socket and the hook doorbell (AD-12) already do the job without admin switches. Status: answered.

**Mods.** DOCS [S14, S15]:
- On by default from 2.1.287. The reference text covers the CLI "as of v2.1.290" and says the GitHub types "can be older" than the installed build. Sample mods are "without support".
- A mod runs inside Claude Code with the user's permissions. It is **not sandboxed**. It can submit a prompt (`$.prompt.submit`, with `asUser: true` to send it as the user's words), send a message to another session, and approve tool calls.
- Events `session.receive` and `session.send` exist (return `{ consumed }` or `{ isDelivered: false }`). I could confirm `origin.kind` only on `ui.close` (values `plugin`, `person`, `unload`). I did **not** confirm `origin.kind` on `session.receive`. The backlog text for R65 is not confirmed.
- `$.session.usage()` returns `rateLimits` with `percentUsed` and `resetsAt`, and `session.measure` fires when a plan limit changes [S15]. This may answer R41 (plan limit visibility) later.
- Admin controls exist (`allowManagedModsOnly`, `disableSideloadFlags`). A built-in guard loads under a Team `/login` and, by default, a mod's approval does not beat `ask` rules or `PreToolUse` hooks [S14]. Behavior on Team plans needs a test.

**Verdict.** Do not adopt for the wake path now. Reasons: unsandboxed code inside every session, fast-changing API, and AD-15 already says "no mods except the runner's". **Revisit** only for plan-limit visibility (R41). Status: answered for "adopt now?"; `origin.kind` open.

**Spine change.** AD-12: no change. Add one line to R65/R21 in the backlog: "closed for v1; revisit for R41". AD-15 keeps "no mods".

---

## R24 — iTerm2 `tmux -CC` with 7–12 windows

**Findings.**
- TESTED: private server `tmux -L celestia-exp-platform`, 12 windows, each a long `sleep`. A control-mode client (`tmux -CC attach`) attached, ran a command and exited. After the client left: server alive, **12 windows alive, 0 clients**, panes not dead. Caveat: no real tty (`tcgetattr failed`), so this is not a true iTerm2 run. Server was killed afterwards.
- TESTED defaults on tmux 3.6b: `destroy-unattached off`, `exit-empty on`, `window-size latest`.
- DOCS [S6]: "when iTerm2 quits or the ssh session is lost, tmux keeps running". `tmux -CC attach` reopens windows in their earlier state. Esc or Shell > tmux > Detach closes the iTerm windows and the client exits; sessions stay.
- DOCS [S6]: **closing a session, tab or window in iTerm2 "kills the tmux session or window"**.
- DOCS [S6]: a tmux Dashboard opens for sessions with many windows (adjustable). Windows are never larger than the smallest attached client. A tab with a tmux window may not hold non-tmux split panes.
- REPORT [S6b]: reattach can fail with "already attached" on a frozen client. Fix: `tmux -CC attach -d`. Reattach can lag.
- I could not find iTerm2 docs for the "restore windows as" option. Do not rely on it.

**Verdict.** Answered. Sessions survive an iTerm2 quit or crash. They do not survive a closed tab.

**Recommended layout.** One tmux session `factory`. One tmux window per Agent, window name = display name. The User opens it with `tmux -L celestia -CC attach -d -t factory`. Ask the User to choose "tabs in one window" in iTerm2 settings (setting name not verified). Tell the User: never close a tab, press Esc to detach.

**Spine change.**
- **AD-1:** add: "The runner restarts a window the User closed, with `--resume`, and logs `end_reason: window-closed`." Add the detach advice to the install notes. Add `tmux -CC attach -d` as the documented attach command.
- **AD-12 option 3 (`send-keys`):** unchanged. With `-CC` a client is attached to every window, so the "no client attached" test will rarely pass while the User watches. That is the intended safety.

---

## R29 and R45 — Long-lived sessions

**Findings.**
- **Login expiry. DOCS [S5].** A stored `/login` can expire and fail to refresh. Then every request fails with `Login expired · Please run /login`. A warning shows three days before. The docs say an unattended background session "stops making progress once the credential expires and can't recover until you sign in again". The doc does not give the lifetime.
- **Long-lived token. DOCS [S5].** `claude setup-token` makes a **one-year** token for `CLAUDE_CODE_OAUTH_TOKEN`. It needs Pro, Max, Team or Enterprise. It only makes model requests. It ranks above `/login` credentials. Not tested in an interactive session. It also fits R48.
- **Credentials per config dir. DOCS [S5].** A session reads the keychain entry keyed to its `CLAUDE_CONFIG_DIR`. One shared Factory dir means one login (matches AD-1).
- **Memory. REPORT [S20].** Many issues, versions 2.1.63 to 2.1.144: RSS climbing to several GB, in minutes in some, while idle in one. One report says older sessions use more memory. Exiting frees it. Fix status unknown. I have no number for 2.1.308.
- **Sleep. REPORT [S16].** See R17.
- **Compaction. DOCS [S21, S22].** Auto-compact window is settable from 100K to 1M with `CLAUDE_CODE_AUTO_COMPACT_WINDOW` (this variable beats the command and the setting). `/autocompact 500k` sets it for the current model. After compaction, CLAUDE.md, auto memory and skill descriptions are re-read from disk. At most 5 recently touched files are re-read, each under 5,000 tokens. Skill bodies are capped at 5,000 tokens each, 25,000 total. A `SessionStart` hook with the `compact` source can re-inject context. Haiku 5.5 costs more above 100K tokens.
- **Quality. DOCS [S23].** Anthropic names "context rot": recall of context falls as the window fills. It recommends compaction, note-taking outside the window, and sub-agents with clean windows. I found **no Anthropic benchmark** of quality after compaction at 500K–1M. Third-party figures were untraceable and I do not use them.

**Verdict.** Partly answered. Mechanics are known. Quality drift has no measured number. A cadence must be a rule from signals, then tuned with R44 data.

**Recommended restart rule (judgment, not evidence).** The runner restarts a session at its next safe point, with a Handover Note, when any signal trips:
- compaction count reaches the Role limit (count with a runner `SessionStart` hook on source `compact`);
- `claude` RSS passes a limit (start at 6 GB, tune);
- age reaches the Role limit;
- Epic boundary, where AD-1 already says so.

| Role | Compactions | Age | Note |
| --- | --- | --- | --- |
| Delivery Manager, Review Lead | 3 | Epic | Already per Epic |
| Dev Agent (500K window) | 3 | Epic or 72 h | Never mid-Story: wait for `in-review` or park |
| App Validator (1M) | 2 | 72 h | Holdout runs are repeatable; restart is cheap |
| PO, Architect, Operations Director (1M) | 2 | 7 days | Rely on Memory and Handover |

A restart is a normal Handover (AD-1), so these limits cost tokens, not work. Treat the numbers as starting values.

**Spine change.**
- **AD-1:** replace "Agents never clear their context" with "Agents never clear by choice. The runner restarts a session on a signal (compactions, RSS, age) at a safe point". Add `end_reason: signal-restart` to `sessions.jsonl`. Record the compaction count there.
- **AD-12:** the runner watches RSS per `claude` pid each loop.
- **AD-22 / R48:** consider `CLAUDE_CODE_OAUTH_TOKEN` from `setup-token`, loaded from the keychain, rotated each year. Add to the smoke test. If adopted, AD-15 must keep scrubbing it from `Bash` children (already planned).
- **Backlog:** keep R45 open for a measured quality check (a fixed task at 0, 1, 3 compactions).

---

## R34 — npm name and the npx installer

**Findings.**
- TESTED: `npm view celestia-factory` returns **404 Not Found** today (2026-10-30). The name is free.
- DOCS [S1]: Claude Code itself ships on npm as a thin package. The binary comes from a per-platform optional dependency such as `@anthropic-ai/claude-code-darwin-arm64`. A postinstall step links it. It warns: package managers must allow optional dependencies; npm 12 needs a special fix.
- TESTED: `npm view @playwright/cli version` returns 0.1.22. It is a normal npm CLI package [S7].
- I found **no example** of an npx installer that ships Python and uses `uv`. Search results gave only generic uv facts: uv is a static binary with per-asset checksums and provenance on its releases [S24].

**Verdict.** Partly answered. Name is free. No close example found.

**Recommendation.**
- **Bundle** the runner, broker, hooks and config in the npm tarball (Python source is small). Reasons: version-locked to the installer, works from the npm cache, integrity checked by npm, no extra network step, nothing to host. Fetching a release adds a second place to trust and to keep available.
- Ship a `uv.lock` or inline script metadata. First `uv run` fetches Python 3.14 and wheels, so it needs network once. The installer says so.
- The installer **checks** `uv`, `tmux`, `git`, `gh` and `claude` with `--version`, compares to the Stack minimums, and prints the exact `brew install` line if one is missing. It does not install them.
- The installer copies the tree to `.factory-runtime/` in the product repo (Protected). Deploy to `~/.celestia/<repo>/runtime/<sha>/` stays with the runner (AD-9).
- Claim the name early: `npm publish` of a `0.0.1` placeholder is the User's call (not done here).

**Spine change.** Add one short **AD-25 (Install)** or extend the Structural Seed note: bundle-in-tarball, preflight check list, no auto-install of tools. The Stack row "Node.js (installer only) 26 LTS" stays.

---

## R47 — Docker for Lab apps

**Findings.**
- DOCS [S2]: "`docker` is incompatible with the sandbox." The official fix is `excludedCommands` such as `docker compose *`, and the same page warns: "An excluded command runs with your full access."
- DOCS [S2]: `allowUnixSockets` is macOS-only in effect. The Docker socket is the standard example. REPORT [S12]: allowing it gives host-level control through the Docker API. A feature request says the docs normalise the most dangerous setting.
- REPORT [S12]: a closed bug said `excludedCommands` and `allowUnixSockets` were not respected (2.0.76, macOS).
- DOCS [S25]: Docker Desktop's Enhanced Container Isolation blocks mounting the socket into containers. It is for Business customers only. Containers run in a Linux VM, a boundary from the Mac.
- DOCS [S26]: OrbStack links `/var/run/docker.sock` when the User has admin rights. Its page does not describe multiple engines or isolation.
- Colima: profiles are separate VMs, each with its own socket path (secondary source only, REPORT [S27]). Default VM is 2 CPUs, 2 GiB [S28]. I could not confirm mount defaults (whether `$HOME` is shared).
- Not tested: I may not start `claude` and a sandbox test needs it.

**Verdict.** Partly answered. Direct socket access is unsafe. The safe options need more design.

**Recommendation.**
- **v1: deny.** Keep AD-15 as it is. Sessions get no Docker socket and no `excludedCommands`. Products that need containers wait.
- **Later (v1.x): runner-owned `docker` request.** A new `factory_request lab-services` makes the runner run `docker compose` for a Lab, outside Agent sandboxes, in a **per-Lab Colima profile** (own VM, own socket, no `$HOME` mount). The compose file is Agent-written, so the runner must lint it (no host mounts, no `privileged`, no host network, only the Lab port range). This is a design for a later AD, not tested.
- Lighter alternative for most products: service fakes or in-process databases (SQLite, testcontainers-free). Leave to the Dev Agent.

**Spine change.**
- **AD-15:** no change. Cite R47 as decided: deny.
- **Deferred "Docker for Lab apps":** change to "denied in v1. Future: runner-owned `factory_request lab-services` in a per-Lab Colima profile with compose lint."

---

## Open items after this run

- Chromium launch under the real Claude Code sandbox (R8): one test in FR-1 setup or the smoke test.
- Real sleep and wake with 12 sessions (R17): needs a manual test (put Mac to sleep for 10 minutes, then check brokers).
- `CLAUDE_CODE_OAUTH_TOKEN` in an interactive session (R29): untested.
- `origin.kind` on `session.receive` (R65): not confirmed.
- Quality after compaction at 500K–1M (R45): no measurement. Needs an experiment.
- Docker per-Lab VM mount defaults (R47): not confirmed.
- iTerm2 setting names for tabs vs windows (R24): not confirmed.

## Sources

- S1 Claude Code setup (install, updates, channels, DISABLE_*): https://code.claude.com/docs/en/setup
- S1b Settings gap report (#56723): https://github.com/anthropics/claude-code/issues/56723
- S2 Sandboxing: https://code.claude.com/docs/en/sandboxing
- S3 Streaming input (Agent SDK): https://code.claude.com/docs/en/agent-sdk/streaming-vs-single-mode
- S4 Channels: https://code.claude.com/docs/en/channels
- S5 Authentication: https://code.claude.com/docs/en/authentication
- S6 iTerm2 tmux integration: https://iterm2.com/documentation-tmux-integration.html
- S6b Re-attach issue: https://gitlab.com/gnachman/iterm2/-/issues/8559
- S7 Playwright CLI: https://github.com/microsoft/playwright-cli
- S8 Playwright MCP: https://github.com/microsoft/playwright-mcp
- S9 CLI vs MCP numbers (REPORT): https://testdino.com/blog/playwright-cli-vs-mcp/
- S10 Chrome DevTools MCP: https://github.com/ChromeDevTools/chrome-devtools-mcp
- S11 Chromium blocked in sandbox (REPORT): https://claudeissues.com/issue/82660-bug-macos-sandbox-blocks-chromium-playwright-launch-bootstrap-check-in-denied-no
- S12 Unix socket guardrails (REPORT): https://github.com/anthropics/claude-code/issues/20263
- S13 Computer use: https://code.claude.com/docs/en/computer-use
- S14 Mods overview: https://code.claude.com/docs/en/plugins/mods/overview
- S15 Mods reference: https://code.claude.com/docs/en/plugins/mods/reference
- S16 Sleep and wake reports: https://claudeissues.com/issue/91470-stdio-mcp-servers-stop-responding-after-system-sleep-wake-require-full-session-r , https://github.com/anthropics/claude-code/issues/26729 , https://wotai.co/blog/claude-code-2-1-126
- S17 caffeinate: https://ss64.com/mac/caffeinate.html
- S18 pmset: https://ss64.com/mac/pmset.html
- S19 launchd.plist man page (old copy): https://git.saurik.com/apple/launchd.git/blob_plain/ed34e3c3e5fb80e0702ac7fb92f189862089d820:/launchd/src/launchd.plist.5
- S20 Memory growth reports: https://claudeissues.com/issue/46931-bug-memory-leak-claude-code-rss-grows-from-500mb-to-4-6gb-within-minutes , https://claudeissues.com/issue/25855-bug-memory-leak-multiple-claude-processes-accumulate-11gb-rss-on-ubuntu-25-10-ke
- S21 Context window and compaction: https://code.claude.com/docs/en/context-window
- S22 Model config (auto-compact window): https://code.claude.com/docs/en/model-config
- S23 Effective context engineering: https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- S24 uv install and checksums: https://pydevtools.com/handbook/how-to/how-to-install-uv/
- S25 Docker ECI: https://docs.docker.com/desktop/hardened-desktop/enhanced-container-isolation/features-benefits
- S26 OrbStack Docker: https://docs.orbstack.dev/docker/
- S27 Colima profiles (secondary): https://github.com/abiosoft/colima/blob/v0.6.8/docs/FAQ.md
- S28 Colima: https://github.com/abiosoft/colima
