# Finding map

Each finding from `demo-issues-2026-12-03.md` names the capability that closes it and the verified cause
(V1–V8, `sprint-change-proposal-2026-12-03-reliability-diagnosis.md`). Severity and evidence stay in the
findings document; this table only routes work.

| Finding | Severity | Capability | What closes it |
| --- | --- | --- | --- |
| D1 stop notice survives a restart | Blocker | CAP-1 | `celestia inbox` hides and acks a shutdown notice older than the session's latest start |
| D2 hung shell pins an Agent turn | Blocker | CAP-2, CAP-5 | The CLI never blocks on stdin (V1); a busy Agent with no progress is one health problem (V2) |
| D3 no preflight for named skills | Blocker | CAP-6 | `install-check` and `start` refuse, naming the skill, the path and the BMAD install command (V6) |
| D4 `in-review` with no PR | High | CAP-3 | No build-result and no Dev session stop until the remote PR holds `HEAD` (V4) |
| D5 `in-review` vs `validating` | High | CAP-3, CAP-1 | The runner wakes the App Validator (V4); `start` relaunches it for every open Lab (V3) |
| D6 wait with no request | High | CAP-5 | Work for an absent or stuck Agent is one health problem (V2, V3) |
| D7 Labs pane never updates | High | CAP-7 | The runner finds the placeholder by its pane option and kills it (V8) |
| D8 Lab panes vanish | High | CAP-7 | An ended session keeps its pane with an end line; `lab-destroy` closes it (RD-5) |
| D9 budget double count | High | CAP-7 | A first-seen reading older than the current day counts $0 today (V7, RD-3) |
| D10 `stop` and `status` answers | Medium | CAP-8 | Terminal sentence; `stopped` is a state |
| D11 `open` fails off-GUI, `(-2740)` leak | Medium | CAP-8 | Script from a file; failures carry a `CF` code |
| D12 stale "already open" | Medium | CAP-8 | Check the iTerm2 window, not the tmux client |
| D13 noisy health rows | Medium | CAP-9 | Diff against the previous plan revision |
| D14 unclearable queued input | Medium | CAP-9 | A command cancels queued input |
| D15 `stop` kills mid-step silently | Medium | CAP-9 | `stop` names each terminated Agent |
| D16 `start` needs a positional path | Low | — | Dropped: the positional path is the intended interface (`intent.md`, C5) |
| D17 no App Validator after `start` | Blocker | CAP-1 | `start` relaunches the App Validator of every open Lab (V3) |
| D18 setup Story on a `story/` branch | High | CAP-4 | Dispatch puts a `kind: setup` Story on `setup/<slug>` from `main` (V5) |
| D19 status line hides Role, model, effort and subagents (User request, 2026-12-03) | Medium | CAP-7 | The status line names the Role, the model and effort, and the number of running subagents |
| D20 names carry no pronouns (User request, 2026-12-03) | Medium | CAP-10 | Each Term Set name and each generated Lab member has pronouns that every Agent reads and uses |
| J1 board owner fixed to the User's account | Medium | CAP-4 note, RD-7 | A `board_owner` setting names the user or the org |
| J2 `gh run list` blocked | Low | CAP-14 | `gh run` reads are reads |
| J3 heredoc apostrophe refused as a `gh` write | High | CAP-14 | Heredoc bodies are data; an unparsable command gets its own refusal |
| J4 outside-worktree write called Protected | Low | CAP-14 | The refusal says "outside your worktree" |
| J5 User reply arrives without the User's words | High | CAP-11 | `inbox.item.text` carries the User's words |
| J6 Agent asks in its pane and waits | High | CAP-11, CAP-5 | `AskUserQuestion` denied `CF208`; a `waiting` Agent is a health problem |
| J7 runner runs from the User's checkout | Medium | CAP-13 | The launchd job names the deployed runtime from the first `start` |
| J8 PO split question only in its pane | High | CAP-11, RD-6 | The question goes in a draft Plan PR assigned to the User |
| J9 DM skill "one or two Labs" against AD-1 | Low | RD-9 | One Lab per work unit; the DM skill changes |
| J10 `sync-staging` not built | Low | CAP-4 | The request is built |
| J11 turn end judged as build end | Blocker | CAP-3 | A result only from `in-review` with its PR, or `blocked` |
| J12 `story-end` recorded as `window-closed` | Low | CAP-3 | The record keeps the stop's reason |
| J13 setup PR carries the `staging` state | High | CAP-4 | A setup PR carries product files only |
| J14 setup merge breaks the sync silently | Blocker | CAP-4 | No Ticket Tree file on `main`; a refused sync opens an Escalation |
| J15 nobody asks for a Plan PR review | High | CAP-5 | The PO asks the Review Lead itself |
| J16 uncovered Story cannot pass review | Blocker | CAP-12 | Criterion records count |
| J17 runner refuses `criterion` | Blocker | CAP-12 | The request reads `criterion` |
| J18 exclude pathspec marks `holdout_read` | Medium | CAP-1 | An exclude pathspec is no read |
| J19 PR-only Dev session tells nobody | High | CAP-3, CAP-5 | Ring on the PR for a known head; Lab contacts at `lab-create`; no timed rechecks |
| J20 saved Dev session never ends | High | CAP-3 | `final-save` with no stop in progress ends `story-end` |
| J21 quality value read from a stderr warning | Blocker | CAP-12 | Values from stdout only |
| J22 CI failure text reaches no Agent | High | CAP-12 | The `CF304` refusal and an inbox item carry it |
| J23 planned dependency flagged unplanned | High | CAP-12, RD-8 | Only a package outside the Story's `dependencies` list is flagged |
| J24 Silver Escalation without code or advice | Medium | CAP-11 | Flags quote their code; a real recommendation |
| J25 quick-flow Retro PR can never merge | High | CAP-12 | Refuse only a real deletion of `sprint-status.yaml` |
| J26 runner fix never reaches the runner | High | CAP-13 | The runner restarts itself after a deploy |

