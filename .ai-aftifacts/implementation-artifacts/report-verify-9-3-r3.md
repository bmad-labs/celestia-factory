# Verify report — Story 9.3: The build-result waits for the PR and wakes the App Validator

Round 3, final. Verifier subagent `verifier-9-3`, independent of the builder.

**Object.** Branch `feat/9-3-build-result-waits`, head `079ffba`, base `074e9df`. The round-3 code is
`e6d26d5`; `079ffba` holds design clauses 9/10 and the plan/situation docs. Source:
`triage-9-3-r2.md`.

**Method.** All gates and mutations ran in exported copies of `079ffba`
(`git archive 079ffba | tar -x -C …`), never in the builder tree:

```
/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-3-r3        gates
/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-3-r3-mut    mutations
```

The mutated file was restored and its SHA-256 re-checked against `079ffba`. Both exports are removed at
the end of this pass.

## Verdict

**PASS. Safe to merge.** F1–F6 are fixed and each is protected by a test that fails when its code is
broken. F7 is fixed for the count, not for the head SHA. The seven ACs hold, the hook path stays local,
and clauses 9/10 match the code. Two Low record-accuracy findings; no code finding.

## Gates (in the gate export)

| # | Command | Count | Result |
| --- | --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | 1137 files already formatted | PASS |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | All checks passed! | PASS |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6071 passed, 0 failed** (522.19 s) | PASS |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail | PASS |

Targeted: `test_read_build_result_usecase.py` **55**, `test_build_result.py` **39**,
`test_confirm_final_save_usecase.py` **15**, `test_load_config.py` **40** — **149** together, as the
Story record says.

## Triage rows F1–F7

| Id | Verdict | Evidence |
| --- | --- | --- |
| F1 | PASS | `_first_seen: dict[tuple[str, int], datetime]` (`read_build_result_usecase.py:107`); `_await_pr` keys `(story_id, lab_loop)` (`:242`); `_forget_wait(story_id)` drops the Story's wait when the attempt writes, leaves `in-review`, or ends pre-verdict (`:208-209`, `:232-233`, `:267-268`). Test `test_read_build_result_usecase.py:718` re-dispatches at the same HEAD and waits 15 fresh minutes. |
| F2 | PASS | `_evidence` keyed by the attempt (`:109`); `_kept_evidence` merges each read's `moved` into one list (`:349-358`); the result carries it (`:220`). Test `:848` moves evidence at HEAD, lands the result at `7c1d2e3f…`, and the record holds the path. |
| F3 | PASS | On `proof is None`, `self._first_seen[key] = now` and return (`:252-255`). Test `:647` faults at +16 min and writes nothing at +20; `:667` proves the wait still ends `blocked` at +31. |
| F4 | PASS | `_pass` retries the stop before the `building` check (`:159-162`). Test `:1055` with the run moved to `validating`. |
| F5 | PASS | `delivery_controller.py:54` and `reconcile_runs_usecase.py:52-56` name the new split; no stale "loop reads only runs whose session is gone" sentence remains in the delivery module. |
| F6 | PASS | Test `:540` puts the worktree on `story/4-6-build` with `origin` and an open PR at HEAD; no result, no item, no command. |
| F7 | **PARTIAL** | The count is right (149) and a head is named, but the record's line is "head `e638799` with the round-2 fix commit on top" (`spec…:126`): the final head `079ffba` and the code commit `e6d26d5` are not named. See Finding 1. |

## Mutations (in the mutation export)

| Mutation | Test | Observed |
| --- | --- | --- |
| Attempt key reverted to Story-only (`key = (story_id, 0)`) | `:718` | **FAILED** — `AssertionError` at `test_read_build_result_usecase.py:739` |
| Fault reset removed (`self._first_seen[key] = now` deleted) | `:647` | **FAILED** — the +20 min pass wrote the blocked result |
| Retry outside `building` removed | `:1055` | **FAILED** — `AssertionError` at `:1078` |
| Evidence merge removed (`return list(moved)`) | `:848` | **FAILED** — `KeyError` at `:867` (`fields["evidence"]` absent) |
| `branch_is_ours` guard deleted | `:540` | **FAILED** — `AssertionError` at `:548` (the result was written) |

The mutated file was restored to `079ffba` byte-equal (`95da4968…`).

## AC verdicts

