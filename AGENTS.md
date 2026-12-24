<!-- bmad:context -->
<!-- Verified 2026-10-30 against f706916. Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## celestia-factory

Celestia Factory: an AI software factory that turns a BMAD-METHOD Blueprint into reviewed, merged code. Decided stack: Python 3.14 run with `uv`, Node 26 for the installer only, BMAD-METHOD 6.12.4, Claude Code pinned at 2.1.308. Planning lives in `.ai-aftifacts/planning-artifacts/`; the build plan is `epics.md` there.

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

- Test: `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` from the repo root. Config in `pyproject.toml`; Python 3.14 from `.python-version`.
- Installer test: `node --test "installer/**/test_*.mjs"` from the repo root.
- Format and lint: `uv run --no-project --with ruff==0.17.3 ruff format --check`, then `uv run --no-project --with ruff==0.17.3 ruff check`.
- Apps run as `uv run --no-project runtime/celestia/apps/<app>.py` with PEP 723 inline dependencies. Example: `uv run --no-project runtime/celestia/apps/cli_app.py install-check`.
- Design package checks: run from the `designs/` folder, commands in `designs/tools/README.md`.

## Conventions that differ from defaults

- Factory code follows the design package and Python defaults. From `.knowledge-base/` use only `technical/application-design/clean-architecture-nestjs.md`, for its layers and dependency rules (D18). Ignore the NestJS and TypeScript standards in `.knowledge-base/technical/standards/` (jest, NestJS Logger, `-300xxx` codes); Factory error codes are `CF<NNN>`.
- Keep the folder name `.ai-aftifacts` exactly as spelled; every link uses it.
- In `designs/02-factory-records/` and `designs/03-ingress-api/`, edit only the source files (`_catalog.json`, `P_*.schema.json`, `_api.json`), then re-run `tools/render_records.py` or `tools/render_api.py`; never hand-edit the generated files.

## Known pitfalls

- Agents have applied the NestJS/TypeScript standards to this repo's work; check the Conventions rule above before following anything under `.knowledge-base/technical/standards/`.

<!-- /bmad:context -->

# Agent guidelines

The block above holds the project facts and the Policy. The sections below say how to work.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:

- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.
- MVP first. A rule tagged `[POST-MVP]` is not built (see Policy); build its named MVP stand-in.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:

- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:

- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

**Artifacts hold latest state, not history.** Specs, plans, and source record what the system
_is_ — never progress notes, status updates, change logs, or decision narration. History lives in
git. Exception: decision registers (`AD-n` in the spine, `D-n` in `designs/README.md`) and the
intent `memlog.md` exist to record decisions; keep their format.

**Comments explain a non-obvious why.** No obvious comments. No provenance, no ticket numbers, no
"changed from X" notes. A tuned constant is the exception worth documenting: state the mechanism
and the measurement that justified the value, because the next reader will otherwise retune it
blind. The same rule applies to Python docstrings.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:

- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"
- "Build Story N.M" → "Each acceptance criterion in `epics.md` has a test, and every test passes"

For multi-step tasks, state a brief plan:

