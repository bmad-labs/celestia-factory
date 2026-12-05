# Plan — Story 9.6: Start refuses a missing named skill

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** The User learns that a skill a Role skill names is missing before a Role discovers it and before
the Run starts, and the Factory names the BMAD command instead of installing anything (CAP-6,
`SPEC.md:93-100`; `epics.md:2352-2372`; D3; FR-1, FR-42; AD-22).

**Done.** Each of the four criteria has a test that fails before the change; the four gates pass; G1-G3 are
decided before code, G4 is one sentence.

## Current state

- `install-check` checks tools only: `run_install_check` (`install_check.py:62-78`) walks `REQUIRED_TOOLS`,
  compares versions and answers `CF607`; no skill is read, no product path is named.
- `start` checks the Blueprint, the Claude pin, login, the sync, the grade, the runtime and the app env
  (`start_factory_usecase.py:118-145`), then launches Agents (`:152-155`). No skill is read.
- Role skills name BMAD skills in prose, e.g. `` `bmad-build-auto` `` (`skills/factory-dev/SKILL.md:66`),
  `` `bmad-spec` ``, `` `bmad-sprint-planning` ``, `` `bmad-correct-course` ``, `` `bmad-retrospective` ``,
  `` `bmad-deep-recon` ``, `` `bmad-build` ``. Nothing declares a fallback: `bmad-build-auto` → `bmad-build`
  exists only in the Story and SPEC text. `bmad-build-auto-result-*.md` (`factory-dev:76`) is a file name,
  not a skill.
- `installer/install.mjs:58-69` runs the tool check **before** any tree is copied (`:79-84`), and BMAD is
  never installed by the Factory. A check that refuses on a missing `bmad-*` there aborts every first
  install before the product has any skill.
- The 2026-12-03 product had `0` `bmad-*` in `.claude/skills` and `_bmad/` held `custom` only; the Dev
  answered `Unknown skill: bmad-build-auto` (D3).

## Gaps (flag, do not invent)

**G1 — no declarative "names / fallback" in a Role skill.** A scraper must guess: backticked
`bmad-[a-z0-9-]+` tokens, excluding file names such as `bmad-build-auto-result-*.md`, plus a hardcoded
fallback map — which breaks CAP-6's "a new named skill is covered without a code change"
(`stories.yaml:59-67`). Recommendation: one frontmatter line per Role skill, `requires-skills:
bmad-build-auto (fallback bmad-build), bmad-spec`, and the check reads that line; one sentence in
`05-claude-code-integration/README.md` naming it. Contract-ish (the Role skill template); **correct-course
before code**. Without it, the Story ships the scraper and the fallback map in
`shared/domain/rules/skill_check.py`, and the capability's "reads the Role skills" is only half met — the
leader picks.

**G2 — no error code for a missing installed skill.** `CF607` is a tool version (`error-codes.md:55`),
`CF604` a setting or Blueprint part (`:52`). AC1 says "a `CF` code" without naming one, and FR-1's form is
one sentence with it. Recommendation: a new refused row `CF614 SKILL_MISSING` — "A skill a Role skill names
is missing; run the BMAD-METHOD install command for `<product>`" — the next free number after the pending
`CF613` (§9.2). Contract; **correct-course before code**.

**G3 — the installer would abort on a missing BMAD.** `install.mjs:58-69` calls the check before copying and
before BMAD exists. Recommendation: the installer runs `celestia install-check --tools-only`; the User's
`celestia install-check` and `start` run the full check. Tier detail: one CLI flag, no new contract.

**G4 — the install command text is unwritten.** AC3 requires the sentence to name "the BMAD-METHOD 6.12.4
install command"; no file in this repo holds that string. Recommendation: `npx bmad-method@6.12.4 install`
with the product path as its working directory, pinned by a test; confirm the exact invocation with the
leader, since the tools win over any doc.

## Files

