# Verification report: Story 9.24 — A Setup merge never voids a graded Story PR

Verified `c2ba4d68` (code `f8ede72d`) on `story/9-24-a-setup-merge-never-voids-a-graded-story-pr`,
base `37b5ebaf`. Verifier `verifier-9-24`, model deepseek-v4.1-flash, 2026-12-09.

Verdict: **FAIL at `c2ba4d68`.** AC 2 passes and the AC 1 feature clause passes. The widened
`kind: fix` rule cannot be obeyed together with the same skill's Fix Stories section: the plan is
refused `CF610` on read. The corrected `:359` sentence is also pinned by no test. Both defects are
reproduced below. A round-2 edit is already in the worktree (section 0).

No product file was edited. `factory-lab` was not started or stopped. The host was not a UAT bed.

## 0. Environment and drift

- Host: macOS on the User's Mac, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`,
  timezone `+07`. Python 3.14 through `uv`, Node 26.
- Read copies: `$TMPDIR/celestia-verify-9-24/repo` (gates) and `$TMPDIR/celestia-verify-9-24/mutants`
  (mutants), each exported with `git archive c2ba4d68 | tar -x`. The builder's worktree was never
  patched.
- **Drift while this verification ran.** At 01:25–01:39 the builder's worktree
  `/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/celestia-work-9-24` holds 7 modified files
  against `c2ba4d68` (`skills/factory-po/SKILL.md`, both test files, `can_claim.py`, the spec), and a
  `pytest` started there at about 01:40. That is the round-2 fix for `triage-9-24-r1.md` X1/X4/X5/X6,
  not product evidence. Every result below is from the committed tree of `c2ba4d68`.
- No mutant or gate process of this session is left running. The first gate-3 attempt was stopped by
  the harness at 99 %; the rerun is the count in section 1.

## 1. Gates at `c2ba4d68`, one run each, `AGENTS.md` section 9 order

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` | 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `7223 passed in 665.96s (0:11:05)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` | 0 |

Gate logs: `$TMPDIR/celestia-verify-9-24/pytest2.log`.

## 2. Falsification, one mutant per item

`pytest` below is `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with
pyyaml==6.0.2 pytest`, run from `$TMPDIR/celestia-verify-9-24/mutants`.

| # | Mutant | Command | Result |
| --- | --- | --- | --- |
| a | Deleted the rule sentence from the skill (`SKILL.md:347-348`, "Every `kind: feature` or `kind: fix` … `depends_on`.") | `pytest runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py -q` | **RED**: `1 failed, 4 passed`; `assert missing == []`, `Left contains one more item: '`kind: feature` or `kind: fix`'` |
| b1 | Deleted a `STEPS` token's text from the skill: the clause `", and Story 9.26 keeps that sync from stopping on a Ticket Tree path"` | same | **RED**: `1 failed, 4 passed`; `Left contains one more item: 'Story 9.26'` |
| b2 | Deleted the token `"Story 9.26"` from the `STEPS` list itself | same | **GREEN**: `5 passed`. Expected: removing an expectation from the test cannot be seen by that test. The list has no self-check; this is test-weakening, not a product defect. |
| c | Replaced the `depends_on` refusal at `can_claim.py:85-90` with `open_dependency = None` | `pytest runtime/celestia/shared/domain/rules/test_can_claim.py -q` | **RED**: `2 failed, 50 passed`; `test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review` and the older `test_should_refuse_cf413_naming_the_dependency_when_it_is_not_done` both fail `AttributeError: 'NoneType' object has no attribute 'code'` at `test_can_claim.py:185` and `:202` |
| d | Restored the false sentence by replacing `SKILL.md:359-360` with "The `main` → `staging` sync does not write a merged setup Story's status-only `done` commit yet. Until it does, …" | `pytest runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py runtime/celestia/shared/domain/rules/test_can_claim.py -q` | **GREEN**: `57 passed`. No test or assertion covers the correction. **Finding 2.** Same gap as `triage-9-24-r1.md` X5 / `review-9-24-gap-r1.md` F2. |
| e | Extra: removed `depends_on: ["checkout.setup"]` from the skill's example (`SKILL.md:339`) | `pytest … -k example_is_the_plan -q` | **RED**: `1 failed, 4 deselected`; `FactoryError: … stories/1: 'depends_on' is a required property`. Confirms report-9-24 "Deviations 2". |

Mutants a, b1 and c prove the new skill text and the AC 2 pin bind the real source. Mutant d proves
the `:359` correction binds nothing.

## 3. AC map at `c2ba4d68`

| AC (`epics.md`) | Claim | Proving test | File:line |
| --- | --- | --- | --- |
| 1 feature clause (`:2789-2790`) | Every feature Story of the unit lists every setup Story in `depends_on` | `test_should_name_every_setup_rule_when_the_po_reads_the_setup_section` (`STEPS` token "`kind: feature` or `kind: fix`") | `runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:33`, assert `:41`; tokens `:11-25` |
| 1 example | The shown plan puts the setup Story before the feature Story and the feature Story depends on it | `test_should_plan_the_setup_story_before_the_feature_story_when_the_example_is_the_plan` | same file `:55`, assert `:70` |
| 1 gap list | The Plan PR gap list says the feature Stories wait | `STEPS` token "the feature Stories wait for the setup Stories" only | `test_po_skill_setup_stories.py:22`; skill `skills/factory-po/SKILL.md:350-351` |
| 1 fix widening (plan Q4) | Every fix Story lists every setup Story of the unit | none; contradicted by the same section | `SKILL.md:347-348` against `:368-369` and `:387-389`; refusal `runtime/celestia/shared/domain/rules/plan_check.py:61-66` |
| 2 (`:2792-2793`) | The claim refuses a feature Story whose setup Story is not `done` (`in-review`) | `test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review` | `runtime/celestia/shared/domain/rules/test_can_claim.py:188`, assert `:202`; rule `can_claim.py:85-90` |

`_story` gained `kind` (`test_can_claim.py:30-44`) and the pin sets `kind="setup", status="in-review"`
(`:191`). The test body has `# Arrange`, `# Act`, `# Assert`. The name follows
`test_should_<outcome>_when_<condition>`.

