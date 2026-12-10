# Build plan: Story 9.26 — A Setup PR carries product files only

**Approved by the build leader, 2026-12-08.** Plan checks pass against `epics.md:2811-2831`, AD-7
(`ARCHITECTURE-SPINE.md:261`), AD-23 (`:576`), `git.md:42`, `modules.md:195` and D6/D31.

Leader decisions on the open questions:

- **Q1 → (b), narrowed.** `error-codes.md:57` (the `CF609` row) **is edited in this Story**: the User's
  handover authorizes it ("9.26 … includes the CF609 text + error-codes.md parity"), and the parity test
  forces it. `modules.md:342` and `shared-domain.md:134` are **not** edited: the Policy forbids design edits
  during the build without a correct-course approval, and no test requires them. They go into the epic-close
  correct-course proposal as two one-line corrections. Do not edit them; report them in the Story report.
- **Q2 → (a).** Use the spec's text verbatim, in `error_codes.py` and `error-codes.md:57`:
  "`main` does not merge into `staging`: a product file conflicts; the message names the files; merge by
  hand, push `staging`, and start again".
- **Drift:** fix the spec's `ARCHITECTURE-SPINE.md:574-575` citation to `:576`, and the two off-by-one line
  ranges the drift table names, when you update the spec's `## Verification`.

Source: `spec-9-26-a-setup-pr-carries-product-files-only.md` (status `ready-for-dev`, the contract).
ACs: `epics.md:2811-2831`. Branch: `story/9-26-a-setup-pr-carries-product-files-only`, cut from
`feat/epic-9-reliability` @ `c3955cc1`.

Baseline: all product files below were read at `c3955cc1`. The working tree holds another agent's edits in
`.ai-aftifacts/implementation-artifacts/current-situation-epic-9-reliability.md` and
`tests/uat/run/2026-11-10-01/{product,product19}`; no product file is dirty. The six affected test files
pass at `c3955cc1`: `325 passed in 49.78s`.

## Drift check

Every `file:line` the spec cites, against the code at `c3955cc1`.

| Spec cites | Current | Symbol, or the quoted line | Verdict |
| --- | --- | --- | --- |
| `epics.md:2811-2831` | 2811-2831 | Story 9.26 block, ACs 2819-2831 | OK |
| `ARCHITECTURE-SPINE.md:261` | 261 | AD-7 sync rule: push refusal, Ticket Tree keep, Escalation | OK |
| `ARCHITECTURE-SPINE.md:574-575` | 573, 576 | 574 is the **Wiki publish** row; the setup status rule is 576 | **DRIFT** (2 lines) |
| `designs/04-egress-api/git.md:42` | 42 | "Keeps `staging`'s side … The merge commit names the paths it kept" | OK |
| `designs/01-project-structure/modules.md:195` | 195 | `SyncStagingCommand` row, Ticket Tree conflict rule | OK |
| `designs/README.md` D31 | 248 | D31 names the Ticket Tree sync rule | OK (no line cited) |
| `tests/uat/run/2026-12-08-02/findings.md` | exists | N1 | OK |
| `evidence/pr-159-files.txt` | exists | `[".ai-aftifacts/specs/spec-todo-cli/stories/setup-gitignore-python-and-task-file.md +57 -0",".gitignore +17 -0"]` | OK |
| `sync_staging_handler.py:249-254` | 249-255 | `options=(…)` at 249, `default_safe=True` at 255 | OK (end off by one) |
| `skills/factory-dev/SKILL.md:65-67` | 65-68 | the quoted paragraph; "Commit that text on its own first" at 66 | OK (off by one) |
| `dispatch_story_usecase.py:400-422` | 400-422 | `_copy_setup_spec` 400, `_copy_staging_file` 413-422 | OK |
| `protected_path.py:225-230` | 224-231 | quote "the grade still refuses a committed spec" at 226-227 | OK (inside) |
| `skills/factory-dev/SKILL.md:63-69` | 63-69 | heading 63, paragraph 65-69 | OK |
| `push_own_branch_usecase.py:51-80` | 51-80 | `execute`: push at 55, record at 62 | OK |
| `shared/domain/apis/git_api.py:137` | 137 | `changed_paths(path, base, head)` | OK |
| `protected_path.py:58-66` | 58-66 | `TICKET_TREE` | OK |
| `protected_path.py:180` | 180 | `story_pr_offenders(paths, story_id, branch, priorities, wiki)` | OK |
| `utils/error_codes.py:45-49` | 45-49 | `PROTECTED_PATH` = `CF202` | OK |
| `sync_staging_handler.py:203-228` | 203-228 | `_merge_and_push` | OK |
| `shared/api/impl/git_cli_api.py:140-150` | 140-150 | `merge`: abort, return conflicts | OK |
| `utils/error_codes.py:224-230` | 223-230 | `STAGING_CONFLICT` starts at 223, text at 227-228 | OK (inside) |
| `designs/01-project-structure/error-codes.md:57` | 57 | `CF609` row | OK |
| `sync_staging_handler.py:219-220` | 219-220 | the refusal message | OK |

