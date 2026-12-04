# Review — Edge Cases Hunter, round 1 — Story 9.3

Object: `git diff 074e9df..2d013e7` on `feat/9-3-build-result-waits`. Story `epics.md:2266-2296`,
CAP-3 (`SPEC.md:53-68`). Lens: Edge Cases Hunter only. No file edited.

Method: every branch of the changed hunks traced against its callees (`git`, `gh`, wake handler,
tick, stop order, config loader) and its tests. Only unhandled paths are listed.

## Findings

### 1. HIGH — the wait's start is keyed by Story, not by attempt or head

- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:106`
  `self._first_seen: dict[str, datetime] = {}`
- `read_build_result_usecase.py:210`
  `first_seen = self._first_seen.setdefault(story_id, now)`

**Failing scenario.** Attempt 1 reaches `in-review` with no PR at a turn end, so the wait starts at T.
The Dev session then dies. `execute_loop` reads the run first (`:155-157`) and keeps the wait. The same
loop's `ReconcileRunsUseCase` re-dispatches the `building` run with no live Dev and no result
(`reconcile_runs_usecase.py:92-108`). The new attempt claims at a new `lab_loop` and may commit a new
head. When its first `in-review` read finds no PR yet (the AC1 case), `setdefault` returns T from the
old attempt. If `now - T >= build_pr_wait_min`, `pr_wait_outcome` answers `blocked`, `no PR at <new
head>` on the first read. The Dev session ends and the Story goes back for a PR that was never given
its wait. A re-claim by the DM while a wait runs has the same effect.

**Smallest fix.** Key the sighting by head as well as Story:
`seen = self._first_seen.get(story_id); if seen is None or seen[0] != head: seen = (head, now);
self._first_seen[story_id] = seen` and pass `seen[1]`.

**Real.** The crash → reconcile → new attempt path is a core reliability path (J20), and the read pass
runs before the reconcile in every loop.

### 2. MEDIUM — the PR state is not checked after `find_pr`

- `read_build_result_usecase.py:240`
  `return self._github.read_pr(pull.number).head_sha == head`

**Failing scenario.** `find_pr` answers an open PR (`github_gh_api.py:100`, `--state open`). The User
closes the PR, or a merge lands, before `read_pr` returns. `read_pr` still reports `head_sha == head`
and `state == "CLOSED"`/`"MERGED"`, so `_pr_at_head` answers True. The runner writes `in-review`, ends
the Dev session, and wakes the Validator to validate a PR that no longer takes review. The report
itself lists this as an open question (`report-build-9-3.md:108-109`).

**Smallest fix.** `pull = self._github.read_pr(pull.number); return pull.state == "OPEN" and
pull.head_sha == head`.

**Real.** Narrow race between two `gh` calls; no test covers a non-open state.

### 3. MEDIUM — a `final-save` racing a stop start wins the shared key and loses the stop's reason

- `runtime/celestia/modules/sessions/usecases/confirm_final_save_usecase.py:59`
  `if shutdown is not None and shutdown.stopping:`
- `confirm_final_save_usecase.py:67` `self._end_dev_session(request.agent_id)`

**Failing scenario.** The hook process reads the stop file and sees no stop (or a finished one). The
runner then writes the stop (`StopSessionCommand` / `RestartOnSignalUseCase`). `_end_dev_session`
writes `session.ended` with `story-end` under `runner:session:<id>:end:<marker>`. `AdvanceStopUseCase`
(`advance_stop_usecase.py:160-161`) and `RefreshSessionStatusUseCase` (`:192-197`) keep the first
record for that key, so the stop's own `end_reason` (`stop`, `epic-restart`, `daily-run`) and its true
`final_save` flag are lost. `SPEC.md:68` requires "every session record keeps the stop's own reason
(J12)".

**Smallest fix.** Re-read the stop immediately before the append inside `_end_dev_session` and return
when a stop is now `stopping`; the stop stays the only writer for a stopped session.

**Real.** Narrow cross-process window, but the record is the DM's and the restart's evidence.

### 4. MEDIUM — a failed fetch or `gh` read becomes `blocked: no PR at <head>`

- `read_build_result_usecase.py:241-243` `except FactoryError as error: ... return False`
- `runtime/celestia/shared/domain/rules/build_result.py:112-113`
  `return BuildOutcome(BLOCKED, f"no PR at {head[:12]}")`

**Failing scenario.** The installation token is refused (`CF502`), the network is down (`CF501`), or
the keychain item is missing (`CF604`). `_pr_at_head` answers False, so the wait runs and then writes
`blocked` with the reason `no PR at <head>` and ends the Dev session, although the PR may exist. The
DM reads a false cause and sends the Story back for a PR that is already open. Deferred in
`report-build-9-3.md:99-100`; this review confirms it.

**Smallest fix.** Answer three states from `_pr_at_head` (proven / absent / read failed) and write the
`blocked` reason as the read failure, or do not count a failed read toward the wait.

**Real.**

### 5. MEDIUM — the late ring never fires for a recorded `blocked` head

- `read_build_result_usecase.py:257`
  `if record is None or record.fields.get("status") != IN_REVIEW: return`

**Failing scenario.** The wait expires and writes `blocked, no PR at H`. The PR for H appears later.
`_ring_late` returns on the status check, so neither the DM nor the Validator is rung for H. `SPEC.md:66-67`
says "When the PR for a head that already has a result appears, the runner rings the Delivery Manager
and the App Validator once for that head (J19)". The plan's G2 (`plan-9-3.md:32-35`) narrows that to
`in-review` and says "confirm with the leader"; the code has taken the narrowing.

**Smallest fix.** Decide G2 with the leader. If J19 stands, ring the DM and the Validator for any
recorded head whose PR appears (the DM item already names the blocked reason).

**Real.** Code follows the unconfirmed plan, not the SPEC.

### 6. MEDIUM — a runner restart loses the wait and can stall the Story

- `read_build_result_usecase.py:105-106` (the memory) and `:155-156`
  `if live_dev_session(...) is not None: return`

**Failing scenario.** The Dev's turn ended, so the wait is only in runner memory. The runner restarts.
The Dev session is still live, so `execute_loop` skips the run; the Dev is idle, so no `Stop` hook
fires again; no inbox item wakes it (the build-result item was never written). The wait is not
"restarted" (G1, `plan-9-3.md:28`): it disappears until something gives the Dev another turn, and the
Story can sit in `building` indefinitely.

**Smallest fix.** Persist the first sighting (the clean G1 fix) or let the loop read a `building` run
whose Dev session is live and whose spec is already `in-review` with no result.

**Real.** Accepted risk for the MVP, but the report's wording understates it.

### 7. LOW — the PR proof accepts only `story/` branches

- `read_build_result_usecase.py:231` `if not branch_is_ours(story_id, branch): return False`
- `story_worktree.py:51` `branch.startswith(f"{STORY_BRANCH_PREFIX}{story_id}-")`

**Failing scenario.** CAP-4 gives a `kind: setup` Story a `setup/<slug>` branch
(`SPEC.md:74-75`, `protected_path.py:94`). `branch_is_ours` answers False for it, so `_pr_at_head`
never proves the PR and every setup build blocks after the wait. Story 9.4 creates those branches; the
read path is shared.

**Smallest fix.** Select the prefix from the Story's `kind` (or from the recorded worktree branch),
not from the `story/` constant alone.

**Theoretical today, real when Story 9.4 lands.**

### 8. LOW — the Validator ring assumes a session that can be woken

- `read_build_result_usecase.py:381-382` `self._records.append(inbox_log(validator), item)` /
  `self._wake(validator)`

**Failing scenario.** No live Validator: `WakeAgentHandler` logs `no session to wake` (or a non-IDLE
status) and returns (`wake_agent_handler.py:91-94`). The item is written, and its presence is the
late-ring marker (`:260`), so no later pass retries the wake. The common dead-Validator case is
recovered by the tick's resume of a non-Dev session and the D16 re-wake; a Validator that cannot be
resumed (retry budget spent) or has no registry entry leaves the in-review result unread and the run
unvalidated, and the new code adds no health problem for it (CAP-5 owns that check).

**Smallest fix.** Check a live Validator before writing its item; skip the item so the late ring writes
it once one is live.

**Real, but mostly covered by the existing resume and re-wake.**

### 9. LOW — a config read failure inside the wait is uncaught in the hook path

- `read_build_result_usecase.py:216`
  `self._config.load().factory.timeouts.build_pr_wait_min`

**Failing scenario.** A mid-run edit makes `factory.toml` invalid. `TomlConfigRepository.load` raises
`FactoryError CF608` (`toml_config_repository.py:18-20`). `_await_pr` does not catch it, so the `Stop`
hook fails instead of waiting; no result is written and every turn end repeats the failure. The loop
path catches it per Story (`:144-146`), the hook path does not.

**Smallest fix.** Read the config once at construction, or put the load in the same guarded block as
`_pr_at_head`.

**Real** in a degraded-config state.

### 10. LOW — evidence moves on every pre-build turn end

- `read_build_result_usecase.py:172` `evidence = self._keep_evidence(worktree, story_id)`

**Failing scenario.** AC4 makes a turn end at `draft`/`ready-for-dev`/`in-progress` reach this line.
A background subagent still building has its `bmad-build-auto-result-*.md` or `*.patch` moved to
`.factory/runs/<story>/` mid-run. A write after the move recreates the file in the worktree; a read of
the old path fails.

**Smallest fix.** Move the evidence only after `build_outcome` answers a non-None outcome.

**Real**, widened by the AC4 change (the old code reached it only on a new head).

## Hunted and handled

| Scenario | Where handled |
| --- | --- |
| PR opened at another head | `:240` compares `read_pr(...).head_sha` with `head`; test `test_should_write_no_result_when_the_remote_branch_lags_head_even_with_an_open_pr` |
| Remote branch missing | `:235` `ref_sha(...) != head` → wait; `fetch --prune` drops a deleted ref |
| Wait boundary at exactly `build_pr_wait_min` | `build_result.py:112` uses `>=`; `test_should_answer_the_wait_state_...` covers 0/14/15/16 |
| Missing `[timeouts]` table | `TimeoutSettings` defaults 5/15/5; `test_should_keep_rd_1_defaults_...` |
| `build_pr_wait_min = 1` | schema `minimum: 1`, `timedelta(minutes=1)`; no off-by-one |
| Malformed `[timeouts]` table | schema rejects it with `CF608` (`factory-config.schema.json`, `additionalProperties: false`); see finding 9 for the hook path |
| Two Labs, two Dev sessions in one loop | `_first_seen` is Story-keyed and `lab_id` comes from each run; `_pass` iterates run logs; no shared mutable state |
| `session.ended` twice with different reasons | first record wins by the shared request id (`refresh:192-197`, `advance_stop:160-161`); the new writer is finding 3 |
| Same head after a send-back | `lab_loop` increments on `(building, claimed)` (`run.py:45`), so a new result id and a new ring are written; intended |

## Notes

- No edit made. Findings are for the leader's triage.
- `report-build-9-3.md:108-109` already raises finding 2; `:99-100` already defers finding 4.