## Evidence anchors

Paths are in `$FACTORY_HOME` on `factory-lab` unless stated.

- D1: `gate/state/.factory/agents/review-lead/inbox.jsonl`: notice for session `96ba0635` written
  08:19:56, acked 08:31:56 by the next session `be5822cb` at boot.
- D2: DM child PID 3445 `cli_app.py run set … --to claimed`, fd 0 a unix socket to the DM `claude`
  (PID 1263), alive 35 minutes at 14:03; DM `busy` at 14:09 with 3 unacked items.
- D3: product `.claude/skills` held 0 `bmad-*`; `_bmad/` held `custom` only; Dev said
  `Unknown skill: bmad-build-auto`.
- D4: `session.ended` for `lab-1-dev` 08:47:08; PR #28 opened 08:55:10.
- D5: Review Lead pane 08:59, refusal quoted in the findings document.
- D6: Keqing inbox silent 08:40:36 to 09:00:34.
- D7: Labs pane `%5` prints the placeholder while `%6` is the Dev Agent.
- D8: `tmux list-panes -t factory:Labs` went from three panes to one at 08:41 and 09:01.
- D9: `meter.before-demo-2026-12-03`: readings written before 2026-12-03 total 104.83 USD.
- D11: `start` output `(29:42: syntax error: A class name can't go after this identifier. (-2740))`.
- D14: Nahida input `delete the old plan branches`, survived `C-u` and `Escape`.
- D17: `labs/lab-1/agents/lab-1-validator/sessions.jsonl`: ended 09:01:01, no later start; 2 unacked
  help items.
- D18: Dev pane 14:03, `celestia push then refused that branch (CF206)`.
- D19: today's line is `<display name> · $<cost> · ctx <used %> · 5h <used %>`
  (`05-claude-code-integration/status-line.md:11`). In the 2026-12-03 journey a Dev Agent built through a
  background subagent while its pane looked idle (finding J11), so the User could not tell work from a
  wait.
