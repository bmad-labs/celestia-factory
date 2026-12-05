# Verify report — Story 9.6, final

Story: 9.6 Start refuses a missing named skill (`epics.md:2352-2372`; CAP-6 `SPEC.md:93-100`; D3;
FR-1, FR-42; AD-22; G1-G4). Branch `feat/9-6-missing-skill-refused`, head `eb0d3102`, base `main` at
`f54debca`. Round-2 fix commit: `eb0d3102`.

**Verdict: PASS. Safe to merge.** The four gates pass, the four ACs hold, every round-1 and round-2
finding (F1-F4 in `report-verify-9-6-r2.md`) is closed, and each mutation goes red on the intended test.
One new finding, F5, is a conservative over-refusal outside the AC table; it needs a decision, not a
revert.

## Gates

Run from the repo root on `eb0d3102`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1145 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6527 passed in 389.17s (0:06:29)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match `report-build-9-6.md` "Fix round 2". The commit adds 11 `def test_` and removes 2 renamed
ones, so the suite grows by nine, 6518 → 6527, as the spec states.

## F1-F4

| Item | State | Evidence |
| --- | --- | --- |
| F1 host-level skill accepted | closed | `skill_file_repository.py:27-29` reads only `product/.claude/skills`; no `Path.home()` in the file or in `skill_check.py`. `test_install_check.py:321-336` sets `HOME` to a folder holding `bmad-spec`, gives the product a Role skill and the stage no skill, and gets `CF614` |
| F2 staging path in the sentence | closed | `start_factory_usecase.py:266-267` reads `work/staging` but names `product = self._product_root(request)`; `:287-291` adds "commit and push the skills to origin/staging", `:277,284` answer `not_pushed_message`. `test_start_factory_usecase.py:209-231` asserts the product path is present and `work/staging` is not |
| F3 tests read the real home | closed | the repository takes no home (`skill_file_repository.py:8-33`); probe: a product holding only `bmad-build-auto` answers `False` for `bmad-build` even when a host home holds it |
| F4 declaration and push | closed | `install_check.py:106` names `npx celestia-factory install`; `skill_check.py:86-92` names `origin/staging` and commit and push; `test_start_factory_usecase.py:259-270` |

Round-1 F1-F4 (`report-verify-9-6-r2.md:30-37`) stay closed; the shipped declarations are still pinned at
`test_skill_check.py:280-310`.

## Behaviour checks

| Check | Evidence |
| --- | --- |
| F1 project-only | `skill_file_repository.py:27-29`; the `HOME` test above; `SkillRepository` docstring `skill_repository.py:15` |
| F2 sentence | probe output above: "The product at /product is missing bmad-build-auto (fallback bmad-build); run `npx bmad-method@6.12.4 install` in /product, commit and push the skills to origin/staging, then start again"; the not-pushed form names `/product` and `origin/staging` |
| F3 no host read | `grep -n Path.home` in `skill_check.py` and `skill_file_repository.py` prints nothing |
| F4 | `missing_factory_message` (`skill_check.py:104-111`) names the Factory reinstall; the unpushed case names `origin/staging` |
| Guards | YAML comment/quote/list (`skill_check.py:126-143`, `test_skill_check.py:204-220`); duplicate needs named once (`:145-152`, `:236-246`); fallback of a fallback refused (`:114-115`, `:222-234`); a skill needs a matching `name:` and a `description:` (`skill_file_repository.py:32-50`, `test_install_check.py:338-371`); a stale Role worktree names itself (`test_start_factory_usecase.py:305-323`); `OSError` refused on both transports (`start_factory_usecase.py:270-274`); a full check without its product raises (`install_check.py:82-83`); outside a product runs tools only and says so (`cli_app.py:349-374`, `test_cli_app.py:158-172`); the demo test executes `setup.sh` twice (`installer/test_install.mjs:334-383`); help names the product root (`test_cli_app.py:174-188`) |

## Mutations

Export: `git archive HEAD | tar -x -C $T/verify-9-6-final`. Baseline: the six story test modules ran
`247 passed`. Each mutation restored from a backup; `diff` confirmed a clean restore.

| # | Mutation | Failing tests |
| --- | --- | --- |
| M1 | host probe back: `exists` also tests `Path.home()/.claude/skills/<name>` | **1 failed**: `test_should_refuse_when_the_users_home_holds_the_skill_and_the_product_does_not` |
| M2 | staging path in the sentence: `missing_skill_message(missing, staging, …)` | **1 failed**: `test_should_refuse_before_any_agent_launches_when_a_skill_is_missing` |
| M3 | `OSError` no longer caught in start: `except ValueError` | **1 failed**: `test_should_refuse_when_a_role_skill_cannot_be_read` |
| M4 | `_declares_skill` → `is_file()` | **2 failed**: `test_should_refuse_a_skill_file_with_no_description…` and `test_should_refuse_a_skill_folder_whose_name_differs…` |

## AC check

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.6-1 | PASS | A product missing `bmad-build-auto` and its fallback exits 3 with `CF614` and one sentence naming both, the product and the command (`install_check.py:106-117`, `skill_check.py:78-83`); a user-level copy no longer satisfies it. `test_install_check.py:187-206`, `test_cli_app.py:133-156` |
| 9.6-2 | PASS | Both names in the sentence; `start` runs the check at `start_factory_usecase.py:168` before `_launch_shared_agents` (`:184`); no `LaunchSessionCommand` in `test_start_factory_usecase.py:209-231` |
| 9.6-3 | PASS | `BMAD_INSTALL_COMMAND` at `skill_check.py:7` is in the sentence (`:78-83`); the probes are the PATH tools and no installer runs (`test_install_check.py:408-420`); the installer passes `--tools-only` (`install.mjs:268`) |
| 9.6-4 | PASS | One line per need (`skill_check.py:64-73`), counted and printed (`install_check.py:118-131`); `test_skill_check.py:173-186`, `test_install_check.py:229-246`; the UAT count (10 = 2+1+1+1+5) still matches the declarations |

## Finding

**F5 — medium, outside the ACs. The Role-worktree loop is not keyed by the declaring role.**
`start_factory_usecase.py:293-300` tests every need in `found.needs` against every shared Role worktree,
and `SHARED_ROLES` holds no `dev` (`role.py:15`). Two effects:

- A stale worktree is refused for a skill its Agent never loads. Probe:
  `role_skill_message((SkillNeed("factory-dev", "bmad-build-auto", "bmad-build"),), /h/work/po)` answers
  "The po worktree at /h/work/po is missing bmad-build-auto (fallback bmad-build); push or discard its
  work…". Story 1.20 says a stale worktree stays and opens `worktree-stale`, so a stale worktree that
  predates a BMAD install now blocks the start until its work is pushed or discarded.
- The Dev's tree is not checked at all: the Dev runs in a Story worktree, not `work/dev`, so
  `bmad-build-auto` is verified only in the trees of Roles that never load it.

Both directions are conservative (never a false pass), and a fresh product creates every worktree from
`origin/staging`, so the normal start is unaffected. Fix: map `SkillNeed.role` to its worktree and check
each need only there; drop the Dev need from the shared loop.

## Unverified

- Live court behaviour and a User-run BMAD install: UAT `TC-9.6-01` is `NOT RUN`, as the plan records.
  The case now leaves the two skills unpushed for the start leg and asserts the product-root sentence.
- The host worktree carries unrelated changes from earlier sessions (`tests/uat/run/2026-11-10-01/product*`,
  other verify reports); none was edited.
