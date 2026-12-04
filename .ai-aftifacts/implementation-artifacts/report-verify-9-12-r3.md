# Verify report r3 — Story 9.12: Gates judge the real thing

Verifier `verifier-9-12`, round 3, final, independent of the builder. Object: head `254f261`, base
`67de6ed`. The branch also holds `02bd2da` (the UAT case fix) and `40c47f2` (the 9.11 court record); both are
ancestors of `254f261` (checked with `git merge-base --is-ancestor`).

No product code, design, record or test was edited. No merge, push or VM call was made.

**Verdict: PASS.** Gates green at 6191. S1–S7 and S9 are fixed and every one of them has a mutation that reds
its own test. The five ACs hold. Two low findings remain, both wording: one stale code comment, one record
sentence. Neither changes behaviour. Safe to merge.

While this report was written, HEAD advanced to `c0bcf49` ("docs(epic-9): record the 9.11 case fixes and run
findings"). That commit touches only `deferred-work.md`, `test-plan.md` and `TC-9.11-01`. The three runtime
files this Story changed hash identically to `254f261` in the export, and the commit is outside this Story.

## 1. Four gates

Run from the repo root on `254f261`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1137 files already formatted`; exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`; exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6191 passed**, 0 failed, 379.09 s |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

The counts match the record exactly: `spec-9-12.md:206` and `report-build-9-12.md:147` say 6191. The history
stays consistent: 6166 at the first reviewed head `56060a6`, 6179 at `16fcaec`, 6191 here.

## 2. Triage rows S1–S7, S9

Checked with the code, the named test, and one mutation each (section 3). Export: `git archive HEAD` in a
scratch folder with no `.git`.

| Row | Change found | Verdict |
| --- | --- | --- |
| S1 | `quality_contract.py:294` (no-new) and `:301` (min/max) now return `_failed(name, reason, tail)`; a passing check still returns a plain `CheckVerdict` | PASS |
| S2 | `inbox_presenter.py:39,53`: `detail` read from the record and added to `to_data` only when present | PASS |
| S3 | `review_packet.py:27,44`: `REFUSAL_LIMIT = 4000` cuts the whole refusal; `set_run_state_usecase.py:329` keeps the DM slice | PASS |
| S4 | `risk_flags.py:94,101,109`: `_package_name` case-folds and collapses runs of `-`, `_`, `.` to one `-` on both sides | PASS |
| S5 | `github_gh_api.py:800-806` strips only a named tag list; `:820` unescapes before stripping | PASS |
| S6 | `review_packet.py:79-92` `newest_checks` keeps the highest `CheckRun.id` per name; the gate (`:61`), the packet (`:105`) and `pr_grade.py:75` read it | PASS |
| S7 | `quality_contract.py:368-370` `_paired` caps each stream on its own, stdout first | PASS |
| S9 | the `NO_SCENARIO` test now asserts the literal sentence (no import of the constant) | PASS |

All 47 test names cited in `spec-9-12.md:61-65` exist in `runtime/` (checked by name).

## 3. Mutations

One mutation at a time in the export; each file restored from `git show 254f261:<path>`. The repo was never
modified.

| Row | Mutation | Result |
| --- | --- | --- |
| S1 | min/max failure returns `FAILURE` with no tail | 1 failed (`test_should_attach_the_output_tail_when_a_measured_check_fails`) |
| S2 | presenter drops `detail` | 1 failed (`test_should_return_the_detail_when_a_dm_item_carries_one`) |
| S3a | `review_refusal` returns the refusal without `[:REFUSAL_LIMIT]` | 1 failed; refusal measured **6263** chars |
| S3b | DM `detail` without `[:DETAIL_LIMIT]` | 1 failed; the schema refuses the detail over 4000 and no item is written |
| S4 | `_package_name` returns the name unchanged | 2 failed (case test, dot/hyphen test) |
| S5a | strip before unescape | 1 failed; output keeps the live `<script>alert(1)</script>` |
| S5b | broad `<[^>]*>` strip | 1 failed; `<nil>` and `Vec<String>` are eaten (`value  and Vec`) |
| S6 | `newest_checks` returns every attempt | 2 failed (`test_review_packet`, `test_pr_grade`) |
| S7 | cap after joining stdout and stderr | 1 failed; `stderr-1` replaces the stdout error |
| S9 | `NO_SCENARIO` reworded under the test | 1 failed; the test compares the literal |

Ten mutations, ten red. S8 is not a code row: the case fix and label are in `02bd2da`, checked in section 5.

## 4. Acceptance criteria

| AC | Where | Verdict |
| --- | --- | --- |
| 1 | `holdout_result_request.py:41-56`; `review_packet.py:112-136`; packet line; `test_should_write_one_reviewing_move_when_the_only_result_is_a_criterion` | PASS |
| 2 | `quality_app` reads stdout; `quality_contract.py:273-301` measures stdout and carries the per-stream capped tail | PASS |
| 3 | `risk_flags.py:94-112`; `story.py:34`; `yaml_plan_repository.py:161`; the two grade tests | PASS |
| 4 | `retro_pr_only.py:47`; merge-path tests | PASS |
| 5 | `github_gh_api.py:800-820`; `review_packet.py:27,44,101-104`; `inbox_presenter.py:39,53`; `set_run_state_usecase.py:329` | PASS |

The highest-risk behaviour change is S6: the gate and the grade now read one attempt per check name. A green
retry replaces an older red run, which is the intent; a red retry still blocks the oldest green. The suite
pins both (`test_should_read_only_the_newest_attempt_when_an_old_failure_has_a_green_retry`,
`test_should_pass_a_retried_check_when_its_newer_attempt_is_green`).

## 5. UAT and branch contents

- `02bd2da` is in the branch and holds the corrected case and plan row. The case is `NOT RUN`, with the
  corrected flags (`--request-id` on each write, no `--json`, no `execute`) and no court started.
- `tests/uat/test-plan.md:632` states `NOT RUN — no court was started … a court run is unproven`. That is
  honest and matches the case status.
- `40c47f2` is in the branch (9.11 run record; outside this Story).

## 6. Findings

| # | Severity | Finding | Evidence |
| --- | --- | --- | --- |
| F1 | Low | Stale comment in the grade: "Every Factory `factory-quality` run must be green: a second one cannot mask a red gate". After `newest_checks` only one gate run remains, so a green retry does replace an older red gate, which is S6's intent. The comment now says the opposite of the code. | `pr_grade.py:77` |
| F2 | Low | The record still calls the UAT case "drivable" in two places. Triage S8 says that wording was corrected; the case and plan row are honest, so only the record sentence is stale. | `spec-9-12.md:11,148`; `triage-9-12-r2.md:16` |

No other divergence found. The design clause 18 (`shared-domain.md:49`, `f813162`) now names RD-8 and
`stories[].dependencies`; the deferred row for the entity field is accurate; the DM `ref` and the other
accepted rows are unchanged and still match their tests.

## 7. Safe to merge

**Yes.** Gates green, 6191 passed, ten of ten row mutations red, and every AC decision pinned by a test that
fails when the decision is removed. F1 and F2 are wording only: correct the grade comment and the two
"drivable" sentences in the record, either in the merge commit or as a follow-up doc change. They do not
block the merge.
