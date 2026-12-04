# Verify report — Story 9.3: The build-result waits for the PR and wakes the App Validator

Round 4, targeted final. Verifier subagent `verifier-9-3`, independent of the builder.

**Object.** Branch `feat/9-3-build-result-waits`, head `c0fd9e3`, base `074e9df`. The round-3 code is
`c0fd9e3`; its source is `triage-9-3-r3.md`.

**Method.** All gates and mutations ran in exported copies of `c0fd9e3`
(`git archive c0fd9e3 | tar -x -C …`), never in the builder tree:

```
/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-3-r4        gates
/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-3-r4-mut    mutations
```

The mutated file was restored and its SHA-256 re-checked against `c0fd9e3` (`c5cd31fd…`). Both exports
are removed at the end of this pass.

## Verdict

**PASS. Safe to merge.** G1–G8 hold, the four required mutations go red, the seven ACs pass, the hook makes
no network call and the loop does. No Low, Medium or High finding; three observations.

## Gates (in the gate export)

| # | Command | Count | Result |
| --- | --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | 1137 files already formatted | PASS |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | All checks passed! | PASS |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6075 passed, 0 failed** (361.18 s) | PASS |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail | PASS |

Targeted: `test_read_build_result_usecase.py` **59**, `test_build_result.py` **39**,
`test_confirm_final_save_usecase.py` **15**, `test_load_config.py` **40** — **153** together, as the
Story record and build report say.

## Triage rows G1–G8

| Id | Verdict | Evidence |
| --- | --- | --- |
| G1 | PASS | `_first_seen`/`_evidence` keyed `(story_id, attempt)` (`read_build_result_usecase.py:110-115`). The hook passes its own `session.session_id` (`:136`); the loop names the newest Dev launch in `_attempt` (`:238-251`), reading `record_source("sessions", agent_id=f"{lab_id}-dev")` and falling back to `f"loop:{lab_loop}"` only with no launch record. Test `test_read_build_result_usecase.py:807` starts a new session at the same HEAD and waits a full window; `:827` proves a new session does not inherit the dead one's evidence. |
| G2 | PASS | A proof fault returns before `setdefault`, so it writes nothing and changes no clock (`:265-268`). Test `:662` faults across the window then a clean read writes `blocked`; `:687` a fault then a PR writes the `in-review` result; `:728` the fault-then-run-out case. |
| G3 | PASS | The pre-verdict reset is `:217-219` (`if outcome is None: _forget_wait`). Test `:706` waits, returns the spec to `in-progress`, then to `in-review`, and waits a fresh window. |
| G4 | PASS | The Story record names reviewed head `079ffba` and the reviewed gate count 6071 (`spec…:130-131`, `:152`); the round-3 section names 6075 and the 59/39/15/40 = 153 targeted count. The fix commit `c0fd9e3` is described as "the round-3 fix commit on top": it cannot name its own SHA. |
| G5 | PASS | Deferred row "A wrong branch is not blamed on the PR … owner `9.4`" (`spec…:23-24`); the build report's F8 row now reads "refused, deferred to 9.4". |
| G6 | PASS | F9 recorded as applied by clause C10 at `079ffba` (`spec…:196-198`; `report-build-9-3.md` F9 row). |
| G7 | PASS | Test module docstring now says the loop reads every `building` run, live Dev included, and retries a lost stop (`test_read_build_result_usecase.py:3-7`). |
| G8 | PASS | The Story record separates `NOT RUN` (drivable, unscheduled court) from `BLOCKED` (battery, sleep, TCC) at `spec…:171-175`. |

## Mutations (in the mutation export)

| Mutation | Test | Observed |
| --- | --- | --- |
| Attempt key reverted to `lab_loop` (`_attempt` returns `f"loop:{lab_loop}"`) | `:807` | **FAILED** — `AssertionError` at `test_read_build_result_usecase.py:820` |
| Fault reset re-added (`self._first_seen[key] = now` on a proof fault) | `:662` | **FAILED** — the fault-spanning read wrote the `blocked` result |
| Pre-verdict wait reset deleted (`_forget_wait` under `outcome is None`) | `:706` | **FAILED** — `AssertionError` at `:721` |
| `branch_is_ours` guard deleted | `:555` | **FAILED** — `AssertionError` at `:563` |

