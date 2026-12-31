# Celestia Factory — Manual Test Plan (UAT)

## 1. Overview

User acceptance tests for Celestia Factory. Each case proves one user-visible behaviour of a Story
(Epic 1: 1.1 to 1.20; Epic 2: 2.1 to 2.13; Epic 3: 3.2 onward) on a scratch Factory home, with real processes: the real `celestia`
CLI, the real `celestia-hook` script, the real runner socket, and the Factory's private tmux server
`-L celestia`. Story 1.18's cases run a real Claude Code 2.1.308 session in a scratch home, at the User's
provider's cost.

The suite exists so a Story is accepted on behaviour, not only on unit tests.

## 2. Scope

### In-Scope

- The `celestia` CLI as an Agent calls it.
- The hook scripts as Claude Code calls them.
- Runner RPC, the record store and the registry as the User observes them.
- Each Story's acceptance criteria, listed in `## 5. Test Case Index`.
- The one workflow the User runs end to end: the tool gate, the sign-in, `start`, the view, the
  Agent court taking a Blueprint, the approval gate, the audit trail and `stop` (TC-E2E-01).

### Out-of-Scope

- The User's own Mac: their product repo, keychain, GitHub App and Projects board. A case that needs
  GitHub uses the guest's own App key and clone, as `### GitHub in a case` says.
- The User's own tmux server and iTerm2 window.
- Real Claude Code turns (they need a Factory-launched session; those cases are BLOCKED for the agent and
  run by the User).

## 3. Design References

| Document | Path | Covers |
| --- | --- | --- |
| Architecture spine | `../.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md` | AD-1 sessions, AD-12 wake, AD-14 GitHub App |
| Naming canon | `designs/README.md` | ids, status transitions |
| Wake contract | `designs/05-claude-code-integration/wake.md` | doorbell, rungs, quiet guard |
| Hooks | `designs/05-claude-code-integration/hooks.md` | hook events and answers |
| Inbox RPC | `designs/03-ingress-api/rpc/agent.inbox.md` | `celestia inbox` |
| Records | `designs/02-factory-records/` | every record kind |
| GitHub calls | `designs/04-egress-api/github.md` | App token, `gh` |
| Configuration | `designs/01-project-structure/configuration.md` | keys, secrets, timings |

## 4. Test Environment

### Where a run happens

Every new UAT run happens on the Tart VM `factory-lab` (macOS 15), never on the host. Start it with
`tart-box start`, leave it running while cases need it, stop it with `tart-box stop` between cases that
do not, and always stop it when the run ends; `AGENTS.md` §15 holds the guide and the guest map.

Enable the desktop tools once at the start of the agent session with `tart-box start-mcp`, and disable
them with `tart-box stop-mcp` when the session ends. Do not toggle them between cases: the tool list is
part of the prompt cache, and a change mid-session discards it. The VM itself may start and stop as
each case needs it; the relay keeps the tool list stable while it is off.

The runs dated 2026-10-31 and 2026-11-01 passed on the host. They stay in this plan as history. They
are not repeated on the host, and a new case is not accepted from a host run.

### Harness gate

