# Review — Verification Gap Finder, round 2, Story 9.6

Object: `git diff 70c206cd..1cf7e25b` on `feat/9-6-missing-skill-refused`, with
`git diff f54debca..1cf7e25b` for context.
Story: `epics.md:2352-2372`; CAP-6 (`SPEC.md:93-100`). Lens: `verification-gap.md`.
No file in the object was edited. Experiments ran in a scratch worktree at `1cf7e25b`.

## What I ran

- Read the round-2 diff, the four round-1 reports, every changed test, and the changed source.
- Ran the 18 new Python tests on `1cf7e25b`: **18 passed in 23.84 s**.
- Reverted the five product files to `70c206cd` (`cli_app.py`, `skill_check.py`,
  `skill_file_repository.py`, `install_check.py`, `start_factory_usecase.py`), kept the tests, and
  reran: **11 failed, 7 passed**. The seven are listed in the table below.
- Replaced only `_declares_skill(...)` with `(... / "SKILL.md").is_file()` and reran: **18 passed**.
  The round-1 edge-case M1 fix is unpinned.
- Reverted only `docs/demo/setup.sh` to `70c206cd`: the installer test fails. The test never runs the
  script, so the failure only proves the two regexes find the old text.
- `pytest --collect-only -q`: **6518 tests collected**; no skip/xfail markers in the suite. A full
  run on the scratch worktree finished after this report was drafted: **6518 passed in 417.24 s**,
  exit 0. The record's count is true.
- `node --test "installer/**/test_*.mjs"`: **37 pass, 0 fail**.

Answers to the five questions:

- **Each new test vs revert:** 11 of 18 fail on the full revert. Of the 7 that pass, 6 are legitimate
  pins (one-line-per-need, shipped declarations, Dev-skill text, installer-product state,
  no-installer guard, outside-product refusal). The seventh, the start `OSError` claim, is a false
  guard (finding 2). One round-2 fix, `_declares_skill`, has no test at all (finding 3).
- **Does the staging read test use a real `origin/staging`?** No. It uses `FakeSkills` keyed by
  `Path`, and `FakeGit` creates no worktree. It does prove the read path is `work/staging` and fails
  if the checkout is read. The real-tree composition (staging populated before the read) is covered
  only by the e2e start, whose `git` stand-in still uses real `git` for clone/worktree and whose
  product has the skills; an ordering regression would fail that e2e. No finding on this row alone.
- **Does the fallback test drive a Dev skill text?** It reads the real `skills/factory-dev/SKILL.md`
  but only asserts a substring. That is the right verification for a Role document whose only
  consumer is an LLM; a Dev turn is not deterministic. No finding.
- **Does the missing-declaration test use the pre-9.6 shape?** Yes, both do: the install-check test
  writes `---\nname: factory-dev\n---\n` with no `requires-skills` line
  (`test_install_check.py:174-178,306-318`), and the start test builds
  `ProductSkills(("factory-dev", "factory-po"), ())` (`test_start_factory_usecase.py:254`). That is
  the pre-9.6 Role-skill shape. No finding.
- **Does the demo test run the script?** No. `installer/test_install.mjs:334-344` reads
  `docs/demo/setup.sh` and matches two regexes. Finding 4.
- **Count 6518 and UAT label:** `--collect-only` answers 6518, matching the record, and the full
  suite on the scratch worktree answered **6518 passed in 417.24 s** (exit 0). The UAT label is
  honest: `test-plan.md:633` and the case say `NOT RUN`, no `tests/uat/run/` folder names 9.6, and
  the case says the harness gate is unmeasured.

## Findings

### The `start` refusal now names the disposable staging worktree, and no test asserts the path in the start message

**Severity: high**

- **Changed surface:** `runtime/celestia/modules/control/usecases/start_factory_usecase.py:262`
  `product = self._home.work / STAGING_WORKTREE`; `:270`
  `raise FactoryError(ErrorCode.SKILL_MISSING, missing_factory_message(product))`; `:274`
  `raise FactoryError(ErrorCode.SKILL_MISSING, missing_skill_message(missing, product))`.
- **Impacted consumer or site:** the User reading a `celestia start` refusal. The only executed UAT
  for it, `tests/uat/testcases/TC-9.6-01-a-missing-skill-stops-the-start.md:103-106`, reads
  `jq -r '.code'` and the exit code only.
- **Existing test evidence:**
  `test_start_factory_usecase.py:249` asserts `skills.products == [staging]` and
  `"npx celestia-factory install" in refused.value.message`, never `str(staging) in message`;
  `:265` asserts only `"requires-skills"`; `:223-225` asserts the skill names and
  `npx bmad-method@6.12.4 install`, not the path. The `install_check` tests assert `tmp_path`
  because that command still reads the checkout.
