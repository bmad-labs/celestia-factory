# Plan 9.18 — Gates and reviews stay stable

Story: `spec-9-18-gates-and-reviews-stay-stable.md` (status `ready-for-dev`).
Baseline `8f6a00d2`, branch `feat/epic-9-reliability`. Plan only; no product code written, no commit.
Requirements FR-9, FR-12, NFR-5. Decision RD-12 (`reliability-decisions.md:119-123`). Spine AD-16
(`ARCHITECTURE-SPINE.md:476`), AD-6 (`ARCHITECTURE-SPINE.md:236`). ACs `epics.md:2619-2649`. Evidence
`tests/uat/run/2026-12-06-03/findings.md` R15, R17, R19, R23, R4, R9, R2, R5.

## 1. Contract check

| Check | Answer |
| --- | --- |
| New record kind or field? | **No.** No record is written or changed. AC 4 changes *when* `run.build-result` is written, not its shape (`build_result.py:14-30`). |
| New error code? | **No.** AC 2 reuses `CF402`; AC 5 reuses `CF210`. `error-codes.md` untouched. |
| New RPC method or request field? | **No.** `guarded` events keep their input (`check_tool_use_request.py:49-57`). The scratchpad rule reads `session_id` and `cwd`, which the hook already carries. |
| New Factory config key? | **No.** |
| New settings key? | **`attribution` only**, and it is a Claude Code field, not a Factory key. The vendored schema types it as an object with `commit`, `pr`, `sessionUrl` and `additionalProperties: false` (`claude-code-settings.meta.json:1871-1890`), so the planned `{"commit": "", "pr": "", "sessionUrl": false}` validates. `attribution: false` would be refused; the plan never uses it. |
| Design rows the spec names | **Present but three are stale.** `shared-domain.md:58`, `03-grade-and-merge.puml:76` and `hooks.md:33` still state the old rule. See §7.1. |
| RD-12 agrees with AC 2? | **Yes, verbatim.** RD-12 `:121-123` names `factory-plan.yaml`, Story specs and retro files, and keeps a product-file commit stale. The build follows RD-12, not a wider set. |
| AD-6 agrees with AC 4? | **Yes, verbatim.** `ARCHITECTURE-SPINE.md:236`: "A spec at `done` while the Dev session is live … it writes nothing (R23)". |
| Irreversible step? | **None.** No migration, no data deletion. AC 6 changes seven launch templates; a running court keeps the settings file it launched with. |
| Installer reach | New installs only: `installer/install.mjs:84` copies a preset's `quality.toml` only when the product has none (D28). An existing product needs a Proposal. Recorded in the spec's Verification (spec:87-89). |

## 2. The seven fixes

| # | Finding | Defect today | Fix | Task |
| --- | --- | --- | --- | --- |
| 1 | R15 | `npx jscpd .` scans `.venv`, `.claude`, `.factory-runtime`, `_bmad`; a clean product reads 6.77 % | pass the seven ignore globs on the command line; the product needs no `.jscpd.json` | T1 |
| 2 | R17 | `staging_move_harmless` accepts only `done` lines and the wiki, so a Plan-PR commit or another Story's spec stales a graded PR (`CF402`, twice in the run) | a Story-path mode accepts `factory-plan.yaml`, either flow's Story spec, and retro files, whatever their lines | T2 |
| 3 | R19 | the reviewer subagent gets the packet, Story and Blueprint, not the Story's plan entry, so the same code is approved then rejected | the Review Lead gives the reviewer the plan entry and names an outside-`touches` path as a finding | T3 |
| 4 | R23 | a spec at `done` while the Dev is live writes `blocked` between the override's two commits | a `done` spec with a live Dev session writes nothing; the flip is read later | T4 |
| 5 | R4 | a write to the session's own Claude Code scratchpad is refused `CF210` | the guard allows the session's own scratchpad and keeps another session's refused | T5 |
| 6 | R9 | a `bmad-build-auto` subagent commit carries `Co-Authored-By` | every Role template sets `attribution` to hide the trailer, the PR text and the session link | T6 |
| 7 | R2, R5 | one missing optional Blueprint part reads "without them"; the runner puts an empty `**Gaps**` heading over the PO's own question | the pronoun follows the count; the runner's `**Gaps**` heading is dropped | T7 |

