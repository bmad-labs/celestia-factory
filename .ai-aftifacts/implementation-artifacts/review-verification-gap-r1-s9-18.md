# Review — Verification Gap Finder, Story 9.18, round 1

Diff `7edbe47f...5487a776` on `feat/epic-9-reliability`; read at `5487a776`. Lens: does every acceptance
criterion have a test that can fail where the behaviour is used?

## Verdict

FAIL. No high finding, three medium, two low. Each AC has a test that can fail for its main branch, but
AC 2's project-flow spec branch, AC 4's "no live Dev" half, and AC 5's production root are unpinned at the
boundary the product actually runs. AC 3 and AC 6 are proven only by `TC-9.18-01`; that case is NOT RUN.

## What was checked

- **All 7 ACs against `spec-9-18` §"AC to test":** every named test exists, with the spec's name.
- **Builders' five mutants, spot-checked two** (own `/tmp` copy of `git archive 5487a776`, since the
  working tree carries uncommitted 9.15 edits; copy removed after the run):
  - Python preset without `--ignore` → `test_should_ignore_tool_folders_when_the_python_preset_runs_jscpd`
    red. True.
  - `build_outcome` without `spec_status == DONE and dev_live` (`build_result.py:151-152`) → the two rule
    tests: "no result" red, "blocked, no dev" green (pins the other branch), and
    `test_should_write_one_in_review_result_when_done_is_followed_by_the_flip_commit` red with
    `ValueError: too many values to unpack (expected 1, got 2)`. True.
- **Three extra mutants, each run on the clean copy:**
  - Remove the project-flow spec clause (`staging_move.py:61-62`) → `test_staging_move.py` +
    `test_execute_request_usecase.py`: **313 passed**. Finding 1.
  - Pass `True` instead of `live` at the single `build_outcome` call (`read_build_result_usecase.py:398`) →
    `test_read_build_result_usecase.py`: **94 passed**. Finding 2.
  - `scratchpad.root()` returns `/private/tmp/claude-0` (`scratchpad.py:14`) → `test_hook_app.py` +
    `test_check_tool_use_usecase.py` + `test_protected_path.py`: **294 passed**. Finding 3.
- **jscpd falsifier:** reproduced the mechanism with the exact preset globs. Two 40-token duplicate files
  under `.venv/`, one clean file in `src/`: `50.0` without the flags, `0.0` with the seven globs, and
  `jq` reads the report at zero. The mechanism is real; the globs match dot folders.
- **Absence-only tests:** none found. `test_should_put_no_gaps_heading_above_the_question...` pairs
  `"**Gaps**" not in body` with a positive order assert; `test_should_write_one_in_review...` pairs its
  "no flip" absence with `[result] =` and a status assert; the scratchpad allow test asserts exit 0,
  `stdout is None` and no runner call.
- **Ticket Tree tests:** plan file, quick-flow spec, retro (`epic-*-retro-*.md`), a setup-sync
  `README.md`, and the Plan-PR keeps-the-old-rule case all red when their clause is wrong. The
  project-flow spec branch is the exception (Finding 1).
- **Two texts:** the one-part and two-part start tests both fail on the wrong pronoun; the Plan-PR test
  fails if `**Gaps**` returns or the PO body leaves the body. Good.
- **Attribution:** `test_render_settings.py:388-397` covers all seven `runtime/settings/*.json`. The two
  `designs/05-.../settings/*.settings.json` files are outside every check (Finding 4).

## Findings

### 1. [medium] The project-flow Story spec branch of the Ticket Tree rule has no test

- **Changed surface:** `staging_move.py:61-62`

  ```python
      if path.startswith(".ai-aftifacts/implementation-artifacts/") and _SPEC_FILE.search(path):
          return True
  ```

  This is the half of RD-12 that accepts *this Factory's own* flow's Story spec whatever its lines.
- **Impacted site:** the Story merge gate, `execute_request_usecase.py:2110`
  (`_check_harmless(base, remedy, ticket_tree=True)` from `_moved_base`).
- **Existing test evidence:** the five new tests in `test_staging_move.py:98-153` cover the plan file
  (`:101`), a quick-flow spec `.../stories/9-18-gates.md` (`:112`), a retro file (`:124`), a product file
  (`:135`), and the Plan-PR narrow rule (`:146`). None uses
  `.ai-aftifacts/implementation-artifacts/spec-*.md` with a non-`done` line. Verified: with lines 61-62
  deleted, `test_staging_move.py` + `test_execute_request_usecase.py` pass, 313 green.
