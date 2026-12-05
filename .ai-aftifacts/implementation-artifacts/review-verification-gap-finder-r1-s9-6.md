# Review — Verification Gap Finder, round 1, Story 9.6

Object: `git diff f54debca..70c206cd` on `feat/9-6-missing-skill-refused`.
Story: `epics.md:2352-2372`; CAP-6 (`SPEC.md:93-100`). Lens: `verification-gap.md`.

## What I ran

- `git diff f54debca..70c206cd`; read every new or changed test file in full.
- Full `pytest -q` → `6500 passed in 415.57s (0:06:55)`; the record's "6500 passed, 0 failed" is true.
- Focused run of the five touched test files → `154 passed in 16.11s`.
- `ruff format --check` → `1145 files already formatted`; `ruff check` → `All checks passed!`.
- Ran `FileSkillRepository` against a copy of `skills/` alone (no `bmad-*`): 7 roles, 10 needs, 10 missing.
  That is the state `npx celestia-factory install` leaves.
- Read `docs/demo/setup.sh`, `docs/demo/live-demo.md`, `tests/e2e/factory_scratch.py`,
  `installer/install.mjs`, `skill_check.py`, `skill_file_repository.py`, `install_check.py`,
  `start_factory_usecase.py`, `cli_app.py`, and the UAT case.

AC map (1 → test, 2 → test, 3 → test, 4 → test) is present in
`spec-9-6-start-refuses-a-missing-named-skill.md` and every named test exists.

---

## Findings

### The new default check breaks the documented demo install path, and no test runs the product the installer leaves

**Severity: high**

- **Changed surface:** the default `celestia install-check` now refuses `CF614` when a Role skill names a
  missing skill — `runtime/celestia/shared/transports/cli/install_check.py:90` (`if tools_only or skills is
  None or product is None:`) and `runtime/celestia/apps/cli_app.py:520`, which passes
  `FileSkillRepository()` and `Path.cwd()` for the default path.
- **Impacted consumer or site:** the documented demo flow. `docs/demo/setup.sh:56` runs
  `"$CELESTIA" install-check || die "The tool gate failed. Fix the named tool, then rerun."` immediately
  after `npx celestia-factory install --stack python` (`docs/demo/setup.sh:50`), and
  `docs/demo/live-demo.md:152` still says `| `install-check` | five `ok` lines, then `All 5 tools pass.` |`.
- **Existing test evidence:** none. The only executed path that reaches this product state is
  `tests/e2e/factory_scratch.py:286-293` (`_write_skills`), and it fabricates the BMAD skills:
  `for name in BMAD_SKILLS:` / `(folder / "SKILL.md").write_text(...)`. The e2e product therefore never
  has the state the real installer produces. `installer/test_install.mjs:325-328` pins only the argv
  (`--tools-only`), not a product after install.
- **Missing verification:** a test that takes the product `npx celestia-factory install` produces (Role
  skills copied, no `bmad-*` skills) and runs the documented `celestia install-check` step.
- **Demonstration:** copy `skills/` into `<product>/.claude/skills` only. `FileSkillRepository().read`
  answers 7 roles and 10 needs; `missing_skills` answers all 10. `install-check` exits 3 with `CF614`, so
  `setup.sh` calls `die` and the demo prep stops before `auth`. No test fails.
- **Consequence:** the User follows the repo's own demo setup and is told "The tool gate failed" although
  every tool passes, with no hint that BMAD is the missing part.
- **Disposition:** `patch` — fix `docs/demo/setup.sh` to run the BMAD install command before
  `install-check` (or pass `--tools-only` there if that is the intent), update the `live-demo.md` expected
  line, and add a test that builds a product with `installer/install.mjs` output only and asserts the
  documented step's real answer.

### "The Factory installs nothing" has no check that can see a subprocess

**Severity: medium**