Order: **T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8**. AC order. Every task is independent; T8 closes.

**First failing test (T1).** `test_should_ignore_tool_folders_when_the_python_preset_runs_jscpd` in
`runtime/config/test_default_config.py`. Arrange: `_load(PRESETS / "python" / "quality.toml")`, take
`checks["duplication"]["command"]`. Act: split on `;`, take the `npx jscpd` half. Assert it holds
`--ignore` with exactly the seven globs. Today the command is
`npx jscpd . --reporters json` (`installer/presets/python/quality.toml:18`), so the test is red.

The command's real-tree falsifier, run once beside the suite (the suite must not need `npx`): on a copy of
the product head at the failing PR, the preset command reads **6.77**; the same copy with the ignore list
reads **0**. Measured syntax locally: `npx jscpd@4 --help` lists `-i, --ignore [string]`; a tree whose only
duplicate sits in `_bmad/` scans `sources=2` without the flag and `sources=1` with it; a tree with no
duplicate writes `report/jscpd-report.json` holding `0`. So `jq` never reads a missing file at zero.

## 3. Tasks

### T1 — AC 1: the duplication check ignores tool folders

**Files**
- `installer/presets/python/quality.toml:18`
- `installer/presets/go/quality.toml:18`
- `runtime/config/test_default_config.py` (+ tests; `MEASURED_TAILS` at `:220-240` stays)

**Change**
1. Replace the python and go duplication command with:

   ```
   npx jscpd . --ignore "**/.venv/**,**/.claude/**,**/.factory-runtime/**,**/_bmad/**,**/.ai-aftifacts/**,**/report/**,**/.git/**" --reporters json; jq -r '.statistics.total.percentage' report/jscpd-report.json
   ```

   The tail after `;` is untouched, so `MEASURED_TAILS[("python"|"go", "duplication")]` still matches
   (`test_default_config.py:224,226`). `**/report/**` also stops a rerun from scanning the report it wrote.
2. `node` keeps `npx jscpd src` (`installer/presets/node/quality.toml:18`): it never scans the tree root.
   The new node test pins that.
3. Read the command back into its globs, do not match the whole string: one test per preset splits the
   `--ignore` value on `,` and compares the set.

**Tests**
- `test_should_ignore_tool_folders_when_the_python_preset_runs_jscpd`
- `test_should_ignore_tool_folders_when_the_go_preset_runs_jscpd`
- `test_should_scan_src_only_when_the_node_preset_runs_jscpd`
- `test_should_end_every_measured_command_in_its_number_producer_when_a_preset_ships` stays green.

**Proof each check can fail**
- Drop `--ignore` from python → the python test finds no glob list.
- Drop `**/.ai-aftifacts/**` → the set comparison names the missing glob.
- Add `--ignore` to node → the node test sees a flag it forbids.
- Move `--ignore` after `;` → the tail test (`MEASURED_TAILS`) fails, and the flag reaches `jq`.

### T2 — AC 2: Ticket Tree commits keep a grade (RD-12)