The use case was restored to `c0fd9e3` byte-equal (`c5cd31fd…`).

## AC verdicts

| AC | Verdict | Named test(s) and `file:line` |
| --- | --- | --- |
| 9.3-1 | PASS | `:513` (hook then loop: no result, no command, no item), `:529` (no network in the hook), `:543` (remote lags HEAD) |
| 9.3-2 | PASS | `:486` (result at HEAD, `story-end`, DM and Validator items and wakes), `:470`, `:1126` (lost stop retried), `:1156` (retried after `building`) |
| 9.3-3 | PASS | `:593` (15 min), `:612` (2-minute setting), `:632` (nothing at 14), `:646` (fault waits), `:662`, `:687`, `:728`, `:706` (leave `in-review`), `:751` (new head), `:779` (fallback attempt), `:807` (new session), `shared/domain/rules/test_build_result.py:307` |
| 9.3-4 | PASS | `:266` (three statuses), `:397` (uncommitted flip at `in-progress`), `test_build_result.py:79-93` |
| 9.3-5 | PASS | `:847` (item and wake counts over three passes), `:880` (`blocked` head not rung) |
| 9.3-6 | PASS | `test_confirm_final_save_usecase.py:165`, `:241`, `:257`, `:271`, `:214`, `:227`; real tick at `test_refresh_session_status_usecase.py:691` |
| 9.3-7 | PASS | `test_set_run_state_usecase.py:1097`; `:945`, `:966`, `:984`, `:1040` (`CF304`) |
| config | PASS | `test_load_config.py:461`, `:480` |

## Hook and loop network split

Direct script on the export:

```text
hook blocked: ['blocked'] fetch: [] gh: [] []
loop: ['in-review'] fetch: [('fetch', …/work/lab-1/story-4-5, 'token1')] gh: ['story/4-5-build'] [42]
```

`execute` calls `_read(prove=False)` (`:136`); an `in-review` outcome returns at `:208-209` before
`_await_pr`. `_pr_at_head` is reached only from `_await_pr` (`:271`) and `_ring_late` (`:333`), the latter
only under `if prove:` (`:204-205`), and `_await_pr` returns at `:262-263` for any non-`in-review` outcome.
The loop's `_pass` proves, writes, rings and stops. `hooks.md:14` budgets the hook's runner answer at 2 s;
the hook's local work is unchanged from round 3.

## Findings

1. **Observation — abandoned sessions keep their entries.** `_forget_wait(story_id, attempt)` drops only
   the current attempt (`:288-290`), and a dead session never reads again, so its `_first_seen` datetime
   and its `_evidence` path list stay for the life of the runner. The triage's accepted E9 said "at most
   one entry per live attempt"; with the session key that no longer holds. Impact is memory only (a
   datetime and a short path list per abandoned mid-wait attempt); no behaviour effect.
2. **Observation — two gate counts in the record.** The top table says 6071 for the reviewed head
   `079ffba`; the round-3 section says 6075 for the fix commit. Both are labelled, and the head cannot be
   named inside its own commit. A reader who stops at the first table sees the reviewed-head number.
3. **Observation — one test now covers the fallback.** `test_should_wait_again_when_a_new_attempt_starts_at_the_same_head`
   (`:779`) fabricates a `lab_loop` move and therefore exercises the no-launch-record fallback; the real
   re-dispatch case is `:807`. The assertion is still true; only the name overstates it.

## Limits

The fakes prove the decisions. No real `gh` read, no real `git fetch`, no court turn and no runner restart
ran in this pass. The UAT is `NOT RUN`, never `BLOCKED`; `tests/uat/` is untouched since round 1.
