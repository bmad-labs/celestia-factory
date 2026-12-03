# Demo run issues — 2026-12-03

Live court run on `factory-lab`, product `uat/celestia-factory-test`, evidence in
`tests/uat/run/2026-12-03-live/`. The run reached Plan PR #27 (merged) and Story PR #28 (open), then
stalled three times on the defects below.

Severity: **Blocker** stops the court. **High** stalls a Story or a Role. **Medium** costs a User
action or hides the truth on screen. **Low** is friction only.

## D1 — A stop notice survives a restart, so resumed Agents think they are finished

- **Severity:** Blocker
- **Symptom:** after `celestia stop` then `celestia start`, Agents boot, read a shutdown notice, run
  `final-save`, and refuse new work.
  - Neuvillette, 08:59: *"I also told them I'd already done my final save after the Factory stop
    notice, so the review may have to wait for the next Review Lead session."*
  - Keqing stayed idle from 08:40 to 09:00 with nothing to do.
- **Evidence:** each Agent inbox holds `kind: inbox.item` with
  `request_id: runner:notice:stop:<session-id>`, written `2026-12-03T08:01:27.637Z` and
  `2026-12-03T08:19:56.408Z`, for all five Roles. Files:
  `gate/state/.factory/agents/<role>/inbox.jsonl`.
- **Why it matters:** the court cannot be restarted. Every restart costs the Roles their ability to
  act, and no command clears the state.
- **Fix:** bind the notice to the session id it was written for and ignore it when the session id
  differs; or acknowledge it in a ledger that `start` reads. `start` must never deliver a notice from
  a previous run.

## D2 — One hung shell blocks an Agent forever

- **Severity:** Blocker
- **Symptom:** the Delivery Manager froze for 15 minutes with three build-results unread. Its pane
  said `1 shell still running`.
- **Evidence:** child of the DM session, PID 44186, alive 14:46 at 08:51:

  ```
  /bin/zsh -c … eval 'celestia request <<'"'"'JSON'"'"'
  {"request_id":"dm:lab-create:lab-1", …}
  JSON
  sleep 3; celestia inbox' && pwd -P >| /tmp/claude-88fc-cwd
  ```

  The request itself succeeded (`lab.created` at 08:37:47). The chain never exited. Build-result
  inbox items at 08:40:39, 08:44:02 and 08:48:07 were delivered and never read.
- **Why it matters:** a live child pins the Agent turn, so every later wake line queues behind it and
  the court silently stops. Nothing reports it as a fault.
- **Fix:** the runner must time out a step, kill its process group, and record the timeout as a
  health problem. `celestia request` and `celestia inbox` must not be chained with `;` in the Role
  skills; give the CLI `--follow` instead of a `sleep` loop.

## D3 — No preflight that the product can run the Role skills

- **Severity:** Blocker
- **Symptom:** the Dev Agent could not build. Its words:

  > *"The Skill tool returns Unknown skill: `bmad-build-auto`. The Lab 1 worktree has no
  > `bmad-build-auto` skill and no `_bmad/scripts/render_skill.py`."*

- **Evidence:** product `.claude/skills` held 0 `bmad-*` entries and only the 8 `factory-*`; `_bmad/`
  held `custom` only; `~/.claude/skills` held none; the Factory checkout held 30. The named
  fallback `bmad-build` was absent too, so the suggested fallback could not work.
- **Why it matters:** the whole build path is one missing directory away from a hard stop, and the
  failure surfaces as an Agent conversation, not as a failed install.
- **Fix:** `install-check` and `start` must verify every skill a Role skill names, including the
  fallback, and refuse with a `CF` code and one sentence. The installer must copy the BMAD skills
  into the product, or `start` must name them as a missing prerequisite.

## D4 — A Story was accepted as `in-review` with no PR

- **Severity:** High
- **Symptom:** the Dev finished and said *"Build finished in-review. Now I'm pushing the branch and
  opening the PR."* Its session ended at 08:47:08 before the push. The DM accepted the build-result
  anyway.
- **Evidence:** `session.ended` for `lab-1-dev` at `2026-12-03T08:47:08.190Z`; `git ls-remote`
  returned no `setup-readme` branch at 08:50; PR #28 opened only at `08:55:10Z`. Build-result items
  reached the DM at 08:40:39, 08:44:02, 08:48:07.
- **Why it matters:** the review gate can be asked to review a change that does not exist on the
  remote.
- **Fix:** a build-result must carry `pr` and `sha`, or be refused with a code. `in-review` must
  require a PR number.

## D5 — The Story state a Dev sets is not the state a Review Lead accepts

- **Severity:** High
- **Symptom:** Neuvillette refused the review move:

  > *"I messaged the Delivery Manager with the refusal and asked them to move the Story through
  > building and validating first."*

- **Evidence:** Review Lead pane, 08:59. The Dev had left the Story at `in-review` per its skill;
  the Review Lead requires `validating`.
- **Why it matters:** two Role skills disagree about the same state, so review cannot start without a
  third Role moving the Story.
- **Fix:** one state order in `designs/README.md`, referenced by every Role skill; a guard test that
  every Role's accepted entry state exists in that order.

