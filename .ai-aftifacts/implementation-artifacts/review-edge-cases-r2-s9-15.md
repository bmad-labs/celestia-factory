# Review — Edge Cases Hunter, Story 9.15, round 2

Fix diff `7edbe47f` (the r1 fix commit) on `feat/epic-9-reliability`, read at `7edbe47f`. Base
`0c336f02`, fix commit `7edbe47f`. Lens: list the reachable paths that lack handling. No edits. Four
probes ran in `/tmp/cf-probe-9-15-r2`, removed.

Scope: only the r1 rows. `13325e9e` (Story 9.17) sits in the same range; its files are out of scope.

Context read: `triage-9-15-r1.md`, `review-edge-cases-r1-s9-15.md`, `review-blind-hunter-r1-s9-15.md`,
`review-verification-gap-r1-s9-15.md`, `report-builder-9-15-fix1.md`, `spec-9-15:60-180`,
`plan-9-15.md:80-130`, `epics.md:2549-2564`, `designs/README.md` canon rows, AD-6 / AD-11 / AD-23 / AD-26.

## Verdict

FAIL. No high, one medium, four low. The medium is R1-15-2 fixed incompletely: the "own branch" is the
worktree's **live** branch, so a Dev that leaves the worktree on `story/<id>-alt` still has that branch
accepted as the Story's, the runner writes the `building` move at that head, and after
`build_pr_wait_min` writes a false `blocked` while the Story's PR is fine. The r1 lows are closed except
the announce settle, which lives only in memory.

## What was checked

- Every hunk of `7edbe47f`; every call site of `_own_branch`, `_claimed_head`, `live_story_dev`,
  `validation_passed`, `_settled_pr`, `_seen_open`, `_settled`, `_write_building`, `RecordRunCostCommand`.
- The four changed test modules at `7edbe47f`: `126 passed` (the wider gates were not re-run here).
- **Probe A** (`/tmp`, removed): a claimed run, live Dev, `current_branch = story/4-5-alt`, a push of that
  branch at `b18c2d3e…`, `origin/story/4-5-alt = b18c2d3e…`, and a PR only for `story/4-5-build`. Tick 1
  writes `runner:building:4-5:b18c2d3e…:0:0`; the PR lookup asks for `story/4-5-alt`; tick 2 (30 min
  later) writes `blocked`, reason `no PR at b18c2d3e4f50`.
- **Probe B** (`/tmp`, removed): a `claimed` run, a live `lab-1-dev` entry with `story_id=None`, a push at
  the head. No move, no result, no `StopSessionCommand`.
- **Probe C** (`/tmp`, removed): announce → PR merged → same process settles (`find_pr_calls=2`,
  `_settled` non-empty); a fresh instance with the same records and a merged PR reaches `find_pr_calls=2`
  over two ticks and `_settled == set()`.
- **Probe D** (`/tmp`, removed): a post-claim push of `story/4-5-alt` while the worktree stays on
  `story/4-5-build`. No move, no result, no command, no log line.
- Corner list results are in "Other".

## Findings

### 1. [medium] R1-15-2 is fixed for a side-branch push, not for a Dev checked out on that branch

- **Changed surface:** `read_build_result_usecase.py:267-279` `_own_branch` takes
  `self._git.current_branch(worktree)` (`:274`) and accepts it when `branch_is_ours` (`:279`) passes.
  `branch_is_ours` (`story_worktree.py:56-60`) accepts **any** `story/<id>-…`. `:261` then keeps the push
  record whose `branch` equals that live branch.
- **Trigger:** the Dev creates a side branch in the Story worktree — the only place it works — and pushes
  it. The worktree's branch is now the side branch, so it is "own" and its push becomes the claimed head.
  This is the natural shape of r1's trigger: the record's branch and the worktree branch agree, so the new
  comparison cannot tell the side branch from the Story branch.
- **Consequence (probe A):** the runner records a `building` move at a head no Story PR carries, the proof
  fetches `origin/story/4-5-alt` and finds no PR, and after `build_pr_wait_min` writes `blocked; no PR at
  b18c2d3e4f50`. The DM reads a blocked build for a PR that is fine and spends a Lab loop. This is r1 M2's
  false result, unchanged for this trigger.
- **Disposition:** `patch`. Define "own" from the record, not the live HEAD: read the `branch` field the
  Story's `worktrees.json` entry holds (it is written for both kinds, `dispatch_story_usecase.py:440-450`)
  and require the push record's branch and `origin/<branch>` to equal it. `current_branch` can then only
  confirm that the checked-out branch is not detached.

### 2. [low] A `story_id`-less live Dev strands the claimed run with no log

- **Changed surface:** `read_build_result_usecase.py:208` uses `live_story_dev`, which requires
  `session.story_id == story_id` (`live_session.py:73-95`). `:213-216` then returns with only
  `_forget_story`, which logs nothing.
- **Trigger:** the Lab's Dev entry names no Story — the state the old docstring still names ("written
  before the claim recorded one, or by an older runner"). Triage R1-15-3 allowed "or its worktree is the
  Story's"; the registry holds no `cwd` (`session.py:12-39`), so that clause cannot be met from the
  registry, and the builder kept only the strict half.
- **Consequence (probe B):** a claimed run held by such an entry is never read, never stopped and never
  moved. The dispatch guard still sees the entry as live (`live_dev_session`), so the reconcile will not
  re-dispatch either: R21's stall returns, now with no record and no line to explain it.
- **Disposition:** `patch` (cheap). Keep the strict rule, and log one warning per (story, agent id) when
  a claimed run's Lab Dev entry names no Story, so the DM's obligation row and the User can see the stall.

