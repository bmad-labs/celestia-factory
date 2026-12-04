# Verify report r2 — Story 9.12: Gates judge the real thing

Verifier `verifier-9-12`, round 2, independent of the builder. Head `16fcaec`, base `67de6ed`, design
clause 18 at `f813162`. No product code, design, record or test was edited. No merge, push or VM call was
made.

**Verdict: FAIL.** Code and the five acceptance criteria pass. Two round-1 rows stay open:

- **T6 partial.** The per-check tail cap is pinned. The **whole `CF304` message** is still uncapped: six
  failing checks give a **6251-character** refusal, the same measurement that opened T6. The record and the
  build report claim otherwise.
- **T8 not at head.** The corrected case lives only in the working tree. Head `16fcaec` still carries the
  commands that refuse (`--json`, `execute`, no `--request-id`).

## 1. Four gates

Run from the repo root on `16fcaec`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1137 files already formatted`; exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`; exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6179 passed**, 0 failed, 388.28 s |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

Counts match the record: `spec-9-12.md:172` says 6179; `report-build-9-12.md:121` says 6179. The earlier
6166 is correctly tied to the reviewed head `56060a6` (`spec-9-12.md:127`). T9 is closed.

## 2. Triage rows T1–T7, T9–T13

Each row was checked three ways: the code change, the named test, and one mutation in a private export
(section 3). The export is `git archive HEAD` in a scratch folder; `.git` is absent.

| Row | Change found | Mutation result | Verdict |
| --- | --- | --- | --- |
| T1 | `execute_request_usecase.py:459` still passes `self._planned(story_id)`; two new grade tests with `FakePlan` | dropping the argument reds `test_should_raise_no_dependency_flag_when_the_plans_dependencies_name_the_package` | PASS |
| T2 | `quality_contract.py:368` `_pair(stdout, stderr)` joins both streams, capped once in `_failed` | `return stderr or stdout` reds both `..._carry_stdout_then_stderr_...` tests | PASS |
| T3 | `holdout_result_request.py:48-52` refuses `criterion` with `target: staging`, field named | removing the guard reds the staging test (`DID NOT RAISE`) | PASS |
| T4 | `set_run_state_usecase.py:323`-`337`: lookup, build and append inside one `try` | moving the lookup out reds the unreadable-inbox test with `OSError` | PASS |
| T5 | `review_packet.py:56-60` names the Holdout or criterion remedy; `NO_SCENARIO` names both | the old sentence reds 3 tests, including the exact-message use-case test | PASS |
| T6 | per-check cap kept (`review_packet.py:101-104`); new 64 KB tests | uncapping `_failure_line` reds the 64 KB refusal test; **uncapping `DETAIL_LIMIT` stays green**; **total refusal still 6251 chars on 6 checks** | **PARTIAL** |
| T7 | `test_should_write_one_reviewing_move_when_the_only_result_is_a_criterion` | making the gate skip criteria reds it (`no Holdout or criterion result ran`) | PASS |
| T9 | counts: 6179 at `16fcaec`, 6166 at `56060a6` | measured, both correct | PASS |
| T10 | six deferred rows name owners: Architect, Story 9.12 case owner, Story 5.6 owner, builder | read; no disposition-only owner left | PASS |
| T11 | key `runner:review-blocked:<story>:<sha>` at `set_run_state_usecase.py:324`; two-head test | dropping the SHA reds the two-head test | PASS |
| T12 | `github_gh_api.py:798-810` strips tags and decodes entities at the read | returning the raw value reds the tag test | PASS |
| T13 | `holdout_results` keys `(kind, id)` at `review_packet.py:130-136`; shared-id test | one key by id only makes the shared-id test answer `None` | PASS |

T6 evidence, measured on the export with the shipped code:

```text
one failing check, 64 KB summary  -> refusal 1076 chars
six failing checks, 1000-char tails -> refusal 6251 chars
```

`_failure_line` caps each check at `CHECK_TAIL_CHARS` (1000), then `_not_passing` joins every failing check
with `", "`. A contract with five or six red checks (the `go` preset has five) still produces a `CF304` that
is not one readable sentence. The triage required "apply the same named cap to the refusal tail"; no such
total cap exists.

## 3. Mutations

One mutation at a time in the export; each file restored from `git show HEAD:<path>` afterwards. The repo was
never modified.

| Row | Mutation | Test result |
| --- | --- | --- |
| T1 | `dependency_flags(self._manifests(...))` without `self._planned(...)` | 1 failed, exit 1 |
| T2 | `_pair` returns `stderr or stdout` | 2 failed, exit 1 |
| T3 | staging-criterion guard removed | 1 failed, exit 1 |
| T4 | `find_by_request_id` moved outside the `try` | 1 failed (`OSError`), exit 1 |
| T5 | old `no Holdout Scenario ran` sentence | 3 failed, exit 1 |
| T6a | `_failure_line` drops `capped_tail` | 1 failed (`65172` chars), exit 1 |
| T6b | `detail` without `[:DETAIL_LIMIT]` | **1 passed, exit 0** |
| T7 | criterion branch writes nothing | 1 failed, exit 1 |
| T11 | request id without `:<sha>` | 1 failed, exit 1 |
| T12 | summary returned raw | 1 failed, exit 1 |
| T13 | scenario stored under the criterion key | 1 failed, exit 1 |

