# Blind Hunter review — Story 9.6, round 2

Lens: Blind Hunter only. Model: deepseek-v4.1-flash, effort high. Session
`review-blind-hunter-r2-s9-6`.
Object: `git diff 70c206cd..1cf7e25b` on `feat/9-6-missing-skill-refused`, with
`git diff f54debca..1cf7e25b` for context.
Spec: `epics.md:2352-2372`, CAP-6 (`SPEC.md:93-100`), `error-codes.md` `CF614`, `spec-9-6`,
`plan-9-6.md`. Round-1 rows already fixed are not re-reported; each row below asks what the fix
breaks. No repo file was edited.

Counts: **1 high, 3 medium, 3 low**.

---

## HIGH

### H1 — the start refusal tells the User to install into the worktree the Factory resets

- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:262`
  `product = self._home.work / STAGING_WORKTREE`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:270`
  `raise FactoryError(ErrorCode.SKILL_MISSING, missing_factory_message(product))`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:274`
  `raise FactoryError(ErrorCode.SKILL_MISSING, missing_skill_message(missing, product))`
- `runtime/celestia/shared/domain/rules/skill_check.py:80`
  `` f"The product at {product} is missing {named}; run `{BMAD_INSTALL_COMMAND}` in {product}, " ``
- `runtime/celestia/shared/domain/rules/skill_check.py:90`
  `` f"run `{FACTORY_INSTALL_COMMAND}` in {product}, then run the check again" ``
- The tree the message names: `start_factory_usecase.py:297` `self._git.reset_hard(staging, REMOTE_STAGING_BRANCH)`
  and `:300` `self._permissions.set_read_only(staging, True)`

**Wrong.** Both sentences now print the staging worktree as "the product" and as the place to run
the install. That worktree is a detached-HEAD worktree of `origin/staging`. It is hard-reset on the
next start (`:297`) and its files are made read-only (`:300`), so an install there is lost, or
refused, and a commit there moves no branch. The User's real remedy is: install in the product
checkout, commit, push. The message never says that. A User who follows it loops: install in
staging, start again, `CF614` again, with a path they do not recognize. The Blueprint check already
has a separate "not pushed, commit and push" sentence (`:243-249`) for exactly this reason; the
skill check reused the checkout sentence after its read moved to staging.

**Smallest fix.** Give `start` its own sentence and keep the current one for `install-check`:
`The skills a Role needs are not in origin/staging; install them in your product repo, commit and
push them, then start again`. Name the missing skills and the command, not the staging path.

---

## MEDIUM

### M1 — `install-check` and `start` read different trees, so the edited demo gate proves nothing

- `runtime/celestia/apps/cli_app.py:364`
  `Path.cwd(),`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:262`
  `product = self._home.work / STAGING_WORKTREE`
- `docs/demo/live-demo.md:150-151`
  `` `celestia install-check` before `start`; the full check also reads the skills the Role skills name. ``
- `docs/demo/setup.sh:65-66` prints step 0:
  ``npx bmad-method@6.12.4 install && %s install-check``

**Wrong.** The check reads the checkout; the start reads `origin/staging`. The demo install runs at
`setup.sh:50` and `live-demo.md:94`, after the only push (`gh repo create --push`), and no step
commits `.claude/skills`. So the presenter runs the full check the new doc line calls the gate, sees
`All 5 tools and 10 skills pass`, runs `start`, and gets `CF614` (plus H1's wrong path). On a correct
build the case fails. No test runs the documented sequence, so the suite stays green.

**Smallest fix.** Add "commit and push the installed skills" to setup step 0 and to the night-before
step 2, and state in `live-demo.md:150` that the full check reads the checkout while `start` reads
`origin/staging`. Better: have `install-check` say, when `work/staging` exists, that a skill it reads
from the checkout is not in `origin/staging`.

### M2 — the check reads staging, but each Agent loads its own worktree, which may be stale

- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:262`
  `product = self._home.work / STAGING_WORKTREE`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:330`
  `self._stale_worktree(problem, worktree, f"a commit that origin/staging lacks ({head[:7]})")`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:335-342`
  `"""Keep the worktree and say why: an Agent's commit or dirty tree is never dropped."""`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:591`
  `cwd = self._home.work / role`

**Wrong.** The Agents load `--setting-sources project`, which resolves skills from the session's cwd,
`work/<role>`. The check reads `work/staging`. `_refresh_role_worktree` deliberately keeps a Role
worktree behind `origin/staging` when it holds an Agent commit or a dirty tree, and only adds a
health problem. A product upgraded to this Story (or one whose skills changed) then passes the gate
on staging while the Dev's own worktree still holds the old `factory-dev/SKILL.md` with no
`requires-skills` line, runs `bmad-build-auto`, and answers `Unknown skill` — the D3 failure. The
suite cannot see it: `FakeSkills` ignores the path, and the e2e has no stale worktree.

**Smallest fix.** Ask `exists` for every `SHARED_ROLES` worktree as well, and refuse when a Role's
own tree lacks a declared need. Or refuse a start whose Role worktree is stale and lacks one.

### M3 — the missing-skill tests now pass or fail by the host's `~/.claude/skills`

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:29`
  `for base in (product, self._user_home or Path.home())`
- `runtime/celestia/shared/transports/cli/test_install_check.py:193`
  `response, summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)`
- `runtime/celestia/apps/cli_app.py:363` `FileSkillRepository(),` (the AC-1 CLI test runs through it)
- `tests/uat/testcases/TC-9.6-01-a-missing-skill-stops-the-start.md` Preconditions (no user-level check)

**Wrong.** The new user-level fallback makes `exists` read the test host's real home. I ran the two
AC-1 tests with `HOME` set to a folder that holds only
`~/.claude/skills/bmad-build-auto/SKILL.md` and `.../bmad-build/SKILL.md`:

```text
test_install_check.py::...refuse_naming_the_missing_skill... FAILED
  AssertionError: assert 0 == 3
  ... message='All 5 tools and 1 skills pass'