### 3. [low] The announce's settle lives only in memory; a closed Setup PR is polled forever after a restart

- **Changed surface:** `announce_setup_ready_usecase.py:60-63` holds `_seen_open` and `_settled` as
  per-instance sets; `:99` returns on a settled key; `:133` records a PR seen open; `:143-155` settles from
  `run.pr` only. The comment at `:60-63` says a restart "re-reads and settles again in one tick".
- **Trigger:** a Setup PR the User closes without merging, seen by a process that did not announce it (a
  restart, or a close between ticks). `find_pr` lists open PRs only, `run.pr` is unset for a setup run
  until Story 9.16's sync writes a `merged` move, and `_seen_open` is empty.
- **Consequence (probe C):** one `find_pr` and one info line every 60 s, forever, for each such Story. A
  PR **reopened** after a settle is never announced again, because `:99` wins over a live `find_pr`. The
  comment's restart claim holds only for a merged PR whose `pr` field the sync already named.
- **Disposition:** `patch` or accept. A record or a comment marker keyed `setup-ready:<story>:<sha>:gone`
  persists the settle; otherwise log once per `(story, sha, state)` and state the restart limit in the
  docstring.

### 4. [low] A post-claim push of another branch is skipped with no line

- **Changed surface:** `read_build_result_usecase.py:237-265` `_claimed_head` skips a push record whose
  `branch` is not `own` (`:261`) and returns None; `_pass` (`:213-216`) then forgets the Story and returns.
  No caller logs.
- **Trigger:** the Dev pushes a side branch while the worktree stays on the Story branch (probe D) — the
  shape the new test pins as handled.
- **Consequence (probe D):** the run stays `claimed`, writes nothing, rings nobody, and the log holds no
  line. The Dev believes its push was seen, and no record says why nothing moved.
- **Disposition:** `patch` (cheap). Log the ignored push once per `(story, sha, branch)` at warning.

### 5. [low] The spec and the plan still state the falsified guard and the old key

- **Changed surface:** `spec-9-15-…md:91` "The guard that stops a double read already holds: `has_result`
  … returns early"; `spec:102` and `spec:139` key the move `runner:building:<story_id>:<head>`;
  `plan-9-15.md:126` says the same. The code now keys `runner:building:<story>:<head>:<lab_loop>:<review_cycle>`
  (`read_build_result_usecase.py:303-306`) and `has_result` resets at every claim
  (`build_result.py:53-68`).
- **Trigger:** a reader follows the spec's "Layers and keys" or the plan to reason about idempotency.
- **Consequence:** the spec and the plan describe a key the code never writes, and repeat the sentence r1
  falsified (probe D then; the fix's own test now proves the opposite).
- **Disposition:** `patch` (doc). Correct both documents in the same round that changed the code; the
  fix updated the `_write` docstring only.

## Claim check

- **`report-builder-9-15-fix1.md:11`** — "`_claimed_head` takes the newest push of the worktree's own
  branch … A side branch that carries the Story id is ignored." Falsified for a worktree checked out on
  the side branch (finding 1; probe A). Confidence high.
- **`announce_setup_ready_usecase.py:60-63`** — "… so a restart re-reads and settles again in one tick."
  Falsified for a closed PR with no `pr` field (finding 3; probe C). Confidence high.
- `read_build_result_usecase.py:639-654` (the key docstring) holds: the test
  `test_should_write_a_new_result_when_a_send_back_push_repeats_the_head` shows
  `runner:build:4-5:2fde47a1b2c3:0:1` beside the earlier `:0`. The `_write_building` docstring holds.
- The report's other claims hold: the announce fires whatever the run state is now; the keys carry both
  counters; `is_draft` and `base_branch=="main"` are required; the cost reading follows the move.

## Other

Corner list, in the order given:

- **Run moved to reviewing/parked/claimed before the announce** — fires (parked test, probe of the rule).
- **Second send-back** — `review_cycle` rises on each `(reviewing|grading) → claimed`
  (`run.py:52-53,124`), so the key differs; the counter is unchanged only on `parked → claimed`, where the
  earlier head's content is identical and `append` answers the earlier record — no stall, no new ring,
  which is right because the head did not change.
- **No-op push** — fixed; the send-back test pins the move `…:0:1` and the new result.
- **Push of another branch with the story id** — findings 1 and 4.
- **Dev with `story_id=None`** — finding 2.
- **Draft PR** — refused before any write; the loop logs every tick (accepted, no AC path).
- **PR closed after the announce** — same process settles; finding 3 for a restart and for a reopen.
- **Merged Setup PR** — settles from `run.pr` once 9.16's sync names it, and from `_seen_open` before;
  finding 3 for the window where neither holds.
- **Comment marker on another PR** — `find_comment(pull.number, …)` is scoped by the PR number; held.
- **Partial validation** — accepted limit, pinned by
  `test_should_pass_on_the_recorded_results_when_no_record_names_how_many_a_validation_owes`.
- **Validator idle at the first result** — the same accepted limit; no record names the expected count.
- **Story with no Lab** — `run.lab_id is None` returns at `:201-202`.
- **GitHub fault** — each Story is caught in `execute_loop` (`FactoryError`, `OSError`); `_settled_pr`,
  `find_comment`, `assign` and `comment` all sit inside `_pass`, so a fault retries the whole row and
  never writes a fact nobody read.

Not verified here: the full four gates, the mutants, and UAT `TC-9.15-01` (NOT RUN, leader's).