### Claims the code contradicts, or cannot support

1. **"Reuse `story_pr_offenders` if its shape fits" — it does not fit.**
   `protected_path.py:180` is `story_pr_offenders(paths, story_id, branch, priorities, wiki)`. It refuses
   every path outside the Dev row, not only the Ticket Tree: Protected globs, `user_priorities_path` and
   `factory_wiki_path`. `PushOwnBranchUseCase` holds none of `story_id`, `priorities`, `wiki`. Plan: add
   `setup_pr_offenders(paths) -> tuple[str, ...]` over the existing `TICKET_TREE`; no second glob list.

2. **"A branch with no `origin/main` ref answers the existing `CONFIG_MISSING` path."**
   `PushOwnBranchUseCase.execute` has no `CONFIG_MISSING` today. The path exists elsewhere:
   `dispatch_story_usecase._main_start:390-398` and `sync_staging_handler._head:180-187`. Plan: add the
   raise in the push use case; it is a new branch in that class, not a reuse.

3. **"the handler tests already use fakes; this one belongs with `git_cli_api` tests."**
   The handler tests also run real temporary git repos: `_setup_origin` (line 1338), `RecordingGit` (1326),
   `make_origin`/`push_change` (`shared/api/impl/git_test_repos.py`). AC4 can be proven end-to-end in the
   handler file. Plan: keep the named `git_cli` test as the unit of the new method, and add the real-repo
   handler test as the AC4 end-to-end proof.

4. **"No check reads a setup PR's paths" — true.** `open_pr_usecase.py:86-87` calls `_refuse_thin_proposal`
   only for `kind == PROPOSAL`; `changed_paths` at 202 is that Proposal path.

5. **The skill test pins the old wording.** `test_dev_skill_story_handoff.py:24` asserts the exact substring
   `"Commit that text on its own first"` in `## Before you code`, and line 43-49 pins the section's last
   sentence. The new text must keep both, or update that test. Plan: keep both.

6. **The design package is stale in three rows the spec does not name.** See Open Question 1:
   `modules.md:342` (`PushOwnBranchUseCase` names only `CF206`), `shared-domain.md:134` (the `GitApi` method
   list has no `merge_keeping_ours`), `error-codes.md:57` (the `CF609` text).

## Tasks

Each task is TDD: write the named test, run it red, then the code. Test names are `test_should_<outcome>_when_<condition>`,
bodies split `# Arrange` / `# Act` / `# Assert`, the subject named `target`, fakes `mock_<name>`.

### 1. AC 1 — the Dev skill keeps setup notes uncommitted

