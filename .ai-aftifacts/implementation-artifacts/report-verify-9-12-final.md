# Verify report — Story 9.12, final confirmation

Verifier `verifier-9-12`, no lens set. Object: head `4b620348` ("fix(9-12): close the round-3 gate findings"),
base `67de6ed`. No product code, design, record or test was edited. No merge, push or VM call was made.

**Verdict: FAIL — one medium finding.** R1–R9 are implemented and every one of them has a mutation that reds
its own test. Gates are green at 6200 on the exact head. But R1 removed the only cap on a raw check summary,
so at the 64 KB size the Story's own deferred row names, `CF304` and the DM item carry **no check name, no
summary and no output line** — only `… and 1 more check`. AC5 promises that both carriers hold the check's
summary and the last lines of its output; at that input they hold neither. Round 2 carried them. This is a
regression introduced by the R1 fix, not a failure of any other row.

## 1. Four gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1137 files already formatted`; exit 0 |
| 2 | `ruff check` | `All checks passed!`; exit 0 |
| 3 | `pytest` (clean `git archive 4b620348`) | **6200 passed**, 0 failed, 383.67 s |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

The record's counts are right: `spec-9-12.md:233` and `report-build-9-12.md:170` say 6200.

A first gate-3 run in the live repo reported `2 failed, 6198 passed`. Both failures come from a commit that
landed **after** the object: `4ada677b` "docs(design): dispatch a setup Story from main" changed
`designs/02-factory-records/P_RUN_STATE.schema.json` and `designs/03-ingress-api/_api.json` without
regenerating the shipped copies. The failures are
`test_schemas.py::test_should_equal_the_design_schema_when_a_copy_ships[02-factory-records/P_RUN_STATE.schema.json]`
and `test_agent_command_catalog.py::test_should_match_the_api_when_the_catalog_and_the_role_skills_are_rendered_again`
("run tools/render_agent_commands.py"). A clean export of `4b620348` gives 6200 passed, 0 failed, and the three
runtime files hash identically to the export. Those two failures are outside Story 9.12.

## 2. Triage rows R1–R9

| Row | Change found | Verdict |
| --- | --- | --- |
| R1 | `review_packet.py:144` no longer re-caps the line (`tail = (run.summary or "").strip()`, no `capped_tail` import); `_not_passing` (`:115-133`) bounds the join | PASS as specified; consequence in F1 |
| R2 | `github_gh_api.py:801-803` adds `iframe`, `svg`, `object` to the named tag set | PASS |
| R3 | `review_packet.py:130` adds `… and N more checks` when the cut drops lines | PASS |
| R4 | `set_run_state_usecase.py:325-326` keys the item on a 12-hex SHA-256 of the refusal | PASS |
| R5 | `test_should_read_the_newest_attempt_when_the_green_run_is_listed_first` reverses the list | PASS |
| R6 | `risk_flags.py:109-113` folds `-` and `_` only; `.` stays distinct | PASS |
| R7 | `health_digest.py:133` and `lesson_evidence.py:58` read `newest_checks` | PASS |
| R8 | `pr_grade.py:77` comment: "only the newest attempt of each name counts" | PASS |
| R9 | `spec-9-12.md:11,148` say the case "needs a live court"; no "drivable" claim remains | PASS |

All 54 test names cited in `spec-9-12.md:67` exist in `runtime/` (checked by name).

## 3. Mutations

Export: `git archive 4b620348` in a scratch folder with no `.git`; every mutated file restored from
`git show 4b620348:<path>`. The repo was never modified.

| Row | Mutation | Result |
| --- | --- | --- |
| R1 | `_failure_line` re-caps with `capped_tail` | 1 failed (`test_should_keep_stdout_lines_when_stderr_lines_follow_them_in_cf304`) |
| R2 | drop `iframe`/`object` from the set | 2 failed (parameters `iframe`, `object`) |
| R2 | drop `svg` from the set | 1 failed (parameter `svg`) |
| R3 | `marker = ""` | 2 failed (six-check, 64 KB) |
| R4 | key without the digest | 1 failed (`ValueError: not enough values to unpack`, one item) |
| R5 | last attempt in the list wins | 1 failed (reversed-list test) |
| R6 | fold a dot into a hyphen | 1 failed (`test_should_keep_a_dot_distinct…`) |
| R7 | `health_digest` reads every attempt | 1 failed (`test_should_report_nothing…`) |
| R7 | `lesson_evidence` reads every attempt | 1 failed (`test_should_pass_when_a_failed_check…`) |