```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## 5. Communication

**Scope: this section governs chat replies AND every document you write.** Code follows section 9,
not this section.

| Output                                                                    | Style                                                       |
| ------------------------------------------------------------------------- | ----------------------------------------------------------- |
| Chat replies, reports, plans, option lists                                | Caveman + ASD-STE100                                        |
| Docs: specs, story files, implementation records, README, knowledge-base  | Caveman + ASD-STE100                                        |
| Code, code comments, docstrings                                           | Section 9 and the design package (`designs/01-project-structure/`) |
| Commit messages, PR descriptions                                          | Conventional Commits, normal prose                          |

### Plain English

**Write for a reader fluent in the domain, not a native English speaker.** Difficulty should come from the problem, never from the wording.

- **Report and write documents in ASD-STE100 Simplified Technical English.** Approved plain words, active voice, and one instruction or idea per sentence. Small words, short sentences, short paragraphs. If a big word is unavoidable, explain it right after. This forbids idioms, figurative language, hedges, and rare vocabulary — say the literal thing.
- **Technical content is never simplified.** API names, code, error strings, `file:line`, and standard acronyms (HTTP, JSON, CI) stay verbatim. Simpler English never means a dropped caveat or a vaguer claim.
- A term of art with no plain equivalent: use it, define it once in a short clause.
- Use the PRD Glossary terms (Story, Lab, Review Cycle, Escalation …) exactly. No synonyms.

The rules in this section are the complete reporting style. There is no separate style file.

### Caveman concise

Respond terse like smart caveman. All technical substance stay. Only fluff die.

- Drop: articles (a/an/the), filler (just/really/basically), pleasantries, hedging.
- Fragments OK. Short synonyms. Technical terms exact. Code unchanged.
- Pattern: `[thing] [action] [reason]. [next step].`
- Not: "Sure! I'd be happy to help you with that."
- Yes: "Bug in auth middleware. Fix:"

Switch level: `/caveman lite|full|ultra`. Stop: "stop caveman" or "normal mode".

Auto-clarity: drop caveman for security warnings, irreversible actions, or when the user is confused. Resume after.

**Documents get caveman too**, with two limits that keep them usable months later:

- Headings, tables, lists, links, code fences, and required field names keep their normal form.
- Do not drop a word if that makes the sentence ambiguous. Clarity beats brevity in a document.

### Code style is not caveman

Code is written for the standards, never compressed:

- Follow section 9 and the design package. Python defaults (PEP 8 names, type hints) fill any gap.
- Identifiers stay full words. No invented short forms.
- Code comments and docstrings follow section 3, in normal prose.
- Commit messages and PR descriptions stay normal prose.

### Show real code, not descriptions

**The reader has not read this source.** Assume they can read code fluently but have never opened the file you are discussing.

- When you name code, give `file:line` and quote the line. A bare symbol name costs the reader a lookup.
- Show the real value, before and after. A 5-line trace beats a 5-sentence description.
- Describing code in prose when you could quote it is the mistake.

## 6. Project Operating Model

- The Policy block above applies to all work.
- Work on a branch, never directly on `main`. Branch names: `<type>/<short-slug>`, where `<type>` is a Conventional Commits type (`feat`, `fix`, `docs`, `chore`).
- Before substantive work:
  1. Read the Story and its acceptance criteria in `.ai-aftifacts/planning-artifacts/epics.md`.
  2. Read every `AD-n` the Story cites in `ARCHITECTURE-SPINE.md`, and every `FR-n` in the PRD when the AD is not enough.
  3. Read `designs/README.md` (the naming canon), then the design folder the Story touches.
  4. Read `.knowledge-base/technical/application-design/clean-architecture-nestjs.md` for layers and dependency rules only (D18).
  5. Read `research/` under the architecture folder only when you need the _evidence_ behind a decision.
  6. Load skills applicable to the task and technology (see section 13).
- BMAD writes generated artifacts to `.ai-aftifacts/` (spelled this way on purpose). Planning artifacts go to
  `.ai-aftifacts/planning-artifacts/`, implementation records to
  `.ai-aftifacts/implementation-artifacts/`.
- Design conflicts with code or requirements → stop, cite evidence, propose correction with `bmad-correct-course`, and
  get agreement. Never silently diverge.
- Never auto commit without approval from the user.
- Never include a `Co-Authored-By` trailer in a commit message.

## 7. Brainstorm

**Understand problem before designing solution.**

- Inspect existing project context before proposing changes.
- Establish intent, users, constraints, assumptions, and measurable success criteria.
- Ask focused questions when ambiguity could change the result.
- Present 2-3 viable approaches with trade-offs and a recommendation.
- Prefer smallest solution that satisfies current need.
- Get agreement on direction before architecture or implementation. Simple task may need only short design, but still needs explicit shared understanding.

## 8. Architect

**Design against intended contracts and actual code.**

- Treat the PRD, the spine, the design package (`designs/`), diagrams, and `epics.md` as intended-system contract.
- Compare intended contract with current implementation before deciding.
- For structural code questions, read the current source before deciding. Do not rely on memory of a previous branch.
- Define module boundaries, interfaces, data flow, failure behavior, migration impact, security concerns, and test strategy.
- Follow `designs/01-project-structure/`: Clean Architecture + Modular in plain Python (D18). One composition root per process in `apps/`, constructor injection, no DI framework. `shared/domain/` imports the standard library only. Only `shared/transports/` and `shared/api/impl/` import third-party code.
- Record decisions and trade-offs. Make design implementation-ready: no hidden choices left for developer.

## 9. Develop

### Testing standards

- **Test naming:** `test_should_<expected_outcome>_when_<condition>`.
- **Test structure:** every body divided by `# Arrange`, `# Act`, `# Assert`, in that order. A phase that would be empty → hoist inputs into named variables so the phase is real. Raising call → Act assigns a callable (`act = lambda: target.run(request)`), Assert checks that calling it raises the expected error.
- **Conventions:** the system under test is named `target`; mocks are `mock_<name>`.
- **Tests live beside their subject** as `test_<name>.py` (design package). End-to-end tests go in `tests/e2e/` and run against a scratch repo; smoke tests go in `tests/smoke/`.
- **Pure rules get fixture-driven unit tests.** `shared/domain/rules/` (grades, risk flags, guards) is pure, so test it with table fixtures. Keep captured hook and status-line inputs redacted.
- Fake every outside call (`gh`, `git`, `claude`, `tmux`, keychain) through its `shared/domain/apis/` interface in unit tests.
- Runs against the User's real GitHub repo, real keychain, or the User's own tmux and iTerm2 session are the User's job, never the agent's. `celestia smoke-test` on a new Claude Code version is the User's call. A UAT may use a scratch home and the Factory's private tmux server (`-L celestia`); it never touches the User's product repo, keychain or attached view.

