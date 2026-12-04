# Review — Verification Gap Finder, round 1 — Story 9.12 "Gates judge the real thing"

- Object: `git diff 67de6ed..56060a6` on `feat/9-12-gates-judge-the-real-thing` (commit `56060a6`).
- Story: `epics.md:2481-2504`, CAP-12 (`SPEC.md:157-166`), FR-9, FR-31, FR-33, NFR-5.
- Lens: verification gaps only (regression, missing-adoption, broken verification). Findings are listed
  with the severity the round asks for, not with the lens prompt's neutral format.
- Re-ran on `56060a6` in this worktree: `pytest` → **6166 passed** in 485 s; `ruff format --check` →
  1137 files already formatted; `ruff check` → All checks passed; `node --test "installer/**/test_*.mjs"`
  → 36 pass, 0 fail.

## Findings

### 1. AC3's plan-to-grade wiring has no test, so the planned package can flag again with the suite green

- **Severity:** high.
- **Changed surface:** `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:459`
  `dependency_flags(self._manifests(changed, base, sha), self._planned(story_id)),` and `:664-672`
  `def _planned(self, story_id: str) -> tuple[str, ...]:`.
- **Impacted consumer:** the PR Grade path `ExecuteRequestUseCase._grade` → `pr_grade(... risk_flags(
  always_review_flags(...), dependency_flags(...), ...))`, which writes `grade.pr.fields["risk_flags"]`
  and decides Silver/Gold.
- **Existing test evidence:**
  - `runtime/celestia/shared/domain/rules/test_risk_flags.py:386` `test_should_raise_no_unplanned_flag_when_the_package_is_in_the_plans_dependencies`
    calls `dependency_flags(manifests, ("httpx",))` directly. It never reads a `Story` or a plan.
  - `runtime/celestia/shared/files/repositories/test_yaml_plan_repository.py:177-178` asserts
    `stories[1].dependencies == ("httpx",)`. It stops at the parse.
  - The only grade test that observes a dependency flag, `test_execute_request_usecase.py:3878`
    `test_should_write_silver_naming_the_dependency_when_the_pr_adds_one`, runs on `STAGING_PLAN`
    (`test_execute_request_usecase.py:86-96`, `stories: []`), so `_planned` answers `()` and the flag
    fires. No execute-request test has a `stories[].dependencies` entry.
- **Missing verification:** one grade where the plan's entry names the added package and
  `grade.fields["risk_flags"] == []`, plus one where it does not and the flag is present.
- **Demonstration:** delete `self._planned(story_id)` (or make `_planned` return `()`), so a planned
  package is flagged `unplanned-dependency` again. Every test above still passes: the rule tests pass
  their own tuple, the YAML test never grades, and the grade test's plan has no Stories. The regression
  ships as every planned dependency costing Silver, which is the fact AC3 exists to remove.
- **Consequence:** AC3's "Then" is proven only inside the pure rule; the caller that supplies the list is
  unpinned.
- **Disposition:** `patch` — add to `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py`
  a `_gold_world` whose seeding plan carries `stories: [{id: ..., dependencies: [httpx]}]`, push a
  `package.json` that adds `httpx`, run `_grade_request`, and assert
  `grade.fields["risk_flags"] == []`; keep one sibling where the plan names another package and the
  single `unplanned-dependency` flag is asserted.

### 2. AC5's tail cap is untested at exactly the two places the 64 KB summary reaches

- **Severity:** medium.
- **Changed surface:** `runtime/celestia/shared/domain/rules/review_packet.py:101`
  `tail = capped_tail(run.summary or "")` and
  `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:328`
  `detail = f"{pr}{sha}:\n{refusal}"[:DETAIL_LIMIT]`.
- **Impacted consumer:** the `CF304` message raised at `set_run_state_usecase.py:313` and the Delivery
  Manager's `inbox.item.detail` (`:329-335`).
- **Existing test evidence:**
  - `shared/domain/rules/test_review_packet.py:244` builds
    `CheckRun(..., "3 tests failed\nE   assert 1 == 2")`: two lines, 27 characters, well inside both caps.
    A version of `review_packet._failure_line` without `capped_tail` produces the identical string and
    passes.
  - `modules/story/usecases/test_set_run_state_usecase.py:2103` asserts substrings
    (`"assert 1 == 2" in item.fields["detail"]`); it never checks a length, so dropping the
    `[:DETAIL_LIMIT]` slice also passes.
  - `shared/domain/rules/test_quality_contract.py:596` caps the *posted check body*
    (`check_run_body`), a different surface: `tail or reason` in `check_run_body`, not the refusal or
    the inbox item.
  - Repo-wide search for `capped_tail|DETAIL_LIMIT` in `*test_*.py` returns no test; the only 4000-char
    assertion anywhere is `test_github_watch.py:182` for `user-reply.text`.
