# Report — builder 9.15, fix round 1

Story: `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md`. Triage: `triage-9-15-r1.md`.
Base `0c336f02`. Branch `feat/epic-9-reliability`. Implement phase of the fix round only.

## Rows fixed

| Row | Fix |
| --- | --- |
| R1-15-1 | `validation_passed` no longer needs the run in `validating`: it fires on `validated_sha` + every keyed result `pass` + an `idle` Validator, so a parked, reviewing or re-claimed run is still announced once. The building move is keyed `runner:building:<story>:<head>:<lab_loop>:<review_cycle>` and the result `runner:build:<story>:<head12>:<lab_loop>:<review_cycle>`, so a Review Cycle send-back's no-op push neither reuses the earlier attempt's id (`CF104`) nor loses the result and the DM ring. |
| R1-15-2 | `_claimed_head` takes the newest push of the worktree's **own** branch: `story/<id>-…` or the `setup/<slug>` branch `worktrees.json` records. A side branch that carries the Story id is ignored. |
| R1-15-3 | New `live_story_dev` requires `session.story_id == story`; `_pass` uses it, so an entry with no `story_id` never stops the Lab's Dev on another Story. `live_dev_session` keeps its wider answer for the dispatch guard. |
| R1-15-4 | The announce requires `OPEN`, `head_sha == validated_sha`, `not is_draft` and `base_branch == "main"`. A PR that is merged or closed — the run's `pr` field says so, or the loop saw the PR open at that head and no longer finds it — is settled in memory and never polled again. |
| R1-15-5 | The Stop hook reads the run log first and reads `pushes.jsonl` only for a `claimed` run; a `building` turn end reads none. The loop still reads it once per tick. |
| R1-15-6 | `_write_building` sends `RecordRunCostCommand(story, "building", <move request id>)` after the append, as `SetRunStateUseCase._cost` does; a refusal is logged and never hides the read. |
| R1-15-7 | `FakeSetupGitHub.find_pr` records its branch; a test asserts the recorded `setup/add-readme`, and another holds only a push at another SHA and asserts no lookup. |
| R1-15-8 | Resolved by R1-15-1: the state guard the row asked to pin is the guard the announce fix removes. Tests now pin the new rule — a parked run passes, a run with no `validated_sha` fails. |
| R1-15-9 | The once-test asserts `Ready for you to merge into main.` |
| R1-15-10 | Partial-validation accepted-limit test; `setup_ready` controller test; assign-failure retry test; store request-id idempotency test; git-HEAD-ahead fixture; `_head` read only for a run that is read or retried; dead `now`/`RUN_STATE` deleted; controller and `timer_entries` docstrings corrected; poll stop in R1-15-4. |

Not changed, by boundary: the `AnnounceSetupReadyUseCase` row in `designs/01-project-structure/modules.md`
still omits the `idle` condition. The design package was not touched this round beyond the four approved
G1–G4 corrections already in `0c336f02`; it needs a correct-course clause if the row must name `idle`.

## Gates, in AGENTS 9 order

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1180 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `7070 passed`, `rc=0` |
| `node --test "installer/**/test_*.mjs"` | `tests 37, pass 37, fail 0` |

## Mutants, in an exported copy (`/tmp/cf-mut-9-15-r1`, removed after)

1. **R1-15-1a** — restore `run.state is RunState.VALIDATING` in `validation_passed`. Red:
   `test_should_announce_when_the_dm_moved_the_run_after_the_validation_passed[parked|reviewing|claimed]`
   (3 failed).
2. **R1-15-1b** — drop `review_cycle` from the building-move key. Red:
   `test_should_write_a_new_result_when_a_send_back_push_repeats_the_head`
   (`runner:building:4-5:2fde47a…:0` vs `:0:1`).
3. **R1-15-2** — drop the push-branch comparison. Red:
   `test_should_skip_a_push_of_another_branch_when_the_claimed_head_is_read`.
4. **R1-15-3** — use `live_dev_session` in `_pass`. Red:
   `test_should_ignore_a_live_dev_entry_that_names_no_story` (two `StopSessionCommand`s).
5. **R1-15-4a** — drop `is_draft`/`base_branch`. Red:
   `test_should_do_nothing_when_the_setup_pr_is_a_draft` and `…_the_setup_pr_targets_another_base`.
6. **R1-15-4b** — drop the settled-PR check. Red: `test_should_stop_polling_when_the_setup_pr_is_merged`
   (`find_pr` 2 calls vs 1).
7. **R1-15-5** (extra) — read the push log unconditionally in `execute`. Red:
   `test_should_read_no_push_log_when_the_hook_reads_a_building_run` (1 vs 0 reads).

## Verification status

Built; UAT `TC-9.15-01` remains NOT RUN (leader's run). No file under
`.ai-aftifacts/planning-artifacts/` was edited this round. Other Stories' uncommitted work in the live
tree (`report-verify-9-19.md`, the board-owner design rows) was left as found and not staged.