### UAT

Every Story ends with a user acceptance test when the harness can run one. The convention is the `manual-testing` skill.

- **Where:** `tests/uat/test-plan.md` and `tests/uat/testcases/TC-<story>-<nn>-<slug>.md`.
- **Format:** Given/When/Then, one scenario per case. Every `**Given**`/`**When**`/`**Then**`/`**And**` line ends with two spaces. Each case carries priority, design ref, preconditions, cleanup, and commands that use `$PROJECT_ROOT` and `$RUN_DIR`, never a machine path.
- **When written:** in the Story's build, from its acceptance criteria and the design package.
- **When run:** at the end of the Story, after the four commands below pass.
- **Harness gate first.** State whether the agent can drive the product and observe the real result. When it cannot, write the case anyway and mark it BLOCKED with the missing harness, so the User can run it. Never count the product's own report as the observation.
- **Runs:** one folder per run, `tests/uat/run/<date>-<nn>/`, with `evidence/`. Keep earlier runs.
- **Failures:** a failed case keeps its state for investigation, then the main agent cleans it up.
- **Result:** record it in the Story spec's `## Verification` — case id, PASS/FAIL/BLOCKED, run folder.
- **Skip:** a Story with no user-visible behaviour needs no UAT; say so in its spec.
- **Run every UAT on the VM (section 15).** Start the VM, run the cases there, stop the VM before the run summary. The host is not the test bed.

#### UAT harness facts, measured on `factory-lab`

Each row below cost a run to learn. Check the list before writing a case.

| Fact | What the case does instead |
| --- | --- |
| A pane capture scrolls. A long question left the PO's pane within nine minutes, so a capture taken later held no question and the case failed while the behaviour was correct. | Read the Agent's own words from its transcript: `$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl`, with `registry/sessions.json` mapping `agent_id` to `session_id`. Keep the pane capture as evidence beside it, never as the pass condition. |
| A court plans only when the product has no approved plan. With one on `staging`, the PO correctly answers that there is nothing to plan. | Reset `staging` to the commit before the last Plan PR merged (`PRE_PLAN`), re-apply the skill under test on top, force-push, fetch. That reset is the case's Given. |
| An empty commit cannot prove a moved-head refusal: a change inside one approved unit merges on the verdict by design (AD-16) and consults no record. | Move the head with a commit that leaves the unit — add another work unit or a Story of another unit — then ask at the new head. |
| A head that moved by the runner's own `approved_by:` commit is not a moved head; the merge at the recorded head was correct. | Read `git log` on the branch before calling a merged head a defect. |
| A court reset must keep `$FACTORY_HOME/registry/runtime.json`; `celestia start` reloads the launchd job only when the running runner answers another tree. | Remove the state worktree and its branch, keep the record. |
| `tests/uat/run/` exists only in the guest, so a host `rsync --delete` destroys a run that was not copied out. | Copy the run folder to the host before any sync, and exclude `tests/uat/run/` from a host-to-guest sync. |
| A runtime deploy copies `celestia/` and `VERSION` only. A tracked `.pyc` under `.factory-runtime` dirtied the PO's worktree in the middle of a plan. | Deploy with `--exclude __pycache__ --exclude '*.pyc'`; never copy `runtime/config/`. |
| An SSH `claude auth status` answers `loggedIn: false` on the guest by design: the login keychain is locked to the SSH process, while the court's Agents read the GUI session's keychain through the launchd runner. | Test the court, not the SSH shell. `claude -p` failing over SSH says nothing about a run. |
| Every Agent turn answering `Your organization has disabled Claude subscription access for Claude Code` is an environment fault, not a Story result. | Stop the case `NOT RUN`, quote the line, and tell the User. |
| `tmux send-keys` without `-l` cannot type a line into an Agent's pane. | Send the text with `-l`, then a separate `Enter`. |
| `celestia pr open` caps `summary` at 600 characters, and a refused request needs a new `request_id` on the retry. | Keep the read-back short, or expect one recovery round in the transcript. |
| The VM checkout lags GitHub; a case that assumes the guest has the latest `main` reads stale code. | Run `git fetch` and check the guest SHA before the case. |
| `celestia stop` boots the launchd runner job out; the next `start` reloads it, and one start can be needed to load a new deploy. | Start again after a deploy before asserting the new runtime; keep `$FACTORY_HOME/registry/runtime.json`. |
| A Claude Code credential is shared through the macOS keychain: a fresh `CLAUDE_CONFIG_DIR` under the real `HOME` is still logged in after any earlier login. | For a logged-out live run, use a fake `HOME` with an empty keychain folder. |
| Browser Claude Code sign-in can show a code to copy or send the code itself and show none. | `celestia login --clipboard` covers both: watch the clipboard, and poll `control.login status` every 5 s; the helper stops when status is `verified`. |