- **Missing verification:** a `CheckRun.summary` of more than 10 lines / 1000 characters whose refusal
  holds only the last members, and a refusal longer than 4000 whose DM `detail` is exactly 4000.
- **Demonstration:** drop `capped_tail` from `_failure_line` and the `[:DETAIL_LIMIT]` slice from
  `_blocked`. A 64 KB `output.summary` then produces a 64 KB `CF304` message and a DM item whose `detail`
  breaks `P_INBOX_ITEM.schema.json`'s `maxLength: 4000` (`designs/02-factory-records/P_INBOX_ITEM.schema.json`,
  the `detail` row added for this Story). Both AC5 tests pass because their fixtures are short.
- **Consequence:** the Story's own deferred item ("`capped_tail` keeps its last 10 lines and 1000
  characters when the refusal is built") is unverified; the worst input it names ships unproven.
- **Disposition:** `patch` — in `test_review_packet.py`, give `CheckRun.summary` 15 lines and assert the
  refusal's tail lines equal the last 10; in `test_set_run_state_usecase.py`, assert
  `len(item.fields["detail"]) <= 4000` on a refusal longer than 4000, mirroring
  `test_github_watch.py:182`.

### 3. AC1's "the `reviewing` move passes on them" is tested only in the pure rule

- **Severity:** medium.
- **Changed surface:** `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:309-314`
  `checks, holdouts = self._review_inputs(sha, request.story_id)` /
  `refusal = review_refusal(checks, holdouts, sha, before.validated_sha)`.
- **Impacted consumer:** `agent.run.set` to `reviewing` (the move the AC names).
- **Existing test evidence:**
  - `shared/domain/rules/test_review_packet.py:211` `test_should_pass_the_review_gate_when_the_only_record_is_a_proven_criterion_at_sha`
    calls `review_refusal` directly with a hand-built criterion `Record`.
  - `modules/story/usecases/test_set_run_state_usecase.py:291-303` `_seed_holdout` writes only
    `{"target", "scenario_id", "sha", "result", "story_id"}`; the whole file has no `criterion` string.
    The passing path (`:904`) asserts the packet with `HS-07: pass` only.
- **Missing verification:** a `validating` Story whose holdout log holds only criterion records, moved to
  `reviewing`, with the packet line `criterion 1-2-3: pass` and the state record written.
- **Demonstration:** change `_review`/`_review_inputs` to pass only records with a string `scenario_id`
  (a plausible "keep the gate on Scenarios" cleanup) — `review_packet`'s test still passes and the move
  still passes its own test because every seeded record has a `scenario_id`. The product refuses
  `CF304 "no Holdout Scenario ran"` for exactly the Story the AC is about, and no test fails.
- **Consequence:** the AC's second clause is verified one hop below where the AC observes it.
- **Disposition:** `patch` — add to `test_set_run_state_usecase.py` a `_seed_criterion` beside
  `_seed_holdout` and a sibling of `test_should_write_one_reviewing_move_with_the_packet_when_ci_and_the_holdouts_pass`
  that seeds one criterion record and asserts `review_packet` ends with `criterion 1-2-3: pass`.

### 4. Every UAT case command is refused before it reaches the gate; "drivable" is unsupported

- **Severity:** medium.
- **Changed surface:** `tests/uat/testcases/TC-9.12-01-gates-judge-the-real-thing.md:54,80,91,102`.
- **Impacted consumer:** the case's own evidence commands, and the plan row's claim
  `tests/uat/test-plan.md:632` "the case is drivable with the court harness on `factory-lab`".
- **Existing test evidence:** read against the shipped CLI contract:
  - `:54` and `:102` `"$CELESTIA" run set --story_id 9-12 --to reviewing --sha <head> ... --json` omit the
    required `request_id`: `agent_command_catalog.py:830`
    `'required': ['request_id', 'story_id', 'to'],`, and `SetRunStateRequest.from_params` refuses
    `CF101 "request_id: a move names its request_id"` (`set_run_state_request.py:45-49`).
  - `:80` and `:91` start with `"$CELESTIA" request execute ...`; the command is `celestia request`
    (`agent_command_catalog.py:1036`), so `execute` is a positional word:
    `agent_command.py:170-171` `raise InputError(f"{word} is not a flag of {command.command}; ...")`.
  - All four pass `--json`, which no agent command declares; `agent_command.py:174-175`
    `raise InputError(f"{name} is not a field of {command.command}; ...")`. Agent commands return the
    response object already (`cli_app.py:407`, `agent_call`).
  - `:80` also omits `story_id`, which `action: grade` requires (`agent_command_catalog.py:1081` and the
    `grade` row `then: required: story_id, pr, sha`).
  - No test or run exists for the case: it is `NOT RUN` in both `test-plan.md` and the spec.
