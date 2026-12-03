---
title: Sprint change proposal — reliability spec, corrected by root-cause diagnosis
date: 2026-12-03
trigger: spec-factory-reliability review against the live court on factory-lab
mode: batch
status: approved
approved_by: User, 2026-12-03, option 1 (apply all; the demo operator installs BMAD in the scratch repo)
---

# Sprint change proposal — reliability spec corrected by diagnosis

## 1. Issue summary

The User asked whether `spec-factory-reliability` fixes the demo failures: Agents hang, messages do not
arrive, Agents do not receive work. The spec was checked against the code and against the live court on
`factory-lab` (runner started 2026-12-03 13:26 UTC, still running at 14:12).

Result: the spec routes every symptom, but four capabilities name the wrong cause, and four causes are
missing. A fix built from the earlier spec passes its own tests and leaves the court stuck.

### Verified causes

Each cause has direct evidence. Paths on the guest are under
`~/.celestia/bmad-labs-celestia-factory-test/`.

| # | Cause | Evidence |
| --- | --- | --- |
| V1 | A `celestia` call reads stdin to end of input. Claude Code gives a command that holds a heredoc an open unix socket as stdin, which never closes. Every later `celestia` call in that command that has no input of its own waits forever. | `shared/transports/cli/agent_command.py:59` `text = source.read().strip()`. Host test: plain command stdin is `/dev/null`; heredoc command stdin is a unix socket. Guest PID 3445 `cli_app.py run set … --to claimed`, alive 35 min, fd 0 = socket to the DM `claude` PID 1263, no connection to `runner.sock`. Same shape as D2 at 08:37: `celestia request <<JSON … sleep 3; celestia inbox`. |
| V2 | A session with a stuck background shell stays `busy`. The wake handler treats `busy` as proof of a landed wake and sends nothing, so its inbox is never rung. | `wake_agent_handler.py:101` `if status == SessionStatus.BUSY: return self._done(...)`. DM turn ended 14:00:01 (`stop_hook_summary`); `claude agents --json` reports the DM `busy` at 14:09; the DM inbox holds 3 unacked items from 14:03, 14:04, 14:08. |
| V3 | `start` launches the shared Agents only. The App Validator of an open Lab is launched only by `lab-create`. After `stop` and `start`, an open Lab has no App Validator. | `start_factory_usecase.py:153` `_launch_shared_agents`; `execute_request_usecase.py:1615` `_ensure_validator` (lab-create replay only). `lab-1-validator` `session.ended` 09:01:01, no later `session.started`; no process; 2 unacked help items in its inbox. |
| V4 | The runner reads the build at the end of every Dev turn. When the spec says `in-review` it writes the result and stops the Dev session at once, before the skill's push and PR. It wakes the DM only, never the App Validator. | `read_build_result_usecase.py:104-106` `StopSessionCommand(session.agent_id, STORY_END)`; `_ring` at `:257-273` wakes `DM` only. D4: `session.ended` 08:47:08, PR #28 at 08:55:10. |
| V5 | Dispatch always builds a `story/<id>-<slug>` worktree with `kind: story`. A `kind: setup` Story cannot work on `setup/<slug>` and cannot push its Protected config. | `dispatch_story_usecase.py:223` `story_branch(...)`, `:257` `"kind": "story"`. Dev pane 14:03: `celestia push then refused that branch (CF206)`. `epics.md` Story 3.8 already assumes a `setup/<slug>` worktree. |
| V6 | The product repo has no BMAD skills, and no design names who installs them. | D3 evidence. `installer/install.mjs:17` copies only `bmad-custom` → `_bmad/custom`. Dev help 13:36: `I cannot run bmad-build-auto`. |
| V7 | A session the runner sees for the first time starts at baseline $0, so an old meter file counts its whole lifetime cost as today. Its Role comes from the live registry, so it counts to no Role. | `sum_meters_usecase.py:162-164`. Old reading files moved to `meter.before-demo-2026-12-03`: written before 2026-12-03 = 111.03 − 6.20 = **104.83 USD**, the exact "no Role" amount in D9. After the move the day sum is 13.69 USD. |
| V8 | The CLI creates the Labs placeholder and keeps its pane id in process memory. The runner opens Lab windows in another process, whose memory is empty, so it never kills the placeholder. | `tmux_cli_api.py:130` `self._placeholders[tab] = fields[0]`; `:132-135` `_drop_placeholder`; `open_placeholder` is called from `shared/transports/cli/iterm_view.py:65` (CLI process). Guest pane `%5` still prints the placeholder while `%6` is Xiangling. |

### Corrections to the earlier diagnosis

- D2 is not "chaining with `;`". The `;` and the `sleep 3` are harmless; the heredoc in the same command
  is the cause (V1). A process-group kill after 5 minutes turns a hang into a failed call and can kill a
  real long test.