**Detail:**

- `designs/01-project-structure/README.md` — source tree, test location, dependency rules
- `designs/01-project-structure/error-codes.md` — `CF<NNN>` codes and the response shape
- `skill(name="manual-testing")`

### Commands

Run these after any implementation or bug fix, in this order:

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

## 10. Smell Check

**Twelve guide words. Run them on your own diff before you say done.**

Fowler's smells (_Refactoring_, 1999). You already know each one and its
refactoring. The value is the checklist, not the definition: without names, a
diff "looks fine"; with names, you find the shape.

Shotgun Surgery · Feature Envy · Data Clumps · Long Method · Divergent Change ·
Duplicated Code · Large Class · Long Parameter List · Primitive Obsession ·
Message Chains · Dead Code · Speculative Generality

### Rules of use

- **When.** After tests pass, before the completion report. Also when reading
  unfamiliar code, to judge whether a change is safe.
- **How.** Read your own diff, one pass per smell. Answer yes or no.
- **A yes is a question, not a verdict.** Some are correct on purpose. An
  undefended yes is a defect.
- **Named, not vague.** Report the smell name, `file:line`, and the quoted line.
  "Feature Envy at `story_controller.py:42`" is actionable. "Could be cleaner" is not.
- **Scope stays surgical.** Section 3 wins. Fix smells your diff created. Name
  pre-existing smells in the report; do not fix them unasked.
- **Owner rules beat Fowler.** On conflict, the design package and the guide's
  layer rules (D18) win. Three that already decide cases here: models are
  classes, with value objects in `shared/domain/types/` (Data Clumps, Primitive
  Obsession), delete do not deprecate (Dead Code), no abstraction for a single
  caller (Speculative Generality).
- **Report what you found.** List the smells you fixed, and any you accepted
  with the reason.

## 11. Critical Guardrails

### Verification

- Verification must be able to falsify the completion claim.
- Test exact reported failure mode, not convenient proxy metric.
- Inspect actual artifact: code diff, logs, emitted record in `.factory/`, hook stdout, CLI output, or persisted file as applicable.
- Treat another agent's “done” report as hypothesis. Re-run or re-inspect material result independently.
- State what was verified and what remains unverified.

### Git Safety

- Never commit, merge, rebase, reset, or push directly to `main`, `master`, `develop`, `dev`, `stage`, `staging`, `release`, `test`, `uat`, `prod`, or `production` without explicit confirmation naming that branch and operation.
- Commit messages and pull requests contain no AI attribution or `Co-Authored-By` trailer.
- Use Conventional Commits.

## 12. Repo Structure

The repo holds the planning artifacts and the Factory code tree. Story 1.1 created the tree; later Stories fill it.

