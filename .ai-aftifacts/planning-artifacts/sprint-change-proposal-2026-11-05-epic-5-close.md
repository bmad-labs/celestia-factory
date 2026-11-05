# Correct Course — Epic 5 close: design rows the nine Stories deferred

- Date: 2026-11-05
- Trigger: every `deferred:` entry in `spec-5-1` … `spec-5-9` whose blocker is the design package, checked against `main` at `18c5c83`.
- Mode: Batch
- Status: **Proposed — not applied.** No file under `designs/`, `epics.md`, the spine or the code tree is changed by this document.
- Scope: design-package text and schemas, two sequence diagrams, and two `epics.md` sentences. No new AD. No rename. One new decision row (D29), one new error code (`CF414`), five record-shape changes (four schemas plus one inbox enum), one new record kind (`review.thread`), one config key (`test_command`), one result field (`packet`), one check-run field (`external_id`).
- User review pack: `sprint-change-proposal-2026-11-05-epic-5-close.html`

## 1. Issue Summary

Epic 5 built the review, grade and merge path. Nine Stories each met a design row that did not describe what the code had to do, and recorded it in their `deferred:` frontmatter instead of editing the design package. Epic 5 closes with 42 open rows. They fall into five kinds:

1. **A row names fewer checks or methods than the code has.** The claim row lists four readiness checks; `can_claim` answers seven. The `GitHubApi` row lists nine methods; the interface has twenty-two.
2. **A row promises a field or a record that does not exist.** The PR Grade needs a per-flag `path`, but `CheckRun` carries no `output`. The readiness record cannot name the merge that lowered the grade.
3. **A row gives a write or a read to the wrong actor.** The canon gives `merging → claimed` to the Delivery Manager; the runner writes it. The sequence diagram gives the Silver Escalation to the Delivery Manager; the runner opens it.
4. **A contract is missing for something Epic 5 introduced.** The check-run names are the interface between CI and the PR Grade, and no design row names them.
5. **A sentence describes a PR-only CI trigger** while the workflow now also runs on a push to `staging`.

Each clause below was re-read from the file at `18c5c83`. The register in `deferred-work.md` is used only to check the list; where its line numbers differ from the file, the file wins and the difference is named in §6.

Tier meaning, per the leader skill:

| Tier | Who applies it | Test |
| --- | --- | --- |
| `doc` | Leader, without a decision | A wording or list correction that changes no shape. |
| `detail` | Leader, without a decision | A correction inside a shape an approval-tier line already fixes; the clause quotes that boundary line. |
| `contract` | The User | A shape changes: a schema field, a state writer, an enum, an error code, a config key, an API promise, or a test that pins one. |

## 2. Clause Counts

| Tier | Clauses |
| --- | --- |
| `doc` | 16 |
| `detail` | 6 |
| `contract` | 20 |
| **Total** | **42** |

Twenty contract clauses need the User: C02, C03, C04, C06, C11, C12, C20, C21, C22, C23, C24, C26, C27, C28, C33, C36, C39, C40, C41, C42. They form sixteen decisions, because C22, C23 and C24 are one decision, C36 and C40 are one decision, and C33 and C41 are one decision. The decision list is §5.

## 3. Clauses by File

### 3.1 `designs/README.md`

#### C01 — `README.md:163`, the claim row omits three checks

- Tier: `detail`
- Stories: 4.8, 4.9, 5.5
- Blocks: no. The code already refuses; only the row is short.
- Boundary: `01-project-structure/error-codes.md:41` already says "the message names the failed check", so the list may grow without a new code or message shape.

OLD:

```
| — | `claimed` | DM picks the next ready Story, after `can_claim` answers yes in this order: the Story is in `factory-plan.yaml` (`CF411`); its work unit has `approved_by`, every `depends_on` Story is `done`, no running Story has overlapping `touches`, and no other Lab holds it (each `CF413`); the Factory is not paused (`CF410`); budget and plan limits are under 90 % (`CF408`, `CF409`) | DM |
```

NEW:

```
| — | `claimed` | DM picks the next ready Story, after `can_claim` answers yes in this order: the Story is in `factory-plan.yaml` (`CF411`); its work unit has `approved_by`, every `depends_on` Story is `done`, no running Story has overlapping `touches`, and no other Lab holds it (each `CF413`); the Story has spent fewer than 3 Lab loops, its Review Cycle count is under 5 or a `rescue` Escalation the User answered covers it, and the Lab holds fewer than 2 other parked Stories (each `CF413`); the Factory is not paused (`CF410`); budget and plan limits are under 90 % (`CF408`, `CF409`) | DM |
```

Evidence: `shared/domain/rules/can_claim.py:103-140` answers `lab_loop`, `review_cycle` and `parked`; `ARCHITECTURE-SPINE.md:519` sets the parked cap; `epics.md:54` sets the loop cap; `epics.md:62` sets the Review Cycle cap.

#### C02 — `README.md:178`, the runner writes `merging → claimed`

- Tier: `contract`
- Story: 5.7
- Blocks: no for the build; blocks the state machine reading as one writer per row.
- Decision: D2 in §5.

OLD:

```
| `merging` | `claimed` | Merge refused `stale-base`; the Lab rebases (no Review Cycle) | DM |
```

NEW, one row split in two so each writer is named:

```
| `merging` | `claimed` | Merge refused `stale-base`; the Lab rebases (no Review Cycle) | DM |
| `merging` | `claimed` | Merge refused for any other reason (`CF401`); the runner writes the move as the refused request's last step, so the Story never sits at `merging` | runner |
```

Evidence: `modules/delivery/usecases/execute_request_usecase.py:983-1000` writes it as the runner; `shared/domain/entities/run.py` gives `merging → claimed` to the Delivery Manager only. Without the row a refused `CF401` merge strands the Story at `merging`, where no allowed move reaches `grading` again.

#### C03 — `README.md:237`, the CI check-run contract has no decision row

- Tier: `contract`
- Stories: 5.1, 5.6, 5.9
- Blocks: no for the build; blocks a reader who must know which run name is the gate.
- Decision: D3 in §5.

OLD: the decision table ends at `D28`:

```
| D28 | Stack presets: the installer asks for the product's stack (`node`, `python`, `go`, `other`). The preset sets the stack settings: `app_start_command` and the `quality.toml` check commands. `other` leaves them `""` (not set). A not-set stack setting never refuses the start: the PO Agent plans a `kind: setup` Story that reads the repo and sets them, and its PR targets `main`, so the User merges it. Until then CI reports a not-set check as failed "not set". User and account settings keep no preset and still refuse the start with `CF604`. A re-install replaces Factory-owned folders and never touches `config/` | User, 2026-10-31 | `01-project-structure/configuration.md`; `06-data-modeling/quality.schema.json`, `factory-config.schema.json`; epics Stories 1.2, 1.3, 1.7, 3.4, 5.1 |
```

NEW: the same row unchanged, then one row:

```
| D29 | The Quality Contract's check-run names are the interface between CI and the PR Grade: `factory-quality` is the gate, `factory-quality/<check>` one per check, `factory-quality/contract` the contract check, `factory-quality/tests` the tests, and `quality-weakened` the carrier that holds every weakening finding. Every Factory check run carries `external_id: factory-quality:<sha>`, which is how the runner tells its own run from another workflow's run of the same name | agent default | `04-egress-api/github.md`; `workflows/factory-quality.yml`; `01-project-structure/configuration.md` |
```

Evidence: `shared/domain/rules/quality_contract.py:17-22` holds the names; `quality_app.py:252` builds each check-run body; `workflows/factory-quality.yml:1` states the PR and `staging` triggers. The workflow posts no `external_id` today.

#### C04 — `README.md:221`, D12's read half contradicts the secrets deny

- Tier: `contract`
- Story: 5.4
- Blocks: no; the DM reads the thread from the record.
- Decision: D4 in §5.

OLD:

