---
title: 'Story 4.5: Read the build result and open the Story PR'
type: 'feature'
created: '2026-11-03'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '01de0302d950462575e9bc6761d0f369dbbf0506'
context:
  - '.ai-aftifacts/implementation-artifacts/epic-4-context.md'
deferred:
  - summary: >-
      A Dev Agent `Stop` that lands mid-build writes a `blocked` result, and the Dev session stays alive
      with no second turn to give it, so only a DM re-dispatch recovers the Story.
    evidence: >-
      AD-6 reads the result at every `Stop` and counts a missing flip as `blocked`
      (`ARCHITECTURE-SPINE.md:236-238`), so a turn that ends before the build does writes that record and
      rings the DM. One record per HEAD means the next turn end of that session writes nothing and sends
      no stop, and the reconcile skips the run because a result exists for its HEAD. Blocker: Story 4.8's
      replan and rescue path (`epics.md:1380-1400`), which owns the DM's send-back after a `blocked`
      result. Until it lands, the Story waits for the DM and the loop spends no second Dev session.
  - summary: >-
      A second spec file or a Ticket Tree path a Story branch already pushed to an open PR is recorded
      `blocked`, but the PR stays open: nothing closes it.
    evidence: >-
      The result read sees the commit `HEAD` names and refuses both cases, so the DM gets a reason it can
      act on (`build_result.py`), yet the remote branch and its pull request carry the offending path
      until the merge gate. Blocker: `shared/domain/apis/github_api.py` has no close-PR path, so the
      Factory cannot withdraw one; the DM's rejection of that PR is Epic 5's review.
  - summary: >-
      The saved `intent gap` patch is named by the model, so only `.patch` files move to
      `runs/<story-id>/`; a patch saved under another suffix stays in the worktree and would enter the
      Story PR.
    evidence: >-
      `.claude/skills/bmad-build-auto/step-04-review.md:120` tells the run to "save the attempted change
      as a patch file" without naming it, and the only files-only rule available is the suffix. Blocker:
      a `bmad-custom/bmad-build-auto.toml` fact that pins the patch path. Severity: low.
  - summary: >-
      `01-project-structure/modules.md:155` says `ReconcileRunsUseCase` re-dispatches a `claimed` Story
      only, while the pass keeps `building` and gates it on a build result.
    evidence: >-
      `test_reconcile_runs_usecase.py:179-201` pins both `building` rows, and Story 4.3 added them because
      the Dev boot moves the run there and a killed Dev has no `Stop` hook; the canon gives every move
      after a result to the DM (`designs/README.md:165-167`). Blocker: the design package; a
      `bmad-correct-course` clause must state the gate. Severity: low.
  - summary: >-
      `05-claude-code-integration/hooks.md:35` gives the `Stop` event to a Dev Agent session only, while
      every `--settings` template registers it and six Roles answer nothing.
    evidence: >-
      `render_settings.py` `HOOK_PINS` is what proves a template keeps a hook, so the pin sits in all
      seven; the hook reads `FACTORY_ROLE` and calls nothing for the other six, so a shared Agent's turn
      end costs one local process. Blocker: the design package; a `bmad-correct-course` clause must add
      the registration rule to the event table. Severity: low.
  - summary: >-
      `epics.md:1285-1286` says a `claimed` Story with no live Dev Agent session is re-dispatched, and the
      code also re-dispatches a `building` one that has no result for its HEAD.
    evidence: >-
      The criterion was written before Story 4.3's boot move existed, and the state's next move is the
      DM's. Blocker: the planning artifacts are read-only during build; a `bmad-correct-course` pass must
      add `building` and its result gate to the criterion. Severity: low.
  - summary: >-
      A run that ends with no commit writes a `run.build-result` whose `head` is git's null id, so the
      record names no commit.
    evidence: >-
      `P_BUILD_RESULT` needs a full SHA and a run can end with no commit, so the record keeps its shape and
      its `reason` names the missing fact. Schema-legal, one per Story, and idempotent on retry, so no
      reader trips on it today. Blocker: Epic 5's merge gate, the first reader that must handle a null
      `head`, because it grades and merges by commit.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A Lab build ends with no reader. `hook.stop` is in the catalog