| AC | Verdict | Named test(s) and `file:line` |
| --- | --- | --- |
| 9.3-1 | PASS | `:498` (hook then loop: no result, no command, no item), `:514` (no network in the hook), `:528` (remote lags HEAD) |
| 9.3-2 | PASS | `:471` (result at HEAD, `story-end`, DM and Validator items and wakes), `:455`, `:1025` (lost stop retried), `:1055` (retried after `building`) |
| 9.3-3 | PASS | `:578` (15 min), `:597` (2-minute setting), `:617` (nothing at 14), `:631` (read fault waits), `:647`, `:667` (fault then blocked), `:690` (new head), `:718` (new attempt at the same head), `shared/domain/rules/test_build_result.py:307` |
| 9.3-4 | PASS | `:251` (three statuses), `:382` (uncommitted flip at `in-progress`), `test_build_result.py:79-93` |
| 9.3-5 | PASS | `:746` (item and wake counts over three passes), `:779` (`blocked` head not rung) |
| 9.3-6 | PASS | `test_confirm_final_save_usecase.py:165`, `:241`, `:257`, `:271`, `:214`, `:227`; real tick at `test_refresh_session_status_usecase.py:691` |
| 9.3-7 | PASS | `test_set_run_state_usecase.py:1097`; `:945`, `:966`, `:984`, `:1040` (`CF304`) |
| config | PASS | `test_load_config.py:461`, `:480` |

## Hook local-only path

`execute` calls `_read(prove=False)` (`:132`); an `in-review` outcome returns at `:204-205` before
`_await_pr`. `_pr_at_head` is reached only from `_await_pr` (`:249`) and `_ring_late` (`:311`), the
latter only under `if prove:` (`:182-183`), and `_await_pr` returns at `:232-233` for any non-`in-review`
outcome. A direct script on the export ran the `blocked` hook path: one `blocked` result, no `fetch`, no
`gh` lookup, no `gh` read. `hooks.md:14` budgets the runner answer at 2 s; the local work is a registry
read, `ref_sha`, the evidence move, `ls_tree`/`file_at`, `changed_paths` and, for a written verdict,
`status`, `_write` and `_ring`.

## Clauses 9/10 and the design scope

| Clause | Design edit | Matches the code |
| --- | --- | --- |
| C9 | `modules.md:93`: a Dev save with no stop writes `session.ended` `story-end` so the reconcile may re-dispatch; with a stop in progress the stop's reason is kept | Yes — `confirm_final_save_usecase.py:89-99` writes `story-end` only when no stop runs and re-reads the stop at write time |
| C10 | `01-claim-and-build.puml:97-122` splits the hook's local read (`no result yet`) from the loop proof (`fetch`, branch + open PR, append, wakes, `story-end`); `01-claim-and-build.svg` regenerated | Yes — `execute` proves nothing; `_pass`/`_read` prove, write, ring and stop |

Design files changed in `074e9df..079ffba`: `modules.md` (C9), `06-data-modeling/factory-config.schema.json`
(C8, at `f998d7c`), `07-sequences/01-claim-and-build.puml` and its `.svg` (C10). No other design file, no
`designs/README.md`, no `epics.md`. **No design edit beyond clauses 1-10.**

## Findings

1. **Low — the Story record does not name the final head.** `spec…:126` says "head `e638799` with the
   round-2 fix commit on top"; the branch head is `079ffba` and the code commit is `e6d26d5`. The
   `## Verification` gate table still says 6065; the final suite is 6071 (the round-2 section below it
   says 6071). F7's count half is done; the head half is not.
2. **Low — stale F9/G3 statements.** The Story record's deferred list (`spec…:11`) and
   `current-situation-epic-9.md` still say `modules.md:93` lacks the final-save end reason (G3), and the
   Story record's round-2 note and `report-build-9-3.md` still say F9 was not done and "no design file
   touched". `079ffba` applies C9 and C10; the design edit matches the code.
3. **Observation — a second HEAD read.** `_pass` calls `_head(run)` for the stop retry (`:159`) and
   `_read` calls it again (`:183`). One extra local `git rev-parse` per live building run; no behaviour
   effect.

## Limits

The fakes prove the decisions. No real `gh` read, no real `git fetch`, no court turn and no runner
restart ran in this pass. The UAT is `NOT RUN`, never `BLOCKED`; `tests/uat/` is untouched since round 1.