```
| D12 | Agents read GitHub with `gh` in `Bash`, `GH_TOKEN` from `~/.celestia/<repo>/secrets/app-token` (MVP: readable, accepted risk). A `PreToolUse` tripwire denies `gh` write subcommands; writes go through `celestia` commands | User, 2026-10-30 | `04-egress-api/`, `05-claude-code-integration/` |
```

NEW, if the User takes option A (the built behaviour):

```
| D12 | Agents do not call GitHub themselves. The runner reads GitHub with `gh` and the installation token in `GH_TOKEN`, and delivers what an Agent needs as an `inbox.item`; `secrets/` stays denied to every Role but the App Validator. A `PreToolUse` tripwire still denies `gh` write subcommands; writes go through `celestia` commands | User, 2026-10-30, amended 2026-11-05 | `04-egress-api/`, `05-claude-code-integration/` |
```

NEW, if the User takes option B (keep the permission):

```
| D12 | Agents read GitHub with `gh` in `Bash`. The runner exports `GH_TOKEN` from `~/.celestia/<repo>/secrets/app-token` into each shared Agent session and allows `Read` on that one file (MVP: accepted risk); every other path under `secrets/` stays denied. A `PreToolUse` tripwire denies `gh` write subcommands; writes go through `celestia` commands | User, 2026-10-30, amended 2026-11-05 | `04-egress-api/`, `05-claude-code-integration/` |
```

Evidence: `modules/sessions/usecases/session_environment.py:36-40` drops every secret-looking name; `shared/domain/rules/render_settings.py:60-67` denies `secrets/` to every Role but the App Validator. `04-egress-api/github.md:4-5` still says "Agents read GitHub with `gh` too (D12)".

### 3.2 `designs/01-project-structure/error-codes.md`

#### C05 — `error-codes.md:41`, `CF413` names four checks

- Tier: `detail`
- Stories: 4.8, 4.9, 5.5
- Blocks: no.
- Boundary: `ARCHITECTURE-SPINE.md:519` sets the parked cap and `epics.md:54` the loop cap, so the checks already exist upstream.

OLD:

```
| refused | CF413 | `STORY_NOT_READY` | This Story is not ready to start; the message names the failed check: `approved_by`, a dependency that is not `done`, an overlapping `touches` list, or another Lab that holds it | `celestia run set claimed`, `can_claim` |
```

NEW:

```
| refused | CF413 | `STORY_NOT_READY` | This Story is not ready to start; the message names the failed check: `approved_by`, a dependency that is not `done`, an overlapping `touches` list, another Lab that holds it, the Lab loop cap, the Review Cycle cap, or the Lab's parked-Story cap | `celestia run set claimed`, `can_claim` |
```

Evidence: `can_claim.py:103-140`; the messages name `lab_loop`, `parked` and the cycle count.

#### C06 — `error-codes.md:41`, no code for a verdict on a SHA that is not the PR head

- Tier: `contract`
- Story: 5.3
- Blocks: no; the call is accepted today.
- Decision: D5 in §5.

OLD: the `CF413` row above (after C05), then `CF501`:

```
| failed | CF501 | `GITHUB_UNAVAILABLE` | GitHub did not answer; call again with the same request id | `GitHubGhApi` |
```

NEW: the `CF413` row unchanged, then:

```
| refused | CF414 | `VERDICT_SHA_NOT_HEAD` | This SHA is not the PR head; review the head, or ask the DM to re-grade | `celestia review verdict` |
```

Evidence: `error-codes.md` has no such code; `04-egress-api/github.md:59-62` posts the review at the caller's `sha` without reading the head; `GitHubApi.read_pr` answers `head_sha`. `CF414` is free: the 4xx block ends at `CF413`.

### 3.3 `designs/01-project-structure/shared-domain.md`

#### C07 — `shared-domain.md:123`, the `GitHubApi` row lists nine of twenty-two methods

- Tier: `doc`
- Stories: 5.2, 5.3, 5.4, 5.6, 5.8, 5.9
- Boundary: `ARCHITECTURE-SPINE.md:448` — "Grades are computed only from results keyed by SHA: CI checks … App Validator results, and the Review Lead verdict" — decides that these reads exist.

OLD:

```
| `GitHubApi` | `GitHubGhApi` (`gh` subprocess; token mint by one HTTPS call) | `open_pr(...)`, `post_review(pr, sha, findings)`, `comment(...)`, `open_issue(...)`, `close_issue(n)`, `merge(pr, sha, subject)`, `post_check(sha, name, conclusion)`, `board_set(item, project_id, field_id, value)`, `find_by_key(key)` |
```

NEW:

```
| `GitHubApi` | `GitHubGhApi` (`gh` subprocess; token mint by one HTTPS call) | `find_pr(branch)`, `open_pr(...)`, `read_pr(n)`, `open_pulls()`, `merge_pr(pr, sha, subject)`, `find_comment(n, key, review_thread)`, `comment(n, body, in_reply_to)`, `issue_comments(n)`, `pull_comments(n)`, `pull_reviews(n)`, `pull_comment_bodies(n)`, `review_comments(n, review_id)`, `find_review(n, sha, body)`, `create_review(n, review)`, `check_runs(sha)`, `pull_for_commit(sha)`, `post_check_run(name, sha, external_id, title, summary)`, `find_issue(key)`, `open_issue(...)`, `close_issue(n)`, `issue_author(n)`, `main_sha()`, `bot_login()`, `board_read(...)`, `board_create_field(...)`, `board_add_item(...)`, `board_set(...)`, `board_set_single_select(...)` |
```

Evidence: `shared/domain/apis/github_api.py:31-157`. `post_review` and `merge` do not exist; `create_review` and `merge_pr` do.

#### C08 — `shared-domain.md:124`, the `GitApi` row names a method that does not exist

- Tier: `doc`
- Story: 5.7
- Boundary: `ARCHITECTURE-SPINE.md:451` — "The runner pushes the status-only `done` commit" — decides the commit call must carry trailers.

OLD:

```
| `GitApi` | `GitCliApi` | `is_repository(path)`, `remote_url(path) -> str \| None`, `clone(url, path, token)`, `clone_local(source, path, url)`, `fetch(path, token)`, `ref_sha(path, ref)`, `create_root_branch(path, branch, message, author)`, `worktree_prune(path)`, `exclude(path, pattern)`, `worktree_add(path, worktree, branch, start)`, `worktree_add_detached(path, worktree, ref)`, `reset_hard(path, ref)`, `merge(path, ref, author) -> list[str]` (conflicting paths after an abort; empty when merged), `worktree_remove(path)`, `status(path) -> list[FileChange]`, `restore(path, file)`, `commit_all(path, message, author)`, `commit(path, message, trailers)`, `push(path, branch, token)`, `rebase(path, onto, author)`, `head(path)`, `diff(base, head)` |
```

NEW:

```
| `GitApi` | `GitCliApi` | `is_repository(path)`, `remote_url(path) -> str \| None`, `clone(url, path, token)`, `clone_local(source, path, url)`, `fetch(path, token)`, `ref_sha(path, ref)`, `create_root_branch(path, branch, message, author)`, `worktree_prune(path)`, `exclude(path, pattern)`, `worktree_add(path, worktree, branch, start)`, `worktree_add_detached(path, worktree, ref)`, `reset_hard(path, ref)`, `merge(path, ref, author) -> list[str]` (conflicting paths after an abort; empty when merged), `worktree_remove(path)`, `worktree_ignored(path)`, `status(path) -> list[FileChange]`, `restore(path, file)`, `commit_all(path, message, author, trailers)`, `push(path, branch, token)`, `rebase(path, onto, author)`, `head(path)`, `diff(base, head, paths=None)` |
```

Evidence: `shared/domain/apis/git_api.py` carries `commit_all(worktree, message, author, trailers)`, `worktree_ignored(path)` and a `paths` argument on `diff`; no `commit` exists.

#### C09 — `shared-domain.md:47`, `risk_flags` claims a Blueprint dependency list that no record holds

