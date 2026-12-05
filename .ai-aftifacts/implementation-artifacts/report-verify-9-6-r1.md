# Verify report — Story 9.6, round 1

Story: 9.6 Start refuses a missing named skill (`epics.md:2352-2372`; CAP-6 `SPEC.md:93-100`; D3;
FR-1, FR-42; AD-22; G1-G4). Branch `feat/9-6-missing-skill-refused`, head `70c206cd`, base `main` at
`f54debca`.

**Verdict: PASS. Safe to merge.** The four gates pass with the counts the build reported, each AC
fails under a targeted mutation, and `CF614` names the skill, the product path and the BMAD command.
Four low findings remain; none fails an AC.

## Gates

Run from the repo root on `70c206cd`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1145 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6500 passed in 392.34s (0:06:32)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

All four counts match `report-build-9-6.md:38-43` and `spec-9-6-start-refuses-a-missing-named-skill.md:90-95`.
The branch adds 16 `def test_` functions plus the rewritten `test_should_run_the_Story_1.1_check_…` argv
assertion.

## AC check

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.6-1 | PASS | `install_check.py:104-115` refuses `SKILL_MISSING` for a product with no Role skill and for a missing named need; `Response.failure` on `Status.REFUSED` exits 3 (`error_codes.py:11-16`). Message is one sentence (`skill_check.py:71-77`). Tests: `test_install_check.py:185-204`, `test_cli_app.py:133-154` |
| 9.6-2 | PASS | The need keeps its fallback (`skill_check.py:9,89-101`) and the message names both (`:98-101`); `start` runs `_check_skills` at `start_factory_usecase.py:165`, after the pushed-Blueprint check (`:163`) and before `_launch_shared_agents` (`:181`). `test_start_factory_usecase.py:209-227` asserts `SKILL_MISSING`, both names and no `LaunchSessionCommand` |
| 9.6-3 | PASS | `BMAD_INSTALL_COMMAND = "npx bmad-method@6.12.4 install"` (`skill_check.py:7`) is in the sentence and twice in it (path and command, `:74-77`). No write or install: `test_install_check.py:207-222` shows the probes are the four PATH tools; `install.mjs:268` passes `--tools-only`, pinned at `test_install.mjs:325-328` |
| 9.6-4 | PASS | `skill_lines` prints one line per satisfied need, naming the fallback (`skill_check.py:59-68`); `install_check.py:116-128` appends them and counts them. Tests `test_skill_check.py:107-123`, `test_install_check.py:225-242`, and the start headline at `test_start_factory_usecase.py:230-240` |

**Spot checks.**

- `--tools-only` is on `install-check` only (`cli_app.py:124-128`) and short-circuits after the tool and
  Claude pin checks (`install_check.py:90-96`); `installer/install.mjs:268` is its only caller.
- The start preflight precedes every launch, every pane and `seed_contacts`/`ensure_*` side effects
  (`start_factory_usecase.py:165` vs `:174-183`).
- A missing Role-skill file: no `factory-*` at all refuses with `missing_factory_message`
  (`install_check.py:104-108`, message at `skill_check.py:80-86`, test at `test_install_check.py:245-256`).
- The repository reads the Skill tool's path, `<product>/.claude/skills/<name>/SKILL.md`
  (`skill_file_repository.py:12,21-22`), never `_bmad/`.
- `CF614` matches the design row verbatim: `error_codes.py:260-267` equals
  `error-codes.md:62`; the CLI help text is the only place that still says tools alone (F3).

**UAT and record counts.** `TC-9.6-01-a-missing-skill-stops-the-start.md` holds three scenarios that
cover all four ACs, and its Scenario 3 count (10 lines = Architect 2, Delivery Manager 1, Dev 1,
Operations Director 1, PO 5) matches the five shipped `requires-skills` lines at
`skills/factory-*/SKILL.md:4`. `test-plan.md:633` records `NOT RUN (drivable, unscheduled)`, consistent
with `spec:106-107`.

## Mutations

Export: `git archive HEAD | tar -x -C $T/verify-9-6`. Baseline on the untouched export: the four story
test modules ran `154 passed`. Each mutation restored from a backup; `diff` confirmed a clean restore
after the last one.

| # | Mutation | Failing tests |
| --- | --- | --- |
| M1 | missing-need refusal dropped: `missing = ()` at `install_check.py:110` | **2 failed**: AC1's `test_should_refuse_naming_the_missing_skill…` and `test_should_exit_three_with_cf614…` |
| M2 | fallback parse dropped: `SkillNeed(role, name, None)` at `skill_check.py:95` | **2 failed**: `test_should_read_each_named_skill_and_its_fallback…` and `test_should_print_one_line_per_skill_group…`; AC2's cited message test stayed green because it builds `SkillNeed` by hand |
| M3 | command changed: `bmad-method@6.11.0` at `skill_check.py:7` | **3 failed**: the message test, AC1's install-check test and the start refusal test |
| M4 | one line for all groups: `tuple(lines[:1])` at `skill_check.py:68` | **2 failed**: both `test_should_print_one_line_per_skill_group…` |
| M5 | start preflight dropped: `skill_text = ""` for `self._check_skills` at `start_factory_usecase.py:165` | **2 failed**: the start refusal and the start headline test |

A sixth probe, deleting the `requires-skills` line from `skills/factory-dev/SKILL.md`, left all 154
tests green. That is F1.

## Findings

**F1 — low, coverage gap. No test pins the shipped declarations.** The `requires-skills` line lives in
`skills/factory-*/SKILL.md:4`, and every story test builds its own fixture (`test_install_check.py:172-182`,
`test_runner_app.py:235-243`). Deleting the line from `skills/factory-dev/SKILL.md` in the export kept
`154 passed`. FR-1's guard therefore rests on a hand-written line no test reads; the e2e
`factory_scratch.py:286-293` copies the real skills but only adds a fixed `BMAD_SKILLS` list, so it would
catch a declaration that names an unlisted skill, never a lost line. A test that reads the real
`skills/factory-*/SKILL.md`, as `test_delivery_manager_skill_release.py:11` does, would close it.

**F2 — low, untested start branches.** `start_factory_usecase.py:264-269` refuses an unreadable item
(`ValueError`) and a product with no Role skill, but no test drives either branch through `start`; both
are proven only at `run_install_check` (`test_install_check.py:245-270`). `FakeSkills` already supports
both (`fakes.py:304-312`). The duplicated logic is small, so the risk is the start-specific sentence, not
the decision.

**F3 — cosmetic. Stale CLI help.** `cli_app.py:120-123` still describes `install-check` as "check that
uv, tmux, git, gh and claude are installed at their minimum versions"; the command now also reads the
Role skills.

**F4 — behaviour change, intended, unrecorded.** `_install_check` passes `Path.cwd()` (`cli_app.py:353-358`),
so `celestia install-check` run outside a product now refuses `CF614` instead of passing on the tools.
G2 wants the product read, and the installer avoids the refusal through `--tools-only`, but no README or
`install-check` help line says the command is product-scoped. This is a note, not a defect.

## Unverified

- A live court's refusal after its sync and deploy, and a User-run BMAD install: UAT `NOT RUN`, as the
  spec states.
- The host worktree carries unrelated changes (`tests/uat/run/2026-11-10-01/product*` and untracked
  `report-verify-9-14-*` files) from earlier sessions. None touches this Story and none was edited.