- **Missing verification:** the case has never been executed and cannot be, as written; the label's
  reason ("drivable") is not evidence.
- **Demonstration:** run any of the four blocks in the guest shell. `run set` answers
  `CF101 request_id: a move names its request_id`; `request execute` answers
  `CF101 execute is not a flag of celestia request`; with those fixed, `--json` answers
  `CF101 --json is not a field of celestia request`. Each scenario's Then is never evaluated.
- **Consequence:** the only live acceptance for AC1, AC2, AC3, AC4 and AC5 has no runnable path, so the
  record's PASS lines rest on unit tests alone.
- **Disposition:** `patch` — correct the commands to `"$CELESTIA" run set --request-id <id> --story-id ...`
  and `"$CELESTIA" request --request-id <id> --action grade --story-id ... --pr ... --sha ...`, drop
  `execute` and `--json`; then either run the case on `factory-lab` or say in the plan row that it is
  unwritten-for-run, not drivable. A cheap guard: a test over `command_at` + `params_from` for each
  `$CELESTIA` line in new UAT cases, so an unparseable command is caught before the VM run.

### 5. The DM item's dedupe key can lose the SHA and every test still passes

- **Severity:** low.
- **Changed surface:** `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:323`
  `request_id = f"runner:review-blocked:{request.story_id}:{sha}"`.
- **Impacted consumer:** the Delivery Manager's inbox for a second review at a new head.
- **Existing test evidence:** `test_set_run_state_usecase.py:2133-2146`
  `test_should_write_one_item_when_the_same_review_is_refused_twice` loops twice on the same SHA and
  asserts `len(_dm_items(world)) == 1`. Neither new test asserts the item's `id`/`request_id`, and no test
  moves the head.
- **Missing verification:** a second refusal at a different SHA writes a second item (and the key holds
  the SHA).
- **Demonstration:** key the item `runner:review-blocked:{story}` alone. The repeat test still sees one
  item; a real second review after a rebase silently writes nothing, so the DM never hears about the new
  red head. The spec and the deferred row both name `runner:review-blocked:<story>:<sha>`; nothing pins it.
- **Consequence:** one dropped DM item per Story per day, invisible to the suite.
- **Disposition:** `patch` — assert the item's `id` equals
  `runner:review-blocked:<story>:<sha>` in the existing test, or add the second-SHA case.

### 6. The recorded pytest count is not the committed tree's count (6164 vs 6166)

- **Severity:** low.
- **Changed surface:** `.ai-aftifacts/implementation-artifacts/spec-9-12-gates-judge-the-real-thing.md:121`
  `| 3 | \`pytest\` | 6164 passed, 0 failed |`, repeated at
  `.ai-aftifacts/implementation-artifacts/report-build-9-12.md:42`.
- **Existing evidence:** the same command on `56060a6` in this worktree reports `6166 passed in 485.23s`.
  The diff adds 21 `def test_` functions (13→16, 242→244, 12→15, 89→91, 88→90, 16→17, 9→10, 6→10,
  24→27 across the nine files), so 6166 is the count of the committed tree.
- **Missing verification:** a recorded run of the SHA under review.
- **Demonstration:** the table's number matches neither the baseline plus the diff nor the head run, so a
  reader cannot tell whether two tests were added after the gate run, whether a test was skipped, or
  whether the count came from another tree. No test can fail on this; it is a record claim.
- **Consequence:** the gate evidence for the Story is not reproducible, which is the one property the
  Verification table exists to give.
- **Disposition:** `patch` — re-run the four commands at `56060a6` and record 6166, or name the tree the
  6164 belongs to.

### 7. A deferred-register entry this Story closes is left in place, with its old expectation

- **Severity:** low.
- **Changed surface:** `.ai-aftifacts/implementation-artifacts/deferred-work.md:411-412`
  `summary: AC 4's "a dependency the Blueprint plans raises no flag" is the Delivery Manager's judgement:
  no record holds the Blueprint's dependency list, so every added dependency raises
  \`unplanned-dependency\` and grades Silver.` and its copy in
  `.ai-aftifacts/implementation-artifacts/spec-5-6-pr-grade-before-any-merge.md:58-68` /
  `:128` (`PLANNED_DEP ... silver`).