- `skills/factory-dev/SKILL.md`, `## Before you code` (65-69). Rewrite the paragraph:
  - Keep sentence 1 and the exact substring `Commit that text on its own first`, scoped to a feature or fix
    Story.
  - Add: for a `kind: setup` Story, keep `## Implementation Notes` and the `in-review` flip uncommitted in
    the worktree; commit nothing under `.ai-aftifacts/`; copy the notes into the Story Handover Note with
    `celestia handover write --scope story`; the setup PR carries product files only (AD-23).
  - Keep the final sentence ending `… for the build.` (pinned by `test_dev_skill_story_handoff.py:43-49`).
- `runtime/celestia/shared/files/repositories/test_dev_skill_story_handoff.py`: add
  `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read`. Read `section("## Before you code", DEV_SKILL)`
  and assert the words: `kind: setup`, `## Implementation Notes`, `uncommitted`, `commit nothing under
  \`.ai-aftifacts/\``, `Story Handover Note`, `celestia handover write --scope story`, `carries product files only`.
- Contract: AD-23 (`ARCHITECTURE-SPINE.md:576`), D6. No code change: the handover note is free text
  (`modules/memory/usecases/write_handover_usecase.py`).

### 2. AC 2 — the pure Ticket Tree rule

- `runtime/celestia/shared/domain/rules/protected_path.py`: add after `story_pr_offenders` (line 199):

  ```python
  def setup_pr_offenders(paths: tuple[str, ...] | list[str]) -> tuple[str, ...]:
      """Every path that is a Ticket Tree file, in the order given (AD-23)."""
  ```

  Use `_relative_text` and `_matches(relative, TICKET_TREE)`. A path that escapes the repository is an
  offender (fail closed), as `story_pr_offenders` does. No new glob list.
- `runtime/celestia/shared/domain/rules/test_protected_path.py`: add
  `test_should_name_each_ticket_tree_path_when_setup_offenders_are_read` with the PR #159 path
  `.ai-aftifacts/specs/spec-todo-cli/stories/setup-gitignore-python-and-task-file.md`,
  `.ai-aftifacts/implementation-artifacts/spec-4-2-x.md`, `epics.md`, `sprint-status.yaml`; and
  `test_should_keep_a_product_file_out_when_setup_offenders_are_read` with `config/stack.toml`,
  `.github/workflows/ci.yml`, `.gitignore`.
- Contract: AD-23 (Setup row), `git.md:42`, D6. Pure: standard library only (D18).

### 3. AC 2 — the push refuses a Ticket Tree commit on `setup/`

- `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py`:
  - Import `SETUP_BRANCH_PREFIX`, `REMOTE_MAIN_BRANCH` (`shared/domain/constants/branches.py`) and
    `setup_pr_offenders`.
  - In `execute`, after `own_worktree_for_branch` (52-54) and **before** `with_token(…)` (55), call
    `self._refuse_ticket_tree_commit(worktree)` when `request.branch.startswith(SETUP_BRANCH_PREFIX)`.
  - New helper: if `self._git.ref_sha(worktree, REMOTE_MAIN_BRANCH) is None`, raise
    `FactoryError(ErrorCode.CONFIG_MISSING, "origin has no \`main\` branch; fetch it and push again")`.
    Then `offenders = setup_pr_offenders(self._git.changed_paths(worktree, REMOTE_MAIN_BRANCH, "HEAD"))`.
    A non-empty tuple raises `FactoryError(ErrorCode.PROTECTED_PATH, …)` (`CF202`) with:
    "`<paths>` is a Ticket Tree file; a setup branch carries product files only. Drop that commit
    (`git reset --soft origin/main` then re-commit the product files), keep the spec uncommitted, and push
    again." Nothing is pushed and no `branch.pushed` is written.
  - The check needs no fetch: `changed_paths` is a three-dot diff, so the merge base is the branch point
    however far `origin/main` moved since.