- Tier: `doc`, applied with C39
- Story: 5.6
- Boundary: `epics.md:1587` is the line C39 changes. This clause only makes the rule table agree with it.

OLD:

```
| `risk_flags` | diff, `always_review` globs, Blueprint-planned dependencies, Quality Contract diff → list of flags | FR-33, AD-18 |
```

NEW:

```
| `risk_flags` | diff, `always_review` globs, Quality Contract diff → list of flags; an added dependency always raises `unplanned-dependency`, and the Delivery Manager states in the PR thread why a planned one is planned | FR-33, AD-18 |
```

Evidence: `06-data-modeling/factory-plan.schema.json` holds no dependency list; `configuration.md:15` holds none; `epics.md:1589` currently says a planned dependency raises no flag (C39).

#### C10 — `shared-domain.md:48`, no `silver_review` rule row

- Tier: `doc`
- Story: 5.8
- Boundary: `epics.md:1633-1635` — "each new User review or comment becomes an `inbox.item` (`user-review`)" — decides the rule exists.

OLD: the rule table has `readiness_grade` at `:48` and `can_claim` at `:49`:

```
| `readiness_grade` | repo file checks, CI on `staging`, holdout results on the `staging` SHA → `bronze`, `silver` or `gold` | FR-32 |
| `can_claim` | Story, plan, running Stories, budget, plan limits, `paused` → `yes` or the refusing code | FR-7, AD-13, AD-20 |
```

NEW: the same two rows, with one between them:

```
| `silver_review` | a Silver PR's reviews and comments, and the `github-watch.json` cursor → the new User reviews and comments, each with the PR number and the time | FR-33, D21 |
```

Evidence: `shared/domain/rules/silver_review.py:1-30`; `modules/publishing/usecases/watch_github_usecase.py` calls `pull_reviews` and `pull_comments`.

#### C11 — `shared-domain.md:62`, `holdouts/**` makes a README a scenario

- Tier: `contract`
- Stories: 5.6, 5.9
- Blocks: no; it costs the settle window every loop.
- Decision: D6 in §5.

OLD:

```
| `blueprint_parts` | file paths under the Blueprint folder → required parts missing (`CF604`), optional parts missing (one warning). A part is present when one path matches one glob: intent `intent/**`; PRD `prds/**`; architecture `architecture/**`; technical design `design/**` or `architecture/**/designs/**`; spec `**/SPEC.md` (optional); Holdout Scenarios `holdouts/**` (optional) | FR-1, AD-9 |
```

NEW:

```
| `blueprint_parts` | file paths under the Blueprint folder → required parts missing (`CF604`), optional parts missing (one warning). A part is present when one path matches one glob: intent `intent/**`; PRD `prds/**`; architecture `architecture/**`; technical design `design/**` or `architecture/**/designs/**`; spec `**/SPEC.md` (optional); Holdout Scenarios `holdouts/<story-id>-<scenario>.md` for a Story and `holdouts/staging-<scenario>.md` for `staging` (optional; any other file under `holdouts/`, such as `README.md`, is not a scenario) | FR-1, AD-9 |
```

Evidence: `shared/domain/rules/staging_readiness.py` reads every file under `holdouts/**` as a scenario stem; a `README.md` then expects a result that no run records. The same naming rule gives the PR Grade the Story's planned scenario set, so C27 and this clause close 5.6's first deferral together.

### 3.4 `designs/01-project-structure/configuration.md`

#### C12 — `configuration.md:29-32`, the stack preset cannot name a test command

- Tier: `contract`
- Story: 5.1
- Blocks: no; `quality_app.py` sniffs the manifest.
- Decision: D7 in §5.

OLD:

```
**Stack presets (D28).** The installer asks for the product's stack: `node`, `python`, `go` or `other`. The preset sets
the stack settings: `app_start_command` and the `quality.toml` check commands. `other` leaves them `""` (not set). A
not-set stack setting never refuses the start; the PO Agent plans a setup Story that sets it by a PR to `main`. A
required key that is `""` counts as empty, whatever its type, and refuses the start with `CF604`.
```

NEW:

```
**Stack presets (D28).** The installer asks for the product's stack: `node`, `python`, `go` or `other`. The preset sets
the stack settings: `app_start_command`, `test_command` and the `quality.toml` check commands. `test_command` is the
command the Quality Contract runs as its `tests` check, so a repo whose entry point is not the stack default names it
here. `other` leaves them `""` (not set). A
not-set stack setting never refuses the start; the PO Agent plans a setup Story that sets it by a PR to `main`. A
required key that is `""` counts as empty, whatever its type, and refuses the start with `CF604`.
```

Evidence: `quality_app.py` sniffs `npm test`, `uv run pytest` or `go test ./...` from a manifest; the `quality.toml` schema has no key for it.

#### C13 — `configuration.md:58`, no row says config load refuses a shared model

- Tier: `doc`
- Story: 5.2
- Boundary: `epics.md:1510` — "a Review Lead Profile with the same model as the Dev Agent Profile is refused" — decides the refusal.

OLD:

```
Helper subagents: Haiku 5.5, effort `low`, `autoCompactWindow: 100000` in their agent definition (the Haiku price step
at 100K, R44). The Review Lead's model differs from the Dev Agent's (T8).
```

NEW:

```
Helper subagents: Haiku 5.5, effort `low`, `autoCompactWindow: 100000` in their agent definition (the Haiku price step
at 100K, R44). The Review Lead's model differs from the Dev Agent's (T8). Config load refuses the two Profiles when
their `model` values are equal (`CF608`, and the message names both files and the key).
```

Evidence: `shared/domain/rules/render_settings.py` and the config loader; `epics.md:1510`.

#### C14 — `configuration.md:73-74`, `quality.toml` omits `rule` and the output contract

- Tier: `doc`
- Story: 5.1
- Boundary: `06-data-modeling/quality.schema.json:20-21` requires `command` and `rule`, so the key already exists.

OLD:

```
| `checks.<name>.command` | string | Lint, types, coverage on changed lines, duplication, architecture rules (AD-18). From the stack preset; `""` = not set (D28) |
| `checks.<name>.threshold` | number or string | Pass line; only the User loosens it |
```

NEW:

```
| `checks.<name>.command` | string | Lint, types, coverage on changed lines, duplication, architecture rules (AD-18). From the stack preset; `""` = not set (D28) |
| `checks.<name>.rule` | string | How the command's answer is read: `zero` (exit 0), `min` or `max` (a number at or above/below `threshold`), or `no-new` (no number worse than the base). The measured value is the last number on stdout |
| `checks.<name>.threshold` | number or string | Pass line for `min`, `max` and `no-new`; only the User loosens it |
```

Evidence: `quality.schema.json:28-44`; `quality_contract.py` reads the last number on stdout and requires exit 0 for `zero` and `min`/`max`.

#### C15 — `configuration.md:85`, `READINESS_SETTLE_WINDOW` has no value

- Tier: `doc`
- Story: 5.9
- Boundary: `epics.md:1656` — Gold needs "CI passing on `staging` + all Holdout Scenarios passing" — decides that the grade must wait for both.

OLD: the fixed-timings table has this row and then the parked cap:

```
| Health digest | every 15 min | FR-27, C32 |
| Parked Stories per Lab | 2 | AD-20 |
```

NEW: the same rows, with one between them:

```
| Health digest | every 15 min | FR-27, C32 |
| Readiness settle window | 30 min (`READINESS_SETTLE_WINDOW`) | D2: a slow CI run or Holdout sweep must not be graded as a drop; after the window the grade uses what exists and names what was unsettled |
| Parked Stories per Lab | 2 | AD-20 |
```

Evidence: `shared/domain/constants/timings.py:22` is `timedelta(minutes=30)`; `grade_readiness_usecase.py:68,198-200`.

### 3.5 `designs/01-project-structure/README.md`

#### C16 — `README.md:78-82`, the app tree lists four apps; there are five

- Tier: `doc`
- Story: 5.1
- Boundary: `epics.md:1476` — the workflow "runs the tests and every check" — decides the app exists.

