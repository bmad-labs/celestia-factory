# Review — Blind Hunter — Story 9.26, round 1

**Lens:** `blind-hunter`. Find anything to fix; no product edit.
**Target:** `git diff c3955cc1...6847385a` (16 files, +640 −20).
**Head:** `6847385a` — `docs(9-26): record the build gates and mark the Story in review`; code `236256d4`.
**Read:** `epics.md:2811-2831`, `spec-9-26-a-setup-pr-carries-product-files-only.md`, `plan-9-26.md`,
`epic-9-decisions.md` (E9-1..E9-3), `report-9-26.md`, `report-9-26-verify.md`, `git.md:42`,
`modules.md:195`, `error-codes.md`, `designs/README.md` D31, spine AD-7/AD-23, `AGENTS.md` 3/9/11.
**Environment:** host macOS; no VM started; no `.ai-aftifacts/planning-artifacts/` or `tests/uat/` file touched.
Source read with `git show 6847385a:<path>`. All runs in `$TMPDIR/celestia-review-blind-9-26/`
(`git archive 6847385a | tar -x`, no `.git`).

## Counts

| Severity | Count |
| --- | --- |
| High | 0 |
| Medium | 2 |
| Low | 9 |

## What I verified

1. Focused suite at the export: `pytest runtime/celestia/shared/domain/rules/test_protected_path.py
   runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py
   runtime/celestia/shared/api/impl/test_git_cli_api.py
   runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py
   runtime/celestia/utils/test_error_codes.py
   runtime/celestia/shared/files/repositories/test_dev_skill_story_handoff.py -q` → `346 passed in 32.33s`.
2. Probe 1 (real repos, `GitCliApi`): a Ticket Tree conflict whose name is non-ASCII. `merge` returns
   `['".ai-aftifacts/specs/spec-x/stories/caf\\303\\251-setup.md"']` (C-quoted, quotes included);
   `setup_pr_offenders([that])` → `()`. Findings M1.
3. Probe 2 (real repos): setup branch cut from `origin/main~1` with `.gitignore` only, `main` moved by a
   later Ticket Tree commit. `changed_paths(w, "origin/main", "HEAD")` → `('.gitignore',)`,
   offenders `()`. The three-dot claim in `report-9-26.md:18` holds; no false refusal.
4. Read every changed hunk plus `own_branch.py`, `dispatch_story_usecase.py:100-166`, `_main_start`,
   `P2`/`P_HANDOVER.schema.json` (`scope: story` needs `story_id`), `agent.push.md`, `_api.json`
   `agent.push`, `error-codes.md:19,52`, `_setup_origin`, `RecordingGit`.
5. Not verified: full `pytest` (7182), `ruff`, `node --test`, UAT, any VM fact. The verifier reports them;
   I did not re-run them.

## Findings

### Medium