- **Missing verification:** a Story merge where `staging` moved only by a project-flow spec whose changed
  lines are not `status:` lines (a spec body edit), keeps the grade; and the same diff still refuses for a
  Plan PR.
- **Demonstration:** drop line 61-62, or narrow it to `spec-*/SPEC.md`. The merge refuses `CF402` at the
  graded SHA for a spec edit, which is R17 again on the flow every Story in this repo uses.
- **Consequence:** R17 returns for the project flow and no test fails.
- **Disposition:** `patch`. Add
  `test_should_keep_the_grade_when_staging_moved_only_by_a_project_flow_story_spec` to
  `test_staging_move.py`, beside `:112`, with
  `SPEC = ".ai-aftifacts/implementation-artifacts/spec-3-5-read-back.md"` and a body-line diff.

### 2. [medium] AC 4's "done with no live Dev is still blocked" is pinned only in the rule, not at its caller

- **Changed surface:** `build_result.py:151-152` needs `dev_live`, and `read_build_result_usecase.py:398`
  is the only caller:

  ```python
              paths,
              story_id,
              live,
  ```

- **Impacted site:** `ReadBuildResultUseCase._read`, reached by the hook (`execute`, `live=True`,
  `:173`) and by the loop (`_pass`, `live_story_dev(...)`, `:208`).
- **Existing test evidence:** `test_build_result.py` covers both rule branches. At the use-case level the
  only `done` case is `test_should_write_one_in_review_result_when_done_is_followed_by_the_flip_commit`
  (`:356`), where `locks=FakeLocks(held=(SESSION,))` makes the Dev live, so the loop reads `live=True` and
  the `done` result is suppressed for the live reason. Verified: replacing `live` with `True` at `:398`
  leaves all 94 tests in the file green.
- **Missing verification:** a `building` run whose Dev session is gone (`locks` empty, no process) and
  whose spec reads `done` at its head writes `blocked` "status stayed done: no flip to in-review".