OLD:

```
│   │   └── apps/                        # one composition root per process (guide's main + app.module)   NEW
│   │       ├── runner_app.py
│   │       ├── hook_app.py
│   │       ├── statusline_app.py
│   │       └── cli_app.py
```

NEW:

```
│   │   └── apps/                        # one composition root per process (guide's main + app.module)   NEW
│   │       ├── runner_app.py
│   │       ├── hook_app.py
│   │       ├── statusline_app.py
│   │       ├── quality_app.py           # Quality Contract I/O in CI (Story 5.1)
│   │       └── cli_app.py
```

Evidence: `runtime/celestia/apps/quality_app.py`; `workflows/factory-quality.yml:96-100` runs it.

### 3.6 `designs/01-project-structure/modules.md`

#### C17 — `modules.md:150`, the merge row promises four commands another Story sends

- Tier: `doc`
- Story: 5.7
- Boundary: `epics.md:1651` gives the readiness grade to Story 5.9; `epics.md:1807-1810` gives `cost.summary` to Story 7.1; the Wiki publish and Epic restart are Stories 7.7 and 6.3.

OLD:

```
| — `merge` | inside `ExecuteRequestUseCase` | Gold, or Silver + Decision Record, at the graded SHA; `stale-base` check (`staging_move_harmless`); `done` commit (`done_diff_only`); `factory/graded`; squash merge; writes `merging`, `merged`. After commit: `SummarizeStoryCostCommand`, readiness grade, `PublishWikiCommand` and `EpicRestartCommand` (Retro PR). If lost: `ReconcileRunsUseCase` replays from the last record; outside-action keys find done work. A Plan PR takes AD-16's Plan branch: a Decision Record at the head SHA instead of a grade (`CF401`), `plan_pr_only` (`CF412`), one `approved_by` commit, no `done` commit. The board sync is not sent from this path: `publishing`'s loop timer runs it when the board is behind the last Plan merge, so board writes never hold the DM's answer | |
```

NEW:

```
| — `merge` | inside `ExecuteRequestUseCase` | Gold, or Silver + Decision Record, at the graded SHA; `stale-base` check (`staging_move_harmless`); `done` commit (`done_diff_only`); `factory/graded`; squash merge; writes `merging`, `merged`; removes the Story worktree. After commit: no other command from this path — `cost.summary` belongs to Story 7.1, the readiness grade to the `delivery` loop (Story 5.9), the Wiki publish to Story 7.7 and the Epic restart to Story 6.3, and each Story sends its own. If lost: `ReconcileRunsUseCase` replays from the last record; outside-action keys find done work. A Plan PR takes AD-16's Plan branch: a Decision Record at the head SHA instead of a grade (`CF401`), `plan_pr_only` (`CF412`), one `approved_by` commit, no `done` commit. The board sync is not sent from this path: `publishing`'s loop timer runs it when the board is behind the last Plan merge, so board writes never hold the DM's answer | |
```

Evidence: `execute_request_usecase.py:680-683` sends only the board status and the worktree remove; the other four commands have no caller in this path.

#### C18 — `modules.md:157` and `:164`, no readiness loop entry

- Tier: `doc`
- Story: 5.9
- Boundary: `epics.md:1651` — "**Given** a merge to `staging`" — decides the grade fires without a DM request.

OLD at `:157`:

```
| `GradeReadinessUseCase` | `GradeReadinessHandler` | Grades `staging` (`readiness_grade`); writes `grade.readiness`; on a drop `WakeAgentCommand` to the DM | `GradePresenter` |
```

NEW at `:157`:

```
| `GradeReadinessUseCase` | `GradeReadinessHandler`; the `delivery` `loop` entry `readiness` on the fetched `origin/staging` tip | Grades `staging` (`readiness_grade`) after the check runs and the staging Holdout results settle, or after `READINESS_SETTLE_WINDOW`; writes `grade.readiness`; on a settled drop `WakeAgentCommand` to the DM | `GradePresenter` |
```

OLD at `:164`:

```
| `GradeReadinessCommand` | `control` at start, after `SyncStagingCommand`; this module after a merge | Delegates to `GradeReadinessUseCase`; the handler names the SHA it graded from the merge tree's `HEAD` | `{trigger, blueprint?, previous?, merge_pr?}` |
```

NEW at `:164`:

```
| `GradeReadinessCommand` | `control` at start, after `SyncStagingCommand`; this module's `loop` entry `readiness` after a merge | Delegates to `GradeReadinessUseCase`; the handler names the SHA it graded from the merge tree's `HEAD`, and the loop entry fetches `origin` and grades each merge whose record is absent | `{trigger, blueprint?, previous?, merge_pr?}` |
```

Evidence: `delivery_controller.py` and `delivery_module.py` register the `readiness` loop entry; `execute_loop` fetches `origin/staging`.

#### C19 — `modules.md:285`, the verdict row writes no inbox item and has no demoted case

- Tier: `doc`
- Story: 5.4
- Boundary: `epics.md:1633-1635` — each new User review or comment becomes an inbox item — and `epics.md:1522` — a finding with no line becomes its own PR comment.

OLD:

```
| `SubmitVerdictUseCase` | `agent.review.verdict` | Review Lead only; refuses before CI and validation passed (`CF304`); posts one GitHub review with one inline comment per finding, then writes the verdict file (D5). If lost: retry; the key finds the review | `VerdictResponse` |
```

NEW:

```
| `SubmitVerdictUseCase` | `agent.review.verdict` | Review Lead only; refuses before CI and validation passed (`CF304`); posts one GitHub review with one inline comment per finding (a finding with no line, or a review GitHub refused with `HTTP 422`, becomes a PR comment), then writes the verdict file (D5) and one `inbox.item` of `item: verdict` to the DM whose `ref` is the verdict file. If lost: retry; the key finds the review | `VerdictResponse` |
```

Evidence: `execute_request_usecase.py:477-499` writes the inbox item; `04-egress-api/github.md:85`; `epics.md:1522`.

#### C20 — `modules.md:99`, the health digest has no `stuck-review` check

- Tier: `contract`
- Story: 5.5
- Blocks: no; the fifth cycle can end in silence.
- Decision: D8 in §5.

OLD:

```
| `RunHealthDigestUseCase` | timer `loop`, every 15 min | Runs the digest script; writes `health.digest`; on a problem `WakeAgentCommand` to the DM (FR-27). If lost: the next digest | `ClockResponse` |
```

NEW:

```
| `RunHealthDigestUseCase` | timer `loop`, every 15 min | Runs the digest script; writes `health.digest`; on a problem `WakeAgentCommand` to the DM (FR-27). The checks are `stuck-lab`, `stale-claim`, `dependency-changed`, `staging-failing`, `health-problem` and `stuck-review`: a Story in `reviewing` whose `review_cycle` is at the cap and whose run has not moved for `HEALTH_STALL_WINDOW`. If lost: the next digest | `ClockResponse` |
```

OLD at `P_HEALTH.schema.json:26-35` and `health.digest.md:28`:

```
            "enum": [
              "stuck-lab",
              "stale-claim",
              "dependency-changed",
              "staging-failing",
              "blocked-session",
              "hung-session",
              "health-problem"
            ]
```

```
|  | `check` | string | Yes | Values: `stuck-lab`, `stale-claim`, `dependency-changed`, `staging-failing`, `blocked-session`, `hung-session`, `health-problem` |
```

NEW: the same enum with `"stuck-review"` after `"health-problem"`, and the same table row with `stuck-review` added after `health-problem`.

Evidence: `shared/domain/rules/health_digest.py` reports the five other checks; `P_HEALTH.schema.json:26-35` closes the enum.

### 3.7 `designs/02-factory-records/`

#### C21 — `P_GRADE_PR.schema.json:7-14`, no merge-base field

- Tier: `contract`
- Story: 5.6
- Blocks: no; `CF402` still refuses a moved base.
- Decision: D9 in §5.