- **Missing verification:** an assertion on the path the start refusal names, and that the named
  path is one the User can write, or a sentence that tells the User to commit and push when the
  checkout holds the skills and staging does not.
- **Demonstration:** `_prepare_work_clone` resets staging to `origin/staging` (`:297`) and then sets
  every file read-only (`:306`). The refusal tells the User to run `npx bmad-method@6.12.4 install`
  and `npx celestia-factory install` in `$FACTORY_HOME/work/staging`. An overwrite there can fail on
  the read-only files, and a write that succeeds lands on a detached worktree the next start resets
  to `origin/staging`, so it is discarded. The checkout is not read, so the message cannot know it
  already holds the skills. No test fails if the message path becomes or stays `work/staging`.
- **Consequence:** the only actionable instruction in the start refusal does not fix the product.
  The User installs into a disposable worktree, and the next start after the reset refuses again.
  The exact H2 case (skills installed but not pushed) gets "reinstall", not "commit and push".
- **Disposition:** `patch` — keep reading `work/staging`, but give the message a writable referent:
  pass the checkout path into `_check_skills`, or change the staging sentence to "commit and push the
  Role skills to main, then start again". Add
  `assert str(staging) not in refused.value.message` plus the "commit and push" clause to
  `test_should_read_the_staging_tree_when_the_checkout_holds_the_skill_only` and
  `test_should_refuse_when_the_role_skills_declare_nothing`; both assertions fail today.

### The start `OSError` branch is claimed by a test that raises `ValueError` only

**Severity: medium**

- **Changed surface:** `runtime/celestia/modules/control/usecases/start_factory_usecase.py:265`
  `except (ValueError, OSError) as error:`.
- **Impacted consumer or site:** `_check_skills`, when `FileSkillRepository.read` cannot read a
  `SKILL.md` (a directory, a dangling symlink, a permission change) during `celestia start`.
- **Existing test evidence:** `test_start_factory_usecase.py:269-281`
  (`test_should_refuse_when_a_role_skill_cannot_be_read`) builds
  `FakeSkills(error=ValueError("factory-dev: the file has no readable frontmatter"))`. The old
  `except ValueError` already catches it. I reverted the product files to `70c206cd` and this test
  passed.
- **Missing verification:** an `OSError` case through `start`, either `FakeSkills(error=OSError(...))`
  or the real repository with `SKILL.md` as a directory.
- **Demonstration:** restore `except ValueError`; all 18 new tests stay green (measured). A start
  whose `factory-dev/SKILL.md` is a directory then answers `CF999`/a traceback instead of `CF614`,
  while the same product is refused `CF614` by `install-check`, whose test does use
  `IsADirectoryError`.
- **Consequence:** the round-1 L3 fix has an unguarded branch at the start call site. A later edit
  that narrows the tuple ships the crash.
- **Disposition:** `patch` — add
  `test_should_refuse_cf614_when_a_role_skill_file_cannot_be_read` to
  `test_start_factory_usecase.py` with `(folder / "SKILL.md").mkdir(parents=True)` and the real
  `FileSkillRepository`, and assert `CF614` and `"do not read"`.

### `_declares_skill` is new and no test fails when it goes back to `is_file()`

**Severity: medium**

- **Changed surface:**
  `runtime/celestia/shared/files/repositories/skill_file_repository.py:26-31` (`exists`) and
  `:34-52` (`_declares_skill`); a `SKILL.md` with no `name:` frontmatter, or one that cannot be
  read, no longer satisfies a need.
- **Impacted consumer or site:** `missing_skills` and `skill_lines` at both `celestia install-check`
  and `celestia start`. This is the D3 failure the Story exists to stop.
- **Existing test evidence:** the new user-level test (`test_install_check.py:321-338`) writes a
  valid `name:` frontmatter; `test_should_refuse_the_product_the_installer_leaves...` copies
  `skills/`, whose files all have valid frontmatter; the cannot-read test makes the **Role** file a
  directory, so `read` fails before `exists` is asked. I replaced the `_declares_skill(...)` call
  with `(... / "SKILL.md").is_file()` in the scratch worktree and all 18 new tests passed (measured).
- **Missing verification:** a product Role skill that names `bmad-build` while
  `<product>/.claude/skills/bmad-build/SKILL.md` exists with no `name:` line (and a second case with
  `SKILL.md` as a directory), asserting `CF614` names `bmad-build`.
- **Demonstration:** an interrupted install or a `touch` leaves an empty `SKILL.md`. The old
  `is_file()` and the new `_declares_skill` are the only difference; with `is_file()` the check exits
  0, the Dev answers `Unknown skill: bmad-build`, and no test fails.