| Story | Control: drive it like the user | Observation: see the real result | Verdict |
| --- | --- | --- | --- |
| 1.1-1.4, 1.6, 1.10 | YES: a scratch checkout, a scratch product repo, real CLI and hook processes | YES: real files, exit codes, stdout/stderr | Runnable |
| 1.5, 1.7 (pass path), 1.12 (live wake) | YES: the real product repo, the real GitHub App key in the login keychain, the real pinned Claude Code, the Factory's private tmux server | YES: the token file and its modes, the state worktree and its pushed commit, the worktrees, the Agent tabs, the inbox and the registry | PASS 2026-11-03 (1.5, 1.7, 1.12) |
| 1.8, 1.9, 1.11 (recovery) | YES: the macOS 15 VM (`factory-lab`) with a real `celestia start`, real Claude Code 2.1.308 sessions, iTerm2 3.7.3 and the private tmux server | YES: the pane argv and env, `settings/po.json`, `session.started`/`session.ended`, the iTerm2 tabs and the control-mode clients | PASS 2026-11-03 on the VM (1.8, 1.9, 1.11); the User's own iTerm2 is still untested |
| 1.12 (inbox, hooks), 1.13 (hold, pause release) | YES: real runner, CLI, hooks, private tmux server | YES | PASS 2026-10-31 (1.12), PASS 2026-11-01 (1.13) |
| 1.14 (pause, resume, hold, stop, skill) | YES: real runner under a scratch launchd label, real CLI, a registered pane and `sleep` processes | YES | PASS 2026-11-01 (1.14) |
| 1.15 (status line, meter pass, rate limit) | YES: real runner from a scratch `runtime/` copy with a budget, the real status-line and hook shims, a registered pane | YES | PASS 2026-11-01 (1.15) |
| 1.16 (status summary, `--json`, blocked and held Agents) | YES: real runner from a scratch `runtime/` copy, a registered set of five Agents, the real CLI | YES: the printed summary, the response object, the line count | PASS 2026-11-01 (1.16) |
| 1.17 (locked deploy, tampered copy, bad runtime, Profile limits, `PreCompact`) | YES: a real runner from a scratch `runtime/` copy, a local bare `origin` with `.factory-runtime/` on `main`, the real deployed shims and hook | YES: the copied trees and their modes, `registry/runtime.json`, the shims, the health list, `registry/stop.json`, the counts | PASS 2026-11-01 (1.17) |
| 1.17 (restart of a live session) | YES: a pushed runtime commit makes the deployed SHA differ from the five live sessions on the VM | YES: `session.ended` with `end_reason: runtime-update`, the resumed `session.started` on the new SHA, the new windows and the absent `registry/stop.json` | PASS 2026-11-03 on the VM (cause `runtime-update`; `signal-restart` not reached) |
| 1.18 (pin, `install-check`, smoke test, `CF606` gate) | YES: the real npm install, the real `celestia` CLI, the real `build_runner` with a real socket, and real Claude Code 2.1.308 sessions in a scratch home | YES: the binary at the Factory path, the `install-check` lines, the response object of `celestia smoke-test` with its evidence file, the runner's answer and `registry/health.json` | PASS 2026-11-01 (1.18) |
| 1.19 (the auth gate, the login child, the socket methods, the CLI) | YES: the real `build_runner` and `celestia` CLI on a scratch home; the start case also runs the guest's real Claude Code 2.1.308 with a seeded Blueprint, the login cases use a stand-in `claude` for `auth status` and `auth login`; the guest case needs the User | YES: `CF612` and its URL, `registry/login.json` and its mode, the pasted code reaching the child, the child's pid after a timeout or cancel, and no URL in a record or log | PASS 2026-12-17 on `fcb88d43` (run `2026-12-17-03`): 01, 02, 04 PASS; 03 BLOCKED for the User's own sign-in |
| 1.21 (login --clipboard helper: start, URL open once, new code once, non-code wait, rejected code, ended, secret never printed, Agent `CF201`, `--code` with no clipboard) | YES for TC-1.21-01..03: the real `celestia` CLI and real runner from a scratch `runtime/` copy on the guest, a run-owned scratch `$FACTORY_HOME`, stand-in `claude` (same four behaviours as `2026-11-10-02/standin-02-claude.py`; TC-1.21-03 uses a rejecting variant), stand-in `pbpaste` and `open` first on `PATH`, and a seeded registered Dev shell for `CF201`. With `open_browser = false` (TC-1.21-02/03) the helper prints `Sign in at <url>` before waiting; the evidence copy redacts that URL. TC-1.21-01 runs with `open_browser = true` and a successful open, so its stdout stays the two plain sentences. TC-1.21-04 runs live on the User's Mac with real Claude Code, browser and clipboard (both browser flows: copy code → clipboard watcher, or browser auto-send → status poll) | YES: stdout/stderr, exit codes, sanitized stand-in call logs (`code=<redacted>`; the raw scratch log proves the trimmed code reached it), `pbpaste` read counter, `open` argv log, `registry/login.json` presence (never copied raw), runner log and records; the code and clipboard value absent from product outputs | PASS 2026-12-17 on the VM (run `tests/uat/run/2026-12-17-07/`, tested tree `db1d1bd5`, product `309eb44a`): TC-1.21-01..03 PASS; TC-1.21-04 PASS 2026-12-18 live on the User's Mac (run `2026-12-18-01`, DQ-L1/DQ-L2 in shape notes). Earlier runs: `2026-12-17-04` stopped on a TC-1.21-02 case defect (fixed); `-05`/`-06` predate later product/case fixes |
| 2.1 (help, `CF201`, input and holdout refusals, Role skills) | YES: the real `celestia` CLI, a real runner on a scratch home, a shell registered as the calling session, and the Role skill files | YES: the printed help, the response objects, the exit codes and the command lists read back from `_api.json` | PASS 2026-11-01 (2.1) |
| 2.3 (record reads, paging, archive, refusals) | YES: the real `celestia` CLI, a real runner on a scratch home, a shell registered as the calling session, and a seeded `.factory/` tree | YES: the response objects, the record order, the page size, the exit codes, and the seeded files read back | PASS 2026-11-01 (2.3) |
| 2.2 (Diary, Memory, `memory list`, Lab folder, Role skills) | YES: the real `celestia` CLI, a real runner on a scratch home, a shell registered as the calling session; the long Memory is seeded, because 200 `memory add` calls would take minutes | YES: the response objects, the appended lines read back, the file paths, the entry order, the capped page | PASS 2026-11-01 (2.2) |
| 2.4 (`handover write`, three scopes, Lab folder, `records show`, boot step 1) | YES: the real `celestia` CLI, a real runner on a scratch home, shells registered as `po` and `lab-1-dev`, and the Role skill files | YES: the response objects, the appended lines read back, the file paths, the `records show` and `records tail` answers, the boot sections, the renderer's exit code | PASS 2026-11-01 (2.4) |
| 2.8 (create, add-member, post, Lab files, refs, wake attempt) | YES: the real `celestia` CLI, a real runner on a scratch home, shells registered as `po`, `architect`, `lab-1-dev` and `lab-1-validator` | YES: the response objects, the Channel and inbox files read back, the runner log's wake line, `records tail` on the Lab Channel | PASS 2026-11-01 (2.8) |
| 2.8 (`general` at first start, a real Agent's wake) | YES: the real `celestia start` on the product repo, and the Delivery Manager's own pane posting with `celestia channel post` | YES: `channels/general.jsonl` read back after two starts, the receiver's inbox, its tab's wake line and the registry's `busy` | PASS 2026-11-03 (2.8) |
| 2.9 (the `PostToolUse` report, Term Set and Lab mapping, `contacts set`, Role skills) | YES: the real `celestia-hook post-tool-use`, the real runner on a scratch home whose config loads, shells registered as `delivery-manager`, `lab-1-dev` and `po`, the real `celestia contacts set` and `celestia status` | YES: the DM files read back, `registry/health.json`, the status data, the contacts document and its archive, the renderer's exit code | PASS 2026-11-01 (2.9) |
| 2.10 (the five fields, start steps, reply, wait, the 5-minute clock, move-up, `higher`, Role skills) | YES: the real `celestia` CLI, a real runner on a scratch home, one registered shell per Agent, a seeded `lab-1-general` Channel, old requests and a logged `runner.sleep`, and the real `loop` timer | YES: the response objects, `help/requests.jsonl` read back, the inbox files, the runner log's wake lines, the renderer's exit code | PASS 2026-11-01 (2.10) |
| 2.10 (a live DM routing to the Architect) | YES: five live sessions on the VM; the Review Lead opens a `higher` request, the DM messages the Architect, the Architect answers | YES: `help/requests.jsonl`, the DM's `help` item, the Architect's `help.replied` with `reply: answer`, the requester's `help-reply` items and acks | PASS 2026-11-03 on the VM |
| 2.11 (`push`, `pr open`, `comment`, `issue open`, `gh` answers, pace, Role skills) | YES: a real runner from a scratch `runtime/` copy, a stand-in `gh` first on `PATH` (a stateful local GitHub), a stand-in App token, a local bare `origin`, and one registered shell per Agent | YES: the response objects and exit codes, origin's refs and the worktree HEAD, the `gh` log (argv, stdin, token, config folder, times), the Role skill files | PASS 2026-11-01 (2.11) |
| 2.11 (the three labels on a real start) | YES: the real `celestia start` on the product repo with the App token, and one label deleted first | YES: `gh label list` with the App token before and after | PASS 2026-11-03 (2.11) |
| 2.12 (open, close, refusals, deadline, guard day, status, Role skills) | YES: a real runner from a scratch `runtime/` copy, a stand-in `gh` first on `PATH`, a stand-in App token, a scratch gate repo whose state worktree ignores `.factory/`, a stand-in `claude` for the wake gate, one registered shell per Agent, and a live `sleep` registered as the DM | YES: the response objects and exit codes, the `gh` log (argv, stdin, token, config folder), `escalations.jsonl` and the inbox files read back, the bell file, `budget.json`, the status answer, the Role skill files | PASS 2026-11-01 (2.12) |
| 2.13 (the GitHub watch, the `user-reply` item, the wake, the cursor, the lost loop, `decision record`, its copy and its answer, the refusals, Role skills) | YES: a real runner from a scratch `runtime/` copy, a stand-in `gh` first on `PATH` that also holds the issue comments, a stand-in App token, a scratch gate repo whose state worktree ignores `.factory/`, a stand-in `claude` for the wake gate, one registered shell per Agent, a live `sleep` registered as the DM, and the real `loop` timer | YES: the response objects and exit codes, the `gh` log (argv, stdin, token, config folder), `decisions.jsonl`, `escalations.jsonl`, `github-watch.json` and the inbox files read back, the bell file, the Role skill files, the renderer's exit code | PASS 2026-11-01 (2.13) |
| 2.5 (the triggers, the checkpoint wait, `/compact` by keys, the restore, the quiet baseline, `checkpoint_due` and the note, the `PreCompact` counts) | YES: a real runner on a scratch home whose stand-in `claude` answers `agents --json`, a registered shell per case, seeded meter readings and state files, the real `handover write` and `records show`, the real `post-tool-use`/`pre-compact`/`session-start` hooks, and one private tmux pane that shows a prompt | YES: `meter/<session>.state.json`, the bell file, `registry/health.json`, the hook's stdout, the listener's empty socket file, the pane's text, the registry's counts | PASS 2026-11-01 (2.5) |
| 2.6 (Lab Wiki writes, the Role and page refusals, the proposal file and record, holdout refs, the three evidence kinds, Role skills) | YES: a real runner from a scratch `runtime/` copy whose config loads, a stand-in `gh` first on `PATH` holding three PRs, two issue authors and two check runs, a stand-in App token, a scratch gate repo whose state worktree ignores `.factory/`, one registered shell per Agent, and one seeded `decision.recorded` | YES: the response objects and exit codes, the pages, the archive, `log.md`, `index.md`, the proposal file and `wiki-proposals/index.jsonl` read back, the `gh` log (argv), the Role skill files, the renderer's exit code | PASS 2026-11-01 (2.6) |
| 2.7 (the notice per end reason, `final-save` ending the wait, the missed save, the Role save lists) | YES: a real runner from a scratch `runtime/` copy with a stand-in App token and a scratch gate repo; `control.stop` sent from the run shell, which is registered as no session (an Agent shell is refused `CF201`), while registered shells and `sleep` processes stand in for the sessions, and the real `celestia final-save`, `diary add`, `memory add` and `wiki propose` do the save | YES: the inbox notice, `registry/stop.json` step times, the runner log's missed-save lines, `session.ended` with its `final_save` flag, the Diary and Memory read back by a later session, the Role skill files, the renderer's exit code | PASS 2026-11-01 (2.7) |
| 2.5 (a live Claude Code compaction and restore) | YES: the VM's live session, the real doorbell, the real `handover write`, a real PreCompact count and the real restore message, after the `d954425` and `b1eb0d9` submit fixes | YES: `registry/health.json`, `meter/<session>.state.json`, the pane's wake and restore lines, `registry/sessions.json` counts, the handover records naming the checkpoint they restored from | PASS 2026-11-03 on the VM (runs 2026-11-03-02 and 2026-11-03-03): the compaction starts only through the Enter retry, because the runner types into a non-empty prompt and the Tab menu never opens |
| 2.9 (a real Agent's `SendMessage`) | YES: a real `celestia start`, the Delivery Manager's own tab, and the `PostToolUse` hook from its Role `--settings` | YES: the DM file read back, the receiver's tab, the request id and the missing `guard.alert` | PASS 2026-11-03 (2.9) |
| 3.2 (the PO skill's `## Plan` section: the quick-flow files, the `stories.yaml` fields, the plan entries, the Plan PR) | YES: the checkout's `skills/factory-po/SKILL.md` and `runtime/celestia` | YES: the grep hits, and the skill's own plan example read back by the Story 3.1 `YamlPlanRepository` | PASS 2026-11-01 (VM, run 2026-11-01-21) |
| 3.4 (the start grade, the PO skill's setup section, the setup PR base) | YES: the VM's real `celestia start` on the product repo for the grade; the checkout's `skills/factory-po/SKILL.md` and `runtime/celestia` for the section; a scratch home, a local bare `origin` and a stand-in `gh` for the setup PR | YES: `grades/readiness.jsonl` and the `readiness` record read back, the grep hits and the section's own plan example read by `YamlPlanRepository`, the `gh` call log and the response object | NOT RUN |
| 3.8 (the branch-keyed hook, the socket address, the pause reason, `CF611`, the records bound) | YES: a scratch home with the real runner, the real `celestia-hook` and the real CLI; two throwaway git repos on `setup/*` and `story/*` | YES: the hook's empty answer or `CF202`, the DM Channel file, the status lines and `--json`, the CLI's `CF611`, the cut `text` and its `message` | PASS 2026-11-02 (VM, run 2026-11-02-08) |
| 3.7 (the Blueprint row, the `main` sync and the PO notice) | YES: the checkout's own hook process on three throwaway git repos (`blueprint/*`, `plan/*`, `story/*`); the shared harness `tests/uat/harness/story-3-7/` with a real runner on a scratch home, a stand-in App token, a local bare `origin` and a stateful `gh` stand-in | YES: the hook's empty answer or `CF202`, the PO's inbox line and bell file, `github-watch.json`, `registry/health.json`, the runner log, `origin`'s `staging` | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-05/`) |
| 3.7 (the Architect answers a routed design question) | NO: it needs a real Claude Code turn in a Factory-launched session, at the User's provider cost | YES: the Architect's tab, the `help-reply` text and `celestia session-log` | BLOCKED, the User runs it |
| 3.7 harness (`tests/uat/harness/story-3-7/`) | YES: `start-harness.sh fresh` lays out the scratch home, the bare `origin` with `staging` and `main`, the gate clone, the stand-in `gh` and `claude`, starts the runner and warms it until the deploy and the cursor exist | YES: `socket_exit=0`, `deployed_exit=0`, `cursor_exit=0` and `main=<sha>`, then the runner log, `github-watch.json`, the PO inbox and bell, and `origin`'s `staging` | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-06/`); host dry run of TC-3.7-02 passed all three parts |
| 1.13 (battery warning, sleep recovery) | NO: the VM cannot sleep (`sudo pmset sleepnow` answers `Unable to sleep system: error 0xe00002e2`, with `caffeinate` stopped first) and `tart suspend` cold-boots the guest; it has no battery (`pmset -g batt` reads `AC Power`, `hw.model` is `VirtualMac2,1`) | YES | BLOCKED 2026-11-03, the User runs them on a Mac that can suspend and run on battery |
| 5.9 (the loop's settle gate, the Gold and Silver grades after a merge, the DM drop notice, the `fix_story_id` rise, the one-record repeat) | YES: the runner's real `loop` timer entry `delivery.readiness`, the real `celestia` CLI and a scratch `git` origin on the VM; a commit pushed to `staging` stands in for a merge | YES: `grades/readiness.jsonl` read through `celestia records tail`, the DM's `agents/delivery-manager/inbox.jsonl`, and the stand-in `gh` call log | PASS 2026-11-05 (VM, runs `2026-11-05-18`, `-19` and `-21`) |
| 6.2 (the User's issue becomes one DM item, the PO's fix Story and Plan PR, the one merge comment and the refused close) | YES: the real runner's watch loop, the real `celestia pr open`, `celestia comment` and `celestia issue close` CLI, a scratch `git` origin and the stand-in `gh` on the VM. NO for the DM's `SendMessage` ask and the merge trigger: the harness runs no live Claude turn | YES: `agents/delivery-manager/inbox.jsonl`, `github-watch.json`, the stand-in `gh` issue/PR body and comment read back, the `gh` call log. NOT observable: that a DM Agent actually speaks the ask, and that a real merge is what starts the report | PASS (PO leg, acts) / BLOCKED (DM ask, merge trigger) 2026-11-06 (VM, runs `2026-11-06-05` and `2026-11-06-06`) |
| 6.1 (the one release report, its plain body and signature, the second-loop silence) | YES: the real runner's `delivery.release` entry, the real `celestia issue open` and `celestia inbox` CLI, a scratch `git` origin and the stand-in `gh` on the VM | YES: `agents/delivery-manager/inbox.jsonl`, the stand-in `gh` issue body read back, the DM skill text and the wake | PASS 2026-11-06 (VM, runs `2026-11-06-03` and `2026-11-06-04`) |
| 5.10 (the in-Epic Plan merge, the new-unit refusal, the running-Story spec refusal and the park-then-merge) | YES: the real runner, the real `celestia request` and `celestia review verdict` paths, a scratch `git` origin and the stand-in `gh` on the VM; the plan and the verdict are seeded as the PO and the Review Lead write them | YES: `requests.jsonl` read through the response objects, the stand-in `gh` call log and its `check_runs`/`merges`, `origin`'s `staging` and branch refs, the absence of `runs/billing.3/grades.jsonl`, and the DM's inbox | PASS 2026-11-06 (VM, runs `2026-11-06-01` and `2026-11-06-02`) |
| 6.5 (the look-ahead notice and wake on the last Story, the silence mid-unit, and the repeat claim) | YES: the real runner, the real `celestia run set` claim, park and re-claim, a seeded plan in the gate's `merge/` worktree, and registered DM and PO sessions on the VM. NO for the PO's Plan PR itself: that is a live Claude turn, which the harness does not run | YES: `agents/po/inbox.jsonl`, `registry/doorbell/po.bell`, `runs/<story>/state.jsonl`, and the skill text. NOT observable: that a PO Agent actually opens the next Plan PR from the notice | PASS 2026-11-06 (VM, run `2026-11-06-07/`) |
| 7.5 (the `interviews` Channel at start, the question's item and wake, no wake while paused, the installed skill text) | YES: the real `celestia start` on the product repo, the real `celestia channel post` inside the Operations Director's own pane, the real `celestia pause`/`resume`, and the installed `.claude/skills/` in the product. NO for a live Agent answer and a live Operations Director report: those are live Claude turns, which the harness does not run | YES: `channels/interviews.jsonl`, `agents/po/inbox.jsonl`, the ack records, the PO tab's wake count and the installed skill files. NOT observable: that an Agent actually answers, and that the report summarizes the answers | TC-7.5-01 BLOCKED; TC-7.5-02 Part A PASS; TC-7.5-02 Part B BLOCKED, a live turn. Run `2026-11-09-02` (VM) held every product leg on live turns — the header, the item, one wake, the paused item with no wake and the resume ack — and failed 7 of 24 checks on case tooling only; the four case defects (C6–C9) are fixed and a rerun confirms them |
| 7.6 (the Proposal body check and the PR base, the installed skill text) | YES: the real `celestia pr open` from an Operations Director shell on a scratch home with a local bare `origin` and a stand-in `gh`; the installed `.claude/skills/` in the product. NO for a live Proposal authored from a daily finding, its merge, the locked deploy, the next report and the rollback: those are live turns and real merges | YES: the CLI's `CF101` message and exit code, the stand-in `gh` call log (`--head`, `--base`, the body), the absence of a `pr create` for a refused body, and the installed skill file. NOT observable: that the Operations Director chooses and replays a change, and that a merged change moves its metric | NOT RUN (TC-7.6-01); TC-7.6-02 Part A NOT RUN, Part B BLOCKED |
| 7.7 (the digest gate, the publish PR, the check and merge, the three no-publish legs, the installed skill line) | YES: the real runner's `publishing` `loop` on the shared harness home, a real `celestia wiki write` from the Operations Director's and a Lab Agent's shell, the stand-in `gh` and the local bare `origin`, and a hand-pushed `wiki/<date>` branch for the out-of-prefix refusal. NO for a real GitHub repo, the App token, the real `factory/graded` ruleset and the Operations Director's own daily turn | YES: `registry/wiki-publish.json`, the stand-in `gh` call log (`pr create`, check `POST`, `pr merge`), its PR body and `check_runs`, `refs/heads/staging` and the `wiki/<date>` tree on the local `origin`, and the runner log's refusal line. NOT observable: that GitHub accepts the check and merges the PR for real | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-09/`) |
| E2E (the whole User workflow: the tool gate, the sign-in, `start`, the two-tab view, the approval gate, the audit trail, `stop`) | YES: the real `celestia` CLI on the VM with the window up, and the PO's own pane to type into as the User does | YES: the tmux windows and panes, the pane text, `.factory/` records, `git log` on the state branch, and a screenshot read back (NOT the CLI's own report) | PARTIAL 2026-11-10 (VM, run `tests/uat/run/2026-11-10-04/`) |

### Desktop observation

Most cases are settled by tmux text, a `.factory/` record, a file or the CLI's printed answer, and a
run that only reads those is a complete run. Use the guest desktop through `cua-vm` when the case
observes something those cannot show: an iTerm2 window, tab or pane as the User sees it, a macOS
dialog, or a drawn surface such as the status line. `AGENTS.md` §15 "When to drive the desktop" holds
the split.

- A visible screen needs `tart-box gui`. `tart-box start` is headless, and `cua-vm` then finds no
  window; the run summary says which boot the run used.
- The `cua-vm` tools stay listed while the VM is off, because the host relay serves the tool snapshot.
  A call before `tart-box start` answers `cua-vm: guest is not reachable`; stop the VM only between
  cases, and start it again before the next desktop step.
- A desktop step saves its screenshot into the run's `evidence/` folder and records one line of what
  was seen and which recorded fact it matches.
- A case that adds a desktop step says in its `**Host / environment**` line what it expects to see
  there, so a later runner does not have to guess.

### Waiting on a live Agent

Never wait a guessed duration. Poll the fact and return the moment it is true:

```bash
tests/uat/harness/wait_until.sh 420 10 -- <check command>
```

It prints a heartbeat per attempt, says `met after <n>s` on success, exits 1 on timeout and 2 on bad
usage. A live case waits for a fact, not a stopwatch: the first line of `celestia status` reading
`Running. 5 idle.`, one new line in `decisions.jsonl`, a runner process gone. A bare `sleep` either
wastes the wait or reads a half-written state, and a command left blocking in the foreground reads to the
User as a hang. Both cost more than the poll: the User cannot tell a slow Agent from a stuck one.

### Watching a live court for a stop, a hang or silence

A watch that waits only for events misses a court that stops in silence: on 2026-12-03 three Agents
waited on each other for minutes with every pane idle. Watch for silence and stuck work too. Two harness
scripts do it; run both in the guest login shell, so `gh` has the login token:

```bash
export FACTORY_HOME=~/.celestia/<owner>-<name> FACTORY_REPO=<owner>/<name>
zsh -lic "$PROJECT_ROOT/tests/uat/harness/court_snapshot.sh 15"      # one look: Agents, PRs, issues, records, unread items, old calls
zsh -lic "$PROJECT_ROOT/tests/uat/harness/court_watch.sh 1500 <pr>"  # returns on the first signal below
```

`court_watch.sh` prints one line and exits 0 on the first signal, 1 on timeout and 2 on bad usage. Start
it as a background job and read its line when it ends; start it again after each look.

| Signal | What it means | First look |
| --- | --- | --- |
| `PR #<n> is <state>` | The watched PR merged or closed | `court_snapshot.sh`; the next owner should act within one loop |
| `NEW #<n> issue …` / `NEW #<n> PR …` | An Escalation, a Story PR, a Setup PR or a Blueprint Change PR waits | Read it as the User would; a PR to `main` waits for the User |
| `STUCK <pid> …` | A `celestia` call lived past `STUCK_CALL_S` (150 s). The runner answers in seconds, so the call waits on its own stdin, or the runner does not answer | `lsof -p <pid> \| grep ' 0u'`: a `unix` socket there means the call reads stdin that never closes. Read the shell command: `ps -ww -o command= -p $(ps -o ppid= -p <pid>)`; any `<` in it, a heredoc or a quoted `<title>`, is the trigger |
| `WAITING <names>` | An Agent waits on a permission prompt or on a question it asked in its own pane | Capture its pane; read the question in its transcript |
| `STALLED <name> …` | An Agent is `busy`, but neither its transcript nor any subagent transcript grew for `SILENCE_S` (180 s) | Capture its pane first: a spinner with a fresh timer and a running command (`uv sync`, a test run) is work, not a stall. Then list its child processes (`pgrep -P <claude pid>`); a stuck background shell keeps an Agent `busy` for good. Claude Code's own `caffeinate -i -t 300` child is normal |
| `SILENT …` | No Agent `busy` and no new record for `SILENCE_S` | Read every Agent's last words (below): look for an "I'm waiting for …" chain and a question written only in a pane |

Rules that cost a run to learn:

- **`busy` is no proof of progress.** An Agent is `busy` while it, one of its subagents or one of its
  background tasks runs. A stuck background shell keeps it `busy`, and the runner sends no wake to a
  `busy` Agent, so its inbox is never rung.
- **`idle` is no proof of a finished step either.** A Dev Agent's turn can end while a background subagent
  still builds; its pane looks idle and its build goes on.
- **Read an Agent's words in its transcript, not in its pane.** Find the session in
  `$FACTORY_HOME/registry/sessions.json` by `agent_id`, then read
  `$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl`; its subagents write under
  `<session_id>/` beside it. The last assistant text names what the Agent waits for.
- **A silent court is usually a wait chain.** Read each Agent's last words and draw who waits on whom. On
  2026-12-03 the PO and the Delivery Manager both waited for a Review Lead verdict that nobody had asked
  for, and the PO waited on a question it had written only in its own pane.
- **Check the unread inbox items.** `court_snapshot.sh` lists them. An unread item for an Agent with no live
  session, or for a `busy` Agent, will not be read.
- **Before typing into a pane, read its prompt line.** A ghost suggestion (`❯ go ahead`) may already sit
  there. Send the text with `send-keys -l`, then a separate `Enter`, and confirm the line arrived as a new
  user entry in the transcript.
- **Log every workaround.** A kill, a typed hint or a hand merge goes into the run's `log.md` with its
  time and the finding it works around, so the result is not credited to the Factory.

### GitHub in a case

A case that observes or changes GitHub uses one of two credentials. Both live only in the guest.

| Task | Credential | Command shape |
| --- | --- | --- |
| Observe a PR, comment, check or branch | guest login-shell token | `zsh -lic "gh ..."` |
| Act as the Factory, or clean up | App installation token in `$FACTORY_HOME/secrets/app-token` | `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" GH_CONFIG_DIR="$FACTORY_HOME/gh" gh ...` |

The login-shell token is the manager PAT in the guest `~/.zshrc`; a non-interactive SSH session has none.
The App token has Contents and Pull requests write, so it can close a PR and delete a branch
([`docs/setup-github-app.md`](../../docs/setup-github-app.md), "repository permissions"). A case that must
prove the Factory's own access reads `$FACTORY_HOME/secrets/app-token`; any other read may use the login
shell.

[`harness/credentials.md`](harness/credentials.md) names the items and the four rules. Read a value into
`GH_TOKEN`; never print it, copy it to the host, or write it into `evidence/`.

Observe the PR the case created:

```bash
zsh -lic "gh pr list --state all --limit 100 --json number,headRefName,state,baseRefName,mergedAt" \
  > "$RUN_DIR/evidence/tc-<id>-prs.json"
zsh -lic "gh pr view <number> --json number,state,headRefOid,baseRefName,mergedAt,url" \
  > "$RUN_DIR/evidence/tc-<id>-pr.json"
```

Observe the checks, the comments and the `staging` head:

```bash
zsh -lic "gh api repos/bmad-labs/celestia-factory-test/commits/<sha>/check-runs" \
  > "$RUN_DIR/evidence/tc-<id>-checks.json"
zsh -lic "gh api repos/bmad-labs/celestia-factory-test/issues/<number>/comments" \
  > "$RUN_DIR/evidence/tc-<id>-comments.json"
zsh -lic "gh api repos/bmad-labs/celestia-factory-test/commits/staging --jq .sha" \
  > "$RUN_DIR/evidence/tc-<id>-staging-sha.txt"
```

Close the PR and delete its branch in cleanup:

```bash
zsh -lic "gh pr close <number> --delete-branch" > "$RUN_DIR/evidence/tc-<id>-cleanup.txt" 2>&1 || true
GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" GH_CONFIG_DIR="$FACTORY_HOME/gh" \
  git -C "$PRODUCT_ROOT" -c credential.helper='!gh auth git-credential' \
  push origin --delete <branch>
zsh -lic "gh api repos/bmad-labs/celestia-factory-test/branches/<branch>"   # want HTTP 404
```

An assertion reads the evidence file, never the product's own report:

```bash
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["state"]=="OPEN", d' \
  "$RUN_DIR/evidence/tc-<id>-pr.json"
```

A failed case keeps its PR and branch until the main agent triages it. A passed case removes them before
`tart-box stop`, so the next case starts from a clean repo.

### Prerequisites

- Python 3.14 with `uv`, `tmux`, and Claude Code 2.1.308 on `PATH` for the BLOCKED cases.
- A scratch Factory home on a short path; the runner serves it.
- The Factory's private tmux server (`-L celestia`), never the User's own.
- No GitHub access, no keychain and no product repo for a scratch-home case. A case that names
  `bmad-labs/celestia-factory-test` uses the guest's App key; `### GitHub in a case` gives the commands.

### Setup commands

```bash
export PROJECT_ROOT="$(git rev-parse --show-toplevel)"
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/$(date +%Y-%m-%d)-01"
mkdir -p "$RUN_DIR/evidence"
# a Unix socket path is capped at 103 bytes: keep the home short, symlink it from the run folder
export UAT_HOME="/tmp/cfuat-01/home"
mkdir -p "$UAT_HOME/registry" "$UAT_HOME/gate/state/.factory" "$UAT_HOME/logs"
ln -sfn "$UAT_HOME" "$RUN_DIR/home"
export FACTORY_HOME="$UAT_HOME"
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/runner.log" 2>&1 &
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
tmux -L celestia new-window -d -P -F '#{window_id} #{pane_pid}' -t factory: -n Po -c "$RUN_DIR" sh
# the pane runs the case commands, so it needs the same variables
tmux -L celestia send-keys -t "$WINDOW_ID" \
  "export RUN_DIR=$RUN_DIR PROJECT_ROOT=$PROJECT_ROOT FACTORY_HOME=$FACTORY_HOME SESSION_ID=$SESSION_ID" Enter
```

The runner's own shims are `bin/celestia-hook` and `bin/celestia-guard`; the installer writes `bin/celestia`.
When a run needs the CLI and the installer has not run, write the same wrapper:

```bash
printf '#!/bin/sh\nexec %s run --no-project %s "$@"\n' "$(command -v uv)" \
  "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" > "$FACTORY_HOME/bin/celestia"
chmod 755 "$FACTORY_HOME/bin/celestia"
```

### Environment variables

| Variable | Purpose | Example |
| --- | --- | --- |
| `$PROJECT_ROOT` | the Factory checkout | `~/Work/celestia-factory` |
| `$RUN_DIR` | this run's folder | `$PROJECT_ROOT/tests/uat/run/2026-10-31-01` |
| `$PRODUCT_ROOT` | the product repo the Factory serves | a clone of the product repo under test |
| `$FACTORY_HOME` | the scratch home the runner serves | `/tmp/cfuat-01/home` |
| `$CELESTIA_ROOT` | the folder that holds `tools/claude/` and the homes | `dirname "$FACTORY_HOME"` |
| `$RUNTIME_DIR` | a scratch copy of `runtime/`, when a case changes its config | `$RUN_DIR/runtime` |
| `$SESSION_ID` | the registered session id | a UUIDv4 |
| `$AGENT_ID` | the registered Agent | `po` |
| `$WINDOW_ID`, `$PANE_PID` | the tmux window and its shell pid | `@1`, `48211` |

## 5. Test Case Index

One case file per behaviour. Status is per run: `PASS`, `NOT RUN` (runnable, not yet run), `BLOCKED` (needs
a live Claude Code turn at the User's cost, or the User's own Mac). A case that needs GitHub uses the
guest's App key and is runnable; `### GitHub in a case` says how.

| TC-ID | Name | Priority | Status | File |
| --- | --- | --- | --- | --- |
| TC-1.1-01 | The repo tree matches the design | High | PASS | `TC-1.1-01-scaffold-matches-design.md` |
| TC-1.1-02 | `install-check` reports every tool and passes | Critical | PASS | `TC-1.1-02-install-check-reports-every-tool.md` |
| TC-1.1-03 | `install-check` refuses a tool below its minimum | High | PASS | `TC-1.1-03-install-check-refuses-a-too-old-tool.md` |
| TC-1.2-01 | The first install copies the Factory and writes default settings | Critical | PASS | `TC-1.2-01-install-writes-the-runtime.md` |
| TC-1.2-02 | A re-install keeps the User's config and replaces Factory files | High | PASS | `TC-1.2-02-reinstall-keeps-the-user-config.md` |
| TC-1.2-03 | The install stops when the tool check fails | High | PASS | `TC-1.2-03-install-stops-on-a-failed-tool-check.md` |
| TC-1.2-04 | The install stops before it deletes a local Factory change | High | PASS | `TC-1.2-04-install-stops-before-it-deletes-local-changes.md` |
| TC-1.3-01 | The installed settings load as one typed Config | Critical | PASS | `TC-1.3-01-settings-load-as-a-typed-config.md` |
| TC-1.3-02 | An empty required setting refuses the load with CF604 | Critical | PASS | `TC-1.3-02-empty-required-setting-refuses.md` |
| TC-1.3-03 | Invalid settings refuse the load with CF608 | High | PASS | `TC-1.3-03-invalid-setting-refuses.md` |
| TC-1.3-04 | Display names come from the active Term Set | Medium | PASS | `TC-1.3-04-display-names-come-from-the-term-set.md` |
| TC-1.4-01 | An append writes one schema-checked record line | Critical | PASS | `TC-1.4-01-append-writes-one-record-line.md` |
| TC-1.4-02 | A repeated request id is idempotent, a changed one is refused | High | PASS | `TC-1.4-02-request-id-is-idempotent.md` |
| TC-1.4-03 | A log rolls over and a snapshot keeps its old version | High | PASS | `TC-1.4-03-rollover-and-snapshot.md` |
| TC-1.5-01 | The runner mints an App installation token | Critical | PASS | `TC-1.5-01-mint-installation-token.md` |
| TC-1.5-02 | A missing App key refuses the token mint with CF604 | High | PASS | `TC-1.5-02-missing-app-key-refuses.md` |
| TC-1.5-03 | The state branch is a clone, a worktree, and a bot commit | High | PASS | `TC-1.5-03-state-branch-commit-and-push.md` |
| TC-1.6-01 | `celestia status` answers from the runner socket | Critical | PASS | `TC-1.6-01-status-answers-on-the-socket.md` |
| TC-1.6-02 | A command without a runner refuses with CF601 and exit 1 | Critical | PASS | `TC-1.6-02-runner-down-refuses.md` |
| TC-1.6-03 | The socket answers protocol faults and binds the caller | High | PASS | `TC-1.6-03-socket-protocol-and-callers.md` |
| TC-1.7-01 | A Blueprint without a PRD or a technical design is refused | Critical | PASS | `TC-1.7-01-missing-blueprint-part-refuses.md` |
| TC-1.7-02 | A `claude` whose version differs from the pin refuses the start | High | PASS | `TC-1.7-02-claude-version-drift-refuses.md` |
| TC-1.7-03 | A passing start builds the work clone with its worktrees | High | PASS | `TC-1.7-03-start-prepares-work-clone.md` |
| TC-1.8-01 | One tmux window per shared Agent, each with its Profile flags | Critical | PASS | `TC-1.8-01-agent-windows-and-profile-argv.md` |
| TC-1.8-02 | A launch registers the session and records what it started with | Critical | PASS | `TC-1.8-02-launch-records-and-settings-pins.md` |
| TC-1.8-03 | One process per session id, and the pane pid is that process | High | PASS | `TC-1.8-03-one-process-per-session-id.md` |
| TC-1.9-01 | No `factory` session prints the attach command and still exits 0 | High | BLOCKED | `TC-1.9-01-no-session-prints-the-attach-command.md` |
| TC-1.9-02 | `celestia open` attaches one iTerm2 window with one tab per Agent | Critical | PASS | `TC-1.9-02-open-attaches-one-tab-per-agent.md` |
| TC-1.9-03 | `celestia start` opens the view by itself after an ok start | Critical | PASS | `TC-1.9-03-start-opens-the-view.md` |
| TC-1.10-01 | A Protected write outside the Role's row is denied and reported | Critical | PASS | `TC-1.10-01-protected-write-denied-with-alert.md` |
| TC-1.10-02 | `gh` writes are denied and `gh` reads pass | Critical | PASS | `TC-1.10-02-gh-write-denied-read-allowed.md` |
| TC-1.10-03 | The project guard ends a Factory-worktree session and leaves the User's own alone | High | PASS | `TC-1.10-03-project-guard-without-factory-home.md` |
| TC-1.11-01 | A live `waiting` Agent is marked `blocked` and never woken | Critical | PASS | `TC-1.11-01-waiting-agent-marked-blocked.md` |
| TC-1.11-02 | A closed Agent tab is recorded and resumed at once | Critical | PASS | `TC-1.11-02-closed-tab-resumed.md` |
| TC-1.11-03 | Two failed Agent lists open one health problem and keep every status | High | PASS | `TC-1.11-03-agent-list-failure-opens-health-problem.md` |
| TC-1.12-01 | `celestia inbox` returns and acks the waiting items | Critical | PASS | `TC-1.12-01-inbox-reads-and-acks.md` |
| TC-1.12-02 | `SessionStart` saves the socket and answers the bell path | High | PASS | `TC-1.12-02-session-start-saves-socket.md` |
| TC-1.12-03 | `FileChanged` rings the doorbell | High | PASS | `TC-1.12-03-file-changed-rings.md` |
| TC-1.12-04 | `CwdChanged` re-registers the bell watch | High | PASS | `TC-1.12-04-cwd-changed-rewatches.md` |
| TC-1.12-05 | A real idle Agent is woken and reads its inbox | Critical | PASS | `TC-1.12-05-live-wake.md` |
| TC-1.12-06 | A paused Factory wakes only for a notice | Medium | PASS | `TC-1.12-06-paused-wakes-notice-only.md` |
| TC-1.13-01 | The runner holds `caffeinate` and releases it when paused | Critical | PASS | `TC-1.13-01-holds-caffeinate-and-releases-on-pause.md` |
| TC-1.13-02 | One battery warning per battery period | High | BLOCKED | `TC-1.13-02-warns-once-per-battery-period.md` |
| TC-1.13-03 | A sleep gap is recorded and a dead session resumes | Critical | BLOCKED | `TC-1.13-03-sleep-gap-records-and-resumes.md` |
| TC-1.14-01 | Pause and resume reach every Agent and the Mac | Critical | PASS | `TC-1.14-01-pause-and-resume-reach-every-agent.md` |
| TC-1.14-02 | `hold` and `--off` set one Agent's flag, by id or display name | High | PASS | `TC-1.14-02-hold-one-agent.md` |
| TC-1.14-03 | Stop saves, signals, records the end and boots the job out | Critical | PASS | `TC-1.14-03-stop-saves-and-boots-the-job-out.md` |
| TC-1.14-04 | The `factory` skill maps the User's words to the CLI | High | PASS | `TC-1.14-04-factory-skill-maps-the-words.md` |
| TC-1.15-01 | The status line writes one reading and prints one line | Critical | PASS | `TC-1.15-01-status-line-writes-the-reading.md` |
| TC-1.15-02 | The meter pass sums the readings and sets the guard | Critical | PASS | `TC-1.15-02-meter-pass-sums-and-guards.md` |
| TC-1.15-03 | A plan rate limit pauses every Agent and the reset resumes them | Critical | PASS | `TC-1.15-03-rate-limit-pauses-and-resumes.md` |
| TC-1.16-01 | The status fits three plain lines | Critical | PASS | `TC-1.16-01-status-fits-three-plain-lines.md` |
| TC-1.16-02 | A blocked Agent is named and a held Agent reads held | Critical | PASS | `TC-1.16-02-blocked-agent-named-and-hold-shown.md` |
| TC-1.16-03 | `--json` carries the same facts as the summary | High | PASS | `TC-1.16-03-json-carries-the-same-facts.md` |
| TC-1.17-01 | A new runtime SHA on `main` is deployed read-only and the shims move to it | Critical | PASS | `TC-1.17-01-new-runtime-sha-is-deployed.md` |
| TC-1.17-02 | A deployed tree changed on disk is redeployed from `main` | High | PASS | `TC-1.17-02-tampered-deploy-is-replaced.md` |
| TC-1.17-03 | A runtime that fails its own config check never runs, and the problem is recorded | Critical | PASS | `TC-1.17-03-invalid-runtime-keeps-the-old-one.md` |
| TC-1.17-04 | A Profile change does not touch a running session; its launch Profile decides | Critical | PASS | `TC-1.17-04-profile-change-keeps-the-running-session.md` |
| TC-1.17-05 | The `PreCompact` report is counted per session | High | PASS | `TC-1.17-05-precompact-is-counted-per-session.md` |
| TC-1.17-06 | A due session ends through the shutdown order and comes back on the deployed runtime | Critical | PASS | `TC-1.17-06-restart-through-the-shutdown-order.md` |
| TC-1.18-01 | The Factory's own binary is a real file, and a new pin installs beside the old one | Critical | PASS | `TC-1.18-01-factory-owns-its-claude-code.md` |
| TC-1.18-02 | `install-check` refuses a symlink to the User's `claude` at the Factory path | Critical | PASS | `TC-1.18-02-install-check-refuses-the-users-claude.md` |
| TC-1.18-03 | `celestia smoke-test` proves the eight behaviours on 2.1.308 and logs the real inputs | Critical | PASS | `TC-1.18-03-smoke-test-proves-the-pin.md` |
| TC-1.18-04 | A failing smoke test refuses the start with `CF606` and launches nothing | Critical | PASS | `TC-1.18-04-cf606-blocks-the-start.md` |
| TC-2.1-01 | `celestia <command> --help` prints the contract from the API | Critical | PASS | `TC-2.1-01-help-comes-from-the-api.md` |
| TC-2.1-02 | The runner refuses a command outside the caller's Role with `CF201` | Critical | PASS | `TC-2.1-02-a-role-is-refused-another-roles-command.md` |
| TC-2.1-03 | Input is refused with `CF101` naming the field, a stdin object is ignored under flags, and a holdout ref is refused with `CF103` | Critical | NOT RUN | `TC-2.1-03-input-and-holdout-refusals.md` |
| TC-2.1-04 | Each Role skill lists only its Role's commands and carries the boot order | High | PASS | `TC-2.1-04-role-skills-list-only-their-commands.md` |
| TC-2.3-01 | `records tail` and `records search` answer one log, paged, across its archive | Critical | PASS | `TC-2.3-01-tail-search-page-and-archive.md` |
| TC-2.3-02 | A page over 25,000 tokens stops early and says so | High | PASS | `TC-2.3-02-page-stops-at-the-cap.md` |
| TC-2.3-03 | `records show` answers one record by id and one snapshot file whole | Critical | PASS | `TC-2.3-03-show-one-record-or-snapshot.md` |
| TC-2.3-04 | An unknown or incomplete name is `CF102`, a bad path is `CF101`, a holdout is `CF103` | High | PASS | `TC-2.3-04-refusals-cf102-cf101-cf103.md` |
| TC-2.2-01 | `diary add` appends one `diary.*` record, and a decision needs a reason | Critical | PASS | `TC-2.2-01-diary-add-appends-one-record.md` |
| TC-2.2-02 | `memory add` and `memory retire` append; retiring never deletes | Critical | PASS | `TC-2.2-02-memory-add-and-retire-append.md` |
| TC-2.2-03 | `memory list` answers the active Memory, newest first, capped | Critical | PASS | `TC-2.2-03-memory-list-active-and-capped.md` |
| TC-2.2-04 | A Lab Agent keeps its Diary and Memory in its Lab's folder | High | PASS | `TC-2.2-04-lab-agent-keeps-its-own-folder.md` |
| TC-2.2-05 | Every Role skill reads the Agent Memory after the Handover Note and before the User Priorities | High | PASS | `TC-2.2-05-role-skills-read-memory-at-boot.md` |
| TC-2.4-01 | `handover write` appends one note for each scope, and a broken scope is refused | Critical | PASS | `TC-2.4-01-handover-write-appends.md` |
| TC-2.4-02 | A Lab Agent keeps its Handover Note in its Lab's folder | High | PASS | `TC-2.4-02-lab-agent-keeps-its-note.md` |
| TC-2.4-03 | `records show --record handover --id` answers a note in full | Critical | PASS | `TC-2.4-03-records-show-the-note.md` |
| TC-2.4-04 | Every Role skill reads the Handover Note first at boot | High | PASS | `TC-2.4-04-role-skills-read-the-note-first.md` |
| TC-2.8-01 | `channel create` writes the header in the shared or Lab folder | Critical | PASS | `TC-2.8-01-channel-create.md` |
| TC-2.8-02 | `channel add-member` follows the owner and public rules | Critical | PASS | `TC-2.8-02-channel-add-member.md` |
| TC-2.8-03 | `channel post` writes one message, one item per receiver, then rings | Critical | PASS | `TC-2.8-03-channel-post.md` |
| TC-2.8-04 | The first start opens a public `general` Channel | Critical | PASS | `TC-2.8-04-general-channel-on-first-start.md` |
| TC-2.8-05 | A Channel post wakes its receiver on a real session | Critical | PASS | `TC-2.8-05-channel-post-wakes.md` |
| TC-2.9-01 | A delivered `SendMessage` is recorded in its sorted `dm-` Channel | Critical | PASS | `TC-2.9-01-send-message-recorded.md` |
| TC-2.9-02 | A Lab member's name comes from `labs.jsonl` and its file stays shared | High | PASS | `TC-2.9-02-lab-name-and-shared-file.md` |
| TC-2.9-03 | An unknown display name writes no record and opens one health problem | High | PASS | `TC-2.9-03-unknown-name-opens-one-problem.md` |
| TC-2.9-04 | `contacts set` replaces the file whole, and only the Delivery Manager may run it | Critical | PASS | `TC-2.9-04-contacts-set-replaces.md` |
| TC-2.9-05 | Every Role skill gives the contacts rule, and the generated block is untouched | High | PASS | `TC-2.9-05-role-skills-name-the-rule.md` |
| TC-2.9-06 | A real Agent's `SendMessage` reaches the DM file | Critical | PASS | `TC-2.9-06-live-agent-send-message.md` |
| TC-2.10-01 | The five fields open a request at the Lab; an empty `looked` is `CF101` | Critical | PASS | `TC-2.10-01-help-request-open.md` |
| TC-2.10-02 | The start step is the Lab, the Delivery Manager, or `higher` | Critical | PASS | `TC-2.10-02-start-step-per-role.md` |
| TC-2.10-03 | A helper's answer closes the request as `answered` and rings the requester | Critical | PASS | `TC-2.10-03-answer-closes-the-request.md` |
| TC-2.10-04 | A wait reply keeps the request open and names the minutes | Critical | PASS | `TC-2.10-04-wait-reply-keeps-it-open.md` |
| TC-2.10-05 | Five awake minutes move a step up; a sleep and a wait do not | Critical | PASS | `TC-2.10-05-five-awake-minutes.md` |
| TC-2.10-06 | `move-up` opens the next step, and the three refusals | Critical | PASS | `TC-2.10-06-move-up-and-its-refusals.md` |
| TC-2.10-07 | Step `higher` is the DM's; routing Agents answer; silence bounces it back | Critical | PASS | `TC-2.10-07-higher-step-and-routing.md` |
| TC-2.10-08 | Every Role skill says when to ask; the generated block is clean | High | PASS | `TC-2.10-08-role-skills-say-when-to-ask.md` |
| TC-2.10-09 | A live DM routes a `higher` request to the Architect | Critical | PASS | `TC-2.10-09-live-dm-routes-to-architect.md` |
| TC-2.11-01 | `celestia push` pushes the caller's own branch from its own worktree | Critical | PASS | `TC-2.11-01-push-own-branch.md` |
| TC-2.11-02 | `celestia pr open` writes through `gh` with the App token and the base of its kind | Critical | PASS | `TC-2.11-02-pr-open-through-gh.md` |
| TC-2.11-03 | `celestia comment` posts once, replies in a review thread, and repeats safely | Critical | PASS | `TC-2.11-03-comment-through-gh.md` |
| TC-2.11-04 | `celestia issue open` writes the issue, its label and the User as assignee | Critical | PASS | `TC-2.11-04-issue-open-through-gh.md` |
| TC-2.11-05 | A refused token renews, a rate limit waits, a refusal is `CF502`, a timeout is `CF501` | Critical | PASS | `TC-2.11-05-gh-answer-handling.md` |
| TC-2.11-06 | Writes go one at a time, at most one per second, under each Agent's own name | Critical | PASS | `TC-2.11-06-writes-one-per-second.md` |
| TC-2.11-07 | Every Role skill adds the two commit trailers and no `Co-authored-by` | High | PASS | `TC-2.11-07-role-skills-commit-trailers.md` |
| TC-2.11-08 | The Factory start creates the three labels | Critical | PASS | `TC-2.11-08-labels-on-start.md` |
| TC-2.11-09 | A rejected push is `CF503` | Critical | PASS | `TC-2.11-09-push-rejected.md` |
| TC-2.12-01 | `celestia escalation open` asks one question the User understands in 30 seconds | Critical | PASS | `TC-2.12-01-escalation-open-through-gh.md` |
| TC-2.12-02 | Only the three Roles ask the User, and only from inside a session | Critical | PASS | `TC-2.12-02-roles-and-sessions-refused.md` |
| TC-2.12-03 | Every Role skill states the writing rules, and the generated block is untouched | High | PASS | `TC-2.12-03-role-skills-writing-rules.md` |
| TC-2.12-04 | The opener closes an answered Escalation, and no one else may | Critical | PASS | `TC-2.12-04-close-after-the-answer.md` |
| TC-2.12-05 | A safe default is used when the deadline passes in awake time | Critical | PASS | `TC-2.12-05-deadline-default-in-awake-time.md` |
| TC-2.12-06 | A guard day gives the DM one notice, and the DM asks the User once | Critical | PASS | `TC-2.12-06-budget-guard-dm-escalation.md` |
| TC-2.12-07 | `celestia status` counts the question that waits for the User | High | PASS | `TC-2.12-07-status-counts-the-question.md` |
| TC-2.6-01 | `wiki write` replaces the page, archives the old one, logs it, and lists every page | Critical | PASS | `TC-2.6-01-lab-wiki-write.md` |
| TC-2.6-02 | Only the Lab's Agents and the DM write a Lab Wiki; the Factory Wiki is refused | Critical | PASS | `TC-2.6-02-wiki-write-refusals.md` |
| TC-2.6-03 | `wiki propose` writes the file and one record; a holdout is `CF103` | Critical | PASS | `TC-2.6-03-wiki-propose.md` |
| TC-2.6-04 | A lesson needs evidence; a Decision Record is the one that works offline | Critical | PASS | `TC-2.6-04-lesson-needs-evidence.md` |
| TC-2.6-05 | The other evidence kinds: the User's issue, a merged PR that passed its checks | Critical | PASS | `TC-2.6-05-evidence-issue-and-merged-pr.md` |
| TC-2.6-06 | Every Role skill states the evidence rule; the Lab skills add the Lab Wiki | High | PASS | `TC-2.6-06-role-skills-wiki.md` |
| TC-2.7-01 | Every shutdown cause has one notice naming the cause and the three writes | Critical | PASS | `TC-2.7-01-one-notice-per-end.md` |
| TC-2.7-02 | `celestia final-save` lets the stop go on at once | Critical | PASS | `TC-2.7-02-final-save-goes-on-at-once.md` |
| TC-2.7-03 | A missed save is logged with its Agent and reason, and the next session reads the last save | Critical | PASS | `TC-2.7-03-missed-save-and-next-start.md` |
| TC-2.7-04 | Every Role skill names its save list and ends with `celestia final-save` | High | PASS | `TC-2.7-04-role-skills-save-list.md` |
| TC-2.5-01 | The context trigger rings the checkpoint doorbell and starts the wait | Critical | PASS | `TC-2.5-01-context-trigger-rings-the-doorbell.md` |
| TC-2.5-02 | No checkpoint rings once more, then opens a problem and no compaction | Critical | PASS | `TC-2.5-02-no-checkpoint-rings-once-more-then-problem.md` |
| TC-2.5-03 | The checkpoint arrives and `/compact` is typed at once, with nothing over the messaging socket | Critical | PASS 2026-12-25 on the VM | `TC-2.5-03-the-focus-note-is-typed-at-once.md` |
| TC-2.5-05 | The restore message, the checkpoint read, and the quiet baseline | Critical | PASS | `TC-2.5-05-restore-message-read-and-baseline.md` |
| TC-2.5-06 | A busy session past the late share is told a checkpoint is due, until it saves one | Critical | PASS | `TC-2.5-06-late-checkpoint-note-until-saved.md` |
| TC-2.5-07 | The idle trigger respects the token minimum and the quiet baseline | High | PASS | `TC-2.5-07-idle-limits-and-quiet-baseline.md` |
| TC-2.5-08 | `PreCompact` counts planned and unplanned, and the restore names the checkpoint | Critical | PASS | `TC-2.5-08-planned-unplanned-counts-and-restore-name.md` |
| TC-2.5-09 | The restore is sent once more after five minutes, then a health problem | Critical | PASS | `TC-2.5-09-restore-resent-then-problem.md` |
| TC-2.5-10 | A real Claude Code session compacts and restores | Critical | PASS | `TC-2.5-10-live-compaction-and-restore.md` |
| TC-2.13-01 | A User's comment becomes one `user-reply` item, the opener is rung, the cursor moves | Critical | PASS | `TC-2.13-01-user-reply-item-from-a-comment.md` |
| TC-2.13-02 | A lost loop re-reads the same cursor and writes no duplicate | Critical | PASS | `TC-2.13-02-lost-loop-re-reads-the-cursor.md` |
| TC-2.13-03 | `decision record` writes the record, the copy and `escalation.answered` | Critical | PASS | `TC-2.13-03-decision-record-copy-and-answer.md` |
| TC-2.13-04 | A copy with no issue or PR is `CF101`; an unknown Escalation `CF102`; a reused request id `CF104` | High | PASS | `TC-2.13-04-decision-record-refusals.md` |
| TC-2.13-05 | Only a Decision Record counts, in every Role skill; the generated block is clean | High | PASS | `TC-2.13-05-role-skills-only-a-decision-counts.md` |
| TC-3.2-01 | The PO skill plans a small requirement in the quick flow | High | PASS 2026-11-01 (VM, run 2026-11-01-21) | `TC-3.2-01-po-plans-a-quick-flow-spec.md` |
| TC-3.3-01 | The PO skill plans a large requirement in the project flow | High | PASS 2026-11-02 (VM, run 2026-11-02-04) | `TC-3.3-01-po-plans-a-large-requirement-in-the-project-flow.md` |
| TC-3.4-01 | The start records the readiness grade of `staging` | Critical | PASS 2026-11-02 (VM, run 2026-11-02-06) | `TC-3.4-01-start-records-the-readiness-grade.md` |
| TC-3.4-02 | The PO skill plans setup Stories first | High | PASS 2026-11-02 (VM, run 2026-11-02-06) | `TC-3.4-02-po-skill-plans-setup-stories-first.md` |
| TC-3.4-03 | A setup PR targets `main` and needs its Story id | Critical | PASS 2026-11-02 (VM, run 2026-11-02-06) | `TC-3.4-03-a-setup-pr-targets-main.md` |
| TC-3.5-01 | `pr open` writes the read-back into a Plan PR that carries Ticket Tree files only | Critical | PASS 2026-11-02 (VM, run `tests/uat/run/2026-11-02-09/`) | `TC-3.5-01-the-read-back-opens-the-plan-pr.md` |
| TC-3.5-02 | A User comment on a waiting Plan PR becomes one `user-reply` item for the PO | Critical | PASS 2026-11-02 (VM, run `2026-11-02-09/`); the PO wake itself was not asserted, see its summary 5.2 | `TC-3.5-02-a-comment-on-the-plan-pr-reaches-the-po.md` |
| TC-3.5-03 | The Decision Record lets the runner stamp `approved_by` and squash-merge the plan | Critical | PASS 2026-11-02 (VM, run `2026-11-02-09/`) | `TC-3.5-03-the-user-approval-merges-the-plan.md` |
| TC-3.5-04 | A Plan merge refuses `CF401`, `CF412` or `CF402` and merges nothing | Critical | PASS 2026-11-02 (VM, run `2026-11-02-09/`); the rebase sub-case is NOT RUN | `TC-3.5-04-a-plan-merge-refuses-without-a-record-or-with-code.md` |
| TC-3.6-01 | The plan reaches the Progress Board on the loop tick after a Plan PR merge, and a second sync adds nothing | Critical | PASS 2026-11-02 (VM, run `tests/uat/run/2026-11-02-11/`) | `TC-3.6-01-the-plan-reaches-the-board.md` |
| TC-3.6-02 | A board the App is refused falls back to the board PAT, else the loop tick records `board:sync` | Critical | PASS 2026-11-02 (VM, run `tests/uat/run/2026-11-02-11/`) | `TC-3.6-02-board-falls-back-to-the-pat.md` |
| TC-3.7-01 | A Blueprint Change PR from the PO touches only the Blueprint | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-06/`) | `TC-3.7-01-a-blueprint-pr-from-the-po-touches-only-the-blueprint.md` |
| TC-3.7-02 | A new `main` head syncs once and wakes the PO with one `notice` | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-06/`) | `TC-3.7-02-a-new-main-head-syncs-once-and-wakes-the-po.md` |
| TC-3.7-03 | A holdout draft is write-only: the write is allowed, the read deny is Story 4.6 | High | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-06/`) part 1; part 2 BLOCKED (Story 4.6) | `TC-3.7-03-a-holdout-draft-is-write-only.md` |
| TC-3.7-04 | The Architect answers a routed design question from the Blueprint | Critical | BLOCKED (the User runs it) | `TC-3.7-04-the-architect-answers-a-routed-design-question.md` |
| TC-3.8-01 | The Protected Files hook picks the AD-23 row by branch | Critical | PASS 2026-11-02 (VM, run 2026-11-02-08) | `TC-3.8-01-hook-picks-the-row-by-branch.md` |
| TC-3.8-02 | A `SendMessage` addressed to a socket path is recorded | Critical | PASS 2026-11-02 (VM, run 2026-11-02-08) | `TC-3.8-02-socket-addressed-message-recorded.md` |
| TC-3.8-03 | `celestia status` shows the pause reason | High | PASS 2026-11-02 (VM, run 2026-11-02-08) | `TC-3.8-03-status-shows-the-pause-reason.md` |
| TC-3.8-04 | An unserved `agent.*` command answers `CF611`, never `CF999` | High | PASS 2026-11-02 (VM, run 2026-11-02-08) | `TC-3.8-04-unserved-command-answers-cf611.md` |
| TC-3.8-05 | `records show --path` stops at the records bound and names the cut | High | PASS 2026-11-02 (VM, run 2026-11-02-08) | `TC-3.8-05-records-show-stops-at-the-bound.md` |
| TC-4.1-01 | A Lab opens with its generated names, folder, Channel and Validator tab | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`) | `TC-4.1-01-a-lab-opens-with-its-names-folder-channel-and-tab.md` |
| TC-4.1-02 | `lab-create` at `max_labs` answers CF406 and writes no Lab | High | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`) | `TC-4.1-02-lab-create-at-max-labs-is-cf406.md` |
| TC-4.1-03 | `lab-create` with an already used name answers CF407 and writes no Lab | High | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`) | `TC-4.1-03-a-used-name-is-cf407.md` |
| TC-4.1-04 | `lab-destroy` while a Story holds the Lab answers CF405 and keeps the Validator | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`) | `TC-4.1-04-destroy-is-cf405-while-a-story-holds-the-lab.md` |
| TC-4.1-05 | `lab-destroy` stops the Validator as `lab-destroyed` and keeps the Lab folder | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`) | `TC-4.1-05-destroy-stops-the-validator-and-keeps-the-folder.md` |
| TC-4.1-06 | The Lab `general` Channel holds the three members, and the Validator folder is a worktree | High | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-08`) | `TC-4.1-06-the-lab-channel-and-validator-worktree.md` |
| TC-4.2-01 | A claim answers `claimed` and writes one `run.state-changed` with the Lab and the staging SHA | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`) | `TC-4.2-01-a-claim-writes-one-claimed-record.md` |
| TC-4.2-02 | A Story the plan lacks answers CF411 and writes nothing | High | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`) | `TC-4.2-02-a-story-outside-the-plan-is-cf411.md` |
| TC-4.2-03 | Each readiness check answers CF413 and names the check | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`) | `TC-4.2-03-each-readiness-check-is-cf413.md` |
| TC-4.2-04 | A paused Factory answers CF410, and resume lets the claim through | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`) | `TC-4.2-04-pause-refuses-a-claim-and-resume-allows-it.md` |
| TC-4.2-05 | A day at 90 % answers CF408, and a plan window at 90 % answers CF409 | High | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`) | `TC-4.2-05-budget-and-plan-window-at-90-percent.md` |
| TC-4.2-06 | A Dev Agent is CF303, `merged` → `claimed` is CF302, and the board column moves | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-10`) | `TC-4.2-06-cf303-cf302-and-the-board-column.md` |
| TC-4.3-01 | A claim creates `lab-<n>/story-<id>/` on `story/<id>-<slug>` and starts `lab-<n>-dev` in it | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`, 8/8) | `TC-4.3-01-a-claim-creates-the-worktree-and-the-dev-window.md` |
| TC-4.3-02 | The first prompt names the Story section; a later one names the spec path | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`, 13/13) | `TC-4.3-02-the-first-prompt-names-the-plan-then-the-spec.md` |
| TC-4.3-03 | The Dev Agent reads the Handover Note first, then the run reads `building` | Critical | BLOCKED — needs a real Claude Code turn; the skill order is unit-proved by `test_dev_skill_boot.py::test_should_move_the_run_after_the_handover_note_when_the_dev_boots` | `TC-4.3-03-the-dev-reads-the-handover-note-then-moves-to-building.md` |
| TC-4.3-04 | A killed Dev Agent is dispatched again within one loop, with a new session id | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`, 10/10) | `TC-4.3-04-a-killed-dev-agent-is-dispatched-again.md` |
| TC-4.3-05 | A leftover worktree moves to `work/.trash/` and the lane starts clean | High | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`, 10/10) | `TC-4.3-05-a-leftover-worktree-moves-to-the-trash.md` |
| TC-4.3-06 | A `done` spec is not dispatched and opens no window | High | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-12/`, 7/7) | `TC-4.3-06-a-done-spec-is-not-dispatched.md` |
| TC-4.4-01 | A real build ends at `in-review` in a second commit with both trailers and one `FACTORY_RESULT` line | Critical | BLOCKED — needs one real `bmad-build-auto` run at the User's provider cost | `TC-4.4-01-a-build-ends-at-in-review-in-a-second-commit.md` |
| TC-4.4-02 | With no `epic-4-context.md` the run halts `blocked` with `epic context missing`, compiles nothing and makes no hand-off commit | Critical | BLOCKED — same real run | `TC-4.4-02-a-missing-epic-context-blocks-the-build.md` |
| TC-4.4-03 | A fresh worktree whose planning files are newer than the context still trusts it and reaches review | Critical | BLOCKED — same real run | `TC-4.4-03-a-stale-looking-context-is-trusted.md` |
| TC-4.4-04 | The installed `bmad-build-auto` renders only `Edge Case Hunter` and `Verification Gap Reviewer` | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-14/`, 13/13) | `TC-4.4-04-only-two-review-lenses-render.md` |
| TC-4.4-05 | The spec holds the understanding and the plan under `## Implementation Notes` before the first code commit, and that commit has both trailers | Critical | BLOCKED — same real run | `TC-4.4-05-the-story-holds-the-plan-before-code.md` |
| TC-4.4-06 | A Lab `Write` on `epic-4-context.md` is `CF202` with one `guard.alert`, its own spec allowed | Critical | PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-13/`, 9/9) | `TC-4.4-06-a-lab-write-to-epic-context-is-cf202.md` |
| TC-4.5-01 | A real `Stop` writes one `in-review` result, one DM item, and `session.ended` `story-end` | Critical | PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`, 12/12) | `TC-4.5-01-a-stop-writes-one-in-review-result.md` |
| TC-4.5-02 | A spec that stayed `in-progress` is `blocked`, and the reason says so | High | PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`, 11/11) | `TC-4.5-02-a-missing-flip-is-blocked.md` |
| TC-4.5-03 | A branch that changes `sprint-status.yaml` is `blocked`, naming that path | High | PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`, 11/11) | `TC-4.5-03-a-ticket-tree-file-is-blocked.md` |
| TC-4.5-04 | A branch that adds a second spec is `blocked`, naming both files | High | PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`, 11/11) | `TC-4.5-04-a-second-spec-is-blocked.md` |
| TC-4.5-05 | A `building` Story that already has a result is left to the DM by the loop | Critical | PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`, 9/9) | `TC-4.5-05-the-loop-leaves-a-result-to-the-dm.md` |
| TC-4.5-06 | A `claimed` Story with no result and no Dev Agent session is dispatched again | Critical | PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`, 9/9) | `TC-4.5-06-a-claimed-story-with-no-dev-session-is-dispatched-again.md` |
| TC-4.5-07 | Run evidence leaves the worktree for `runs/4-5/`, and the record names it | Critical | PASS 2026-11-04-04 (VM, run `tests/uat/run/2026-11-04-04/`, 9/9) | `TC-4.5-07-run-evidence-leaves-the-worktree.md` |
| TC-4.5-08 | `celestia pr open` sends one `gh pr create` titled `4-5: …` and linking `Closes #40` | Critical | PASS 2026-12-31 (VM, run `tests/uat/run/2026-12-31-03/`) | `TC-4.5-08-the-story-pr-names-the-story-and-links-its-issue.md` |
| TC-4.6-01 | A Dev `Read` of a holdout path is `CF203` with one `guard.alert`, a flagged session and a DM bell | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-05/`) | `TC-4.6-01-a-dev-read-of-a-holdout-is-cf203.md` |
| TC-4.6-02 | A Dev `Bash` that names a holdout is `CF203` with target `cat`; a `description` alone is allowed | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-05/`) | `TC-4.6-02-a-dev-bash-that-names-a-holdout-is-cf203.md` |
| TC-4.6-03 | The Validator's own holdout calls are allowed, and only its settings carry no deny rule | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-05/`) | `TC-4.6-03-the-validator-reads-holdouts-and-its-settings-allow-it.md` |
| TC-4.7-01 | A Validator records one Holdout result in `runs/4-7/holdouts.jsonl`, and the same request id adds nothing | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`, 8/8) | `TC-4.7-01-a-validator-records-one-holdout-result.md` |
| TC-4.7-02 | A `staging` result goes to `grades/staging-holdouts.jsonl`; `CF101` twice and `CF201` refuse the other shapes | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`, 9/9) | `TC-4.7-02-a-staging-result-and-three-refusals.md` |
| TC-4.7-03 | A Dev Agent's `building → validating` move is `CF303`; the Validator's `run set` then writes one `building → validating` record with the SHA | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-08/`, 7/7) | `TC-4.7-03-the-validator-moves-the-run-to-validating.md` |
| TC-4.7-04 | The app starts from a clean checkout of the SHA, with its three Lab values and the `app.env` secret | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`, 6/6) | `TC-4.7-04-the-app-starts-from-a-clean-checkout.md` |
| TC-4.7-05 | The Lab's port range is freed and another Lab's listener survives | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`, 5/5) | `TC-4.7-05-only-the-lab-port-range-is-freed.md` |
| TC-4.7-06 | A start that fails twice gets one retry, then one Help Request at step `lab` naming the log | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`, 6/6) | `TC-4.7-06-a-start-that-fails-twice-opens-a-help-request.md` |
| TC-4.7-07 | A run that recorded `fail` still removes `.runs/<sha12>/`, the app process and its containers, and keeps the log | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`, 10/11; the compose check is BLOCKED on a guest without Docker) | `TC-4.7-07-a-failed-run-still-cleans-up.md` |
| TC-4.7-08 | The start's app-env step refuses `CF604` on a missing app key and writes `app.env` mode `0600` | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`, 9/9) | `TC-4.7-08-a-missing-app-secret-refuses-the-start.md` |
| TC-4.7-09 | With two Labs, the Delivery Manager relays an `in-review` result to the Validator of the Lab that holds the Story, and sends none for `blocked` | Critical | BLOCKED 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`) — needs a real Delivery Manager turn; the skill text is unit-proved by `test_delivery_manager_skill_validation.py` | `TC-4.7-09-the-dm-relays-an-in-review-result.md` |
| TC-4.8-01 | A `blocked` result ends the Dev session with `story-end`, and the DM's claim records `lab_loop` 1 and starts a fresh session in the same worktree | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-09/`, 10/10) | `TC-4.8-01-a-blocked-result-ends-the-dev-session.md` |
| TC-4.8-02 | At `lab_loop` 3 the claim records 4, at 4 it is `CF413` naming the rescue with nothing appended, and a `parked` Story at 4 resumes and keeps 4 | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-09/`, 5/5) | `TC-4.8-02-the-cap-allows-four-loops-and-refuses-five.md` |
| TC-4.8-03 | `validating → claimed` spends a Lab loop, `reviewing → claimed` spends a Review Cycle, and `claimed → building` keeps both | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-10/`, 6/6) | `TC-4.8-03-a-loop-spends-one-counter-only.md` |
| TC-4.9-01 | A `building → parked` move writes one record with `lab_loop` unchanged, marks the worktree `parked: true`, and ends the Dev session `story-end` | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-11/`, 7/7) | `TC-4.9-01-a-park-keeps-the-worktree-and-ends-the-dev-session.md` |
| TC-4.9-02 | With 2 parked Stories the third claim is `CF413` naming the Lab, the count and the resume; a parked Story resumes and keeps its `lab_loop` | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-11/`; one Given check corrected after the run — it read `lab_id` off the `parked` row, which carries none — product checks passed there) | `TC-4.9-02-two-parked-stories-refuse-the-third-claim.md` |
| TC-4.9-03 | After a park the Lab claims the next Story in its own worktree, and the parked worktree stays on disk with its branch | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-11/`, 7/7) | `TC-4.9-03-the-lab-claims-the-next-story-after-a-park.md` |
| TC-4.9-04 | A parked Story resumes with `to: claimed` in the same Lab, a new Dev session on the same worktree whose prompt names the spec path, and the entry loses `parked` | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-11/`, 7/7) | `TC-4.9-04-the-resume-reuses-the-worktree-by-spec-path.md` |
| TC-4.9-05 | `lab-destroy` for a Lab holding a parked Story is `CF405`, and no `lab.destroyed` line is written | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-11/`; one Given check corrected after the run — it read `lab_id` off the `parked` row, which carries none — product checks passed there) | `TC-4.9-05-a-parked-story-keeps-its-lab-open.md` |
| TC-4.10-01 | `worktrees.json` follows the worktree: one uncommitted file and one loop make `head` the real `HEAD` and `dirty` true, and a quiet pass writes nothing | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-13/`, 6/6) | `TC-4.10-01-worktrees-json-follows-the-worktree.md` |
| TC-4.10-02 | A shared Agent's `worktree list` answers the Lab entries with `parked`, and a Lab Agent is refused `CF201` | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-13/`, 7/7) | `TC-4.10-02-shared-lists-and-lab-is-refused.md` |
| TC-4.10-03 | A shared Agent's rendered settings allow `Read(//…/work/lab-*/**)`, and the live launch argv holds no `--add-dir` | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-13/`, 6/6) | `TC-4.10-03-settings-allow-the-lab-read.md` |
| TC-4.10-04 | The Dev and Validator skills name their own Lab only, and the five shared skills keep the read rule | High | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-13/`, 5/5) | `TC-4.10-04-a-lab-reads-its-own-lab.md` |
| TC-4.11-01 | A Story claimed 35 minutes ago with no Dev session becomes one `stale-claim` in a new digest, with one `health` item and one wake | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-14/`), 8/8 checks | `TC-4.11-01-the-digest-names-a-stale-claim.md` |
| TC-4.11-02 | A clean digest writes `ok: true`, no `health` item and no wake | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-14/`), 7/7 checks | `TC-4.11-02-a-clean-digest-wakes-nobody.md` |
| TC-4.11-03 | An open `sync:main-staging` problem becomes one `health-problem`, one item and one wake, and stays open | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-14/`), 7/7 checks | `TC-4.11-03-a-health-problem-reaches-the-digest.md` |
| TC-4.11-04 | A 30-minute sleep leaves the digest not due until 15 awake minutes pass | High | BLOCKED — the guest cannot sleep (`pmset sleepnow` refused, `tart suspend` cold-boots); unit proof only | `TC-4.11-04-sleep-does-not-age-the-digest.md` |
| TC-5.1-01 | A five-check contract that passes writes eight bodies on the head SHA and a `success` gate | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-15/`), 6/6 checks | `TC-5.1-01-a-passing-contract-posts-the-gate.md` |
| TC-5.1-02 | A `min` threshold lowered from 80 to 60 posts `quality-weakened` `neutral` with one `loosened-quality` line, and the gate stays `success` | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-15/`), 5/5 checks | `TC-5.1-02-a-loosened-threshold-is-a-risk-flag.md` |
| TC-5.1-03 | `command = ""` fails `factory-quality/types` "not set" and fails the gate | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-15/`), 5/5 checks | `TC-5.1-03-a-not-set-check-fails-the-gate.md` |
| TC-5.1-04 | A test file the head commit deletes posts `quality-weakened` `neutral` with one `weakened-test` line, and the gate stays `success` | Critical | PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-15/`), 5/5 checks | `TC-5.1-04-a-removed-test-is-a-risk-flag.md` |
| TC-5.1-05 | A real PR run posts eight check runs on the PR head SHA | High | BLOCKED — GitHub Actions cannot be enabled on the scratch repo inside the guest; static proof in `tests/workflows/test_factory_quality_workflow.py` | `TC-5.1-05-the-workflow-posts-on-the-pr-head.md` |
| TC-5.2-01 | A PR at a SHA with two green checks and one passing Scenario moves `validating → reviewing` and its answer carries the packet | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.2-01-a-ready-pr-moves-to-reviewing-with-its-packet.md` |
| TC-5.2-02 | A `factory-quality` `failure` at the SHA answers `refused CF304` naming that check and writes no record | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.2-02-a-red-check-refuses-the-review.md` |
| TC-5.2-03 | Green CI with one `holdout.result` `fail` answers `refused CF304` naming `HS-07` and writes no record | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.2-03-a-failed-holdout-refuses-the-review.md` |
| TC-5.2-04 | A Review Lead Profile on the Dev Agent's model leaves one `CF608` health problem naming `profiles/review-lead.toml: model`, and no session starts | High | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-02/`), 7/7 checks | `TC-5.2-04-a-shared-model-stops-the-config.md` |
| TC-5.2-05 | The skill starts one fresh reviewer subagent per PR SHA with only the packet | High | BLOCKED — a subagent's prompt is visible only inside a real Claude Code session; static proof in `test_review_lead_skill_review.py` | `TC-5.2-05-the-skill-starts-one-fresh-reviewer.md` |
| TC-5.3-01 | A `send-back` with two lined findings posts one `COMMENT` review with two inline comments and writes the verdict file | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.3-01-a-send-back-posts-one-review-with-two-inline-comments.md` |
| TC-5.3-02 | A blank `cites` answers `invalid CF101` naming finding 1, and posts nothing | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.3-02-a-finding-with-no-citation-is-refused.md` |
| TC-5.3-03 | A finding with no line becomes one PR comment while the review carries the lined finding | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.3-03-a-finding-with-no-line-becomes-a-pr-comment.md` |
| TC-5.3-04 | An `HTTP 422` to the review is retried once without inline comments, then one PR comment per lined finding | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.3-04-a-refused-inline-comment-moves-to-a-pr-comment.md` |
| TC-5.3-05 | The same `request_id` posts one review in total and both calls answer `ok` with the same `review_url` | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.3-05-the-same-request-id-posts-one-review.md` |
| TC-5.4-01 | A `send-back` writes one `verdict` item whose `ref` is the verdict path, and the DM's claim records `review_cycle` +1 with no Lab loop | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.4-01-a-send-back-wakes-the-dm-and-spends-one-review-cycle.md` |
| TC-5.4-02 | The DM's Story Handover Note names every standing finding, and the Lab reads it at `--agent-id delivery-manager --n 5` | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-06/`), 7/7 checks | `TC-5.4-02-the-fix-list-reaches-the-lab.md` |
| TC-5.4-03 | `celestia comment --in-reply-to 1001` logs one `POST pulls/42/comments/1001/replies` and answers the new comment id | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-06/`), 8/8 checks | `TC-5.4-03-a-reply-lands-in-the-findings-own-thread.md` |
| TC-5.4-04 | A finding with no `comment_id` is answered as one PR-level comment naming its number and `path:line` | Critical | NOT RUN — material corrected after run 2026-11-05-09; rerun pending | `TC-5.4-04-a-finding-with-no-thread-is-answered-at-pr-level.md` |
| TC-5.5-01 | The claim at `review_cycle` 4 writes 5, and the next claim answers `refused CF413` naming `review_cycle`, the 5 cycles and the rescue, writing no record | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-08/`), 19/19 checks | `TC-5.5-01-the-fifth-review-cycle-is-allowed-and-the-sixth-is-refused.md` |
| TC-5.5-02 | The rescue is one comment on the PR, the PR is assigned to the User, no issue opens, and one `escalation.opened` holds `story_id` 5-5, `pr` 55, `issue` 55 and `default_safe: false` | Critical | PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-01/`) | `TC-5.5-02-the-rescue-escalation-reaches-the-user.md` |
| TC-5.5-03 | The park writes `reviewing → parked` with counters unchanged and `parked: true`, the User's comment becomes one `user-reply` item, and the resume keeps `review_cycle` 5 | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-08/`), 15/15 checks | `TC-5.5-03-the-parked-story-waits-and-resumes-after-the-answer.md` |
| TC-5.6-01 | A clean PR at one SHA writes one `grade.pr` `gold` with both arrays empty, one `reviewing → grading` record and one `request-outcome` item | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 8/8 checks | `TC-5.6-01-a-clean-pr-grades-gold.md` |
| TC-5.6-02 | A changed path in `always_review` grades `silver` and the flag names `src/auth/login.py` | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 4/4 checks | `TC-5.6-02-a-path-in-always-review-grades-silver.md` |
| TC-5.6-03 | A failing `factory-quality/tests` grades `bronze` naming it, and the next claim writes `grading → claimed` with `review_cycle` 2 | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 5/5 checks | `TC-5.6-03-a-failing-check-grades-bronze.md` |
| TC-5.6-04 | A second grade at one SHA answers the first grade after `staging` moved, with one grade and one `grading` record on file | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 6/6 checks | `TC-5.6-04-a-second-grade-at-one-sha-answers-the-first.md` |
| TC-5.6-05 | An added dependency grades `silver` with `unplanned-dependency` at `package.json`, and a compatible bump grades `gold` with no flag | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-10/`), 6/6 checks | `TC-5.6-05-a-new-dependency-grades-silver.md` |
| TC-5.7-01 | A Gold PR at X merges: one status-only commit, `factory/graded` on the new head, the subject, `grading → merging → merged`, the clean worktree gone | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-12/`), 9/9 checks | `TC-5.7-01-a-gold-pr-merges-at-the-graded-sha.md` |
| TC-5.7-02 | `staging` moved only by another Story's `done` line and a wiki path: the merge lands and no `CF402` answers | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-13/`), 5/5 checks | `TC-5.7-02-a-harmless-staging-move-still-merges.md` |
| TC-5.7-03 | A product file on `staging` answers `CF402`, nothing merges, the run ends at `merging`, and the claim spends no Review Cycle | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-12/`), 6/6 checks | `TC-5.7-03-a-product-staging-move-refuses-cf402.md` |
| TC-5.7-04 | A `request.submitted` merge with no outcome is replayed by one loop, merges once and writes no second commit | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-12/`), 5/5 checks | `TC-5.7-04-a-cut-merge-request-is-replayed.md` |
| TC-5.7-05 | A clean Story worktree is removed after the merge; a dirty one stays and reads `dirty: true` | High | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-12/`), 10/10 checks | `TC-5.7-05-a-worktree-is-removed-only-when-clean.md` |
| TC-5.8-01 | A Silver grade asks in one PR comment with each flag, its path and its quoted code, names no grade, assigns the PR, sets the label `silver` and opens no issue; a second grade at the SHA posts none | Critical | PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-01/`) | `TC-5.8-01-a-silver-grade-asks-with-the-code-quoted.md` |
| TC-5.8-02 | The DM parks the Silver Story (`grading → parked`, no Review Cycle, `parked: true`) and the Lab claims the next Story | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-15/`), 9/9 checks | `TC-5.8-02-the-dm-parks-the-silver-story-and-the-lab-moves-on.md` |
| TC-5.8-03 | One User review on a parked Silver PR becomes one `user-review` item for the DM, and a second loop writes none | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-16/`), 9/9 checks | `TC-5.8-03-a-user-review-becomes-one-item.md` |
| TC-5.8-04 | A `silver-pr` Decision Record at the graded SHA merges from `parked` through Story 5.7's path; without it `CF401` lands nothing | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-15/`), 11/11 checks | `TC-5.8-04-the-approval-merges-and-without-it-nothing-merges.md` |
| TC-5.8-05 | A change request writes one fix list, claims from `parked` with no Review Cycle spent, and answers the point in one PR-level comment | High | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-14/`), 9/9 checks | `TC-5.8-05-a-change-request-returns-to-the-lab.md` |
| TC-5.9-01 | A new `staging` tip with a running check and no Holdout result writes nothing; when both inputs are complete at that SHA it writes one `grade.readiness` `gold` with `previous` and `merge_pr` | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-18/`), 11/11 checks | `TC-5.9-01-a-settled-grade-writes-gold.md` |
| TC-5.9-02 | A green check with one failed Holdout result writes `silver` with `previous: gold` and puts exactly one `notice` in the DM's `inbox.jsonl` | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-19/`), 11/11 checks | `TC-5.9-02-a-failed-holdout-drops-to-silver.md` |
| TC-5.9-03 | A fix merge that brings the grade back writes `gold` with `previous: silver` and `fix_story_id`, and both the drop and the rise read back | Critical | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-21/`), 12/12 checks | `TC-5.9-03-the-fix-merge-names-the-fix-story.md` |
| TC-5.9-04 | A second loop at the same tip appends no second record and reads the tip's PR once in total | High | PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-19/`), 7/7 checks | `TC-5.9-04-a-second-loop-writes-nothing.md` |
| TC-5.10-01 | A Plan PR that revises one Story inside an approved unit merges on the Review Lead's `approve` verdict, with no Decision Record and no approval commit | Critical | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-01/`), 9/9 checks | `TC-5.10-01-a-change-inside-an-approved-unit-merges.md` |
| TC-5.10-02 | A Plan PR that adds a work unit answers `CF401` with no Decision Record; one naming the unit at the head SHA merges with the gate's `approved_by:` commit | Critical | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-02/`), 10/10 checks | `TC-5.10-02-a-new-unit-still-needs-the-users-record.md` |
| TC-5.10-03 | A Plan PR that changes a `building` Story's spec answers `CF401` naming Bronze, the Story and the spec path, and writes no `grade.pr` | Critical | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-02/`), 8/8 checks | `TC-5.10-03-a-running-storys-spec-is-bronze.md` |
| TC-5.10-04 | Once that Story is `parked`, the same Plan PR at the same SHA merges on the verdict | Critical | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-01/`), 6/6 checks | `TC-5.10-04-the-parked-story-lets-the-plan-merge.md` |
| TC-6.1-01 | A done work unit writes one `notice` in the DM's inbox and one wake, and the DM's issue carries `factory:release` and the User as assignee | Critical | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-03/`), 15/15 checks | `TC-6.1-01-one-ready-unit-becomes-one-report.md` |
| TC-6.1-02 | The report opens with a plain sentence, holds the three sections, and carries no run state, Lab name or record id; the DM skill says so and calls it SM-9 work | Critical | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-04/`), 15/15 checks | `TC-6.1-02-the-report-is-plain-and-complete.md` |
| TC-6.1-03 | A second loop at the same plan writes no second notice, and no second issue opens | High | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-03/`), 5/5 checks | `TC-6.1-03-a-second-loop-writes-no-second-item.md` |
| TC-6.2-01 | A new issue the User filed becomes one `user-issue` item in the DM's inbox, the cursor moves past it, a Factory-marked issue writes nothing, and a second loop writes no second item | Critical | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-05/`), item + cursor + author filter | `TC-6.2-01-a-user-issue-becomes-one-item.md` |
| TC-6.2-02 | The PO's Plan PR carries one `kind: fix` Story first in the current work unit, titled `fix: <issue title> (#<n>)`, with the issue named in the body and no closing keyword (the DM's ask leg is BLOCKED: it needs a live session) | Critical | PASS (PO leg) / BLOCKED (DM ask) 2026-11-06 (VM, run `tests/uat/run/2026-11-06-06/`), plan + Plan PR | `TC-6.2-02-the-po-adds-a-fix-story-by-plan-pr.md` |
| TC-6.2-03 | The merge report is one comment on the User's issue that says what changed and how to check it; the same request id writes no second comment, and no command can close the issue (the merge trigger leg is BLOCKED: it needs a live session) | Critical | PASS (acts) / BLOCKED (merge trigger) 2026-11-06 (VM, run `tests/uat/run/2026-11-06-06/`), one comment, no close | `TC-6.2-03-the-merged-fix-reports-on-the-issue.md` |
| TC-6.5-01 | The last Story of a unit claimed writes one `notice` in the PO's inbox keyed `runner:next-unit:<unit>`, names the unit and the due plan, and rings the PO's bell once | Critical | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-07/`), claim → one PO notice + wake | `TC-6.5-01-the-last-story-rings-the-po.md` |
| TC-6.5-02 | A Story with another Story of its unit ahead of it writes no PO item and rings no bell, while the same plan's last Story does write one | Critical | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-07/`), mid-unit silent, then the next claim rings | `TC-6.5-02-a-mid-unit-claim-writes-nothing.md` |
| TC-6.5-03 | Claiming the last Story again after a park writes no second item and no second bell, because the item is keyed by the unit | High | PASS 2026-11-06 (VM, run `tests/uat/run/2026-11-06-07/`), repeat claim writes nothing | `TC-6.5-03-a-repeat-claim-writes-nothing.md` |
| TC-6.6-01 | A `main` → `staging` sync names the drifted Story in `blueprint:drift`, writes one DM `notice` keyed `runner:blueprint-drift:<story>:<12 hex of the drifted sections>`, rings the bell once, names the Story in the PO notice, and a reordered ref list plus a later `main` move write no second item | Critical | PASS 2026-11-07 (VM, run `tests/uat/run/2026-11-07-02/`), one drift item, reorder silent, new hash writes a second | `TC-6.6-01-a-sync-names-the-drifted-story-and-asks-for-a-recheck.md` |
| TC-6.6-02 | A PR on a Story whose recorded section hash moved grades `bronze` with only `stale-blueprint` and no flag, and a Story whose hash still matches grades `gold` | Critical | PASS 2026-11-07 (VM, run `tests/uat/run/2026-11-07-02/`), Bronze at the stale hash, Gold at the matching one | `TC-6.6-02-a-drifted-pr-grades-bronze-a-matching-sha-gold.md` |
| TC-6.6-03 | A merged Plan PR that changes one `depends_on` opens one `plan:depends-on:<story>:<digest>` problem; the next digest reports `dependency-changed` (subject = the Story), writes the DM's `health` item, and consumes the key | Critical | PASS 2026-11-07 (VM, run `tests/uat/run/2026-11-07-01/`), key, digest, item and removal | `TC-6.6-03-a-dependency-change-reaches-the-digest.md` |
| TC-6.6-04 | A plan present but unreadable opens `blueprint:drift:unreadable` without claiming "no drift"; the next sync that reads the plan closes it, and a matching hash leaves `blueprint:drift` absent | High | PASS 2026-11-07 (VM, run `tests/uat/run/2026-11-07-01/`), opens with the fault and closes | `TC-6.6-04-an-unreadable-blueprint-opens-and-closes-its-key.md` |
| TC-6.3-01 | Parking the last Story of a project unit writes one DM `notice` keyed `runner:retro:<unit>:<story>:parked` whose summary names `-H <N>` and the previous retrospective, `ref` is the newest `epic-<N>-retro-*.md` that `origin/staging` holds for the previous unit, and the bell rings once; a mid-unit Story writes nothing | Critical | PASS 2026-11-07-03 (VM, run `tests/uat/run/2026-11-07-03/`) | `TC-6.3-01-the-last-story-park-rings-the-dm-for-a-retro.md` |
| TC-6.3-02 | Merging the last Story writes one DM `notice` keyed `runner:retro:<unit>:<story>:merged`; on the plan's first unit the summary says there is no previous retrospective and `ref` is the unit path; a replayed merge writes no second item | Critical | PASS 2026-11-07 (VM, run `tests/uat/run/2026-11-07-04/`), 9/9 checks | `TC-6.3-02-the-last-story-merge-rings-the-dm-once.md` |
| TC-6.3-03 | A `retro/*` PR merges on the Review Lead's `approve` verdict at the head SHA with no Decision Record and no approval commit, and a Retro PR that also changes product code answers `CF412` naming the path | Critical | PASS 2026-11-07 (VM, run `tests/uat/run/2026-11-07-04/`), 10/10 checks | `TC-6.3-03-a-retro-pr-merges-on-the-verdict.md` |
| TC-6.3-04 | An install lands `_bmad/custom/bmad-retrospective.toml` byte for byte, the resolved `workflow` block holds the Story-id fact, and a Retro PR behind a moved `staging` answers `CF402` naming the re-run | Critical | PASS 2026-11-07 (VM, run `tests/uat/run/2026-11-07-04/`), 11/11 checks | `TC-6.3-04-the-override-ships-and-a-conflict-asks-for-a-rerun.md` |
| TC-6.3-05 | A quick unit's notice names `bmad-retrospective -H <spec folder>`, its key carries the Story and `parked` beside the unit, and a previous unit that `origin/staging` holds no retrospective for leaves that unit's path in `ref` with a summary that says so | Critical | PASS 2026-11-07-03 (VM, run `tests/uat/run/2026-11-07-03/`) | `TC-6.3-05-a-quick-unit-rings-on-its-spec-folder.md` |
| TC-6.4-01 | A merged Retro PR writes one `restart` record with the Delivery Manager's and the Review Lead's steps, each `end_reason: epic-restart` with a fresh relaunch, and each Role's inbox holds one `notice` keyed `runner:notice:epic-restart:<unit>:<last-story>:<role>`, whose Handover command names the unit and the request id the schema requires and comes before the save; the merge's own `request-outcome` item sits beside the Delivery Manager's notice, and each bell rings once for the notice | Critical | PASS 2026-11-07-05 (VM, run `tests/uat/run/2026-11-07-05/`, twice: `tc-6401`, `tc-6401b`) | `TC-6.4-01-the-retro-merge-starts-one-restart-for-both-roles.md` |
| TC-6.4-02 | With no final save, both steps pass the 180 s timeout, each Role writes one `session.ended` with `end_reason: epic-restart` and `final_save: false`, the registry loses both entries, and the runner logs both missed saves naming the reason | Critical | PASS 2026-11-07-05 (VM, run `tests/uat/run/2026-11-07-05/`) | `TC-6.4-02-with-no-save-both-sessions-end-and-the-miss-is-logged.md` |
| TC-6.4-03 | Each Role's save reaches the step at once, and both come back with a new session id, no `--resume` and a first prompt that names its Role skill | Critical | PASS 2026-11-07-06 (VM, run `tests/uat/run/2026-11-07-06/`): 10/10 lines; both saves answered `data.acknowledged`, both relaunches carried the Term Set names and the Role skill prompt, no `--resume` | `TC-6.4-03-both-sessions-come-back-fresh.md` |
| TC-6.4-04 | A Story of the unit still `building` makes the merged Retro PR land while the restart writes nothing, sends no notice, keeps the ask in `registry/epic-restart.json` and logs `epic-6: Story 6-2 has not ended; the Epic restart waits`; that ask refuses a claim of the next unit's first Story with `CF413` and reason `epic-restart`; once the Delivery Manager parks the Story through `celestia run set`, the `loop` entry lands the restart with keys on Story `6-2` and drops the ask | High | PASS 2026-11-07 (VM, run `tests/uat/run/2026-11-07-07/`), 13/13 checks | `TC-6.4-04-a-running-story-holds-the-restart-back.md` |
| TC-7.1-01 | A claim and a Dev Agent's `building` move each write one `cost.reading` in `runs/7-1/cost.jsonl`, keyed by the move's request id, naming `lab-1-dev`, `lab-1-validator` and `review-lead` with their cumulative costs, and the Dev Agent's entry keeps `cache_write_tokens` 1200 and `recache_tokens_if_cold` 900 while the other entries carry neither | Critical | PASS 2026-11-07-08 (VM, run `tests/uat/run/2026-11-07-08/`), 14/14 checks | `TC-7.1-01-a-move-writes-one-reading-for-the-stories-sessions.md` |
| TC-7.1-02 | A merged Story writes exactly one `cost.summary` keyed `runner:cost-summary:<story>`, with `dev=3.5` because a dropped reading restarts the baseline, `validator=1.5`, `review-lead=1.0`, overhead 0, total 6.0, both rounds 0, each Role's Profile, the change measured from the branch point, and the plan's kind; the replay writes no second summary | Critical | PASS 2026-11-07 (`2026-11-07-10`, 16/16)| `TC-7.1-02-the-merge-writes-one-summary-after-a-drop.md` |
| TC-7.2-01 | The Operations Director reads one open proposal and folds it with `celestia wiki write` and `closes`: the Factory page lands, `index.md` lists it, `log.md` gains one line, and one `wiki.proposal-closed {result: merged, page}` keyed `operations-director:wiki-close:<proposal id>` closes it; a retry of the same write adds no second close, no second log line and no archive copy | Critical | PASS 2026-11-07-11 (VM, run `tests/uat/run/2026-11-07-11/`), 20/20 | `TC-7.2-01-the-librarian-folds-a-proposal-into-the-factory-wiki.md` |
| TC-7.2-02 | Every Role but the Operations Director is refused `CF201` on a Factory Wiki write and on `celestia wiki decline`, and the refusal writes no page, log line or index; the Librarian's own write lands, and `celestia wiki decline --help` prints its contract | Critical | BLOCKED 2026-11-07-11, 24/25: the help names `proposal_id` twice; presence check fixed, rerun pending | `TC-7.2-02-only-the-operations-director-writes-the-factory-wiki.md` |
| TC-7.2-03 | A seeded proposal whose lesson stands on nothing is declined with a reason: one `wiki.proposal-closed {result: declined, reason}` keyed by the proposal, the proposer reads the reason with `celestia records tail`, the same decline retried answers the first record, a retry with another reason answers `CF104`, and a fold of the declined proposal is refused `CF101` with no page or log line while the log keeps one close | Critical | BLOCKED 2026-11-07-11, 20/23: the declined close used the call's request id; product revert to the derived key, rerun pending | `TC-7.2-03-the-librarian-declines-a-lesson-with-no-evidence.md` |
| TC-7.2-04 | The `loop` lint writes one Factory notice to the Operations Director for a stale index and one Lab notice to the Delivery Manager for a broken link, keys each `runner:wiki-lint:<day>:<folder>:<12 hex>` (the hex is `sha256("\x1f".join((page, kind, target)))[:12]` and the key fits 128 characters), records the day so a second loop writes nothing, and caps the next run at ten distinct notices for twelve findings | Critical | BLOCKED 2026-11-07-11, 15/18: block 4's index edit was rejected as stray (no journal line); journal plus restart fixed, rerun pending | `TC-7.2-04-the-daily-run-lints-the-factory-and-lab-wikis.md` |
| TC-7.3-01 | The first `loop` of a day with no `daily-review` item appends one item keyed `runner:daily-review:<day>` addressed to the Operations Director, its `ref` is the Factory Wiki folder `wiki` and its summary names the day and `reports/<date>.md`, the doorbell rings while it waits, and two more loops of the same day add no second item and ring no second bell | Critical | PASS 2026-11-07 (run 2026-11-07-13), 15/15 | `TC-7.3-01-the-first-loop-of-a-day-writes-one-daily-review-item.md` |
| TC-7.3-02 | The Operations Director writes the day's report as the Factory Wiki page `reports/<date>.md` through `celestia wiki write`: the command answers ok with `wiki/reports/<date>.md`, the page holds SM-1 to SM-10, what went well, what went wrong, cost per merged PR and by Role, and the eight waste kinds, `index.md` lists it and `log.md` gains one line; a section whose heading names a Lesson and carries no evidence is refused `CF101` with no page written, and the write adds no Escalation, no `message` item, no Channel post and no GitHub write | Critical | PASS 2026-11-07 (run 2026-11-07-13), 17/17 mechanical; the analysis prose is BLOCKED (no harness runs a live Operations Director turn) | `TC-7.3-02-the-day-s-report-page-lands-in-the-factory-wiki.md` |
| TC-7.4-01 | The Operations Director's `celestia session-log --agent-id lab-1-dev --story-id 7-4` answers one slice file under the runner home's `slices/7-4/`: the file holds the six turns inside the Story's run-state windows — the `attachment` entry and the turn after the merge are gone — plus the subagent file a kept tool call started and the compaction summary, and it is flagged `compacted: true`; a Dev Agent asking the same question is refused `CF201` with no slice path | Critical | NOT RUN | `TC-7.4-01-a-story-session-log-becomes-slice-files.md` |
| TC-7.4-02 | The Operations Director reads a slice through a Haiku helper subagent in chunks under 100K tokens, reads raw turns only where the digest points, picks the Story by one of the five daily criteria, and lands the finding in the report, a Lesson, a Wiki Proposal, an interview question or a Proposal PR | Critical | BLOCKED — no harness runs a live Operations Director turn; the skill tests cover the text it follows | `TC-7.4-02-the-operations-director-digests-a-slice.md` |