OLD, the required block and `sha`:

```
  "required": [
    "story_id",
    "pr",
    "sha",
    "grade",
    "failed_checks",
    "risk_flags"
  ],
```

NEW:

```
  "required": [
    "story_id",
    "pr",
    "sha",
    "base_sha",
    "grade",
    "failed_checks",
    "risk_flags"
  ],
```

and after the `sha` property:

```
    "base_sha": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/sha",
      "description": "The `staging` commit the diff was graded against (the merge base)"
    },
```

Evidence: `P_GRADE_PR.schema.json:8-24`; `execute_request_usecase.py` reads `staging` for the diff and stores no base.

#### C22 — `P_GRADE_READINESS.schema.json:32-35`, no field names the merge that lowered the grade

- Tier: `contract`, **your decision**
- Story: 5.9
- Blocks: no; AC 3 is satisfiable across the drop and the rise record.
- Decision: D10 in §5.

OLD:

```
    "merge_pr": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/prNumber",
      "description": "The merge that triggered the grade; absent at start"
    },
```

NEW:

```
    "merge_pr": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/prNumber",
      "description": "The merge that triggered the grade; absent at start"
    },
    "lowered_by_pr": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/prNumber",
      "description": "The merge that lowered the grade since `previous`; set on the first grade that comes back up, and absent when no drop is open"
    },
```

Evidence: `P_GRADE_READINESS.schema.json:32-35,43-46`; `grade_readiness_usecase.py` compares to `previous` and writes `fix_story_id`, no lowering PR.

#### C23 — `P_GRADE_READINESS.schema.json:5`, one record per tip hides an earlier merge

- Tier: `contract`
- Story: 5.9
- Blocks: no; a drop names the newer merge.
- Decision: D10 in §5.

OLD: the schema description:

```
  "description": "Readiness Grade of staging at start or after a merge (FR-32)",
```

NEW:

```
  "description": "Readiness Grade of staging at start or after a merge (FR-32). One record per merge PR: the loop grades each merge whose record is absent, so two merges inside the settle window get two records and a drop names its own merge",
```

Evidence: `grade_readiness_usecase.py` keys one record by the tip SHA; `merge_pr` is the tip's PR.

#### C24 — `P_GRADE_READINESS.schema.json:43-46`, a Plan or Wiki rise names no fix

- Tier: `contract`
- Story: 5.9
- Blocks: no; `fix_story_id` is optional.
- Decision: D10 in §5.

OLD:

```
    "fix_story_id": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/storyId",
      "description": "Set on the grade that comes back up: the fix that restored it"
    }
```

NEW:

```
    "fix_story_id": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/storyId",
      "description": "Set on the grade that comes back up when a Story restored it"
    },
    "fix_pr": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/prNumber",
      "description": "Set on the grade that comes back up when a Plan PR or a Wiki publish, not a Story, restored it"
    }
```

Evidence: `execute_request_usecase.py:619-659` writes no run state for the Plan branch or the Wiki publish; `grade_readiness_usecase.py` reads the Story id from `run.state-changed` with `to: merged`.

#### C25 — `escalation.opened.md:35` and `P_ESCALATION_OPENED.schema.json:62`, the `pr` field is called Silver-only

- Tier: `doc`
- Story: 5.5
- Boundary: `epics.md:62` — a rescue Escalation shows "what was tried and where the Review Lead and the Lab disagree" — and the design's own rescue example carries `"pr": 42`.

OLD at `escalation.opened.md:35` and `:36`:

```
| `pr` | integer (prNumber) | No | Silver review: the PR |
| `sha` | string (sha) | No | Silver review: the graded SHA |
```

NEW:

```
| `pr` | integer (prNumber) | No | The PR the Escalation is about: the Silver PR, or the Story PR for a rescue |
| `sha` | string (sha) | No | The graded SHA the Escalation is about: the Silver SHA, or the Story PR head for a rescue |
```

OLD at `P_ESCALATION_OPENED.schema.json:60-67`:

```
    "pr": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/prNumber",
      "description": "Silver review: the PR"
    },
    "sha": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/sha",
      "description": "Silver review: the graded SHA"
    },
```

NEW:

```
    "pr": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/prNumber",
      "description": "The PR the Escalation is about: the Silver PR, or the Story PR for a rescue"
    },
    "sha": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/sha",
      "description": "The graded SHA the Escalation is about: the Silver SHA, or the Story PR head for a rescue"
    },
```

Evidence: `escalation.opened.md` "Rescue after 5 cycles" holds `"pr": 42`; the code writes it.

#### C26 — `P_INBOX_ITEM.schema.json:17-33`, no item kind for a thread reply

- Tier: `contract`
- Story: 5.4
- Blocks: no; AC 2's reply and AC 4's count are half-served.
- Decision: D11 in §5.

OLD:

```
      "enum": [
        "message",
        "help",
        "help-reply",
        "escalation-answer",
        "request-outcome",
        "build-result",
        "story-dispatch",
        "verdict",
        "notice",
        "daily-review",
        "health",
        "interview",
        "user-reply",
        "user-review",
        "user-issue"
      ],
```

NEW:

```
      "enum": [
        "message",
        "help",
        "help-reply",
        "escalation-answer",
        "request-outcome",
        "build-result",
        "story-dispatch",
        "verdict",
        "notice",
        "daily-review",
        "health",
        "interview",
        "user-reply",
        "user-review",
        "review-reply",
        "user-issue"
      ],
```

and the same value in `inbox.item.md:27`, after `user-review`:

```
| `item` | string | Yes | What waits. Values: `message`, `help`, `help-reply`, `escalation-answer`, `request-outcome`, `build-result`, `story-dispatch`, `verdict`, `notice`, `daily-review`, `health`, `interview`, `user-reply`, `user-review`, `review-reply`, `user-issue` |
```

Evidence: `WatchGitHubUseCase` polls issue comments and reviews, never a reply in a review thread; `github_api.py:114` carries `review_comments`.

#### C27 — `P_HOLDOUT_RESULT.schema.json:7-12`, no record carries an acceptance criterion

- Tier: `contract`
- Stories: 5.2, 5.6
- Blocks: no; the gate proves what the Validator wrote.
- Decision: D12 in §5.

OLD:

```
  "required": [
    "target",
    "scenario_id",
    "sha",
    "result"
  ],
```

NEW:

```
  "required": [
    "target",
    "sha",
    "result"
  ],
```

and after `scenario_id`:

```
    "criterion": {
      "type": "string",
      "minLength": 1,
      "description": "The Story acceptance criterion this record proves; exactly one of `scenario_id` and `criterion` is present"
    },
```

then one `anyOf` beside the existing `allOf`:

```
  "anyOf": [
    {
      "required": [
        "scenario_id"
      ]
    },
    {
      "required": [
        "criterion"
      ]
    }
  ],
```

and `holdout.result.md` gains the field, and `agent.holdout.result` accepts `criterion` in place of `scenario_id`. Evidence: `_catalog.json` holds no criterion kind; `skills/factory-validator/SKILL.md` step 10 records Scenarios only; `epics.md:1500` and `designs/README.md:168` demand every criterion.

#### C28 — `designs/README.md:112`, a new record kind `review.thread`; no record says a thread is agreed

- Tier: `contract`
- Stories: 5.4, 5.6
- Blocks: no; the DM judges the thread text.
- Decision: D13 in §5.

OLD: no such kind. `_catalog.json` holds 39 kinds, the last being `runner.sleep`.

NEW: add to `_catalog.json`, `P_REVIEW_THREAD.schema.json`, `review.thread.md`, and the record catalog in `designs/README.md` after `review.verdict`:

```
| `review.thread` | `runs/<story-id>/threads.jsonl` | log | DM, `celestia review thread` | One review thread's state: `{story_id, pr, comment_id, sha, agreed}`, agreed `true` when the DM and the Review Lead settled it |
```

