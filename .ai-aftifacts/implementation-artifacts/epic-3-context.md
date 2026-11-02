# Epic 3 Context: Hand over a Blueprint, get an approved plan on GitHub

<!-- Compiled from planning artifacts at commit 51f8040 (2026-11-03): `epics.md` Epic 3 (Stories 3.1–3.8),
     `sprint-status.yaml` (3.1–3.6 and 3.8 done, 3.7 backlog, retrospective optional), and the design
     package at that commit. Regenerate if the planning docs change. -->

## 1. Goal

The User points the Factory at a Blueprint and gets one plan back.
The PO Agent reads the Blueprint, says in plain words what it understood and what is missing.
It writes the plan in BMAD's own files, in one build order, and adds setup work first when the repo cannot run.
The User says "yes" once; the plan then lands on `staging` and shows on the GitHub Progress Board.
Nothing is built before that "yes", and the Blueprint never changes without a PR the User merges.

## 2. Glossary

| Term | Meaning |
| --- | --- |
| Blueprint | The User's BMAD-METHOD project plan: intent, PRD, architecture, technical design, and optionally a spec and Holdout Scenarios. |
| Work unit | The Factory's "Epic": a project-flow Epic (`epic-<N>`) or a quick-flow spec folder (`spec-<slug>`). Every Epic rule applies to both (`designs/README.md:40`). |
| Quick flow | BMAD `bmad-spec`: one `SPEC.md`, one `stories.yaml`, one story spec per Story. For a small, self-contained requirement. |
| Project flow | BMAD `bmad-create-epics-and-stories` plus `bmad-sprint-planning`: `epics.md`, `sprint-status.yaml`, one compiled epic context per Epic. For work that needs Epics. |
| Plan index | `factory-plan.yaml`: the one file that lists every work unit and every Story of both flows in one global build order. |
| Read-back | The plain-words opening of the Plan PR: what the PO understood, one list of gaps, and the "always review" areas the Blueprint names (FR-5). |
| Plan PR | The PO Agent's PR to `staging` that carries only Ticket Tree files. The runner merges it after the User's Decision Record. |
| Decision Record | The one approval that counts: the User's own words, recorded by the Agent that heard them, through `celestia decision record` (FR-18). |
| Ticket Tree | The planning files on `staging`: BMAD's own files plus `factory-plan.yaml`. The truth; the board only mirrors it. |
| Progress Board | The User's GitHub Projects v2 board. One issue per Story, added by the runner after each merged Plan PR. |
| Setup Story | A Story of kind `setup` that adds a missing readiness item (README, CI workflow, PR template, app start) or fills an empty stack setting. Its PR targets `main`. |
| Holdout Scenario | A hidden acceptance check the App Validator runs. Plain files under `holdouts/`; no other Role may read them (AD-10). |
| Drift | A planned Story whose Blueprint section changed after the plan was approved, detected by comparing `blueprint_refs` hashes (AD-19). |
| Plan PR globs | The only paths a Plan PR may touch (AD-23): `.ai-aftifacts/planning-artifacts/epics.md` (AD-23 writes it as `epics.md`; the file lives under `planning-artifacts/`), `.ai-aftifacts/specs/**`, `.ai-aftifacts/implementation-artifacts/{sprint-status.yaml,epic-*-context.md,factory-plan.yaml}`. |

## 3. Stories

### Story 3.1: One Factory plan index over both BMAD flows

**Outcome.** The Factory knows every work unit and every Story, in one order, whatever BMAD flow each uses. BMAD's own files keep BMAD's format.

**Testable statements.**
- `PlanRepository` reads `.ai-aftifacts/implementation-artifacts/factory-plan.yaml` on `staging` and validates it against `designs/06-data-modeling/factory-plan.schema.json` (`epics.md:1048-1050`).
- Each work unit has `flow` (`quick` or `project`), its BMAD path, a one-line reason, and `approved_by` when approved (`epics.md:1051`).
- Each Story has a Factory Story id (quick `<spec-slug>.<id>`, project `<epic>-<story>`), `depends_on`, `touches` globs, `blueprint_refs` (`{doc, anchor, sha256}`), `kind`, in one global order (`epics.md:1052`).
- A duplicate Story id, a `depends_on` naming no Story, or a dependency cycle fails validation and names the problem (`epics.md:1054-1055`; `CF610`, `01-project-structure/error-codes.md:53`).
- A Story id resolves to its BMAD story spec by flow: quick `spec-<slug>/stories/<id>-<slug>.md`, project the prefix `spec-<epic>-<story>-` (`epics.md:1057-1058`).
- `PlanRepository` never writes a BMAD file or a plan file (`epics.md:1058`; `shared-domain.md:110`).
- A `blueprint_refs` hash covers the section text from its heading to the next heading of the same or higher level, whitespace normalized; `anchor` is the heading's GitHub slug (`epics.md:1060-1061`; `shared-domain.md:63-76`; AD-19, `ARCHITECTURE-SPINE.md:489`).

**Produces.** `factory-plan.yaml` (PO Agent, by Plan PR). **Reads.** Both flows' BMAD files; no `.factory/` record of its own.

**Load.** `ARCHITECTURE-SPINE.md` → AD-6, AD-11, AD-19; `designs/README.md` → Identifiers, Record catalog; `designs/01-project-structure/shared-domain.md` → `PlanRepository` (`:110`), "Blueprint section hash" (`:63-76`); `designs/06-data-modeling/factory-plan.schema.json`, `factory-plan.example.yaml`, `_common.schema.json`.

**Refs.** FR-29, FR-4; AD-6, AD-11, AD-19; D6 (envelope), D7 (`CF<NNN>`).

**Must NOT.** Do not put Story status in `factory-plan.yaml` (`factory-plan.example.yaml:47`). Do not make BMAD read the index: `_bmad/custom/bmad-build-auto.toml` tells the build to ignore it (AD-6, `ARCHITECTURE-SPINE.md:234`). Do not let any Role but the PO write it (AD-11, `ARCHITECTURE-SPINE.md:336`).

### Story 3.2: PO plans a small requirement in the quick flow

**Outcome.** A small requirement becomes a `bmad-spec` folder with ordered Stories that BMAD tools can still open.

**Testable statements.**
- The PO picks the quick flow and writes `.ai-aftifacts/specs/spec-<slug>/SPEC.md` and `stories.yaml` per the `bmad-spec` stories schema, unattended, plus a `factory-plan.yaml` work unit with `flow: quick` and the reason (`epics.md:1072`).
- Each Story it writes has a problem statement, checkable acceptance criteria, its dependencies, and `blueprint_refs` (`epics.md:1075`).
- Stories whose `touches` globs overlap are ordered one after another (`epics.md:1076`; AD-20, `ARCHITECTURE-SPINE.md:501`).
- The `factory-po` skill writes only the AD-23 Plan PR globs in its own worktree; the merge-time `plan_pr_only` rule refuses another path (`epics.md:1079`; `CF412`, `shared-domain.md:57`). The Protected Files hook still allows a Ticket Tree write to any Role: Gap G13.

**Produces.** `SPEC.md`, `stories.yaml`, the story spec files, the quick work unit and its Stories in `factory-plan.yaml`. **Reads.** Blueprint terms, User Priorities.

**Load.** AD-6 table (`ARCHITECTURE-SPINE.md:212-221`); AD-23 Plan row (`:547`); `.claude/skills/bmad-spec/assets/stories-schema.md` → Fields, Validity rules; `designs/01-project-structure/modules.md` → `github_writes`, `help`; `06-data-modeling/README.md` → "BMAD files" (`:43-58`).

**Refs.** FR-4, FR-29; AD-6, AD-9, AD-23; D19 (Role command list).

**Must NOT.** Never give a Story a `status` in `stories.yaml`: rule 3 says "No `status` field, ever" (`stories-schema.md:20`). Do not write outside the Plan PR globs, and do not touch `holdouts/` from the quick plan.

### Story 3.3: PO plans a large requirement in the project flow

**Outcome.** A larger requirement becomes BMAD Epics, sprint status and compiled epic context, so Labs never compile context themselves.