(`03-ingress-api/_api.json`, `ReadBuildResultUseCase`) but no module serves it
(`runner_app.py:601-616`), no `run.build-result` writer exists, and `ReconcileRunsUseCase` re-dispatches
every `claimed` or `building` Story whose Dev Agent session is gone (`reconcile_runs_usecase.py:23`), so a
Story that finished building would be rebuilt on the next loop, because no pass can see that its build
already ended. Nothing ends the Dev Agent session at `story-end`, though its notice text exists
(`shutdown_notice.py:20-31`), and nothing checks that the flip to `in-review` really happened
(`deferred-work.md`, Story 4.4's entry).

**Approach:** Add `delivery.ReadBuildResultUseCase` behind RPC `hook.stop` and a `delivery.build-result`
loop entry. It reads only files — the spec frontmatter `status`, `git status`, `HEAD` against the claim's
`sha`, and the branch's changed paths — writes one `run.build-result`, moves the run evidence to
`runs/<story-id>/`, wakes the DM, and sends `StopSessionCommand` (`story-end`). The reconcile keeps
`(claimed, building)` and skips a `building` Story whose log already holds a `run.build-result`; the order
is fixed — the Stop hook writes the result first, a `building` run with no result and no live Dev is
dispatched again, and a `building` run with a result is left for the DM. `github_writes.OpenPrUseCase` puts
the Story id at the front of a Story PR's title and closes its body with the link to the Story's issue.

## Boundaries & Constraints

**Always:** the result comes from files, never from the model's text, `FACTORY_RESULT` included (AD-6);
`done` is never written here, and no run state moves — `reviewing` is Epic 5's (AD-11 `:342-345`); a
`blocked` result carries a `reason` an Agent can act on; run evidence leaves the worktree before the PR
exists (AD-6 `:237`); `shared/domain/` imports the standard library only; a repeat read of the same
attempt writes nothing.

**Never:** do not parse the model's text; do not write `done`, `reviewing` or `validating`; do not
re-dispatch a `done` spec or a `building` Story whose build result exists; do not let a Lab role's `Stop`
call the runner; do not add a new error code or record kind; do not read or edit the planning artifacts.

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/build_result.py` *(new)* -- the pure decision: the claim's `sha`, whether this attempt already has a result, and `blocked` versus `in-review` from five facts.
- `runtime/celestia/shared/domain/rules/story_spec.py:33-51` -- `spec_pattern` and `spec_problem`; the second-spec answer is already written there.
- `runtime/celestia/shared/files/repositories/story_spec_files.py:11-27` -- `spec_matches`, `read_spec_status`; add `spec_any_flow`, because the result read holds no plan and must find the spec of either flow.
- `runtime/celestia/shared/domain/entities/run.py:69-99` -- `Run.from_records` keeps the last `sha` a move recorded; it ignores other kinds, so a `run.build-result` line in the same log is safe.
- `runtime/celestia/shared/domain/rules/record_files.py:26-46` + `record_catalog.py:65-69` -- `record_source("run-state", story_id=…)` is `runs/<id>/state.jsonl`, which already names `run.build-result`.
- `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_BUILD_RESULT.schema.json` -- the six required fields; records are schema-checked on append (`jsonl_record_repository.py:127-133`), and a `sha` is 40 hex characters.
- `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:20-23,58-86` -- the pass, `live_dev_session`, and the paused guard to copy; `DISPATCHED_STATES` keeps both states, and the pass gains a `has_result` skip.
- `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:234-242,262-263` -- `_start` reads the claim's `sha`, and `worktrees.json.head`/`dirty` are written the same way.
- `runtime/celestia/modules/delivery/delivery_controller.py:27-29`, `delivery_module.py:11-16` -- where `hook.stop` and the `loop` entry join `agent.request`/`delivery.reconcile`.
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:183-196,719-733` -- `_outcome` dispatch by action, and `_ring`, the inbox item plus wake to copy (no `pr` action exists: `:84-86`).
- `runtime/celestia/modules/guarding/usecases/report_stop_failure_usecase.py` -- the report-only hook shape to copy: a runner that is down never blocks a turn.
- `runtime/celestia/modules/guarding/models/requests/check_tool_use_request.py:8-40` -- `FACTORY_ROLE` read from the environment, which is how the `Stop` hook learns it is a Dev Agent.
- `runtime/celestia/modules/guarding/guarding_module.py:22-28,31-51` -- `REPORT_EVENTS` (a runner-down `stop` must allow) and the controller builder.
- `runtime/celestia/apps/hook_app.py:35-51,79-102` -- `EVENTS` and `_decide`; the `stop` event is one line in each.
- `runtime/celestia/shared/domain/rules/render_settings.py:12-22` -- `HOOK_PINS`, the table every `--settings` file is checked against (`launch_session_handler.py:241`).
- `runtime/settings/dev.json:92-102` -- the `StopFailure` block is the shape the `Stop` block copies; all seven templates share it.
- `runtime/celestia/modules/sessions/usecases/stop_session_usecase.py:88-105` -- `_notify` composes its own sentence; the design's line is `shutdown_notice.py` `CAUSES`.
- `runtime/celestia/shared/domain/rules/board.py:61-72` -- `belongs_to_board`; the cache already maps a Story to its issue (`designs/06-data-modeling/board.jsonc`).
- `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:38-79` -- one `execute`, `_text`, and the lookup before the write.
- `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py:11-50` -- `story_id` is already required for `story` and `setup`.
- `runtime/celestia/apps/runner_app.py:536,553-575` -- both construction sites; `test_runner_app.py:320-346,417-437` pins the loop entry names.
- `runtime/celestia/modules/delivery/usecases/fakes.py:29-54`, `modules/publishing/usecases/fakes.py:32-125` -- `FakeRecords` and `FakeGit`; `FakeGit` gains `changed_paths`.
- `skills/factory-dev/SKILL.md` -- `## Before you code` ends at the `bmad-build-auto` run; the push and the PR come after it.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/build_result.py` -- `BuildOutcome(status, reason)`, `baseline_revision(records)` (the last move to `claimed`), `has_result(records)` (a `run.build-result` after that move), and `build_outcome(spec_status, head, baseline, changed, spec_paths, story_id)` answering `blocked` with a reason in eight cases: no HEAD; no spec at HEAD; no claim revision; no commit since the claim; the status did not flip; more than one spec file; a Ticket Tree path (`sprint-status.yaml`, `epics.md`, `epic-*-context.md`, `factory-plan.yaml`); a run evidence path (`bmad-build-auto-result-*.md`, `*.patch`); else `in-review` -- AD-6 `:236-239`, AD-23 Story row -- table test `test_build_result.py`, one row per case.
- [x] `runtime/celestia/shared/files/repositories/story_spec_files.py` -- `spec_any_flow(root, story_id)` via both `spec_pattern` calls, so the read needs no plan -- the result read holds no plan and a quick-flow Story must be found too -- `test_story_spec_files.py`.
- [x] `runtime/celestia/modules/delivery/models/responses/build_result_response.py` + `usecases/read_build_result_usecase.py` -- `execute(session_id)` for `hook.stop`: the session must be a Dev Agent's with a `building` run, else nothing and `CF207` for an unknown id; then move `bmad-build-auto-result-*.md` and `*.patch` from the worktree's implementation artifacts to `<factory_root>/runs/<story-id>/`, read the facts from the commit `HEAD` names (`GitApi.ls_tree` for the spec list and `GitApi.file_at` for each text, so an uncommitted flip stays `blocked` and a draft spec is not one the PR carries), write one `run.build-result` keyed `runner:build:<story>:<head12>` -- a run with no HEAD or no spec still writes `blocked`, with git's null SHA, `dirty: true` for the unreadable tree and the spec pattern its `reason` names -- append one `inbox.item` `build-result` to the DM and `WakeAgentCommand`, and send `StopSessionCommand(<agent>, "story-end")` for an `in-review` result only, because a `blocked` build keeps its Dev session alive for Story 4.8's send-back. `execute_loop()` does the same for every `building` run with no live Dev Agent session and no result for its HEAD, which is what puts the record before the reconcile pass reads the same log -- AD-6, `hooks.md:35`, `modules.md:154` -- `test_read_build_result_usecase.py` (hook path, loop path, evidence, repeat read, non-Dev session, unknown session, committed versus uncommitted flip, a spec deleted from the worktree, a draft spec, no HEAD, no spec).
- [x] `runtime/celestia/modules/delivery/delivery_controller.py` + `delivery_module.py` -- `hook_stop` on `hook.stop`, `loop` runs the build-result pass then the reconcile, timer entry `delivery.build-result` -- the canon method and timer (`_api.json`, `modules.md:154`) -- `test_delivery_controller.py`, `test_delivery_module.py`.
- [x] `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py` -- `DISPATCHED_STATES` keeps `(CLAIMED, BUILDING)`, and a run whose log holds a `run.build-result` for its worktree HEAD is skipped, because the next move is the DM's; a result that names an older commit is stale, so that run is dispatched again -- Story 4.3 added `building` because the Dev boot moves the run there and a killed Dev has no Stop hook, so narrowing would reopen that loss; `designs/README.md:165-167` gives every post-result move to the DM -- `test_reconcile_runs_usecase.py` (a `claimed` run with no session dispatches; a `building` run with no result and no session dispatches; a `building` run with a result for its HEAD and no session dispatches nothing; a `building` run whose result names an older HEAD dispatches again; a `building` run with no result and a live session dispatches nothing).
- [x] `runtime/celestia/modules/guarding/models/requests/report_stop_request.py` + `usecases/report_stop_usecase.py` -- a `Stop` input naming `session_id`; the report goes only when `FACTORY_ROLE` is `dev`, and a runner that is down answers allow -- `hooks.md:35` "Dev Agent sessions only" -- `test_report_stop_usecase.py`.
- [x] `runtime/celestia/modules/guarding/guarding_controller.py` + `guarding_module.py` -- `stop(...)` and the builder; `stop` joins `REPORT_EVENTS` -- a report-only hook must never block a turn (AD-9) -- `test_guarding_module.py` (a `stop` refusal answers nothing), `test_hook_app.py`.
- [x] `runtime/celestia/apps/hook_app.py` -- `STOP = "stop"` in `EVENTS` and the route in `_decide` -- `hooks.md` events table -- `test_hook_app.py` (the report on a Dev pane; silence when the runner is down).
- [x] `runtime/settings/*.json` (seven) + `shared/domain/rules/render_settings.py` -- a `Stop` block calling `celestia-hook stop`, and `("Stop", "celestia-hook stop")` in `HOOK_PINS` -- `hooks.md:35` gives the event every Role, and the pin table is what proves a template keeps it (AD-9) -- `test_render_settings.py` (a file without the pin is named).
- [x] `runtime/celestia/modules/sessions/usecases/stop_session_usecase.py` -- `_notify` uses `notice_for(end_reason)`, falling back to today's sentence for a cause with no line -- the `story-end` text already exists and this Story is its sender (FR-36, `shutdown_notice.py:20-36`) -- `test_stop_session_usecase.py` (the `story-end` notice carries the design line).
- [x] `runtime/celestia/shared/domain/rules/shutdown_notice.py` -- `notice_for(reason) -> str | None` -- one guard for a cause the table holds -- `test_shutdown_notice.py`.
- [x] `runtime/celestia/shared/domain/rules/board.py` -- `story_issue(document, owner, project_number, story_id) -> int | None` from the cache's `items[]`, `None` for another board's cache -- the link's only source (`board.jsonc`) -- `test_board.py`.
- [x] `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` -- take `SnapshotRepository` and `ConfigRepository`; a `story`/`setup` title that does not start with the Story id gets it in front, and the body ends with `Closes #<issue>` when the cache names it -- `github.md:55,58`, `modules.md:306` -- `test_open_pr_usecase.py` (prefixed title, the link line, no cache, another board's cache).
- [x] `runtime/celestia/apps/runner_app.py` -- build `ReadBuildResultUseCase` and pass it to `DeliveryController`; pass `snapshots` to `OpenPrUseCase` -- the two construction sites -- `test_runner_app.py` (the pinned entry lists gain `delivery.build-result`).
- [x] `skills/factory-dev/SKILL.md` -- `## Open the Story PR` after `## Before you code`: when the build ends `in-review`, push `story/<id>-<slug>` and run `celestia pr open` with `kind: story`, the Story id, a title starting with it, a plain `summary` and a `body` of `## Built` / `## Decided`; run evidence is never committed -- `epics.md:1322-1323`, FR-20 -- `test_dev_skill_story_pr.py` (the `po_skill_section.section` reader).
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md` -- remove the "nothing checks the flip" entry Story 4.4 left, narrow the notice entry to the Epic restart and the daily run, and add this spec's `deferred:` items -- the register rule -- the diff.
- [x] `tests/uat/testcases/TC-4.5-*.md` + `tests/uat/test-plan.md` -- one case per UAT line below -- `manual-testing` convention.

**Acceptance Criteria:**
- Given the Dev Agent session stops, or a loop runs, when `ReadBuildResultUseCase` reads the spec `status`, `git status` and `HEAD` against `baseline_revision`, then it writes `run.build-result` `in-review` or `blocked` and wakes the DM (`epics.md:1316-1318`).
- Given a `building` run whose log already holds a `run.build-result`, then the reconcile dispatches nothing and leaves the Story to the DM (`designs/README.md:165-167`).
- Given a `building` run with no result and no live Dev Agent session, then the reconcile dispatches it again (`epics.md:1285-1286`).
- Given a build that never flipped, or whose branch carries a second spec file or a Ticket Tree file, then the result is `blocked` with a reason naming the fact, and the DM's re-dispatch is the send-back (`epics.md:1319,1325-1326`).
- Given run evidence in the worktree, then it moves to `.factory/runs/<story-id>/` and the recorded `evidence` names it (`epics.md:1320`).
- Given an `in-review` result, then `celestia push` and `celestia pr open` put the branch on `staging` in a Story PR whose title starts with the Story id and whose body links the Story's issue (`epics.md:1322-1323`).
- Given a result, then the run stays where it was and no `done` is written (`epics.md:1294`, `designs/README.md:168`).
- Given the session ends at `in-review` or `blocked`, then the runner writes `session.ended` `story-end` after the notice line (`epics.md:1328-1329`).

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

- **D1 -- the DM's PR check lives in the result read, not in `pr open`.** The gate needs the Story id, the branch's changed paths and the spec list; `ReadBuildResultUseCase` already reads all three against `baseline_revision` (`modules.md:154`), while `OpenPrUseCase` owns the marker, the key and the branch (`modules.md:306`). A `blocked` result is the DM's rejection: it is the record the DM acts on (`run.build-result.md:12`) and its re-dispatch is the send-back. A refusal in `pr open` would need a code the table does not hold (`error-codes.md:19`) and would move a policy rule into the write module. Cost, accepted: the re-dispatch is a second run (Story 4.8 counts it as a Lab loop).
- **D2 -- the reconcile keeps `building` and skips a Story that has a result.** Story 4.3 added `building` on purpose: the Dev boot moves the run there and a killed Dev leaves no `Stop` hook, so narrowing the pass to `claimed` would reopen that loss (`reconcile_runs_usecase.py:22`). The canon gives every move after a result to the DM — `validating` needs the App Validator, `claimed` and `parked` need the DM's replan (`designs/README.md:165-167`) — so the pass reads the same `has_result` rule the `Stop` hook uses and skips a run it finds there. Ordering is what makes it safe: the `Stop` hook writes the result first; a `building` run with a result is left for the DM, and one with no result and no live Dev is dispatched again. `modules.md:155` says `claimed` only and needs the clause; that is a register entry, not a code change.
- **D3 -- evidence moves before `git status` is read.** The files are untracked (`research/bmad-flows.md:69`), so reading first would record `dirty: true` for a tree that is clean once they leave. `dirty` then means "work the PR would miss", which is what the DM decides on.
- **D4 -- the outcome is decided before anything is written, in `shared/domain/`.** Five facts, one function, one table test; the use case does the I/O only. Reuses `spec_problem`'s wording for two specs (`story_spec.py:33-51`) and the same four paths AD-6 `:228` names, never the whole `TICKET_TREE` list: the AC names four, and another Story's spec is the hook's job (Story 4.4).
- **D5 -- `Stop` is pinned for every Role, and only a Dev Agent reports.** `hooks.md:35` gives the event to every `--settings` file, and `HOOK_PINS` is the one table that proves a template keeps a hook (`render_settings.py:12-22`). The hook reads `FACTORY_ROLE` and calls nothing for the other six, so a shared Agent's turn end costs one local process.
- **D6 -- the issue link comes from the board cache.** `board.json` is the only Story → issue map (`06-data-modeling/board.jsonc`, `board.py:61-72`), so `OpenPrUseCase` reads it through `belongs_to_board`. A cache that names no issue leaves the PR without the line: the link is a convenience, never a gate on opening a PR.
- **Not changed on purpose -- `dirty` does not block.** `P_BUILD_RESULT` records it as a fact and the example pairs it with `blocked`, but AD-6 makes the missed flip the reason, so a dirty tree at `in-review` reaches the DM as `in-review, dirty`. The grade and the review see the diff anyway.
- **Not changed on purpose -- no `pr` action on `agent.request`.** `BUILT_ACTIONS` (`execute_request_usecase.py:84`) keeps four actions; the Dev Agent opens its own PR with the tool it already has (Story 2.11).

## UAT cases

The verifier writes one case file per line.

- From a pane registered as `lab-1-dev`, a real `Stop` hook on a worktree whose spec flipped to `in-review` writes one `run.build-result` `in-review`, one `in-review` inbox item to the DM, and `session.ended` `story-end` with the "The Story run is ending." line.
- The same hook on a worktree whose spec stayed `in-progress` writes `blocked` with `status stayed in-progress: no flip to in-review`.
- A branch that commits a change to `sprint-status.yaml` at `in-review` writes `blocked` with a reason naming that path.
- A branch that adds `spec-4-5-second.md` writes `blocked` with a reason naming both spec files.
- One loop pass after a `building` Story's result is written dispatches nothing for that Story, and the DM still holds its next move.
- A `building` Story whose Dev Agent session is gone and whose log holds no `run.build-result` is dispatched again at the next loop.
- An untracked `bmad-build-auto-result-1.md` and `intent-gap.patch` leave the worktree for `<factory_root>/runs/4-5/`, the record's `evidence` names both, and `git status` no longer shows them.
- `celestia pr open` from that pane sends one `gh pr create` whose title starts `4-5: ` and whose body ends with the Story's issue link.

## Verification

**Commands:** run from the repo root.
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- every file already formatted
- `uv run --no-project --with ruff==0.17.3 ruff check` -- all checks pass
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- 0 failed (baseline 3440 passed)
- `node --test "installer/**/test_*.mjs"` -- 0 fail (baseline 36)

**Result, 2026-11-03 (fix round 1):** 888 files already formatted; all checks passed; `3547 passed` in
111 s; node `36 pass, 0 fail`. The 18 tests this round adds cover each blocker: `spec_any_flow` scoped to
the Story's own unit (own unit found, another unit's Story 1 skipped, two units with Story 1 read as one
spec); the commit `HEAD` names as the status source (an uncommitted flip over a committed `in-progress`
is `blocked` and `dirty`, a committed flip is `in-review`); a run with no HEAD or no spec writing
`blocked` with its reason and git's null SHA; an evidence path in `changed` (`blocked`, two suffixes);
and the `blocked` result's `WakeAgentCommand` plus `StopSessionCommand(dev, "story-end")` and its DM item
naming the reason. `GitApi.file_at` has its own `test_git_cli_api.py` case.