Schema `P_REVIEW_THREAD` requires `story_id`, `pr`, `comment_id`, `sha`, `agreed`. The command and its use case are a follow-up Story; this clause names the record, its writer and the grade's read. Evidence: `P_VERDICT` carries findings and no per-thread state; `P_INBOX_ITEM` carries no thread; `epics.md:1577` makes "every thread is agreed" a precondition of the grade.

#### C29 — `review.verdict.md:42-47`, the error table has no row for a SHA that already has a verdict

- Tier: `doc`
- Story: 5.3
- Boundary: `designs/README.md:112` — `review.verdict` is "snap, written once" — decides the second write is refused.

OLD:

```
| Reader gets an unknown `kind` or field | Ignore it | — |
| Writer repeats a `request_id` with the same fields | Return the first record; write nothing | — |
| Writer repeats a `request_id` with different fields | Refuse | `CF104` |
| CI or the App Validator has not passed at this SHA | Refuse | `CF304` |
```

NEW: the same rows, plus one after the `CF104` row:

```
| A different `request_id` writes a PR SHA that already has a verdict | Refuse; answering the first verdict would tell the Review Lead its new verdict was posted | `CF104` |
```

Evidence: `find_review` docstring says a Factory review of the SHA whose body differs is `CF104`; the record doc omits it.

### 3.8 `designs/04-egress-api/github.md`

#### C30 — `github.md:36`, the check-run read carries no output or identity

- Tier: `detail`
- Stories: 5.1, 5.2, 5.6, 5.9
- Boundary: `P_GRADE_PR.schema.json:39-44` requires a `path` per flag, so the read must carry the carrier text; `epics.md:1587` makes `quality-weakened` a flag source.

OLD:

```
| CI results by SHA | `gh api repos/<r>/commits/<sha>/check-runs --paginate` | gate | `ExecuteRequestUseCase` (`grade`), `SubmitVerdictUseCase` (`CF304`) | `check_runs[].name`, `status`, `conclusion`, `app.slug` | — |
```

NEW:

```
| CI results by SHA | `gh api repos/<r>/commits/<sha>/check-runs --paginate` | gate | `ExecuteRequestUseCase` (`grade`), `SubmitVerdictUseCase` (`CF304`), `SetRunStateUseCase` (`reviewing`, `CF304`), `GradeReadinessUseCase` (`ci-green`) | `check_runs[].name`, `status`, `conclusion`, `app.slug`, `id`, `external_id`, `output.title`, `output.summary`, `started_at` | — |
```

Evidence: `shared/domain/types/github_objects.py:50-58` carries `name`, `status`, `conclusion`, `id` and no `output`; `pr_grade.py` names each flag from the diff because the carrier text is unreadable; `WorkflowRun` identity is `external_id` (C03).

#### C31 — `github.md:38`, the merge row promises a `--body` no row sources

- Tier: `doc`
- Story: 5.7
- Boundary: `ARCHITECTURE-SPINE.md:453` — the squash subject starts with the Factory Story id — and names no body.

OLD:

```
| Merge | `gh pr merge <n> --repo <r> --squash --match-head-commit <sha> --subject <title> --body <body>` | gate | `ExecuteRequestUseCase` (`merge`), `PublishWikiCommand` handler | exit code | `gh pr view` shows `mergedAt` set → done |
```

NEW:

```
| Merge | `gh pr merge <n> --repo <r> --squash --match-head-commit <sha> --subject <title>` | gate | `ExecuteRequestUseCase` (`merge`), `PublishWikiCommand` handler | exit code | `gh pr view` shows `mergedAt` set → done |
```

Evidence: `GitHubApi.merge_pr` sends no body; GitHub composes the squash body from the commits; the Field sources table names `--match-head-commit` and `--subject` only.

#### C32 — `github.md:45` and `:95`, a waiting Silver PR costs two reads

- Tier: `detail`
- Stories: 5.4, 5.8
- Boundary: `epics.md:1633-1635` — "each new User review or comment" — decides that reviews and comments are both read.

OLD at `:45`:

```
| Watch PRs that wait for the User (Silver, Plan) | `gh pr view <n> --repo <r> --json reviews,comments` | gate | `WatchGitHubUseCase` | `reviews[]`, `comments[]` by the User | — |
```

NEW at `:45`:

```
| Watch PRs that wait for the User (Silver, Plan) | `gh pr view <n> --repo <r> --json comments`; `gh api repos/<r>/pulls/<n>/reviews --paginate` | gate | `WatchGitHubUseCase` | `comments[]` by the User; `reviews[].id`, `author.login`, `state`, `submittedAt` | — |
```

OLD at `:95`:

```
so one head gets one sync. Cost: about 3 + (open Escalations) + (waiting Silver PRs) + (open Plan PRs) `gh` calls a minute.
```

NEW at `:95`:

```
so one head gets one sync. Cost: about 3 + (open Escalations) + 2 × (waiting Silver PRs) + (open Plan PRs) `gh` calls a minute.
```

Evidence: `WatchGitHubUseCase` calls `pull_comments` and `pull_reviews`; the two calls are one `gh pr view --json comments` and one `gh api .../reviews`.

#### C33 — `github.md:85`, a 422 demotes one finding, the code demotes the review's comments

- Tier: `contract`
- Story: 5.3
- Blocks: no; the call succeeds with every comment demoted.
- Decision: D14 in §5.

OLD:

```
| `HTTP 422` | Validation failed (for example an inline comment on a line outside the diff) | `CF502`; for a review, one retry with that finding moved to an issue comment |
```

NEW:

```
| `HTTP 422` | Validation failed (for example an inline comment on a line outside the diff) | `CF502`; for a review, one retry with that review's inline comments moved to PR comments, one per finding. GitHub's answer names no comment index, so the refused entry cannot be singled out |
```

Evidence: GitHub's 422 body names `pull_request_review_thread.line` and `diff_hunk`, never an entry of `comments[]`; `epics.md:1528` says "that finding". The AC must change with this clause: C41.

#### C34 — `github.md:21`, every Agent body starts with a header, a review body may not

- Tier: `detail`
- Story: 5.3
- Boundary: `epics.md:1522` — a review body holds "only the verdict and the finding count" — so the review is an exception to the Marker rule.

OLD:

```
| Marker | every free-text body ends with `<!-- factory-agent=<fixed id>; key=<outside-action key> -->`; every Agent body starts with `**[<display name> · <Role>]**` |
```

NEW:

```
| Marker | every free-text body ends with `<!-- factory-agent=<fixed id>; key=<outside-action key> -->`; every Agent body starts with `**[<display name> · <Role>]**`, except a review body, which holds only the verdict and the finding count and is found by `commit_id` instead of a key |
```

Evidence: `github.md:61` sources a review body as `summary` + marker, while the code posts `Approve.` / `Send back: N findings.` with no header or marker.

#### C35 — `github.md:36`, no read of the PR a merged commit came from

- Tier: `doc`
- Story: 5.9
- Boundary: `epics.md:65` — the Factory "records which merge lowered the grade" — so the merge PR must be readable.

OLD: the command table has the check-run row at `:36` and the merge-gate row at `:37`:

```
| CI results by SHA | `gh api repos/<r>/commits/<sha>/check-runs --paginate` | gate | `ExecuteRequestUseCase` (`grade`), `SubmitVerdictUseCase` (`CF304`) | `check_runs[].name`, `status`, `conclusion`, `app.slug` | — |
```

NEW: the same row, then:

```
| PR of a merged commit | `gh api repos/<r>/commits/<sha>/pulls` | gate | `GradeReadinessUseCase` | the PR number whose `merged_at` is newest and whose base is `staging`; none for a sync push | — |
```

If C30 is applied first, insert this row after C30's widened check-run row.

Evidence: `GitHubApi.pull_for_commit` and `github_gh_api.py:291-308`; `grade_readiness_usecase.py` calls it for `merge_pr`, `previous` and the drop notice.

### 3.9 `designs/07-sequences/`

#### C36 — `03-grade-and-merge.puml:55-58`, the DM opens the Silver Escalation