- **Consequence:** the round-1 edge-case M1 fix ships unverified. A half-copied skill passes on the
  test host and breaks the first build.
- **Disposition:** `patch` — add two cases to `test_install_check.py` (no `name:` frontmatter;
  `SKILL.md` as a directory) and assert `CF614` and `bmad-build`. Add one `start` case for the shared
  repository path.

### The demo test only reads `setup.sh`; no test runs it

**Severity: medium**

- **Changed surface:** `docs/demo/setup.sh:56`
  `"$CELESTIA" install-check --tools-only || die "The tool gate failed. Fix the named tool, then rerun."`;
  `:65-66` print the BMAD install step.
- **Impacted consumer or site:** the documented demo preparation; the round-1 high finding.
- **Existing test evidence:** `installer/test_install.mjs:334-344`
  (`should run the demo tool gate with --tools-only and print the BMAD install step`) does
  `fs.readFileSync(.../setup.sh)` and tests `/install-check --tools-only/` and
  `/npx bmad-method@6\.12\.4 install/`. It spawns nothing. Reverting `setup.sh` to `70c206cd` fails
  it (measured); a script that keeps both strings in a comment, a help line, or below an early
  `exit 0` still passes.
- **Missing verification:** an execution of `setup.sh` with a scratch `DEMO_REPO` and stub `npx` and
  `celestia` that record argv and output.
- **Demonstration:** move the `install-check --tools-only` line into the `die` text, or place the
  BMAD `printf` before the repository check; the regex test passes, and the demo prep still dies at
  the gate. The test name says "run" and "print"; the body does neither.
- **Consequence:** the fix for the round-1 high is held by text, not behavior. The User's demo can
  fail at `install-check` while the suite is green.
- **Disposition:** `patch` — in `installer/test_install.mjs`, run
  `spawnSync("sh", [setup], {cwd: scratch, env: {HOME: scratchHome, DEMO_REPO: demoRepo, PATH: stubBin + ":" + process.env.PATH}})`
  where `stubBin/npx` exits 0 and `stubBin/celestia` logs `$@`; assert the log holds
  `install-check --tools-only` and stdout holds the `npx bmad-method@6.12.4 install` line naming the
  repo.

### The "installs nothing" guard only sees `subprocess.run`

**Severity: low**

- **Changed surface:** `runtime/celestia/shared/transports/cli/install_check.py:82-117`, the
  `CF614` refusal path.
- **Impacted consumer or site:** AC3 (`epics.md:2367-2369`): "the Factory installs nothing itself".
- **Existing test evidence:** `test_install_check.py:375-387`
  (`test_should_run_no_installer_when_a_skill_is_missing`) patches
  `install_check.subprocess.run` and `install_check.shutil.which`, then calls the check with
  `_fake_probe`, which never touches either symbol. `spawned == []` is true before and after the
  patch. A new `subprocess.run(["npx", ...])` in the missing branch would be caught; a `Popen`,
  `check_output`, `os.system`, or a new API call would not.
- **Missing verification:** a recorder over every spawn primitive, or an assertion that only the
  injected `probe` and `claude` are called.
- **Demonstration:** add `subprocess.Popen(["npx", "bmad-method@6.12.4", "install"])` in the
  `if missing:` branch. `spawned` stays `[]`; the suite is green; the Factory installs BMAD.
- **Consequence:** the round-1 medium auto-install regression is only half guarded.
- **Disposition:** `patch` — patch `Popen`, `run`, `check_output`, and `os.system` in the module and
  assert every recorded argv has no `npm`/`npx` as `argv[0]`.

### The help test does not pin the new "run at the product root" clause

**Severity: low**

- **Changed surface:** `runtime/celestia/apps/cli_app.py:121-128`, the `install-check` help and
  description.
- **Impacted consumer or site:** the User who runs `install-check` outside the product root, the
  round-1 L4 case; `install_check` still uses `Path.cwd()` (`cli_app.py:363`).
- **Existing test evidence:** `test_cli_app.py:169-180` asserts only
  `"Role skills" in help_text` and `"--tools-only" in help_text`. The old help fails, so the test is
  not empty; deleting "run it at the product root" and "Run it at the product root." keeps it green.
- **Missing verification:** an assertion on the product-root clause.
- **Demonstration:** remove that clause; the test passes; the false `CF614` from a subfolder has no
  warning in the help.
- **Consequence:** the chosen mitigation for round-1 L4 is not held by a test.
- **Disposition:** `patch` — assert `"run it at the product root" in help_text.lower()`.

### The installer-product test depends on the developer's `~/.claude/skills`