test_cli_app.py::...exit_three_with_cf614... FAILED
  assert 0 == 3
```

So a Mac with user-level BMAD turns the Story's own AC-1 refusal into a pass, and the suite green in
this repo is an artefact of a home with no BMAD skill. The UAT has the same hole: scenario 1 moves the
product folders only, and a user-level `bmad-*` on `factory-lab` makes it pass where it expects
`CF614`.

**Smallest fix.** Pass `FileSkillRepository(user_home=tmp_path / "home")` in every test that asserts a
missing named skill (including the AC-1 CLI test, through a `user_home` seam in `_install_check`), and
add a UAT precondition that `ls ~/.claude/skills 2>/dev/null | grep -c '^bmad-'` prints `0`.

---

## LOW

### L1 — a `name:` line with an empty or different value satisfies `exists`

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:50`
  `return any(line.strip().startswith("name:") for line in front)`

**Wrong.** `bmad-build/SKILL.md` holding `name:` alone, or `name: bmad-foo`, passes, and the check
says the skill loads. The docstring says "A skill file with `name:` in its frontmatter; an empty or
half-copied file does not load" — the code does not require a value.

**Smallest fix.** Parse the line and require a non-empty value equal to the folder name.

### L2 — the new demo test never runs the script it pins

- `installer/test_install.mjs:334-345`
  `const setup = fs.readFileSync(path.join(PACKAGE_ROOT, "docs", "demo", "setup.sh"), "utf8");` …
  `const toolsOnly = /install-check --tools-only/.test(setup);`

**Wrong.** The test reads text and matches comments as well as code. A syntax error, a wrong `$slug`,
or the `die` path in `setup.sh` still passes; the test claims the gate "runs with `--tools-only`".

**Smallest fix.** Execute `setup.sh` against a temp `DEMO_REPO` with `gh`/`npx` stubs, or rename the
test to say it greps the text.

### L3 — the docs still say the check is product-only and repo-free

- `runtime/celestia/shared/domain/repositories/skill_repository.py:15`
  `` """True when `<product>/.claude/skills/<name>/SKILL.md` exists, the path the Skill tool reads.""" ``
- `runtime/celestia/apps/cli_app.py:102`
  `# The Factory-owned tools live beside every repo home, so ` + "`install-check` needs no repo (AD-22)."
- `spec-9-6…md` Implementation Notes, "**File read.** … tests `<product>/.claude/skills/<name>/SKILL.md`"

**Wrong.** `exists` now also accepts `~/.claude/skills`, and the full check now refuses outside a
product (pinned by `test_should_refuse_cf614_when_install_check_runs_outside_a_product`). The
protocol docstring, the module comment and the spec all state the old rule.

**Smallest fix.** Update the three statements; the design already supports the user-level link
(`designs/01-project-structure/README.md:131`).

---

## Verified and not verified

- Verified by reading: the staging read, the reset and read-only calls that precede it, the launch
  cwd, the installer product, the demo sequence, the tests named above.
- Verified by running (host, 300 s budget): the two AC-1 tests under a fake `HOME` (both fail as
  quoted); no full suite run, so the round-2 counts were not re-measured.
- Not verified: the guest `~/.claude/skills` contents (VM not started for a review) and a live
  `factory-lab` run.
