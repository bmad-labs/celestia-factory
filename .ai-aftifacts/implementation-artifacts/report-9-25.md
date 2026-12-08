# Build report: Story 9.25 — The Silver ask reads in 30 seconds

Builder round 1, 2026-12-09. Plan: `plan-9-25.md`; spec:
`spec-9-25-the-silver-ask-reads-in-30-seconds.md`. Worktree
`/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/celestia-work-9-25`, branch
`story/9-25-the-silver-ask-reads-in-30-seconds`.

- Baseline: `37b5ebaf` (`feat/epic-9-reliability`).
- Story commit: `8d687c95`.
- Documentation commit: the spec's final status and this report.

## What changed

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/rules/silver_review.py` | `_groups` groups flags by path in first-seen order. `review_comment` prints each path's numbered lines, then its quote once. `escalation_context` prints one block per path, with each distinct recommendation once under the numbers it covers. `_group_block`, `_fits` and `_prefix_that_fits` hold the new cap. `_quote_lines` takes a `path`. |
| `runtime/celestia/shared/domain/rules/risk_flags.py` | `_toml_packages` is a loop with one guard; `_is_project_root` skips a row whose `source` is `{ editable = "." }` or `{ virtual = "." }`. |
| `runtime/celestia/shared/domain/rules/test_silver_review.py` | 6 added tests, plus `ISSUE_138` and `UV_LOCK_QUOTE` fixtures. |
| `runtime/celestia/shared/domain/rules/test_risk_flags.py` | 6 added tests, plus `UV_REGISTRY`, `ROOT` and `_uv_lock` fixtures. |

No consumer, record, schema, RPC, config, installer or design file changed. Both renderers still read
the same `quotes` map, and `quoted_paths` is untouched.

## Red to green, per AC

AC 1, first test from the plan: `test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it`.

```
>       assert context.count("```diff") == 1
E       AssertionError: assert 20 == 1
```

After the change the same file reads 33 passed. The context for the issue #138 input is 4 554
characters (was 9 260), with one fence and 20 numbered flag lines.

AC 2, first test from the plan: `test_should_not_flag_todo_0_1_0_when_uv_lock_marks_it_editable`.

```
>       assert [flag.subject for flag in target] == [f"{name} {version}" for name, version in UV_REGISTRY]
E       AssertionError: assert ['todo 0.1.0'... 7.18.0', ...] == ['ast-seriali...mp 3.20', ...]
E         At index 0 diff: 'todo 0.1.0' != 'ast-serialize 0.13.1'
```

After the change the same file reads 50 passed; the 19 registry subjects match in order and no subject
holds `todo`.

## Verification

Gates at `8d687c95`, in `AGENTS.md` section 9 order:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7234 passed in 431.97s (0:07:11)`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

Consumer tests that read the ask text: `test_execute_request_usecase.py -k "silver or grade"` 55
passed, `test_open_escalation_usecase.py` 12 passed.

Cap measurement with the test's own input (200 flags, one path, 1 500-character quote): 83 flag lines
kept, `… and 117 more`, 19 924 characters, one fence.

## AC coverage

| AC | Test |
| --- | --- |
| 1 | `test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it`, `test_should_print_each_path_quote_once_when_two_paths_hold_flags`, `test_should_number_every_flag_in_print_order_when_flags_are_grouped_by_path`, `test_should_keep_the_answer_last_when_the_flags_share_a_path`, `test_should_print_one_recommendation_line_when_flags_share_it`, `test_should_count_the_flags_left_out_when_the_context_cap_cuts_a_group` |
| 2 | `test_should_not_flag_todo_0_1_0_when_uv_lock_marks_it_editable`, `test_should_not_flag_a_virtual_root_when_uv_lock_marks_it_virtual`, `test_should_still_flag_a_new_registry_package_when_uv_lock_adds_one`, `test_should_not_flag_a_major_version_when_the_product_bumps_its_own_version`, `test_should_not_flag_the_project_name_when_pyproject_declares_it`, `test_should_not_flag_the_root_package_when_package_lock_holds_only_the_root` |

## UAT

NOT RUN. `TC-9.25-01-the-silver-ask-reads-in-30-seconds.md` needs `factory-lab`; this build ran no VM.
The case needs no edit. It expects one fence, fewer than 9 260 characters and 19 flags, which the tests
above measure.

## Deviations and findings

- `_prefix_that_fits` is a helper the plan did not name. The plan's cap rule needs it for the first
  group, and it shares `_group_block` with the normal path.
- The cap measurement is 83 kept and 117 omitted, not the plan's 88 and 112. The plan's figure came
  from a scratch model of the texts; the test asserts the sum, not the split.
- `shared-domain.md:49` is now under-descriptive: it names the planned-package behaviour and not the
  silent root case. Reported, not edited; it joins the epic-close correct-course batch, as the plan
  says.
- The Escalation's own `recommendation` field stays generic, as the plan accepted. The specific next
  steps sit in the context.
- Char cut in `review_comment` still splits a fence, as before this Story.
- Smell check on the diff: no Duplicated Code (`_group_block` is shared), no Speculative Generality,
  no Dead Code. `silver_review.py` grew four small helpers, each with one caller or two.

## Round 2

Fix pass for `triage-9-25-r1.md`, base `9775006e`. Code commit: `7b5e8741`; the docs commit follows it.
Rows S1-S5, S7 and S9 are closed; S6 and S8 were rejected or deferred by the leader and are not reopened.

| Row | Red first | After |
| --- | --- | --- |
| S1 comment cut | `test_should_close_the_fence_and_keep_the_answer_last_when_two_thousand_flags_fill_the_comment`: `assert False` — the body ended `'1066. `unplanned-dependency` at `uv.…'`, no answer, no closed fence. | Green. 2 000 flags: 64 987 characters, 1 fence and 2 fence marks, last line `ACTION`, 1 039 kept and `… and 961 more`. Cuts on whole lines; the marker sits before the quote. |
| S2 print-order numbering | `test_should_number_the_next_step_against_the_printed_list_when_a_path_repeats_after_another`: `'**2**: Check every caller'` was absent; `**2**` named the other path. | Green. `_groups` numbers in print order; the updated `test_should_number_every_flag_in_print_order_when_flags_are_grouped_by_path` pins `["1", "2", "3"]`. |
| S3 over-long first quote | `test_should_read_the_later_path_when_the_first_quote_is_larger_than_the_context`: the context was `… and 2 more` only; both paths were lost. | Green. A quote keeps at most `CONTEXT_QUOTE_CHARS` (2 000); 25 000-char first quote plus a second path gives 2 370 characters and 2 closed fences. |
| S4 numeric version | `test_should_flag_a_package_when_the_lock_row_holds_a_numeric_version`: `assert () == (RiskFlag(… 'lib 0.1'),)`. | Green. A float or int version is stringified; other non-strings still skip. |
| S5 marker accounting | Pin test; red proved with the mutant `_fits` without the marker: `assert 20003 <= 20000`. | Green at 18 470 characters, `… and 2 more`. The triage said 3 more; the measured kept count is 12 of 14, and the test pins the measured text. |
| S7 workspace sibling | Pin test: `editable = "packages/lib"` still raises one flag. | Green, Q2 (a) unchanged. |
| S9 cheap items | Docstring: `review_comment` now states the cut rule. Test: a `pyproject.toml` with no `[project].name` still flags its dependency. | Green. |

Deviations and notes:

- The S1 cut drops a quote that leaves no room for one flag line. The 44-flag fixture then ends on a kept
  flag line, the marker and `ACTION`, with every kept fence closed; its old exact-length assertion is
  replaced by `<= 65 000`, fence parity, the marker and `ACTION` last.
- `CONTEXT_QUOTE_CHARS = CONTEXT_CHARS // 10` is a new tuned constant: one quote may take a tenth of the
  context so an oversized hunk cannot starve later paths. A `quoted()` quote stays under 1 500.
- Round 1's bullet about the comment cut splitting a fence is superseded by S1.

Gates at the round-2 code commit, in `AGENTS.md` section 9 order: `ruff format --check` 1182 files;
`ruff check` all passed; `pytest` 7241 passed in 695.74s; `node --test` 37 pass, 0 fail. Consumer runs:
`-k "silver or grade"` 55 passed; `test_open_escalation_usecase.py` 12 passed.

Rule tests: `test_silver_review.py` 37 passed, `test_risk_flags.py` 53 passed (90 together).

## Round 3

Fix pass for `triage-9-25-r2.md` plus the blind round-2 rows, base `3d89ee8d`. Code commit: `e84a8d84`;
the docs commit follows it. Rows W1-W4 and the exact-limit row are closed.

| Row | Red first | After |
| --- | --- | --- |
| W1 later group skipped | `test_should_read_the_later_path_when_a_middle_group_is_larger_than_the_context`: `'102. `weakened-test` at `tests/test_x.py`'` was absent; the context ended `… and 101 more` after the first path. | Green. The 3-group input prints `src/a.py` and `tests/test_x.py` in 355 characters and ends `… and 100 more`. Only the first group keeps prefix truncation. |
| W2 prefix fit honours the quote cap | Pin test; mutant red with the cap dropped from `_prefix_that_fits`: `assert 0 >= 1` — the context was `… and 501 more`, 104 characters. | Green. 500 flags plus a 25 000-character quote: 19 979 characters, 409 numbered lines, 1 closed fence, `… and 92 more`. |
| W3 whole-line truncation | Pin test; mutant red with a mid-line cut: the quoted block ended `+line 017 yyy…`, not `…`. | Green. A 30-line oversized quote ends on a complete fixture line plus `…`; every kept line is a whole line. |
| W4 marker and version pins | Mutants: the marker moved after the fence fails the index assertion; stringifying every non-string version prints `lib {'major': 1}` where `()` is expected. | Green. The 2 000-flag test pins `body.index("… and") < body.index("\`\`\`diff")`; a non-scalar version is skipped. |
| R1 quote cut at the limit | `test_should_keep_a_quote_at_the_context_limit_and_cut_one_character_longer`: `assert 2001 <= 2000`. | Green. A 2 000-character quote is kept whole; 2 001 characters cut to exactly 2 000, ending `…`. |
| R2 stale docs | Spec `:53` said the numbering was unchanged across groups and spec `:80` plus the round-1 AC table named the renamed test. | Green. Both texts now say print order and name `test_should_number_every_flag_in_print_order_when_flags_are_grouped_by_path`. |

Gates at the round-3 code commit, in `AGENTS.md` section 9 order: `ruff format --check` 1182 files;
`ruff check` all passed; `pytest` 7246 passed in 724.81s; `node --test` 37 pass, 0 fail. Consumers:
`-k "silver or grade"` 55 passed; `test_open_escalation_usecase.py` 12 passed. Rule tests:
`test_silver_review.py` 41 passed, `test_risk_flags.py` 54 passed (95 together).

## Round 4

Two test rows from the round-3 gap review, base `c397f5cd`. Code commit: `a5af023e`; the docs commit
follows it.

| Row | Red first | After |
| --- | --- | --- |
| Multi-line quote cut at the limit | The W3 test passed the pre-fix arithmetic: a 30-line quote is cut at a newline either way. Reworked to a quote of exactly `CONTEXT_QUOTE_CHARS + 1` whose cut point lands inside a line. Pre-fix arithmetic mutant: `assert 2001 <= 2000`; mid-line mutant: `'+line yyy…' == '…'` fails. | Green. The kept quote text is 1 891 characters, every kept line is a whole fixture line, and the text ends with the `…` marker. |
| `package-lock.json` non-scalar version | `test_should_skip_a_package_lock_row_when_its_version_is_not_a_scalar` has two cases (v3 `packages` map, v1 `dependencies` tree). Mutant dropping the version guard at `risk_flags.py:336`: `lib {'major': 1}` flagged in the v3 case. Mutant widening the guard at `:351`: the same subject in the v1 case. | Green. Both cases return `()`. |

Gates at the round-4 code commit, in `AGENTS.md` section 9 order: `ruff format --check` 1182 files;
`ruff check` all passed; `pytest` 7248 passed, 6 warnings in 927.38s (the warnings are pytest's temp-dir
cleanup in an unrelated test); `node --test` 37 pass, 0 fail. Rule tests: `test_silver_review.py` 41
passed, `test_risk_flags.py` 56 passed (97 together).