- **M1** `runtime/celestia/shared/api/impl/git_cli_api.py:186-187` —
  `return self._local(worktree, ["diff", "--name-only", "--diff-filter=U"]).splitlines()`
  (same command at `:144` in `merge`). `git diff --name-only` C-quotes a path with a non-ASCII byte, a
  `"` or a `\` (`core.quotePath` defaults true), so the conflict list holds `"…/caf\303\251-setup.md"`,
  quotes and escape sequences included. The new code both **classifies** and **acts** on those strings:
  `setup_pr_offenders` (`protected_path.py:202-213`) runs `_relative_text` on the quoted text, the
  `TICKET_TREE` match fails, and the handler treats the conflict as a product file
  (`sync_staging_handler.py:217-219`). Probe 1 gives `setup_pr_offenders(...) == ()`.
  **Wrong:** a `main`→`staging` sync that conflicts *only* on a Ticket Tree path (AC 3) refuses `CF609`
  and opens the hand-merge Escalation — the exact N1 freeze this Story removes — for every Ticket Tree
  name git quotes. Also `merge_keeping_ours` would pass the quoted literal to `checkout --ours`/`rm` and
  fail (`:162`, `:169`).
  **Fix:** read the unmerged list as NUL-delimited text, `["diff", "--name-only", "-z",
  "--diff-filter=U"]`, and split on `"\0"` (the pattern `changed_paths` already uses at `:264`), in both
  `merge` and `_unmerged`. Add a `test_git_cli_api` case with a non-ASCII Ticket Tree path.

- **M2** `designs/03-ingress-api/_api.json` `agent.push.errors` (`:3665-3693`) and the rendered
  `rpc/agent.push.md:35-43` — the errors table lists `CF207, CF101, CF104, CF206, CF503, CF501, CF301`
  and nothing else. `PushOwnBranchUseCase._refuse_ticket_tree_commit`
  (`push_own_branch_usecase.py:92-104`) now answers `CF604` and `CF202` on `agent.push`, so
  `celestia push --help` prints a contract that omits two refusals a Dev Agent will meet, and every
  line of the table is "in the order the handler checks them" — which is now wrong too.
  **Wrong:** the ingress contract and the code disagree; the Dev skill points the Agent at this command
  as the only legal push (`skills/factory-dev/SKILL.md:76-80`).
  **Fix:** add `CF202` (after `CF206`, before `CF503`) and `CF604` to `_api.json`, re-run
  `tools/render_api.py`, and put the pair in the epic-close correct-course list beside E9-2's two rows.
  Do not hand-edit the rendered file.

### Low

- **L1** `runtime/celestia/shared/api/impl/git_cli_api.py:167-169` —
  `for path in self._unmerged(worktree):` / `if path in paths:` / `self._call(worktree, ["rm", "--quiet",
  "--force", "--", path])`. The delete/modify branch is inferred from `checkout --ours` returning
  non-zero (`:162-163`), not from the index. Any other reason that checkout fails (a D/F type change, a
  permission error, a path git re-spells) while the path is unmerged and in `paths` makes the runner
  `git rm` `staging`'s copy, so the commit that claims "keep staging's Ticket Tree" silently deletes it.
  **Fix:** read `git ls-files -u -- <path>` and `rm` only when no stage-2 entry exists; keep the abort
  for anything else.

- **L2** `runtime/celestia/modules/publishing/usecases/fakes.py:57` — `self.kept_conflicts = []` is
  never written by a test (grep: only `fakes.py` itself and `report-9-26.md:33` mention it), so
  `sync_staging_handler.py:224-225` (`if left: self._refuse_conflicts(head, staging_sha, left)`) has no
  test: a regression that continued the sync on a half-merged tree would pass the suite.
  **Fix:** one `FakeGit` test with `kept_conflicts = [SETUP_SPEC]` that asserts one Escalation, `CF609`
  and no push.

- **L3** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:234-241` —
  `f"main does not merge into staging: a product file conflicts ({', '.join(paths)}); "`. The helper is
  also called with `left` (`:225`), a list that can only hold **Ticket Tree** paths, and on the mixed
  case (`:219`) `paths` names the Ticket Tree files too. The User reads a false cause, and the
  rewritten `CF609` row says the same false thing.
  **Fix:** word the message from the class (`setup_pr_offenders(paths)`) or say "these paths conflict"
  and keep "a product file" for the product case only.

- **L4** `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:57` —
  `if request.branch.startswith(SETUP_BRANCH_PREFIX):`. The guard keys off the branch name, while the
  snapshot it already loads (`own_worktree_for_branch` → `load_worktrees`) records `kind: setup`
  (`test_push_own_branch_usecase.py:221`), and `dispatch_story_usecase.py:117-118,140` honours a recorded
  branch as authoritative. A recorded setup branch without the prefix (no current writer creates one)
  would push with no check.
  **Fix:** refuse when the Worktree record says `kind: setup` **or** the branch starts with `setup/`.

- **L5** `designs/01-project-structure/error-codes.md:19,52` — `CF202 … | PreToolUse hook (AD-9) |` and
  `CF604 … | start |`. The Story makes `celestia push` answer both, and this is the file E9-1 already
  authorises one row of. E9-2 names `modules.md:342` and `shared-domain.md:134` but not these two cells.
  **Fix:** add `celestia push` (setup branch) to both "Used by" cells when the correct-course proposal
  runs; report it now.