**Testable statements.**
- The PO writes `.ai-aftifacts/planning-artifacts/epics.md` in `bmad-create-epics-and-stories` format, runs `bmad-sprint-planning` for `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`, and compiles `epic-<N>-context.md` for each new Epic (`epics.md:1090`).
- It adds `factory-plan.yaml` work units (`flow: project`, reason) and the Stories in global order with the Factory fields (`epics.md:1091`).
- Quick and project units sit side by side, and Story order inside a unit matches BMAD's own order (`epics.md:1094`; AD-6, `ARCHITECTURE-SPINE.md:226`).

**Produces.** `epics.md`, `sprint-status.yaml`, `epic-<N>-context.md`, the project work unit and its Stories. **Reads.** Blueprint, previous unit's retro path (Epic 6 consumes that order).

**Load.** AD-6 table; AD-20 "Order" (`ARCHITECTURE-SPINE.md:501`); `designs/01-project-structure/modules.md` → `publishing` (`SyncBoardCommand` reads `epics.md`); `designs/06-data-modeling/README.md` → "BMAD files" (`:43-58`); R56 `research/bmad-flows.md:284-321`; `compile-epic-context.md` in `_bmad/render/bmad-build/`.

**Refs.** FR-4, FR-29; AD-6, AD-8, AD-9, AD-19, AD-23; D18 (code layout only, not this Story).

**Must NOT.** Do not let a Lab compile epic context: the override halts `blocked` with `epic context missing` (`ARCHITECTURE-SPINE.md:233`), and AD-9 denies the write (`:301`). Do not merge a Story spec at `in-review` (`:239`). Do not write `last_updated:` in the `done` commit path — that belongs to Epic 5, not here.

### Story 3.4: Setup Stories first when the repo is not ready

**Outcome.** A repo with no CI or no way for an Agent to start the app gets setup work before the first feature Story.

**Testable statements.**
- On start the runner runs `readiness_grade` (yes/no checks) and records `grade.readiness` with `trigger: start` (`epics.md:1104-1106`; `02-factory-records/grade.readiness.md:30-40`).
- Bronze = README, `.gitignore`, Blueprint present. Silver = Bronze + CI workflow + PR template + `app_start_command` that starts the app. Gold = Silver + CI green on `staging` + all Holdout Scenarios pass (`epics.md:1105`; FR-32, `prd.md:290`; check ids at `shared-domain.md:81-94`).
- A stack setting that is not set (`""`, the `other` preset, D28) makes the PO plan one `kind: setup` Story at the front: read the repo, set `app_start_command` and every empty `quality.toml` check command. Its PR targets `main` (`epics.md:1108-1109`; `designs/README.md:237`).
- A grade below Silver makes the PO plan one `kind: setup` Story per missing item, at the front, before any feature Story (`epics.md:1111-1112`).
- A setup Story's PR targets `main`, so the User merges it (`epics.md:1114-1115`; AD-23 Setup row, `ARCHITECTURE-SPINE.md:551`; `story_id` is required for `kind: setup`, `03-ingress-api/rpc/agent.pr.open.md:25,29`).

**Produces.** `grade.readiness`. **Reads.** `factory.toml` (`app_start_command`, `board_project_number`), `quality.toml` checks, repo files.

**Load.** `shared-domain.md:48` (`readiness_grade`), `:81-94` (check ids); `modules.md:157` (`GradeReadinessUseCase`), `:165` (`SyncStagingCommand`); `01-project-structure/configuration.md` → `factory.toml`, "Stack presets (D28)"; `06-data-modeling/quality.schema.json`.

**Refs.** FR-1, FR-32 (the tier list), NFR-5; AD-18, AD-20, AD-23; D28.

**Must NOT.** Do not refuse the start because a stack setting is empty: "A not-set stack setting never refuses the start" (`configuration.md:31`). Do not let the PO merge its own setup PR; AD-23 gives the merge to the User. Do not treat a missing optional spec or holdout folder as a stop; it is one warning (`blueprint_parts`, `shared-domain.md:62`).

### Story 3.5: Read-back, Plan PR and the User's approval

**Outcome.** The User reads a plain read-back, says yes once, and only then does the plan merge.

**Testable statements.**
- `celestia pr open` for the `plan/<slug>` branch opens a PR to `staging` that carries only Ticket Tree files; its body starts with the read-back, one gap list, and the always-review areas or a note that none are named (`epics.md:1126-1127`).
- A User comment on a waiting Plan PR becomes an `inbox.item` (`user-reply`) for the PO through the GitHub watch, which keeps a `plan_prs` cursor (`epics.md:1130-1131`; D21, `modules.md:215`, `06-data-modeling/github-watch.schema.json:64-83`).
- The PO records the answer with `celestia decision record` (`epics.md:1131`).
- The DM runs `celestia request merge` with `pr` and `sha` (no `story_id`; `work_unit` for a Plan PR). The runner answers `accepted`, writes `request.submitted`, checks the Decision Record and `plan_pr_only` (`CF412`), writes one `approved_by` commit, posts the `factory/graded` check on that SHA, squash-merges, and writes `request.done`; privileged requests run one at a time (`epics.md:1133-1135`; `modules.md:150`; `03-ingress-api/rpc/agent.request.md:25,31-36`).
- It sets `approved_by` on the work unit, through the runner's one `approved_by` commit (`epics.md:1136`; `shared-domain.md:56`, `modules.md:142`).
- Without a Decision Record, or with another path changed, it writes `request.refused` with the code (`CF401` or `CF412`) (`epics.md:1137`).
- Two Plan PRs merge one at a time; a `sprint-status.yaml` conflict sends the PR back to the PO, which re-runs its BMAD step on the new `staging` (`epics.md:1139-1140`; AD-6, `ARCHITECTURE-SPINE.md:241`).
- Every Plan PR in this Epic needs a Decision Record; the lighter rule comes in Epic 5 Story 5.10 (`epics.md:1142-1143`).

**Produces.** `request.submitted`, `request.done`, `request.refused`, a check run `factory/graded`, one squash commit on `staging`, one `approved_by` commit on the PR. **Reads.** `decision.recorded`, the PR diff, `staging` head.

**Load.** AD-16 (`ARCHITECTURE-SPINE.md:446-457`); `modules.md:148-150`; `03-ingress-api/rpc/agent.request.md`, `agent.pr.open.md`, `agent.decision.record.md`; `04-egress-api/github.md` → Commands, "Answer handling"; `06-data-modeling/board.jsonc` (the board cache is written after this merge).

**Refs.** FR-5, FR-6, FR-12, FR-18; AD-6, AD-7, AD-11, AD-14, AD-16, AD-23; D21, D22, DQ-1.

**Must NOT.** Do not let an Agent merge: AD-16 says the runner executes, and "No Agent command merges" (`ARCHITECTURE-SPINE.md:402`). Do not let the Agent choose `--base`: "the PR kind (AD-23) … never chosen by the Agent" (`github.md:57`). Do not count an Agent's message as approval (`epics.md:1033-1034`). Do not text-merge `sprint-status.yaml` (`ARCHITECTURE-SPINE.md:241`).

### Story 3.6: The plan on the GitHub Progress Board

**Status.** `done` (`sprint-status.yaml:81`). Built: `SyncBoardCommand` with `publishing`'s loop timer, and `.factory/board.json`.

**Outcome.** After each merged Plan PR the User sees every Epic and Story on the board, without opening the Factory.