**Files**
- `runtime/celestia/shared/domain/rules/staging_move.py:16,20-37` (+ `test_staging_move.py`)
- `runtime/celestia/shared/domain/rules/build_result.py:23` (extract one name)
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1125,2037-2053`
  (+ `test_execute_request_usecase.py`)

**Change**
1. `build_result.py:23`: extract `PLAN_FILE = "factory-plan.yaml"` and build `TICKET_TREE` from it. One
   name, no behaviour change; `staging_move` imports `PLAN_FILE` so the plan file name has one home.
2. `staging_move.py`: add `staging_move_offender(diff_text, wiki_path, ticket_tree=False) -> str | None` —
   the first path that is not harmless, or None. `staging_move_harmless` delegates to it, so the two
   callers share one decision.
   In `_harmless`, when `ticket_tree` is true, a path is harmless whatever its lines when it is:
   - `PLAN_FILE` (`factory-plan.yaml`);
   - a project-flow Story spec: under `.ai-aftifacts/implementation-artifacts/`, name `spec-*.md`
     (keep `_SPEC_FILE`, `:16`), or a quick-flow Story spec: `.ai-aftifacts/specs/<unit>/stories/<id>-*.md`
     (a path holding `/stories/` under `.ai-aftifacts/specs/`);
   - a retro file: name `RETROSPECTIVE.md` or matches `epic-*-retro-*.md`.

   `sprint-status.yaml` keeps `_only_done`; `epics.md` and `epic-*-context.md` stay not harmless. RD-12
   names the three kinds and no more.
3. `_moved_base` (`:2048-2053`) passes the new mode: `self._check_harmless(base, remedy, ticket_tree=True)`.
   Plan (`:793`), Retro (`:841`) and Epic (`:905`) keep today's call, so two Plan PRs that both edit
   `factory-plan.yaml` still refuse each other.
4. `_check_harmless` (`:2037-2046`) gains `ticket_tree: bool = False`. The non-Story branch keeps its
   message byte for byte. The Story branch names the offender:
   `f"`{STAGING_BRANCH}` moved since {remedy.since} {base[:7]} by {offender}, which is not a `done` line or a Ticket Tree file; {remedy.moved}"`.

**Tests**
- `shared/domain/rules/test_staging_move.py`
  - `test_should_keep_the_grade_when_staging_moved_only_by_the_plan_file`
  - `test_should_keep_the_grade_when_staging_moved_only_by_a_quick_flow_story_spec`
  - `test_should_keep_the_grade_when_staging_moved_only_by_a_retro_file`
  - `test_should_refuse_when_a_setup_sync_brought_a_product_file`
  - `test_should_keep_todays_answer_when_the_plan_path_reads_a_plan_file_move`
- `modules/delivery/usecases/test_execute_request_usecase.py`
  - `test_should_merge_a_story_pr_when_staging_moved_only_by_a_plan_pr`
  - `test_should_refuse_cf402_naming_the_path_when_staging_moved_by_a_product_file`
  - `test_should_refuse_a_plan_pr_when_staging_moved_by_another_plan_pr`

Use `_story_merge_world(tmp_path)` (`:4676-4712`) and push the move onto `origin/staging` after the grade
with `push_change(world.origin, "staging", path, text, tmp_path / "moved")`. The Plan-PR case is
`_world(tmp_path)` plus a `factory-plan.yaml` push, like `test_should_refuse_cf402_when_staging_moved_since_the_branch_point`
(`:736-748`) does for `epics.md`.

**Proof each check can fail**
- Return `ticket_tree=True` by default → the plan-path test and the Plan-PR refusal test both pass a move
  they must refuse.
- Make every path harmless in the new mode → the setup-sync test merges over `README.md`.
- Match only `spec-*.md` → the quick-flow spec test refuses and fails.
- Keep the old message on the Story branch → the naming test finds no path in `request.refused`.
- Drop `PLAN_FILE` from the harmless set → the plan-file test fails while the retro test still passes.

### T3 — AC 3: the reviewer gets the plan entry

**Files**
- `skills/factory-review-lead/SKILL.md:101-108`
- `runtime/celestia/shared/files/repositories/test_review_lead_skill_review.py` (`:33-53` parametrize)

**Change**
1. `:102-104` becomes: the packet, the Story's plan entry from `origin/staging`, the Blueprint sections
   `blueprint_refs` names, the Story and the diff are the whole input. Name the read:
   `git show origin/staging:.ai-aftifacts/implementation-artifacts/factory-plan.yaml`, and take the
   Story's entry: `touches`, `dependencies`, `blueprint_refs`.
2. `:106-108` becomes: give the reviewer the packet, the Story, its plan entry, its `blueprint_refs`
   sections and the diff, and nothing else. Add two sentences: a changed path outside `touches` is a
   finding, and a package in `dependencies` is planned (so an import of it is not an unplanned one).
3. R19's cause stays in the text: the first reviewer of PR #81 had no plan entry and approved a diff the
   second reviewer rejected.

**Tests**
- `shared/files/repositories/test_review_lead_skill_review.py`
  - `test_should_give_the_reviewer_the_plan_entry_when_a_story_pr_is_reviewed` — the section holds
    `git show origin/staging:.ai-aftifacts/implementation-artifacts/factory-plan.yaml`, `touches`,
    `dependencies` and `blueprint_refs`.
  - `test_should_name_a_path_outside_touches_as_a_finding_when_the_skill_briefs_the_reviewer` — the
    section says a changed path outside `touches` is a finding and a `dependencies` package is planned.

**Proof each check can fail**
- Delete the `git show` sentence → test 1 finds no read path.
- Delete "outside `touches` is a finding" → test 2 fails.
- Keep the old sentence "Give it the packet, the Story and its `blueprint_refs` sections, and the diff"
  unchanged in the parametrize list → that item still passes, and the section no longer says it: the list
  must carry the new wording, so T3 updates it in the same edit (see §7.3).

### T4 — AC 4: no result between the override's two commits

**Files**
- `runtime/celestia/shared/domain/rules/build_result.py:20-21,113-147` (+ `test_build_result.py`)
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:140-163,185-200,206-249`
  (+ `test_read_build_result_usecase.py`)