- D5 is not two skills that disagree. The Review Lead refused correctly (`CF304` design). Nobody woke the
  App Validator (V4), and after a restart no App Validator existed (V3).
- D6 is not a missing request id. The DM's wait was real; its helper was asleep (V4) or absent (V3).
- D9 is not one reading counted twice. A file per session id cannot double count; the old files did (V7).
- D7 matches the design rule; the code breaks it across processes (V8).

### Not a Factory defect

Two Agent panes hold typed lines that were never sent: Asmoday `❯ go ahead`, Xiangling
`❯ Push the story branch and open the setup PR`. The demo driver typed without `Enter`. `AGENTS.md`
already records the rule: send the text with `-l`, then a separate `Enter`.

## 2. Impact analysis

- **Epic impact:** Epic 9 only. Stories 9.1, 9.2, 9.3, 9.5, 9.6, 9.7 change; 9.4 is replaced by a setup
  branch Story; 9.8 and 9.9 stay. No earlier Epic reopens: each cause is a code deviation from an
  existing rule, except V6 and V7, which need one rule each.
- **PRD:** no change. FR-1, FR-8, FR-27, FR-34, FR-36, NFR-3 and NFR-4 already require the outcomes.
- **Spine:** one clarification in AD-13 (V7). No new decision.
- **Design package:** `configuration.md` (two timing rows), `03-ingress-api/agent-commands.md` and
  `README.md` (input rule), `04-egress-api/tmux.md` (placeholder lookup). No record schema change beyond
  the one already approved (`inbox.item.session_id`).
- **Error codes:** `CF419` is no longer needed (Story 9.3 has nothing to refuse).
- **Test bed:** the scratch repo `celestia-factory-test` needs BMAD 6.12.4 installed on `main` before the
  demo.

## 3. Recommended approach

**Direct adjustment** of Epic 9 and the spec. Effort: medium. Risk: low, because every change narrows a
fix to its verified cause and removes speculative parts (a process killer, a wait detector, a state
guard test).

Build order: 9.2 (stdin), 9.1 (restart and App Validator), 9.3 (handoff), 9.5 (no-owner health), 9.6
(BMAD), 9.4 (setup branch), 9.7, 9.8, 9.9. The first three stop every hang seen on 2026-12-03.

## 4. Detailed change proposals

### 4.1 SPEC.md

- **CAP-1:** `celestia inbox` hides a shutdown notice written before the session's latest
  `session.started` (fresh or resumed); the runner acks it; `start` relaunches the App Validator of every
  open Lab.
- **CAP-2:** renamed "A call never waits on its own input". OLD: kill a child after 5 minutes. NEW: a
  call with flags never reads stdin; a call with no flags reads stdin only when input is ready at once.
- **CAP-3:** OLD: refuse a build-result with `CF419` unless its head has an open PR. NEW: write no
  result and do not end the Dev session until the remote branch holds `HEAD` and an open PR has it;
  `blocked` after `build_pr_wait_min`; wake the DM and the App Validator.
- **CAP-4:** OLD: one Story state order guard test. NEW: "A setup Story reaches `main`".
- **CAP-5:** OLD: a wait names its request id. NEW: "No work waits on an Agent that cannot take it":
  one health problem for a run state with no live next owner, a help request to an absent Agent, or a
  `busy` Agent with unacked items and no transcript growth for `busy_no_progress_min`. Nothing killed.
- **CAP-6:** the refusal also names the BMAD-METHOD 6.12.4 install command; the Factory never installs
  BMAD.
- **CAP-7:** OLD: the same reading delivered twice leaves the sum unchanged. NEW: the placeholder is
  found by a tmux pane option across processes; a first-seen reading older than the current local day
  counts $0 today, and an unregistered session's Role comes from `sessions.jsonl`.
- **Open Questions:** add "Who installs BMAD?" (the User) and "Does the Factory kill a stuck child?"
  (no; CAP-2 removes the only unbounded wait, CAP-5 reports the rest).

### 4.2 issue-map.md

| Finding | OLD capability / fix | NEW capability / fix |
| --- | --- | --- |
| D2 | CAP-2, step timeout kills the process group | CAP-2, the CLI never blocks on stdin (V1); CAP-5 reports a busy Agent with no progress (V2) |
| D3 | CAP-6, refuse | CAP-6, refuse and name the BMAD install command (V6) |
| D4 | CAP-3, push and PR before the build-result | CAP-3, no result and no session stop until the PR holds the head (V4) |
| D5 | CAP-3, CAP-4 | CAP-3, the runner wakes the App Validator (V4); CAP-1, the App Validator returns on start (V3) |
| D6 | CAP-5, a wait names a request id | CAP-5, work addressed to an absent or stuck Agent is a health problem (V2, V3) |
| D7 | CAP-7 | CAP-7, placeholder found by pane option across processes (V8) |
| D9 | CAP-7, dedupe readings | CAP-7, a first-seen old reading counts $0 today (V7) |
| D17 (new) | — | CAP-1: after `start`, an open Lab has no App Validator (V3) |
| D18 (new) | — | CAP-4: a setup Story is dispatched on `story/` and cannot push (V5) |

