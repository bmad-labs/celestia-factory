# Report — builder 9.15

Story: `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md`. Plan: `plan-9-15.md`.
Branch `feat/epic-9-reliability`. Implement phase only; review is the leader's.

## What was built

- **T1, AC 1 read.** `ReadBuildResultUseCase` reads a run in `claimed` while its Dev session is live, and
  takes that run's head from `pushes.jsonl`, not from `git`: the newest `branch.pushed` of the Story whose
  time is after its newest claim. `execute` passes `live=True` for the Stop hook; a claimed run with no
  push after the claim reads nothing and leaves the run to `ReconcileRunsUseCase`. A lost stop is retried
  at the same head.
- **T2, AC 1 move.** `RUN_STATE_MOVES` values are writer sets; `(claimed, building)` allows `dev` and
  `runner`. The runner appends `run.state-changed` keyed `runner:building:<story>:<head>` before the
  result, with `story_id`, `from`, `to`, `lab_id`, `sha`, `lab_loop`, `review_cycle`. A refused move or a
  failed append logs and the read still runs. The Stop hook writes no move.
- **T3, AC 2 rule.** New pure rule `shared/domain/rules/validation_passed.py`: `validating` with a
  `validated_sha`, every `holdout_results` entry at that sha `pass`, and the Lab's App Validator `idle`.
- **T4.** `GitHubApi.assign(number, login)` and `GitHubGhApi.assign` (`gh pr edit <n> --add-assignee
  <login>`, a write).
- **T5, AC 2 loop.** New `AnnounceSetupReadyUseCase.execute_loop()`: setup Story whose validation passed,
  PR found with `find_pr(branch)` from the `branch.pushed` at `validated_sha`, `read_pr` must answer
  `OPEN` at that head, then assign the User and post one comment keyed `setup-ready:<story>:<sha>`.
  Registered as `delivery.setup-ready` after `delivery.build-result`; wired in `runner_app.py`.

## Design and spec corrections (approved detail proposals)

- `04-egress-api/github.md`: Commands row and Field sources row for `gh pr edit --add-assignee`.
- `01-project-structure/shared-domain.md:132`: `assign(n, login)` in the `GitHubApi` list.
- `01-project-structure/modules.md`: `building` in the delivery Writes list; the live-claimed read and
  pushed head in the `ReadBuildResultUseCase` cell; `AnnounceSetupReadyUseCase` Returns `—`.
- `spec-9-15:117`: `find_pr(branch)` from the `branch.pushed` at `validated_sha`; `config.py:56` on the
  next line.

Design checks run from `designs/`:

- `check_gh.py`: `commands 34, subcommands 18, problems 0`.
- `check_states.py`: `Story run state: table 25 edges, diagram 25 edges`; `Help Request 4/4`;
  `Escalation 5/5`.

No other renderer ran; no source file under `02-factory-records/` or `03-ingress-api/` changed.

## Gates, in AGENTS 9 order

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1180 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `7014 passed` in 419.88 s, `rc=0` |
| `node --test "installer/**/test_*.mjs"` | `tests 37, pass 37, fail 0` |

## Mutants, in an exported copy (`/tmp/cf-mut-9-15`, removed after)

1. **Claimed read.** Restored the pre-9.15 gates: `_pass` reads only `building` and `_read` returns unless
   `building`. Red: `test_should_write_an_in_review_result_when_a_claimed_run_with_a_live_dev_pushed_2fde47a`
   and `test_should_write_a_blocked_result_on_the_stop_hook_when_a_claimed_runs_dev_pushed` (2 failed).
2. **Building move key.** `runner:building:<story_id>:<head>` → `runner:building:<story_id>`. Red:
   `test_should_write_the_building_move_keyed_on_the_head_when_a_live_dev_pushed_from_claimed` (request id
   `runner:building:4-5` vs the head).
3. **Announce once.** Deleted the `find_comment` early return. Red:
   `test_should_assign_the_user_and_comment_once_when_setup_readme_passed_at_42452415` and
   `test_should_post_no_second_comment_when_the_marker_is_on_the_pr`.

## Deferred work

No entry closed. The 9.20 deferral "a `branch.pushed` append that fails after a successful push leaves no
record" still hides the move, the result and the announce; unchanged and not closed here.

## Verification status

Built; UAT `TC-9.15-01` NOT RUN by the builder (leader runs it on `factory-lab`). No file under
`.ai-aftifacts/planning-artifacts/` except the four approved design documents changed. The dirty
submodule pointers under `tests/uat/run/` were left as found.
