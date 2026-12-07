---
id: '9.18'
title: 'Gates and reviews stay stable'
status: 'in-progress'
epic: '9'
review_loop_iteration: 0
baseline_commit: '8f6a00d2'
deferred: []
---

# 9.18 Gates and reviews stay stable

Source: `epics.md:2624-2654`. Requirements: FR-9, FR-12, NFR-5. Capability: CAP-18
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:213-221`). Decision: RD-12
(`reliability-decisions.md:101`). Spine: AD-16 (`ARCHITECTURE-SPINE.md:476`), AD-6 run result
(`ARCHITECTURE-SPINE.md:236`). Findings R15, R17, R19, R23, R4, R9, R2, R5 in
`tests/uat/run/2026-12-06-03/findings.md`. Proposal: `sprint-change-proposal-2026-12-06-journey-rerun.md`.

As the User,
I want the same code to get the same gate and review answer,
So that a Story is never sent round for a file it did not write (FR-9, FR-12, NFR-5, RD-12).

## Story

The 2026-12-06 journey re-run (`tests/uat/run/2026-12-06-03/`) lost about 40 minutes to gates that judged
the wrong thing, and it showed four small text and guard defects.

- **R15 duplication.** The first feature PR (#81) failed only `factory-quality/duplication`. The python
  preset runs `npx jscpd .` over the whole tree. On a copy of the head the total was 6.77 %, almost all of it
  from `.venv`, `.claude`, `.factory-runtime` and `_bmad`, none of it Story code. With an ignore file the
  same copy read 0.0 (DM transcript 02:57:39-02:57:43). The DM and Dev fixed it in the product with a
  `.jscpd.json` and Plan PR #88.
- **R17 stale base.** The merge of #81 was refused `CF402` twice: at 03:04:22 ("`staging` moved since the
  grade 0496f85, with more than `done` status lines") after the two setup syncs, and at 03:57:12 (grade
  9ce1277) after Plan PR #88, which changed `factory-plan.yaml` only. Each refusal cost a rebase, a new
  validation, a new review, a new grade and a new Silver question (`final/requests.jsonl`).
- **R19 review drift.** PR #81 at `3f5ea07` was approved with 0 findings. At `ea3d02b`, which only merged
  `staging` into the branch, it was sent back with 6 findings, one blocking (`coverage source counts the
  tests`). The Review Lead's own diary at 04:29:53: "I approved PR #81 at 3f5ea07 without giving the reviewer
  the plan entry" (`final/reviews/81/*.json`).
- **R23 read between two commits.** `story/todo-cli.3` holds `bd5078d` (spec `status: 'done'`) then
  `d7ac9a9` "chore: hand off story at in-review". The runner read the first and wrote `blocked` "status
  stayed done: no flip to in-review" at 04:14:26, then read the flip later.
- **R4 scratchpad.** `alerts.jsonl` 02:24:29: rule `protected-path`, tool `Write`, target
  `/private/tmp/claude-501/-Users-admin--celestia-bmad-labs-celestia-factory-test-work-operations-director/b44ce126-d1a5-4465-898a-43a8c562a7ea/scratchpad/report-2026-12-06.md`.
  Claude Code tells every session to keep temporary files in that folder.
- **R9 trailer.** lab-1-dev diary 02:40:36: "The bmad-build-auto implementation subagent committed on its
  own with a Co-Authored-By trailer".
- **R2 start text.** `1.2-start.txt`: "Warning: the Blueprint has no spec; the Factory goes on without
  them."
- **R5 empty heading.** Plan PR #78 body: `**Gaps**` with nothing under it, then `**The question**`, then
  the PO's own `**Gaps I found**` (`1.3-plan-pr-78.json`).

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | the python preset | its duplication check ignores `.venv`, `.claude`, `.factory-runtime`, `_bmad`, `.ai-aftifacts` and `report/`, and a product with no duplicate code reads 0 | `epics.md:2632-2634` |
| 2 | a graded PR and a `staging` that moved only by status-only `done` lines or by Ticket Tree commits (`factory-plan.yaml`, Story specs, retro files) | the merge goes on at the graded SHA; a commit that brings a product file still needs the rebase | `epics.md:2636-2638` |
| 3 | a Story PR review | the Review Lead gives the reviewer subagent the Story's plan entry (`touches`, `dependencies`, `blueprint_refs`) with the packet | `epics.md:2640-2642` |
| 4 | the spec at `HEAD` reads `done` while the Dev session is live (the override's commit before its flip) | the build-result reader writes nothing, and reads the `in-review` flip that follows | `epics.md:2644-2645` |
| 5 | a session writes under its own Claude Code scratchpad folder | the guard allows it | `epics.md:2647-2648` |
| 6 | a product commit by a Factory session | it carries no `Co-Authored-By` trailer | `epics.md:2650-2651` |
| 7 | a start with no spec and the Plan PR body | the start warning reads as one correct sentence and the Plan PR has no empty heading | `epics.md:2653-2654` |

## Implementation Notes

Layers (D18): every decision below is a pure rule in `shared/domain/rules/` with fixture tests; use cases
in `modules/` read files and call the rules; only `shared/api/impl/` and `shared/transports/` touch the
OS. No new error code, no new record field.

### AC 1 — duplication preset

- Today, `installer/presets/python/quality.toml:18` and `installer/presets/go/quality.toml:18` both read:

  ```toml
  command = "npx jscpd . --reporters json; jq -r '.statistics.total.percentage' report/jscpd-report.json"
  ```

  `installer/presets/node/quality.toml:18` scans `src` only and needs no change.
- Change python and go to pass the ignore list on the command line, so the product needs no ignore file:
  `npx jscpd . --ignore "**/.venv/**,**/.claude/**,**/.factory-runtime/**,**/_bmad/**,**/.ai-aftifacts/**,**/report/**,**/.git/**" --reporters json; jq -r '.statistics.total.percentage' report/jscpd-report.json`.
  Confirm the flag with `npx jscpd --help` before the change; the DM's working fix used the same seven
  globs in `.jscpd.json`.
- `runtime/config/test_default_config.py:222-226` pins the tail `jq -r ... report/jscpd-report.json`; keep
  that tail unchanged so `MEASURED_TAILS` still passes.
- Gap for existing products: the installer keeps a product's own `quality.toml` (D28; the 2026-12-06 install
  printed "Kept 10 config files you already have"). The fix reaches a new install only. An existing product
  gets it through a Proposal; say so in the Story's Verification.

### AC 2 — Ticket Tree commits keep a grade (RD-12)

- Rule: `runtime/celestia/shared/domain/rules/staging_move.py:30-37`:

  ```python
  def _harmless(path: str, lines: list[str], wiki: str) -> bool:
      if wiki and (path == wiki or path.startswith(f"{wiki}/")):
          return True
      if path.endswith("sprint-status.yaml"):
          return _only_done(lines, _SPRINT_LINE)
      if _SPEC_FILE.search(path):
          return _only_done(lines, _SPEC_LINE)
      return False
  ```

  `_SPEC_FILE = re.compile(r"/spec-[^/]+\.md$")` (`:16`) matches project-flow specs only. A quick-flow Story
  spec lives at `.ai-aftifacts/specs/<unit>/stories/<n>-<slug>.md` and never matches, so even another
  Story's `done` commit in the quick flow is `stale-base` today.
- Change: add a mode for the Story path. With it, a path is also harmless when it is `factory-plan.yaml`, a
  Story spec of either flow (project `spec-*.md` under the implementation artifacts, quick
  `.ai-aftifacts/specs/<unit>/**`), or a retro file (`RETROSPECTIVE.md`, `epic-*-retro-*.md`), whatever its
  lines. Any other path, such as `README.md` from a `main` → `staging` setup sync, stays not harmless.
  Reuse `TICKET_TREE` from `shared/domain/rules/build_result.py:23` for the file names instead of a second
  list.
- Caller: `execute_request_usecase.py:2013-2022` `_check_harmless`, reached for the Story path through
  `_moved_base(sha, STORY_REMEDY)` at `:1124`. Only the Story path takes the wider rule. Plan, Epic and
  Retro PRs (`:780-792`, `:837-840`, `:904`) keep today's rule: two Plan PRs that both edit
  `factory-plan.yaml` must not merge over each other.
- The refusal text at `:2019-2021` ("with more than `done` status lines") changes for the Story path to name
  the first product path that moved, so the DM knows which commit made the PR stale.
- Design in the same Story: `01-project-structure/shared-domain.md:58` (`staging_move_harmless` row) and
  the note in `07-sequences/03-grade-and-merge.puml:76` ("staging moved since the grade only by done lines or
  the wiki path?").

### AC 3 — the reviewer gets the plan entry

- `skills/factory-review-lead/SKILL.md:100-107` today:

  > The packet, the Blueprint sections the Story names in `blueprint_refs`, the Story itself, and the diff
  > are the whole input of the review.
  >
  > Start one fresh reviewer subagent for each PR SHA. Give it the packet, the Story and its
  > `blueprint_refs` sections, and the diff, and nothing else.

- Change both sentences to add the Story's entry from `factory-plan.yaml` on `origin/staging` (`touches`,
  `dependencies`, `blueprint_refs`), read with `git show origin/staging:.ai-aftifacts/implementation-artifacts/factory-plan.yaml`.
  Tell the reviewer that a changed path outside `touches` is a finding and that a package in `dependencies`
  is planned.
- Test the skill text the way `runtime/celestia/shared/files/repositories/test_review_lead_skill_review.py`
  does today.

### AC 4 — no result between the override's two commits

- Rule: `runtime/celestia/shared/domain/rules/build_result.py:144-147`:

  ```python
  if spec_status in PRE_BUILD_STATUSES:
      return None
  if spec_status != IN_REVIEW:
      return BuildOutcome(BLOCKED, f"status stayed {spec_status or 'unreadable'}: no flip to in-review")
  ```

  `PRE_BUILD_STATUSES = ("draft", "ready-for-dev", "in-progress")` (`:21`).
- Change: `build_outcome` gets one more input, whether the attempt's Dev session is live. A `done` spec with
  a live session returns `None` (no verdict yet), like a pre-build status. A `done` spec with no live
  session stays `blocked` with today's text, so a run that really ended at `done` is still caught.
- Caller: `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:240` in `_read`. The use
  case already holds `locks` and `process` (constructor); the dispatch use case answers the same question
  with `live_dev_session(...)` (`dispatch_story_usecase.py` `_refuse_while_live`). Reuse that rule, do not
  write a second liveness check.
- Spine AD-6 already states this rule (`ARCHITECTURE-SPINE.md:236`, "A spec at `done` while the Dev session
  is live is the override's first commit, before its flip to `in-review`: it writes nothing (R23)").

### AC 5 — the session scratchpad

- Guard: `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:77-80`:

  ```python
  for path in request.paths():
      if not inside_worktree(request.worktree, Path(path)):
          self._report(request, RULE_PROTECTED_PATH, path)
          return HookDecisionResponse.denied(ErrorCode.OUTSIDE_WORKTREE)
  ```

- Change: before that refusal, allow a path under the session's own Claude Code scratchpad:
  `<tmp root>/claude-<uid>/<slug of cwd>/<session_id>/scratchpad/`. The observed slug replaces `/` and `.`
  with `-` (`/Users/admin/.celestia/...` → `-Users-admin--celestia-...`). `CheckToolUseRequest` already
  carries `session_id` and the hook `cwd` (`check_tool_use_request.py:29-55`). Put the path test in a pure
  rule (beside `inside_worktree`, `protected_path.py:111`); the transport passes the tmp root and the uid.
  Another session's scratchpad stays refused `CF210`.
- Gap to verify first: the tmp root. The run saw `/private/tmp/claude-501/` while macOS `TMPDIR` is under
  `/var/folders/`. Read Claude Code 2.1.308's choice on `factory-lab` (one session, one `Write` to its
  scratchpad, read the path from the transcript) before coding the root.
- Design in the same Story: `05-claude-code-integration/hooks.md:33` (`CF210` row: "a write outside the
  session's worktree") gains "or its own scratchpad".

### AC 6 — no commit trailer

- Verified with Context7 (`/websites/code_claude`, settings reference): `attribution` replaced the
  deprecated `includeCoAuthoredBy` (v2.0.62). `attribution.commit: ""` hides the commit trailer,
  `attribution.pr: ""` hides the PR text, `attribution.sessionUrl: false` drops the session link.
  `attribution: false` needs v2.1.281 or later, which 2.1.308 meets, but the vendored schema
  `designs/tools/vendor/claude-code-settings.meta.json` types `attribution` as an object only, so
  `check_settings.py` would refuse `false`.
- Change: add `"attribution": {"commit": "", "pr": "", "sessionUrl": false}` to every Role template in
  `runtime/settings/*.json` (seven files; today their keys are `$schema`, `disableAllHooks`,
  `crossSessionInbound`, `cleanupPeriodDays`, `statusLine`, `permissions`, `env`, `hooks`) and to
  `designs/05-claude-code-integration/settings/dev.settings.json` and `project.settings.json`. Run
  `check_settings.py`.
- A subagent commit uses the session's settings, so the Dev's `bmad-build-auto` subagent loses the trailer
  too. Prove it on the VM (TC-9.18-01 scenario 5), not only by reading the file.

### AC 7 — two texts

- Start warning: `runtime/celestia/modules/control/usecases/start_factory_usecase.py:221-224`:

  ```python
  warning = (
      f" Warning: the Blueprint has no {' and no '.join(check.optional_missing)}; "
      "the Factory goes on without them."
  )
  ```

  One missing part reads "has no spec; ... without them". Make the pronoun match the count ("without it"
  for one part). Update `test_start_factory_usecase.py:512`, which pins the two-part sentence.
- Plan PR body: `runtime/celestia/shared/domain/rules/read_back.py:12,36` puts `GAPS = "**Gaps**"` above
  whatever the PO sends as `body`, and `open_pr_usecase.py:217` passes `request.body` as `gaps`. But
  `skills/factory-po/SKILL.md:414` tells the PO: "`body`: the question first, under `**The question**`,
  then the gaps you found as one list". So `**Gaps**` stands over the question. Drop the runner's `**Gaps**`
  heading and place the PO's body right after the summary: the body already carries the question and the
  gaps (RD-6 puts the question at the top). Update `test_po_skill_plan_approval.py:449-450`, which calls
  `read_back(..., "No gap is open.", ...)`.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `runtime/config/test_default_config.py` — `test_should_ignore_tool_folders_when_the_python_preset_runs_jscpd`, `test_should_ignore_tool_folders_when_the_go_preset_runs_jscpd`, `test_should_scan_src_only_when_the_node_preset_runs_jscpd`, `test_should_ignore_only_the_root_report_folder_when_a_preset_ships`, `test_should_read_zero_when_the_report_is_missing_when_a_preset_runs_jscpd`; the existing `test_should_end_every_measured_command_in_its_number_producer_when_a_preset_ships` stays green |
| 2 | `shared/domain/rules/test_staging_move.py` — `test_should_keep_the_grade_when_staging_moved_only_by_the_plan_file`, `test_should_keep_the_grade_when_staging_moved_only_by_a_quick_flow_story_spec`, `test_should_keep_the_grade_when_staging_moved_only_by_a_retro_file`, `test_should_refuse_when_a_setup_sync_brought_a_product_file`, `test_should_keep_todays_answer_when_the_plan_path_reads_a_plan_file_move`, `test_should_keep_the_grade_when_staging_moved_only_by_a_project_flow_story_spec`, `test_should_keep_the_grade_when_staging_moved_only_by_a_quick_units_plan_file`, `test_should_keep_the_grade_when_staging_moved_only_by_a_quick_units_spec`, `test_should_keep_the_grade_when_staging_moved_only_by_a_quick_units_retro`, `test_should_refuse_a_product_file_named_like_a_ticket_tree_file`; `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_merge_a_story_pr_when_staging_moved_only_by_a_plan_pr`, `test_should_refuse_cf402_naming_the_path_when_staging_moved_by_a_product_file`, `test_should_refuse_a_plan_pr_when_staging_moved_by_another_plan_pr` |
| 3 | `shared/files/repositories/test_review_lead_skill_review.py` — `test_should_give_the_reviewer_the_plan_entry_when_a_story_pr_is_reviewed`, `test_should_name_a_path_outside_touches_as_a_finding_when_the_skill_briefs_the_reviewer` |
| 4 | `shared/domain/rules/test_build_result.py` — `test_should_write_no_result_when_the_spec_reads_done_and_the_dev_is_live`, `test_should_write_blocked_when_the_spec_reads_done_and_no_dev_is_live`; `modules/delivery/usecases/test_read_build_result_usecase.py` — `test_should_write_one_in_review_result_when_done_is_followed_by_the_flip_commit`, `test_should_write_blocked_when_the_spec_reads_done_and_the_dev_is_gone` |
| 5 | `shared/domain/rules/test_protected_path.py` — `test_should_allow_a_write_when_the_path_is_the_sessions_own_scratchpad`, `test_should_refuse_a_write_when_the_scratchpad_belongs_to_another_session`, `test_should_allow_a_write_when_the_cwd_holds_an_underscore`, `test_should_allow_a_write_when_the_cwd_slug_passes_the_length_limit`, `test_should_refuse_a_write_when_the_scratchpad_root_names_another_uid`, `test_should_refuse_a_write_when_a_scratchpad_symlink_points_outside`; `shared/transports/hooks/test_scratchpad.py` — `test_should_read_claude_code_tmpdir_when_the_scratchpad_root_is_read`, `test_should_ignore_tmpdir_when_claude_code_tmpdir_is_unset`, `test_should_allow_the_sessions_scratchpad_when_tmpdir_names_another_folder`; `modules/guarding/usecases/test_check_tool_use_usecase.py` — `test_should_raise_no_alert_when_a_session_writes_its_scratchpad`, `test_should_refuse_cf210_when_a_path_only_looks_like_a_scratchpad` |
| 6 | `shared/domain/rules/test_render_settings.py` — `test_should_hide_the_commit_trailer_when_any_role_settings_file_renders`, `test_should_hide_the_commit_trailer_when_a_design_settings_file_is_read`; design check `check_settings.py` passes |
| 7 | `modules/control/usecases/test_start_factory_usecase.py` — `test_should_say_without_it_when_one_optional_part_is_missing`, `test_should_say_without_them_when_two_optional_parts_are_missing`, `test_should_say_without_them_when_only_the_holdouts_are_missing`; `shared/files/repositories/test_po_skill_plan_approval.py` — `test_should_put_no_gaps_heading_above_the_question_when_a_plan_pr_body_is_built` |

## UAT

`tests/uat/testcases/TC-9.18-01-gates-and-reviews-stay-stable.md`, run on `factory-lab` after the four
commands of AGENTS.md section 9 pass.

## Verification

Built on `feat/epic-9-reliability`. Four gates, in order:

- `ruff format --check`: `1182 files already formatted`.
- `ruff check`: `All checks passed!`.
- `pytest`: `7158 passed`.
- `node --test "installer/**/test_*.mjs"`: `37` pass.

