# Blind Hunter review — Story 9.6, round 1

Lens: Blind Hunter only. Model: deepseek-v4.1-flash, effort high. Session
`review-blind-hunter-r1-s9-6`.
Object: `git diff f54debca..70c206cd` on `feat/9-6-missing-skill-refused` (27 files, +974/−10).
Spec: `epics.md:2352-2372`, CAP-6 (`SPEC.md:93-100`), `error-codes.md` `CF614`, `plan-9-6.md`.
Method: read the diff, then the current file at every cited line, then ask: what wrong
implementation still passes these tests? No edit was made.

Counts: **2 high, 5 medium, 5 low**.

---

## HIGH

### H1 — the declared fallback is never honored by the Dev, so a start passes and the build still fails

- `skills/factory-dev/SKILL.md:4`
  `requires-skills: bmad-build-auto (fallback bmad-build)`
- `skills/factory-dev/SKILL.md:67`
  `result (NFR-6). Then run `bmad-build-auto` for the build.`

**Wrong.** `skill_check.py:54` accepts `bmad-build` when `bmad-build-auto` is absent. AC-2 blesses
that fallback. But the Role body is the only thing the Dev reads, and it still commands
`bmad-build-auto` by name. With a product that holds `bmad-build` and no `bmad-build-auto`,
`install-check` and `start` both pass, then the Dev's build answers `Unknown skill: bmad-build-auto`.
That is the exact D3 failure CAP-6 exists to stop, reached through the Story's own accepted case.
No test drives a Dev turn after a fallback pass: the tests assert the message, the exit code and the
headline only (`test_should_name_the_skill_lines_in_the_summary_when_a_fallback_satisfies_the_need`).
A wrong implementation of the fallback therefore passes the suite.

**Smallest fix.** Make the fallback real where the Dev acts: at `:67` read
"run `bmad-build-auto`; when it is absent, run `bmad-build`", and add the same clause to every need
that declares a fallback. Add one test that asserts the Role text names the fallback. If that text
cannot be trusted, refuse instead and drop the fallback from the declaration.

### H2 — `start` checks the User's checkout, but every Agent reads a worktree from `origin/staging`

- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:261`
  `product = self._product_root(request)`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:607`
  `cwd = self._home.work / role`
- `runtime/celestia/shared/api/impl/claude_cli_process_api.py:91`
  `"project",` (the launch passes `--setting-sources project`)
- Precedent: `start_factory_usecase.py:239`
  `files = self._blueprints.files(self._home.work / STAGING_WORKTREE / relative)`

**Wrong.** The Role skill resolves from the session's project source, which is
`$FACTORY_HOME/work/<role>/.claude/skills` — a git worktree at `origin/staging`. The new check reads
`<product>/.claude/skills` in the User's checkout. A fresh `npx celestia-factory install` writes the
skills to the checkout, and until the User commits and pushes them the two trees differ:
`install-check` and `start` pass, every Agent then answers `Unknown skill`. The e2e cannot catch it
because `tests/e2e/factory_scratch.py:239` commits the whole product, so checkout and staging are
identical there. The Story already refuses a Blueprint that is not pushed for this reason; the same
rule is missing for skills.

**Smallest fix.** In `_check_skills` (it already runs after `_prepare_work_clone`), resolve the needs
against `self._home.work / STAGING_WORKTREE / ".claude/skills"`, or against each Role worktree. Keep
the checkout read for `install-check`. Add one test where `FakeSkills` answers differently for the
checkout and for `work/staging`.

---

## MEDIUM

### M1 — a caller that omits `skills`/`product` silently disables CAP-6

- `runtime/celestia/shared/transports/cli/install_check.py:90`
  `if tools_only or skills is None or product is None:`

**Wrong.** `tools_only` is the designed bypass. `skills is None or product is None` is a second,
undocumented one: a future caller, or the CLI wiring regressing to the old two-argument call, still
answers `All 5 tools pass` with exit 0. The suite stays green because every transport test passes the
repository explicitly and the domain tests pass it positionally.

**Smallest fix.** Make `skills` and `product` required on the full path and let `tools_only` be the
only skip; raise `ValueError` when `skills is None and not tools_only`.

### M2 — relative `"."` derives the product root `/`

- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:288`
  `tail = Path(*request.blueprint_path.parts[-len(relative.parts) :])`
- `runtime/celestia/shared/transports/cli/runner_commands.py:101`
  `return blueprint.resolve().relative_to(root).as_posix()`

**Wrong.** When the Blueprint is the repo root, `relative_to` answers `Path(".")`, whose `.parts` is
`()`. Then `parts[-0:]` is `parts[0:]`, the whole path; `tail != relative`, so the method returns
`request.blueprint_path.parent`. For `/p` that is `/`, and the refusal reads
"The product at / has no factory-* skill". A start that worked before now refuses. `Path(".")` passes
`StartFactoryRequest._relative_path` unchanged.

**Smallest fix.** Treat `relative in (None, Path("."))` as "the product is the Blueprint path" and
return `request.blueprint_path`; add the root-Blueprint case to the test table.

### M3 — a Role skill with no readable frontmatter is silently unchecked

- `runtime/celestia/shared/domain/rules/skill_check.py:112`
  `if not lines or lines[0].strip() != "---":`
- `runtime/celestia/shared/domain/rules/skill_check.py:39-41`
  `value = line[len(_REQUIRES) :].strip()` … `if not value: return ()`

**Wrong.** A missing opening `---`, a missing closing `---`, a BOM or a leading blank line all answer
`()`. So does `requires-skills:` with an empty value. The file is still listed as a Role, so
`not found.roles` is false and the check passes with no needs. The spec says "never guess"; here a
corrupt file is indistinguishable from a Role that needs nothing, and the build then fails at the
Agent. Only a malformed *item* is tested.

**Smallest fix.** Raise `ValueError` when the text starts with `---` and no closing `---` is found,
and when the `requires-skills:` line holds no item. Add one test per case.

### M4 — UAT scenario 1 cannot pass its own evidence check

- `tests/uat/testcases/TC-9.6-01-a-missing-skill-stops-the-start.md:49`
  `find "$PRODUCT/.claude/skills" -maxdepth 1 -mindepth 1 -type d | sort > "$RUN_DIR/evidence/tc-9601-skills-before.txt"`
- `:78`
  `(verify: `diff "$RUN_DIR/evidence/tc-9601-skills-before.txt" "$RUN_DIR/evidence/tc-9601-skills-after.txt"`

**Wrong.** `skills-before.txt` is written in Preconditions, before the Given moves the two folders.
The post-check listing holds `.bmad-build-auto.off` and `.bmad-build.off`, so `diff` prints two
lines. The case fails with correct code, and the failure looks like "the Factory moved a folder".

**Smallest fix.** Take `skills-before.txt` after the two `mv` lines, immediately before
`install-check`.

### M5 — the UAT never proves the product's Role skills carry `requires-skills`

- `tests/uat/testcases/TC-9.6-01-a-missing-skill-stops-the-start.md:41`
  `- [ ] The product holds BMAD skills and the Role skills: …`

**Wrong.** The precondition checks folder presence only. A product installed by an earlier Factory
has Role skills with no `requires-skills` line, so `found.needs` is empty, `install-check` exits 0
with both skills moved out, and Scenario 1 fails for the wrong reason. The case deploys the runtime
but never installs this branch's `skills/` into the product.

**Smallest fix.** Add a precondition that `grep -l '^requires-skills:' "$PRODUCT"/.claude/skills/factory-*/SKILL.md | wc -l` prints `5`, or copy this branch's `skills/` into the product first.

---

## LOW

### L1 — any one Role skill makes the product pass

- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:268`
  `if not found.roles:`

**Wrong.** A product with `factory-po` only is not refused, although the Dev then boots with no
`factory-dev` skill and answers `Unknown skill`. The plan accepted "every Role skill is absent"; the
gap stays in scope of the Story's sentence "no Run begins with a build that cannot start". Report,
do not fix unasked: the fix needs the shipped Role list, which the plan rejected.

### L2 — AC-4 says "group"; the code prints one line per need and counts needs as skills

- `runtime/celestia/shared/transports/cli/install_check.py:119`
  `f"All {len(results)} tools and {len(skill_summary)} skills pass",`

**Wrong.** `factory-po` alone yields five `factory-po:` lines and the summary says "10 skills" for five
Role groups. `epics.md:2372` says "one line per checked skill group". A reader cannot tell which unit
the AC means; the plan silently chose the need.

**Smallest fix.** Pick one unit and write it into the design; if it is the need, change the Epic
wording in a correction, not here.

### L3 — both `except ValueError` transport branches are untested, and an unreadable file is not caught

- `runtime/celestia/shared/transports/cli/install_check.py:99`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:264`

**Wrong.** No test reaches either branch. A change that raises `TypeError`, or a SKILL.md that cannot
be decoded (which already raises `OSError` from `read_text` at
`skill_file_repository.py:17`), keeps the suite green and answers `CF999`.

**Smallest fix.** One test per branch; catch `(ValueError, OSError)` at both sites.

### L4 — `install-check` hardcodes `Path.cwd()` as the product

- `runtime/celestia/apps/cli_app.py:351-357`
  `pin = pin_of(Path.cwd(), config_directory)` … `Path.cwd(),`

**Wrong.** Run from `product/docs`, the check finds no `factory-*` and refuses `CF614` naming the
subfolder. The tests always `chdir` to the product root, so they cannot see it. The CLI already has
`git.toplevel` (`runner_commands.py:98`).

**Smallest fix.** Resolve the product with `git.toplevel(Path.cwd())`, or state in the help that the
command runs at the product root.

### L5 — the installer never validates the skills it ships

- `installer/install.mjs:268`
  `["run", "--no-project", cliApp, "install-check", "--tools-only"]`

**Wrong.** A malformed `requires-skills` in a shipped `SKILL.md` installs clean and fails at the
User's first `start`. The design accepts this because BMAD does not exist at install time; the
context is recorded here so the trade-off is not mistaken for coverage.

**Smallest fix.** Parse `packageRoot/skills/factory-*/SKILL.md` in the installer (no product, no
BMAD), or state the accepted risk in the spec.