```
.ai-aftifacts/
  planning-artifacts/
    intent/ai-software-factory/   Business intent, FR/NFR, memlog, intent diagrams
    prds/prd-celestia-factory-*/  PRD (FR-n, NFR-n, SM-n) and addendum
    architecture/architecture-celestia-factory-*/
      ARCHITECTURE-SPINE.md         AD-1 … AD-24. Wins over the PRD
      designs/                      Design package. README.md is the naming canon (D1 … D28)
      research/                     Evidence (R-numbers) behind the ADs
    epics.md                      Build plan: Epics, Stories, acceptance criteria
  implementation-artifacts/       Per-story records. Created by BMAD at build time
_bmad/                          BMAD 6.12.4 install. Overrides only in _bmad/custom/
_input/                         Verbatim sources (videos, BMAD screenshots). Read only
.agents/skills/                 Portable skills, from installers
.claude/skills/                 BMAD and portable skills for Claude Code
.knowledge-base/                Team guide. Only the application-design guide applies (section 14)
docs/assets/                    README images
skills-lock.json                Pinned external skill sources and hashes
AGENTS.md                       This file — agent guidelines
README.md                       Project overview
```

Code tree. Source: `designs/01-project-structure/README.md` (tree, Processes, Module map) and `modules.md`. Folders marked *planned* do not exist yet; the Story named in `epics.md` creates them.

```
package.json                     npm package celestia-factory; bin → installer (Story 1.2)
installer/                       Node: npx celestia-factory install; runs install-check, copies files; presets/<stack>/
pyproject.toml, .python-version  pytest and ruff config; Python 3.14
runtime/                         → <product>/.factory-runtime/ (Protected)
  VERSION
  celestia/                      The one Python package. Clean Architecture + Modular (D18)
    modules/<module>/            Business modules. One folder each:
      usecases/                    one class per use case; __init__.py exports USE_CASES
      commands/handlers/           commands this module handles; __init__.py exports COMMAND_HANDLERS
      events/handlers/             in-process events; __init__.py exports EVENT_HANDLERS
      models/{requests,responses,presenters}/
      <module>_controller.py       ONE controller: every transport entry of the module
      <module>_module.py           registration of controller and lists
      Runner modules: control, sessions, clocks, metering, delivery, publishing, observing,
                      memory, knowledge, talk, help, story, github_writes, reading
      Hook module:    guarding
    shared/
      domain/                    Standard library only: no subprocess, HTTP or file I/O (import test guards it)
        entities/                Story, Run, Session, Lab, HelpRequest, Escalation, Verdict, Grade, Record
        types/                   Value objects: AgentId, StoryId, Sha, RequestId, Version, …
        rules/                   Pure decisions: pr_grade, risk_flags, can_claim, protected_path, tool_check, …
        repositories/            Repository interfaces (records, snapshots, registry, transcripts)
        apis/                    Outside-call interfaces (GitHub, git, claude, tmux, macOS, runner, …)
        enums/
        constants/               Fixed timings and caps (timings.py), tool minimums (tools.py)
      common/{models/seedwork,utils}/   Result, Record, Command and Event bases
      bus/                       In-process CommandBus and EventBus
      config/                    Config schema and typed config service (Story 1.3)
      files/repositories/        JSONL and snapshot repository implementations (Story 1.4)
      api/impl/                  API implementations: github, git, claude, tmux, keychain, …
      transports/                Drivers into module controllers
        rpc/                       Unix-socket JSON-RPC 2.0 server (Story 1.6)
        timers/                    tick 5 s, loop 60 s, daily, token 55 min
        hooks/                     hook stdin JSON → controller → stdout JSON or exit code
        cli/                       celestia CLI commands; install_check.py today
      logger/
    utils/                       response.py (status, code, message, data), error_codes.py (CF<NNN>)
    apps/                        One composition root per process
      cli_app.py                   celestia CLI (install-check today); thin client of the runner socket
      runner_app.py                runner under launchd
      hook_app.py                  Claude Code hooks
      statusline_app.py            status-line meter
  settings/                      --settings templates per Role
  sandbox/                       [POST-MVP] sandbox profiles; empty in the MVP
  config/                        Defaults: factory.toml, profiles/, term-sets/; quality.toml comes from a preset
skills/                          → <product>/.claude/skills/: factory + 7 factory-<role> skills
bmad-custom/                     → <product>/_bmad/custom/: BMAD overrides, installed per product
workflows/                       → <product>/.github/workflows/: factory-quality.yml (planned)
tests/e2e/                       End-to-end tests against a scratch repo (planned)
tests/smoke/                     Wake, guard and upgrade smoke tests (planned)
```

