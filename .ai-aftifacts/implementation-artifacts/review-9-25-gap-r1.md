# Review 9.25 — verification gap, round 1

Lens: is changed behaviour covered by tests? Head read: `9775006e`. Range: `37b5ebaf...9775006e`.
Scope: `shared/domain/rules/silver_review.py`, `shared/domain/rules/risk_flags.py`, and their two test
files. ACs: `epics.md:2797-2809`. No `tests/uat/`, no VM, no planning edit.

Own copy: `$TMPDIR/celestia-review-gap-9-25/` (`git archive 9775006e`). Both product files restored byte
for byte after every mutant (`diff` against `git show 9775006e:` is empty). Suite after restore: 83
passed.

## Verdict: **FAIL** — one medium gap

| Class | Count |
| --- | --- |
| Branches audited | 20 |
| Branch covered by a test that fails when the line is wrong | 16 |
| Branch with no killing test | 4 (1 medium, 1 low, 2 unreachable or behaviour-preserving) |
| Mutants run | 13 |
| Mutants killed | 11 |
| Mutants that survive the whole two-file suite | 2 |

## Branch map — which test fails when the line is wrong

| # | Symbol, branch | `file:line` | Test that fails | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `_groups` new group, first-seen order | `silver_review.py:106-110` | `test_should_number_every_flag_when_flags_are_grouped_by_path` (`test_silver_review.py:427`) — `numbered == ["1", "3", "2"]` | covered |
| 2 | `_groups` a flag with no path is its own group | `silver_review.py:106` | **none** — M1 survives; see Finding 2 | **low** |
| 3 | `review_comment` one quote per group | `silver_review.py:117-119` | `test_should_print_each_path_quote_once_when_two_paths_hold_flags` (`:407`), M11 | covered |
| 4 | `_group_block` numbered lines, then one quote | `silver_review.py:155-156` | `test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it` (`:391`) | covered |
| 5 | `_group_block` identical recommendation printed once with its numbers | `silver_review.py:157-160` | `test_should_print_one_recommendation_line_when_flags_share_it` (`:456`), M2 | covered |
| 6 | `_group_block` several distinct recommendations in one group | `silver_review.py:160` | `test_should_name_the_packages_in_the_recommendation_when_dependencies_are_unplanned` (`:349`) | covered |
| 7 | `_fits` true | `silver_review.py:167` | every one-block test, e.g. `:391` | covered |
| 8 | `_fits` false | `silver_review.py:167` | `test_should_cut_the_context_at_a_flag_boundary_when_thirteen_flags_overflow` (`:165`) | covered |
| 9 | `_fits` counts the `… and N more` marker in the candidate | `silver_review.py:166` | **none** — M4 survives; see Finding 1 | **medium** |
| 10 | `_prefix_that_fits` longest prefix, stop at first overflow | `silver_review.py:174-180` | `test_should_count_the_flags_left_out_when_the_context_cap_cuts_a_group` (`:469`), M3 | covered |
| 11 | `escalation_context` prefix path when the first group is too big | `silver_review.py:145-149` | same test (`:469`) | covered |
| 12 | `escalation_context` stop at the first group that does not fit | `silver_review.py:150` | `:165` | covered |
| 13 | `escalation_context` `if kept_flags:` guard | `silver_review.py:148` | **none** — unreachable: one block is at most about 1 900 characters (header + one flag line + a 1 500-character quote + one recommendation), far under `CONTEXT_CHARS` 20 000 | not reachable |
| 14 | `escalation_context` marker counts flags, not blocks | `silver_review.py:150` | `:165` (`… and 1 more`) and `:469` (`kept + marker == 200`), M10 | covered |
| 15 | `_quote_lines` fence when the path has a quote | `silver_review.py:186` | `:391`, `:94`, and others | covered |
| 16 | `_quote_lines` no fence for a path-less flag | `silver_review.py:185` | `test_should_keep_the_flag_line_without_a_fence_when_the_flag_names_no_path` (`:90`), M5 | covered |
| 17 | `_quote_lines` no fence for an empty quote | `silver_review.py:186` | `test_should_leave_the_fence_out_when_the_diff_holds_no_added_or_removed_line` (`:102`), M5 | covered |
| 18 | `_is_project_root` source is not a mapping, so the row is a package | `risk_flags.py:377-378` | `test_should_name_the_lockfile_when_a_dependency_is_new_there[uv.lock]` (`test_risk_flags.py:343`, fixture at `:325` has no `source`), M9 | covered |
| 19 | `_is_project_root` `editable == "."` | `risk_flags.py:379` | `test_should_not_flag_todo_0_1_0_when_uv_lock_marks_it_editable` (`:623`), M6, M8 | covered |
| 20 | `_is_project_root` `virtual == "."` | `risk_flags.py:379` | `test_should_not_flag_a_virtual_root_when_uv_lock_marks_it_virtual` (`:635`), M7 | covered |
| 21 | `_is_project_root` any other source, so a registry row stays a package | `risk_flags.py:379` | `test_should_still_flag_a_new_registry_package_when_uv_lock_adds_one` (`:647`), M13 | covered |
| 22 | `_toml_packages` loop skips the root row | `risk_flags.py:369` | `:623`, `:635`, `:663`, M8 | covered |
| 23 | `_toml_packages` name, version and entry-type guards | `risk_flags.py:365-368` | none, but behaviour is unchanged: the old comprehension carried the same three guards, so this Story does not change it | out of scope |
| 24 | `_toml_packages` duplicate name, last row wins | `risk_flags.py:371` | none, unchanged dict semantics | out of scope |

