# Blind Hunter review — Story 9.15, round 1

Target: diff `e493a073...0c336f02` on `feat/epic-9-reliability`, read at `0c336f02`.
Review mode: full (spec `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md`, `plan-9-15.md`,
`report-builder-9-15.md`, AD-6, AD-23, AD-26).

Finding floor: diff is 83,691 bytes ≈ 81.7 kB; N = min(floor(sqrt(81.7) + 1), 10) = floor(10.04) = **10**.
13 findings below.

Basis notes. The working tree holds another Story's uncommitted work (observing, help, publishing,
`designs/...`). Every file read here was the commit's version, and the gates were re-run in a clean
`git archive 0c336f02` export. That export passes `ruff format --check` (1180 files), `ruff check`,
and the 9.15 test files (277 tests). Two scratch tests were run in the export and the export was
deleted; nothing in the repo was edited.

## Findings

1. **The setup-ready announce is a 60 s poll on a state an Agent can leave; the chance is lost for
   good.** Severity: medium.
   `validation_passed` needs `run.state is RunState.VALIDATING` (`shared/domain/rules/validation_passed.py:28`),
   and `delivery.setup-ready` runs on the `loop` timer (`modules/delivery/delivery_module.py:24-33`,
   one tick per 60 s). A setup Story's natural next move after a pass is the Delivery Manager parking
   it to wait for the User, or sending it to the Review Lead (`validating → reviewing`); either move
   leaves `validating`. The fact the announce needs (`validated_sha`, passing results, an open PR at
   that head) stays true after the move, but `validation_passed` then answers False and nothing
   retries it, because no record marks "announce owed". On a court where the DM acts inside the
   tick, AC 2 silently never happens. The spec's Implementation Note 6 accepts the *park* window;
   the `reviewing` window is not discussed, and Story 9.20's obligation makes the DM decide sooner,
   narrowing both. A code fix that keeps the trigger on facts, not the current state (decide from
   `validated_sha` plus the PR head, and let the comment marker keep it single), closes both windows.

