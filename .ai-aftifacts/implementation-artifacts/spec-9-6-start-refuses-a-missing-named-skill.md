---
id: '9.6'
title: 'Start refuses a missing named skill'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: 'f54debca'
---

# 9.6 Start refuses a missing named skill

Source: `epics.md:2352-2372`. Requirements: FR-1, FR-42. Capability: CAP-6
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:93-100`). Decisions: D3; AD-22; G1-G4.

As the User,
I want `install-check` and `start` to refuse when a skill a Role skill names is missing,
So that no Run begins with a build that cannot start (FR-1, FR-42).

## Story

The 2026-12-03 product held `0` `bmad-*` skills in `.claude/skills`, `_bmad/` held `custom` only, and
the Dev answered `Unknown skill: bmad-build-auto` after the Run had started (D3). `install-check` read
the PATH tools only (`CF607`); `start` read the Blueprint, the pin, the login, the sync, the grade and the
runtime, and launched the Agents without reading one skill.

Now a Role skill declares the BMAD skills it uses in a `requires-skills` frontmatter line, with the
fallback that stands in for one (G1). `install-check` reads every `factory-*` skill in the product and
refuses `CF614 SKILL_MISSING` when a named skill, its fallback, or every Role skill is absent (G2);
`start` runs the same check before any Agent launches (G3). The message names the skill, the product path
and `npx bmad-method@6.12.4 install` (G4); the Factory installs nothing. The installer runs
`install-check --tools-only`, so a first install never refuses before BMAD exists.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a product repo without `bmad-build-auto` | `celestia install-check` exits 3 with a `CF` code and one sentence naming the skill and the product path | `epics.md:2360-2362` |
| 2 | the named fallback `bmad-build` is also missing | the message names both, before any Agent starts | `epics.md:2364-2365` |
| 3 | the refusal | its sentence names the BMAD-METHOD 6.12.4 install command for the product path, and the Factory installs nothing | `epics.md:2367-2369` |
| 4 | both exist | the check passes and prints one line per checked skill group | `epics.md:2371-2372` |

## AC to test

| AC | Test |
| --- | --- |
| 9.6-1 | `shared/transports/cli/test_install_check.py` — `test_should_refuse_naming_the_missing_skill_the_product_path_and_the_bmad_command_when_a_role_skill_names_an_absent_skill`; `apps/test_cli_app.py` — `test_should_exit_three_with_cf614_naming_the_skill_and_the_product_when_install_check_runs_in_a_product` |
| 9.6-2 | `shared/domain/rules/test_skill_check.py` — `test_should_name_both_skills_when_the_named_skill_and_its_fallback_are_absent`; `modules/control/usecases/test_start_factory_usecase.py` — `test_should_refuse_before_any_agent_launches_when_a_skill_is_missing` asserts no `LaunchSessionCommand` |
| 9.6-3 | the first install-check test's message assertion; `test_should_check_tools_only_when_the_installer_asks_and_the_product_has_no_skill`; `installer/test_install.mjs` mocks `spawnSync` and pins the `--tools-only` argv, and the refusal path spawns no installer |
| 9.6-4 | `test_should_print_one_line_per_skill_group_when_every_named_skill_exists` in `test_skill_check.py` and `test_install_check.py`; `test_should_name_the_skill_lines_in_the_summary_when_a_fallback_satisfies_the_need` for the start headline |

## Implementation Notes

- **Declaration (G1).** `skills/factory-*/SKILL.md` gain one `requires-skills:` frontmatter line:
  Architect `bmad-architecture, bmad-correct-course`; Delivery Manager `bmad-retrospective`; Dev
  `bmad-build-auto (fallback bmad-build)`; Operations Director `bmad-deep-recon`; PO `bmad-spec, bmad-build,
  bmad-correct-course, bmad-create-epics-and-stories, bmad-sprint-planning`. Review Lead and App Validator
  name no BMAD skill and carry no line. A new named skill needs no code change.
- **Pure rule.** `shared/domain/rules/skill_check.py` reads the frontmatter line (`named_skills`), answers
  the missing needs against an `exists` callable, prints one line per satisfied need and builds the one
  refusal sentence. An item that does not parse raises `ValueError`; the transports refuse `CF614` with
  the role and the item, never guess.
- **File read.** `shared/files/repositories/skill_file_repository.py` reads
  `<product>/.claude/skills/factory-*/SKILL.md` and tests `<product>/.claude/skills/<name>/SKILL.md`, the
  project tree the Agents load with `--setting-sources project`. A host-level `~/.claude/skills` never
  satisfies it. A skill file counts only with a matching non-empty `name:` and a `description:`; it never
  reads `_bmad/`.
- **Refusal.** `CF614` is refused (exit 3) with one sentence naming every distinct missing need, the
  product path and the command. A product with no Role skill, or one whose Role skills declare nothing,
  names the Factory re-install. `start` reads `work/staging` and every Role worktree; a skill the checkout
  holds but `origin/staging` lacks says commit and push, and a stale Role worktree names itself. No
  `npm`, `npx` or write runs.
- **Start (G3).** `StartFactoryUseCase._check_skills` runs after the pushed-Blueprint check and before
  `_launch_shared_agents`; a pass appends one `Skills:` clause per group to the headline. The product root
  is the Blueprint path without the relative path the client sent; a mismatched pair falls back to the
  Blueprint's own folder, and the pushed check owns that mismatch.
- **Installer (G3).** `installer/install.mjs` passes `--tools-only`; the flag is the only tier detail, and
  the default `celestia install-check` remains the full check.

## Verification

Branch `feat/9-6-missing-skill-refused`, from `main` at `f54debca`.

**Red before the fix.** The first failing test
`test_should_refuse_naming_the_missing_skill_the_product_path_and_the_bmad_command_when_a_role_skill_names_an_absent_skill`
failed against the pre-change `install_check.py`:

```text
TypeError: run_install_check() takes 2 positional arguments but 4 were given
1 failed in 0.04s
```

**Commands (after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1145 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6500 passed, 0 failed** (6 min 20 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.6-1 | PASS — `install-check` exits 3 with `CF614`, naming the skill and the product path |
| 9.6-2 | PASS — the message names `bmad-build-auto` and its fallback; `start` refuses with no launch command |
| 9.6-3 | PASS — the sentence holds `npx bmad-method@6.12.4 install`; the check spawns no installer |
| 9.6-4 | PASS — one line per checked need, `factory-dev: bmad-build-auto (fallback bmad-build) ok` included |

**UAT:** `TC-9.6-01` is `NOT RUN` (drivable, unscheduled). It moves the two skill folders in the guest
product and reads the real `celestia` answer; no VM and no `tests/uat/run/` folder was used.

**Not proven:** a live court's refusal after its sync and deploy, and a BMAD install run by the User.

## Fix round 1

| Row | Fix | Test |
| --- | --- | --- |
| Fallback honored | `skills/factory-dev/SKILL.md` names `bmad-build` when `celestia install-check` reports the fallback | `test_should_name_the_fallback_in_the_dev_skill_when_the_check_reports_it`; the fallback-only pass tests |
| Agents' source | `_check_skills` reads `work/staging/.claude/skills`, the `origin/staging` tree the Agents load; the checkout is not read | `test_should_read_the_staging_tree_when_the_checkout_holds_the_skill_only`, `test_should_refuse_before_any_agent_launches_when_a_skill_is_missing` |
| Missing declaration | A product whose Role skills declare no need is refused as a pre-9.6 Factory install; the sentence names `npx celestia-factory install` | `test_should_refuse_when_the_role_skills_declare_nothing`, `test_should_refuse_a_product_whose_role_skills_declare_nothing_when_the_product_is_read` |
| Demo path | `docs/demo/setup.sh` runs `install-check --tools-only` and prints the BMAD install step; `live-demo.md` matches | `should run the demo tool gate with --tools-only and print the BMAD install step`; `test_should_refuse_the_product_the_installer_leaves_when_bmad_is_absent` |
| Guards | No frontmatter, empty `requires-skills:`, a self fallback, a user-level skill, an unreadable file, the required full-check arguments, the shipped declarations, the multi-need group, the help text and the UAT `mv` order are covered | `test_should_refuse_a_role_file_when_it_has_no_frontmatter`, `test_should_refuse_a_requires_skills_line_that_names_nothing_when_the_line_is_read`, `test_should_refuse_a_fallback_that_names_the_skill_itself_when_the_line_is_read`, `test_should_accept_a_user_level_skill_when_the_product_does_not_hold_it`, `test_should_refuse_when_a_role_skill_file_cannot_be_read`, `test_should_refuse_a_full_check_with_no_product_when_the_repository_is_given`, `test_should_pin_the_shipped_role_declarations_when_the_skills_are_read`, `test_should_print_one_line_per_need_when_a_role_names_two_skills`, `test_should_name_the_skill_check_in_the_install_check_help` |
| Docs | `install-check` help and description say it checks the product's Role skills and runs at the product root; a run outside a product is refused `CF614` and pinned | `test_should_refuse_cf614_when_install_check_runs_outside_a_product` |

The `.`-relative `_product_root` defect is gone with `_product_root`: `start` now reads the staging tree
by construction, so no relative path can name `/`. The two `except` branches catch `(ValueError, OSError)`.

**Gates (round 1):** `ruff format --check` 1145 files already formatted; `ruff check` All checks passed!;
`pytest` **6518 passed, 0 failed** (6 min 24 s); `node --test "installer/**/test_*.mjs"` 37 pass, 0 fail.

**New tests:** 18 Python tests plus one installer test; the suite grew by 18 (6500 to 6518).

## Fix round 2

| Row | Fix | Test |
| --- | --- | --- |
| F1 host-level skill | The `~/.claude/skills` probe is gone; `FileSkillRepository.exists` reads the product tree only, the project source the Agents load | `test_should_refuse_when_the_users_home_holds_the_skill_and_the_product_does_not` |
| F2 start sentence | `start` names the product repo root, never `work/staging`, and says the skills must reach `origin/staging` (commit and push); the staging worktree is reset | `test_should_refuse_before_any_agent_launches_when_a_skill_is_missing`, `test_should_read_the_staging_tree_when_the_checkout_holds_the_skill_only` assert the path and the clause |
| F3 host reads | The repository no longer reads `Path.home()`; tests build it with no ambient home, so a developer's user-level BMAD cannot change the answer | the fake-home refusal test above |
| F4 declaration and push | A declaration-less product names `npx celestia-factory install`; a checkout that holds the skills but `origin/staging` does not names commit and push | `test_should_refuse_when_the_role_skills_declare_nothing`, `test_should_read_the_staging_tree_when_the_checkout_holds_the_skill_only` |
| Guards | Start `OSError`, `_declares_skill`, a stale Role worktree, YAML comment/quote/list, duplicate needs, a fallback of a fallback, a `name:`-only skill, the executed demo (and its repeat), the help product-root clause and the same product root on both commands are covered | `test_should_refuse_when_a_role_skill_cannot_be_read` (OSError), `test_should_refuse_a_skill_file_with_no_description_when_the_product_is_read`, `test_should_refuse_a_skill_folder_whose_name_differs_when_the_product_is_read`, `test_should_refuse_when_a_role_worktree_lacks_a_staged_skill`, `test_should_read_a_comment_a_quote_and_an_inline_list_when_the_line_uses_yaml`, `test_should_name_a_duplicate_need_once_when_two_roles_need_the_same_skill`, `test_should_refuse_a_fallback_of_a_fallback_when_the_item_names_one`, `should run the demo setup with --tools-only and skip the BMAD step on a repeat` |
| Docs | `install-check` outside a product runs tools only and says the folder is not a product; it never suggests installing the Factory into `$HOME`. The help keeps the product-root clause | `test_should_check_the_tools_only_when_install_check_runs_outside_a_product`, `test_should_name_the_skill_check_in_the_install_check_help` |

`start` also checks each Role worktree after `staging`; a stale worktree that lacks a declared skill names
itself and asks for push or discard.

**Gates (round 2):** `ruff format --check` 1145 files already formatted; `ruff check` All checks passed!;
`pytest` **6527 passed, 0 failed** (6 min 20 s); `node --test "installer/**/test_*.mjs"` 37 pass, 0 fail.

**New tests:** nine Python tests plus the executed demo test; the suite grew by nine (6518 to 6527).