## Mutants — which test kills each

Harness: `$TMPDIR/celestia-review-gap-9-25/.mutate.py`. Each mutant is one exact string replacement,
then the two rule test files run, then the file is restored.

| Mutant | Line changed | Result | Killing test |
| --- | --- | --- | --- |
| M1 `_groups` merges path-less flags | `silver_review.py:106` → `key = flag.path` | **survives**, 83 passed | none |
| M2 one recommendation line per flag | `:160` | killed, 1 failed | `test_should_print_one_recommendation_line_when_flags_share_it` |
| M3 `_prefix_that_fits` keeps the whole group | `:174-180` | killed, 1 failed | `test_should_count_the_flags_left_out_when_the_context_cap_cuts_a_group` |
| M4 `_fits` ignores the omitted marker | `:166` | **survives**, 83 passed | none |
| M5 `_quote_lines` always fences | `:186` | killed, 4 failed | `test_should_keep_the_flag_line_without_a_fence_when_the_flag_names_no_path`, `test_should_leave_the_fence_out_when_the_diff_holds_no_added_or_removed_line`, `test_should_leave_the_fence_out_when_the_escalation_has_no_code_for_a_flag`, `test_should_leave_the_fence_out_when_the_flag_path_left_the_diff` |
| M6 `_is_project_root` always false | `risk_flags.py:379` | killed, 3 failed | `:623`, `:635`, `:663` |
| M7 `_is_project_root` drops `virtual` | `:379` | killed, 1 failed | `:635` |
| M8 `_toml_packages` keeps the root row | `:369` | killed, 3 failed | `:623`, `:635`, `:663` |
| M9 `_is_project_root` treats a missing `source` as root | `:377-378` | killed, 1 failed | `test_should_name_the_lockfile_when_a_dependency_is_new_there[uv.lock]` |
| M10 marker counts every flag | `silver_review.py:150` | killed, 2 failed | `:165`, `:469` |
| M11 `review_comment` quotes per flag (the pre-fix bug) | `:117-119` | killed, 1 failed | `test_should_print_each_path_quote_once_when_two_paths_hold_flags` |
| M12 `_groups` sorts its keys | `:111` | killed, 2 failed | `test_should_name_every_flag_with_its_path_when_three_flags_raised`, `:427` |
| M13 `_is_project_root` any mapping source is root | `risk_flags.py:379` | killed, 3 failed | `:623`, `:635`, `:647` |

## Finding 1 — medium: `_fits` cap is not measured with the marker

- **Changed surface:** `silver_review.py:166`
  `    candidate = "\n\n".join([*lines, *kept, block, _omitted(omitted)]).rstrip()`
  The marker text is the reason this helper exists; `escalation_context:150` adds the same marker to the
  final body.
- **Impacted consumer:** the Silver Escalation record written at
  `modules/delivery/usecases/execute_request_usecase.py:644`
  `context=escalation_context(request.pr, request.sha, grade.risk_flags, quotes),`
  and validated on append at `shared/files/repositories/jsonl_record_repository.py:66`
  `        self._validate(record)` — a violation raises `FactoryError(ErrorCode.INPUT_INVALID, ...)` at
  `:138`.
- **Existing test evidence:** `test_should_cut_the_context_at_a_flag_boundary_when_thirteen_flags_overflow`
  (`test_silver_review.py:165`) asserts `len(context) <= 20_000` with 13 paths and a 1 501-character
  quote. Under M4 this test still passes: that fixture stays inside the cap, so the 23-character marker
  never decides the outcome. `test_should_count_the_flags_left_out_when_the_context_cap_cuts_a_group`
  (`:469`) has one group, so the marker and the flag prefix are the only variables and the margin is
  large. I ran the whole two-file suite against M4: 83 passed.
- **Missing verification:** a fixture whose block boundary lands within one marker (at most
  `… and NNN more` = 23 characters) of `CONTEXT_CHARS`.