- **Existing evidence:** the register's own header, `deferred-work.md:3-4`:
  "A Story that fixes an item removes it here and from the spec it came from." This Story's whole AC3 is
  that entry's blocker (`06-data-modeling/factory-plan.schema.json:122-130` carries `dependencies`,
  `dependency_flags(manifests, planned)` reads it), yet `git show --stat 56060a6` touches neither file,
  and `spec-5-6` still declares a planned dependency Silver.
- **Missing verification:** no check ties a closed blocker to its register row; nothing fails.
- **Demonstration:** a reader of `deferred-work.md` still sees "every added dependency grades Silver" as
  open work, and `spec-5-6`'s expectation table contradicts the shipped rule. The assistant that reads
  the register next will re-defer AC3.
- **Consequence:** the register accumulates a closed item and one implementation record states the
  opposite of the code.
- **Disposition:** `patch` — delete the `deferred-work.md:411-412` entry, mark `spec-5-6`'s `PLANNED_DEP`
  row and its AC-4 prose as superseded by 9.12; no test can guard a register, so this is a record edit.

## Checks that passed

- **AC2 (stdout only).** `test_quality_app.py:352,377,394` do separate the streams: the old
  `f"{completed.stdout}\n{completed.stderr}"` returns 85 for test 1 and success for test 2, so both fail
  under the pre-change code; test 3 pins the `error_output or output` fallback (`quality_contract.py:274`),
  because a stdout-only `zero` reason would answer `ignored`.
- **AC4 (quick Retro, with and without a real deletion).** `test_retro_pr_only.py:125` accepts a
  one-document tree with no `sprint-status.yaml`; `test_execute_request_usecase.py:5681` deletes the file
  in a real clone and asserts `its head drops \`<path>\`` (CF412). The two rule tests at
  `test_retro_pr_only.py:45,79` still refuse the sprint-status-alone and deletion cases under the new
  branch, so the broadened rule does not lose the old refusal.
- **AC5 refusal content (not the cap).** `test_review_packet.py:244` asserts the exact
  `<name>: <conclusion> — <summary>` string, and `test_set_run_state_usecase.py:2103` asserts the same
  text, the SHA and `pr:51:sha:<sha>` in the DM item, so a name-only refusal fails.
- **AC1 record and CF101 boundary.** `test_record_holdout_result_usecase.py:305,330,349` assert the exact
  field set (so a stray `scenario_id` key fails) and both refusal sentences.
- **Deferred design row owner.** `spec-9-12...:9-10` defers `shared-domain.md`'s missing Story field with
  `owner: 'design detail, not scheduled'`, matching `spec-5-6`/`spec-9-11`'s precedent for doc-tier
  rows ("contract change, not scheduled"). `shared-domain.md:14` indeed names no `dependencies` field, so
  the deferral is accurate; no finding.

## New-test audit (wrong implementation that still passes)

| New test | Wrong implementation that still passes | Verdict |
| --- | --- | --- |
| `test_quality_app.py:352` stdout/stderr | merged stream with stderr *first* | covered by `:377` |
| `test_quality_app.py:377` stderr-only | `last_number(stdout or stderr)` | covered (fails) |
| `test_quality_app.py:394` zero reason | `shown = output` only | covered (fails) |
| `test_execute_request_usecase.py:5666` quick retro | skip `retro_pr_only` for a tree with no sprint-status | no test; low, shared rule pinned |
| `:5681` sprint deletion | refuse every deletion | covered (fails) |
| `test_record_holdout_result_usecase.py:305` criterion | write both keys | covered by exact dict |
| `:330`, `:349` CF101 | one-sided presence check | covered |
| `test_set_run_state_usecase.py:2103` DM item | key without the SHA (finding 5); no cap (finding 2) | gaps |
| `:2139` one item on repeat | dedupe ignoring the SHA | same as finding 5 |
| `test_github_gh_api.py:1959,1985` summary/title | read `output.text`; no title fallback | covered (fails) |
| `test_quality_contract.py:596` 10-line cap | no 1000-char cap | part of finding 2 |
| `test_retro_pr_only.py:125` quick accept | accept any one RETRO document | low; rule-level negative exists |
| `test_review_packet.py:211` criterion passes | treat any record as passing | covered (`:222` fails) |
| `:222` failed criterion named | keep `Holdout Scenario <id>` | covered (fails) |
| `:236` packet line | print the bare id | covered (fails) |
| `:244` refusal names summary | no `capped_tail` | finding 2 |
| `test_risk_flags.py:386,397,408` planned/outside/major | `dependency_flags` ignoring `planned` | covered at rule; caller unwired (finding 1) |