- Tier: `contract`
- Story: 5.8
- Blocks: no; the runner opens it today.
- Decision: D15 in §5.

OLD:

```
alt gold
    DM -> DC : celestia request merge {pr 42, sha 3f9a1c2}
else silver
    DM -> DC : celestia run set parked; celestia escalation open {silver-review, pr, sha, code quoted}
    U -> GH : reviews PR 42: "yes"
```

NEW, option A (the built behaviour):

```
alt gold
    DM -> DC : celestia request merge {pr 42, sha 3f9a1c2}
else silver
    DM -> DC : celestia run set parked
    ER -> GH : open the silver-review Escalation {pr, sha, grade, flags}
    ER -> GH : post the grade, each flag and its code on the PR
    U -> GH : reviews PR 42: "yes"
```

Evidence: `execute_request_usecase.py:477-499` opens `silver-review` as the runner, because the grade is the runner's fact; the puml's actor and both writes differ. `epics.md:1631` says the DM asks; C40 changes that sentence.

#### C37 — `03-grade-and-merge.puml:70-78`, the state write follows the check

- Tier: `detail`
- Story: 5.7
- Boundary: `epics.md:1607` — "the run moves `merging` then `merged`" — decides that `merging` is written before the merge attempt, including a refused one.

OLD:

```
ER -> RULES : Gold, or Silver + Decision Record at the graded SHA?\nstaging moved since the grade only by done lines or the wiki path?
activate RULES $SVC
RULES --> ER : yes
deactivate RULES
note right of ER
  Refuse: CF401 grade blocks, CF403 SHA not graded,
  CF402 stale-base (the Lab rebases; validate, review, grade again)
end note
ER -> REPO : append run.state-changed grading→merging
```

NEW:

```
ER -> REPO : append run.state-changed grading→merging
activate REPO $DB
REPO --> ER : ok
deactivate REPO
ER -> RULES : Gold, or Silver + Decision Record at the graded SHA?\nstaging moved since the grade only by done lines or the wiki path?
activate RULES $SVC
RULES --> ER : yes
deactivate RULES
note right of ER
  Refuse: CF401 grade blocks, CF403 SHA not graded,
  CF402 stale-base (the Lab rebases; validate, review, grade again)
end note
```

Evidence: `execute_request_usecase.py:672-679` writes `merging` before `_moved_base`; the puml writes it after the check, which makes `merging → claimed` unreachable.

### 3.10 `epics.md`

#### C38 — `epics.md:179`, the Quality Contract runs only on a PR SHA

- Tier: `doc`
- Stories: 5.1, 5.9
- Boundary: `epics.md:1656` — Gold needs "CI passing on `staging`" — so a `staging` push must be checked.

OLD:

```
- Quality Contract `.factory-runtime/config/quality.toml` (lint, types, coverage on changed lines, duplication, architecture rules) run by a Protected CI workflow `.github/workflows/factory-quality.yml` on every PR SHA, compared with the merge base.
```

NEW:

```
- Quality Contract `.factory-runtime/config/quality.toml` (lint, types, coverage on changed lines, duplication, architecture rules) run by a Protected CI workflow `.github/workflows/factory-quality.yml` on every PR SHA and on every push to `staging`, compared with the merge base.
```

Evidence: `workflows/factory-quality.yml:6-9` has `pull_request` on `main` and `staging`, and `push` on `staging`. `epics.md:103` (NFR-5) still says "run on every PR" and reads correctly as a minimum; it is not changed.

### 3.11 `designs/03-ingress-api/rpc/agent.run.set.md`

#### C42 — `agent.run.set.md:36-40`, the review packet has no published field

- Tier: `contract`
- Story: 5.2
- Blocks: no; the RPC validates request params only, so the field works.
- Decision: D17 in §5.

OLD:

```
| `record_id` | string (uuid7) | Yes | UUIDv7, lower-case hex; sorts by time |
| `from` | string or null | Yes | Values: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` |
| `to` | string | Yes | Story run state; moves only as the canon table says. Values: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` |
```

NEW: the same rows, then:

```
| `packet` | object or null | No | The review packet the runner built when `to` is `reviewing`: Blueprint refs, the Story, the diff, CI results and holdout results; never holdout text (AD-21). Absent on every other move |
```

The same field joins `03-ingress-api/_api.json` under `agent.run.set`'s result schema, and `agent.run.set.md` is rendered from it. Evidence: `Epics 5.2`; `ReviewPacket` is built by the runner and read by the Review Lead; no design page names its shape.

#### C39 — `epics.md:1587`, AC 4 says a planned dependency raises no flag

- Tier: `contract`
- Story: 5.6
- Blocks: no; every added dependency grades Silver.
- Decision: D16 in §5.

OLD:

```
**Given** a compatible upgrade, a dependency the Blueprint plans, a minor additive schema or API change, the PR size, or the number of Review Cycles used
**Then** it raises no flag
```

NEW:

```
**Given** a compatible upgrade, a minor additive schema or API change, the PR size, or the number of Review Cycles used
**Then** it raises no flag

**Given** an added dependency that the Blueprint plans
**Then** `unplanned-dependency` still fires and the grade is Silver, because no record holds the Blueprint's dependency list; the Delivery Manager states in the PR thread why the dependency is planned (User decision, 2026-11-05)
```

Evidence: the User decided on 2026-11-05 that the dependency question is the AI's and the leader's call, not configuration; `factory-plan.schema.json` holds no dependency list; `configuration.md:15` holds none.

#### C40 — `epics.md:1631`, the DM asks on a Silver PR; the runner opens the issue

- Tier: `contract`, applied with C36
- Story: 5.8
- Blocks: no.
- Decision: D15 in §5.

OLD:

```
**Then** the DM parks the Story and asks the User on the PR: the grade, each risk flag, and the code each flag is about quoted inline, clear in under 30 seconds
```

NEW, option A:

```
**Then** the DM parks the Story, and the runner opens the `silver-review` Escalation on the PR with the grade, each risk flag, and the code each flag is about quoted inline, clear in under 30 seconds
```

Evidence: `execute_request_usecase.py:477-499`; the grade is the runner's fact (AD-16 `:448`).

#### C41 — `epics.md:1528`, a 422 retry moves one finding

- Tier: `contract`, applied with C33
- Story: 5.3
- Blocks: no.
- Decision: D14 in §5.

OLD:

```
**Then** the runner retries once with that finding moved to a PR comment
```

NEW:

```
**Then** the runner retries once with that review's inline comments moved to PR comments, one per finding, because GitHub's answer names no comment index
```

Evidence: `github.md:85`; GitHub's 422 body; `execute_request_usecase.py` demotes every comment.

## 4. Impact

### 4.1 If a clause is not applied

| Story | Clauses | Effect |
| --- | --- | --- |
| 5.1 | C03, C12, C14, C16, C30 | A reader cannot name the check-run contract or the test command; `quality_app.py` stays an unnamed fifth app; the PR Grade keeps inferring flags from the diff. |
| 5.2 | C07, C13, C27, C30, C42 | The model-refusal rule has no design line; a criterion can fail without a record; the review packet has no published field. |
| 5.3 | C06, C29, C33, C34, C41 | A verdict on an old SHA is accepted with no code for it; the 422 behaviour and the AC disagree. |
| 5.4 | C04, C07, C19, C26, C28 | A thread reply reaches no inbox item; thread agreement stays the DM's reading; D12 contradicts the secrets deny. |
| 5.5 | C01, C05, C20 | The claim row and `CF413` name four of seven checks; a Story at the Review Cycle cap can end in silence. |
| 5.6 | C09, C21, C27, C28, C30, C39 | A grade has no diff base; a planned dependency always grades Silver without a recorded decision. |
| 5.7 | C02, C08, C17, C31, C37 | The state machine names the wrong writer for `merging → claimed`; the merge row promises a body and four commands no path sends. |
| 5.8 | C10, C32, C36, C40 | The `silver_review` rule and the second read are unnamed; the sequence diagram and the AC name the wrong actor. |
| 5.9 | C11, C15, C18, C22, C23, C24, C35, C38 | The grade names the wrong merge in a double-merge window; the settle window and the loop entry have no value or row; a Plan or Wiki rise names no fix. |