Unit tests sit beside their subject as `test_<name>.py`. Runtime layout on the User's Mac (`~/.celestia/<repo>/`): `designs/01-project-structure/README.md` "Layout on the User's Mac".

## 13. Skill Catalog

Load the required skill BEFORE you start the task, not after.

### By task type

| Task type                                                       | Required skill                                      |
| --------------------------------------------------------------- | --------------------------------------------------- |
| Implement any feature or bugfix                                 | `bmad-build`                                        |
| Debug a bug, test failure, or odd runtime behavior              | `bmad-build` + `ultrathink-protocol`                |
| A fix failed twice, or the cause is still unknown               | `ultrathink-protocol` (verify cause before any fix) |
| New feature or behavior change                                  | `bmad-brainstorming` (before design)                |
| Turn an idea or notes into a spec                               | `bmad-spec`                                         |
| Design architecture across parts of a system                    | `bmad-architecture`                                 |
| Change or review the design package (`designs/`)                | `architecture-design`                               |
| Change the PRD, spine, designs, or epics during build           | `bmad-correct-course`                               |
| Start implementation, or show sprint status                     | `bmad-sprint-planning`                              |
| Execute an implementation plan                                  | `bmad-build` or `bmad-build-auto` (unattended)      |
| Investigate an external system                                  | `bmad-deep-recon`                                   |
| Claim work complete / fixed / passing                           | `bmad-review`                                       |
| Pre-merge or major-feature review                               | `bmad-code-review`                                  |
| Walk the user through a change for human review                 | `bmad-walkthrough`                                  |
| Close an Epic                                                   | `bmad-retrospective`                                |

### By technology

| Task type                                                   | Required skill   |
| ----------------------------------------------------------- | ---------------- |
| Plan, write, or run manual tests                            | `manual-testing` |
| Automate a browser                                          | `playwright-cli` |
| Library, CLI or API docs (`gh`, Claude Code, tmux, uv, BMAD) | `context7-mcp`   |

Do not load `typescript-clean-code`, `typescript-unit-testing` or `typescript-e2e-testing`: the Factory is Python.
Every other BMAD skill is installed but not catalogued here. Invoke one by name only when the
user names it.

## 14. Reference Catalog

### Design package

Paths are under `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/`.

| Document                                         | Covers                                                        |
| ------------------------------------------------ | ------------------------------------------------------------- |
| `README.md`                                      | Naming canon: ids, endpoints, record catalog, API list, status transitions, D1 … D28 |
| `01-project-structure/README.md`                 | Source tree, layers, dependency rules, processes              |
| `01-project-structure/modules.md`                | Each module: controller entries, use cases, commands, records |
| `01-project-structure/shared-domain.md`          | Entities, value objects, rules, repository and API interfaces |
| `01-project-structure/error-codes.md`            | `CF<NNN>` codes and the response shape                        |
| `01-project-structure/configuration.md`          | Config files, keys, environment variables, tuned numbers      |
| `02-factory-records/` … `09-story-pipeline/`     | Records, ingress and egress contracts, Claude Code hooks, data model, sequences |
| `tools/README.md`                                | Design checks and renderers                                   |

### Knowledge base

| Document                                                                                               | Use                                       |
| ------------------------------------------------------------------------------------------------------ | ----------------------------------------- |
| [clean-architecture-nestjs](.knowledge-base/technical/application-design/clean-architecture-nestjs.md) | Layers and dependency rules only (D18). NestJS mechanics are replaced as `01-project-structure/README.md` "Delta vs the guide" says |

Everything under `.knowledge-base/technical/standards/` is written for NestJS and TypeScript. Do not follow it here.

## 15. Test VM: tart-box and cua-mcp

Every UAT run happens on the Tart VM. A case needs a real macOS desktop for some of it: keyboard
input, a TCC prompt, a window that a screen-reading tool can see. Run the whole plan in one guest,
never on the User's Mac and never on a Linux container. A run on the host is not valid evidence.

### Lifecycle: the rule

- The agent starts the VM before a UAT run: `tart-box start`.
- The agent stops the VM when the run ends, PASS, FAIL or BLOCKED: `tart-box stop`.
- Do not leave the VM running after a test run. Do not start it at login or on a schedule.
  `tart-box start` and `tart-box stop` are the only VM switches.