| File | Change |
| --- | --- |
| `shared/domain/rules/skill_check.py` | New pure rule: `named_skills(text) -> tuple[SkillNeed, ...]` (from the frontmatter line, G1), `missing_skills(needs, exists) -> tuple[SkillNeed, ...]` (the named skill, else its fallback), `skill_lines(needs, exists)` for AC4. |
| `shared/transports/cli/install_check.py` | `run_install_check` also reads `<product>/.claude/skills/factory-*/SKILL.md`, and on a miss answers the G2 code with one sentence naming the skill, the fallback and the product path; `--tools-only` skips it (G3). |
| `modules/control/usecases/start_factory_usecase.py` | The same check before `_launch_shared_agents` (`:152`), refusing with the same code; a pass prints one line per skill group in the headline. |
| `apps/cli_app.py` | `install-check [--tools-only]`; the default is the full check. |
| `skills/factory-*/SKILL.md` | The `requires-skills` frontmatter line (G1), one per Role that names a BMAD skill. |
| `installer/install.mjs` | Pass `--tools-only` at `:268`'s runner. |
| Tests | `test_install_check.py`, `test_start_factory_usecase.py`, new `test_skill_check.py`, `installer/test_install.mjs` (the mock's argv). |

No new dependency; the Factory installs nothing.

## First failing test

`runtime/celestia/shared/transports/cli/test_install_check.py`:

`test_should_refuse_naming_the_missing_skill_the_product_path_and_the_bmad_command_when_a_role_skill_names_an_absent_skill`

Arrange: a `tmp_path` product holding `.claude/skills/factory-dev/SKILL.md` with the `requires-skills` line
naming `bmad-build-auto`, and no `.claude/skills/bmad-build-auto/`; the tool probe answers every tool
present. Act: `response, text = run_install_check(...)`. Assert: `response.status is Status.REFUSED`, its
code is the G2 code, the message names `bmad-build-auto`, the product path and the BMAD command, and the
text has one line for the group. It fails today at `install_check.py:62-78` (tools only).

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 `install-check` exits 3 with a `CF` code and one sentence naming the skill and the product path | first test; the exit code is asserted through `apps/test_cli_app.py` |
| 2 the named fallback is also missing → both are named, before any Agent starts | `test_should_name_both_skills_when_the_named_skill_and_its_fallback_are_absent` in `test_skill_check.py`; `test_should_refuse_before_any_agent_launches_when_a_skill_is_missing` in `test_start_factory_usecase.py` (assert no `LaunchSessionCommand`) |
| 3 the sentence names the BMAD-METHOD 6.12.4 install command; the Factory installs nothing | the first test's message assertion; a test that no process is spawned beyond the version probes (the fake `run` records nothing else) |
| 4 both exist → one line per checked skill group | `test_should_print_one_line_per_skill_group_when_every_named_skill_exists` |

## Behaviour

- **Read.** For each `factory-*` skill in the product, the `requires-skills` line. A need is satisfied when
  `<product>/.claude/skills/<name>/SKILL.md` exists; otherwise its declared fallback is tried; otherwise the
  need is missing.
- **Refuse.** One sentence: the skill, its fallback if any, the product path, and the BMAD command. The
  message names every missing need in the same sentence, so a first run hears all of them once.
- **Pass.** One line per skill group: `<factory-role>: <skill> ok` or `<factory-role>: <skill> (fallback
  <name>) ok`; the headline counts the groups.
- **Install nothing.** No `npm`, `npx` or file write; a test asserts the refusal path runs no process.

## Risks

- **The installer test.** `installer/test_install.mjs` mocks `spawnSync` and asserts the argv; adding
  `--tools-only` changes one expectation, and the mock must still answer the tool check. Update both in one
  commit.
- **The fallback parse.** A need with no fallback and a missing skill must name that skill only, never a
  guessed one; a frontmatter line that does not parse is a refusal of its own (say which in the Story
  record), not a silent pass.
- **A product without Role skills.** A half-installed product has no `factory-*` file; the check must not
  pass by reading nothing. Treat "no Role skill found" as a missing Factory install, with its own sentence.
- **`.claude/skills` vs `_bmad/`.** BMAD 6.12.4 writes both; the check reads `.claude/skills/<name>`, the
  path the `Skill` tool resolves, and never `_bmad/` (the 2026-12-03 evidence had `_bmad/custom` only).

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: the honest case is a product with `bmad-build-auto` removed, where `celestia install-check` and
`celestia start` both refuse before a pane opens, on `factory-lab`. BLOCKED until a court exists; the
product's report is never the observation.