**Change**
1. `build_result.py`: add `DONE = "done"`. `build_outcome(..., story_id, dev_live: bool)` — the live fact
   is a required argument, so a new caller cannot forget it. After the `PRE_BUILD_STATUSES` branch (`:144-145`):

   ```python
   if spec_status == DONE and dev_live:
       return None
   ```

   A `done` spec with no live session keeps `BLOCKED, "status stayed done: no flip to in-review"`.
2. `read_build_result_usecase._read(..., live: bool)` passes `live` to `build_outcome`.
   - `execute` (`:160`) passes `live=True`: the `Stop` hook runs inside that session, so the session is
     live by construction. No lock probe is added to the 2 s hook budget.
   - `_pass` (`:191,198`) passes the `live` it already computes with `live_dev_session` — the rule the
     dispatch path uses. No second liveness check.
3. No record, ring or stop changes: `outcome is None` already writes nothing and stops nothing (`:250-253`).

**Tests**
- `shared/domain/rules/test_build_result.py`
  - `test_should_write_no_result_when_the_spec_reads_done_and_the_dev_is_live`
  - `test_should_write_blocked_when_the_spec_reads_done_and_no_dev_is_live`
- `modules/delivery/usecases/test_read_build_result_usecase.py`
  - `test_should_write_one_in_review_result_when_done_is_followed_by_the_flip_commit` — Arrange: a
    `building` run, `sessions=[dev]`, `locks=FakeLocks(held=(SESSION,))`, spec `done` at `HEAD`. Act:
    `execute(SESSION)`, then repoint the fake git to the flip commit at `LATER` with `status: in-review`,
    then `execute_loop()`. Assert: one `run.build-result`, `status` `in-review`, `head` `LATER`, and no
    record whose `reason` holds `no flip to in-review`.

**Proof each check can fail**
- Delete the `done` + `dev_live` branch → the rule test answers `blocked` and the use-case test records it
  between the commits (R23 itself).
- Make `done` always answer None → the no-live test writes nothing.
- Pass `live=True` in `_pass` → the no-live loop test never writes the blocked result it must.
- Pass `live=False` in `execute` → the use-case test writes `blocked` at the first commit.

### T5 — AC 5: the session scratchpad

**Files**
- `runtime/celestia/shared/domain/rules/protected_path.py:111` (+ `test_protected_path.py`)
- `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:41-53,75-80`
  (+ `test_check_tool_use_usecase.py:35-42`)
- `runtime/celestia/modules/guarding/guarding_module.py:35-58`
- `runtime/celestia/shared/transports/hooks/scratchpad.py` (new) and
  `runtime/celestia/apps/hook_app.py:110-121`

**Change**
1. Probe first, on `factory-lab`: one Factory session, one `Write` into its scratchpad, read `file_path`
   from `$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl`. Confirms the folder shape and the
   tmp root. Record the path in the spec's Verification.