Nine mutations, nine red. R8 and R9 are text rows, verified by reading the code and the record.

## 4. Acceptance criteria

| AC | Where | Verdict |
| --- | --- | --- |
| 1 | `holdout_result_request.py:41-56`; `review_packet.py:112-136`; the criterion move test | PASS |
| 2 | `quality_app` reads stdout; `quality_contract.py:273-301` (per-stream cap), `:368-370` | PASS |
| 3 | `risk_flags.py:94-113`; `story.py:34`; `yaml_plan_repository.py:161`; grade tests | PASS |
| 4 | `retro_pr_only.py:47`; merge-path tests | PASS |
| 5 | `github_gh_api.py:801-820`; `review_packet.py:26,115-133`; `inbox_presenter.py:39,53`; `set_run_state_usecase.py:326-329` | **FAIL at 64 KB** (F1); PASS for ordinary summaries |

Measured on the export, normal summary:

```text
factory-quality is not green at `aaaaaaa`: factory-quality/tests: failure — 3 tests failed
E   assert 1 == 2
```

Measured with the Story's named 64 KB summary:

```text
one check : factory-quality is not green at `aaaaaaa`: … and 1 more check      (61 chars)
six checks: factory-quality is not green at `aaaaaaa`: … and 6 more checks     (62 chars)
```

The 64 KB lines cannot fit `REFUSAL_LIMIT`, so `_not_passing` drops every line and emits only the marker.
The DM `detail` is `PR <n> at <sha>:\n` plus that marker, and the item's `summary` is cut at 200. The DM and
the Review Lead see no cause. Round 2 kept `factory-quality/tests: failure — <last 10 lines>` (1076 chars).

## 5. UAT and branch

- `TC-9.12-01` is `NOT RUN`: the case and its plan-row label are committed (`02bd2da`), and both say the case
  needs a live court and no run happened. `R9` fixed the record's two "drivable" sentences.
- The DM key wording now drifted in two places: `TC-9.12-01:117` still says the item is keyed
  `runner:review-blocked:<story>:<sha>`, and `report-build-9-12.md:20` says the same. The shipped key has a
  `:<refusal digest>` suffix (R4). The case is NOT RUN, so no false pass, but its Then is inaccurate. F3.
- The record's own claims also predate R1: `spec-9-12.md:15` says "`capped_tail` keeps its last 10 lines and
  1000 characters when the refusal is built", and `:112-114` "The tail is capped once in `check_run_body` and
  again when the refusal is built". R1 removed that second cap. F2.

## 6. Findings

| # | Severity | Finding | Evidence |
| --- | --- | --- | --- |
| F1 | **Medium** | At a 64 KB check summary — the size the Story's deferred row names — `CF304` and the DM item carry no check name, summary or output line, only `… and N more check(s)`. AC5's "carry the check's summary and the last lines of its output" fails, and the 64 KB test now asserts only the marker, not the content it used to assert (`tail.splitlines()[-1].startswith("E line 320")`). | `review_packet.py:115-133,144`; measured 61 and 62 chars; `test_set_run_state_usecase.py:2272-2290`; `test_review_packet.py:283-289` |
| F2 | Low | Two record claims say the refusal tail is capped by `capped_tail` when the refusal is built; R1 removed that. | `spec-9-12.md:15,112-114` |
| F3 | Low | The UAT case and the build report still name the old DM dedupe key without the refusal digest. | `TC-9.12-01:117`; `report-build-9-12.md:20` |

Remedy for F1: when one line exceeds the remaining budget, keep its head (`<name>: <conclusion> —`) and its
tail's last lines rather than dropping the check, or cap each line to the sum of the two stream caps
(`2 × CHECK_TAIL_CHARS`) before the join. Either keeps stdout's error, which R1 exists to protect, and keeps
the cause AC5 promises. Then restore the 64 KB test's content assertion.

## 7. Safe to merge

**No, not yet.** R1–R9 are done as the triage wrote them and the head is green at 6200, but F1 is an AC5
failure at an input the Story itself declares reachable (a product CI `output.summary` of 64 KB). Fix F1, then
restore the content assertion; F2 and F3 are one-line text corrections. Once the cut names the check and keeps
its last lines, the Story is merge-ready.