Ten of eleven mutations red their row. T6b is the exception: the DM-detail test builds one check, so its
refusal is already 1076 characters and the 4000 slice never bites. Removing the slice therefore keeps the
suite green. The slice is correct code with no failing test behind it.

## 4. Acceptance criteria

| AC | Where | Verdict |
| --- | --- | --- |
| 1 | `holdout_result_request.py:41-56` (exactly one, Story-only); `review_packet.py:112-136`; packet line; `test_should_write_one_reviewing_move_when_the_only_result_is_a_criterion` | PASS |
| 2 | `quality_app.py` reads stdout; `quality_contract.py:274-300` measures stdout and carries `_pair` | PASS |
| 3 | `risk_flags.py:94`; `story.py:34`; `yaml_plan_repository.py:161`; grade tests at `execute_request_usecase.py:459` | PASS |
| 4 | `retro_pr_only.py:47`; merge-path tests | PASS |
| 5 | `github_gh_api.py:801-810`; `review_packet.py:101-104`; `set_run_state_usecase.py:316-337` | PASS, with the T6 length caveat: AC5 names content, not length, so the unbounded many-check message does not break the AC |

All 35 test names cited in `spec-9-12.md:57-65` exist in `runtime/` (checked by name). The AC-to-test table
is accurate at this head.

## 5. T8 — the case fix

The corrected case is in the working tree, not in `16fcaec`:

```text
git diff HEAD --stat -- tests/uat
 tests/uat/test-plan.md                             | 2 +-
 .../TC-9.12-01-gates-judge-the-real-thing.md       | 35 +++++++++++++++++-----
```

At head, `tests/uat/testcases/...:54,80,91,102` still hold `run set … --json`, `request execute`, and no
`--request-id`. The working-tree version parses and validates against `agent_command_catalog.py` for all six
command blocks, carries a `--request-id` on each write, and has no `--json`. Its status is `NOT RUN`.

Two stale sentences remain in the record (the verifier may not edit it):

- `spec-9-12.md:140-141` "The case is drivable with the court harness on `factory-lab`".
- `spec-9-12.md:11` (deferred row 2) the same "drivable" claim.

## 6. Findings

| # | Severity | Finding | Evidence |
| --- | --- | --- | --- |
| F1 | Medium | T6 is not closed. The total `CF304` message stays unbounded across failing checks (6251 chars for six). The record still says "`CF304` stays one readable sentence", the deferred row says "under 4000", and the build report says "the same named cap on the refusal tail". | `review_packet.py:88-104`; measured 6251; `spec-9-12.md:100-102,15`; `report-build-9-12.md:104` |
| F2 | Low | The DM `detail` 4000 slice has no failing test. Removing it keeps the suite green because the fixture refuses on one check (1076 chars). | mutation T6b; `set_run_state_usecase.py:57,328` |
| F3 | Medium | T8's fix is uncommitted. Head `16fcaec` ships the case whose commands are refused before the gate, so the case is not fixed at the head a merge would take. The record and deferred row still call it "drivable". | `git diff HEAD -- tests/uat`; `spec-9-12.md:11,140-141` |
| F4 | Low | The HTML stripper `_HTML_TAG = re.compile(r"<[^>]*>")` also eats a legitimate angle-bracket value in a summary, such as `got <nil>, want <int>`. | `github_gh_api.py:798-810` |
| F5 | Low | `agent_command_catalog.py` still declares `criterion` with `target: staging` as valid; only the use case refuses it. The Agent contract and the refusal disagree. | catalog `anyOf`; `holdout_result_request.py:48` |

No regression found in AC4 or the earlier defences: the retro rule, the SQL/HTML-free DM ref, and the
`pr:51:sha:<sha>` item shape are unchanged and their tests pass.

## 7. Safe to merge

**No, not at this head.** Three items before merge:

1. Commit the corrected UAT case and plan row (F3), and drop the "drivable" wording from the record and its
   deferred row.
2. Either cap the whole `CF304` message (one named cap, as T6 asked) or narrow the record's and report's
   claim (F1). A test should drive more than one failing check.
3. Add a test whose refusal passes 4000 characters, so the `DETAIL_LIMIT` slice can fail (F2). F4 and F5
   may ship as recorded follow-ups.

Code, tests and the five ACs are mergeable on their own: gates green, 6179 passed, every AC decision pinned
by at least one test that goes red when the decision is removed.