**Testable statements.**
- `publishing`'s loop timer sends `SyncBoardCommand` when `board.json` is absent or older than the last Plan merge, not the merge path (`modules.md:150,197`).
- It reads `factory-plan.yaml` (order, both flows), `epics.md` (project text), `SPEC.md` and `stories.yaml` (quick text) (`epics.md:1153-1155`; `modules.md:197`).
- Every Story has one GitHub issue, label `factory:story`, added to project `board_project_number`, with its Epic and order (`epics.md:1156`). The carriers are the project fields `Epic` (text, `<unit id> · <unit title>`) and `Order` (number, the Story's 1-based index), created by the sync when the board has none (`modules.md:197`; `board.schema.json:44-53`).
- Project, field and option ids are cached in `.factory/board.json` (`epics.md:1157`; `06-data-modeling/board.schema.json`, `board.jsonc`).
- It never writes a BMAD file and never sets a Story status (`epics.md:1158`; AD-11, `ARCHITECTURE-SPINE.md:347`; `modules.md:197`). A Story's status stays with `celestia board status` through `ExecuteRequestUseCase` (`github.md:42`).
- A second sync creates no duplicate issue or board item (`epics.md:1160-1161`).
- On `HTTP 403` against a user-owned board, the runner uses the Projects-only PAT in keychain item `celestia.<repo>.board-pat`; otherwise it opens the health problem `board:sync` with GitHub's message, and the next successful sync removes it (`epics.md:1163-1165`; `github.md:81`; `04-egress-api/macos-host.md:47`; `shared/domain/rules/board.py:19`).

**Produces.** GitHub issues, board items, `.factory/board.json` (snapshot, writer runner). **Reads.** The plan index and both flows' BMAD text.

**Load.** `modules.md:197` (`SyncBoardCommand`), `:175-197` (`publishing` module); AD-11 board row (`ARCHITECTURE-SPINE.md:347`); AD-14 "Progress Board" (`ARCHITECTURE-SPINE.md:408`); `04-egress-api/github.md` → Board rows (`:39-43`), 403 row (`:81`); `06-data-modeling/board.schema.json`, `board.example.json`, `board.jsonc`; `shared-domain.md:123` (`GitHubApi`).

**Refs.** FR-6; AD-11, AD-14, AD-23; D15 (all board writes run in the runner), D22; PRD correction P3 (`designs/README.md:258`).

**Must NOT.** Do not use `.agents/skills/github-sync`: it "finds no 6.12.4 story files and writes into them" (`prd.md:206`; `ARCHITECTURE-SPINE.md:347`). Do not let the PO or any Agent write the board; the PO's command list has no board command (`agent-commands.md:44-46`). Do not set a status from the sync: AD-11 and `modules.md:197` give it board text and structure only.

### Story 3.7: Blueprint Change PRs from the PO and Architect Agents

**Status.** `backlog` (`sprint-status.yaml:82`). Built so far: `pr open` accepts `kind: blueprint` and bases it on `main`; the Protected Files hook allows each Role its Blueprint globs (`protected_path.py:35-63`); the GitHub watch reads and stores the `main` head. Not built: the `blueprint/*` branch does not yet narrow the hook to the Blueprint row alone (AD-9 `:303`), the comparison that sends `SyncStagingCommand`, the PO wake, and the `sync:main-staging` health problem.

**Outcome.** The PO and Architect Agents propose Blueprint fixes as PRs only the User can merge, and the plan follows the merge.

**Testable statements.**
- The PO (scope) or Architect (design) runs `bmad-correct-course` in its own worktree, writes only Blueprint globs, and opens a Blueprint Change PR to `main` with a plain summary first (`epics.md:1175-1176`; `github.md:57-58`; `shared/domain/rules/protected_path.py:35-48`; `shared/domain/rules/github_writes.py:28-50`).
- Work blocked by that gap waits; other work continues (`epics.md:1177`).
- PO holdout drafts go under `holdouts/` in a Blueprint Change PR and the PO cannot read them back (deny rule) (`epics.md:1179-1180`; the write is allowed by `protected_path.py:46`; a holdout path in a command is `CF103` (`rpc_server.py:218`); the read deny rule arrives in Epic 4 Story 4.6).
- The `factory-architect` skill answers design questions from the help ladder, using `bmad-architecture` (`epics.md:1182-1183`; the ladder routes a `higher` step to `architect`, `help_ladder.py:32,67-71`; `skills/factory-architect/SKILL.md` has no such section yet).
- When the User merges a Blueprint Change PR or any change to `main`, the runner sees a new `main` SHA, merges `main` into `staging`, and wakes the PO, which re-checks planned Stories and opens a Plan PR for the ones the change affects (`epics.md:1185-1187`; AD-7, `ARCHITECTURE-SPINE.md:260`; `modules.md:165,215`; `github-watch.schema.json:20-23`; `sync_staging_handler.py:34-72`).

**Produces.** A Blueprint Change PR (no `.factory/` record of its own); one `inbox.item` (`notice`) to the PO after each `main` → `staging` sync, and the `sync:main-staging` health problem. **Reads.** `blueprint_refs` hashes from Story 3.1, and the `main` head.

**Load.** AD-7 branch topology and `main` → `staging` sync (`ARCHITECTURE-SPINE.md:259-260`); AD-9 Blueprint globs (`:297`); AD-10 holdout guards (`:316-318`); AD-23 Blueprint Change row (`:569`); `modules.md:165` (`SyncStagingCommand`), `:215` (`WatchGitHubUseCase`); `shared-domain.md:58` (`blueprint_drift`), `:64-79` (the hash rule); `research/bmad-flows.md:422-427`.

**Refs.** FR-26, FR-5, FR-9, FR-16, FR-28; AD-7, AD-9, AD-10, AD-14, AD-16, AD-19, AD-23.

**Must NOT.** Do not merge `main`: "Blueprint Change PRs and Proposal PRs target `main`; only the User merges them" (`ARCHITECTURE-SPINE.md:259`). Do not touch `main` from a Lab, and do not block the whole Factory on one gap (`epics.md:1177`). Do not invent a drift report: Epic 6 Story 6.6 owns the automated listing over `blueprint_refs` hashes (`epics.md:1779`; Gap G18).

### Story 3.8: Clear the deferred items Epic 3 can prove

**Status.** `done` (`sprint-status.yaml:83`).

**Outcome.** The small gaps Epic 3 could close are closed, so the deferred register holds only work a later Story owns.

**Testable statements.**
- A write to `.factory-runtime/config/**` or `.github/workflows/**` is allowed in a `setup/<slug>` worktree and refused with `CF202` from a `story/*` worktree (`epics.md:1197-1199`; `protected_path.py:65-70,98-103`).
- A message sent to `uds:…/<pid>.sock` reaches the registry session of that pid; an unknown pid opens one health problem (`epics.md:1201-1203`).
- `celestia status` shows `pause_reason` from `control.json` (`epics.md:1205-1207`).
- A missing or corrupt shipped `factory-plan.schema.json` answers `CF610` and names the file (`epics.md:1209-1210`).
- An `agent.*` method no module serves answers `CF611`, never `CF999` (`epics.md:1212-1213`; `01-project-structure/error-codes.md:54`).
- `celestia records show --path` answers the head of an oversized file and names the cut (`epics.md:1215-1216`).
- The two live checks (`claude agents --json`, `celestia stop`) each record a finding, fixed or deferred with evidence (`epics.md:1218-1219`; `deferred-work.md`).

**Produces.** No new record kind. **Reads.** The runner registry, `control.json`, the shipped schemas.

**Load.** `protected_path.py`; `agent_command_catalog.py`; `error-codes.md:53-54`.

**Refs.** AD-9, AD-23; D19.

**Must NOT.** Do not widen the Setup row past `.github/workflows/**` and `.factory-runtime/config/**` (AD-23 Setup row, `ARCHITECTURE-SPINE.md:551`).

## 4. Data contracts

### 4.1 `factory-plan.yaml`

Path `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`; one file per project; on `staging`; writer the PO Agent, by Plan PR. Schema `designs/06-data-modeling/factory-plan.schema.json`; annotated example `factory-plan.example.yaml`.

| Field | Type | Required | Pattern or limit | Meaning |
| --- | --- | --- | --- | --- |
| `version` | integer | yes | const `1` | Format version (`factory-plan.schema.json:13-15`). |
| `work_units` | array | yes | at least 1 | Work units in run order (`:16-19`). |
| `work_units[].id` | string | yes | `^(epic-[1-9][0-9]*\|spec-[a-z0-9][a-z0-9-]*)$` | Work unit id; the Factory's Epic (`_common.schema.json:37-41`). |
| `work_units[].flow` | string | yes | `quick`, `project` | Which BMAD flow the unit uses (`_common.schema.json:201-207`). |
| `work_units[].path` | string | yes | non-empty | The unit's BMAD path: `epics.md`, or the unit's `SPEC.md` (`factory-plan.example.yaml:9,14`). |
| `work_units[].reason` | string | yes | non-empty | One line: why this flow (FR-29). |
| `work_units[].approved_by` | string | no | UUIDv7 | Decision Record of the split or new Epic (FR-5); absent until approved (`factory-plan.schema.json:42-45`). |
| `stories` | array | yes | — | Every Story of both flows, in one global build order. |
| `stories[].id` | string | yes | `^([1-9][0-9]*-[1-9][0-9]*\|[a-z0-9][a-z0-9-]*\.[A-Za-z0-9][A-Za-z0-9._-]*)$` | Factory Story id: project `<epic>-<story>`, quick `<spec-slug>.<id>` (`_common.schema.json:32-36`). |
| `stories[].unit` | string | yes | work-unit pattern | The unit this Story belongs to. |
| `stories[].title` | string | yes | 1–120 chars | Display name. |
| `stories[].kind` | string | yes | `feature`, `fix`, `setup` | Story kind (AD-6). |
| `stories[].depends_on` | array of string | yes | unique; ids | Factory Story ids; may cross flows (`factory-plan.example.yaml:41`). |
| `stories[].touches` | array of string | yes | non-empty items; no `minItems` | Path globs. Overlapping lists never run at once (AD-20). Gap G15. |
| `stories[].blueprint_refs` | array | yes | at least 1 | Blueprint sections this Story implements (AD-19). |
| `blueprint_refs[].doc` | string | yes | non-empty | Path of the Blueprint document. |
| `blueprint_refs[].anchor` | string | yes | non-empty; no pattern | The heading's GitHub slug; rule at `shared-domain.md:63-69`. |
| `blueprint_refs[].sha256` | string | yes | `^[0-9a-f]{64}$` | Hash of the section text, heading to next heading of same or higher level, whitespace normalized (AD-19). |

Not stored: Story status (story spec frontmatter, `sprint-status.yaml`) and run state (`.factory/runs/`) (`factory-plan.example.yaml:47`).

Schema-only limits: the file does not enforce unique ids, an existing `depends_on` target, acyclic order, unit↔flow match, or a Story before its dependency. `CF610` covers those and names the problem (`error-codes.md:53`).

### 4.2 `.factory/board.json` (board cache)

Schema `designs/06-data-modeling/board.schema.json`; annotated `board.jsonc`; snapshot on `factory/state`; writer the runner (`SyncBoardCommand`).

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `owner` | string | yes | Board owner login. |
| `project_number` | integer | yes | `factory.toml` `board_project_number` (`configuration.md:22`). |
| `project_id` | string | yes | From `gh project view`. |
| `status_field_id` | string | yes | The Status single-select field id. |
| `status_options` | object | yes | Column name → option id. Names come from the board, not from the Factory. |
| `epic_field_id` | string | yes | Projects v2 TEXT field `Epic`; created by the sync when the board has none. |
| `order_field_id` | string | yes | Projects v2 NUMBER field `Order`; created by the sync when the board has none. |
| `items[].story_id` | string | yes | Factory Story id. |
| `items[].issue` | integer | yes | The Story's GitHub issue number. |
| `items[].item_id` | string | yes | The Projects v2 item id. |
| `synced_at` | string | yes | ISO-8601 UTC of the last sync. |

`items[]` closes its fields (`board.schema.json:54-74`); the Epic and the Order live on the item as those two project fields, not in the cache (`modules.md:197`).

### 4.3 Records this epic writes or reads

| Record | Path | Writer | Schema | Used by |
| --- | --- | --- | --- | --- |
| `grade.readiness` | `grades/readiness.jsonl` | runner (`delivery`) | `02-factory-records/grade.readiness.schema.json` | Story 3.4. Fields: `sha`, `grade`, `trigger` (`start`/`merge`), `failed_checks`, optional `previous`, `merge_pr`, `fix_story_id`. |
| `request.submitted` | `requests.jsonl` | runner, on the DM's request (`delivery`) | `request.submitted.schema.json` | Story 3.5. Fields: `action`, optional `story_id`, `pr`, `sha`, `lab_id`, `names`, `work_unit`, `board_status`. |
| `request.done` | `requests.jsonl` | runner | `request.done.schema.json` | Story 3.5. Fields: `request_ref`, `action`, `outcome`, `outside_key`. |
| `request.refused` | `requests.jsonl` | runner | `request.refused.schema.json` | Story 3.5. Fields: `request_ref`, `action`, `code`, `message`. |
| `decision.recorded` | `decisions.jsonl` | the Agent that heard the User (`help`) | `decision.recorded.schema.json` | Story 3.5. Fields: `subject` (`split`, `new-epic`, …), `question`, `user_words`, `where`, optional `pr`, `sha`, `work_unit`, `escalation_id`, plus `copy_url`. |
| `inbox.item` | `<agent-dir>/inbox.jsonl` | runner | `inbox.item.schema.json` | Story 3.5. Fields: `to`, `item` (`user-reply` here; `notice` for the PO wake in Story 3.7), `ref`, `summary`. |
| `guard.alert` | `alerts.jsonl` | runner, from a hook report | `guard.alert.schema.json` | Story 4.6: a denied holdout read. |
| `health.digest` | `health.jsonl` | runner (`clocks`) | `health.digest.schema.json` | Not the board-error home: the board opens `board:sync` in `registry/health.json`. |

All records use the envelope `id`, `time`, `agent`, `kind`, `request_id` (`02-factory-records/_envelope.schema.json`). A second write with the same `request_id` and fields returns the first record; different fields are `CF104`.

## 5. Error and refusal catalogue

Catalogue text is quoted from `designs/01-project-structure/error-codes.md`.

| Code | Status | Catalogue message (short) | Raised by, in this epic |
| --- | --- | --- | --- |
| `CF101` | invalid | "The input does not match the command schema; fix the named field and call again" | Every command. `pr open` without `story_id` for `kind: story` or `setup`; `decision record` with `silver-pr` and no `sha`; `request lab-create` with no `names`. A Plan `merge` with no `work_unit` is `CF101` first, before `CF401` (spine AD-16). |
| `CF102` | invalid | "No record or file with that name exists" | `celestia records *` when the PO reads a plan or BMAD file by name. |
| `CF103` | refused | "Holdout files are not served by Factory commands" | Any command that takes a path or text ref, including the PO's holdout drafts. |
| `CF104` | invalid | "This request id was used with different input; use a new request id" | Every write: `pr open`, `issue open`, `decision record`, `request`, `board status`. |
| `CF201` | refused | "Your Role cannot use this command" | Runner for any command outside the Role's D19 list; `celestia request` and `board status` for a non-DM caller. |
| `CF202` | refused | "This path is Protected for your Role and PR kind; propose the change through the right PR" | `PreToolUse` Protected Files hook: a PO write outside the AD-23 row; a Lab write to `epic-*-context.md`; a setup write from a `story/*` branch. |
| `CF203` | refused | "Holdout Scenarios are hidden from your Role" | `PreToolUse` hook: any non-Validator read of `holdouts/`, including the PO reading back its own drafts. Awaits Epic 4 Story 4.6. |
| `CF204` | refused | "Write to GitHub through `celestia` commands, not `gh`" | `PreToolUse` hook: a `gh` write subcommand from an Agent session. |
| `CF206` | refused | "You can push only your own branch" | `celestia push`, and `pr open` when the head is not the caller's branch: the PO's `plan/<slug>` or `blueprint/<slug>`. |
| `CF207` | refused | "This process is not inside a session the Factory runner started" | Every `agent.*` call from an unregistered process tree; the `SessionStart` hook. |
| `CF301` | failed | "The record file is busy; call again with the same request id" | `JsonlRecordRepository` on every record append: `request.*`, `decision.recorded`. |
| `CF303` | refused | "Another Agent owns this record or state" | A write that is not by the record's single owner (AD-11), for example a non-PO plan write. |
| `CF401` | refused | "The PR is not Gold, or Silver with a User approval, at this SHA" | `merge` for a Plan PR without a Decision Record (`epics.md:1137`). |
| `CF402` | refused | "`staging` moved since the grade; rebase, then validate, review and grade again" | `merge`: `staging` moved by something other than status lines or the wiki path (`staging_move_harmless`). |
| `CF403` | refused | "This SHA has no grade; request `grade` first" | Story PRs only. A Plan PR takes the Plan branch and never needs a grade (`modules.md:150`). |
| `CF410` | refused | "The Factory is paused; finish your current step and wait" | `celestia request`, `celestia run set`. |
| `CF411` | refused | "No Story with this Factory Story id is in `factory-plan.yaml`" | `board status` and `request` when a Story id is absent. |
| `CF412` | refused | "A Plan PR changes a path that is not a Ticket Tree file; move that change to a Story PR" | `merge` (Plan PR), `plan_pr_only` (`error-codes.md:40`). |
| `CF501` | failed | "GitHub did not answer; call again with the same request id" | `GitHubGhApi`: `pr open`, `issue open`, `comment`, `merge`, the board calls, the `factory/graded` check. |
| `CF502` | failed | "GitHub refused the call; the message carries GitHub's reason" | `GitHubGhApi`, including `HTTP 403` on a user-owned board before the PAT switch. |
| `CF503` | failed | "The push was rejected; fetch, rebase and push again" | `celestia push` from the PO's worktree. |
| `CF601` | failed | "The runner does not answer; run the command again in a minute" | The CLI when the control socket is down; hooks spool instead (D13). |
| `CF604` | refused | "A required setting or Blueprint part is missing; the message names it" | `control.start`: a missing Blueprint part, `budget_usd_per_day`, `user_priorities_path`, `user_github_login`, `github_app_id`, `github_installation_id`, `board_project_number`. |
| `CF608` | refused | "A setting has a wrong value, an unknown key, or a missing Profile or Term Set file" | Config load at start and deploy. |
| `CF609` | refused | "`main` does not merge into `staging` without a conflict" | `control.start`, `celestia request sync-staging` (`SyncStagingCommand`), and the GitHub watch loop (Story 3.7); the refusal also opens the health problem `sync:main-staging`. |
| `CF610` | refused | "`factory-plan.yaml` breaks a rule: …" | Runner plan read and `SyncBoardCommand`; names the Story id, the cycle, or the JSON path. Story 3.8: a missing or corrupt shipped schema names the file. |
| `CF611` | failed | "That command is not built yet; the message names the command" | The runner socket, for an `agent.*` method no module serves (Story 3.8). |
| `CF999` | failed | "Unexpected error; the runner log has the detail" | Any unhandled error. |

## 6. Commands and endpoints

Every command is one JSON-RPC call on the runner socket, `celestia <words>` ↔ `agent.<words joined by dots>` (`designs/README.md:130-131`). The caller is bound from the socket peer's process tree; no command takes an identity (`ARCHITECTURE-SPINE.md:145`).

| Command | Method | Caller Role | Request fields | Response `data` | Refusal codes |
| --- | --- | --- | --- | --- | --- |
| `celestia pr open` | `agent.pr.open` → `OpenPrUseCase` | every Role; PO and Architect here | `request_id`, `kind` (`story`,`plan`,`retro`,`blueprint`,`proposal`,`setup`), `branch`, `title`, `summary`, `body`, optional `story_id` (required for `story` and `setup`) | `pr`, `url`, `base` (`staging` or `main`) | `CF207`, `CF101`, `CF104`, `CF201`, `CF206`, `CF501`, `CF502`, `CF301` |
| `celestia issue open` | `agent.issue.open` → `OpenIssueUseCase` | every Role; `assign_user` only DM, Review Lead, Operations Director | `request_id`, `title`, `body`, optional `labels`, optional `assign_user` | `issue`, `url` | `CF207`, `CF101`, `CF104`, `CF201`, `CF501`, `CF502`, `CF301` |
| `celestia request` | `agent.request` → `ExecuteRequestUseCase` | `delivery-manager` | `request_id`, `action` (`merge`, `grade`, `sync-staging`, `lab-create`, `lab-destroy`), optional `story_id`, `pr`, `sha`, `lab_id`, `work_unit`, `names` | `request_record_id`, `state` (`accepted`,`done`,`refused`), optional `outcome`, `code` | `CF207`, `CF101`, `CF104`, `CF201`, `CF410`, `CF411`, `CF601`, `CF301`; then `CF401`, `CF402`, `CF412` inside the merge |
| `celestia decision record` | `agent.decision.record` → `RecordDecisionUseCase` | every Role | `request_id`, `subject` (`split`,`new-epic`,`silver-pr`,`escalation`,`blueprint-reading`), `question`, `user_words`, `where`, optional `escalation_id`, `pr`, `sha`, `work_unit`, `post_on` | `decision_id`, `copy_url` | `CF207`, `CF101`, `CF104`, `CF501`, `CF301` |
| `celestia board status` | `agent.board.status` → `ExecuteRequestUseCase` | `delivery-manager` | `request_id`, `story_id`, `board_status` | `request_record_id`, `state`, optional `outcome`, `code` | `CF207`, `CF101`, `CF104`, `CF201`, `CF411`, `CF601`, `CF301` |

Notes that bind the call:
- `request` and `board status` answer `accepted` and the outcome arrives as an `inbox.item` (`agent-commands.md:18`).
- `merge` requires `pr` and `sha` (`agent.request.md:36`). A Story PR also names `story_id`; a Plan PR names `work_unit` and no grade (`agent.request.md:7,31-36`; `modules.md:150`).
- `pr open` sets `--base` from `kind` (`github.md:57`); the body is `summary` + blank line + `body` + marker (`:58`).
- The merge gate check JSON is `name: factory/graded`, `head_sha`, `status: completed`, `conclusion: success`, `external_id: merge:<pr>:<sha>` (`github.md:69`). The slash is an open assumption, DQ-1 (`designs/README.md:245`).

## 7. Flows

### 7.1 A quick-flow plan

1. User: `factory start <blueprint path>` → `control.start`. `control` `StartFactoryUseCase` validates Blueprint parts (`CF604`), config (`CF604`, `CF608`), the Claude Code pin (`CF605`), then runs `SyncStagingCommand` (`CF609`).
2. `sessions` `LaunchSessionCommand` starts the PO session; `session.started` is written. `control.start` warns once if the spec or the holdouts are absent (FR-1).
3. PO reads the Blueprint through `BlueprintRepository.files` and picks the flow. AD-6: "quick flow for a small, self-contained requirement (one spec folder, a few Stories)" (`ARCHITECTURE-SPINE.md:210`).
4. PO writes, in `work/po/` on `plan/<slug>`: `SPEC.md`, `stories.yaml`, the story spec files, the quick work unit with `flow: quick` and `reason`, and its Stories with `id`, `unit`, `title`, `kind`, `depends_on`, `touches`, `blueprint_refs`.
5. PO runs `celestia push` for `plan/<slug>`: `PushOwnBranchUseCase` → `HEAD:refs/heads/plan/<slug>`; `CF206` if the branch is not its own.
6. PO runs `celestia pr open` with `kind: plan`: `github_writes` `OpenPrUseCase` builds the body as read-back + gap list + always-review note, looks up the outside-action key, opens the PR to `staging`. No `.factory/` record.
7. User reads the read-back and comments "yes" on the PR.
8. Runner loop: `observing` `WatchGitHubUseCase` polls every 60 s (D21), writes one `inbox.item` (`item: user-reply`, `ref` = the comment) to `po`, moves the `plan_prs` cursor in `github-watch.json`, and sends `WakeAgentCommand`.
9. PO runs `celestia decision record` with `subject: split`, `work_unit: spec-<slug>`, the User's words and `where`. `help` `RecordDecisionUseCase` posts the copy on the PR, then writes `decision.recorded`; the answer carries `copy_url`.
10. DM runs `celestia request merge` with `action: merge`, `pr`, `sha`, `work_unit`. `delivery` `ExecuteRequestUseCase` writes `request.submitted`, answers `accepted`.
11. Runner checks the Decision Record for that PR, head SHA and work unit, and `plan_pr_only` on every changed path. `CF401` when the record is missing; `CF412` when another path changed.
12. Runner writes one `approved_by` commit on the PR head, posts check run `factory/graded` on that SHA, squash-merges to `staging`, writes `request.done`, and wakes the DM with `request-outcome`.
13. `delivery` sends `SyncBoardCommand` to `publishing`. It reads `factory-plan.yaml`, `SPEC.md`, `stories.yaml`; creates one issue per Story with label `factory:story`; adds each to `board_project_number`; caches ids in `.factory/board.json`. No status is written.
14. The board sync puts the Epic and the order on the board item, as the project fields `Epic` and `Order` (`modules.md:197`).

### 7.2 A project-flow plan

1. Steps 1–2 of Flow 7.1.
2. PO picks the project flow: "project flow for a requirement that needs Epics" (`ARCHITECTURE-SPINE.md:210`).
3. PO writes `planning-artifacts/epics.md` in `bmad-create-epics-and-stories` format: `## Epic N:` and `### Story N.M:` sections.
4. PO runs `bmad-sprint-planning`, which writes `implementation-artifacts/sprint-status.yaml`. Every Story starts at `backlog`; `sprint-planning` raises a Story to `ready-for-dev` only when `<key>.md` exists (`research/bmad-flows.md:114`).
5. PO compiles `epic-<N>-context.md` for each new Epic and commits it in the same Plan PR (`ARCHITECTURE-SPINE.md:229`). Labs never compile it (R56).
6. PO adds the project work unit (`id: epic-<N>`, `flow: project`, `path: .ai-aftifacts/planning-artifacts/epics.md`, `reason`) and its Stories, in BMAD order, into the one global `factory-plan.yaml` order. Quick units may sit beside it (`epics.md:1094`).
7. Steps 5–13 of Flow 7.1: push, `pr open` (`kind: plan`), read-back, User "yes", `decision record` with `subject: new-epic` and `work_unit: epic-<N>`, `request merge`, merge, board sync.
8. Board text for this flow comes from `epics.md`; the quick text comes from `SPEC.md` and `stories.yaml` (`ARCHITECTURE-SPINE.md:347`).
9. A second Plan PR waits: Plan and Retro PRs merge one at a time. On a `sprint-status.yaml` conflict the PR returns to the PO, which re-runs `bmad-sprint-planning` on the new `staging`.

### 7.3 A Plan PR from open to merge

1. **Author.** PO holds `work/po/` on `plan/<slug>` (AD-8). Protected Files hook allows only the AD-23 Plan globs; anything else is `CF202`.
2. **Open.** `celestia pr open`, `kind: plan`, base `staging` from the kind. Response: `pr`, `url`, `base`.
3. **Read-back.** The PR body opens with what the PO understood, one gap list, and the always-review areas or "none named" (FR-5, `prd.md:201`).
4. **Wait.** `WatchGitHubUseCase` runs each loop. A new User comment becomes `inbox.item` (`user-reply`) to `po`; `github-watch.json` holds `escalations`, `silver_prs` and `plan_prs` cursors (D21, `github-watch.schema.json:59-78`).
5. **Record.** PO runs `celestia decision record`. Subject `split` for the first split, `new-epic` for a new unit, with `work_unit`. `copy_url` is posted on the PR.
6. **Request.** DM runs `celestia request merge` with `action: merge`, `pr`, `sha`, `work_unit`. Runner writes `request.submitted` and answers `accepted` before it checks anything (AD-16).
7. **Checks, in order.** Paused (`CF410`) → Decision Record at that PR, head SHA and work unit (`CF401` if absent) → `plan_pr_only` on every changed path (`CF412`) → `staging` not moved by anything but `done` status lines or `factory_wiki_path` (`CF402`) → `staging` HEAD still equals the request SHA (`CF402`). No `grade.pr` exists, so `CF403` is not checked on a Plan PR (`modules.md:150`).
8. **Approval commit.** The runner writes one commit on the PR head that changes only the `approved_by:` line of the requested work unit (`done_diff_only` Plan row, `shared-domain.md:56`; `modules.md:150`).
9. **Check.** Runner posts `factory/graded` on the new head SHA with `conclusion: success` (`github.md:69`).
10. **Merge.** `gh pr merge <n> --squash --match-head-commit <sha> --subject <title> --body <body>` (gate identity). A moved head is `CF402`; GitHub refusing the merge is `CF401` (`github.md:83-84`).
11. **Record.** `request.done` with `request_ref`, `action: merge`, `outcome`, `outside_key: merge:<pr>:<sha>`. Wakes the DM with a `request-outcome` item.
12. **After.** `SyncBoardCommand` for a Plan PR. `GradeReadinessCommand` and `SummarizeStoryCostCommand` belong to Story PRs (Epic 5); `modules.md:150` names all of them in one row.
13. **Failure.** Any refusal writes `request.refused` with `code` and `message`; nothing merges. `ReconcileRunsUseCase` replays a `request.submitted` with no outcome.
14. **Board.** `board.json` is updated; a second sync adds no issue and no item. On `HTTP 403` the runner retries with the board PAT, or records a health problem.

### 7.4 A Blueprint Change PR

1. PO (scope) or Architect (design) finds the Blueprint unclear, wrong or missing something. It runs `bmad-correct-course` in `work/po/` or `work/architect/`, on a `blueprint/<slug>` branch (AD-8, AD-23).
2. The Protected Files hook allows only the Role's Blueprint row: PO `intent/**`, `prds/**`, `holdouts/**`; Architect `architecture/**`, `design/**` (`protected_path.py:35-48`). Another path is `CF202`.
3. It runs `celestia pr open` with `kind: blueprint`: base `main` from the kind, body starts with the plain summary (`github.md:57-58`).
4. Only the User merges it (AD-7). A PO holdout draft under `holdouts/` is write-only: the read deny rule is Epic 4 Story 4.6.
5. The watch loop reads the `main` head every loop; a head other than `main_sha` sends `SyncStagingCommand` and moves the cursor in the same step, so one head gets one sync. After a clean merge the handler wakes the PO with a `notice` naming the old and the new SHA; a `CF609` opens the health problem `sync:main-staging` and the loop does not retry. The PO then re-checks the planned Stories.
6. Work blocked by the gap waits; other work continues (`epics.md:1177`).

## 8. Decisions that bind this epic

- **AD-4** — "The only copy of `.factory/` is the worktree `~/.celestia/<repo>/gate/state/` on `factory/state`" (`ARCHITECTURE-SPINE.md:171`). `board.json`, `requests.jsonl` and `decisions.jsonl` live there; `factory/state` never merges into `staging` (`:172`).
- **AD-6** — One project mixes both flows; the PO records the flow and a one-line reason per work unit (`:210`). One index lists every unit and every Story in one global order (`:223-225`). Units run one after another; only look-ahead overlaps them (`:226`).
- **AD-6** — "The first split and each new Epic need a User Decision Record (FR-5). In-Epic changes merge after Review Lead review." (`:229`)
- **AD-6** — "A Story PR never touches `sprint-status.yaml`, `epics.md`, epic context or `factory-plan.yaml`." (`:228`)
- **AD-6** — "Plan PRs and Retro PRs merge one at a time. The runner never text-merges `sprint-status.yaml`. On a conflict, the PR goes back to its author, who re-runs its BMAD script on the new `staging`" (`:241`).
- **AD-7** — MVP: rulesets are optional; "the runner's own merge preconditions and its `factory/graded` check run (AD-16) are the merge gate for `staging`. No Factory code merges `main`; the User does." (`:249`)
- **AD-7** — "Blueprint Change PRs and Proposal PRs target `main`; only the User merges them." (`:259`) The runner merges `main` into `staging` at start, after a Blueprint Change, Proposal or Setup PR, and "on the loop that first sees a `main` head other than the `main_sha` cursor in `github-watch.json` (the cursor moves on sight, so one head gets one sync whatever its outcome…)"; after such a sync it wakes the PO with a `notice` (`:260`).
- **AD-8** — The User's checkout is never used. The PO works in `work/po/`, the Architect in `work/architect/`, each on its own branch (`:268-273`). The runner touches committed `epic-*-context.md` after it creates a Story worktree (`:284`).
- **AD-9** — Protected globs include `Blueprint: .ai-aftifacts/planning-artifacts/{intent,prds,architecture,design}/**` and `holdouts/**` (`:297`). "Ticket Tree files are not Protected. Only the PO Agent writes them (AD-23)." (`:301`) A Ticket Tree write by another Role is still allowed by the hook: Gap G13.
- **AD-11** — "Ticket Tree plan (quick: `SPEC.md`, `stories.yaml`; project: `epics.md`, `sprint-status.yaml` plan states, `epic-<N>-context.md`; both: `factory-plan.yaml`) | PO Agent, via Plan PR" (`:336`).
- **AD-11** — Board text and structure: "runner, with the Factory board sync script after each merged Plan PR … It never writes BMAD files and never writes status." (`:347`)
- **AD-11** — The runner owns "Story `done` (spec and `sprint-status.yaml` status lines), the `approved_by:` line of a merged Plan PR's work unit, merge to `staging`" (`:345`).
- **AD-14** — A Decision Record "approves Silver PRs, the split (FR-5), Escalation answers and new Epics. It never merges a PR to `main`." (`:416`)
- **AD-14** — Progress Board: "If an App cannot write a user-owned Projects v2 board, the runner does every board write with a fine-grained PAT (Projects only)." (`:408`)
- **AD-16** — "The Delivery Manager decides. It calls `celestia request` with `merge`, `grade`, `sync-staging`, `lab-create` or `lab-destroy`. The runner checks every precondition itself, and executes or refuses with a reason." (`:447`)
- **AD-16** — Merge order: preconditions at the graded SHA, the `done` commit, the allowed-lines diff check, the `factory/graded` check, one PR at a time (`:449-454`).
- **AD-19** — "Each Story entry in `factory-plan.yaml` lists `blueprint_refs` entries of the form `{doc, anchor, sha256}`. The hash is over the section text from its heading to the next heading of the same or a higher level, with whitespace normalized." (`:509`) After each `main` → `staging` sync "a runner script lists the affected Stories" (`:510-512`; Epic 6 Story 6.6).
- **AD-20** — "The Delivery Manager claims the next Story by the global order in `factory-plan.yaml` and `depends_on`, across both flows. Inside a unit, that order matches BMAD's own order." "Stories with overlapping `touches` globs never run at the same time." (`:521`)
- **AD-22** — `factory.toml` (Protected) holds `always_review`, `app_start_command`, `board_project_number`, `user_priorities_path`, `user_github_login` (`:544-549`; `configuration.md:12-27`).
- **AD-23** — Plan row: author PO Agent; writable globs `.ai-aftifacts/planning-artifacts/epics.md` (AD-23 writes it as `epics.md`; the file lives under `planning-artifacts/`), `.ai-aftifacts/specs/**`, `.ai-aftifacts/implementation-artifacts/{sprint-status.yaml,epic-*-context.md,factory-plan.yaml}`; pushed by bot; target `staging`; "gate, with a Decision Record for that PR and head SHA (AD-16); Review Lead verdict for in-Epic changes from Epic 5" (`:567`).
- **AD-23** — Blueprint Change row: PO (scope) or Architect (design); Blueprint globs; holdout drafts write-only; target `main`; merged by User (`:569`). Setup row: Dev Agent; as Story plus `.github/workflows/**` and `.factory-runtime/config/**`; target `main`; merged by User (`:571`).
- **D12** — Agents read GitHub with `gh`; writes go through `celestia` commands; a `PreToolUse` tripwire denies `gh` write subcommands (`designs/README.md:221`).
- **D15** — "`celestia board status` is executed by the runner, like every board write, so the board has one writer with the App token or the PAT" (`designs/README.md:224`).
- **D19** — Each Role skill lists only its own commands; the runner refuses any other with `CF201` (`designs/README.md:228`).
- **D21** — The runner polls GitHub every loop; each new User message becomes an `inbox.item`; the cursor is `github-watch.json` (`designs/README.md:230`).
- **D22** — All GitHub calls use `gh` with the installation token in `GH_TOKEN` and a Factory-only `GH_CONFIG_DIR` (`designs/README.md:231`).
- **D28** — Stack presets set `app_start_command` and the `quality.toml` check commands; `other` leaves them `""`; a not-set value never refuses the start; the PO plans a setup Story (`designs/README.md:237`).
- **DQ-1** — The check-run name `factory/graded` may be invalid; the fallback is `factory-graded` (`designs/README.md:245`). Story 3.5 posts this check.

## 9. Cross-Story dependencies

| Story | Needs | Gives |
| --- | --- | --- |
| 3.1 | Nothing inside the epic; Epic 1 record store and config. | Schema, Story ids, global order, `blueprint_refs` hash rule. Every other Epic 3 Story writes through it. |
| 3.2 | 3.1 (unit and Story fields); Epic 2 `pr open`, `decision record`. | Quick units and their Stories. |
| 3.3 | 3.1; `bmad-create-epics-and-stories`, `bmad-sprint-planning`; the compiled context format. | Project units, `sprint-status.yaml`, `epic-<N>-context.md` that Epic 4 dispatch needs. |
| 3.4 | 3.1 (`kind: setup`); `readiness_grade`; config and the `other` preset. | `grade.readiness`; setup Stories at the front of the order. |
| 3.5 | 3.1–3.4 (a plan to merge); Epic 2 `pr open`, `decision record`, the GitHub watch. | The merged plan, `request.*` records, the `factory/graded` check, `approved_by`. |
| 3.6 | 3.5 (a merge event); `plan_pr_only` and the `approved_by` commit exist; the plan index and both flows' text; `board_project_number`. | Issues, board items, `.factory/board.json`, the `board:sync` health problem. |
| 3.7 | 3.1 (`blueprint_refs`); AD-7 sync; the Protected Files hook; the `main` cursor in `github-watch.json` and the `SyncStagingCommand` handler. | Blueprint Change PRs; one `main` → `staging` sync per new head; a PO wake after each sync. |
| 3.8 | Epic 1 hook and registry, `control.json`, the records page, the shipped schemas. | The setup write row, the socket-address mapping, the pause reason, `CF610` naming the file, `CF611`, the records cut message, the two live-check findings. |

Consumers outside this epic:
- **Epic 4** — `can_claim` requires the Story in `factory-plan.yaml` (`CF411`) and `approved_by` on its work unit (`epics.md:1256`). The runner creates the Story worktree, then touches every committed `epic-*-context.md` (`epics.md:1275-1276`; AD-8, `ARCHITECTURE-SPINE.md:284`). A Lab exists per work unit (`epics.md:1233`). The DM rejects a Story PR that adds a second `spec-<epic>-<story>-*` file or touches the plan files (`epics.md:1325-1326`). Story 4.6 adds the holdout read deny rule Story 3.7 needs.
- **Epic 5** — Story 5.9 extends `grade.readiness` to every merge and adds the fix Story on a drop (`epics.md:1643`). Story 5.10 replaces the approval rule for in-Epic Plan PRs; the first split and a new unit still need a Decision Record (`epics.md:1662`).
- **Epic 6** — Story 6.2 adds a `fix` Story through a Plan PR in the current unit (`epics.md:1699`). Story 6.5 opens the next unit's Plan PR when the current unit's last Story is `claimed` (`epics.md:1756`). Story 6.6 runs `blueprint_drift` over these `blueprint_refs` after each `main` → `staging` sync (`epics.md:1778-1784`; Gap G18).
- **From Epic 1** — runner, control socket, `celestia` CLI with caller binding, config validation, Protected Files hook, GitHub App token, `SyncStagingCommand`.
- **From Epic 2** — `pr open`, `issue open`, `comment`, `decision record`, the GitHub watch and `inbox.item`, `records *`, the `factory:*` labels.

## 10. Known design gaps

### Open

**G13 — The Protected Files hook does not enforce the PO-only Ticket Tree rule.** AD-9 keeps Ticket Tree files out of `PROTECTED` (`ARCHITECTURE-SPINE.md:301`), and `may_write` allows any path outside `PROTECTED` before it reads the Role row (`protected_path.py:93-94`). `spec-3-2` records the same finding. The merge-time `plan_pr_only` check carries the rule for a Plan PR. **Note for 3.2/3.5:** not blocking; the write rule is a Role duty plus the merge check.

**G14 — Merge conflicts: send back or regenerate.** AD-6 says "On a conflict, the PR goes back to its author, who re-runs its BMAD script on the new `staging`" (`ARCHITECTURE-SPINE.md:241`). R22 recommends the stronger rule: "The gate never text-merges a Plan PR over a newer `sprint-status.yaml`. It re-runs `sprint_plan.py generate`" (`research/bmad-flows.md:136`). Story 3.5 follows AD-6 (`epics.md:1140`). **Note:** keep the send-back for Epic 3; regeneration is an AD-6 amendment for a later Epic.

**G15 — `touches` may be empty.** The schema gives `touches` no `minItems` (`factory-plan.schema.json:85-91`), so `touches_overlap` can pass trivially (`shared-domain.md:50`). Story 3.1 states each Story has `touches` globs (`epics.md:1052`). **Note for 3.1/4.2:** add `"minItems": 1` and say what a docs-only Story declares.

**G18 — The `SyncStagingCommand` drift list has no named carrier.** The handler row says it "lists Stories hit by Blueprint drift (`blueprint_drift`, AD-19)" (`modules.md:165`), but nothing says where that list goes: the PO's `notice`, a record, or the health digest. AD-19's listing also feeds the PR Grade and the re-check Story, which Epic 6 Story 6.6 owns (`epics.md:1778-1784`), and Story 3.7's AC asks only for the wake (`epics.md:1185-1187`). **Note for 3.7/6.6:** Story 3.7 sends the `notice` naming the old and the new `main` SHA and leaves the drift list to Story 6.6; the smallest correction is one clause in `modules.md:165` saying where the list goes.

### Closed

**G1 — The board has no place for Epic or order.** Closed by Story 3.6. The sync creates or reuses the Projects v2 fields `Epic` (text, `<unit id> · <unit title>`) and `Order` (number, the Story's 1-based index) and caches their ids as `epic_field_id` and `order_field_id` (`06-data-modeling/board.schema.json:44-53`; `modules.md:197`; `board.example.json:12-13`).

**G2 — "Health problem" has no board-error shape.** Closed by Story 3.6. The key is `board:sync` (`04-egress-api/github.md:81`; `shared/domain/rules/board.py:19`), and the record it opens is a `HealthProblem` in `registry/health.json` with `key`, `message`, `since` (`shared-domain.md:38,109`), not a `.factory/` record. `health.digest` still has a fixed `check` list that excludes board errors (`02-factory-records/health.digest.md:28`), which is correct: the two are separate surfaces.

**G16 — The `main` → `staging` sync had no trigger and no result.** Closed in the design. AD-7 now names the loop "that first sees a `main` head other than the `main_sha` cursor in `github-watch.json`", the cursor moving on sight so one head gets one sync, and the PO wake after it (`ARCHITECTURE-SPINE.md:260`). `github-watch.json` requires `main_sha` (`06-data-modeling/github-watch.schema.json:20-23`), and `SyncStagingCommand`'s row names the drift list, the PO `notice` with the old and the new SHA, and the `sync:main-staging` health problem on `CF609` (`modules.md:165`); `WatchGitHubUseCase` sends it (`modules.md:215`). The code is Story 3.7's: `watch_github_usecase.py:176-188` reads and stores the head, and nothing compares it yet.

**G17 — `SyncBoardCommand` was named as a status writer.** Closed by Story 3.6. The board call table now gives "Board: set status" to `ExecuteRequestUseCase` (`board-status`), not to `SyncBoardCommand` (`github.md:42`), which matches AD-11 (`ARCHITECTURE-SPINE.md:347`) and the AC's ban (`epics.md:1158`).

**G3 — `grade.readiness` requires a merge, but Story 3.4 grades at start.** Closed by Story 3.4. The record now has `trigger` (`start` or `merge`), and `previous` and `merge_pr` are required only when `trigger` is `merge` (`02-factory-records/grade.readiness.md:30-40`).

**G4 — Who writes `approved_by`, and when.** Closed by Story 3.5. AD-11 gives the runner "the `approved_by:` line of a merged Plan PR's work unit" (`ARCHITECTURE-SPINE.md:344`), and `done_diff_only` limits the Plan PR commit to that one line (`shared-domain.md:56`).

**G5 — A Plan PR cannot satisfy the generic merge path.** Closed by Story 3.5. `merge` now needs only `pr` and `sha`, with `work_unit` for a Plan PR (`03-ingress-api/rpc/agent.request.md:31-36`), and `modules.md:150` gives the Plan PR its own branch: Decision Record instead of a grade, `plan_pr_only`, one `approved_by` commit, no `done` commit, then `SyncBoardCommand`.

**G6 — The Plan-PR-glob check has no named rule.** Closed by Story 3.5. `plan_pr_only` is in the pure-rule table (`shared-domain.md:57`), and `CF412` names the refusal (`error-codes.md:40`).

**G7 — `stories.yaml` and the other BMAD files have no schema in the design package.** Closed by Stories 3.2 and 3.3. `06-data-modeling/README.md:43-58` lists every BMAD file, its flow and its writer, and says the Factory reads them and never writes them.

**G8 — `anchor` has no format, and the drift check needs one.** Closed by Story 3.1. "Blueprint section hash" fixes the slug, the section bounds, the ATX-only rule, the fenced-block rule and the hash (`shared-domain.md:63-76`).

**G9 — The readiness check scripts are unnamed.** Closed by Story 3.4. `shared-domain.md:81-94` gives one id, tier and pass condition per check.

**G10 — The GitHub watch does not name Plan PRs.** Closed by Story 3.5. `github-watch.json` has `plan_prs` (`06-data-modeling/github-watch.schema.json:59-78`), `WatchGitHubUseCase` writes it (`modules.md:215`), and D21 names Plan PRs (`designs/README.md:230`).

**G11 — `request.submitted` has two writers and two modules.** Closed by Story 3.5. The record doc names the runner as writer and `delivery` as module (`02-factory-records/request.submitted.md:8-9`).

**G12 — `PlanRepository` is not wired.** Closed by Story 3.1. `shared-domain.md:110` names the implementation, the three methods and the never-write rule; `06-data-modeling/README.md:46` and `modules.md:197` name the readers. The port returns `Story` and `WorkUnit` entities (`shared/domain/repositories/plan_repository.py`).

## 11. Definition of done for the epic

- [x] `factory-plan.yaml` validates against `factory-plan.schema.json`, and `CF610` names every plan fault the catalogue lists: a duplicate Story or work-unit id, a `depends_on` naming no Story, a dependency cycle, a Story listed before its dependency, a Story id or unit that does not match its flow, an ambiguous spec file, and a schema violation.
- [x] `PlanRepository` reads both flows, finds a Story's spec by AD-6 path or prefix, and writes nothing (test: a read leaves `git status` clean).
- [x] A quick requirement produces `SPEC.md`, `stories.yaml` with no `status`, story specs, and one `flow: quick` unit with a reason.
- [x] A project requirement produces `epics.md`, `sprint-status.yaml`, one `epic-<N>-context.md` per new Epic, and its Stories in BMAD order.
- [x] A unit with a setting of `""` gets one `kind: setup` Story; a grade below Silver gets one setup Story per missing item; each sits before every feature Story.
- [x] The Plan PR body opens with the read-back, one gap list, and the always-review areas or the "none named" note.
- [x] A Plan PR merges only with a `decision.recorded` for that PR and head SHA, and only when every changed path is a Plan PR glob; refusals write `request.refused` with `CF401` or `CF412`.
- [x] The merge posts `factory/graded` on the merged SHA, squash-merges, and writes `request.done` with an `outside_key`.
- [x] Two Plan PRs never merge at once; a `sprint-status.yaml` conflict returns the PR to the PO.
- [x] `SyncBoardCommand` creates one issue per Story with `factory:story`, adds each to the board, caches ids in `board.json`, writes no status, and a second run adds nothing.
- [x] `HTTP 403` on a user-owned board switches to the PAT, or records a health problem with GitHub's message.
- [ ] A Blueprint Change PR targets `main`, carries only Blueprint globs, has a plain summary first, and only the User merges it.
- [x] A PO draft in `holdouts/` is write-only on a `blueprint/*` branch. The read deny `CF203` is Story 4.6's (Epic 4).
- [ ] A new `main` SHA triggers `main` → `staging`, a PO wake, and a Plan PR for the affected Stories.
- [x] `ruff format --check`, `ruff check`, `pytest` and the installer tests pass for Stories 3.1–3.6 and 3.8.
- [x] Each done Story has a UAT case in `tests/uat/`, run on the VM, with the result in `## Verification`; a Story with no user-visible surface records that instead.
