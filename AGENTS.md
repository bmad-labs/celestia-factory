<!-- bmad:context -->
<!-- Verified 2026-10-30 against f706916. Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## celestia-factory

Celestia Factory: an AI software factory that turns a BMAD-METHOD Blueprint into reviewed, merged code. Planning is complete; no Factory code exists yet. Decided stack: Python 3.14 run with `uv`, Node 26 for the installer only, BMAD-METHOD 6.12.4, Claude Code pinned at 2.1.308. Planning lives in `.ai-aftifacts/planning-artifacts/`; the build plan is `epics.md` there.

## Policy

- Never commit, merge or push without the User's explicit approval in this session; show what goes in and ask first.
- Never edit the intent, PRD, architecture or design docs under `.ai-aftifacts/planning-artifacts/` during build; propose the change with `bmad-correct-course` for the User to approve. BMAD skills may update `epics.md` and `.ai-aftifacts/implementation-artifacts/`.
- Never hand-edit `_bmad/`, `.claude/skills/bmad-*`, `.agents/skills/` or `skills-lock.json`; they come from installers. Put BMAD overrides in `_bmad/custom/` only.
- Never edit `_input/`; it is verbatim source material, read it for context only.
- Never build a rule tagged `[POST-MVP]`; it is decided but out of the MVP. Build its named MVP stand-in instead.

## Where things are

- Stories and their acceptance criteria: `.ai-aftifacts/planning-artifacts/epics.md`; ACs cite `FR-n` (PRD) and `AD-n` (spine).
- Architecture decisions: `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md`. When the spine and the PRD disagree, follow the spine.
- Names, contracts and design decisions D1–D26: `designs/README.md` in that folder; it wins over any design subfolder. Error codes: `designs/01-project-structure/error-codes.md`.

## Running and verifying

- TODO: no build or test commands exist yet. Apps run as `uv run --no-project <runtime>/celestia/apps/<app>.py` with PEP 723 inline dependencies (design decision). Replace this line with the real test and lint commands once Story 1.1 lands.
- Design package checks: run from the `designs/` folder, commands in `designs/tools/README.md`.

## Conventions that differ from defaults

- Factory code follows the design package and Python defaults. From `.knowledge-base/` use only `technical/application-design/clean-architecture-nestjs.md`, for its layers and dependency rules (D18). Ignore the NestJS and TypeScript standards in `.knowledge-base/technical/standards/` (jest, NestJS Logger, `-300xxx` codes); Factory error codes are `CF<NNN>`.
- Keep the folder name `.ai-aftifacts` exactly as spelled; every link uses it.
- In `designs/02-factory-records/` and `designs/03-ingress-api/`, edit only the source files (`_catalog.json`, `P_*.schema.json`, `_api.json`), then re-run `tools/render_records.py` or `tools/render_api.py`; never hand-edit the generated files.

## Known pitfalls

- Agents have applied the NestJS/TypeScript standards to this repo's work; check the Conventions rule above before following anything under `.knowledge-base/technical/standards/`.

<!-- /bmad:context -->