2. New pure rule beside `inside_worktree`:

   ```python
   def is_own_scratchpad(path: Path, cwd: Path, session_id: str, root: Path) -> bool
   ```

   `root` is `<tmp>/claude-<uid>`. The rule normalises the strings with `posixpath.normpath`, builds
   `<root>/<slug of cwd>/<session_id>/scratchpad` where `slug` replaces `/` and `.` with `-`, and answers
   True only when that prefix is followed by at least one more part. No filesystem call.
3. Transport `scratchpad.py`: `root() -> Path` answers
   `Path(tempfile.gettempdir()).resolve() / f"claude-{os.getuid()}"`. The hook is Claude Code's own child,
   so both read the same `TMPDIR` (unset in the launchd/tmux environment gives `/private/tmp`, the
   observed root). No hardcoded `/private/tmp`.
4. `CheckToolUseUseCase.__init__` takes `scratchpad_root: Path`; `_check_write` (`:77-80`) does
   `if is_own_scratchpad(Path(path), request.worktree, request.session_id, self._scratchpad_root): continue`
   before the `inside_worktree` refusal. No alert is written for the allowed path; another session's
   scratchpad reaches the refusal and reports `protected-path` with `CF210`, as today.
5. `guarding_module.controller` takes and forwards `scratchpad_root`; `hook_app._controller` passes
   `scratchpad.root()`. `CheckToolUseRequest` is unchanged: `worktree` already holds the hook's `cwd`
   (`check_tool_use_request.py:49-57`).

**Tests**
- `shared/domain/rules/test_protected_path.py`
  - `test_should_allow_a_write_when_the_path_is_the_sessions_own_scratchpad`
  - `test_should_refuse_a_write_when_the_scratchpad_belongs_to_another_session`
- `modules/guarding/usecases/test_check_tool_use_usecase.py`
  - `test_should_raise_no_alert_when_a_session_writes_its_scratchpad` — `_use_case(scratchpad_root=...)`,
    a path under `<root>/<slug>/<SESSION>/scratchpad/report.md`; assert `stdout is None` and
    `runner.calls == []`.
  - `test_should_refuse_cf210_when_a_path_only_looks_like_a_scratchpad` — a path with `scratchpadoops/`,
    or one under another `session_id`, or one above `scratchpad/`; assert the `CF210` answer and one
    `protected-path` alert.

**Proof each check can fail**
- Delete the `continue` → both use-case tests see `CF210`.
- Drop the `session_id` segment → the other-session test is allowed and fails.
- Drop the `scratchpad` segment → the lookalike test is allowed and fails.
- Compare with `str.startswith(prefix)` and no path boundary → `…/scratchpadoops` passes and the lookalike
  test fails.
- Skip `resolve()` on the temp root → the observed `/private/tmp` path never matches.

### T6 — AC 6: no commit trailer

**Files**
- `runtime/settings/{architect,delivery-manager,dev,operations-director,po,review-lead,validator}.json`
- `.ai-aftifacts/.../designs/05-claude-code-integration/settings/dev.settings.json`,
  `project.settings.json`
- `runtime/celestia/shared/domain/rules/test_render_settings.py`

**Change**
1. Add to every Role template, after `cleanupPeriodDays` and before `statusLine`:

   ```json
   "attribution": { "commit": "", "pr": "", "sessionUrl": false },
   ```

   `project.settings.json` is not a Role file (`check_settings.py:25` skips it), but the Dev worktree's
   session reads the Role file only, so the project file carries the same block for a hand run.
2. No code change: `render_settings` copies keys it does not fill, and `broken_pins` needs no new pin
   (`render_settings.py:81-98`). One test reads every template instead.
3. Run `uv run --no-project --with jsonschema==4.26.0 python tools/check_settings.py` from `designs/`.
   It passes today (`files 2, problems 0`) and must still pass.

**Tests**
- `shared/domain/rules/test_render_settings.py` —
  `test_should_hide_the_commit_trailer_when_any_role_settings_file_renders`: for each `TEMPLATES/*.json`,
  render it and assert `settings["attribution"] == {"commit": "", "pr": "", "sessionUrl": False}`.
- Design check: `check_settings.py` passes (both files still validate).

**Proof each check can fail**
- Remove the block from `dev.json` → the parametrized case names `dev`.
- Set `attribution: false` → `check_settings.py` refuses it (`meta.json:1872` is `type: object`); this is
  the falsifier for the schema claim.