- Write the result only after `tart-box status` says `tart-box: factory-lab is off`.
- Enable the `cua-vm` tools once per agent session, not per VM run: `tart-box start-mcp`. Toggling them
  mid-session replaces the tool list and drops the prompt cache. Disable them with
  `tart-box stop-mcp` when the session ends.
- `tart-box stop` does not touch the client config or the host relay. The tools stay listed while the
  VM is off, and a call then answers `cua-vm: guest is not reachable`.
- A run that passed on the host before 2026-11-03 stays as history in `tests/uat/test-plan.md`. It is
  not repeated on the host, and a new case is not accepted from a host run.

### Commands

`~/bin/tart-box` wraps Tart. Every command acts on `factory-lab` unless `TART_BOX_VM` says otherwise.

| Command | Effect |
| --- | --- |
| `tart-box start` | Boot headless, wait for SSH, wake the guest bridge and wait for it. |
| `tart-box gui` | Boot with the VM window, for a click on the guest. |
| `tart-box vnc` | Boot with Screen Sharing, for a macOS permission dialog. |
| `tart-box stop` | Shut the guest down. Client config and the host relay stay up. |
| `tart-box status` | Run state, relay state, guest bridge state, and the Tart list. Check this first and last. |
| `tart-box ssh` | Shell into the guest as `admin`; the key does the login. |
| `tart-box ip` | Print the guest IP. |
| `tart-box logs` | Tail the run log at `~/.tart-box/factory-lab.log`. |
| `tart-box start-mcp` | Start the host relay, then enable `cua-vm` in the global OpenCode config and Claude Code user config. Works with the VM off. |
| `tart-box stop-mcp` | Disable `cua-vm` in both clients and stop the host relay. |
| `tart-box delete` | Remove the VM and its disk. Needs the VM stopped. |

The guest is `192.168.64.50` (static). SSH key `~/.ssh/factory_lab`, known hosts
`~/.tart-box/known_hosts`. Guest account `admin`; log in by key, so no password sits in this repo.

`tart-box status` reads its own pid file at `~/.tart-box/factory-lab.pid`. A VM started another way
shows `tart-box: factory-lab is off` while `tart list` says `running`. Read both lines, and trust
`tart list`. `tart-box stop` still stops that VM.

### The MCP bridge (cua-mcp)

- Client endpoint: `http://127.0.0.1:8011/mcp`, served by the host relay `~/bin/tart-box-relay`. Port
  from `TART_BOX_MCP_PORT`; default `8011`.
- Wired in `~/.config/opencode/opencode.json` and in Claude Code user scope as the server `cua-vm`
  (type `remote`); no project config defines it. Call its tools through `execute` under
  `tools["cua-vm"]`.
- The relay answers `initialize` and `tools/list` from the snapshot in
  `~/.tart-box/factory-lab-tools.json`, and forwards `tools/call` to the guest bridge. It resolves the
  guest per call with `tart ip factory-lab --resolver arp`, so a network change needs no config edit.
- cua-driver and the guest bridge run **inside the guest**, never on the host. The guest LaunchAgent is
  `dev.tart-box.mcp-proxy`; its log is `~/Library/Logs/tart-box-mcp.log` in the guest. Only the relay
  runs on the host, and it binds `127.0.0.1`.
- The snapshot is refreshed when `tart-box start-mcp` runs while the guest is up. A cua-driver upgrade
  therefore appears at the next `start-mcp`, never mid-session.
- `tart-box status` prints the relay and the guest bridge separately. Relay on with `guest bridge off`
  is correct while the VM is stopped.
- `cua-driver` 0.38.0 sits in the guest with its TCC grants already written into the guest `TCC.db`.
  The guest ships with SIP disabled, which is why that write is possible.
- Start narrow: `list_windows({app:"Name"})` for `pid` and `window_id`, then `get_window_state` with a
  `query`. Act with `run_steps`; confirm at a checkpoint with `verify_state`.

### When to drive the desktop

`cua-vm` is a tool to reach for, not a step to perform. Use it when the case observes something a
pane capture, a record or a file cannot show:

