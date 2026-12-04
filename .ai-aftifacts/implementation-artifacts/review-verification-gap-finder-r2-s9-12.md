# Review — Verification Gap Finder, round 2 — Story 9.12 "Gates judge the real thing"

- Object: `git diff 56060a6..16fcaec` on `feat/9-12-gates-judge-the-real-thing` (commit `16fcaec`).
- Context: `git diff 67de6ed..16fcaec`; round-1 rows in `triage-9-12-r1.md`.
- Lens: verification gaps only. Round-1 rows are not re-reported unless their test is still weak.
- Re-ran at `16fcaec` in a clean `git archive` copy: the thirteen new tests pass (`13 passed in 3.64 s`);
  `pytest --collect-only` reports **6,179 tests collected**.

## Findings

### 1. AC5's two 64 KB tests only ever see one failing check, so the refusal is still uncapped and the DM slice is never exercised

- **Severity:** medium (T6 is marked fixed; the defect it names reproduces).
- **Changed surface:** `runtime/celestia/shared/domain/rules/review_packet.py:92-99`
  `return ", ".join(_failure_line(run) for run in checks if ...)`. The join has no cap. Only one check's
  tail is capped, at `review_packet.py:104` `tail = capped_tail(run.summary or "")`.
  `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:329`
  `detail = f"{pr}{sha}:\n{refusal}"[:DETAIL_LIMIT]`.
- **Impacted consumer:** the `CF304` message raised at `set_run_state_usecase.py:313`, and the Delivery
  Manager's `inbox.item.detail`.
- **Existing test evidence:** `shared/domain/rules/test_review_packet.py:278`
  `test_should_cap_the_refusal_when_the_check_summary_is_sixty_four_kilobytes` passes exactly one `CheckRun`
  (`:282`) and asserts `len(tail) <= CHECK_TAIL_CHARS` (`:289`). With one check, `tail` is that check's
  1,000-character cap. `modules/story/usecases/test_set_run_state_usecase.py:2259` passes one `CheckRun`
  (`:2262`) and asserts `len(refused.value.message) < 1_200` (`:2275`) and
  `len(item.fields["detail"]) <= 4_000` (`:2276`). One capped tail makes the refusal 1,078 characters, so
  the 4,000 slice never binds.
- **Missing verification:** a refusal built from several failing checks, where `_not_passing` joins more
  than 4,000 characters, and an assertion on the whole `CF304` message and on `detail` at that size.
- **Demonstration (measured in the copy):**
  - 4 failing checks, each with a 64 KB summary → `review_refusal` returns **4,189** characters; 6 checks →
    **6,263** characters, which is the 6,251-character case T6 measured. The suite stays green: no test
    passes more than one failing check.
  - Removing `[:DETAIL_LIMIT]` from `set_run_state_usecase.py:329` leaves
    `test_should_cap_the_dm_detail_when_the_check_summary_is_sixty_four_kilobytes` **passing** (ran it:
    `1 passed`). Reverting `capped_tail` in `_failure_line` does fail the refusal test, so only the
    pre-existing per-check cap is pinned.
- **Consequence:** T6's required fix, "apply the same named cap to the refusal tail", is not in the code,
  and the two tests that claim to prove it are shaped so a single check keeps them green. A red CI with
  four or more failing checks still produces a multi-kilobyte `CF304`, and the DM slice can be deleted
  without a failure.
- **Disposition:** `patch` — in `test_review_packet.py:278`, pass six failing `CheckRun`s (each with the
  64 KB summary) and assert the whole refusal, or the whole tail after the first ` — `, is within a named
  cap; add the cap in `_not_passing`. In `test_set_run_state_usecase.py:2259`, pass four failing checks so
  the joined refusal exceeds 4,000, then assert `len(detail) == DETAIL_LIMIT`; the slice removal must fail.

### 2. T8's UAT command fix is not in the reviewed commit