- Set `sessionUrl: true` → the test fails and the session link returns.

### T7 — AC 7: two texts

**Files**
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:221-224`
  (+ `test_start_factory_usecase.py:499-516`)
- `runtime/celestia/shared/domain/rules/read_back.py:12,24-41` (+ `test_read_back.py`)
- `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:213-219`
  (+ `test_open_pr_usecase.py:395-404`)
- `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:449-464`

**Change**
1. Start warning: `"the Factory goes on without " + ("it." if len(check.optional_missing) == 1 else "them.")`.
   One optional part reads "has no spec; the Factory goes on without it."
2. `read_back`: delete `GAPS` and its part; `parts = [UNDERSTOOD, summary.strip(), body.strip()]`, then the
   spec part, then always review. Rename the second parameter `gaps` → `body`; update the docstring: the
   PO's body already holds `**The question**` and the gaps (RD-6 puts the question at the top). The PO
   skill text (`skills/factory-po/SKILL.md:407-414`) already describes that body; no skill edit.
3. `open_pr_usecase._text` (`:217`) passes `request.body` positionally; no change.

**Tests**
- `modules/control/usecases/test_start_factory_usecase.py`
  - `test_should_say_without_it_when_one_optional_part_is_missing` (one optional part)
  - `test_should_say_without_them_when_two_optional_parts_are_missing` (today's test, renamed)
- `shared/files/repositories/test_po_skill_plan_approval.py`
  - `test_should_put_no_gaps_heading_above_the_question_when_a_plan_pr_body_is_built`
- Updated, not named by the spec: `test_read_back.py`'s three `GAPS` assertions and
  `test_open_pr_usecase.py:401-403` (§7.3).

**Proof each check can fail**
- Hardcode `them` → the one-part test fails.
- Keep `GAPS` in `read_back` → the no-gaps test finds the heading.
- Move the spec part before `body` → the order assertion fails.
- Put the `**Gaps**` heading back inside `read_back` → `test_open_pr_usecase` sees it again.

### T8 — Close: gates, design gap, UAT

- Record the three stale design rows (§7.1) in the spec's `## Verification`; propose `bmad-correct-course`.
  Do not edit the design package.
- Four gates, in order:
  1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
  2. `uv run --no-project --with ruff==0.17.3 ruff check`
  3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
  4. `node --test "installer/**/test_*.mjs"`
- Design check, from `designs/`: `uv run --no-project --with jsonschema==4.26.0 python tools/check_settings.py`.
- UAT `TC-9.18-01-gates-and-reviews-stay-stable.md` on `factory-lab`. The case exists (six scenarios,
  NOT RUN). `tart-box start` → sync → reset the product to the journey start with a fresh python preset
  and no `.jscpd.json` → run the six scenarios → copy `$RUN_DIR` to the host before any sync → `tart-box
  stop` → check `tart-box status` says `factory-lab is off`. Write PASS/FAIL/BLOCKED and the run folder in
  the spec's `## Verification`. The guest token cannot read check runs: read CI from a `grade.pr` record or
  `gh api` with the App token (case `:22-23`).

## 4. AC → test map (spec names, verbatim)