## D6 — A Role waited for a request it never sent

- **Severity:** High
- **Symptom:** the DM said *"Next I wait for Keqing's validation result"* while Keqing's inbox had
  no request.
- **Evidence:** DM pane, 08:58. Keqing's last inbox item before the request was her ack at
  `08:40:36.420Z`; the validation request only arrived at `09:00:34`.
- **Why it matters:** a silent wait has no timeout and no escalation, so the court sits still with
  health `ok`.
- **Fix:** a wait must name the `request_id` it waits on; the runner must raise a health problem when
  a Role waits with no outbound request.

## D7 — The Labs status pane never updates

- **Severity:** High
- **Symptom:** the Labs tab printed `No Lab runs yet. The Delivery Manager opens one for each Story.`
  while Lab 1 had a Dev building and a Validator answering.
- **Evidence:** Labs pane 0, 08:41–09:00, while `lab.created` was recorded at `08:37:47.038Z` and
  the Dev was running `bmad-build-auto`.
- **Why it matters:** the surface the User watches says the opposite of the truth.
- **Fix:** render the pane from `labs.jsonl` on every tick, not once at attach.

## D8 — Lab panes disappear when a session ends

- **Severity:** High
- **Symptom:** the Dev pane vanished twice (08:41, 09:01) and the Labs window collapsed to the
  placeholder. The transcript survived only on disk.
- **Evidence:** `tmux list-panes -t factory:Labs` went from three panes to one; `session.ended` for
  `lab-1-dev` at 08:41:17 and 08:47:08.
- **Why it matters:** the User cannot read what happened, and a restart loses the whole Lab view.
- **Fix:** keep the pane with its final transcript, or draw a "session ended" view; `start` must
  reopen the Labs that exist in `labs.jsonl`.

## D9 — The budget meter double counts spend

- **Severity:** High
- **Symptom:** `status` reported `Budget used today: 110 %` against a 100 USD cap, and stayed at
  110 % after the cap was raised to 800 USD, which proves the sum, not the cap, is wrong.
- **Evidence:** `status --json` returned `budget_used: 1.0891`; Asmoday, 08:05: *"the budget count
  showed 110.18 USD spent against the 100 USD budget, with no Role accounting for 104.83 USD of
  it"*; the Agent panes totalled about 138 USD.
- **Why it matters:** the guard stops a court that has money left, and the number no Role can
  explain destroys trust in `status`.
- **Fix:** dedupe meter readings per session and reading id before the sum; add a fixture test where
  the same reading arrives twice.

## D10 — `stop` prints no terminal sentence and `status` answers as an error

- **Severity:** Medium
- **Symptom:** `stop` printed only the budget lines; `status` afterwards printed
  `The Factory runner is not running; run the command again in a minute`.
- **Evidence:** `/tmp/finalstop.sh` output at 09:07; the earlier demo lost the stop sentence at 89 s
  and finished at 195 s.
- **Why it matters:** a stopped Factory reads as a broken command.
- **Fix:** `stop` must always print its terminal sentence; `status` must report `stopped` as a valid
  state with exit 0.

## D11 — `celestia open` fails outside a GUI-attached process, and `start` leaks `(-2740)`

- **Severity:** Medium
- **Symptom:** `start` printed its own view sentence with an AppleScript error inside:

  ```
  Open the Factory view with: tmux -L celestia -CC attach -d -t factory
  (29:42: syntax error: A class name can't go after this identifier. (-2740)).
  ```

  From SSH, both `-2740` and `-1728` appeared; the same call worked from a Python `osascript` run
  inside a GUI Terminal.
- **Evidence:** `start` output 07:48 and 08:53; `hang` of `tell application "iTerm2" to count windows`
  returning `-1728`.
- **Why it matters:** the view is the demo surface, and a failed open is invisible except as noise in
  another command's output.
- **Fix:** write the script to a file and run `osascript <file>`; never build it with `-e`; report a
  failed open as its own sentence with a code.

## D12 — `open` reports "already open" from a stale tmux client

- **Severity:** Medium
- **Symptom:** `The Factory view is already open in iTerm2, so nothing new was opened.` while iTerm2
  was not running and no window existed.
- **Evidence:** 08:4x, 0 iTerm2 windows in `list_windows`, one stale `-CC` tmux client.
- **Fix:** check the iTerm2 window, or the client's tty, not the client count.

## D13 — Health problems are noisy and unactionable

- **Severity:** Medium
- **Symptom:** `status` reported seven health problems, six of them
  `Story linklet.N depends_on changed from none to …`, plus
  `gh project: GraphQL: Could not resolve to a ProjectV2 with the number 1`.
- **Evidence:** `status --json` at 08:20; `work/po was not reset to origin/staging` at 08:53.
- **Why it matters:** the real problems (D2, D4) were invisible while six baseline rows shouted.
- **Fix:** diff a plan against the previous plan revision, not against `none`; treat a missing
  ProjectV2 as one onboarding item.

## D14 — Text can sit in an Agent's input and cannot be cleared