- **Changed surface:** the refusal path — `runtime/celestia/shared/transports/cli/install_check.py:97-115`.
- **Impacted consumer or site:** the `CF614` refusal, AC3 (`epics.md:2367-2369`).
- **Existing test evidence:** `test_install_check.py:207-223`
  (`test_should_spawn_only_the_tool_probes_when_a_skill_is_missing`) records only the `probe` callable's
  names: `assert probed == ["uv", "tmux", "git", "gh"]`. A `subprocess.run(["npx", "bmad-method@6.12.4",
  "install", ...])` added beside the check would not enter `probed`. The spec's claim ("the refusal path
  spawns no installer", AC map row 9.6-3) names no test that observes a spawn.
- **Missing verification:** an assertion over the actually spawned processes, not over the probe list.
- **Demonstration:** insert `subprocess.run(["npx", "bmad-method@6.12.4", "install"])` in the `if missing:`
  branch. Every test still passes; the Factory installs BMAD itself, which CAP-6 forbids.
- **Consequence:** a later "helpful auto-install" regression ships silently.
- **Disposition:** `patch` — monkeypatch `install_check.subprocess.run` and `install_check.shutil.which` to
  record argv, then assert every call is a version probe and none has `npm`/`npx` as argv[0].

### The command's "for the product path" clause is not pinned

**Severity: medium**

- **Changed surface:** `skill_check.py:71-77`:
  `` f"The product at {product} is missing {named}; run `{BMAD_INSTALL_COMMAND}` in {product}, " ``.
- **Impacted consumer or site:** AC3 (`epics.md:2367-2369`), the User reading the refusal.
- **Existing test evidence:** `test_install_check.py:199-203` asserts only
  `assert str(tmp_path) in result["message"]` and `assert "npx bmad-method@6.12.4 install" in
  result["message"]`; `test_skill_check.py:73-75` does the same with `/product`. The path substring is
  already satisfied by `The product at {product}`, so the `` `...install` in {product} `` tail is free.
- **Missing verification:** the clause that binds the command to the product path.
- **Demonstration:** change the message to
  `f"The product at {product} is missing {named}; run `{BMAD_INSTALL_COMMAND}`, then run the check again"`.
  Both tests pass; the User is told a command with no location.
- **Consequence:** the refusal stops naming where to run the install, the AC's core instruction.
- **Disposition:** `patch` — assert the exact sentence fragment
  ``f"run `npx bmad-method@6.12.4 install` in {tmp_path}"`` in both message tests.

### "One line per checked skill group" is untested for a Role with more than one need

**Severity: medium**

- **Changed surface:** `skill_check.py:59-68` (`skill_lines` emits one line per **need**).
- **Impacted consumer or site:** AC4 (`epics.md:2371-2372`); the shipped `skills/factory-po/SKILL.md:4`
  declares 5 needs, so a real pass prints 5 `factory-po:` lines.
- **Existing test evidence:** `test_skill_check.py:107-123` uses `factory-dev` (1 need) and `factory-po`
  (1 need); `test_install_check.py:225-244` uses the same single-need `factory-po` (`"bmad-spec"`). Under
  either meaning of "group" (Role or need) both tests pass.
- **Missing verification:** a Role with 2+ needs, so a grouped or de-duplicated implementation is caught.
- **Demonstration:** rewrite `skill_lines` to join each Role's needs into one line. Both unit tests pass;
  the real PO prints 1 line, not 5. Only `TC-9.6-01` scenario 3 pins 10 lines, and it is NOT RUN.
- **Consequence:** the shipped meaning of AC4 is decided by an unexecuted UAT, not by a test.
- **Disposition:** `patch` — add a case with one Role and two needs and assert the exact lines, using the
  real `factory-po` declaration if that is the intended reference.

### UAT scenario 1 cannot pass: its before/after listing changes because of the case's own `mv`

**Severity: medium**

- **Changed surface:** none in product code; the new UAT case.
- **Impacted consumer or site:** `tests/uat/testcases/TC-9.6-01-a-missing-skill-stops-the-start.md:78-80`,
  the "Factory installs nothing" observation.
