# Verify report — Story 9.3: The build-result waits for the PR and wakes the App Validator

Round 2. Verifier subagent `verifier-9-3`, independent of the builder.

**Object.** Branch `feat/9-3-build-result-waits`, head `e638799`, base `074e9df`. The round-1 fix is
`e638799`; its source is `triage-9-3-r1.md`.

**Method.** All gates and mutations ran in exported copies of `e638799`
(`git archive e638799 | tar -x -C …`), never in the builder tree:

```
/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-3-r2        gates
/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-3-r2-mut    mutations
```

Every mutated file was restored and its SHA-256 re-checked against `e638799` after each run. Both exports
are removed at the end of this pass.

## Verdict

**PASS.** T1–T12 are fixed and each is protected by a test that fails when its code is broken. The seven
ACs hold. Gates match the Story record. No Medium or High finding; four observations, no action needed for
this Story.

## Gates (in the gate export, counts from the run)

| # | Command | Count | Result |
| --- | --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | 1137 files already formatted | PASS |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | All checks passed! | PASS |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6065 passed, 0 failed** (582.69 s) | PASS |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail | PASS |

Targeted suites: `test_read_build_result_usecase.py` **49 passed**; `test_confirm_final_save_usecase.py`
plus `test_refresh_session_status_usecase.py` **47 passed** — the Story record's counts.

## Triage rows T1–T12

| Id | Verdict | Evidence |
| --- | --- | --- |
| T1 | PASS | `execute` calls `_read(prove=False)` (`read_build_result_usecase.py:130`); an `in-review` outcome returns at `:202-203` before `_await_pr`. The only `_pr_at_head` call sites are `:231` and `:295`, both behind `prove`. Test `test_read_build_result_usecase.py:514` asserts no `fetch`, no `find_pr`, no `read_pr`, no result. A `blocked` hook read still writes and stops with no network: measured by a direct script (`blocked`, no fetch, no `gh` lookup, `WakeAgentCommand` + `StopSessionCommand`). |
| T2 | PASS | `_pass` stops the Dev agent when a result at HEAD exists and the session lives (`:160-162`). Test `:916` runs two passes and asserts two `StopSessionCommand`s. `StopSessionUseCase._join` keeps an existing step (`stop_session_usecase.py:78-80`), so the repeat is idempotent and does not reset the notice. |
| T3 | PASS | `_first_seen: dict[tuple[str, str], datetime]` (`:107`), `_forget_wait` drops earlier heads (`:247-252`). Test `:634` waits at HEAD, re-dispatches at `7c1d2e3f…`, and writes nothing at +16 min. |
| T4 | PASS | Test `:662` now asserts the wake list at `:689`. Deleting the marker guard (`:293-294`) makes it red; the control below shows the assertion is the protection. |
| T5 | PASS | New test `test_refresh_session_status_usecase.py:691` runs the real tick after the final save and asserts one record with `story-end` and no command. |
| T6 | PASS | `_pr_at_head` requires `state.state == OPEN` (`:276`). Test `:552` with `CLOSED`. |
| T7 | PASS | A `FactoryError` answers `None` (`:273-275`) and `_await_pr` returns `None` (`:232-234`), so the wait continues. Test `:618` fails the read at +16 min and writes nothing. |
| T8 | PASS | `_evidence` per `(story_id, head)` (`:109`, `:185-186`, `:209-211`, `:332-345`). Test `:713` runs the hook then the loop and the result carries both paths. |
| T9 | PASS | `ConfirmFinalSaveRequest.session_id` from the caller (`confirm_final_save_request.py:29`); the Dev is matched by agent id and session id (`confirm_final_save_usecase.py:78-86`). Test `test_confirm_final_save_usecase.py:241`. |
| T10 | PASS | The stop is re-read before the write (`:89-91`). Test `:271` with a stop that appears after the first read. |
| T11 | PASS | The wait reads `self._config.load().factory.timeouts.build_pr_wait_min` (`:240`). Test `:584` with `wait_min=2` blocks at exactly 2 min. |
| T12 | PASS | `state.head_sha == head` (`:276`). Test `:540` with the branch at HEAD and the PR at `BASELINE`. |

T13 is leader-owned and sits in the working tree, not in `e638799` (`plan-9-3.md` now says `NOT RUN`).
T14–T18 are recorded in the Story record's deferred list with their owners, as the triage requires.

## Mutations (in the mutation export)

| Mutation | Test | Observed |
| --- | --- | --- |
| Hook proves the PR: `execute` calls `_read(prove=True)` | `:514` | **FAILED** — `assert case.results() == []` at `:522`; the hook wrote one `run.build-result` |
| Retry deleted: `if prove and live: StopSessionCommand` removed | `:916` | **FAILED** — `Right contains 2 more items, first extra item: StopSessionCommand(agent_id='lab-1-dev', end_reason='story-end')` at `:940` |
| Wait keyed by Story again: `setdefault((story_id, "any"), now)` | `:634` | **FAILED** — `Left contains one more item: Record(... 'reason': 'no PR at 7c1d2e3f4a5b')` at `:659` |
| Marker guard deleted (`:293-294`), wake assertion kept | `:662` | **FAILED** — `Left contains 2 more items, first extra item: WakeAgentCommand(agent_id='delivery-manager', item='build-result', message=None)` at `:689` |
| Control: guard deleted **and** the wake assertion removed | `:662` | **1 passed** — proves the new assertion is what protects the guard |
| Tick does not answer the first record: `_end`'s request id gains `:{end_reason}` | `test_refresh_session_status_usecase.py:691` | **FAILED** — `ValueError: too many values to unpack (expected 1, got 2)` at `:702` |
| T6: `state.state == OPEN` dropped | `:552` | **FAILED** |
| T7: `return None` on a read fault changed to `return False` | `:618` | **FAILED** |
| T8: `_kept_evidence` returns only this read's `moved` | `:713` | **FAILED** |
| T9: session-id match dropped (`and True`) | `test_confirm_final_save_usecase.py:241` | **FAILED** |
| T10: the write-time stop re-read removed | `test_confirm_final_save_usecase.py:271` | **FAILED** |
| T11: the wait hard-codes `15` | `:584` | **FAILED** |
| T12: `head_sha == head` dropped | `:540` | **FAILED** |