| AC | File | Test |
| --- | --- | --- |
| 1 | `runtime/config/test_default_config.py` | `test_should_ignore_tool_folders_when_the_python_preset_runs_jscpd`; `test_should_ignore_tool_folders_when_the_go_preset_runs_jscpd`; `test_should_scan_src_only_when_the_node_preset_runs_jscpd` |
| 2 | `shared/domain/rules/test_staging_move.py` | `test_should_keep_the_grade_when_staging_moved_only_by_the_plan_file`; `test_should_keep_the_grade_when_staging_moved_only_by_a_quick_flow_story_spec`; `test_should_keep_the_grade_when_staging_moved_only_by_a_retro_file`; `test_should_refuse_when_a_setup_sync_brought_a_product_file`; `test_should_keep_todays_answer_when_the_plan_path_reads_a_plan_file_move` |
| 2 | `modules/delivery/usecases/test_execute_request_usecase.py` | `test_should_merge_a_story_pr_when_staging_moved_only_by_a_plan_pr`; `test_should_refuse_cf402_naming_the_path_when_staging_moved_by_a_product_file`; `test_should_refuse_a_plan_pr_when_staging_moved_by_another_plan_pr` |
| 3 | `shared/files/repositories/test_review_lead_skill_review.py` | `test_should_give_the_reviewer_the_plan_entry_when_a_story_pr_is_reviewed`; `test_should_name_a_path_outside_touches_as_a_finding_when_the_skill_briefs_the_reviewer` |
| 4 | `shared/domain/rules/test_build_result.py` | `test_should_write_no_result_when_the_spec_reads_done_and_the_dev_is_live`; `test_should_write_blocked_when_the_spec_reads_done_and_no_dev_is_live` |
| 4 | `modules/delivery/usecases/test_read_build_result_usecase.py` | `test_should_write_one_in_review_result_when_done_is_followed_by_the_flip_commit` |
| 5 | `shared/domain/rules/test_protected_path.py` | `test_should_allow_a_write_when_the_path_is_the_sessions_own_scratchpad`; `test_should_refuse_a_write_when_the_scratchpad_belongs_to_another_session` |
| 5 | `modules/guarding/usecases/test_check_tool_use_usecase.py` | `test_should_raise_no_alert_when_a_session_writes_its_scratchpad`; `test_should_refuse_cf210_when_a_path_only_looks_like_a_scratchpad` |
| 6 | `shared/domain/rules/test_render_settings.py` | `test_should_hide_the_commit_trailer_when_any_role_settings_file_renders`; design check `check_settings.py` passes |
| 7 | `modules/control/usecases/test_start_factory_usecase.py` | `test_should_say_without_it_when_one_optional_part_is_missing`; `test_should_say_without_them_when_two_optional_parts_are_missing` |
| 7 | `shared/files/repositories/test_po_skill_plan_approval.py` | `test_should_put_no_gaps_heading_above_the_question_when_a_plan_pr_body_is_built` |

Every body uses `# Arrange`, `# Act`, `# Assert`, `target`, `mock_<name>`, and a fake of each
`shared/domain/apis/` interface. `test_should_end_every_measured_command_in_its_number_producer_when_a_preset_ships`
stays green.

## 5. What is deliberately not changed

- `sprint-status.yaml` keeps its `done`-only rule on the Story path; `epics.md` and
  `epic-*-context.md` stay refusing. RD-12 `:121-123` names three kinds and no more.
- Plan, Epic and Retro merge paths keep today's harmless rule (`:793,:841,:905`).
- `may_write` (`protected_path.py:114-136`) and the AD-23 rows are untouched: the scratchpad sits outside
  the worktree, so the new test runs before the worktree check and adds no role row.
- `CheckToolUseRequest` and `P_ALERT` are untouched; the allowed write reports nothing.
- `render_settings.py` and `broken_pins` gain no pin; the template test is the check.
- `read_back`'s `**What I understood**`, `**The spec**` and `**Always review**` parts keep their text and
  order.
- No record kind, no schema field, no error code, no migration.

## 6. Deferred work

Grepped `deferred-work.md` for jscpd, stale base, Ticket Tree, scratchpad, trailer, start text and Plan PR
body. **This Story closes no entry.**

- `:314-316` — "`npx jscpd` writes `report/` into the checkout". **Open.** T1 adds `**/report/**` to the
  ignore list, which stops the second run scanning it, but the untracked folder still appears. Its blocker
  is an output path no design row names.
- `:167-169` — `hooks.md:33` says `protected_path` denies "a Protected write" only. **Open.** 9.18 asks a
  different clause on the same line ("or its own scratchpad"); the Ticket Tree wording is still unclosed.
- `:431-433` — `03-grade-and-merge.puml:70-78` step order leaves `merging → claimed` unreachable.
  **Open.** 9.18 only widens the question at `:76`.
- `:338-340` — the reviewer subagent has no design page. **Open.** AC 3 changes the skill, not the design.
- No entry names R15, R17, R19, R23, R4, R9, R2 or R5. 9.18 adds no deferred entry.

## 7. Risks and open questions