**Result, 2026-11-03 (fix round 2):** 888 files already formatted; all checks passed; `3559 passed` in
122 s (12 more than round 1); node `36 pass, 0 fail`. The 12 tests this round adds or re-pins cover each
item: only an `in-review` result sends `StopSessionCommand` (a `blocked` result rings the DM alone, keeps
its Dev session, and a repeat read at the same HEAD writes nothing and sends nothing); the spec list comes
from `git ls-tree -r --name-only <head>` (a spec deleted from the worktree is still read, a second
committed spec the worktree lost still trips the two-spec guard, a draft spec in the worktree stays out);
`has_result(records, head)` (rows for the same HEAD, an older HEAD, and the no-HEAD read; the loop reads
again when the worktree HEAD moved past the result, and the reconcile dispatches that run again); the
no-HEAD record's `dirty: true`; and `GitApi.ls_tree` with its own `test_git_cli_api.py` case. The four
`spec_any_flow` tests move to `spec_paths` in `test_story_spec.py`.

### UAT

Run `tests/uat/run/2026-11-04-04/` on the VM `factory-lab`: 8 PASS, 0 FAIL, 0 BLOCKED; 84 checks ran,
84 passed. No product defect and no case defect stopped an assertion.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.5-01 | PASS | `tests/uat/run/2026-11-04-04/` | One `run.build-result` `in-review` with the claim's `sha` as `baseline_revision`, one `build-result` item for `delivery-manager`, the run still `building`, `session.ended story-end` = 1, notice = 1 (12/12) |
| TC-4.5-02 | PASS | `tests/uat/run/2026-11-04-04/` | One `blocked` result, reason `status stayed in-progress: no flip to in-review`, one DM item, no state move (11/11) |
| TC-4.5-03 | PASS | `tests/uat/run/2026-11-04-04/` | One `blocked` result, reason names `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`, one DM item, no state move (11/11) |
| TC-4.5-04 | PASS | `tests/uat/run/2026-11-04-04/` | One `blocked` result, reason names both `spec-4-5-build.md` and `spec-4-5-second.md`, one DM item, no state move (11/11) |
| TC-4.5-05 | PASS | `tests/uat/run/2026-11-04-04/` | One pass committed the seeded log (`57c7194 state: …`), kept one `run.build-result`, moved no state, started no session (9/9) |
| TC-4.5-06 | PASS | `tests/uat/run/2026-11-04-04/` | One pass re-dispatched the `claimed` Story: window `Domain 1 Dev Agent` at `/private/tmp/cfuat-37/home/work/lab-1/story-4-5`, one `lab-1-dev` session, no result, still `claimed` (9/9) |
| TC-4.5-07 | PASS | `tests/uat/run/2026-11-04-04/` | `git status` clean after the read, both files in `runs/4-5/`, `evidence` names both, `dirty: false` (9/9) |
| TC-4.5-08 | PASS | `tests/uat/run/2026-11-04-04/` | `push_exit=0`, one `gh pr create` on `staging`, title `4-5: read the build result`, body holds `Closes #40` after the plain summary (12/12) |

Run `tests/uat/run/2026-11-04-02/` and `tests/uat/run/2026-11-04-03/` failed on case and harness material
only, never on the product: run `-02` on a harness session with no `story_id`, a `baseline_revision` compared
with `HEAD` instead of the claim's `sha`, a state-row selector that read the result row, untracked files that
`git commit -am` never staged, a seed the publishing `commit_state` removed, and a `pr open` body with raw
line breaks; run `-03` on a pane line that ran after `start-harness.sh fresh` killed the tmux server, and a
`git rev-parse --verify` exit code expected as `1` where git exits `128`.

Two case weaknesses stay recorded in the run summary and change no verdict: TC-4.5-05's window diff compares
two "no server running" lines, and TC-4.5-08's G4 or-group is satisfied by the empty `gh` log file. The
session count and the `pr create` count carry those two checks.

Every acceptance criterion has a case or a unit test that proves it. No criterion stays open here: the
`blocked` send-back is Story 4.8's replan, and the PR's review and the move to `reviewing` are Epic 5's.