- **L6** `spec-9-26-a-setup-pr-carries-product-files-only.md:146` — `Gates at 236256d4, in AGENTS.md
  section 9 order:`. The reviewed tree is `6847385a`; the header does not say the only difference is
  `report-9-26.md` and the spec, so a reader cannot tie the four counts to this head (the verifier saw
  the same at `report-9-26-verify.md:90`).
  **Fix:** `Gates at 6847385a (code 236256d4):`.

- **L7** `.ai-aftifacts/implementation-artifacts/plan-9-26.md` task 5 — `product = [path for path in
  conflicts if path not in ticket]` and `left` non-empty → `_ask_to_merge(…, left)`. The code uses
  `len(ticket) < len(conflicts)` (`sync_staging_handler.py:217`) and passes `left` to
  `_refuse_conflicts` (`:225`). Both are equivalent today, but the approved plan no longer describes the
  code, and the count form silently assumes `conflicts` holds no duplicate.
  **Fix:** say in the plan, or in the code comment, that the count split is the membership split, or use
  `product = [path for path in conflicts if path not in ticket]`.

- **L8** `runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py:290` —
  `assert "Drop that commit" in raised.value.message`. AC 2 asks the message to say *how* to drop it;
  the test pins three words of four lines, so an edit that drops `git reset --soft origin/main` (the part
  the Agent must run) still passes.
  **Fix:** assert `"git reset --soft origin/main"` and `"keep the spec uncommitted"` too.

- **L9** `runtime/celestia/shared/domain/rules/protected_path.py:200-213` — the new
  `setup_pr_offenders` sits in the module whose docstring says, in its own words, "Ticket Tree files are
  not Protected" (`:1-11`), and it is raised as `CF202`, whose design text is "This path is Protected for
  your Role and PR kind". A later reader looking for the Setup row finds the rule in a module that
  denies holding it. (The CF202 choice is settled by the spec; the placement is not.)
  **Fix:** a short comment naming AD-23 Setup on the function, or move it beside the Setup row in a
  Ticket Tree module when the design pass touches this file.

## Smell check on this diff

- **Duplicated Code** — the `CF609` text now lives in three places: `ErrorCode`, `error-codes.md:57` and
  `_refuse_conflicts:239`. The first two are held together by `test_error_codes`; the third is free to
  drift (L3). Accepted: the raised message carries the paths.
- **Long Method** — `_merge_and_push` grew 11 lines; the split is three statements. Accepted.
- **Primitive Obsession** — `merge_keeping_ours(paths: tuple[str, ...]) -> list[str]` reuses `merge`'s
  shape. Accepted.
- **Speculative Generality / Dead Code** — `FakeGit.kept_conflicts` (L2).
- **Feature Envy** — none: the rule is pure and the git calls stay behind `GitApi` (D18 held; the domain
  import test passes).
- No Shotgun Surgery, Divergent Change, Large Class, Long Parameter List, Message Chains or Data Clumps
  found in the diff.

## Verification and limits

- Verified: the 346 focused tests, the two probes above (real git, temporary repos), every cited line
  read at `6847385a`, the AC map against `epics.md:2819-2831`.
- Not verified: full suite, ruff format/check, `node --test`, the four gates, UAT `TC-9.26-01`, any VM
  or GitHub fact. M1 is reproduced in a temporary repo, not in a live court.
- Nothing left running: no VM, no background process; the export copy stays under
  `$TMPDIR/celestia-review-blind-9-26/` for the leader.

## Verdict

**FAIL.** No high finding, and every acceptance criterion has a live test. M1 is a defect in the AC 3
path: a Ticket Tree conflict whose name git quotes still freezes the sync with `CF609`, the failure class
this Story removes. M1 and M2 are small fixes; the nine lows are wording, test strength, and design rows.