### 7.1 Design rows still state the old rule (contract mismatch, boundary forbids the edit)

1. `01-project-structure/shared-domain.md:58` — the `staging_move_harmless` row reads "diff of `staging`
   since the graded base → bool (only `done` status lines, or only `factory_wiki_path`)". RD-12 `:121-123`
   widens it for the Story path. **Stale.**
2. `07-sequences/03-grade-and-merge.puml:76` — "staging moved since the grade only by done lines or the
   wiki path?". **Stale**, same reason.
3. `05-claude-code-integration/hooks.md:33` — the `PreToolUse` row says "a write outside the session's
   worktree (`CF210`)". It must add "or its own scratchpad". **Stale.**

The spec asks the build to edit all three (spec:121-123,184-185). AGENTS.md Policy forbids editing
`designs/` during build. Ship the code; record this in the spec's `## Verification`; raise
`bmad-correct-course` for the three rows. Option B: the User approves the three edits now.

### 7.2 The scratchpad root is measured, not assumed

`Path(tempfile.gettempdir()).resolve()` is `/private/tmp` when `TMPDIR` is unset, and the run observed
`/private/tmp/claude-501/`. The hook is a child of the session, so both read one environment. T5 step 1
proves it on `factory-lab` before the code lands; if the probe disagrees, the root comes from the
transcript, not from the guess. Slug rule (`.` and `/` → `-`) is proven by the same probe. A cwd longer
than 200 characters may be truncated by Claude Code; the observed slug is 84 characters, so the plan
ignores that case until a run hits it.

### 7.3 Tests the spec's map does not name, which must change in the same task

- `test_review_lead_skill_review.py:33-53` parametrizes the literal
  "Give it the packet, the Story and its `blueprint_refs` sections, and the diff, and nothing else". T3
  rewrites that item to the new sentence, or the old item fails against the new text.
- `test_read_back.py` uses `GAPS` in four tests (`:22-33`, `:56`, `:75`, `:89`). T7 drops the constant and
  asserts the order `**What I understood** < body < **The spec** < **Always review**`.
- `test_open_pr_usecase.py:401-403` asserts `**Gaps**` in the built body. T7 asserts the PO body instead.
- `test_start_factory_usecase.py:499-516` is renamed to
  `test_should_say_without_them_when_two_optional_parts_are_missing`; the one-part test is added.

### 7.4 Smaller risks

- **`build_outcome` gains a seventh parameter** (Long Parameter List). Accepted: one workflow, one caller,
  and a required argument keeps a forgotten fact from silently restoring R23. A facts object would be the
  later refactor, not this Story.
- **The hook path asserts `live=True`.** A `Stop` hook runs inside its session. The loop path holds the
  real `live_dev_session` answer, so a run that truly ended at `done` still writes `blocked` on the next
  loop. T4's no-live test is the guard.
- **A later Plan PR that adds Stories changes `epics.md` and new `sprint-status.yaml` lines, and still
  stales a graded PR.** RD-12 chose the three kinds; the plan does not widen past the decision. Record as
  a possible RD-12 follow-up, not a defect of this Story.
- **Existing products keep their `quality.toml`** (D28, spec:87-89). AC 1 reaches new installs only; the
  fix for an existing product is a Proposal. The UAT precondition removes the file before the install.
- **UAT cost.** Six scenarios need a live court, real Claude Code turns and the User's answers on GitHub.
  Scenario 5 is the only proof that a subagent commit loses the trailer; reading the JSON is not proof.
- **Citation drift.** The spec cites `epics.md:2624-2654` and `:2632-2654`; the Story sits at
  `:2619-2649` and its AC lines at `:2626-2649`. The build reads by heading, not by the offset.

### 7.5 Open questions

None. Both uncertainties (the scratchpad root, subagent attribution) are settled by measurement during
the build, and neither changes what the User gets.

## 8. Verification

- Four gates pass (§T8), plus `check_settings.py`.
- `TC-9.18-01` completes on `factory-lab`; PASS/FAIL/BLOCKED and the run folder go into the spec's
  `## Verification`, with the AC 1 install gap and the three stale design rows.
- No intent, PRD, spine or design file changed. No commit without the User's approval.
