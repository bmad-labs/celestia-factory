# Verify report — Story 9.3: The build-result waits for the PR and wakes the App Validator

Final, close gate. Verifier subagent `verifier-9-3`, independent of the builder.

**Object.** Branch `feat/9-3-build-result-waits`, head `b1a51a9`, base `074e9df`. The targeted final fix is
`b1a51a9`; its source is `triage-9-3-r4.md`.

**Method.** All gates and mutations ran in exported copies of `b1a51a9`
(`git archive b1a51a9 | tar -x -C …`), never in the builder tree:

```
/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-3-final        gates
/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-3-final-mut    mutations
```

The mutated file was restored and its SHA-256 re-checked against `b1a51a9` (`c72c467a…`). Both exports are
removed at the end of this pass.

## Verdict

**PASS on the code, gates and ACs. Safe to merge.** H1–H3 and L1 hold, the four required mutations go red,
the seven ACs pass, and the hook still makes no network call. One Low finding: the Story record states the
final count but does not name the head `b1a51a9` (item 5 below).

## Gates (in the gate export)

| # | Command | Count | Result |
| --- | --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | 1137 files already formatted | PASS |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | All checks passed! | PASS |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6081 passed, 0 failed** (362.38 s) | PASS |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail | PASS |

Targeted: `test_read_build_result_usecase.py` **65**, `test_build_result.py` **39** — 104 together, as the
record and build report say (`test_confirm_final_save_usecase.py` 15 and `test_load_config.py` 40 unchanged).

## Triage rows H1–H3 and L1

| Id | Verdict | Evidence |
| --- | --- | --- |
| H1 | PASS | The use case takes `ClockApi` (`read_build_result_usecase.py:98`, `:111`); the wait compares `self._clock.awake_since(first_seen).total_seconds` with `wait_min * 60` (`:291`; `build_result.py:92-110`). Wired at `apps/runner_app.py:746` — `outside.clock(records)` builds `SystemClockApi(records)`, whose `awake_since` subtracts every logged `runner.sleep` interval (`system_clock_api.py:25-32`, `awake_duration.py`). Tests `test_read_build_result_usecase.py:667` (a 29-minute sleep inside a 30-minute span writes nothing) and `:683` (5 awake + 15 awake minutes blocks). |
| H2 | PASS | `_attempt(story_id, lab_id, lab_loop)` keeps only `session.started` records whose `story_id` equals this Story's before taking the newest (`:243-261`). Test `:907` puts another Story's newer session in the same Lab log and still blocks at this Story's 16-minute wait. |
| H3 | PASS | `first_seen = self._first_seen.setdefault(key, self._now())` now runs before `_pr_at_head` (`:283-291`), so a fault at the first read starts the clock while writing nothing. Test `:744` faults at the first read and blocks at a clean +16-minute read. |
| L1 | PASS | `_forget_story(story_id, keep)` drops the Story's wait and evidence keys (`:303-313`); called when the run is not `building` (`:173-174`) and on every loop read for a newer attempt (`:197-199`). Tests `:927` (older session key gone, newer one present) and `:944` (both maps empty after the run moves to `validating`). |

L2–L4 are accepted in the triage and need no code, as the record says.

## Mutations (in the mutation export)

| Mutation | Test | Observed |
| --- | --- | --- |
| Awake time replaced by wall time (`(self._now() - first_seen).total_seconds()`) | `:667` | **FAILED** — `AssertionError` at `test_read_build_result_usecase.py:680` |
| `story_id` filter dropped from `_attempt` | `:907` | **FAILED** — `ValueError` at `:920` (`[result] = case.results()` unpacked nothing) |
| `setdefault` moved after the proof read | `:744` | **FAILED** — the faulting first read started no clock, so the clean +16-minute read waited |
| Both `_forget_story` calls removed | `:927`, `:944` | **FAILED** — `AssertionError` at `:940` and `:958` |

