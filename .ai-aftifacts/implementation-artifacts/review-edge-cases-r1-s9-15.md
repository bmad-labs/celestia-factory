# Review — Edge Cases Hunter, Story 9.15, round 1

Diff `e493a073...0c336f02` on `feat/epic-9-reliability`, read at `0c336f02`. Lens: list the reachable
paths that lack handling. No edits. Four probes ran in `/tmp` and were removed.

Context read: `spec-9-15`, `plan-9-15.md`, `report-builder-9-15.md`,
`sprint-change-proposal-2026-12-07-9-15-setup-ready-docs`, `epics.md:2549-2564`, AD-6 / AD-11 / AD-23 /
AD-26, `designs/README.md:164-186`, `modules.md:169-182`, `github.md` assign rows, `run-states.puml`,
`skills/factory-validator`, `skills/factory-delivery-manager`, `skills/factory-dev`.

## Verdict

FAIL. No high, three medium, two low. The first medium re-opens the R21 stall for a Review Cycle
send-back whose head did not move: the runner writes the `building` move, then collides with the earlier
attempt's result and never rings the DM. The second and third are false results and a wrong session stop.
The plan's `has_result` guard and the `_write` key docstring are both false.

## What was checked

- Every hunk of the 22 changed files. Every call site of `_claimed_head`, `_write_building`, `_write`,
  `has_result`, `baseline_revision`, `live_dev_session`, `live_lab_dev`, `own_branch`, `find_pr`,
  `read_pr`, `find_comment`, `assign`, `agent_marker`, `build_pr_wait_min`.
- **Probe A** (`/tmp`, removed): `AnnounceSetupReadyUseCase` with `read_pr` reporting `is_draft=True`,
  then `base_branch="staging"`, at the validated head. Both runs answer `calls=['assign', 'comment']`
  with `assigned=[(80, 'tannt')]`.
- **Probe B** (`/tmp`, removed): the `_claimed` fixture with a `branch.pushed` on
  `story/todo-cli.1-alt` after the claim, while `origin/<story branch>` named another SHA. The loop
  writes `runner:building:4-5:2fde47a1…` and reads no result on that tick; on a moved branch it waits
  for `build_pr_wait_min` and then writes `blocked`.
- **Probe C** (`/tmp`, removed): a `claimed` run with a result at its pushed head, and a live registry
  Dev entry whose `story_id` is `None`. The loop emits `StopSessionCommand('lab-1-dev')`.
- **Probe D** (`/tmp`, removed): claim → building → reviewing → an `in-review` result at H → a new claim
  at a new staging SHA → a no-op `branch.pushed` at H after the claim. The loop writes the `building`
  move, logs `CF104 … request id runner:build:4-5:2fde47a1b2c3:0 was used with different input`, writes
  no new result, and the DM inbox stays empty.
- Corner list results are in "Other". The four gates were not re-run here; the builder's report claims
  green. UAT `TC-9.15-01` is NOT RUN.

## Findings

### 1. [medium] A re-pushed unchanged head after a Review Cycle leaves the run `building` and never rings the DM

- **Changed surface:** `read_build_result_usecase.py:205-229` reads `has_result(records, head)` and
  writes `runner:building:<head>`; `:596-646` keys the result `runner:build:<story>:<head12>:<lab_loop>`.
  `has_result` (`build_result.py:53-68`) resets at every `to: claimed`, so a result written before the
  new claim is not counted. `Run.move` increments `lab_loop` only for `(building|validating) → claimed`
  (`run.py:52`) and `review_cycle` for `(reviewing|grading) → claimed` (`run.py:53`); a send-back claim
  is a Review Cycle, so `lab_loop` does not change.
- **Trigger:** the DM sends a Story back (`reviewing → claimed`), then the Dev runs `celestia push`
  without a new commit. `PushOwnBranchUseCase` writes a `branch.pushed` record after every successful
  `git push`, including an "Everything up-to-date" push (`push_own_branch_usecase.py:73-90`). The push
  is after the claim, so `_claimed_head` answers the old head.
- **Consequence (probe D):** the runner writes a `building` move for a head already read, then `_write`
  collides with the earlier result's request id. When the new claim's `origin/staging` SHA differs, the
  content differs and `CF104` is raised and caught by `_pass`; when it is the same, `append` returns the
  old record and `_write` answers `None`. Either way no result and no DM ring is written, and the run
  sits in `building` with a live Dev; the next loop repeats. The AC 1 happy path (a new head) is
  unaffected, but a send-back with no new commit stalls like R21 did.