AC 1 feature and AC 2: **PASS**. AC 1 fix widening: **FAIL**, see section 4.

## 4. Independent reproduction of the `kind: fix` defect (high)

Probe: `$TMPDIR/celestia-verify-9-24/probe/test_probe_9_24.py`, run against the `c2ba4d68` copy with
the real `YamlPlanRepository`. Input: `checkout.1` (`kind: fix`, `depends_on: ["checkout.setup"]`)
listed first, then `checkout.setup`, then `checkout.2` (`kind: feature`). That is what the new rule
asks for a fix Story, and what the Fix Stories section asks ("Put it at the front of the `stories`
list", `SKILL.md:368-369`; same at `:387-389`).

Real output:

```
.ai-aftifacts/implementation-artifacts/factory-plan.yaml: Story checkout.1 depends on checkout.setup,
which the plan lists after it; move checkout.setup before checkout.1
```

The refusal is `CF610` from `plan_check.py:61-66`, raised for the whole plan on read
(`yaml_plan_repository.py:88`). No Story of that plan is claimable. The rule and the Fix Stories
section cannot both be obeyed. The Story introduced this pair: before `f8ede72d` no sentence made a
fix Story depend on a setup Story.

This matches `review-9-24-edge-r1.md` F1, reproduced here from the program, not from the review text.
The approved scope includes `kind: fix` (plan Q4), so the approved contract is not met at `c2ba4d68`.

## 5. Skill text against the AC

At `c2ba4d68`:

- `SKILL.md:347-348`: "Every `kind: feature` or `kind: fix` Story of a work unit lists every
  `kind: setup` Story of the same unit in `depends_on`." AC 1 says "every feature Story of that unit
  lists them"; the sentence covers that and the approved fix widening.
- `SKILL.md:350-351`: "The Plan PR's gap list says \"the feature Stories wait for the setup
  Stories\", never \"the setup Stories do not block the feature Stories\"." AC 1's gap-list clause is
  stated.
- `SKILL.md:351-352`: the short wait cites Story 9.16 (`done`) and Story 9.26 (Ticket Tree path).
- `SKILL.md:359-360`: the stale claim is corrected. No test pins it (mutant d).

The words follow the AC. The placement of the fix Story is what fails, not the rule sentence.

## 6. The spec's `## Verification`, against these runs

| Spec says | This round | Verdict |
| --- | --- | --- |
| `1182 files already formatted` | same | matches |
| `All checks passed!` | same | matches |
| `7223 passed in 717.33s` | `7223 passed in 665.96s` | count matches; duration differs by host load |
| `37 pass`, `0 fail` | `tests 37`, `pass 37`, `fail 0` | matches |
| AC 1 red proof, four missing tokens | mutant a red with the first token; b1 red with `Story 9.26` | matches |
| AC 1 example red proof | mutant e red on the required property | matches |
| AC 2 red proof, `AttributeError` `NoneType` | mutant c red with the same error | matches |
| `TC-9.24-01` NOT RUN | still NOT RUN | accurate |
| status `in-review` | `in-review` in the committed frontmatter | accurate |

The Verification makes no false claim. It does not say the `:359` correction is pinned, so its silence
is not an overstatement; the gap is real (section 2, mutant d).

## 7. Deferred item at `deferred-work.md:80`

Entry: "The `main` → `staging` sync does not write a merged setup Story's status-only `done` commit,
although AD-6 and AD-7 say it does."

Decision: **close it at Story close.** The code fix is Story 9.16:
`sync_staging_handler.py:239` calls `_write_setup_done`, `:289` defines it, `:329` calls `_done_on`,
and `spec-9-16`'s Verification records the live `109-…: done` commits. Story 9.24 removes the last
prose copy of the false claim (`SKILL.md:359` before the fix; the corrected sentence at `:359-360`
after it). The register rule is "A Story that fixes an item removes it here and from the spec it came
from". The removal is a close-time artifact edit; plan Q1 calls it optional. It is not part of
`c2ba4d68`, so the entry is still open in the tree under test.

## 8. UAT case `TC-9.24-01`

Verdict: **NOT RUN** — correct, and no run folder exists.

| Check | Result |
| --- | --- |
| Case file | `tests/uat/testcases/TC-9.24-01-a-setup-merge-never-voids-a-graded-story-pr.md`, added by `c3955cc1` (ancestor of the base `37b5ebaf`), unchanged by the Story |
| Test plan row | `tests/uat/test-plan.md:652`, status `NOT RUN (run after 9.26)` |
| Run folder | `tests/uat/run/2026-12-09-02/` does not exist in the worktree or on the host. `tests/uat/run/2026-12-09-01/` is another case. |
| Exit capture | None, and none is needed: both scenarios pass on file and record content, not on a command exit. The only shell status is `wait_until.sh`; a timeout leaves the evidence file absent, so the pass condition fails. |
| Tools | `tests/uat/harness/wait_until.sh` exists and is executable; the fixture `tests/uat/run/2026-12-08-02/fixture/setup.sh` exists; `gh`, `git`, `jq`, `uv` are on `factory-lab` per `AGENTS.md` section 15. |
| Format | 8 `**Given**/**When**/**Then**/**And**` lines, all with the two-space break; every path uses `$PROJECT_ROOT`, `$PRODUCT_ROOT`, `$FACTORY_HOME` or `$RUN_DIR`. |

The case would fail at `c2ba4d68` for a fix Story by construction (section 4). Its Scenario 1 checks
only feature Stories, so it would not catch that defect; that is a case gap to fix with X1.

## 9. Findings

1. **HIGH — the `kind: fix` rule refuses its own plan (`CF610`).** `SKILL.md:347-348` against
   `:368-369` and `:387-389`; reproduced in section 4. Fix: say the ordering rule ("a Story is listed
   after the Story it depends on"), move a fix after its unit's setup Stories, and change both
   "`depends_on: []`" lines. Same as triage X1.
2. **MEDIUM — the corrected `:359` sentence is pinned by nothing.** Mutant d restores the false text
   and the suite stays green (57 passed). Same as triage X5.
3. **NOTE — `STEPS` has no self-check.** Deleting a token from the list weakens the test silently
   (mutant b2, green). This is ordinary test-weakening, not a product defect; triage X4 already asks
   for per-clause assertions.
4. **NOTE — worktree drift.** Round-2 edits are uncommitted at 01:25–01:39 in
   `celestia-work-9-24`, with a `pytest` running there. This report verifies `c2ba4d68` only; the
   branch head may move before the next gate.

## 10. Verdict

**FAIL at `c2ba4d68`.** Four gates are green with real counts; mutants a, b1, c and e go red for the
named reason; AC 2 and the AC 1 feature clause are proven. The approved `kind: fix` widening is
unusable: a plan that follows the skill is refused `CF610`, and no test covers the restored false
sentence. UAT `TC-9.24-01` is NOT RUN with no run folder, as the spec and plan say.

## Round 2

Verified `4349932f` (code `e9814609`, docs `4349932f`) on
`story/9-24-a-setup-merge-never-voids-a-graded-story-pr`, base `37b5ebaf`. Verifier `verifier-9-24`,
model deepseek-v4.1-flash, 2026-12-09.

Verdict: **PASS at `4349932f`.** Round 1's two blockers are closed: the fix Story now sits after its
unit's Setup Stories and the plan reads, and the corrected `:361` sentence is pinned. The three rule
clauses are pinned one assertion each. No product file was edited; `factory-lab` was not started; the
worktree was clean at `4349932f` when the gates ran. After them it moved to `9d0627f6` ("test(9-24):
pin the Plan PR prohibition of the no-block sentence", two test lines) and holds uncommitted work; every
result below is from the frozen `4349932f` export.

Read copies: `$TMPDIR/celestia-verify-9-24/r2-repo` (gates), `r2-mutants` (mutants), `r2-probe` (the
`plan_check` pair), each exported with `git archive 4349932f | tar -x`. No process of this round is
left running.

### Gates at `4349932f`

| # | Command | Real output | Exit |
| --- | --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1182 files already formatted` | 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` | 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `7229 passed in 715.69s (0:11:55)` | 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` | 0 |

Gate log: `$TMPDIR/celestia-verify-9-24/r2-pytest.log`. Baseline of the four touched test files in the
mutant copy: `83 passed`.

### Mutants at `4349932f`

`pytest` is the gate-3 command, run from `$TMPDIR/celestia-verify-9-24/r2-mutants`.

| # | Mutant | Command | Result |
| --- | --- | --- | --- |
| a | Deleted the rule sentence (`SKILL.md:347-348`, "Every `kind: feature` or `kind: fix` … `depends_on`.") | setup + fix + user-issue test files | **RED**: `2 failed, 29 passed`; `test_should_name_every_setup_rule_when_the_po_reads_the_setup_section` and `test_should_state_the_setup_dependency_rule_when_the_po_reads_the_setup_section` |
| b1 | Deleted clause "lists every `kind: setup` Story" | `test_po_skill_setup_stories.py` | **RED**: `1 failed, 10 passed`; the clause test fails its first assertion |
| b2 | Deleted clause "of the same unit" | same | **RED**: `1 failed, 10 passed`; the clause test fails its second assertion |
| b3 | Deleted clause "in `depends_on`" | same | **RED**: `1 failed, 10 passed`; the clause test fails its third assertion |
| c | Replaced `can_claim.py:85-90` with `open_dependency = None` | `test_can_claim.py` | **RED**: `2 failed, 50 passed`; the AC 2 pin and the older `CF413` test fail `AttributeError: 'NoneType' object has no attribute 'code'` at `test_can_claim.py:185` and `:202` |
| d | Restored the stale sentence at `SKILL.md:361` ("does not write … commit yet") | setup + fix + user-issue test files | **RED**: `1 failed, 30 passed`; `test_should_state_the_sync_writes_done_when_the_po_reads_the_setup_section` on the absence assertion |
| e | `plan_check` pair on the skill's example plus a `kind: fix` Story (`r2-probe/test_r2_plan_pair.py`) | `pytest … -q -s -c /dev/null` in `r2-repo` | fix **after** its setup Story: `plan_problem(...) is None`, test passes. fix **before** it: `FactoryError` code `CF610`, message "Story checkout.fix depends on checkout.setup, which the plan lists after it; move checkout.setup before checkout.fix", `PLAN_INVALID` |

Every round-1 gap now has a test that goes red for the named reason. The `plan_check` pair is the
program's output, not a reading of the skill text.

### AC map at `4349932f`

| AC (`epics.md`) | Claim | Proving test | File:line |
| --- | --- | --- | --- |
| 1 feature and fix (`:2789-2790`, plan Q4) | Every feature or fix Story of the unit lists every setup Story of the unit in `depends_on` | `test_should_state_the_setup_dependency_rule_when_the_po_reads_the_setup_section` (three clause asserts); `test_should_name_every_setup_rule_when_the_po_reads_the_setup_section` (token "`kind: feature` or `kind: fix`") | `runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py:116-125`, `:50`; skill `skills/factory-po/SKILL.md:347-348` |
| 1 ordering | A dependency is listed before the Story that needs it, so the plan reads | `test_should_state_that_a_dependency_is_listed_after_the_story_that_needs_it`; `test_should_read_the_plan_when_the_example_gains_a_fix_story_after_its_setup_story` (`plan_problem` is `None`) | same file `:137`, `:166` (`assert problem is None` at `:179`); rule `plan_check.py:61-66` |
| 1 feature example | The shown plan puts the setup Story before the feature Story, which depends on it | `test_should_plan_the_setup_story_before_the_feature_story_when_the_example_is_the_plan` | same file `:72`, assert `:87`; skill `SKILL.md:339` |
| 1 fix placement | A fix Story sits after its unit's Setup Stories, and both fix sections say so | `test_should_place_a_fix_story_after_the_setup_stories_when_the_po_reads_the_fix_section`; `test_should_name_one_fix_story_after_the_setup_stories_when_the_grade_drops`; `test_should_add_one_fix_story_mid_unit_after_the_setup_stories` | `test_po_skill_setup_stories.py:146`; `test_po_skill_fix_stories.py:64`; `test_po_skill_user_issue.py:33` |
| 1 gap list | The Plan PR says the feature Stories wait for the setup Stories | `test_should_name_the_setup_wait_in_the_plan_pr_body_when_the_plan_holds_setup_stories` (present in `### The Plan PR`, absent from the setup section) | `test_po_skill_setup_stories.py:156`; skill `SKILL.md:429-431` |
| 2 (`:2792-2793`) | The claim refuses a Story whose setup dependency is not `done` (`in-review`) | `test_should_refuse_todo_cli_1_when_its_setup_story_is_in_review`, message "after its `done`" | `runtime/celestia/shared/domain/rules/test_can_claim.py:188`, assert `:202`; rule `can_claim.py:85-90` |

AC 1 covers `kind: feature` and `kind: fix` in one sentence and in the tests. AC 2 is unchanged in
behaviour; only its message now names the `done`, which the sync writes.

### Spec `## Verification` against this round

| Spec says | This round | Verdict |
| --- | --- | --- |
| `1182 files already formatted` | same | matches |
| `All checks passed!` | same | matches |
| `7229 passed in 700.01s` | `7229 passed in 715.69s` | count matches; duration differs by host load |
| `37 pass`, `0 fail` | `tests 37`, `pass 37`, `fail 0` | matches |
| Gates at `e9814609` | gates ran at the tree of `4349932f`; `4349932f` changes the report and the spec only | equivalent; no defect |
| fix Story before setup answers `CF610` | probe answers `CF610` with the quoted message | matches |
| rule clauses each fail a named assertion | mutants b1–b3 red on the clause test | matches |
| `TC-9.24-01` NOT RUN | still NOT RUN | accurate |

No overstatement found.

### `deferred-work.md:80`

Entry: "The `main` → `staging` sync does not write a merged setup Story's status-only `done` commit,
although AD-6 and AD-7 say it does."

Confirmed from the code at `4349932f`: `sync_staging_handler.py:239` calls `_write_setup_done`, the
method is defined at `:289`, it calls `_done_on` at `:329` (defined at `:469`). Story 9.16 shipped the
write; `spec-9-16`'s Verification records the live `done` commits. Story 9.24 removes the last prose
copy of the false claim and pins its absence (`test_should_state_the_sync_writes_done...`).

Verdict: **remove the entry at Story close.** The register rule is "A Story that fixes an item removes
it here and from the spec it came from". The code fix belongs to 9.16; 9.24 closes the prose half. The
entry is not edited by this report, as instructed.

### UAT `TC-9.24-01`

Ready for the batch. The case is unchanged since `c3955cc1`, `**Status**` stays NOT RUN,
`tests/uat/test-plan.md:652` stays NOT RUN, and the batch sets `RUN_DIR=tests/uat/run/2026-12-09-02/`
(the case takes `RUN_DIR` from the caller and does not hard-code it; the folder does not exist yet).
The harness is present (`tests/uat/harness/wait_until.sh`, executable), the fixture
`tests/uat/run/2026-12-08-02/fixture/setup.sh` is present, all 8 GWT lines keep the two-space break,
and every path uses `$PROJECT_ROOT`, `$PRODUCT_ROOT`, `$FACTORY_HOME` or `$RUN_DIR`.

Scenario 1's check filters `kind in ("feature", "fix")`, so the new fix rule is covered by the case.

## Round 3 (final confirmation)

Verified `d3effb71` (code `dd3fe56a`), over the round-2 PASS at `4349932f`, same branch and base
`37b5ebaf`. Worktree clean at `d3effb71`. No product file edited by this round; `factory-lab` was not
started. Copies: `$TMPDIR/celestia-verify-9-24/r3-repo`, `r3-mutants`; plan pair at
`$TMPDIR/celestia-verify-9-24/r3-plan-pair.py`.

Gates at `d3effb71`: `ruff format --check` `1182 files already formatted`; `ruff check` `All checks
passed!`; `pytest` `7229 passed in 545.50s (0:09:05)`, exit 0; `node --test` `tests 37`, `pass 37`,
`fail 0`. The spec's Verification says `7229 passed in 886.29s`; count and other gates match.

Placement:

- `skills/factory-delivery-manager/SKILL.md:393-394`: "at the front of its work unit, after the Setup
  Stories it depends on, and before that unit's feature Stories". No "before any planned Story" is left
  (`grep` finds none).
- `grade_readiness_usecase.py:441`: "a fix Story at the front of its work unit, after the Setup Stories
  it depends on". The pinned phrase moved with it
  (`test_delivery_manager_skill_readiness.py:33`, "at the front of its work unit, after the Setup
  Stories it depends on").
- The `in-review` sentence (`SKILL.md:362-364`) now says the spec keeps its pre-build status, the Dev's
  flip stays uncommitted (Story 9.26), and the run stays `in-review`.
- `plan_check` over the skill's example: fix after its setup → `None`; fix before it → `CF610`, "Story
  checkout.fix depends on checkout.setup, which the plan lists after it; move checkout.setup before
  checkout.fix". Both probe tests pass.

Scope: `git diff --name-only 37b5ebaf..d3effb71 -- runtime/celestia | grep -v '/test_'` prints only
`grade_readiness_usecase.py` and `can_claim.py` (the message line at `:89`). Every other change is a
skill, a test or a `.ai-aftifacts` artifact. No `plan_check`, `sync_staging_handler`,
`execute_request_usecase`, schema or design change.

Verdict: **PASS at `d3effb71`.**