Design: the approved detail corrections C1–C3
(`sprint-change-proposal-2026-12-07-9-18-stable-gates-docs.md`) are applied. `03-grade-and-merge.svg` was
re-rendered by `plantuml -tsvg -failfast2` (`activate 17 deactivate 17`); `check_states.py` reports the
same edge sets (`25/25`, `4/4`, `5/5`); `check_settings.py` reports `files 2, problems 0`.

Round-1 fixes (`triage-9-18-r1.md`): the scratchpad root reads `CLAUDE_CODE_TMPDIR` or `/tmp` and
resolves both sides; the slug turns every non-alphanumeric into `-` and cuts past 200; a symlink under
the scratchpad resolves out and is refused. Ticket Tree files match exact repo-relative paths, with the
quick unit's `stories.yaml`, `SPEC.md` and `RETROSPECTIVE.md`; a product file named like one is refused.
The duplication check ignores only the root `report/` and adds `venv`, `node_modules`, `vendor`,
`__pycache__`, `dist` and `build`; an all-ignored tree reads `0`. The start warning follows each part's
pronoun, and the Review Lead names the no-plan-entry case.

Mutants in an exported copy, each red, then the copy removed: the python preset without `--ignore`; a
`_ticket_tree_file` that matches project specs only; `build_outcome` without the `done` + `dev_live`
branch; a scratchpad prefix that accepts any session under the cwd slug; `dev.json` without
`attribution`; the `TMPDIR` scratchpad root; a base-name Ticket Tree match; a nested `**/report/**` glob;
a `/`-and-`.` slug.