- `runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py`:
  - Add the four AC2 tests: `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file`,
    `test_should_push_when_a_setup_branch_touches_product_files_only`,
    `test_should_not_check_paths_when_the_branch_is_a_story_branch` (a story branch with
    `git.changed = (spec,)` still pushes — proves the branch gate), and
    `test_should_write_no_branch_pushed_record_when_the_push_is_refused`.
  - Add `test_should_refuse_cf604_when_the_setup_branch_has_no_origin_main`.
  - Add a local `RecordingPathsGit(FakePushGit)` that records `changed_paths` arguments, and assert
    `(worktree, "origin/main", "HEAD")` in the refusal test. Do not change the shared `FakeGit`.
  - Update the existing `test_should_push_the_recorded_setup_branch_when_a_setup_storys_worktree_owns_it`
    (218): its `refs` must add `"refs/remotes/origin/main": "m1"`, or the new CONFIG_MISSING branch refuses it.
  - Reuse `_setup_snapshots` (202).
- Contract: AC 2; AD-7 line 261 ("`celestia push` on a `setup/` branch refuses a commit that touches a Ticket
  Tree path (N1)"); D6; AD-23. `CF202` only; no new code.

### 4. AC 3 + AC 4 — the keep-ours merge primitive

- `runtime/celestia/shared/domain/apis/git_api.py`: add after `merge` (90-95):
  `def merge_keeping_ours(self, worktree: Path, ref: str, paths: tuple[str, ...], author: AppIdentity) -> list[str]: …`
  Docstring: `git merge --no-commit <ref>`, keep HEAD's version of each named path, commit, and return any
  conflict left (after an abort); an empty list means the merge is done and names the kept paths in its
  message.
- `runtime/celestia/shared/api/impl/git_cli_api.py`, after `merge` (150):
  - `completed = self._call(worktree, ["merge", "--no-commit", ref], config=_author(author))`.
  - Non-zero with no `diff --diff-filter=U` paths: `merge --abort`, raise `CF999` as `merge` does.
  - For each path: `checkout --ours -- <path>`. A delete/modify conflict exits 0 and stays `UD`, so a second
    pass runs `rm --quiet --force -- <path>` for each named path still unmerged (measured: `checkout --ours`
    leaves `UD`; `rm -f` resolves it to `D`).
  - Any unmerged path left: `merge --abort`, return the paths.
  - Else commit: `commit --quiet -m "Merge main into staging; keep staging's Ticket Tree for <paths>"`
    with `_author(author)`. Return `[]`.
- `runtime/celestia/shared/api/impl/test_git_cli_api.py`:
  - `test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds` (AC 4, first from
    the run): real repo via `make_origin`/`push_change`; `main` adds the 57-line spec with
    `## Implementation Notes` and `.gitignore`, `staging` holds the 43-line Plan text; assert staging's spec
    survives, `.gitignore` arrives, and the merge commit subject names the spec.
  - `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs`.
  - `test_should_keep_staging_side_when_the_ticket_tree_path_is_deleted_on_staging` (delete/modify).
  - `test_should_raise_cf999_and_abort_when_merge_keeping_ours_cannot_start`.
- Contract: AC 3/4; `git.md:42`; AD-7; D6. `git` calls stay behind `GitApi` (D18).

### 5. AC 3 — the sync keeps `staging`'s side

- `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py`, `_merge_and_push` (203-228):
  - `conflicts = self._git.merge(...)` as today.
  - Split with `setup_pr_offenders(conflicts)`: `ticket = …`; `product = [path for path in conflicts if path not in ticket]`.
  - `product` non-empty: `_ask_to_merge(head, staging_sha, conflicts)` then raise `CF609` (today's behaviour).
  - `product` empty: `left = self._git.merge_keeping_ours(merge, REMOTE_MAIN_BRANCH, ticket, self._app_token.identity())`.
    `left` non-empty: `_ask_to_merge(…, left)` and raise `CF609`.
  - Then `_write_setup_done` and the push run unchanged, so the Setup Story gets `done` and `merged` in one
    sync (AD-6, AD-7).
  - Change the refusal message (219-220) to
    `f"main does not merge into staging: a product file conflicts ({', '.join(conflicts)}); merge main into staging by hand, push staging, and start again"`.
- `runtime/celestia/modules/publishing/usecases/fakes.py` (`FakeGit`, 32-159): add
  `merge_keeping_ours(self, worktree, ref, paths, author)` that calls `_call("merge_keeping_ours", worktree, ref, paths, author)`
  and returns `list(self.kept_conflicts)`; add `self.kept_conflicts = []` in `__init__`.
- `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py`:
  - `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict` (AC 3 first, real repo, see task 6).
  - `test_should_open_one_escalation_when_a_product_file_conflicts` (FakeGit `conflicts = ["README.md"]`;
    one Escalation, `CF609`, no `merge_keeping_ours` call).
  - `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` (FakeGit
    `conflicts = [SETUP_SPEC, "README.md"]`; one Escalation, no `merge_keeping_ours` call).
  - Update `test_should_raise_cf609_naming_the_files_and_push_nothing_when_the_merge_conflicts` (137): the
    assertion `"both changed src/app.py, README.md"` becomes `"a product file conflicts (src/app.py, README.md)"`.
- Contract: AC 3; AD-7 line 261; `modules.md:195`; `git.md:42`; D6.

### 6. AC 3 + AC 4 — the PR #159 shape end to end

- `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py`:
  - Extend `_setup_origin` (1338) with `pr_spec: str | None = None` and `pr_extra: dict[str, str] | None = None`;
    write them on the `setup/stack` branch before the commit; stage with `add --all`.
  - Add `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict` (the AC 3 first test):
    `_setup_origin(pr_spec=<staging spec + "## Implementation Notes">, pr_extra={".gitignore": …}, sprint_text=_sprint())`;
    run the sync; assert
    - `staging:{SETUP_SPEC}` holds no `## Implementation Notes` and says `status: done`;
    - `staging:.gitignore` holds the PR's text;
    - `log -1 --format=%s staging` is `4-2: done`, and its parent's subject names `SETUP_SPEC`;
    - no Escalation and no `CF609`.
- Contract: AC 3/4; `evidence/pr-159-files.txt`; AD-7 line 261; D6. This is the strongest falsifier: it
  proves the merge and the `done` in one sync with no User git step.

### 7. AC 3 — the `CF609` text pair (blocked by Open Question 1)

- `runtime/celestia/utils/error_codes.py` (223-230) and
  `designs/01-project-structure/error-codes.md:57`: the same text, both files in one commit. The spec's
  text is "`main` does not merge into `staging`: a product file conflicts; the message names the files;
  merge by hand, push `staging`, and start again"; Q2 recommends the object-keeping variant. Use whichever
  Q2 settles, verbatim in both files.
- `runtime/celestia/utils/test_error_codes.py` needs no edit: `test_should_match_every_row_of_the_design_when_codes_are_listed`
  is the parity check. It fails if either file changes alone.
- Contract: AC 3; `error-codes.md`; D6. Do not run the renderers: `01-project-structure/` is hand-written.

### 8. Design corrections the Story implies (blocked by Open Question 1)

- `designs/01-project-structure/modules.md:342`: add the push refusal to the `PushOwnBranchUseCase` row.
- `designs/01-project-structure/shared-domain.md:134`: add `merge_keeping_ours(path, ref, paths, author) -> list[str]`
  to the `GitApi` method list.
- Report only, do not edit: `designs/03-ingress-api/_api.json` `agent.push.requirements` says `AD-8, AD-14`
  and does not name AD-23; harmless metadata, a later design pass.

### 9. Gates and UAT

- Run the four commands in order (AGENTS.md 9).
- UAT `tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md` on `factory-lab`
  (AGENTS.md 15): `tart-box start`, sync the guest, run the three scenarios, copy evidence, `celestia stop`,
  `tart-box stop`. Record PASS/FAIL/BLOCKED in the spec's `## Verification`.
- The case needs no change: scenario 2 expects the merge subject to name the kept path, scenario 3 expects
  the Escalation to name `README.md` only.

## First failing test per AC

Verbatim from the spec's AC-to-test map; the file is added by this plan.

| AC | Test | File |
| --- | --- | --- |
| 1 | `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read` | `runtime/celestia/shared/files/repositories/test_dev_skill_story_handoff.py` |
| 2 | `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file` | `runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py` |
| 2 | `test_should_push_when_a_setup_branch_touches_product_files_only` | same |
| 2 | `test_should_not_check_paths_when_the_branch_is_a_story_branch` | same |
| 2 | `test_should_write_no_branch_pushed_record_when_the_push_is_refused` | same |
| 2 | `test_should_name_each_ticket_tree_path_when_setup_offenders_are_read` | `runtime/celestia/shared/domain/rules/test_protected_path.py` |
| 3 | `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict` | `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py` |
| 3 | `test_should_open_one_escalation_when_a_product_file_conflicts` | same |
| 3 | `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` | same |
| 3 | `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs` | `runtime/celestia/shared/api/impl/test_git_cli_api.py` |
| 3 | `test_should_match_every_row_of_the_design_when_codes_are_listed` (parity) | `runtime/celestia/utils/test_error_codes.py` |
| 4 | `test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds` | `runtime/celestia/shared/api/impl/test_git_cli_api.py` |

Tests the spec misses, added by this plan:

| Test | File | Why |
| --- | --- | --- |
| `test_should_refuse_cf604_when_the_setup_branch_has_no_origin_main` | `test_push_own_branch_usecase.py` | the spec's "CONFIG_MISSING, not a pass" has no test |
| `test_should_keep_a_product_file_out_when_setup_offenders_are_read` | `test_protected_path.py` | the rule's negative case |
| `test_should_keep_staging_side_when_the_ticket_tree_path_is_deleted_on_staging` | `test_git_cli_api.py` | `checkout --ours` leaves a delete/modify `UD`; without this the sync answers `CF999` |
| `test_should_raise_cf999_and_abort_when_merge_keeping_ours_cannot_start` | `test_git_cli_api.py` | the new method's non-conflict failure path |
| update `test_should_push_the_recorded_setup_branch_when_a_setup_storys_worktree_owns_it` | `test_push_own_branch_usecase.py` | it now needs `refs/remotes/origin/main` |
| update `test_should_raise_cf609_naming_the_files_and_push_nothing_when_the_merge_conflicts` | `test_sync_staging_handler.py` | the refusal text changes |

## Proof each check can go red

- **Push check.** `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file`
  fails today: `push_own_branch_usecase.py:51-80` pushes at line 55 with no path read, so the push succeeds
  and no `CF202` is raised.
- **Sync merge.** `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict` fails today:
  `sync_staging_handler.py:215-221` raises `CF609` for any non-empty `conflicts`, so the merge never
  completes and no `done` is written.
- **`CF609` text parity.** `test_should_match_every_row_of_the_design_when_codes_are_listed` fails when the
  Python text and the design row differ; it reads `error-codes.md` with `_CODE_ROW` and compares the exact
  message (`test_error_codes.py:19-32`).
- **Keep-ours primitive.** `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs` fails
  today: `GitCliApi` has no `merge_keeping_ours` (AttributeError).

## Test plan

| AC | Level | Command |
| --- | --- | --- |
| 1 | unit | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/shared/files/repositories/test_dev_skill_story_handoff.py -q` |
| 2 | unit | `… pytest runtime/celestia/shared/domain/rules/test_protected_path.py runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py -q` |
| 3 | unit + integration (real git) | `… pytest runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py -q` |
| 4 | integration (real git) | `… pytest runtime/celestia/shared/api/impl/test_git_cli_api.py runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py -q` |
| all | four gates | `ruff format --check`, `ruff check`, `pytest`, `node --test "installer/**/test_*.mjs"` (AGENTS.md 9) |
| UAT | live court on `factory-lab` | `tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md` |

## Contract check

- Out of scope, not touched: the AD-9 hook, the `PreToolUse` guard, the Proposal check, the AD-6
  `build_result` four-name list, `_api.json`, config keys, the installer.
- No new record kind: `branch.pushed` unchanged; a refusal writes no record.
- No new RPC method: `agent.push` and `sync-staging` keep their inputs and outputs; the new `GitApi` method
  is internal.
- `CF202` stays the push refusal; `CF609` stays the sync refusal; no new code.
- A product-file conflict is never resolved by the runner; it still opens one Escalation.

## Schema parity note

No schema change. `runtime/celestia/shared/config/schemas/` (factory-config, profile, quality, term-set) is
untouched: no new config key. No `designs/02-factory-records/*.schema.json` changes: no new record kind or
field. No shipped schema copy changes.

## Risks

- **Intent gap: design edits.** The parity test forces the `CF609` row edit, and two more design rows go
  stale. Policy forbids design edits during build. Open Question 1.
- **Irreversibles:** none. No migration, no data mutation, no deploy trigger. The UAT writes only to the
  scratch repo `bmad-labs/celestia-factory-test`.
- **Footprint:** 6 product files (skill, `protected_path`, `push_own_branch_usecase`, `git_api`,
  `git_cli_api`, `sync_staging_handler`), 1 shared test fake (`publishing/usecases/fakes.py`), 5 test files,
  1 design row (gated) + 2 reported rows. No new module, dependency, record or RPC.
- **Second merge:** the handler merges twice on a Ticket Tree conflict. Deterministic: the refs do not move
  between the two calls.
- **Delete/modify:** handled with `git rm -f`; measured. Without it the sync answers `CF999`, the exact
  freeze class this Story removes.
- **Stale `origin/main`:** safe without a fetch. `changed_paths` is a three-dot diff, so the merge base is
  the branch point however far `origin/main` moved; a missing ref answers `CF604`.

## Open questions

**Q1. May this Story correct the three stale design rows it makes false?**
The spec orders the `CF609` row edit; `test_error_codes` fails without it. Two more rows go stale.

- (a) **Approve all three one-line corrections in this Story** — `error-codes.md:57`, `modules.md:342`,
  `shared-domain.md:134`. The design package stays true; the change is inside D6/D31's approved scope.
- (b) Approve only `error-codes.md:57` (the parity test requires it); report the other two as deferred design
  corrections.
- (c) Approve none. Keep the `CF609` text; change only the handler message. The design row stays imprecise
  ("without a conflict"), and the sync still refuses a product conflict, so no test fails.

**Recommendation: (a).** The rows would otherwise contradict `git.md:42`, `modules.md:195`, AD-7 line 261
and D31, and a reader of the design package would not learn that a setup push can be refused.

**Q2. Which `CF609` wording?**
The spec's text says "merge by hand" with no object.

- (a) Keep the spec's text verbatim.
- (b) "… merge `main` into `staging` by hand, push `staging`, and start again".

**Recommendation: (b).** Same meaning, no ambiguity for the Agent that reads it; the parity test enforces
whichever the User picks.

## Deferred items this Story unlocks

- **Story 9.24** — "A Setup merge never voids a graded Story PR". The proposal (10.3) says "9.24 after 9.26,
  never before": with N1 open, one stuck setup Story would hold every feature Story. `TC-9.24-01` says
  "run after 9.26".
- **RETRO-9-05 / the journey gate** — 9.26 is one of the three blockers of the next journey run (with 9.27
  and 9.23).
- `deferred-work.md` holds no 9.26 entry and nothing this Story closes; nothing to remove.