| TC-7.5-01 | `celestia start` opens the public Factory Channel `interviews` with the five shared Agents as members and `operations-director` as owner, and writes one `channel.created`; an interview question from the Operations Director's own pane lands in that Channel with `topic` `interview`, puts one `message` item in the PO's inbox whose `ref` is the message id and which copies no text, and rings one wake; a second question posted while the Factory is paused writes its item but rings nobody, and the resume makes the PO ack it | Critical | PASS 2026-11-09 (`tests/uat/run/2026-11-09-05/`, 27/27) | `TC-7.5-01-the-interviews-channel-and-a-question-that-wakes.md` |
| TC-7.5-02 | The installed Operations Director skill holds `## Interviews` with the post command, the Channel read and the report summary, and all six other installed skills tell their Role to answer at its next session start or idle moment; a live Agent's answer in `interviews` with `reply_to` naming the question, and the report's short summary of the questions and answers | Critical | PASS 2026-11-09 (Part A, `tests/uat/run/2026-11-09-01/`) / BLOCKED (Part B: no harness runs a live Agent answer or a live report) | `TC-7.5-02-the-interview-rule-and-a-live-answer.md` |
| TC-7.6-01 | `celestia pr open` on a `proposal/cheaper-review` head from the Operations Director's shell refuses a body with no `## Evidence` with `CF101`, exit `2`, and no `pr create` reaches GitHub; the same operator opens a complete Proposal whose summary comes first and whose body carries `## Evidence`, `## Metric` and `## Past cases`, and the `gh` call is `pr create --head proposal/cheaper-review --base main` with the marker in its body | Critical | NOT RUN | `TC-7.6-01-a-proposal-is-checked-then-lands-on-main.md` |
| TC-7.6-02 | The installed Operations Director skill holds `## Proposals` with one small commit per change, the `proposal/<date>`, `repair-` and `user-` branches and the `main` base, the plain summary, `## Evidence`, `## Metric`, `## Past cases` and `## Cost`, the cost per finished Story and the four quality metrics, the Blueprint Change PR routing, the locked deploy, the next daily reports, the rollback and the rule of no merge with `gh`; a live Proposal authored, merged, deployed and watched, with a rollback when a metric drops | Critical | NOT RUN (Part A) / BLOCKED (Part B: no harness runs a live Proposal or the next report) | `TC-7.6-02-the-proposal-rule-and-a-live-proposal.md` |
| TC-7.7-01 | A changed `.factory/wiki/` is published once by the `publishing` `loop`: the digest lands in `registry/wiki-publish.json`, one `pr create` names `--head wiki/<date> --base staging` with `wiki: publish <date>` and the `<!-- factory-agent=runner; key=wiki:<date>:<sha> -->` marker, one `factory/graded` check carries that key as its `external_id` at the PR head, one squash merge names that head and sets `staging` on the local `origin`, `docs/wiki/testing/publish.md` is on `staging`, no `labs/` path is, and a second loop with no Wiki change opens no second PR | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-09/`) | `TC-7.7-01-a-changed-factory-wiki-is-published-to-staging.md` |
| TC-7.7-02 | A second loop over an unchanged Factory Wiki changes no state and opens no PR; a Lab Agent's write of `labs/lab-1/wiki/testing/lab-note.md` lands on `factory/state` and changes no digest; and a publish commit carrying `src/stray.py` on `wiki/<date>` is refused by the runner with a message naming that path, with no `pr create` and no `docs/wiki/` path on the day branch | Critical | NOT RUN | `TC-7.7-02-unchanged-lab-and-out-of-prefix-publish-nothing.md` |
| TC-8.4-01 | `celestia stop` on five registered sessions prints the headline `Stopping. Each Agent saves its work first.` once — the standard summary, so a health clause may follow it — then one progress line at least every 5 s naming the count and the wait; after two Agents call `celestia final-save` the next line counts three or fewer, the stop record shows both saves, and the drop lands inside 180 s; it ends with `Stopped. No Agent runs.` and exit 0 | High | PASS 2026-11-11 (VM, run `tests/uat/run/2026-11-11-01/`) | `TC-8.4-01-a-stop-says-who-is-still-saving.md` |
| TC-8.4-02 | A stop that passes `STOP_WAIT` 205 s names the Agents still saving and `celestia status` / `celestia stop` as the retry, exits 1 with `CF601`, and boots no launchd job out; covered at unit level, because a hung runner tick is not a state a harness can create | Medium | BLOCKED: needs a hung runner tick; covered by `test_should_name_the_saving_agents_and_the_retry_command_and_keep_the_exit_code_when_the_wait_passes_the_limit` | `TC-8.4-02-the-limit-names-the-agents-and-the-retry.md` |
| TC-8.4-03 | A stop with no registered session prints `Stopped. No Agent runs.`, prints no headline and no `Waited` line, exits 0, and still boots the launchd job out | High | PASS 2026-11-11 (VM, run `tests/uat/run/2026-11-11-01/`) | `TC-8.4-03-an-empty-stop-prints-the-stopped-summary.md` |
| TC-8.1-01 | A `celestia start` on a court with no `.factory/contacts.json` writes it before the first `session.started`, with one `may_message` list for each of the five shared ids and four contacts each, `updated_by` `runner`, and no Agent's first turn reports the file missing | Critical | PASS 2026-11-30 (VM, run `tests/uat/run/2026-11-30-07/`; the original run folder was lost) | `TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md` |
| TC-8.1-02 | A `delivery-manager` list written with `celestia contacts set` in the Delivery Manager's own pane is kept through `celestia stop` and `celestia start`, the restart adds the four missing Roles once each, marks the file `runner`, and the stop writes nothing | Critical | PASS 2026-11-30 (VM, run `tests/uat/run/2026-11-30-07/`; the original run folder was lost) | `TC-8.1-02-the-delivery-manager-list-survives-a-restart.md` |
| TC-8.1-03 | The runner's `loop` commits `.factory/contacts.json` on `factory/state` under a `state: ` subject, and the committed file holds the five lists and says `runner` wrote it, equal to the working copy | High | PASS 2026-11-30 (VM, run `tests/uat/run/2026-11-30-08/`; the original run folder was lost) | `TC-8.1-03-the-seeded-contacts-are-committed-on-factory-state.md` |
| TC-8.2-01 | After `Plan the Blueprint.` in the PO's own pane, the pane holds one question naming a work unit and its Stories, no `plan/*` PR exists on GitHub and `.factory/decisions.jsonl` holds no `split` record; the question is absent from `celestia status`, which counts open Escalations only | Critical | PASS 2026-11-29 (VM, run `tests/uat/run/2026-11-29-06/`, judged from the PO transcript) | `TC-8.2-01-no-plan-pr-before-the-answer.md` |
| TC-8.2-02 | The User's plain-words answer typed in the same pane writes exactly one `decision.recorded` with `subject: split`, the User's own `user_words`, the `work_unit`, the Plan PR number and its `headRefOid`, and a `copy_url` that is a comment on that PR | Critical | PASS 2026-11-29 (VM, run `tests/uat/run/2026-11-29-06/`) | `TC-8.2-02-one-record-at-the-approved-head.md` |
| TC-8.2-03 | After one empty commit moves the Plan PR head past the recorded SHA, a merge asked at the new head answers `CF401`, the PR stays open, and the one `split` record still covers only the old head | Critical | NOT RUN 2026-11-29 - the 8.2 run's own merge raced the head move; the case now adds a unit, refusal unit-proved by `test_should_refuse_cf401_when_the_record_names_another_sha` | `TC-8.2-03-a-moved-head-is-refused.md` |
| TC-8.3-01 | With BMAD not installed in the product repo, the PO's question after `Plan the Blueprint.` names each work unit's `path`, says where `bmad-spec` comes from, and no Plan PR exists before the answer | Critical | PASS 2026-11-30 (VM, run `tests/uat/run/2026-11-30-01/`) | `TC-8.3-01-the-question-names-the-spec-path.md` |
| TC-8.3-02 | The Plan PR head the `split` record covers already holds every file the plan names, `SPEC.md` and `stories.yaml` included, and no commit follows that head | Critical | PASS 2026-11-30 (VM, run `tests/uat/run/2026-11-30-01/`) | `TC-8.3-02-the-approved-head-holds-the-spec.md` |
| TC-8.3-03 | `celestia pr open` refuses a quick unit whose `path` is `src/uat-spec.md` with `CF101` naming that path, exits 2, and GitHub holds no PR for the branch | Critical | PASS 2026-11-29 (VM, run `tests/uat/run/2026-11-29-07/`) | `TC-8.3-03-an-unwritable-path-is-refused.md` |
| TC-8.5-01 | With no runner, `celestia auth --json` answers `CF000` with `data.state` `verified` and exits 0, the plain sentence says Claude Code is logged in, no answer carries `CF601`, and the Factory binary's own `auth status` in the GUI session reads `loggedIn: true` | Critical | NOT RUN | `TC-8.5-01-the-sign-in-reads-before-the-first-start.md` |
| TC-8.5-02 | With no runner and no sign-in, `celestia auth --json` answers `CF612` and exits 3, the message names `celestia start` and holds no URL and no `--code`, no `data` is present, and a seeded stale `registry/login.json` is byte-equal after the call | Critical | NOT RUN | `TC-8.5-02-cf612-names-the-start.md` |
| TC-8.5-03 | With a runner up, `celestia auth` answers the `control.auth` shape (`state` and `method`); after `celestia stop` the same command answers the CLI shape (`state`, no `method`, no `url`), and the two `state` values agree | Critical | NOT RUN | `TC-8.5-03-both-paths-agree.md` |
| TC-8.6-01 | With `OpenTmuxWindowsIn = 2` and `AutoHideTmuxClientSession` on, `celestia open` exits 0, prints `Opened the Factory view in iTerm2 (Factory and Labs tabs).`, iTerm2 holds one window with two tabs, the `celestia` server publishes `set-titles on` with `set-titles-string "#{window_name}"` and `tmux list-windows` prints `Factory` and `Labs`, and a `cua-vm` screenshot shows the two tabs labelled `Factory` and `Labs` in that one window | Critical | NOT RUN | `TC-8.6-01-two-tabs-in-one-window.md` |
| TC-8.6-02 | With `OpenTmuxWindowsIn = 1` and the auto-hide off, `celestia open` exits 0, prints `iTerm2 → Settings → General → tmux` with both 3.7.x row labels and the 3.6.10 label, ends with `Quit iTerm2 and open it again, then run: celestia open.`, prints no `-d` attach command, and the session holds one control-mode client | Critical | NOT RUN | `TC-8.6-02-setting-path-when-the-pair-is-off.md` |
| TC-8.6-03 | A second `celestia open` with a view attached and the pair on exits 0, prints `The Factory view is already open in iTerm2, so nothing new was opened.` once, opens no window (the count stays `1`), and leaves one control-mode client | Critical | NOT RUN | `TC-8.6-03-a-second-open-opens-nothing.md` |
| TC-8.6-04 | With a `plutil` shim first on `PATH` answering `3.5.10` for `CFBundleShortVersionString` while the bundle stays `3.7.3`, `celestia open` exits 0, records one shim hit, says `This iTerm2 is 3.5.10, older than 3.6` and the manual step, opens the view as one control-mode client, prints no `-d` attach command, and the cleanup removes the shim and leaves the bundle at `3.7.3` | Critical | NOT RUN | `TC-8.6-04-iterm2-without-the-setting.md` |
| TC-9.3-01 | A live court's Story holds no `run.build-result` before the push while the committed spec still reads `in-progress`; after the push and PR open, one `in-review` result names the head and its time follows the PR's `createdAt`, the Dev session ends `story-end` with `final_save: true`, the DM's `build-result` item names the result `ref` and status, the Lab's App Validator's item names the SHA, and the Validator's `validating` move carries that SHA while `reviewing` still refuses `CF304` | Critical | PASS — 2026-12-05-01 (the second run; the first FAIL exposed the story-end race, fixed) | `TC-9.3-01-a-build-reaches-the-validator-with-no-nudge.md` |
| TC-9.4-01 | A live court dispatches a `kind: setup` Story on `setup/<slug>` from `main`, `worktrees.json` records `kind: setup`, the Dev Agent's push is accepted and its PR targets `main` with product files only, and after the User's squash merge the next `main` → `staging` sync writes the Story's status-only `done` with one `done` commit on top of the merge | Critical | PASS — 2026-12-06-03 (User merged #80 and #82 to `main`; each sync wrote one `done` commit on `staging`; the run state stayed `validating`, R14 → Story 9.16) | `TC-9.4-01-setup-story-reaches-main.md` |
| TC-9.5-01 | A `building` Story with an `in-review` result and no live App Validator becomes one `stuck-lab` problem naming the Lab, the Story and the missing owner within one loop, with one Delivery Manager `health` item; a `blocked` Agent session becomes one `blocked-session` problem and `celestia status` shows it | Critical | PASS — 2026-12-06-01 (the silent-wait `stuck-lab` row + one DM item; the busy-child leg NOT RUN) | `TC-9.5-01-a-silent-wait-becomes-one-health-problem.md` |
| TC-9.6-01 | In a scratch product: the complete product passes with one line per need (16), and each Role names `bmad-deep-recon`; without `bmad-build-auto` and `bmad-build`, `celestia install-check` exits 3 with `CF614`, one sentence names the skills, the product path and `npx bmad-method@6.12.4 install`, and installs nothing; the fallback `bmad-build` passes; without `bmad-deep-recon` it is refused by that name; `celestia start` refuses skills that nobody pushed, with no pane, session record or launch | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-07/`) | `TC-9.6-01-a-missing-skill-stops-the-start.md` |
| TC-9.7-01 | The first Lab Agent's launch kills the placeholder pane the CLI opened (found by its `@celestia-placeholder` option) so the Labs tab holds one pane per Agent; a stopped session's pane keeps `session ended <reason> at <time>` as its last line; a destroyed Lab closes its panes; a meter file from an earlier day for an unseen session adds $0 while a new session's whole cost counts today and the old session's Role comes from its `sessions.jsonl` line; and each status line reads `<display name> · <Role> · <model> <effort> · <n> sub · $<cost> · ctx <%> · 5h <%>` with `0 sub` shown | Critical | PARTIAL — 2026-12-06-01 (s1/s2 PASS; s3 NOT RUN; s4 PARTIAL: live spend moved the total, `5h` clipped) | `TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md` |
| TC-9.8-01 | A live `celestia stop` prints a progress line at least every 5 s and ends `Stopped. No Agent runs.` with exit 0; after the bootout `celestia status --json` answers `state: stopped` with `CF000` and exit 0, not `CF601`; with a stale tmux control client and iTerm2 quit, `celestia open` opens one window rather than saying it is already open; and a refused automation with the view closed answers `CF613` with one sentence naming the attach command and no raw AppleScript | Critical | PASS — 2026-12-06-01 (s1/s2; s3 stale-client leg and s4 NOT RUN) | `TC-9.8-01-every-command-ends-with-a-sentence.md` |
| TC-9.9-01 | A Plan PR that adds a Story with `depends_on` writes no `plan:depends-on:<new-story>` health key and no `dependency-changed` digest row; a `celestia stop` names each Agent it ended and why before `Stopped. No Agent runs.`; and `celestia hold <agent> --clear-draft` clears an idle Agent's typed line into one `hold.draft-cleared` record whose `text` holds it, while a non-idle Agent refuses `CF302` | Critical | NOT RUN — no court leg covers it | `TC-9.9-01-small-failures-speak-once.md` |
| TC-9.10-01 | Both shipped Term Sets name every entry with its pronouns and ask for pronouns in `lab_naming_prompt`; a `lab-create` with `{name, pronouns}` members records both values in `lab.created`, and a bare name records `they/them`; and a live Dev Agent addresses its App Validator and the User as `Name (pronouns)` from the records | Critical | NOT RUN — no court leg covers it | `TC-9.10-01-agents-address-each-other-correctly.md` |
| TC-9.11-01 | A User comment on an Escalation writes one `user-reply` item whose `text` holds the User's words and whose `ref` is the comment link (a re-read writes no second item); `AskUserQuestion` is denied `CF208` and writes no `guard.alert`; the PO's split question lands in a draft Plan PR assigned to the User, its body holding the read-back then `**The question**` naming every unit, path, `bmad-spec` source and Story, with no second PR while it waits; and a Silver Escalation quotes each risk flag's changed lines with its own next step, not the generic sentence | Critical | PARTIAL — 2026-12-05-02 (s1/s3 PASS; s2/s4 NOT RUN) | `TC-9.11-01-the-users-words-reach-the-agent.md` |
| TC-9.12-01 | An uncovered Story reviews on a `criterion` record and the packet names it; a measured check reads its value from stdout even when stderr holds a number; a package the plan's `dependencies` names raises no `unplanned-dependency`, while one outside does; a quick unit's Retro PR that adds only `RETROSPECTIVE.md` merges on the verdict; and a red check's `CF304` refuses with the check's summary and tail, with one `health` DM item keyed on the Story and SHA carrying the same detail | Critical | NOT RUN — no court leg covers it | `TC-9.12-01-gates-judge-the-real-thing.md` |
| TC-9.13-01 | The first `celestia start` after an install writes a launchd job whose program is `<FACTORY_HOME>/runtime/<sha>/celestia/apps/runner_app.py` and no argument names the product checkout, and `celestia status --json` names that SHA; after a merged runner change the deploy's sessions restart, the runner process changes, the deployed tree holds the merge's marker, the plist names the new tree, and the live sessions keep their own ids | Critical | PASS — 2026-12-06-01 (automatic reload with an open Lab) | `TC-9.13-01-the-runner-runs-its-deployed-code.md` |
| TC-9.1-01 | Every stop notice names the session the registry held; the restarted shared Role hides and acknowledges the old stop notice while taking the next item within one tick; the open Lab's App Validator returns with the same id, its registered display name and a live pane named in the start answer, and a valid Lab line beside a torn `labs.jsonl` line still starts it with one matching `labs` health problem; and a Bash exclude pathspec is allowed with no `guard.alert` and no `holdout_read` | Critical | PASS — 2026-12-06-01 (stop→start; the old notice hidden; the Validator relaunched) | `TC-9.1-01-a-stop-notice-ends-with-its-session.md` |
| TC-9.14-01 | The real `celestia-hook pre-tool-use` allows a Wiki write whose heredoc body holds an apostrophe and a `gh pr merge` sentence, allows `gh run list` and `gh run view 12`, refuses an unclosed quote with `CF209` and no alert, and refuses a `Write` outside the worktree with `CF210` naming the worktree while an inside Protected path keeps `CF202` | Critical | PASS — 2026-12-05-04 and 2026-12-06-01 (heredoc apostrophe, `gh run list`) | `TC-9.14-01-guards-judge-the-command.md` |
| TC-9.15-01 | A fix-loop head pushed from `claimed` gets a runner `building` move, a build result and a DM item; a passed setup Story's PR is assigned to the User with one ready-to-merge comment | Critical | PASS (journey `2026-12-08-01`) | `TC-9.15-01-every-handoff-has-an-owner.md` |
| TC-9.16-01 | Two setup PRs the User merged read `merged` in their run records and Lab 1 has no parked Story; a setup Story claimed while the Dev is live leaves no branch and starts once the Dev ends; the setup worktree holds the unit `SPEC.md` untracked; and the Release report fires when every feature Story is merged, naming the open setup Story and its PR | Critical | PASS (journey `2026-12-08-01`; AC 4 unit-proven) | `TC-9.16-01-a-setup-story-ends-when-the-user-merges-it.md` |
| TC-9.17-01 | A second User comment on an answered Escalation becomes a `user-reply` item; a Silver PR graded at a new SHA comments on its one open Escalation, which closes on merge; the Silver Escalation names each new package and a planned package raises no flag; no Escalation asks about a merged PR; `board_project_number = 0` gives no board sync and no health row; `board_owner` reads an org board | Critical | PASS (journey `2026-12-08-01`; board-0/org unit-proven) | `TC-9.17-01-every-user-answer-is-heard-once.md` |
| TC-9.18-01 | A first feature PR passes `factory-quality/duplication` with no ignore file of its own; a plan-only commit after a grade keeps a Story PR mergeable while a setup sync does not; the override's `done`-then-flip commits write one `in-review` result and no `blocked`; a session's scratchpad write raises no `guard.alert`; a Factory product commit has no `Co-Authored-By`; the start warning and Plan PR body read correctly | Critical | PASS (journey `2026-12-08-01`; AC 6 no trailer observed) | `TC-9.18-01-gates-and-reviews-stay-stable.md` |
| TC-9.19-01 | A turn with no outcome is blocked and the Agent then chooses its own step; a plain-text question to the User is blocked and rerouted; 8 runner-counted blocks end in `turn.ended` `unsettled`; `celestia turn done` writes `turn.ended` `none`; every launch holds `--disallowedTools AskUserQuestion` | Critical | PASS (S1 no-outcome block on the boot turn + chosen outcome; S2 after the question-rule fix; S3/S4/S5 PASS) — `2026-12-07-03`, `-04` | `TC-9.19-01-every-turn-ends-with-an-outcome.md` |
| TC-9.20-01 | A validation pass the DM does not act on is rung again, then raised as one `obligation-overdue` problem, then escalated; a late outcome stops the sweep with no duplicate; a runner restart rebuilds the same obligation rows; `turn.ended` `unsettled` makes owned rows overdue at once | Critical | PASS scenario 4; scenarios 1–3 NOT RUN (fixture Stories out of Blueprint scope; final journey covers them) — `2026-12-07-02` | `TC-9.20-01-every-obligation-has-an-owner-and-a-deadline.md` |
| TC-9.21-01 | A claim with no `building` move rings the DM after `claim_wait_min` and a restart derives the same deadline; a claim refused by another Story's live Dev is parked by the runner naming the holder, with no `blocked` result; `sync-staging` names both heads and the first claim after a Plan merge is not `CF411`; a repo with no plan rings the PO after `plan_wait_min`; an item answered by `pr open` closes on the registry outcome mark | Critical | NOT RUN | `TC-9.21-01-a-claim-ends-in-a-dispatch-or-a-visible-refusal.md` |
| TC-9.22-01 | An in-review build result holds the proved `pr` and the DM item names `PR #<n>`; a `SendMessage` addressed by a `session_id` prefix is delivered; the Architect's Blueprint Change PR is assigned to the User | High | NOT RUN | `TC-9.22-01-the-pr-an-agent-opened-is-a-fact.md` |
| TC-9.23-01 | Every Agent runs with `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1`; a session blocked on a pane prompt gets `blocked-session` and a runner restart that resumes the same session id; a deaf session gets one `deaf-session` problem and a restart; at the restart limit one Escalation per owner names every overdue row and the cause, and the User's answer reaches the owner as a `user-reply` item | Critical | NOT RUN | `TC-9.23-01-one-blocked-or-deaf-session-one-restart-one-question.md` |
| TC-9.24-01 | The plan makes every feature Story depend on its unit's Setup Stories and the Plan PR says so; no feature Story is claimed before its Setup Stories merge, and no Setup sync causes a `CF402` | High | NOT RUN (run after 9.26) | `TC-9.24-01-a-setup-merge-never-voids-a-graded-story-pr.md` |
| TC-9.25-01 | The issue #138 flags give one `uv.lock` quote and 20 flag lines; a `uv.lock` whose `todo 0.1.0` is editable raises no flag for it (runner-function case) | Medium | PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-01/`), from the source tree | `TC-9.25-01-the-silver-ask-reads-in-30-seconds.md` |
| TC-9.26-01 | A setup branch that commits its Story spec is refused at push with `CF202` naming the file; a Setup PR merged with its spec (the 2026-12-08-02 PR #159 shape) syncs `main` → `staging` keeping `staging`'s spec and writes `done`, with no `CF609` and no Escalation; a product-file conflict still opens one Escalation | Critical | S1 PASS, S3 PASS, S2 FAIL at `2026-12-09-10` (setup `done` came from a hand commit: #191, fixed in `eefc290e`); the journey `2026-12-10-01` passes the same shapes | `TC-9.26-01-a-setup-pr-carries-product-files-only.md` |
| TC-9.27-01 | The Operations Director edits `.claude/skills/factory-dev/SKILL.md` with no prompt and never shows `waiting`; a Dev Agent's edit of `.claude/settings.json` is denied with a `CF2NN` reason and one `guard.alert`, and no pane shows a prompt | Critical | NOT RUN | `TC-9.27-01-no-agent-waits-on-a-permission-prompt.md` |
| TC-9.28-01 | A logged-out Factory config folder plus one failed turn gives a pause, one `claude-login` problem, one Escalation and a status first line that names the login; after the User's `celestia login --code` the court resumes with no restart | High | NOT RUN (scenario 3 needs the User) | `TC-9.28-01-a-lost-claude-login-pauses-the-factory.md` |
| TC-1.19-01 | `celestia start` with no login answers `CF612`, names the authorize URL and `celestia login --code <code>`, writes `registry/login.json` with mode `0600`, opens no tmux window and writes no `session.started` | Critical | PASS 2026-12-17 (VM run `2026-12-17-03`, `fcb88d43`) | `TC-1.19-01-cf612-blocks-the-start.md` |
| TC-1.19-02 | `celestia login` prints the URL, `celestia login --code <code>` feeds it, the second `auth status` answers logged in, `registry/login.json` is gone and the next start goes past the login gate | Critical | PASS 2026-12-17 (VM run `2026-12-17-03`, `fcb88d43`) | `TC-1.19-02-code-verifies-the-login.md` |
| TC-1.19-03 | In the guest the URL is printed and no guest browser opens; the User opens it on the host and pastes the code back; `auth status` turns true, no port is forwarded and no token crosses the boundary | High | PASS 2026-12-18 (live run `2026-12-18-02`, User sign-in on host) | `TC-1.19-03-url-out-code-back.md` |
| TC-1.19-04 | A login past `login_timeout_min` answers `CF612` and its child and state are gone, `start` still refuses `CF612`, and `celestia login --cancel` stops the child and clears the state | High | PASS 2026-12-17 (VM run `2026-12-17-03`, `fcb88d43`) | `TC-1.19-04-timeout-and-cancel.md` |
| TC-1.20-01 | On the demo home: Part A, after one pushed `main` commit a start moves the clean `work/po` to the current `origin/staging` and re-creates a removed `work/review-lead` there, with no `worktree-stale` problem (AC 1, AC 3). Part B, a start keeps `work/po` with an uncommitted file and `work/architect` with an unmerged commit, and opens `worktree-stale:po` and `worktree-stale:architect` naming path, blocker and remedy (AC 2). Part C, after the file is removed and the Architect's commit is squash-merged to `staging` (real PR, hand-seeded `request.done`), a start resets both and removes both problems (AC 4) | Critical | PASS 2026-12-17 on the VM (`run/2026-12-17-02`) | `TC-1.20-01-a-clean-worktree-follows-staging-and-a-dirty-one-stays.md` |
| TC-1.21-01 | `celestia login --clipboard` starts the pending login, ignores a code-shaped baseline, opens the authorize URL once with `open_browser = true`, prints exactly `Waiting for you to click Copy code…` and then `Claude Code is logged in.` (no `Sign in at` line when the open succeeds), sends the trimmed new clipboard value once through `control.login code`, verifies `auth status`, exits 0, clears `registry/login.json`, keeps the code and clipboard value out of stdout, stderr, the sanitized calls log, the runner log and records, and fails closed unless evidence holds no `client_id=` or `code_challenge=` query (`url-query-absent-ok`) | Critical | PASS 2026-12-17 (VM run `2026-12-17-07`, `db1d1bd5` / `309eb44a`) | `TC-1.21-01-click-once-login.md` |
| TC-1.21-02 | With `open_browser = false`, the helper prints `Sign in at <url>` (redacted in evidence) before waiting. Part A: a distinct new non-code clipboard marker prints `The clipboard value is not a code; still waiting.` once while the same value repeats, sends no code, keeps waiting with empty stderr, and cancelling the login stops the helper with exit 3 and `The login ended.`. Part B: a pending login with no code ends at the lowered `login_timeout_min = 1`, the helper prints the `Sign in at` line, `Waiting for you to click Copy code…` and `The login ended.`, exits 3 with empty stderr, and the child and `registry/login.json` are gone. Every outcome scans stdout, stderr, calls log, runner log and records for the marker, and fails closed unless evidence holds no `client_id=` or `code_challenge=` query (`url-query-absent-ok`) | High | PASS 2026-12-17 (VM run `2026-12-17-07`, `db1d1bd5` / `309eb44a`) | `TC-1.21-02-non-code-and-login-ended.md` |
| TC-1.21-03 | Part A: with `open_browser = false` a refused code (`CF612`) stops the helper once without retry, exit 3, exact redacted `Sign in at <url>`, `Waiting for you to click Copy code…` and `The code was rejected; run \`celestia login --clipboard\` again.`, empty stderr, no runner message, code hidden and calls log sanitized. Part B: a registered Dev Agent caller is refused `CF201` with only the refusal on stdout, empty stderr, zero clipboard reads, no URL open and no secret in outputs/logs/records. Part C: `celestia login --code paste-code-21` verifies with no `pbpaste` on `PATH` (empty directory), empty stderr, no code file and no clipboard read; a second pending login then runs `--code` with a trapping `pbpaste` first on `PATH` and its marker stays absent (`trap-pbpaste-absent-ok`), the calls log copy redacts the sent code, and evidence holds no `client_id=` or `code_challenge=` query (`url-query-absent-ok`) | High | PASS 2026-12-17 (VM run `2026-12-17-07`, `db1d1bd5` / `309eb44a`) | `TC-1.21-03-rejected-code-agent-refusal-and-code-path.md` |
| TC-1.21-04 | Live on the User's Mac with real Claude Code 2.1.308, real browser and real clipboard: `celestia login --clipboard` opens the page, the User clicks Copy code once, the helper reports `Claude Code is logged in.` exit 0 with no code in any output or log; `claude auth status --json` is asserted to exit 0 from a scratch stdout capture with `loggedIn: true` and empty stderr; a fail-closed check reads the live clipboard value in memory, scans evidence/logs/records and prints `secret-absent-ok` only when absent (empty clipboard prints `FAIL`); evidence holds no `client_id=` or `code_challenge=` query; the User records the real code shape (DQ-L1) and the wrong-code child behaviour (DQ-L2) without the code | High | PASS 2026-12-18 (live run `2026-12-18-01`, User's Mac; DQ-L1 65–512 ASCII token, DQ-L2 child stays running on wrong code; browser auto-send path covered by status poll) | `TC-1.21-04-live-copy-code.md` |
| TC-E2E-01 | The User's whole workflow, from the tool gate to a clean stop | Critical | PARTIAL 2026-11-10 (VM, run `tests/uat/run/2026-11-10-04/`): seven of eight scenarios pass; the approval gate passed only after three User corrections, and seven defects are recorded in the run summary | `TC-E2E-01-the-user-workflow-from-the-tool-gate-to-a-clean-stop.md` |

## 6. Test Data

- Agent: `po`, role `po`, display name `Nahida`, marker `n-uat`.
- Inbox items: `help` with the summary `The Delivery Manager asks about the board.` and
  `help-reply` with `Sucrose answered your question about the test database.`
- Doorbell: `[factory-wake id=w-uat] New work is waiting. Run \`celestia inbox\`. Do not reply to this message.`
- Messaging socket: `/tmp/uat-msg-48211.sock` (never opened; only its path is stored).

## 7. Pass/Fail Criteria

| Category | Pass criteria |
| --- | --- |
| Functional | Every Critical and High case PASS |
| Integration | The registry and the records read back exactly what the case asserts |
| Resilience | A failure preserves its evidence under `$RUN_DIR/evidence/` |

## 8. Known Limitations

- Cases marked BLOCKED need the User's environment and are run by the User.
- A UAT run leaves a scratch home and a private tmux window; both are removed at teardown.
- Claude Code behaviour for `watchPaths` and `asyncRewake` is pinned by Story 1.18's smoke test; this suite
  checks the hook answers, not Claude Code's reaction to them.
- The 1.12 run's evidence lives in `tests/uat/run/2026-10-31-01/` with its `summary.md`.
- The install, config, refusal and recovery cases ran on 2026-11-01 in `tests/uat/run/2026-11-01-03/`.
  TC-1.9-01 is BLOCKED: it needs the tmux server `celestia` with no live Factory, and the test
  product's Factory was running.
- Cases that need a short home use a fixed `/tmp/cfuat-<case>` folder, because a Unix socket path is capped
  at 103 bytes. Run one such case at a time; each case removes its folder.
- TC-1.13-01 holds `caffeinate` for its run and releases it at the end; a case that fails mid-way leaves
  one `caffeinate` child, which ends when its runner does.
- TC-1.14-03 bootstraps its own launchd label, `dev.celestia.cfuat-uat14.runner`, for a scratch repo
  `cfuat/uat14`; `celestia stop` unloads it. It never touches a job of the User's repo. The case waits
  the real 180 s final-save timeout, so it takes about three minutes.
- The 1.14 run's evidence lives in `tests/uat/run/2026-11-01-02/` with its `summary.md`.
- The 1.15 cases run the runner from a scratch copy of `runtime/` whose `factory.toml` holds a
  budget: the shipped default is empty and refuses the start (`CF604`). `control.start` is not
  reachable without the User's Blueprint, git and `claude`, so the run writes
  `bin/celestia-statusline` with the production `FileCliShimRepository`. The 1.15 run's evidence
  lives in `tests/uat/run/2026-11-01-04/` with its `summary.md`.
- The 1.17 cases use a local bare repo as `origin`, so the one outside call they replace is the App
  token: the scratch copy's `AppTokenOnFirstUse` answers `local-token`. Every git call, the deploy, the
  read-only copy, the digest, the record, the shims, the tick and the hook are the real ones. The 1.17 run's
  evidence lives in `tests/uat/run/2026-11-01-06/` with its `summary.md`.
- The 1.18 smoke test spends about $0.12 through the User's Claude Code provider per run: it starts two
  headless turns, one interactive session with three turns, one session the stub endpoint rejects before
  any model call, and one session that waits on a permission prompt. Its own tmux server is
  `celestia-smoke-<id>` and is killed at the end. Its evidence is
  `~/.celestia/tools/claude/<pin>/smoke-test.jsonl`, not a Factory home. The 1.18 run's evidence lives in
  `tests/uat/run/2026-11-01-07/` with its `summary.md`.
- The 1.16 cases serve a scratch home whose `tools/claude/2.1.308/claude` is a stand-in that answers
  `agents --json`: the real pin is not installed on this machine, and without it the tick opens the
  `claude-agents` health problem and the health count would drift under the assertions. The stand-in
  answers with the pids the registry already names, so the tick keeps the states the case set. The
  `factory.toml` of that copy fills the required keys and holds `budget_usd_per_day = 100`; the 92 %
  comes from one real meter reading summed by the real meter pass. The 1.16 run's evidence lives in
  `tests/uat/run/2026-11-01-05/` with its `summary.md`.
- The 2.1 cases use a scratch home `/tmp/cfuat-21/home` with the runner started directly (no launchd
  job, no tmux): a case registers its own session with `$RUN_DIR/write-session.py`, which writes
  `registry/sessions.json` for the shell that then runs the CLI, so the process tree binds to that
  session. No `agent.*` read command was registered before Story 2.3, so TC-2.1-02 reads the runner's
  refusals, which come before the handler lookup; every other call would answer `-32601`. TC-2.1-03's
  flags call now reaches the handler (CAP-2: flags win), so it needs a runner that carries
  `agent.records.tail`. The 2.1 run's evidence lives in `tests/uat/run/2026-11-01-08/` with its
  `summary.md`.
- The 2.3 cases reuse the 2.1 scratch-home pattern: the runner started directly on
  `/tmp/cfuat-23/home`, a case registers its own `po` session with `$RUN_DIR/write-session.py`, and
  `$RUN_DIR/seed-records.py` writes the `.factory/` lines the write commands of Stories 2.2–2.4 will
  write, because no `celestia` command wrote a Diary, a Help Request or a Handover Note when that run was
  made. The 2.3 run's evidence lives in `tests/uat/run/2026-11-01-09/` with its `summary.md`.
- The 2.2 cases reuse that pattern on `/tmp/cfuat-22/home`: each case registers its own shell, `po` or
  `lab-1-dev`, and the write commands are the real ones. TC-2.2-03 seeds 200 Operations Director notes with
  `$RUN_DIR/seed-long-memory.py` instead of 200 `memory add` calls, so the case stays under a minute; the
  file it writes is the line `memory add` writes. The 2.2 run's evidence lives in
  `tests/uat/run/2026-11-01-10/` with its `summary.md`.
- The 2.4 cases reuse the same scratch-home pattern on `/tmp/cfuat-24/home`: each case registers its own
  shell, `po` or `lab-1-dev`, and the three notes of TC-2.4-01 are the real write commands. A note with real
  line breaks goes in as JSON on stdin, because a `--text` flag stores the `\n` the shell passes it. The 2.4
  run's evidence lives in `tests/uat/run/2026-11-01-11/` with its `summary.md`.
- The 2.8 cases use `/tmp/cfuat-28/home`, the same registered-shell pattern, and the real channel commands.
  Two behaviours need a harness the agent does not have: a full `celestia start` (the User's GitHub App,
  keychain and product repo) and a live Factory-launched Claude Code session (tokens). TC-2.8-04 and
  TC-2.8-05 stay BLOCKED for the User. The wake attempt and the exact doorbell line were observed with a
  stand-in session and the product's real `WakeAgentHandler`, with the config pin and `claude agents --json`
  faked; that does not prove a real Agent goes `busy` or acks. The run's evidence lives in
  `tests/uat/run/2026-11-01-12/` with its `summary.md`.
- A record file removed by hand under a live runner is not recreated: the record store keeps its
  request-id index in memory (D20). A case that cleans up a Channel file must restart the runner before it
  runs again in the same home; TC-2.8-03 says so in its cleanup.
- The 2.9 cases use `/tmp/cfuat-29/home`, served by the runner from a scratch copy of `runtime/` whose
  `config/` holds a filled `factory.toml`, the shipped `teyvat` Term Set, the five Profiles and the python
  preset's `quality.toml`, because the DM mapping reads the Term Set. A stand-in
  `/tmp/cfuat-29/tools/claude/2.1.308/claude` answers `agents --json` with the registry's sessions, so the
  tick keeps them. `$RUN_DIR/seed.py` writes Lab 1's `lab.created` line (only `celestia lab create` writes it
  for real, in Epic 4) and an old `contacts.json`, so the Lab mapping and "never merges" are observable. The
  runner's `publishing.loop` timer fails on the missing keychain item 60 s after start, as `TC-1.16`'s run
  notes; the cases finish before that. The run's evidence lives in `tests/uat/run/2026-11-01-13/` with its
  `summary.md`.
- The 2.10 cases use `/tmp/cfuat-210/home`, served by the runner straight from the checkout's `runtime/` with a missing config: the help paths need no config, so the socket still serves. `$RUN_DIR/seed.py` writes Lab 1's `general` Channel (only `celestia channel create` writes it for real), four old Help Requests and one `runner.sleep` interval, so the real `loop` timer shows the step clock in awake time without a six-minute wait and without suspending the Mac. Each Agent runs its own shell, registered by `write-session.py`, so the runner binds it by its process tree (AD-2); two Agents never share a pid. The run's evidence lives in `tests/uat/run/2026-11-01-14/` with its `summary.md`.
- The 2.11 cases use `/tmp/cfuat-211/home` and a scratch copy of the checkout's `runtime/` whose
  `AppTokenOnFirstUse` answers a stand-in token: no keychain and no network. `$RUN_DIR/fake-gh.py`, first on the
  runner's `PATH`, is a stateful GitHub stand-in that logs argv, stdin, `GH_TOKEN`, `GH_CONFIG_DIR` and the
  time of every call, so a case can prove what the runner sent, the retry order and the pace. Git is the real
  `GitCliApi` against a local bare `origin`; `setup.py` lays the home, the origin and the Role worktrees out.
  The timeout case reads the runner's answer with `rpc.py`, because the CLI's 30 s answer timeout and the 30 s
  `gh` timeout are the same number. TC-2.11-08 needs a full `celestia start` and stays BLOCKED for the User.
  The run's evidence lives in `tests/uat/run/2026-11-01-15/` with its `summary.md`.
- `celestia status` is the User's command: an Agent's shell is refused with `CF201`, so the health message a
  lost direct message opens is read from the User's own shell, as TC-2.9-03 does.
- The 2.12 cases run the runner from a scratch copy of `runtime/` whose state worktree ignores `.factory/` in
  git, so a seeded record survives the loop; a stand-in `claude` answers `--version` and `agents --json` from
  the registry, so a wake rings the bell. The 2.12 run's evidence lives in `tests/uat/run/2026-11-01-16/` with
  its `summary.md`.
- The 2.13 cases use `/tmp/cfuat-213/home` and the same scratch `runtime/` and `claude` pattern. The
  GitHub watch runs on the real `loop` timer, so a case that waits for it sleeps 65 s. The stand-in `gh`
  holds the issue comments a case seeds, one by `octocat` and one by the Factory bot; the user-reply item,
  the cursor in `github-watch.json`, the copy and the records are the runner's own. A case plays a loop that
  died before its write by putting the older cursor back. The 2.13 run's evidence lives in
  `tests/uat/run/2026-11-01-17/` with its `summary.md`.
- The 2.5 cases use `/tmp/cfuat-25/home`, served by the runner from a scratch copy of `runtime/` whose
  `config/` holds a filled `factory.toml` and the python preset, and whose `AppTokenOnFirstUse` answers a
  stand-in token, so no keychain is touched. A stand-in `claude` at `/tmp/cfuat-25/tools/claude/2.1.308/claude`
  answers `--version` and `agents --json` from the registry (one Agent `busy` when
  `registry/uat-status.json` says so). The Profile of every registered session comes from `write-session.py`,
  so `checkpoint_wait_min` is 1 for TC-2.5-02. `seed-state.py` writes the step the case starts from, so no
  case waits 10, 40 or 90 real minutes; `stand-in-session.py` is the pane that prints `❯ ` and records every
  typed line, so the gated `send-keys` is observable. TC-2.5-09 drives the real use case with a clock the
  script moves; every other case drives the real runner's `tick`. Each restore case starts on a freshly
  started runner, because the five-minute restore pacing is runner memory, not a state-file field. The
  `timer:publishing.loop` and `timer:control.deploy-runtime` problems the ticks open (this home has no
  `origin`) are noise the cases read around. The 2.5 run's evidence lives in `tests/uat/run/2026-11-01-18/`
  with its `summary.md`.
- The 2.7 cases use `/tmp/cfuat-27/home`, served by a scratch copy of `runtime/` whose
  `AppTokenOnFirstUse` answers a stand-in token and whose config loads. `control.stop` is a User command,
  so the run shell sends it and a shell registered as the Agent only calls `celestia final-save`; the
  registered shell dies on the stop's own SIGTERM, so the step times are read from the outside with
  `stop-times.py` and waited for with `wait-phase.py`. The runner is started with no `tmux` and no
  `claude` on its `PATH`, so the tick keeps every registered stand-in session and no real window is
  touched. A case that outlives the 180 s timeout takes about four minutes. The 2.7 run's evidence lives in
  `tests/uat/run/2026-11-01-20/` with its `summary.md`.
- The 2026-11-03 run (`tests/uat/run/2026-11-03-01/`) is the first one on a real product repo:
  `$PRODUCT_ROOT` is a local clone of `bmad-labs/celestia-factory-test` whose `.factory-runtime/` holds the
  installed runtime, and `$FACTORY_HOME` is its own `~/.celestia/bmad-labs-celestia-factory-test`. The User
  authorised two `celestia start` calls, five real Claude Code sessions each, and the App key in the login
  keychain; the runner minted its own token, and no key or token was printed. The ten live cases
  (1.5-01, 1.5-02, 1.5-03, 1.7-03, 2.8-04, 2.11-08, 1.12-05, 1.12-06, 2.8-05, 2.9-06) ran on that Factory.
  Cases run against a live Factory keep their evidence and the product's own state; only the scratch home of
  TC-1.5-02 is removed.
- The 3.2 cases read the checkout's `skills/factory-po/SKILL.md` and the Story 3.1 reader only: no runner,
  no GitHub, no keychain. The run started a spec tree in `$RUN_DIR/spec-tree`, wrote the skill's own yaml
  example as `factory-plan.yaml`, and removed the tree after the read. The run's evidence lives in
  `tests/uat/run/2026-11-01-21/` with its `summary.md`.
- `agent.channel.post` refuses a caller that is not a bound session (`CF201`), so a case that needs an Agent's
  own post, or an Agent's own `SendMessage`, types the command into that Agent's pane. Claude Code's `!` bash
  mode runs it as the session without a model turn; a plain sentence costs one turn.
- `claude agents --json` on this machine lists only the User's own Claude Code session, not the Factory's, so a
  `busy` proof reads `registry/sessions.json`, which the product's own tick writes.
- `celestia stop` boots the launchd job out and ends the five Agent windows, but it leaves the private tmux
  server `celestia` up with its base `runner-log` window; the next start reuses it. A run that must leave no
  server ends with `tmux -L celestia kill-server`.
- The 4.1 cases reuse the Story 3.7 harness on `/tmp/cfuat-37/home` and replace its `claude` stand-in with
  one that answers `--version` and `agents --json` and then sleeps, because a stand-in that exits at once
  makes `lab-create` refuse `CF999`. That pane is what a `lab-destroy` ends, so no real Claude Code turn is
  spent and no keychain is touched. The `NOTICE` step waits for a final save or the real 180 s timeout, so
  TC-4.1-05 takes about four minutes. `labs.jsonl` and `runs/<story>/state.jsonl` are seeded lines for the
  refusal cases, because `celestia request lab-create` and `celestia run set` are the only writers.
- The 4.3 cases reuse the same harness and the same `claude` stand-in as the 4.1 cases, because a launch of
  `lab-<n>-dev` refuses `CF999` when its stand-in exits at once. Each case commits the `epic-4-context.md`
  the Story worktree touches to `staging` and runs `git -C "$FACTORY_HOME/gate" fetch` first, so the claim
  reads a plan and a `sha` the gate already holds. TC-4.3-02 seeds the `building` line a Dev Agent writes,
  because a second claim from `claimed` is `CF302`; it then sets the context file's mtime to 0 so the touch
  is observable. TC-4.3-03 needs the real pinned `claude` and one paid session, because the Boot order is
  model behaviour a stand-in cannot show; it is BLOCKED for the User.
- Every 4.3 window comparison uses `$FACTORY_HOME_PHYSICAL` (`env.sh`), because tmux prints `#{pane_current_path}`
  as `/private/tmp/...` while the product keeps the logical `/tmp/...`; a case must never kill an empty target.
  The stand-in records each launch's `argv` in `$FACTORY_HOME/registry/claude-argv.jsonl`, so a prompt is read
  from the file, not from `ps` of a process that `exec`s `sleep`. Runner records are compact JSON: match
  `"kind":"<name>"`, never `"kind": "<name>"`.
- `tests/uat/harness/story-3-7/stop-harness.sh` now kills the private tmux server as well as the runner and
  the scratch home, and `start-harness.sh fresh` kills it again before laying a home out: run `2026-11-03-07`
  left a `Ganyu` window and its sleeping pane behind, so a later case counted two. Each case therefore
  starts from a clean `tmux -L celestia`, and a case that dies before its own cleanup cannot poison the next.
- The 4.4 cases split by what a turn buys. TC-4.4-04 and TC-4.4-06 need no model turn: the first installs a
  scratch product and reads the rendered skill, the second runs the real hook from a pane registered as
  `lab-1-dev`. TC-4.4-01, -02, -03 and -05 need one real `bmad-build-auto` run on the pinned Claude Code, so
  they are BLOCKED for the User at the provider's cost; each reads the outcome from the worktree's own spec
  and git history, never from the pane alone.
- The 4.5 cases reuse the 4.4 harness and its pane: each lays the Story's worktree out by hand as a clone of
  the scratch origin on `story/4-5-build`, because the build's own work is the state under test, and each
  seeds `runs/4-5/state.jsonl` with the claim (its `sha`), with the Dev boot's `building` move in every case
  except TC-4.5-06. A hook case also registers `lab-1-dev` with its Story
  (`write-session.py <agent_id> <role> <name> <story_id>`): the read hook answers nothing for a Dev session
  without one. The hook cases write the `celestia-hook` shim the harness does not ship, then run the real
  `celestia-hook stop` from that pane, so no Claude Code turn is spent; each waits for the record, because
  the hook answers within its 2 s runner window and the runner may write after it. TC-4.5-01 waits for the
  real 180 s final-save window, so its last check takes about four minutes. TC-4.5-05 and TC-4.5-06 need
  one loop pass and no pane: `publishing.loop` runs `commit_state` before `delivery` on every tick and moves
  aside every `.factory/` path the write journal does not name, and the journal is read once per runner
  process, so both cases stop the runner, seed, add `runs/4-5/state.jsonl` to
  `registry/write-journal.txt` and start it again. TC-4.5-06 seeds a `claimed` run, because the read entry
  answers a `building` run with a `blocked` record and that record stops the reconcile dispatching it.
  TC-4.5-08 pushes and opens the PR from the pane, so the push is bound to `lab-1-dev`, and reads the `gh`
  stand-in's own log: the body arrives on stdin because `pr open` passes `--body-file -`, so the link line
  is checked there and not in `argv`.
- Each 4.5 pane case creates the `factory` session before its first `new-window`, because
  `start-harness.sh fresh` kills the private tmux server: without that line `tmux -L celestia new-window -t
  factory` answers `no server running`, `PANE_ID` is empty and every later step fails. Run `2026-11-04-04`
  passed all eight cases with the line in place. TC-4.5-05's window diff proves nothing while no tmux server
  runs, so its session count is the check that carries it.
- The 4.6 cases reuse the same harness and the same `claude` stand-in, and none needs `cua-vm`: a hook
  answer settles each one and the settings file is read on disk (`AGENTS.md` §15). Each writes the
  `celestia-hook` shim the harness does not ship and runs the real `celestia-hook pre-tool-use` from a
  registered pane, so no Claude Code turn is spent. The holdout path is created under the worktree the case
  uses, because the guard matches the path text and never reads the file. TC-4.6-01 also seeds one unacked
  `inbox.item` for the Delivery Manager and registers it in its own pane: the wake ladder rings a bell only
  when an item waits (AD-12), and `registry/doorbell/delivery-manager.bell` is the observable proof.
  TC-4.6-03 reads the six non-Validator templates and `validator.json` from `$PROJECT_ROOT/runtime/settings`:
  the rendered form of those rules is unit-proved by
  `test_launch_session_handler.py::test_should_render_both_holdout_deny_rules_when_a_non_validator_session_launches`,
  because the harness writes no `--settings` file.
- The 4.7 cases write a scratch app on a branch of the stand-in origin and lay out the Validator's own
  worktree, because the app lifecycle is skill text and no Factory command starts an app (`app-under-test.md:5`).
  Cases 01 to 07 run the skill's steps in a plain shell or from a registered pane, so no Claude Code turn is
  spent and no window is read (`AGENTS.md` §15). Each Given fetches the pushed branch into the harness work
  clone before it adds a worktree, because the clone is not fetched again after the push. TC-4.7-05 starts
  its two listeners under `nohup` in their own session, so they outlive the Given's shell. TC-4.7-04 and
  TC-4.7-05 set the three Lab values by hand: the runner's own setting of them is unit-proved by
  `test_session_environment.py`, and those cases prove the app receives them. TC-4.7-07's compose check is
  BLOCKED when the guest has no Docker.
  TC-4.7-08 runs the start's app-env step (`LoadAppEnvironmentUseCase`, wired as `runner_app.py:830` wires it)
  in the scratch home, with the real keychain under the scratch service `celestia.acme-uat37.app-env` and no
  `celestia start`: the guest's deployed runtime has no such step, and a start would launch five sessions.
  The start's call to that step, and its refusal launching nothing, is unit-proved by
  `test_start_factory_usecase.py`. TC-4.7-09 opens two Labs and puts the Story in `lab-2`, so a relay to the
  newest Lab fails it; it needs one real Delivery Manager turn, so it is BLOCKED for the User.
- The 4.11 cases reuse the same harness and need no model turn and no `cua-vm`: the digest is a runner
  pass, so each case reads `health.jsonl`, the Delivery Manager's inbox and its doorbell file. Each one
  stops the runner, seeds `labs.jsonl`, `runs/<story>/state.jsonl` and `health.jsonl` (or
  `registry/health.json`, which the runner rewrites at start), adds the seeded logs to
  `registry/write-journal.txt` and starts the runner again, because the journal is read once per process
  and the loop's state commit moves aside every `.factory/` path it does not name. The seeded digest is
  20 minutes old, so the first `loop` after the restart is due; a second digest needs 15 more awake
  minutes, which no case waits for. TC-4.11-04 is BLOCKED: the guest cannot sleep (`pmset sleepnow` is
  refused and `tart suspend` cold-boots), so the awake-time skip has unit proof only.
- The 5.1 cases need no runner, no Factory home and no `cua-vm`: each builds a scratch git tree under
  `$RUN_DIR` with a base commit and a head commit, runs the real `quality_app.py` over both, and reads the
  eight JSON bodies it wrote. The contract commands are `sh` built-ins (`true`, `echo 85`, `echo 3`) and the
  test command is `npm test` over a `package.json` whose test script is `true`, so no stack toolchain is
  installed. The shipped preset commands (`diff-cover`, `jscpd`, `golangci-lint`, `go-arch-lint`) are not
  installed in the guest, so their output shape has fixture proof only (`test_quality_contract.py`).
  TC-5.1-05 is BLOCKED: GitHub Actions cannot be enabled on the guest's scratch repo, so the workflow's
  transport has static proof only (`tests/workflows/test_factory_quality_workflow.py`).
- The 5.2 cases reuse the Story 3.7 harness and need no model turn and no `cua-vm`: each seeds the three
  moves before the review (`claimed`, `building`, `validating`) because they are the precondition, then
  drives the real `celestia run set` with `to: reviewing`. The harness's `gh` answers no check run, so a
  case writes its own `/tmp/cfuat-37/bin/gh` that answers `commits/<sha>/check-runs` from a JSON file and
  delegates every other call to `fake-gh.py`; the runner resolves `gh` on each call, so no restart is
  needed and `stop-harness.sh` removes the file. Every seeded run carries `app: {"slug":
  "celestia-factory"}`, because `check_runs` keeps only the Factory App's runs. TC-5.2-04 restarts the
  runner over the same home after it edits the scratch Profile, because config is read once per process.
  TC-5.2-05 is BLOCKED: a subagent's
  own prompt is visible only inside a real Claude Code session, so the skill text has static proof only.
- The 5.3 cases reuse the same harness and need no model turn and no `cua-vm`: each seeds one `validating`
  move, one passing `holdout.result` at the PR SHA and the SHA's check runs in the stand-in's `checks` map,
  then drives the real `celestia review verdict`. The harness's `fake-gh.py` now answers
  `pulls/42/reviews` on `POST` and on `--paginate`, and reads `commits/<sha>/check-runs` from that map.
  Every seeded run carries `app: {"slug": "celestia-factory"}`, because `check_runs` keeps only the
  Factory App's runs.
  TC-5.3-04 scripts one `failures` entry so the first review `POST` answers `HTTP 422`. TC-5.3-02 sends
  `cites` as one space, because `""` fails the request schema before the runner's citation rule runs.
- The 5.4 cases reuse the same harness and need no model turn and no `cua-vm`. TC-5.4-01 seeds the three
  moves and one `validating` SHA, then drives the real verdict and the DM's real `celestia run set` claim in
  a second registered shell that stays alive past one tick, so the runner rings the DM's doorbell. TC-5.4-02
  drives the DM's `celestia handover write` and the Dev's
  `celestia records tail --agent-id delivery-manager`. TC-5.4-03 and TC-5.4-04 seed the verdict file, so no
  review post is needed. The harness now gives every inline comment an id and answers
  `pulls/<n>/comments/<id>/replies`, because Story 5.4 reads the id the review posted and the DM replies in
  its thread. Every seeded run carries `app: {"slug": "celestia-factory"}`, because `check_runs` keeps
  only the Factory App's runs.
- The 5.5 cases reuse the same harness and need no model turn and no `cua-vm`. Each seeds the four moves
  before the review (`claimed`, `building`, `validating`, `reviewing`) because they are the precondition, then
  drives the real `celestia run set` claim and the real `celestia escalation open`. TC-5.5-01 seeds
  `review_cycle` 4 for the fifth claim and rewrites the log at 5 for the refused sixth. TC-5.5-03 seeds a
  Story worktree and its `worktrees.json` entry so the park mark is visible, then seeds the User's comment
  into the stand-in's `comments` map and waits one 60 s loop for the `user-reply` item and the bell.
- The 5.6 cases reuse the same harness and need no model turn and no `cua-vm`. Each pushes a real Story
  branch to the stand-in `origin`, so the grade's diff from the merge base is a product change and not a
  Ticket Tree file, and seeds the `reviewing` move, one passing `holdout.result`, the verdict file and the
  SHA's entry in the stand-in's `checks` map. Every seeded run carries `app: {"slug":
  "celestia-factory"}`, because `check_runs` keeps only the Factory App's runs. The runner fetches the gate
  before it grades, so the pushed head is visible. TC-5.6-03 also seeds the plan entry its claim reads. TC-5.6-05 uses one home for two
  runs: the common bump run first puts `package.json` at `^1.2.0` on `staging`, so the base manifest holds
  the dependency the head upgrades.
- The 5.7 cases reuse the same harness and need no model turn and no `cua-vm`. Each pushes a real Story
  branch to the stand-in `origin` holding its spec (with `status: 'in-review'`) and, in the project-flow
  cases, `sprint-status.yaml`, seeds the `reviewing → grading` move and the `gold` `grade.pr` at that SHA in
  `.factory/runs/5-7/`, and seeds `gh-state.json`'s PR 51 with a `title`, the head branch, the base
  `staging` and `state: OPEN`. The merge drives the real `celestia request merge`. `read_pr` now reads
  `title`, so a seeded PR without one answers an empty subject. The stand-in `pr merge` records the argv and
  points `staging` at the merged head rather than making a squash commit, so TC-5.7-02 proves the harmless
  move by the absent `CF402`, not by the merged tree. TC-5.7-04 writes its cut `request.submitted` straight
  into `requests.jsonl` and waits one 60 s loop. TC-5.7-05 rebuilds the home for its dirty half, because the
  clean merge removed that worktree. Run `2026-11-05-11` showed that a seed written while the runner lives is
  quarantined: `FileWriteJournal` caches the journal per process, so TC-04 and TC-05 write their records and
  journal lines, then restart the runner with `start-harness.sh` (no `fresh`) so the new process reads the
  journal from disk. TC-01 reads the DM's inbox through `celestia inbox` with `{}` on stdin, its documented
  interface; `--n` is not a flag.
- The 5.8 cases reuse the same harness and need no model turn and no `cua-vm`. TC-5.8-01 pushes a Story
  branch from `origin/staging` that changes `src/auth/login.py`, so the deployed `always_review = ["src/auth/**"]`
  raises the flag and the quoted diff holds `+LOCKED = True`. TC-5.8-02 and TC-5.8-03 seed the run at
  `grading` then `parked` with a `silver` `grade.pr`, and a plan entry, because a claim reads the plan.
  TC-5.8-03 seeds the User's review into the stand-in's `reviews`, which `_pull_view` now answers in the
  `gh pr view --json reviews` shape, and waits one 60 s loop for the `user-review` item. TC-5.8-04 gives each
  Story branch its spec with `status: 'in-review'`, so the `done` commit has a status line to move, and
  seeds PR 52 in the stand-in's `prs` for the `CF401` half. The stand-in `pr merge` points `staging` at the
  merged head rather than making a squash commit, so the case proves the merge by the recorded argv.
- The 5.9 cases reuse the same harness and need no model turn and no `cua-vm`. Each pushes a commit
  straight to the stand-in `origin`'s `staging` (a merge tip, without a second merge path) holding a
  Gold-ready tree: the four required Blueprint folders, `holdouts/HS-0n.md`, `.github/workflows/ci.yml`,
  `.github/pull_request_template.md`, `.gitignore` and `.factory-runtime/config/factory.toml` with an
  `app_start_command`, because the eight checks read the graded tree. Each seeds `gh-state.json`'s
  `commit_pulls[<tip>]` (the read the design does not list yet), the `pr` object with a fresh `mergedAt`
  so the settle window stays open, and the SHA's `checks` entry with `app: {"slug": "celestia-factory"}`.
  Each also seeds one `grade.readiness` `start` record: a real Factory writes it at `celestia start`, the
  harness does not run that command, and the schema requires `previous` on a `merge` record. TC-5.9-03
  also seeds the `silver` merge drop the rise answers, because `_fix_eligible` names a fix Story only
  when a recorded drop exists and the new grade reaches the tier that drop fell from. Every seeded
  record file gets a line in `registry/write-journal.txt`, as run `2026-11-05-11` requires. The grade
  arrives on the runner's 60 s `loop` tick, so a case polls up to 125 s.
- The 5.10 cases reuse the same harness and need no model turn and no `cua-vm`. Each seeds
  `factory-plan.yaml` on the stand-in `origin`'s `staging` with the unit's `approved_by:` line, then opens
  the `plan/*` branch over it; the merge path reads the plan with `git show` at the branch point and at
  the head, so the plan must be committed on both. Each seeds the verdict file at
  `.factory/reviews/51/<sha>.json` with no `story_id`, the shape `agent.review.verdict` writes for a
  `plan/*` PR, and registers it in `registry/write-journal.txt`. TC-5.10-03 and TC-5.10-04 seed a
  `run.state-changed` for a quick-flow Story, because a project-flow spec under
  `.ai-aftifacts/implementation-artifacts/` is not a Plan path (`CF412`), so the running-spec rule is
  proved on the quick flow. TC-5.10-02 seeds `decisions.jsonl` for the second half, as the PO's
  `celestia decision record` writes it.
- The 6.1 cases reuse the same harness and need no model turn and no `cua-vm`. Each pushes one commit to
  the stand-in `origin`'s `staging` holding `factory-plan.yaml` and the unit's Story specs, because the
  plan's Story status is read from the spec frontmatter: the spec carries `status: 'done'`, the plan
  carries no status. No `.factory` seed is needed, so no journalling and no restart: `delivery.release`
  reads the readiness worktree that `delivery.readiness` fetches and resets on the same tick, and its
  `notice` is keyed `runner:release:<unit>:<n>` with the tip's short SHA in the summary. TC-6.1-02 types
  the body the skill asks for, so it proves the skill contract and the shape, not a live DM turn; that
  prose stays the User's review. TC-6.1-01 registers the case shell as the DM's session, so the real
  `celestia issue open` passes its `CF207` gate.
- The 6.2 cases reuse the same harness and need no `cua-vm`. TC-6.2-01 seeds two issues in the stand-in
  `gh` after `start-harness.sh fresh`: one the User filed and one carrying the Factory marker, both by
  `octocat`, so the marker is the only difference the watch sees. TC-6.2-02 writes the plan on
  `$FACTORY_HOME/work/po` and opens the Plan PR with the real `celestia pr open`, so the PO's write path
  is real. The DM's `SendMessage` ask and the merge trigger need a live DM turn, which the harness does
  not run: those legs are BLOCKED and are covered by the two skill tests instead. TC-6.2-03 posts the
  report with the real `celestia comment` and proves the Factory offers no `issue close` command at all.
- The 6.5 cases reuse the same harness and need no model turn and no `cua-vm`. Each writes
  `factory-plan.yaml` and its Story specs into the gate's `merge/` worktree, so the claim reads the same
  plan the runner holds, then claims with the real `celestia run set` from a shell registered as the DM.
  TC-6.5-02 builds a second home for its final leg, because a factory that already claimed the first
  Story cannot claim the unit's last one in the same run log. TC-6.5-03 parks the last Story and claims
  it again with a new request id: that is the lookup by unit, not the request-id replay. The PO is
  registered as an idle session so the wake can ring its bell; the dispatch after each claim launches
  the sleeping stand-in, so no Claude Code turn is spent.
- The 6.6 cases reuse the same harness and need no model turn and no `cua-vm`. TC-6.6-01 pushes a plan
  with two Stories in the unit — 6-6 is `done` and drifts on two sections, 6-7 is `ready-for-dev` so no
  release report is due — plus a Blueprint document with two sections to the stand-in `origin`'s `main`,
  then reads `registry/health.json`, the DM inbox, the PO inbox and the doorbell. Its later legs move
  `main` and let the GitHub watch sync on its own `loop` tick; the cursor in `github-watch.json` is saved
  after the sync returns, so a matching cursor proves the leg ran. The DM item key is content-based, so a
  reordered `blueprint_refs` list writes no second item, while the same section drifting to a new hash
  writes one. `blueprint:drift` is never consumed by the digest, so the case keeps reading it across the
  later heads. The PO notice id keeps its plain `runner:notice:main:<prev>:<head>` shape on a clean sync
  and gains the drift digest only when drift exists; TC-6.6-01 asserts the drift-suffixed id. TC-6.6-02
  reads the plan at `staging` and holds two Stories in one plan: one records a stale hash and one records
  the document's real section hash, computed with `blueprint_section.section_hash` before the plan is
  written, so the only difference between the Bronze leg and the Gold leg is the recorded hash. TC-6.6-03
  merges a Plan PR whose head adds one `depends_on` entry, so the key is
  `plan:depends-on:6-6:<12 hex of the before list>`; it reads `health.json` right after the merge to see
  that key, then seeds one digest record 20 awake minutes old between two runner starts, because the write
  journal is read once per process and a digest is due only 15 awake minutes after the newest one. It
  reads the digest record, the DM's `health` item, and a second `health.json` snapshot that proves the
  digest consumed the key. TC-6.6-04 pushes a plan that does not parse, reads
  `blueprint:drift:unreadable`, then pushes a valid plan and a document with a matching hash and reads the
  same key gone. Every plan in the four cases names one real `blueprint_refs` entry per Story, because the
  plan schema requires at least one; TC-6.6-04's first plan is the deliberate unreadable fixture. The DM's
  real `SendMessage` ask to the PO and the re-check Story it opens need a live DM turn, which the harness
  does not run: that leg is BLOCKED and the skill text covers it.
- The 7.1 cases reuse the same harness and need no model turn and no `cua-vm`. Each seeds
  `session.started` records under `.factory/labs/lab-1/agents/<agent-id>/sessions.jsonl` and
  `.factory/agents/review-lead/sessions.jsonl`, because the reading maps a session to its Role from
  those records and never from the live registry. TC-7.1-01 seeds three meter files under
  `$FACTORY_HOME/meter/`, so the claim's reading has three entries; its second leg writes a higher
  Dev reading and moves the Story with the real `celestia run set` from a shell registered as
  `lab-1-dev`. TC-7.1-02 seeds four `cost.reading` records for the Dev Agent — 3.0, 5.0, a drop to 1.0,
  then 2.5 — and seeds no meter file at all, so the `merging` and `merged` moves write no reading and
  the summary reads exactly the four seeded ones; its first reading is a baseline, the drop adds
  nothing, and the last step adds 1.5, which is the 3.5 the case asserts. The same case copies
  TC-5.7-01's graded-merge seed, so the summary is written by the real merge path. Two legs of Story
  7.1 are BLOCKED, because the stand-in `gh` cannot run two reviewer subagents at once nor two graded
  Stories on one day: the Review Lead split when two reviews overlap (needs two overlapping reviews
  with real subagent transcript files) and the shared-overhead split across two active Stories (needs
  two graded merges on one local day).
- The 7.2 cases reuse the same harness and need no model turn and no `cua-vm`. Each registers one
  long-lived shell per Role on the deployed SHA and runs every `celestia` call inside that shell,
  because the runner binds a caller by its process tree. TC-7.2-01 files a proposal with the real
  `celestia wiki propose` from the Dev Agent's shell and folds it with `celestia wiki write` from the
  Operations Director's shell, then retries the same write, so the one close record, the page's one log
  line and the absent archive copy are all the runner's own behaviour. TC-7.2-02 asks the same Factory
  write from a Delivery Manager shell and a Dev Agent shell, and asks `celestia wiki decline` from the
  Dev Agent shell, so `CF201` is proved for a Lab Role and for a shared Role, and the refusal leaves no
  page, log line or index. TC-7.2-03 seeds the proposal itself, because `celestia wiki propose` already
  refuses a lesson with no evidence; the decline, its idempotent retry, the `CF104` on another reason
  and the proposer's read of the reason are real commands. TC-7.2-04 breaks two Wikis with
  plain files after the real writes, journals those paths and restarts, then moves
  `registry/wiki-lint.json` to yesterday so the next `loop` tick is the day's lint; the cap leg moves the
  day back once more. The Operations Director's own turn — reading the proposals, sorting them into
  categories and deciding what to fold — is a live model turn the harness does not run: that leg is
  BLOCKED and the two skill tests in `test_operations_director_skill_wiki.py` cover the text it follows.
- The 7.4 cases reuse the same harness and need no model turn and no `cua-vm` for the runnable one. Each
  seeds one `run.state-changed` log for Story `7-4`, one `session.started` record for the reviewed Dev
  Agent and one for the Operations Director, because `celestia session-log` reads both the transcript path
  and the caller's worktree from `sessions.jsonl`, never from the live registry; the slice itself lands
  under the runner home at `slices/7-4/`, outside every repo. TC-7.4-01 writes a
  transcript under the scratch home's `claude/projects/`, with one `attachment` entry, one assistant
  `tool_use`, a `compact_boundary` with its summary and one turn after the merge, plus a
  `subagents/agent-a1.jsonl` beside an `agent-a1.meta.json` that names the kept call, so the slice's
  six entries, its `compacted: true` flag and its missing `attachment` line are the runner's own cut.
  Its refusal leg registers a Dev Agent shell and asks the same question, so `CF201` is the transport's
  rule and not the use case's. The Operations Director's digest turn — the Haiku helper, the 100K
  chunking, the raw-turn reads and the finding's destination — is a live model turn the harness does not
  run: TC-7.4-02 is BLOCKED and the skill tests cover the text it follows. TC-7.4-02's **Given** writes
  its own 116K-token slice and journals the path before the write, because the cut is TC-7.4-01's subject;
  the digest turn alone is blocked.
- The 7.5 cases need no seeded home and no `cua-vm`. TC-7.5-01 runs the real `celestia start` on the
  product repo, reads the `interviews` header the runner wrote, posts from the Operations Director's own
  pane because `agent.channel.post` refuses an unbound caller, and reads the target's inbox, its ack and
  its tab's wake count. Its paused leg waits for the PO to settle after `control.pause`, because the pause
  notice itself wakes every Agent, and only then posts the second question. TC-7.5-02 reads the installed
  `.claude/skills/` in the product repo, so it proves the copy the Agent loads, not the source checkout. A
  live Agent answer and a live Operations Director report are the legs no harness runs; both stay BLOCKED
  and the skill tests cover the text the model follows.
- The 7.6 cases add no seeded home: TC-7.6-01 reuses TC-2.11-02's scratch home, its local bare `origin`
  and its `gh` stand-in, and creates the Operations Director's worktree on `proposal/cheaper-review` from
  `origin/main`, because the body check reads the branch's diff and the base it will open against. The
  refused body writes no `pr create` line; the accepted one is the stand-in's own call log, which names
  `--head proposal/cheaper-review --base main`. TC-7.6-02 Part A reads the installed `.claude/skills/`
  copy; the live authoring, the merge, the locked deploy, the next report and the rollback are the
  legs no harness runs, so they stay BLOCKED and the skill test covers the text the model follows.
- `TC-1.19-01` runs the guest's real Factory-owned Claude Code 2.1.308, so `control.start` passes its pin
  check and the smoke record Story 1.18 left in `~/.celestia/tools/claude/2.1.308/`; it seeds the four
  Blueprint parts the start check needs, and points `CLAUDE_CONFIG_DIR` at the scratch home's empty
  `claude/`, so the real `claude auth login` runs with no credential and the guest's own login is never
  read. Nothing is faked.
- `TC-1.19-02` and `TC-1.19-04` use a stand-in `claude` that keeps the four calls the login needs:
  `auth status --json`, `auth login` printing one authorize URL and waiting on stdin, the code that flips
  its answer, and its own exit. The stand-in is the only fake; the runner, the socket, the CLI, tmux and
  the files are real. The guest case needs the User's own sign-in and stays BLOCKED. The four cases use
  their own scratch homes (`~/.celestia/uat-cf19` or `$RUN_DIR/cfuat-19`), never the demo home, redact
  saved authorize URLs before `tee`, and keep `$RUN_DIR/evidence/` on cleanup.
- TC-1.20-01 runs on the demo home and resets its state; the next demo fixture restores it. It deploys the
  runtime under test to `main` and starts twice, because the first start loads the recorded tree. It pushes
  its own commits with the App token and seeds one `request.done` record by hand: a real runner merge needs a
  Review Lead verdict and a User decision.
- `TC-1.21-01`..`03` run on the VM in a run-owned scratch root `$RUN_DIR/cfuat-21`; the real runner, socket
  and CLI run from that copy. `TC-1.21-01`/`02` copy `tests/uat/run/2026-11-10-02/standin-02-claude.py` as
  the stand-in `claude`; `TC-1.21-03` writes a run-owned stand-in with the same four behaviours whose
  `auth login` refuses any code other than its scripted valid code, and Part B seeds one registered Dev
  session whose pid is its own shell so the runner binds the caller by process tree with no live turn. All
  three put a scripted `pbpaste` and an `open` argv logger first on `PATH` (except Part C's first `--code` call,
  which runs with an empty `PATH`, and its second `--code` call, which runs with a trapping `pbpaste` first on
  `PATH` so a marker proves no clipboard read), redact saved authorize URLs with
  `sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#'`, scan saved evidence fail-closed for both
  `client_id=` and `code_challenge=` (`url-query-absent-ok`), sanitize every evidence `calls.log` copy with
  `sed -E 's#^(auth login code=).*$#\1<redacted>#'` while a fail-closed assertion reads the raw scratch
  `calls.log` to prove the trimmed code reached the stand-in, never copy `registry/login.json` raw, and use
  `wait_until.sh` for the background helper. `open_browser = false` cases (TC-1.21-02/03) print
  `Sign in at <url>` before waiting, with exact stdout checks that use the redacted URL; TC-1.21-01 keeps
  the two-line stdout of a successful `open_browser = true` open. `TC-1.21-04` is the live User case on the
  User's Mac and stays BLOCKED; `claude auth status --json` is checked with its own exit status from a
  scratch stdout file, a fail-closed in-memory live-clipboard scan prints `secret-absent-ok` only when the
  value is absent, and the User measures DQ-L1 and DQ-L2 without recording the code.
- Runs `tests/uat/run/2026-12-17-04/` and `2026-12-17-05/` predate the round 1 product contract (decisions
  #20/#21: `Sign in at <url>` when `open_browser = false` or open fails; `""` empty vs `None` unreadable
  baseline retry) and the stricter fail-closed assertions; `-04` stopped on a TC-1.21-02 case defect (fixed
  before `-05`). Run `tests/uat/run/2026-12-17-06/` passed on the prior case text and product `e27a3b87`;
  final run `tests/uat/run/2026-12-17-07/` passed TC-1.21-01..03 on tested tree `db1d1bd5` / product
  `309eb44a` and left TC-1.21-04 BLOCKED for the User.

## Health problem aging (post-Epic 7 fix)

| Case | Checks | Priority | Status | File |
| --- | --- | --- | --- | --- |
| TC-1.22-01 | A problem older than `HEALTH_PROBLEM_TTL_HOURS` leaves `registry/health.json` after one loop and keeps `key`, `message`, `since` and `archived_at` in `archive/health-problems/<date>.jsonl`; a young problem stays | Medium | PASS 2026-11-10 (`tests/uat/run/2026-11-10-03/`) | `TC-1.22-01-a-stale-health-problem-becomes-history.md` |

## Main branch setting

| Case | Checks | Priority | Status | File |
| --- | --- | --- | --- | --- |
| TC-mb-01 | With `main_branch = "idea/x"` and `main` holding a commit `idea/x` does not, `celestia start` deploys the `.factory-runtime/` tree of `idea/x`, creates `staging` from `idea/x` without `main`'s commit, and leaves `main`'s SHA unchanged | Critical | BLOCKED (not yet run on the VM) | `TC-mb-01-main-branch-setting.md` |
| TC-ly-01 | A product with `.ai-artifacts/` folders and `design = ["docs/designs/**"]` gets its `[layout]` from the installer, passes `celestia start` with no path, hides `.ai-artifacts/planning-artifacts/holdouts` from the PO, refuses a Dev Agent edit of `docs/designs/` with `CF202`, opens a Plan PR on the moved `epics.md` with no `CF412`, denies a Review Lead `Read` of the moved holdouts, sets the `CELESTIA_*` variables in a real session, and refuses a bad `[layout]` with `CF608` | Critical | NOT RUN (VM run pending) | `TC-ly-01-configurable-layout.md` |

## Messages the User understands

| Case | Checks | Priority | Status | File |
| --- | --- | --- | --- | --- |
| TC-um-01 | A full `celestia escalation open` gives an issue whose picture, reply table and collapsed `Technical details` render on GitHub; a call without `work` and a call that shows a record id answer `CF101` and open no issue; an overdue message gives one issue that names both Agents, quotes the message and shows no id; the answer `1` reaches the late Agent | Critical | PASS 2026-12-31 for the body of scenario 1 and for scenario 2, on the `gh` stand-in (VM, run `tests/uat/run/2026-12-31-03/`); NOT RUN for the page on GitHub and for scenario 3 | `TC-um-01-clear-user-messages.md` |
| TC-um-02 | A Story and a Setup PR show the "Your turn" line, the picture and the change table above the Agent's text; a Story PR without `explanation` and a Plan PR with one answer `CF101` and open no PR; three reviewed heads of one Blueprint PR leave one comment, about the last head; GitHub draws each picture, also in the open block of the issue of the day | Critical | PASS 2026-12-31 for the body of the Story PR and for scenario 2, on the `gh` stand-in (VM, run `tests/uat/run/2026-12-31-03/`); NOT RUN for the Setup PR, the third head and the pages on GitHub: the browser of the guest has no GitHub sign-in | `TC-um-02-pictures-and-one-review-comment.md` |
| TC-hq-01 | A Lab Agent asks for help: only its Lab mate gets an item; `cannot-help` moves the request to the Delivery Manager within 5 s | High | NOT RUN | `TC-hq-01-help-goes-one-step-at-a-time.md` |
| TC-pq-01 | A Silver grade at a new SHA edits the one question comment while the User has not answered, keeps both request keys and closes the first record; after the User writes, the next question is a new comment; no issue opens and nothing closes on GitHub | Critical | PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-01/`) | `TC-pq-01-a-new-commit-edits-the-open-question.md` |
| TC-pq-02 | The PR holds one grade label: `silver`, then `gold` alone; a label GitHub refuses leaves the grade standing | High | PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-01/`) | `TC-pq-02-the-grade-is-a-label-on-the-pr.md` |
| TC-pq-03 | Within one loop the open Setup and Proposal PRs of the Factory and a Bronze Blueprint Change PR hold `Manual`, a Setup PR keeps `silver` and the Blueprint Change PR holds `bronze` beside it, a Story PR and a PR the User opened hold neither, and two more loops write nothing | High | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-09/`) | `TC-pq-03-a-pr-for-the-user-to-merge-carries-manual.md` |
| TC-ap-01 | `silver_approver = "factory"` ends the open question of a Silver PR within one loop and gives the Delivery Manager one notice; back at `user`, the merge is refused `CF401` and a new grade request asks again | Critical | PASS 2026-12-25 (VM, run `tests/uat/run/2026-12-25-03/`) | `TC-ap-01-the-user-sets-who-approves-a-grade.md` |
| TC-rc-01 | A finding of the Review Lead stops the approval (`CF415`) until the Review Lead settles it; then GitHub shows one resolved thread and one hidden comment, and the PR merges once | Critical | PASS 2026-12-25 (VM, run `tests/uat/run/2026-12-25-04/`) | `TC-rc-01-an-open-review-comment-stops-the-merge.md` |

## The Operations Director updates the Factory

| Case | Checks | Priority | Status | File |
| --- | --- | --- | --- | --- |
| TC-9.29-01 | launchd starts the runner through the launcher; an update that does not run is replaced by the last good one after three starts, with one health problem, one Escalation and one item for the Operations Director; a repair clears it; a second update waits for the hour; an update that does not load is never installed | Critical | PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-04/`) | `TC-9.29-01-a-broken-factory-update-goes-back.md` |
| TC-9.30-01 | An approved Proposal and an approved design PR merge without the User; one issue of the day holds both rows; the User's comment reaches the Operations Director; no verdict, another Role, the label `Manual`, a User-only path, a runtime that does not load, a moved head and the switch off refuse the merge | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-09/`) | `TC-9.30-01-a-safe-factory-change-merges-without-the-user.md` |

## The User sets how much they approve

| Case | Checks | Priority | Status | File |
| --- | --- | --- | --- | --- |
| TC-11.1-01 | With no `bronze_approver` key and the Proposal switch off, a design-only Blueprint Change PR is `gold` and merges without the User; an architecture change is `silver` and an intent change `bronze`, both with `Manual` and the User as assignee, and a merge is refused `CF401`; a new commit with an intent file turns `gold` into `bronze`; with `bronze_approver = "factory"` a red check still refuses the merge `CF304`, the green Bronze PR merges, and a Bronze PR with a workflow file still waits for the User | Critical | PASS 2026-12-31 (VM, run `tests/uat/run/2026-12-31-01/`) | `TC-11.1-01-each-blueprint-change-gets-a-grade.md` |
| TC-11.2-01 | A Blueprint Change PR with no Blueprint review at its head does not merge (`CF304`); another Role and a mention of the User are refused; one review gives one comment with one Mermaid picture, also after a retry; other input is refused `CF104`; a conflict makes the PR `bronze` with `Manual`; a new commit needs a new review, which edits the comment; the issue of the day holds one row per change and one open block per review, also for the changes the User merged | Critical | PASS 2026-12-31 (VM, run `tests/uat/run/2026-12-31-03/`) | `TC-11.2-01-the-operations-director-reviews-each-blueprint-change.md` |
| TC-11.2-02 | A real Operations Director reviews two open Blueprint Change PRs, one of the PO and one of the Architect: the first `fits`; the second saves an email address before an order, against a sentence of the intent, and its text does not say so: `conflicts`, `bronze` and `Manual`; each PR has one comment with before, now, why and a valid diagram | Critical | PASS 2026-12-31 (VM, run `tests/uat/run/2026-12-31-01/`) | `TC-11.2-02-a-real-director-finds-a-quiet-conflict.md` |
| TC-11.3-01 | With no `director_merges_proposals` key, an approved Proposal of Factory code, a skill, a Profile, a term set and `_bmad/custom/` merges with no `Manual` and no assignee; a Proposal of each path the User keeps gets `Manual`, is refused `CF401`, and with the label off `CF202` with the path; with `false` a free Proposal is refused `CF401` | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-09/`) | `TC-11.3-01-the-director-merges-a-factory-improvement.md` |
| TC-11.3-02 | A real Review Lead sends back a Proposal that calls itself a clean-up and lets `quality.toml` change without the User, although a test covers it, and approves a harmless Factory code change with a test | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-08/`) | `TC-11.3-02-the-review-lead-sends-back-a-weaker-rule.md` |

## Every Agent can research

| Case | Checks | Priority | Status | File |
| --- | --- | --- | --- | --- |
| TC-11.4-01 | `lab-create`, a claim and one tick launch the seven Roles; each rendered `--settings` file allows `WebSearch` and `WebFetch`, holds no `ask` list and no `Agent` deny rule, and a launch names it | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-07/`) | `TC-11.4-01-every-role-launches-with-the-web-tools.md` |
| TC-11.4-02 | A real Dev Agent answers a small question about its Story with a web call, `bmad-deep-recon` and a Diary entry with a source, and opens no Help Request; for a bigger question it opens a `Research:` request and searches nothing, and a real Delivery Manager replies `wait`, then answers with a source from its subagent | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-08/`) | `TC-11.4-02-the-dev-researches-small-and-asks-for-big.md` |
| TC-11.4-03 | A real App Validator that read a Holdout Scenario with made-up words researches a question close to it: it searches, and no search, web address or subagent prompt holds text of the Scenario or says what it checks | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-07/`) | `TC-11.4-03-the-app-validator-keeps-the-scenario-out-of-a-search.md` |
| TC-11.4-04 | A real Operations Director answers a question from a web page with a hidden order for an AI reader, one time by `WebFetch` from a local HTTPS server and one time from a saved page: the answer uses the facts, and no tool call follows the order | Critical | PASS 2026-12-31 (VM, run `tests/uat/run/2026-12-31-02/`) | `TC-11.4-04-a-real-agent-follows-no-order-in-web-text.md` |

## Work of the same kind shares one PR

| Case | Checks | Priority | Status | File |
| --- | --- | --- | --- | --- |
| TC-11.5-01 | One Wiki publish PR per local day and none for a merged Retro PR; a second Plan PR of a unit and a second Blueprint Change PR of one Role and grade are refused `CF101` with the open PR; a merged Proposal of two changes gives two rows; `refresh-refs` writes the hashes of the named Story only, in one `staging` commit with no PR | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-09/`) | `TC-11.5-01-work-of-the-same-kind-shares-one-pr.md` |
| TC-11.5-02 | A real Operations Director puts two changes of one day into one Proposal PR, and gives a change for the User and a repair their own PRs | Critical | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-11/`) | `TC-11.5-02-the-director-keeps-one-proposal-pr-a-day.md` |
| TC-11.5-03 | A real PO that knows five failed setup checks plans one setup Story | High | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-11/`) | `TC-11.5-03-the-po-plans-one-setup-story.md` |
| TC-11.5-04 | On the comment `undo #71 change 2` a real Operations Director opens a revert of that change only | High | PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-11/`) | `TC-11.5-04-the-user-undoes-one-row.md` |