AC 1 falsifier: the 6.77 % PR head is not in this repo, so the mechanism was measured on a tree whose
only duplicate sits in `_bmad/`: `45.83` without the flags, `0` with the preset's 13 globs.

Open:

- **AC 1 reaches new installs only.** `installer/install.mjs` keeps a product's own `quality.toml` (D28);
  an existing product gets the fix through a Proposal.
- **T5's probe on `factory-lab` was not re-run.** The root now follows the pinned binary
  (`CLAUDE_CODE_TMPDIR` or `/tmp`), and the slug rule is measured from the bundle; scenario 4 is the live
  observation.
- **The hook's current `cwd` still supplies the slug.** A session that changes directory keeps Claude
  Code's original folder; the request carries no `originalCwd`, so that case is recorded, not fixed.
- **Verifier: PASS at `664efb17`** on a pristine archive. Four gates pass (ruff format 1182; ruff check;
  pytest `7161 passed`; node `37 pass`); the `TMPDIR` root, base-name paths, `**/report/**`, slug and
  nested-scratchpad mutants are red. Design C1–C3; `check_settings.py` 2/0; `check_states.py` 25/25, 4/4,
  5/5.
- **UAT `TC-9.18-01`: PASS via the final journey** (`2026-12-08-01`). AC 6 is observed: the first
  product commit `d5b71e5` carries `Factory-Agent`/`Factory-Role` and no `Co-Authored-By`; the start
  warning reads "the Factory goes on without it" (singular); the Ticket Tree rule and the jscpd preset
  held. J4 (`CF402` after each setup merge) is a separate follow-up, not a rule failure.
- The `npx jscpd` output-path entry in `deferred-work.md:314-316` stays open; no deferred entry was
  added.