- D20: `runtime/config/term-sets/teyvat.toml` `[names]` maps each Role to a name only
  (`review-lead = "Neuvillette"`), and `lab_naming_prompt` asks for names only. In the 2026-12-03 journey
  the operator's own nudge to the Delivery Manager called Neuvillette "she"; the Term Set gave no value to
  check against.

- J1-J26: `tests/uat/run/2026-12-03-journey/findings.md` (evidence per finding) and `summary.md`.

## Journey re-run 2026-12-06 (R1-R25)

Evidence per finding: `tests/uat/run/2026-12-06-03/findings.md`. R20 is not used.

| Finding | Severity | Capability | What closes it |
| --- | --- | --- | --- |
| R1 `board_owner` never built | High | CAP-17 | `board_owner` setting and the org board lookup (RD-7) |
| R2 start message grammar | Low | CAP-18 | Text fix |
| R3 runner finishes an old stop at boot | Low | — | No change: correct behaviour |
| R4 guard refuses the session scratchpad | Low | CAP-18 | Allow the session's own scratchpad folder |
| R5 empty Gaps heading in the Plan PR | Low | CAP-18 | PO template fix |
| R6 second claim while the Dev is live | Medium | CAP-16 | DM claims only into an idle Lab; dispatch checks first |
| R7 setup worktree has no unit SPEC.md | Medium | CAP-16 | Copy it untracked |
| R8 nobody tells the User a Setup PR is ready | High | CAP-15 | Assign the User and post one comment |
| R9 `Co-Authored-By` in product commits | Low | CAP-18 | Role settings drop the trailer |
| R10 nobody asks the Review Lead | Blocker | CAP-15 | `review-request` item from the runner (RD-10) |
| R11 refused dispatch leaves a branch | Blocker | CAP-16 | Check the Dev first; remove what a failed launch made |
| R12 digest misses stalled Stories | High | CAP-15 | Three stall checks with the Story id |
| R13 board sync after "no board" | Low | CAP-17 | `board_project_number = 0` (RD-13) |
| R14 merged setup Story stays parked | Blocker | CAP-16 | Sync writes `merged`; merge request accepts `setup/` |
| R14b Escalation about merged PRs | Medium | CAP-17 | Read the PR before escalating |
| R15 duplication check scans tool folders | High | CAP-18 | Preset ignore list |
| R16 Silver Escalation names no package | High | CAP-17 | Name packages; PO lists `dependencies` |
| R17 plan-only commits force a rebase | High | CAP-18 | Ticket Tree commits keep the grade (RD-12) |
| R18 second User reply lost | Blocker | CAP-17 | Watch until the issue closes |
| R19 review result not stable | High | CAP-18 | Reviewer gets the plan entry |
| R21 fix-loop head never read | Blocker | CAP-15 | Reader reads `claimed` with a live Dev |
| R22 one Silver question per SHA | High | CAP-17 | One Escalation per PR, closed on merge |
| R23 result read between the override's two commits | Low | CAP-18 | A `done` spec with a live Dev writes nothing |
| R24 no Release report | Blocker | CAP-16 | Release on all features merged (RD-11) |
| R25 `celestia push` cannot force | Low | — | Deferred |

## No silent stop (2026-12-06 research)

Evidence: `.ai-aftifacts/planning-artifacts/research/technical-reliable-agent-handoffs-2026-12-06/research.md`.

| Finding | Severity | Capability | What closes it |
| --- | --- | --- | --- |
| A turn ends with no next step (R10, R21, J19, J20) | Blocker | CAP-19, CAP-20 | The Stop contract asks for an outcome; the obligation sweep rings, then shows the miss |
| An Agent asks the User in its pane (J6, J8) | Blocker | CAP-19 | `--disallowedTools AskUserQuestion`; the Stop contract catches a plain-text question |
| Static routing cannot follow what an Agent learned | High | AD-26 | Agents choose the next step; RD-10 replaced |