- **Demonstration:** probe D. Also `test_should_write_nothing_when_the_claimed_head_already_has_a_result`
  seeds its result **after** the claim (the move append failed), so it never exercises the pre-claim
  result that the plan's guard describes.
- **Disposition:** `patch`. Treat a result at the head from an earlier attempt as already read when no
  push after the claim names a *different* head: do not write the move or the result, and let the DM's
  next turn decide; or key the result by `(head, lab_loop, review_cycle)` and re-establish the guard the
  plan claims. Correct the `_write` docstring and the plan's "guard already holds" sentence.

### 2. [medium] The claimed head trusts any push of the Story, not the Story's PR branch, and writes a false `blocked`

- **Changed surface:** `read_build_result_usecase.py:231-252` `_claimed_head` filters only
  `story_id` and `time > claimed_at`; it never reads `fields["branch"]`. `:205-229` writes the
  `building` move and reads that SHA. `_pr_at_head` (`:455-486`) proves against the worktree's
  **current** branch, so the push record's branch and the proven branch can differ.
- **Trigger:** the Dev pushes a branch other than the Story PR branch. `own_branch` allows any
  `story/<id>-…` branch for a feature worktree (`github_writes.py:138-146`), so a side branch such as
  `story/todo-cli.1-alt` is accepted. The same shape occurs when the newest push record is not the
  branch head because a later push's record was lost (the 9.20 deferral).
- **Consequence (probe B):** the runner records `runner:building` for a SHA no PR carries. The proof
  compares `origin/<worktree branch>` to that SHA, fails, and `pr_wait_outcome` writes `blocked` when
  `build_pr_wait_min` expires. The DM reads a blocked build for a PR that is fine and spends a Lab loop.
  This is worse than the plan's accepted "lost push hides the move and the result" (`plan-9-15` §7.5):
  the new reader turns it into a false result.
- **Demonstration:** probe B; the writing of the move and the working-tree branch mismatch are shown.
- **Disposition:** `patch`. Read the push record's `branch`, require it to name the worktree's branch
  (or the recorded setup branch through `setup_worktrees`), and require the fetched
  `origin/<branch>` to equal the record's `sha` before the move. Otherwise skip the pass and let the
  next push record answer.

### 3. [medium] A `story_id`-less live Dev entry makes the runner stop the Lab's Dev on another Story

- **Changed surface:** `read_build_result_usecase.py:205` computes `live` with `live_dev_session`;
  `:218-220` sends `StopSessionCommand(agent_id, STORY_END)` keyed only by the Lab's Dev id.
  `live_dev_session` (`live_session.py:48-72`) matches a session whose `story_id` is `in (None, story_id)`
  — the docstring says such an entry counts as live for every dispatch of its Lab, to keep a dispatch
  from trashing an unknown worktree.
- **Trigger:** the registry holds the Lab's Dev entry with no `story_id` (the docstring names "written
  before the claim recorded one, or by an older runner") while the Lab's active Story is another Story.
- **Consequence (probe C):** the claimed run of Story A is read as if its Dev is live. If a result exists
  at the head, the loop stops `lab-1-dev`, which is the Dev working Story B. The turn is lost, and the
  R21 defect is replaced by a different wrong stop.
- **Demonstration:** probe C: `session.story_id is None`, the run is `claimed`, and the bus receives
  `('StopSessionCommand', 'lab-1-dev')`.
- **Disposition:** `patch`. For the read and the stop, require `session.story_id == story_id`; keep the
  `None` fallback for `live_lab_dev`'s dispatch guard only.

### 4. [low] The announce trusts `OPEN` plus head; a draft or non-main PR at that head is called ready

- **Changed surface:** `announce_setup_ready_usecase.py:109-110` checks only
  `state.state != OPEN or state.head_sha != sha`; `:120-128` then assigns and comments. `read_pr`
  supplies `is_draft` and `base_branch` (`github_objects.py:32-47`), and the runner owns `ready_pr`
  (`github_gh_api.py:316-318`) exactly because GitHub refuses a draft merge.
- **Trigger:** a Setup PR at the validated head is converted to draft, or a manually opened PR to
  `staging` exists for the same head. The factory's own `pr open` refuses a draft for a non-plan kind
  and forces `main` for a setup worktree, so only a human or a manual `gh` call reaches this.
- **Consequence (probe A):** assign and "Validated at … Ready for you to merge into main" are posted on
  a draft or a staging-base PR. The User cannot merge the draft, and a staging PR is not the Setup PR.
  AC 2's "ready for the User to merge" is false.