### 4.3 reliability-decisions.md

- **RD-1:** OLD `step_watchdog_min` 5 (kill) and `step_kill_grace_s` 10. NEW `busy_no_progress_min` 5
  (one health problem, nothing killed), `build_pr_wait_min` 15 (then `blocked`),
  `metric_reading_stale_min` 5 unchanged.
- **RD-3:** OLD Proposed, dedupe a duplicate reading. NEW Accepted: a session first seen with a reading
  written before the current local midnight starts its baseline at that reading; one first seen with a
  reading of today starts at $0.
- **RD-4:** OLD a resumed session ignores a notice for another session id. NEW `agent.inbox` returns no
  shutdown notice older than the caller's latest `session.started` and acks it in the same call; the
  `session_id` field stays for the record.

### 4.4 Stories (`epics.md` Epic 9, `stories.yaml`, sprint status)

- **9.1** ACs: stale notice hidden and acked by start time, fresh or resumed; a notice after the start
  is honored; `start` relaunches the App Validator of every open Lab and names it.
- **9.2** retitled "A `celestia` call never waits on its own input"; ACs for flags with a silent open
  stdin, a heredoc, and no flags with no data ready; `agent-commands.md` states the rule.
- **9.3** retitled "The build-result waits for the PR and wakes the App Validator"; ACs as CAP-3.
- **9.4** replaced: "A setup Story reaches `main`"; dispatch on `setup/<slug>` from `main`, hook allows
  its globs, push accepts it, PR targets `main`; `feature` and `fix` unchanged.
- **9.5** retitled "No work waits on an Agent that cannot take it"; ACs as CAP-5.
- **9.6** AC added: the refusal names the BMAD-METHOD 6.12.4 install command.
- **9.7** budget AC replaced by the placeholder-by-option AC and the old-reading AC.
- Coverage map lines for FR-34, FR-8/FR-30 and the new 9.4 updated.
- Sprint status slugs follow the new titles; all stay `backlog`.

### 4.5 Design package

| File | OLD | NEW |
| --- | --- | --- |
| `01-project-structure/configuration.md:97-98` | Step watchdog `step_watchdog_min` kills the process group; Step kill grace `step_kill_grace_s` | Busy without progress `busy_no_progress_min` 5 min: one health problem, nothing killed. Build PR wait `build_pr_wait_min` 15 min: then the result is `blocked` |
| `03-ingress-api/agent-commands.md:12` | "Stdin wins when both are given" | "With any flag, stdin is not read. With no flag, stdin is read only when input is ready at once; an open stdin with no data is `{}`." Same rule in `README.md:132` |
| `04-egress-api/tmux.md:9` | "the placeholder pane id; the first Lab Agent kills that pane" | "`open_view` sets the pane option `@celestia-placeholder 1`; the runner finds that pane by the option and kills it when the first Lab Agent opens" |

### 4.6 Spine (`ARCHITECTURE-SPINE.md:382`, AD-13)

OLD:
> Readings are keyed by `session_id`. A new session id starts at $0. A reading that drops for the same id
> starts a new baseline and is logged.

NEW:
> Readings are keyed by `session_id`. A new session id first seen with a reading of the current day
> starts at $0; one first seen with an older reading starts its baseline at that reading. A reading that
> drops for the same id starts a new baseline and is logged.

### 4.7 Findings document

`demo-issues-2026-12-03.md` gains D17 (no App Validator after `start`) and D18 (setup Story on a
`story/` branch), and a "Root causes" section that maps V1–V8 to D1–D18.

## 5. Implementation handoff

- **Scope:** Moderate. The plan changes inside Epic 9; no Epic is added or reopened.
- **Developer (`bmad-build`):** Stories 9.1–9.9 in the build order of section 3. Each Story starts with
  the failing test its first AC names.
- **Demo operator:** installs BMAD-METHOD 6.12.4 in the scratch repo `celestia-factory-test` only, then
  runs UJ-1 to UJ-4 on `factory-lab` on the current code, works around each known defect, logs it, and
  records every new finding.

### Success criteria

- A fresh court runs plan, claim, build, validate, review and merge with no manual state edit.
- No `celestia` process lives longer than the runner answer timeout.
- After `stop` and `start`, every open Lab has its App Validator, and no Role acts on an old notice.
- `status` budget equals the sum of today's per-Role spend.