| Observe with `cua-vm` | Observe without it |
| --- | --- |
| An iTerm2 window, tab or pane as the User sees it: title, split layout, colour, focus | tmux window and pane lists, pane text, argv, env |
| A macOS dialog: TCC prompt, keychain prompt, Finder, System Settings | Files, modes, keychain items read through the CLI |
| A rendered surface: status line, a window's drawn content, a click or a keystroke path | Records, JSON, exit codes, the CLI's printed answer |

- A visible screen needs `tart-box gui`; `tart-box start` boots headless and `cua-vm` then sees no
  window. Switch with `tart-box stop` then `tart-box gui`, and say which one the run used.
- The `cua-vm` tools stay listed while the VM is off, because the host relay answers `tools/list` from
  its snapshot. A call made before `tart-box start` answers `cua-vm: guest is not reachable`; that is
  a VM state problem, not a missing tool.
- Capture the screenshot into the run's `evidence/` folder and write one line saying what you saw and
  which recorded fact it matches. A screenshot nobody read is not evidence.
- When a case can be settled by tmux text, a record or a file, settle it there. Do not add a desktop
  step that proves nothing new.

### Inside the guest

| Thing | Value |
| --- | --- |
| Factory source checkout | `/Users/admin/celestia-factory` |
| Scratch product repo | `/Users/admin/uat/celestia-factory-test` |
| CLI shim | `~/.celestia/bmad-labs-celestia-factory-test/bin/celestia` |
| Toolchain | Homebrew, `uv` + Python 3.14, Node 26, `gh`, `tmux`, iTerm2, zsh + oh-my-zsh |
| Claude Code | 2.1.308 at `~/.celestia/tools/claude/2.1.308/claude` |
| Claude auth | `apiKeyHelper` with a VM-only LiteLLM key in the guest keychain item `factory-macos-vm-litellm`, account `claude` |
| GitHub App key | guest keychain item `celestia.bmad-labs-celestia-factory-test.app-key` |

Sync the host tree into the guest before a run:

```
rsync -a --delete \
  --exclude .git --exclude '.env*' --exclude .credentials --exclude _input --exclude __pycache__ \
  --exclude .pytest_cache --exclude .ruff_cache --exclude .factory-runtime \
  -e "ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts" \
  /Users/tannt/Work/GIT/Personal/Sources/celestia-factory/ \
  admin@192.168.64.50:/Users/admin/celestia-factory/
```

### Rules for a VM run

- **Secrets stay on the host.** Give the guest its own key; never copy the User's key, token or PEM
  into the guest, and never print one.
- **The guest `gh` login is interactive only.** `GH_TOKEN` sits in `~/.zshrc`, so a non-interactive
  SSH session has no login. The Factory uses the App token from the keychain, not that PAT.
- **The VM is a test bed, not a product repo.** No product-code edits, no Factory-repo commits and no
  pushes from the host because of a VM run. A guest commit goes to the scratch repo only.
- **Evidence is observed, not reported.** Copy the pane capture, record, log and meter file into
  `tests/uat/run/<date>-<nn>/evidence/`. The product's own report is not the observation.
- **Restore what you changed.** Put back a lowered threshold, a profile, or a config value before you
  stop the VM, and say so in the summary.
- **Wait on a fact, never a guess.** Poll with `tests/uat/harness/wait_until.sh <timeout> <interval> --
  <check>`: it returns the moment the condition is true, prints a heartbeat, and exits 1 on timeout. A
  bare `sleep` either wastes the wait or reads a half-written state, and a command left blocking in the
  foreground reads to the User as a hang.

### Known limits

- A battery case cannot run in a VM: the guest has no battery. Mark it BLOCKED.
- Sleep is not available: `pmset sleepnow` is refused in the guest, and `tart suspend` comes back as a
  cold boot. Mark a sleep case BLOCKED.

## 16. Authoritative References

- [README](README.md) — project overview
- Build plan: `.ai-aftifacts/planning-artifacts/epics.md`
- Spine: `ARCHITECTURE-SPINE.md` in the architecture folder
- Naming canon: `designs/README.md` in the same folder
- BMAD config: `_bmad/config.toml`, `_bmad/bmm/config.yaml`; overrides in `_bmad/custom/`

**Precedence when documents disagree:** the spine wins over the PRD. `designs/README.md` wins over
any design subfolder. Code that disagrees with the design is a finding: verify, then fix the code
or propose a design correction with `bmad-correct-course`. Installed tools (Claude Code 2.1.308,
BMAD 6.12.4, `gh`) win over any document about their behavior: verify, then propose a doc correction.