The use case was restored to `b1a51a9` byte-equal (`c72c467a…`).

## AC verdicts

| AC | Verdict | Named test(s) and `file:line` |
| --- | --- | --- |
| 9.3-1 | PASS | `:534` (hook then loop: no result, no command, no item), `:550` (no network in the hook), `:564` (remote lags HEAD) |
| 9.3-2 | PASS | `:507` (result at HEAD, `story-end`, DM and Validator items and wakes), `:491`, `:1262` (lost stop retried), `:1292` (retried after `building`) |
| 9.3-3 | PASS | `:614` (15 min), `:633` (2-minute setting), `:653` (nothing at 14), `:667`, `:683` (awake time), `:703`, `:719`, `:744`, `:767`, `:786` (leave `in-review`), `:831` (new head), `:859` (fallback), `:887` (new session), `:907` (two Stories), `shared/domain/rules/test_build_result.py:307` |
| 9.3-4 | PASS | `:287` (three statuses), `:418` (uncommitted flip at `in-progress`), `test_build_result.py:79-93` |
| 9.3-5 | PASS | `:982` (item and wake counts over three passes), `:1015` (`blocked` head not rung) |
| 9.3-6 | PASS | `test_confirm_final_save_usecase.py:165`, `:241`, `:257`, `:271`, `:214`, `:227`; real tick at `test_refresh_session_status_usecase.py:691` |
| 9.3-7 | PASS | `test_set_run_state_usecase.py:1097`; `:945`, `:966`, `:984`, `:1040` (`CF304`) |
| config | PASS | `test_load_config.py:461`, `:480` |

## Hook local-only path

Direct script on the export:

```text
hook blocked: ['blocked'] fetch: [] gh: [] []
loop: ['in-review'] fetch: 1 gh: ['story/4-5-build'] [42]
```

`execute` calls `_read(prove=False)` and passes its own `session_id`; an `in-review` outcome returns before
`_await_pr`, and `_pr_at_head` is reached only from `_await_pr` (`:314` caller at `:290`) and
`_ring_late` under `if prove:`. The hook also does not call the clock or the sessions log (`_attempt` is
reached only when the caller leaves `attempt` out, which the hook never does). So `execute` reads the
registry, the run log, local git, the worktree and the inbox logs only, within the 2-second budget of
`hooks.md:14`.

## Item 5 — the Story record

| Check | Result |
| --- | --- |
| Names `b1a51a9` | **No** — it says reviewed head `c0fd9e3`, "with this round's fix commit on top" (`spec…:130-131`). The build report also names `c0fd9e3` as its base and no `b1a51a9`. A commit cannot name its own SHA; earlier rounds used the same shape. |
| States 6081 | **Yes** — top gate table (`spec…:152`) and the fix-round-4 section (`spec…:224`); the build report says 6081 too. |
| Targeted 65 / 39 | **Yes**, and both counts match the run. |

Finding 1 covers the missing head name.

## Findings

1. **Low — the Story record does not name the head `b1a51a9`.** It names the reviewed head `c0fd9e3` and
   describes the fix commit. The count (6081) and the targeted counts are present. A self-naming commit
   cannot hold its own SHA; the record can name it in the merge or a one-line doc touch. No code effect.
2. **Observation — the record's lead line reads "reviewed head `c0fd9e3`, with this round's fix commit on
   top", which is true but leaves the final head to the git log.** A reader who wants the verified SHA
   finds it only here.
3. **Observation — `_forget_story` prunes every other session key of the Story on each loop read**, so a
   hook-stored evidence list for a session that is not the newest is dropped. That is the intended L1
   rule (a newer session never inherits an older one's evidence) and the dead-session test covers it.

## Limits

The fakes prove the decisions. No real `gh` read, no real `git fetch`, no sleep/wake cycle, no court turn
and no runner restart ran in this pass. The UAT is `NOT RUN`, never `BLOCKED`; `tests/uat/` is untouched
since round 1.