### 4.2 Tests and records that would change

- `test_quality_contract.py:80` pins the four check-run names; C03 gives them a decision row, no test change.
- `test_schemas.py:47-55` compares the shipped schemas byte-for-byte. C21, C22, C23, C24 and C27 must be copied to `runtime/celestia/shared/files/repositories/schemas/` after the renderers run.
- `test_execute_request_usecase.py:2949-2958` pins `CF402` and the run left at `merging`; C37 changes the diagram only, so no test change.
- `test_execute_request_usecase.py:2762-2772` pins `grading → merging → merged`; C02 adds a second writer row, no test change.
- `test_factory_quality_workflow.py` pins the workflow triggers; C38 changes no code.
- A new `review.thread` kind (C28) needs a repository test and a schema test; no Epic 5 Story owns that code.

### 4.3 Stored data

- C21 adds `base_sha` to `grade.pr`. Existing records fail the new requirement; either the field is optional for old records or the grade files are re-written. Recommendation: make it required and accept that pre-close grades are not valid input to a re-read, because a grade is a fact at a SHA and is never rewritten.
- C22, C23 and C24 add `lowered_by_pr` and `fix_pr`, and change the record unit to one per merge PR. Existing `grade.readiness` records stay valid because both fields are optional.
- C27 makes `scenario_id` optional and adds `criterion`. Existing records stay valid.
- C28 adds a new log; no existing file changes.

### 4.4 Rollback

One commit on `designs/` plus the two `epics.md` sentences, one renderer run, and one schema copy. Reverting the commit restores every file except the generated records already written under `.factory/`, which no schema change invalidates.

## 5. Decisions for the User

| # | Question | Options | Recommendation |
| --- | --- | --- | --- |
| D2 (C02) | Who writes `merging → claimed`? | A: the runner too, as the refused request's last step. B: keep it DM-only and let the runner leave the Story at `merging`. | A. B strands the Story. |
| D3 (C03) | Name the check-run contract in a new D29? | A: add D29 with the five names and `external_id`. B: leave it code-only. | A. The PR Grade reads those names. |
| D4 (C04) | Can an Agent read GitHub? | A: no; the runner reads and delivers (the built behaviour). B: export `GH_TOKEN` and allow `secrets/app-token` for shared Agents (D12 as written). | A. It keeps `secrets/` closed and matches the code. |
| D5 (C06) | Refuse a verdict on a non-head SHA? | A: add `CF414` and refuse. B: accept it, as today. | A. A verdict on an old SHA can approve code that is no longer in the PR. |
| D6 (C11) | Give Holdout Scenarios a file-name contract? | A: `holdouts/<story-id>-<scenario>.md` and `holdouts/staging-<scenario>.md`; other files are not scenarios. B: skip an index file by name only. | A. It also gives the grade the Story's planned set. |
| D7 (C12) | Add `test_command` to the stack settings? | A: add it. B: make `tests` a check the preset writes. | A. One key, one place. |
| D8 (C20) | Add `stuck-review` to the health digest? | A: add it. B: leave the fifth cycle silent. | A. |
| D9 (C21) | Add `base_sha` to `grade.pr`? | A: required. B: optional. | A; an old grade is not re-read. |
| D10 (C22, C23, C24) | How does the readiness record name both merges? | A: one record per merge PR, plus `lowered_by_pr` and `fix_pr`. B: keep one record per tip and add only `lowered_by_pr`. | A. B still loses a middle merge in a three-merge window. |
| D11 (C26) | Add `review-reply` to `inbox.item`? | A: add it. B: the DM polls `review_comments`. | A. B gives the DM no wake. |
| D12 (C27) | Where does a criterion result live? | A: an optional `criterion` on `holdout.result`. B: a new `criterion.result` kind. | A. One record kind, one command. |
| D13 (C28) | Add `review.thread`? | A: add it, written by the DM. B: read the threads from GitHub at grade time. | A; B cannot tell a settled thread from a reply. |
| D14 (C33, C41) | What does a 422 retry demote? | A: the review's inline comments, one PR comment per finding. B: one finding only. | A; GitHub names no index. |
| D15 (C36, C40) | Who opens the Silver Escalation? | A: the runner, as built; the DM parks the Story. B: the DM opens it, as the AC says. | A; the grade is the runner's fact. |
| D16 (C39) | Does a planned dependency raise a flag? | A: yes, Silver, and the DM explains in the thread (decided 2026-11-05). B: no, and a dependency list is added to the plan. | A; the User already decided it on 2026-11-05. |
| D17 (C42) | Publish the review packet as a result field? | A: add `packet` to `agent.run.set`'s result. B: leave it an undocumented fourth field. | A. The Review Lead reads it and no page names its shape. |

## 6. Not Proposed, and What Could Not Be Verified

**Not a design row, or already closed.**

- **Criterion-result record kind** — the smaller `criterion` field on `holdout.result` (C27) is proposed instead of a new kind, because a new kind needs a new Agent command and no Epic 5 Story owns it.
- **`CheckRun` id and start time** (5.1's fifth entry) — `github_objects.py:50-58` already carries `id`, and `pr_grade.py` requires every Factory run to be green, so a superseded run cannot mask a red gate. No row is proposed.
- **`P_VERDICT.findings[].comment_id`** (5.3's second entry) — already present at `P_VERDICT.schema.json:70-74` and `review.verdict.md:38`. Closed.
- **`github.md:30` PR title** (5.7's first entry) — already present in the read and the Field sources table. Closed.
- **The reviewer subagent page** (5.2's last entry) — no page exists and the meter claim is unmeasured; a row would promise a measurement R5 has not taken. Left to R5.
- **The readiness loop's fetch every 60 s** (5.9's seventh entry) — accepted trade-off; no separate timer exists in the clocks table.
- **The total thread-exchange cap** (5.4's sixth entry) — it needs the same `review.thread` record as C28; counted once there.
- **A Lab destroyed while a fix list waits** (5.4's seventh entry) — the blocker is the Lab registry read in `delivery`, not a design row.

**Line numbers that differ from the register.**

- `deferred-work.md:321` says `_catalog.json` holds 33 kinds; the file holds 39.
- `deferred-work.md:235,247` name `designs/README.md:163` and `error-codes.md:40` for the claim caps; the `CF413` row is at `:41` at `18c5c83`.
- `spec-5-9` cites `modules.md:157,164`; the readiness row is at `:157` and the command row at `:164`.
- `spec-5-3` cites `github.md:59-62` for the review post; the Field sources rows are `:59-62` and the command row is `:31`.

**Not verified.**

- That GitHub's 422 answer never names a comment index: read from the API documentation and the code's comment, not measured on the pinned `gh` 2.103.0. C33 depends on it.
- That a second workflow's check run cannot be told apart by `app.slug` alone: read from `CheckRun` and `pr_grade.py`, not measured. C03's `external_id` is the proposed answer.
- That `holdouts/README.md` is the only non-scenario file in the current Blueprint: checked in this repo only, not in a product repo.

## 7. Application Order

1. Apply the `doc` and `detail` clauses (22 clauses).
2. Put the 16 decisions to the User; apply the accepted contract clauses.
3. Re-run `tools/render_records.py` and `tools/render_api.py` from `designs/`.
4. Copy `P_GRADE_PR.schema.json`, `P_GRADE_READINESS.schema.json`, `P_HOLDOUT_RESULT.schema.json` and the new `P_REVIEW_THREAD.schema.json` into `runtime/celestia/shared/files/repositories/schemas/`.
5. Run `pytest` for `test_schemas.py` and `check_records_negative.py`.
6. One commit, no code change in this batch. Code that the contract clauses imply stays with a follow-up Story, except where `epics.md` already asks for it.