2. **A second push at a head the runner already moved for leaves the run `claimed` with a result;
   the App Validator's next move is then `CF302`.** Severity: medium.
   The move key is `runner:building:<story_id>:<head>` (`modules/delivery/usecases/read_build_result_usecase.py:278-280`),
   while the record content carries `lab_loop` and `review_cycle` (`:267-275`). `push_own_branch`
   writes a `branch.pushed` record after any successful `git push`, including an up-to-date push
   (`modules/github_writes/usecases/push_own_branch_usecase.py:58-99`; `git push` of an unchanged
   branch exits 0). So a review send-back at an unchanged head — the DM re-claims, the Dev is told
   to push, the push is a no-op but writes a record — makes `_claimed_head` find the head again and
   `_write_building` repeat the request id. The store answers the repeated id with `CF104`
   (`jsonl_record_repository.py:75-82`) when the counters changed, or with the first record (no
   write) when they did not; either way the log still ends at `claimed`. `_read` then writes the
   result and rings, and the Validator's `building → validating` move is refused (`CF302`, the pair
   is not in `RUN_STATE_MOVES`). That is the same stall class as R21. Verified in the export: with
   the store's request-id index seeded, the loop wrote one result, no second `building` move, and
   `Run.from_records` ended `claimed`. Fix: put the attempt counter in the request id (or re-append
   the move when the log's last state is not `building`).

3. **The Dev `Stop` hook now reads the whole factory-wide `pushes.jsonl` on every turn, even when the
   run is `building` and the reads are never used.** Severity: medium.
   `execute` calls `self._pushes()` unconditionally (`read_build_result_usecase.py:165-172`), and
   `_read` uses `pushes` only for a `claimed` run (`:325-330`). The `Stop` hook has a 2 s budget
   (`designs/05-claude-code-integration/hooks.md:14`); the pushes log is one record per push by every
   Agent for the life of the product, and `records()` also merges its rolled archives
   (`jsonl_record_repository.py:117-130`). The common case (a `building` turn end) pays an unbounded
   read for data it discards. Fix: read the run log first and pass `pushes=()` unless the run is
   `claimed` (or make the read lazy).

4. **The runner-written `building` move takes no `cost.reading`.** Severity: medium.
   `_write_building` appends the record directly (`read_build_result_usecase.py:254-284`).
   `SetRunStateUseCase` takes a reading after every move (`modules/story/usecases/set_run_state_usecase.py:131`,
   `_cost` at `:185-204`), and the contract row says the delivery module sends `RecordRunCostCommand`
   for "runner-written states, merge" (`designs/01-project-structure/modules.md:203`; the merge path
   does it, `modules.md:177`). The new state therefore has no reading and no `cost:<story-id>` health
   problem when the write fails (AD-13). Totals stay right because readings are cumulative, but the
   per-state and per-role slice of the fix-loop window is missing. Fix: send `RecordRunCostCommand`
   for the new record's request id, as the Agent path does.

5. **`validation_passed` cannot tell a finished validation from an interrupted one, so a partially
   validated Setup PR is announced as ready.** Severity: low.
   The rule is `idle` + "every result at the SHA passes" (`validation_passed.py:30-35`). Nothing
   records how many results a validation owes, so a Validator that wrote two passing results of five
   and then stopped (turn limit, API error, a kill) is `idle` and the rule answers True. The User is
   then told the PR is validated at that SHA and ready to merge, while three checks never ran. The
   spec accepts that no record marks the end; closing this needs a decision (an expected-result count
   or a validation-end record), not a local patch.

6. **`DeliveryController.setup_ready` has no test, while every other loop entry does.** Severity: low.
   `test_delivery_controller.py` has `test_should_run_the_worktree_refresh_…`, `…_the_build_result_pass_…`,
   `…_the_readiness_grade_…` and `…_the_release_report_when_its_loop_entry_fires` (`:235-280`), and the
   new `StubSetupReady.loops` (`:84-92`) is never asserted. A stub swap or an inverted call inside
   `delivery_controller.py:60-62` (e.g. calling `build_result`) would fail no test. Fix: add the
   matching `…_the_setup_ready_announce_when_its_loop_entry_fires` case.

7. **No test covers the assign/comment failure path the class promises.** Severity: low.
   The docstring says "a failed assign logs and returns, and the next loop retries both"
   (`announce_setup_ready_usecase.py:40-42`). I confirmed the behavior with a scratch test in the
   export (assign failure → no comment, retried and posted once; comment failure → one extra harmless
   assign, one comment), but the committed suite has neither case. A reorder to comment-then-assign
   keeps every committed test green while the PR is announced without its assignee. Fix: add both.

8. **The "replayed loop writes the move once" test does not exercise the store's request-id
   contract.** Severity: low.
   `test_should_write_one_building_move_when_the_loop_runs_again`
   (`test_read_build_result_usecase.py:1432`) runs the loop twice; the second pass sees `building` in
   the log and never calls `_write_building`, so the append is not reached. The key's deduplication is
   therefore proved by no test — and finding 2 shows the real store answers a repeated key by
   suppressing or refusing the write, not by appending again. Fix: a test that appends the same move
   twice through the record store (or drives the collision path).

9. **No fixture sets `git HEAD` apart from the pushed head, so the reason the claimed read uses the
   push record is not pinned.** Severity: low.
   `_claimed` (`test_read_build_result_usecase.py:295-315`) defaults `git=_read_git(head=PUSHED, …)`,
   so git HEAD and the pushed head are the same commit in every committed test. The stale-push test
   catches a regression to `git HEAD` in `_pass`, but the case the change exists for — a worktree ahead
   of its push — is absent. I checked it in the export (git HEAD a newer commit, `origin/<branch>` at
   the pushed head): the code writes the in-review result at the pushed head, which is correct. Fix:
   add that fixture.

10. **`_pass` reads `git HEAD` for every non-claimed run log, before the state test, so parked,
    merged and reviewing runs pay a `git rev-parse` each tick.** Severity: low.
    `read_build_result_usecase.py:216-217` calls `self._head(run)` for every state that is not
    `claimed`, then `:224-226` returns for all of them except `building`. One subprocess per Story log
    per 60 s loop, for runs that are never read. Fix: compute the head after the `building` check.

11. **Dead injected dependency and dead constant in the new use case.** Severity: low.
    `AnnounceSetupReadyUseCase` takes `now` (`announce_setup_ready_usecase.py:52`) and stores `self._now`
    (`:59`), and never uses it (all time comparisons use `Record.time`); the tests pass a lambda
    (`test_announce_setup_ready_usecase.py:938`). `RUN_STATE = "run-state"` (`:20`) is unused. Delete
    both (AGENTS section 10, Dead Code / Speculative Generality).

12. **Docstrings left stale by the change.** Severity: low.
    `DeliveryController.build_result` still says "every `building` Story"
    (`delivery_controller.py:56-57`) — the pass now also reads a live `claimed` run. The
    `timer_entries` docstring lists "the refresh …, then the result read, then the reconcile …"
    (`delivery_module.py:19-22`) and omits the new `delivery.setup-ready` entry that sits between the
    two. The design row says "For a `kind: setup` Story whose every result at its PR head passed"
    (`modules.md:182`) and omits the two conditions the rule enforces (the run still `validating`, the
    Validator `idle`), which is exactly the pair that causes finding 1.

13. **A validated setup run whose PR has gone is re-read twice a minute, indefinitely.**
    Severity: low.
    Once the User merges the Setup PR (or closes it), `find_pr` answers None and the loop logs an
    info line and returns (`announce_setup_ready_usecase.py:105-108`); the run stays `validating`
    until the `main → staging` sync moves it. Until then every tick spends `find_pr` + `read_pr`
    (and the pushes scan) on a PR that cannot come back. Fix: treat "no open PR for the Story's
    branch and its head is merged/closed" as a settled row, or check `run.pr`/the merge record first.

## What was checked and held

- AC 1 chain (claimed + live Dev → pushed head after the claim → runner move → result → DM item) holds;
  the 9.15 tests pass, and a mutant that returns `_pass` to `self._head` for a claimed run turns two
  tests red.
- `validation_passed` keys holdout results as the review gate does (`review_packet.py:166-187`), so a
  Scenario and a criterion with one id stay apart; a result at another SHA is ignored; a busy Validator
  fails the rule; `Session.status` is a `SessionStatus` in production (`json_registry_repository.py:74`),
  so the `is` comparison is sound.
- `GitHubApi.assign` sends `gh pr edit <n> --add-assignee <login> --repo <r>` with `write=True`;
  `find_pr` lists open PRs by head; the `read_pr` head check blocks a moved head; the marker key
  `setup-ready:<story>:<full sha>` matches the UAT grep.
- Every test name the spec's AC-to-test table lists exists exactly once; `check_states.py` (25/25/4/5)
  and `check_gh.py` (34/18/0) pass in the export; `config.py:56` is `user_github_login`.
- Not verified: UAT `TC-9.15-01` (not run by the builder; the leader's job), and the live court's
  behaviour under finding 1 (needs the VM run).