- **Demonstration:** probe A for both fields.
- **Disposition:** `patch` (cheap). Require `not state.is_draft` and `state.base_branch == "main"`; skip
  and log otherwise, or call `ready_pr` before the comment if a draft Setup PR is a valid state.

### 5. [low] A closed or merged Setup PR is retried and logged every tick with no end

- **Changed surface:** `announce_setup_ready_usecase.py:105-108` `find_pr` returns the open PR only
  (`github_gh_api.py:100-104`, `--state open`); a `None` logs "no open PR names … the next loop reads
  again".
- **Trigger:** the User closes the Setup PR without merging, or merges it before the run leaves
  `validating` (Story 9.16's sync has not run yet).
- **Consequence:** the announce loop calls `find_pr` and logs the same line every 60 s for as long as the
  run stays `validating`; the User is never told, and the log grows. No AC path is broken, and the DM's
  own park/escalation should end it, but the loop has no stop.
- **Disposition:** `patch` or accept. Log once per `(story, sha, state)` and stop retrying when the
  branch has no open PR and the run is older than the announce window.

## Claim check

- **`plan-9-15.md:89-91` / `spec-9-15:89-91`:** "The guard that stops a double read already holds:
  `has_result(records, head)` returns early when the head already has a result, so the re-dispatch's
  starting head … writes nothing until the Dev commits." Falsified by probe D: `has_result` resets at
  the new claim, so the earlier result is not seen; the loop writes the move and then collides
  (`CF104`) or no-ops, with no DM ring. Confidence high.
- **`read_build_result_usecase.py:609-612`:** "The key carries `lab_loop`, so a re-dispatch that starts a
  new attempt at the same HEAD writes its own result instead of colliding with the attempt before it
  (`CF104`)." Falsified for a Review Cycle: `review_cycle`, not `lab_loop`, increments on
  `(reviewing → claimed)` (`run.py:53,124`), so the key is unchanged. Confidence high.
- The report's other claims hold: the claimed read takes the head from `pushes.jsonl`; the Stop hook
  writes no move; the move carries `story_id`, `from`, `to`, `lab_id`, `sha`, `lab_loop`,
  `review_cycle`; `OPEN` plus head is required; the marker key is `setup-ready:<story>:<sha>` and
  `assign` precedes `comment`.

## Other

- Corner list results not above: **claimed run with a live Dev on another Story** — an explicit
  `session.story_id` is excluded (`live_session.py:48-63`); the `None` case is finding 3.
  **Dev push not the head** — finding 2. **Push record with no story id** — skipped by `_claimed_head`
  and `_push_at`; a Story push always carries one because `story_id_of` reads `lab-<n>/story-<id>`
  (`story_worktree.py:22-41`), and a shared Agent's branch correctly has none. **Result at an older
  head** — a result at a different SHA is handled by the exact-head check; the same-HEAD pre-claim case
  is finding 1. **Setup Story in `parked`** — `validation_passed` answers false (state is not
  `validating`); accepted by `plan-9-15` §7.6, the DM's Escalation names the PR. **Validator absent or
  busy** — false (`validator is None` / status not `idle`); tested at the rule and use-case level.
  **Zero / many holdout results** — zero is false; many must all pass and the last per `(kind, id)`
  wins (`review_packet.holdout_results`). **Scenario and criterion sharing an id** — keyed
  `(criterion, id)`, held. **Setup PR already assigned** — `gh pr edit --add-assignee` is idempotent;
  marker and assign are independent. **Comment marker on another PR** — `find_comment(pull.number, …)`
  is scoped by the PR number. **Loop replay** — the building key and the comment marker make it
  single-write; the Review Cycle collision is finding 1. **`find_pr` for a closed PR** — real
  `find_pr` lists open only; finding 5. **Branch with the Story id prefix** — `own_branch` allows any
  `story/<id>-` for a feature Story (finding 2); a setup Story owns only its recorded `setup/<slug>`.
  **GitHub fault mid-loop** — each Story is caught in `execute_loop` (`FactoryError`, `OSError`);
  `_pushes`, `_sessions`, `_plan` faults are logged, and no write follows a fact nobody read.
- Accepted limits, not findings: a partial result set (one of several checks recorded, then `idle`) is
  read as a finished validation — the spec defines "passes" this way and the runner cannot know the
  expected count; the announce also suppresses the assign when the marker exists, so a User who removes
  the assignee stays unassigned.
- `validation_passed` returns false for a setup Story parked before the next tick; the spec accepted
  this (§7.6). The 60 s loop versus the DM's park is the risk the plan named; the run evidence parked
  24 min after the Validator's move, so the window held there.