- **Severity:** Medium
- **Symptom:** Nahida's input held `delete the old plan branches` through `C-u` and `Escape`; the DM
  held `check the inbox for the build-result` for minutes.
- **Evidence:** pane captures 08:20–08:59.
- **Why it matters:** an unsubmitted line can fire later and run a destructive command the User never
  approved.
- **Fix:** `celestia hold` should also clear queued input; the runner must never leave text in a pane
  it does not intend to submit.

## D15 — `stop` during a Lab kills Agents mid-step

- **Severity:** Medium
- **Symptom:** the earlier demo's first `stop` terminated four of five Agents at 106 % budget with no
  sentence.
- **Evidence:** `tests/uat/run/2026-12-03-review/evidence/beat5-*`.
- **Fix:** the stop sequence must wait for the step to end or record the termination per Agent.

## D16 — `start` takes the blueprint path positionally with a bare usage error

- **Severity:** Low
- **Symptom:** `celestia start` without the path prints `the following arguments are required:
  blueprint_path`.
- **Fix:** accept the current directory when it holds `.ai-aftifacts/planning-artifacts`, or print
  one sentence naming the expected path.

## D17 — After `start`, an open Lab has no App Validator

- **Severity:** Blocker
- **Symptom:** Lab 1 stayed open after `stop` and `start`, but no App Validator ran. Help requests to the
  Lab went unanswered, moved up to the stuck Delivery Manager, and ended as an Escalation.
- **Evidence:** `labs/lab-1/agents/lab-1-validator/sessions.jsonl`: `session.ended` 09:01:01, no later
  `session.started`; no process at 14:09; its inbox holds 2 unacked help items (13:36:12, 14:03:03).
  `start_factory_usecase.py:153` launches shared Agents only; the App Validator is launched only by
  `lab-create` (`execute_request_usecase.py:1615`).
- **Fix:** `start` launches the App Validator of every open Lab, as `AD-1` says for every session that is
  not live.

## D18 — A setup Story is dispatched on a `story/` branch

- **Severity:** High
- **Symptom:** the Dev built `linklet.setup-commands` (`kind: setup`) and could not push it.
  Xiangling, 14:03: *"celestia push then refused that branch (CF206), because the runner pushes only the
  Lab's own branch."*
- **Evidence:** `dispatch_story_usecase.py:223` always calls `story_branch(...)`; `:257` always records
  `"kind": "story"`. `epics.md` Story 3.8 already assumes a setup Story works on `setup/<slug>`.
- **Fix:** dispatch a `kind: setup` Story on `setup/<slug>` from `main`; its PR targets `main` (AD-23).

## Root causes

Verified on the live court at 14:00–14:12 and in the code. Detail and evidence:
`sprint-change-proposal-2026-12-03-reliability-diagnosis.md`.

| Cause | Findings |
| --- | --- |
| V1 A `celestia` call reads stdin to end of input; a heredoc command gets an open stdin that never closes | D2 |
| V2 A `busy` Agent gets no wake, and a stuck background shell keeps it `busy` | D2, D6 |
| V3 `start` does not relaunch the App Validator of an open Lab | D5, D6, D17 |
| V4 The runner stops the Dev at `in-review` before the push, and wakes only the DM | D4, D5, D6 |
| V5 Dispatch ignores `kind: setup` | D18 |
| V6 No BMAD skills in the product, and no rule names who installs them | D3 |
| V7 A first-seen session starts at baseline $0, so old meter files count as today (104.83 USD) | D9 |
| V8 The placeholder pane id lives in CLI process memory, out of the runner's reach | D7 |

Two Agent panes held typed lines that were never sent (`❯ go ahead`, `❯ Push the story branch and open the
setup PR`). The demo driver typed without `Enter`; this is not a Factory defect.

## Reliability order

1. **D1, D2** — the court must restart and an Agent turn must never be pinned. No demo is repeatable
   until both are fixed.
2. **D4, D5, D6** — the build-to-review handoff must be provable: a PR and a SHA in the result, one
   state order, a wait tied to a request.
3. **D3** — the install must refuse before a Role discovers a missing skill.
4. **D7, D8, D9** — the screen and the budget must tell the truth.
5. **D10–D16** — friction.

## What the run did prove

- Plan flow works end to end: PO question, User `yes`, Plan PR #27, Decision Record `c1a33ef`,
  squash merge at `750ac3f`.
- Lab flow works up to the build: Domain opened as `Liyue Harbor`, Story claimed, Dev and Validator
  named, Dev wrote Implementation Notes `8719c41`, the README `7748137`, and the `in-review` handoff
  `7f60bae`.
- Story PR #28 exists with that work, still open at `7f60bae1520ad10aca2e3c509aa3dee4583c0405`.

## Journey run findings

A real run of UJ-1 to UJ-4 on 2026-12-03 found 26 more defects (J1-J26) and refined V1 (any `<` in a
command). Evidence: `tests/uat/run/2026-12-03-journey/findings.md`; routing:
`specs/spec-factory-reliability/issue-map.md`; decisions:
`planning-artifacts/sprint-change-proposal-2026-12-04-journey-findings.md`.
