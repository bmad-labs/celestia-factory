# Build report — Story 9.6

Story: 9.6 Start refuses a missing named skill (`epics.md:2352-2372`; CAP-6 `SPEC.md:93-100`; D3;
FR-1, FR-42; AD-22; G1-G4). Plan: `plan-9-6.md`. Branch `feat/9-6-missing-skill-refused`, from `main`
at `f54debca`.

## Commit

One Story commit on this branch. `git log --oneline main..HEAD` is the evidence.

## Files

- `runtime/celestia/shared/domain/rules/skill_check.py` — `SkillNeed`, `ProductSkills`,
  `named_skills`, `missing_skills`, `resolved_skill`, `skill_lines`, `missing_skill_message`,
  `missing_factory_message`; the `requires-skills` frontmatter parse.
- `runtime/celestia/shared/domain/repositories/skill_repository.py` — the `SkillRepository` protocol.
- `runtime/celestia/shared/files/repositories/skill_file_repository.py` — reads
  `<product>/.claude/skills/factory-*/SKILL.md` and tests `<product>/.claude/skills/<name>/SKILL.md`.
- `runtime/celestia/shared/transports/cli/install_check.py` — the full check reads the Role skills and
  refuses `CF614`; `--tools-only` skips it.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py` — `_check_skills` before
  `_launch_shared_agents`, plus the pass clause in the headline.
- `runtime/celestia/apps/cli_app.py` — `install-check --tools-only`; the default is the full check.
- `runtime/celestia/apps/runner_app.py`, `runtime/celestia/modules/control/usecases/fakes.py` — wire
  `FileSkillRepository` and `FakeSkills`.
- `runtime/celestia/utils/error_codes.py` — `CF614 SKILL_MISSING`.
- `skills/factory-architect`, `factory-delivery-manager`, `factory-dev`, `factory-operations-director`,
  `factory-po` — the `requires-skills` frontmatter line.
- `installer/install.mjs` — passes `--tools-only`.
- Tests: `test_skill_check.py` (new), `test_install_check.py`, `test_start_factory_usecase.py`,
  `test_cli_app.py`, `test_control_controller.py`, `test_runner_app.py`, `tests/e2e/factory_scratch.py`,
  `installer/test_install.mjs`.
- `spec-9-6-start-refuses-a-missing-named-skill.md`, `TC-9.6-01-a-missing-skill-stops-the-start.md`,
  one `test-plan.md` row.

## Gates

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1145 files already formatted |
| 2 `ruff check` | All checks passed! |
| 3 `pytest` | **6500 passed, 0 failed** (6 min 20 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Blockers

None. UAT `TC-9.6-01` is `NOT RUN` (drivable, unscheduled); no VM and no `tests/uat/run/` folder was
used. The live court refusal and a User-run BMAD install are not proven.

## Fix round 1

The fallback is now named in the Dev skill; `start` reads the `origin/staging` tree the Agents load; a
pre-9.6 product (Role skills with no declaration) is refused; the demo script uses `--tools-only` and
prints the BMAD install step; the parser refuses a missing frontmatter, an empty `requires-skills:` and a
self fallback; user-level skills count; the full check needs its product; the shipped declarations, the
multi-need grouping, the help text and the UAT `mv` order are pinned.

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1145 files already formatted |
| 2 `ruff check` | All checks passed! |
| 3 `pytest` | **6518 passed, 0 failed** (6 min 24 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

18 Python tests and one installer test were added; `TC-9.6-01` remains `NOT RUN` (drivable, unscheduled).

## Fix round 2

The host-level `~/.claude/skills` probe is gone; the check reads the project tree only. `start` names the
product repo root and says commit and push to `origin/staging`, and checks each Role worktree for a stale
skill. A declaration-less product names the Factory re-install; a checkout holding a skill the staging tree
lacks names commit and push. A YAML comment, quote or list parses; duplicate needs are named once; a
chained fallback and a `name:`-only skill are refused. `install-check` outside a product runs tools only
and says so. The demo test executes `setup.sh` twice.

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1145 files already formatted |
| 2 `ruff check` | All checks passed! |
| 3 `pytest` | **6527 passed, 0 failed** (6 min 20 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

Nine Python tests were added; the executed demo test replaces the text-only check.
