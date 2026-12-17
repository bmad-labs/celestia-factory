# Story 1.20 review, round 2: Verification Gap Finder

State checked: worktree `ce4e7d19`. `test_start_factory_usecase.py`: 91 passed. Method: 20 source mutants run on the file's worktree/skill/live/stale/merged tests, each restored after the run (`git status` shows no source edit).

## Round-1 gap closure

| Gap | Status | Evidence |
| --- | --- | --- |
| VG1 CLEAN_CURRENT never closes problem | Closed | `test_should_close_the_stale_problem_when_the_worktree_already_equals_staging` (test file ~1409). Mutant M4 (remove only after a reset) goes red. |
| VG2 own commit contained in staging | Closed | Mutant M17 (drop the `merge_base(staging, HEAD) == head` clause) goes red. Squash path: M9, M10 red. |
| VG3 unreadable HEAD / origin/staging | Closed | `..._when_head_cannot_be_read`, `..._when_origin_staging_cannot_be_read`. Mutant M8 (guard `if False`) goes red. |
| VG4 missing worktree skips refresh | Closed, name misleading | `test_should_close_the_stale_problem_when_the_start_creates_the_worktree` kills M5. See Other findings for the fake-git test name. |
| VG5 staged file counts as dirty | Closed | `test_should_count_a_staged_new_file_as_a_change_when_the_start_runs` (real git, `git add`, asserts "1 uncommitted change"). Not mutated; it asserts the file survives and the problem opens. |

Also red as expected: M6 (running skip off), M7 (no detach), M11 (no FactoryError catch), M12 (own-needs filter off), M13 (stale note dropped), M14 (lock check dropped), M20 (dirty remedy text).

## Findings

### Merge-record kind filter is not verified

- **Changed surface:** `start_factory_usecase.py` `_merged_heads`: `for record in records if record.kind == REQUEST_DONE`.
- **Impacted consumer or site:** `_held_by_staging` (`start_factory_usecase.py:431-439`) decides whether a worktree commit is dropped by `reset_hard`.
- **Existing test evidence:** `Regression gap`. `_record_merge` (test file ~1105) writes only `request.done` records. Tests that use it: the squash-merge, commits-before-merged-head and commit-after-merged-head cases. No test writes a record of another kind with a `merge:` outside_key. Mutant M15 (`if True`) passes 37 of 37 selected tests.
- **Missing verification:** a record of another kind (for example a request that was accepted or failed) with `outside_key = merge:7:<sha>` must not count as merged.
- **Demonstration:** drop the kind filter; any non-done record carrying a merge key makes an unmerged Agent commit look merged, and the next start resets the worktree and drops the commit. No test fails.
- **Consequence:** an Agent's unmerged commit can be discarded on the next start.
- **Disposition:** `patch` — add a test that writes a non-`request.done` record with the merge key for the Agent's commit and asserts the worktree stays and `worktree-stale:po` opens.

### Malformed merge key and unreadable request log are not verified

- **Changed surface:** `_merged_heads`: `key.count(":") == 2` and `except FactoryError, OSError, KeyError, TypeError, ValueError: return ()`.
- **Impacted consumer or site:** `_held_by_staging` and so the whole start (a raise here would abort `execute`).
- **Existing test evidence:** `Regression gap`. Mutant M19 (drop the count guard) and M18 (catch nothing) both pass 37 of 37 selected tests. No test writes a malformed key or a broken `requests.jsonl`.
- **Missing verification:** (a) a `request.done` with a key such as `merge:7` or `merge:7:abc:x` is ignored (no IndexError, no wrong sha); (b) a corrupt `requests.jsonl` leaves the worktree alone and the start still finishes.
- **Demonstration:** remove the guard or the except; a bad record crashes the start or lets a wrong sha count as merged.
- **Consequence:** a start refusal, or a dropped commit, on a damaged log.
- **Disposition:** `patch` — two small real-git tests; `defer` is acceptable for the count guard alone.

### Running-Agent note in the CF614 refusal is not verified

- **Changed surface:** `start_factory_usecase.py` `_prepare_work_clone`: `notes[role] = f"Its Agent is running, so the start left {worktree} alone. ..."`.
- **Impacted consumer or site:** `_check_skills(request, stale_notes)` -> `role_skill_message(..., stale_notes.get(role))`.
- **Existing test evidence:** `Broken-verification gap`. The two live-session tests (`..._when_its_agent_session_is_live`, `..._keep_an_open_stale_problem_...`) assert HEAD and health only. The skill-refusal test asserts the note for a dirty worktree only ("1 uncommitted change"). Mutant M16 (store the running note under another key) passes 37 of 37.
- **Missing verification:** a live Agent plus a missing skill: the CF614 message contains "Its Agent is running".
- **Demonstration:** the running note is lost; the refusal then tells the User to "push or discard its work", wrong for a running Agent.
- **Consequence:** a misleading remedy text.
- **Disposition:** `defer` — text only; add one assertion when the next test in this area is touched.

## Other findings

- `test_should_skip_the_reset_of_a_missing_role_worktree_when_the_start_runs` (test file ~1348) lists `WORK / "po"` in `repositories`, so po is not missing. It asserts that po IS reset. Name and body disagree; the skip is proved by `test_should_close_the_stale_problem_when_the_start_creates_the_worktree` and the older order tests.
- `_live_po(registry_sessions=True)` has an unused parameter.

## Verdict

All five round-1 gaps (VG1-VG5) are closed by tests that fail under mutation. Three new gaps: `_merged_heads` kind filter (patch), `_merged_heads` malformed key and unreadable log (patch/defer), running note in CF614 (defer).
