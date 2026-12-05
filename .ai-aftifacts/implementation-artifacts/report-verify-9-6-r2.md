# Verify report — Story 9.6, round 2

Story: 9.6 Start refuses a missing named skill (`epics.md:2352-2372`; CAP-6 `SPEC.md:93-100`; D3;
FR-1, FR-42; AD-22; G1-G4). Branch `feat/9-6-missing-skill-refused`, head `1cf7e25b`, base `main` at
`f54debca`. Round-1 fix commit: `1cf7e25b`.

**Verdict: FAIL.** The four gates pass and AC2-AC4 hold, but AC1 fails in a reachable configuration:
the check accepts a skill from `~/.claude/skills` (`skill_file_repository.py:26-31`), while the Agents
load `--setting-sources project` (`claude_cli_process_api.py:90-92`). A machine with a user-level
`bmad-build` therefore passes the check after the product's fallback is removed, and CAP-6's success
statement ("Removing any skill a Role skill names, including its fallback, makes `install-check` and
`start` refuse") does not hold. F2 (the start sentence names the read-only staging worktree) and F3
(unit tests read the real `$HOME`) also need a decision before merge. The round-1 findings F1-F4 from
`report-verify-9-6-r1.md` are closed.

## Gates

Run from the repo root on `1cf7e25b`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1145 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6518 passed in 388.53s (0:06:28)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match `report-build-9-6.md` "Fix round 1" and the spec's round-1 gate line. The branch adds 18
Python tests since `70c206cd` and one installer test, which is the 6500 → 6518 growth.

## Round-1 findings

| Round-1 item | State | Evidence |
| --- | --- | --- |
| F1 no test pins the shipped declarations | closed | `test_skill_check.py:202-233` reads every real `skills/factory-*/SKILL.md` and pins the five declaration sets; deleting the Dev line now fails |
| F2 start's no-role and unreadable branches untested | closed | `test_start_factory_usecase.py:252-281` drives both, and the staging read |
| F3 stale `install-check` help | closed | `cli_app.py:119-131`; `test_cli_app.py:172-186` pins `Role skills` and `--tools-only` |
| F4 outside-product refusal unrecorded | closed | `test_cli_app.py:157-170`; the help and description say the check runs at the product root |

## Behaviour checks

Probes on the export at `HEAD`; the sentences are the real output.

| Check | Input | Answer |
| --- | --- | --- |
| Fallback honored | `skills/factory-dev/SKILL.md:67-68` says run `bmad-build` when the check reports it; `test_skill_check.py:234-243` and `test_dev_skill_story_handoff.py:38-49` pin the text | pass |
| Staging read | `start_factory_usecase.py:262` reads `self._home.work / STAGING_WORKTREE`; `test_start_factory_usecase.py:230-247` gives the checkout the skill and asserts `skills.products == [HOME.work / "staging"]` | pass |
| Missing declaration | `skill_check.py:36-47` refuses no frontmatter and an empty line; `install_check.py:106` and `start_factory_usecase.py:269` refuse no needs as `CF614` with `npx celestia-factory install` | pass |
| Demo `--tools-only` | `docs/demo/setup.sh:56,66` runs `install-check --tools-only` and prints the BMAD step; `installer/test_install.mjs:334-346` pins both | pass |
| Guards | Self fallback refused (`skill_check.py:102-103`); a skill file must carry `name:` to count (`skill_file_repository.py:34-50`); the full check needs its product (`install_check.py:82-83`); `test_install_check.py:277-287,290-325` | pass |
| Outside-product refusal | `install-check` at a cwd with no Role skill refuses `CF614` (`install_check.py:106-110`), pinned at `test_cli_app.py:157-170` | pass |
| User-level skill | `FileSkillRepository(user_home=…)` accepts `~/.claude/skills/<name>/SKILL.md` (`skill_file_repository.py:26-31`); probe: product holds `bmad-build-auto`, home holds `bmad-build` → `exists` answers `True` | **defect, F1** |
| Start sentence | probe: `missing_skill_message(need, /Users/u/.celestia/p/h/work/staging)` answers "… is missing bmad-build-auto (fallback bmad-build); run `npx bmad-method@6.12.4 install` in /Users/u/.celestia/p/h/work/staging …" | **defect, F2** |

## AC check

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.6-1 | **FAIL in the user-level case**, pass otherwise | `test_should_refuse_naming_the_missing_skill…` goes red when `$HOME/.claude/skills/bmad-build` exists: the check exits 0 while the product lacks the fallback. The refusal itself is right (`install_check.py:113-117`) |
| 9.6-2 | PASS | Both needs named (`skill_check.py:101-104`); the refusal precedes every launch (`start_factory_usecase.py:165` vs `:181`), and `test_start_factory_usecase.py:209-227` asserts no `LaunchSessionCommand` |
| 9.6-3 | PASS | The sentence names `npx bmad-method@6.12.4 install` (`skill_check.py:7,76-82`); no installer runs (`test_install_check.py:375-389`), and the installer passes `--tools-only` (`install.mjs:268`) |
| 9.6-4 | PASS | One line per need (`skill_check.py:64-73`), counted and printed (`install_check.py:118-131`); `test_install_check.py:229-246`, `test_skill_check.py:171-186`. UAT expects 10 lines, which matches the five declarations |

## Mutations

Export: `git archive HEAD | tar -x -C $T/verify-9-6-r2`. Baseline: the six story test modules ran
`238 passed`. Each mutation restored from a backup; `diff` confirmed a clean restore.

| # | Mutation | Failing tests |
| --- | --- | --- |
| M1 | Dev fallback text reverted to `Then run \`bmad-build-auto\` for the build.` | **2 failed**: `test_should_name_the_fallback_in_the_dev_skill_when_the_check_reports_it` and `test_should_end_the_before_code_section_at_the_build_auto_run_when_the_dev_reads_it` |
| M2 | start reads the gate clone instead of `work/staging`: `product = self._home.gate` | **5 failed**: both staging tests and the three runner-app start tests |
| M3 | empty declaration accepted again: `if not found.roles:` in both transports | **2 failed**: the install-check and start declaration refusals |
| M4 | demo drops the flag: `"$CELESTIA" install-check \|\|` in `setup.sh` | **1 failed**: `should run the demo tool gate with --tools-only and print the BMAD install step` (36 pass, 1 fail) |

## Findings

**F1 — blocker. A user-level skill is a false pass.** `FileSkillRepository.exists` answers from
`product` or `Path.home()` (`skill_file_repository.py:26-31`), and `_declares_skill` accepts any file
with `name:` frontmatter. The Agents never see that tree: `launch_argv` sends `--setting-sources project`
(`claude_cli_process_api.py:90-92`), and `_check_skills`'s own docstring says the Agents load the
`origin/staging` worktrees under project sources. Measured: with `$HOME/.claude/skills/bmad-build` present,
`pytest -k should_refuse_naming_the_missing_skill` fails because the check passes. Two consequences:

- AC1's Given ("a product repo without `bmad-build-auto`") exits 0 instead of 3 when the machine holds a
  user-level copy, and start launches Agents that cannot load the skill, which is the D3 symptom.
- CAP-6's success says removing the fallback must refuse; it does not.

Fix: drop the user-home probe, or add `user` to the launch sources. The second is an AD-22/AD-1 change
and needs `bmad-correct-course`. The first is one line and matches the code's own docstring.

**F2 — medium. The start sentence names a read-only worktree and tells the User to install there.**
`start_factory_usecase.py:262` passes `work/staging` to `missing_skill_message`, and
`_prepare_work_clone` has already set that tree read-only (`:300`), resetting it on every start
(`:297`). The sentence says "The product at …/work/staging is missing …; run `npx bmad-method@6.12.4
install` in …/work/staging". Installing there cannot work, and the real product path is not shown. The
same applies to `missing_factory_message` at `:269`. This also hides a different cause: a product whose
skills are not committed or pushed fails `start` while `install-check` in the checkout passes. Name the
product root in the sentence, and say "commit and push" when the checkout holds the skill.

**F3 — low. The unit tests read the real `$HOME`.** `run_install_check(..., FileSkillRepository(), tmp_path)`
uses the default `user_home=None` → `Path.home()` (`skill_file_repository.py:30`), so
`test_install_check.py:187-204`, `:290-325` and the CLI's `install_check` tests depend on the developer's
home. This machine has no `bmad-*` there, so the suite is green; F1's probe shows the same tests go red
when it does. Pass a temp `user_home` in every test that builds a real repository.

**F4 — low. A product with Role skills but no declaration is refused as a missing Factory install.**
`install_check.py:106` and `start_factory_usecase.py:269` stop on `not found.needs`, and
`missing_factory_message` names `npx celestia-factory install`. Deliberate (a pre-9.6 product), and the
sentence is accurate, but a Factory upgrade that only adds the `requires-skills` lines needs the full
reinstall. Consider naming both remedies.

## Unverified

- A live court's refusal after its sync and deploy, and a User-run BMAD install: UAT `TC-9.6-01` is
  `NOT RUN` (drivable, unscheduled), as the spec states. Scenario 1 now also depends on F1: the guest's
  `~/.claude/skills` must hold no `bmad-*` or the case will pass for the wrong reason.
- The host worktree carries unrelated changes (`tests/uat/run/2026-11-10-01/product*`, other
  `report-verify-9-14-*` files) from earlier sessions; none was edited.

## Addendum — final confirmation at `eb0d3102`

The developer fixed F1-F4 in `eb0d3102`. Re-checked on that head: F1 closed (the `~/.claude/skills`
probe is gone; `test_should_refuse_when_the_users_home_holds_the_skill_and_the_product_does_not`
monkeypatches `HOME` and gets `CF614`), F2 closed (the sentence names the product root, never
`work/staging`, and says commit and push; `test_start_factory_usecase.py:209-231,233-257`), F3 closed
(no `Path.home()` in `skill_check.py` or `skill_file_repository.py`; the repository takes no home), F4
closed (a declaration-less product names `npx celestia-factory install`, and a checkout with an
unpushed skill names `origin/staging`). Gates on the head: `6527 passed`, `1145 files already
formatted`, installer `37 pass, 0 fail`. One new finding, F5, is recorded in
`report-verify-9-6-final.md`; it is outside the four ACs.