**Severity: low**

- **Changed surface:** `runtime/celestia/shared/files/repositories/skill_file_repository.py:29`
  `for base in (product, self._user_home or Path.home())`.
- **Impacted consumer or site:** `test_install_check.py:341-357`
  (`test_should_refuse_the_product_the_installer_leaves_when_bmad_is_absent`), which calls
  `FileSkillRepository()` with no `user_home`.
- **Existing test evidence:** the test copies `skills/` into `tmp_path` and asserts the full check
  exits 3. `exists` also reads the real `~/.claude/skills`. This host has no `bmad-*` there (checked:
  7 entries, 0 `bmad-*`), so it passes. On a host where BMAD is installed at user level, every need
  resolves, the check exits 0, and the test fails for an unrelated reason.
- **Missing verification:** an isolated home.
- **Demonstration:** install `bmad-*` in `~/.claude/skills`, rerun; the test fails with exit 0 even
  though the product state is the one the installer leaves.
- **Consequence:** host-dependent evidence; a developer with a user-level BMAD install cannot use
  this suite, and the test no longer models the product-only state it names.
- **Disposition:** `patch` — pass `FileSkillRepository(user_home=tmp_path / "no-home")`. The two
  older tests at `test_install_check.py:195,238` have the same dependency; fix them in the same
  edit.

## Other findings

- `tests/uat/test-plan.md:633` says the case "moves two skill folders in the guest product"; the
  case now also commits and pushes the removal for scenario 2
  (`TC-9.6-01...:92-94`). The label `NOT RUN` is honest; the description is stale.
- The start refusal for the not-pushed case prints "reinstall the Factory"/"install BMAD", not
  "commit and push". It is the same defect as finding 1; the message builder does not know the
  checkout state.
- `test_should_spawn_only_the_tool_probes_when_a_skill_is_missing`
  (`test_install_check.py:211-226`) remains in the suite after round 1 asked for a spawn recorder.
  It still observes only the probe names, not spawns; finding 5 covers the replacement's narrowness.

## The 18 Python tests and the installer test vs a revert

Rows marked "no" are pins of pre-existing text or behavior, or a guard, except rows 18 and the
`_declares_skill` change.

| # | Test | Fails on its fix reverted? |
| --- | --- | --- |
| 1 | `test_should_refuse_a_role_file_when_it_has_no_frontmatter` | yes |
| 2 | `test_should_refuse_a_requires_skills_line_that_names_nothing_when_the_line_is_read` | yes |
| 3 | `test_should_refuse_a_fallback_that_names_the_skill_itself_when_the_line_is_read` | yes |
| 4 | `test_should_print_one_line_per_need_when_a_role_names_two_skills` | no — pins the existing per-need grouping |
| 5 | `test_should_pin_the_shipped_role_declarations_when_the_skills_are_read` | no — reads `skills/`, guards declarations |
| 6 | `test_should_name_the_fallback_in_the_dev_skill_when_the_check_reports_it` | no — source-text pin of the Dev skill |
| 7 | `test_should_refuse_a_full_check_with_no_product_when_the_repository_is_given` | yes |
| 8 | `test_should_refuse_a_role_skill_with_no_frontmatter_when_the_product_is_read` | yes |
| 9 | `test_should_refuse_a_product_whose_role_skills_declare_nothing_when_the_product_is_read` | yes |
| 10 | `test_should_accept_a_user_level_skill_when_the_product_does_not_hold_it` | yes |
| 11 | `test_should_refuse_the_product_the_installer_leaves_when_bmad_is_absent` | no — the new declarations make the old code refuse too; it still pins the `tools_only` bypass |
| 12 | `test_should_refuse_when_a_role_skill_file_cannot_be_read` (install-check) | yes (errors on the old code) |
| 13 | `test_should_run_no_installer_when_a_skill_is_missing` | no — guard, narrow (finding 5) |
| 14 | `test_should_refuse_cf614_when_install_check_runs_outside_a_product` | no — pins the pre-fix refusal |
| 15 | `test_should_name_the_skill_check_in_the_install_check_help` | yes |
| 16 | `test_should_read_the_staging_tree_when_the_checkout_holds_the_skill_only` | yes |
| 17 | `test_should_refuse_when_the_role_skills_declare_nothing` | yes |
| 18 | `test_should_refuse_when_a_role_skill_cannot_be_read` (start) | **no — `ValueError` passes with the old `except ValueError`** (finding 2) |
| 19 | installer `should run the demo tool gate with --tools-only and print the BMAD install step` | yes, on the text; not on the behavior (finding 4) |
| — | `_declares_skill` fix itself | **no test fails when it returns to `is_file()`** (finding 3) |