- **Severity:** medium.
- **Changed surface / site:** `tests/uat/testcases/TC-9.12-01-gates-judge-the-real-thing.md:54`
  `"$CELESTIA" run set --story_id 9-12 --to reviewing --sha <head> --json \` and `:80`
  `"$CELESTIA" request execute --action grade --pr <pr> --sha <head> --json \` at `16fcaec`. `:91` and
  `:102` carry the same two defects.
- **Existing test evidence:** `spec-9-12-gates-judge-the-real-thing.md:160`
  `| T8 | Case owner; no code change | — |` and `report-build-9-12.md:97` "T8 is the case owner's command
  fix". The committed case has no `request_id`, keeps the positional `execute`, and passes `--json`, which
  the shipped catalog refuses (`agent_command_catalog.py:790-830`, `:1052`). The corrected commands exist
  only as an uncommitted working-tree edit (`git status` shows ` M tests/uat/testcases/TC-9.12-01-*.md`).
- **Missing verification:** the fix is not part of the object under review, and no test parses the case's
  `$CELESTIA` lines against `agent_command_catalog.py`, so the same defect can return.
- **Demonstration:** a reviewer who checks out `16fcaec` and runs Scenario 1 or 5 gets
  `CF101 request_id: a move names its request_id` or `CF101 execute is not a flag of celestia request`; the
  live acceptance for AC1–AC5 stays unrunnable exactly as in round 1.
- **Consequence:** the record says T8 is handled while the reviewed tree still ships the refused commands.
  The Story's fix round is judged on `16fcaec`, so T8 is open there.
- **Disposition:** `patch` — commit the working-tree case fix, and add the cheap guard round 1 named: a test
  that runs each `$CELESTIA` line of a new UAT case through the catalog's command and parameter parse.

### 3. T5's packet placeholder is asserted against its own constant, so the old sentence still passes

- **Severity:** low.
- **Changed surface:** `runtime/celestia/shared/domain/rules/review_packet.py:19`
  `NO_SCENARIO = "(no Holdout Scenario or criterion result ran at this SHA)"`.
- **Impacted site:** the packet line emitted at `review_packet.py:84`, reached on the replay path
  `set_run_state_usecase.py:501` `return review_packet(str(request.sha), checks, holdouts)`.
- **Existing test evidence:** `shared/domain/rules/test_review_packet.py:199`
  `assert packet.splitlines()[-1] == NO_SCENARIO`. The expected value is the imported constant, so
  reverting the constant's text keeps the assertion true.
- **Missing verification:** one literal assertion on the sentence the packet prints.
- **Demonstration:** restore `"(no Holdout Scenario ran at this SHA)"`; the suite stays green and the packet
  again gives a criterion-only Story the impossible remedy, which is the T5 defect.
- **Consequence:** half of T5's text change is unpinned; only the `CF304` sentence is held by the exact
  strings in the parametrized rows.
- **Disposition:** `patch` — assert the literal string once in
  `test_should_write_that_no_scenario_ran_when_the_story_has_no_holdout_at_the_sha`.

## Other findings

- **Low:** `runtime/celestia/shared/api/impl/github_gh_api.py:798,813`
  `_HTML_TAG = re.compile(r"<[^>]*>")` / `html.unescape(_HTML_TAG.sub("", value))` removes any
  angle-bracket run, not only HTML. A summary holding inline code such as `` `Vec<String>` `` becomes
  `` `Vec` ``, and GitHub renders inline code literally, so the product loses text the reader would see.
  `test_github_gh_api.py:2009` covers only real tags. Not a verification gap; noticed while tracing T12.

## Checks that passed

| New test | Revert experiment | Result |
| --- | --- | --- |
| `test_should_carry_stdout_then_stderr_..._measured_check_fails` | `tail = output` | fails |
| `..._zero_check_fails` | `tail = output` | fails |
| `test_should_raise_no_dependency_flag_..._name_the_package` | `_planned(...)` → `()` | fails (grade silver) |
| `test_should_raise_the_dependency_flag_...` | same | passes (opposite-direction pin) |
| `test_should_refuse_cf101_when_a_staging_result_names_a_criterion` | drop the staging check | fails |
| `test_should_accept_a_criterion_result_when_the_target_is_story` | same | passes (opposite-direction pin) |
| `test_should_write_one_reviewing_move_when_the_only_result_is_a_criterion` | drop the `criterion` branch | fails (CF304) |
| `test_should_answer_cf304_when_the_dm_inbox_cannot_be_read` | move the lookup out of the guard | fails (OSError) |
| `test_should_write_one_item_at_each_head_...` | key without the SHA | fails |
| `test_should_cap_the_dm_detail_..._sixty_four_kilobytes` | drop `[:DETAIL_LIMIT]` | **passes — finding 1** |
| `test_should_strip_the_html_...` | `return value` | fails |
| `test_should_keep_a_scenario_and_a_criterion_apart_...` | string keys | fails |
| `test_should_cap_the_refusal_..._sixty_four_kilobytes` | `tail = run.summary` | fails (per-check cap only) |

- **AC1 (T7):** `test_should_write_one_reviewing_move_when_the_only_result_is_a_criterion` seeds through
  the record store with `_seed_criterion` (`test_set_run_state_usecase.py:2164`), which writes
  `"criterion": criterion` and no `scenario_id`; it passes the move (`to == "reviewing"`) and asserts the
  packet line `criterion 1-2-3: pass`. Removing the `criterion` branch from `holdout_results` turns it into
  `CF304`.
- **AC3 (T1):** `test_should_raise_no_dependency_flag_when_the_plans_dependencies_name_the_package` grades a
  PR that adds `httpx` with a plan that lists it. With `_planned` returning `()` the grade becomes silver,
  and the test fails.
- **Count:** `report-build-9-12.md:121` and `spec-...:172` record 6,179; `pytest --collect-only` reports
  6,179. The 6,166 at `56060a6` (`spec:...:127`) is consistent: the fix adds thirteen tests.
- **T14:** recorded in the spec's deferred list with `owner: 'Story 5.6 owner'`
  (`spec-9-12-gates-judge-the-real-thing.md:19`). T8 has no deferred-register row; its only owner is the
  prose "case owner" (finding 2).