- **Demonstration:** 14 flags on 14 distinct paths, each quote 1 392 characters (`QUOTE_CHARS` is 1 500, so
  a real diff reaches this), 20 000-character cap. Real code keeps 11 blocks → 18 470 characters, under
  the cap. M4 keeps 12 blocks → 20 003 characters, 3 over the cap. Measured with `.probe_m4.py`.
- **Consequence:** the Escalation `context` breaks `_common.schema.json#/$defs/text` `maxLength` 20 000.
  `append` refuses the record, so the Silver ask that this Story repairs never reaches the User. That is
  the same class of failure as J7: the grade exists and the User sees nothing.
- **Disposition:** `patch` — add one test to `test_silver_review.py` beside `:165`: 14 flags on 14 paths,
  `quotes = {p: "+" + "z" * 1392}`, then assert `len(context) <= 20_000` and
  `context.endswith("… and 3 more")`. Both fail on M4 (20 003) and pass on the real code (18 470).

## Finding 2 — low: two path-less flags share one block when the key falls back to `flag.path`

- **Changed surface:** `silver_review.py:106`
  `        key: object = flag.path if flag.path else object()`
  The plan (`plan-9-25.md`, rule 2) states: "A flag with no path keeps its own group. No two pathless
  flags share a block."
- **Impacted consumer:** both renderers on the Escalation path above; `review_comment` for the PR comment.
- **Existing test evidence:** the only path-less fixtures hold one flag each —
  `test_should_keep_the_flag_line_without_a_fence_when_the_flag_names_no_path` (`:90`) and
  `test_should_leave_the_fence_out_when_the_flag_path_left_the_diff` (`:312`). M1 (merge path-less
  flags) ran the whole suite: 83 passed.
- **Missing verification:** one test with two path-less flags that asserts two separate lines, for
  example `review_comment(52, (RiskFlag("always-review", ""), RiskFlag("always-review", "")))` keeps the
  blank line between them, and `escalation_context` prints `**1**` and `**2**`, not `**1, 2**`.
- **Demonstration:** with M1 the two path-less flags print one block:
  `1. always-review` / `2. always-review` / `**1, 2**: Read the area's logic…`. The real code prints two
  blocks, each with its own recommendation line. No test fails.
- **Consequence:** a cosmetic divergence from the plan. No User-visible harm in the 30-second read: the
  numbers, the paths and the fence are the same. Below the medium line for that reason.
- **Disposition:** `defer` — the merged shape reads better than the plan's rule, so the fix may be the
  plan text, not a test. Record it for the epic-close batch.

## J7 fixture check — asserts the real input, a bound instead of the recorded length

`test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it` (`test_silver_review.py:391`):

| Check | Fact |
| --- | --- |
| Real 20-flag fixture | Yes. `ISSUE_138` (`:27-48`) holds the run's 20 subjects in the run's order, `todo 0.1.0` included, matching `spec-9-25` and J7 item for item. |
| Recorded length | Partial. The test asserts `len(context) < 9260` (`:404`). Measured on this fixture: new code 4 554 characters (the report's figure), **old code 6 740** — so the length assertion would also pass before the fix. The fixture's quote is a synthetic 13-line hunk (110 characters), not the run's roughly 460-character `@@ -0,0 +1,662 @@` quote, so the bound is the run's number applied to a smaller input. |
| Fence count | Yes, but open only: `context.count("```diff") == 1` (`:402`). The closing fence is not asserted here. |
| Closing fence elsewhere | Yes: `test_should_cut_the_context_at_a_flag_boundary_when_thirteen_flags_overflow` (`:165`) asserts `context.count("```diff") * 2 == context.count("```")`, which fails on a dropped closing fence. |
| 20 numbered lines | Yes: `len([... if re.match(r"^\d+\. ", line)]) == 20` (`:403`). |

Residual risk: a regression that grows the context but stays under 9 260 and keeps one fence and 20
numbered lines passes. Every route I tried to such a growth also multiplies a fence or a numbered line, so
this stays low and needs no separate finding. A test that pinned `len(context) == 4_554` would be exact,
but it would also break on any deliberate wording change to a recommendation.

## Other findings

- `report-9-25.md` says "The context for the issue #138 input is 4 554 characters (was 9 260)". The
  4 554 is exact for the test fixture. The 9 260 belongs to the run's longer quote, not to the fixture:
  the same fixture on the old code gives 6 740. The report reads as if one fixture produced both numbers.
- `_quote_lines(path, quotes)` at `silver_review.py:185` keeps `if path else ""`, so `quotes[""]` is never
  read. `test_should_keep_the_flag_line_without_a_fence_when_the_flag_names_no_path` (`:90`) passes
  `{"": "+ NO = True"}` and asserts no fence, which pins this guard. No gap.