## AC verdicts

| AC | Verdict | Named test(s) and `file:line` |
| --- | --- | --- |
| 9.3-1 | PASS | `test_read_build_result_usecase.py:498` (hook then loop: no result, no command, no item), `:514` (no network in the hook), `:528` (remote lags HEAD) |
| 9.3-2 | PASS | `:471` (result at HEAD, `story-end`, DM and Validator items and wakes), `:455`, `:916` (lost stop retried) |
| 9.3-3 | PASS | `:565` (`blocked`, `no PR at <head>`, 15 min), `:584` (2-minute setting), `:604` (nothing at 14), `:618` (read fault waits), `:634` (new head waits again), `shared/domain/rules/test_build_result.py:307` |
| 9.3-4 | PASS | `:251` (three statuses), `:382` (uncommitted flip at `in-progress`), `test_build_result.py:79-93` (rows) |
| 9.3-5 | PASS | `:662` (item and wake counts over three passes), `:695` (`blocked` head not rung) |
| 9.3-6 | PASS | `test_confirm_final_save_usecase.py:165`, `:241` (stale session), `:257` (same session twice), `:271` (stop wins), `:214`, `:227`; real tick at `test_refresh_session_status_usecase.py:691` |
| 9.3-7 | PASS | `test_set_run_state_usecase.py:1097` (`building → validating`), `:945`, `:966`, `:984`, `:1040` (`CF304`); no change this Story |
| config | PASS | `test_load_config.py:461` (table read), `:480` (RD-1 5/15/5) |

## Hook budget

`execute` reaches no network: `_pr_at_head` is only called from `_await_pr` (`:231`) and `_ring_late`
(`:295`), the latter only under `if prove:` (`:180-181`), and `_await_pr` returns at `:226-228` for any
outcome that is not `in-review`, so the in-review hook read returns at `:202-203`. Its local work is the
registry read, `ref_sha`, the evidence move, `ls_tree`/`file_at`, `changed_paths` and, for a written
verdict, `status`, `_write` and `_ring`. `hooks.md:14` budgets the runner answer at 2 s; the T1 test's
setup, call and teardown were each under 5 ms (`--durations`), and the direct blocked-path script ran in
well under a second.

## Contract checks

| Check | Evidence | Result |
| --- | --- | --- |
| No new `inbox.item` value; Validator item uses `build-result` | no design change in `git diff 2d013e7 e638799`; `read_build_result_usecase.py:419-430`; asserted at `:485-492` | PASS |
| `build_pr_wait_min` from the config service, RD-1 default 15 | `:240`; `shared/domain/entities/config.py:36` | PASS |
| `[timeouts]` schema byte-equal to the shipped copy | unchanged since round 1; SHA-256 `40a478eb…` for both files | PASS |
| UAT stays `NOT RUN`, never `BLOCKED` | `tests/uat/` untouched in `e638799`; case and plan row unchanged | PASS |
| Story record counts | 1137 / clean / 6065 / 36; targeted 49 and 47 — all reproduced | PASS |

## Findings

1. **Observation — stale wait and evidence keys.** `_first_seen` and `_evidence` keep an entry for an
   earlier head until an outcome leaves `in-review` (`_forget_wait` at `:247-252` is not called on the
   in-review path). Memory only, bounded by the heads of one Story; no behaviour effect.
2. **Observation — the old AC6 test name.** `test_should_keep_the_story_end_record_when_the_window_closed_tick_names_the_same_launch`
   (`test_confirm_final_save_usecase.py:187`) still names a tick it does not run; the real tick test now
   exists at `test_refresh_session_status_usecase.py:691`. Cosmetic.
3. **Observation — the sequence diagram.** `01-claim-and-build.puml:92-108` draws the `Stop` hook writing
   the result; the code now proves and writes in the loop. AD-6 (`spine:236`, "on the `Stop` hook or at the
   next runner loop") and `modules.md:178` allow the loop, and triage T1 requires it, so this is not a
   design conflict — the diagram is incomplete for the in-review path. Owner: the next design doc pass.
4. **Observation — the verified tree is the commit.** `plan-9-3.md` and
   `current-situation-epic-9.md` are modified in the working tree (the leader's T13 wording); they are not
   part of `e638799`. This report verifies `e638799` only.

## Limits

The fakes prove the decisions. No real `gh` read, no real `git fetch`, no court turn and no runner restart
ran in this pass. The UAT is not run and cannot be settled on the host.