- **Existing test evidence:** the Precondition writes `tc-9601-skills-before.txt` before any move; the
  Given then runs `mv "$PRODUCT/.claude/skills/bmad-build-auto" ".../.bmad-build-auto.off"` and
  `mv .../bmad-build .../.bmad-build.off`, then writes `tc-9601-skills-after.txt`; the check is
  ``diff "$RUN_DIR/evidence/tc-9601-skills-before.txt" "$RUN_DIR/evidence/tc-9601-skills-after.txt"``.
  `find -maxdepth 1 -type d` lists the renamed folders, so the diff is not empty.
- **Missing verification:** a snapshot taken after the Given's own moves.
- **Demonstration:** run the case as written on a correct build; the diff prints
  `> .bmad-build.off` and `> .bmad-build-auto.off`, so a correct refusal is recorded FAIL.
- **Consequence:** the run's only executed UAT reports a false FAIL, the exact class of defect the repo
  already logged for pane captures.
- **Disposition:** `patch` — write `tc-9601-skills-before.txt` inside the Given, after the `mv` lines.

### AC1's "one sentence" is not pinned

**Severity: low**

- **Changed surface:** `skill_check.py:71-77`, the refusal message.
- **Impacted consumer or site:** AC1 (`epics.md:2360-2362`).
- **Existing test evidence:** `test_install_check.py:185-205` and
  `test_cli_app.py:131-151` assert exit 3, code, and substrings only.
- **Missing verification:** no assertion on sentence count or shape.
- **Demonstration:** return `"The product at X is missing A.\nRun `npx ...` in X."` Both tests pass.
- **Consequence:** the one-sentence rule that CAP-6 states for every missing-skill refusal is unheld.
- **Disposition:** `patch` — assert `"\n" not in message` and no `". "` outside the command (dots in
  `6.12.4` and the path are not followed by a space).

### `_product_root` fallback branches are untested

**Severity: low**

- **Changed surface:** `start_factory_usecase.py:279-295`, the product-root derivation.
- **Impacted consumer or site:** `_check_skills` at `start_factory_usecase.py:254`; the product path in
  the `start` refusal.
- **Existing test evidence:** the only pin is
  `test_start_factory_usecase.py:227` `assert skills.products == [Path("/product")]`, a matching
  `BLUEPRINT`/`RELATIVE` pair. No test passes `blueprint_relative_path=None` or a mismatched tail.
- **Missing verification:** the fallback branch (`return request.blueprint_path.parent`).
- **Demonstration:** make both fallbacks return the wrong folder (e.g. `parents[1]`); the matching-tail
  test still passes.
- **Consequence:** a `celestia start` from a checkout with no git root, or with a stale relative path,
  can read skills from the wrong folder and refuse a valid product with a wrong path in the message.
- **Disposition:** `patch` — add a `_product_root` table test for `None`, mismatch, and match.

### UAT scenario 2's pane assertion can contradict its own capture

**Severity: low**

- **Changed surface:** none in product code; the new UAT case.
- **Impacted consumer or site:** `tests/uat/testcases/TC-9.6-01-a-missing-skill-stops-the-start.md:103-106`,
  ``wc -l < "$RUN_DIR/evidence/tc-9601-s2-panes-after.txt"` prints `0``.
- **Existing test evidence:** the capture is `tmux -L celestia list-panes ... > file 2>&1 || true`. With no
  server, tmux writes `no server running on ...` to stderr, giving 1 line. The same paragraph then says
  the file "differs ... only by the `no server running` line", which contradicts `wc -l` = 0.
- **Missing verification:** an assertion that counts pane ids, not lines.
- **Demonstration:** a stopped server yields `1`, so a correct refusal is recorded FAIL.
- **Consequence:** the start scenario fails on the measurement, not on the behavior.
- **Disposition:** `patch` — assert no line starts with `%` (a pane id) instead of counting lines.

---

## Other findings

- `runtime/celestia/apps/cli_app.py:121` still describes the command as
  `help="check that uv, tmux, git, gh and claude are installed at their minimum versions"`; the default now
  also checks every named skill.
- `docs/demo/live-demo.md:152,180-190` still shows the pre-9.6 output (`All 5 tools pass.`); the artefact
  shows the old surface without the skill lines.
- The spec's AC-map row 9.6-3 says "the refusal path spawns no installer"; the only test named there
  observes probe names, not spawns (see the second finding).