- **Demonstration:** make `_pass` pass `live=True`, or drop the `live` argument and default it `True`. A
  run that really ended at `done` (the override's first commit, the Dev exited) writes no result, the run
  never leaves `building`, and the restart-reset never fires. Silent stall.
- **Consequence:** the half of AC 4 that catches a genuine `done` is unverified at the boundary that reads
  files in the product; only the rule test asserts it.
- **Disposition:** `patch`. In `test_read_build_result_usecase.py`, add
  `test_should_write_blocked_when_the_spec_reads_done_and_the_dev_is_gone`: `_dev(tmp_path,
  status="done")` with `locks=FakeLocks()` and a session that is not live, `execute_loop()`, assert one
  `blocked` result with `"no flip to in-review"`.

### 3. [medium] AC 5's shipped root is untested: a wrong `scratchpad.root()` leaves every test green

- **Changed surface:** `scratchpad.py:12-14`

  ```python
  def root() -> Path:
      """The folder Claude Code keeps its session folders under, resolved for the guard's prefix test."""
      return Path(tempfile.gettempdir()).resolve() / f"claude-{os.getuid()}"
  ```

  and its only caller, `hook_app.py:124`.
- **Impacted site:** `CheckToolUseUseCase._check_write` (`check_tool_use_usecase.py:82`), which every
  Factory session's `PreToolUse` reaches.
- **Existing test evidence:** both scratchpad tests inject the root: the rule tests pass
  `SCRATCHPAD_ROOT`, and `_use_case(..., scratchpad_root=SCRATCHPAD_ROOT)`
  (`test_check_tool_use_usecase.py:39-47`, `:774`). No test calls `scratchpad.root()` or reads it from the
  hook app. Verified: with `root()` returning `/private/tmp/claude-0` (uid 0 instead of 501),
  `test_hook_app.py` + `test_check_tool_use_usecase.py` + `test_protected_path.py` pass, 294 green.
- **Missing verification:** `root()` answers
  `Path(tempfile.gettempdir()).resolve() / f"claude-{os.getuid()}"` (monkeypatch `gettempdir`), and the
  hook's controller refuses a scratchpad path built on any other root.
- **Demonstration:** change the uid, drop `.resolve()`, or hardcode `/private/tmp`. The guest's
  `/private/tmp/claude-501/...` write no longer matches, and the guard denies `CF210` exactly as R4 did —
  with a green suite.
- **Consequence:** the R4 false deny can ship while every gate passes; the builder already recorded that
  the `factory-lab` probe was not re-run, so this is the only local guard on that path.
- **Disposition:** `patch`. Add
  `test_should_answer_the_session_root_when_the_scratchpad_root_is_read` beside the rule tests
  (monkeypatch `tempfile.gettempdir` to `/private/tmp`, assert `/private/tmp/claude-501`), and one hook-app
  test that sends a `Write` to `<root()>/<cwd slug>/<session_id>/scratchpad/report.md` and asserts exit 0.

### 4. [low] The two design settings files' `attribution` is outside every check

- **Changed surface:** `designs/05-claude-code-integration/settings/dev.settings.json:6` and
  `project.settings.json:2`.
- **Existing test evidence:** `check_settings.py` (designs/tools) validates the SchemaStore schema and the
  eight hook events only; it never asserts `attribution`. `test_render_settings.py:388` walks
  `runtime/settings/*.json` only. No test reads the design files for that key.
- **Missing verification:** both design settings files carry
  `{"commit": "", "pr": "", "sessionUrl": false}`.
- **Demonstration:** delete the key from either design file. Every gate passes and the design text no
  longer matches the templates it documents.
- **Consequence:** design drift only; runtime behaviour is covered by Finding 4's sibling test plus the
  UAT.
- **Disposition:** `defer`. It is documentation, and `check_settings.py` is not the place for a Factory
  policy; name it in `deferred-work.md` if the next Story edits the settings reference.

### 5. [low] Only one of the two retro file names is tested

- **Changed surface:** `staging_move.py:65` accepts `RETROSPECTIVE.md` and `epic-*-retro-*.md`.
- **Existing test evidence:** `test_should_keep_the_grade_when_staging_moved_only_by_a_retro_file`
  (`:124`) uses `.ai-aftifacts/implementation-artifacts/epic-9-retro-2026-12-06.md` only.
- **Missing verification:** `.ai-aftifacts/specs/<unit>/RETROSPECTIVE.md` with changed lines is harmless
  for a Story PR.
- **Demonstration:** drop the `RETROSPECTIVE.md` arm; the suite stays green and a quick-flow Retro merge
  that landed first still stales a graded Story PR.
- **Disposition:** `patch`. One more row in `test_staging_move.py`, beside `:124`.

## ACs only the UAT proves

- **AC 3.** The two tests (`test_review_lead_skill_review.py:58-88`) assert sentences in the skill file.
  They cannot see that a reviewer subagent really receives the plan entry or that an outside-`touches`
  path becomes a finding; that is `TC-9.18-01` scenario 2/3 (the case's scenario list names R19 under
  scenario 2's review, and the case text reads the verdict files). The text pins are the right form for a
  skill file, but only the live run proves the behaviour.
- **AC 6.** `test_should_hide_the_commit_trailer...` asserts a dict key in seven rendered templates. That
  Claude Code 2.1.308 honours `attribution.commit` for a *subagent* commit, and that the trailer is gone
  from the product's `git log`, is `TC-9.18-01` scenario 5 only. The builder's own report says so.
- **AC 5's root.** Scenario 4 is the only proof the guest's `<tmp>/claude-<uid>` matches Claude Code's
  folder; Finding 3 is the local half.
- **AC 1's numeric outcome.** A clean product reading `0` is the falsifier (which I reproduced) plus
  scenario 1; the suite pins the command text only, because `npx jscpd` is not a suite dependency. That is
  a fair trade, not a gap.

AC 2, 4 and 7 have executable proofs at their boundary apart from the gaps above.

## Other findings

- `staging_move.py:61` hardcodes `.ai-aftifacts/implementation-artifacts/` and `:21` hardcodes
  `.ai-aftifacts/specs/`, while `plan_pr_only` takes the `planning_artifacts` / `implementation_artifacts`
  roots from config (design row `shared-domain.md:58` says "the project's roots"). If a product points
  those roots elsewhere, the Ticket Tree arm never matches. The spec's Implementation Notes asked to
  "reuse `TICKET_TREE` from `build_result.py:23` for the file names instead of a second list"; only
  `PLAN_FILE` was reused, and `protected_path.py:58-63` holds a third list with the same names. Decide
  whether the roots are fixed or configurable and record it.
- `TC-9.18-01` is NOT RUN and the spec's `## Verification` still lists it open. Scenario 5 is the only
  proof of AC 6; do not close the Story before the VM run.
- The spec's `## Verification` still says `status: 'in-progress'` and the UAT section says NOT RUN; that
  is consistent with the build phase, so only the finding above matters for the close.
