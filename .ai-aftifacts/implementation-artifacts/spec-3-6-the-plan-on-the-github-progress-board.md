---
title: 'Story 3.6 — The plan on the GitHub Progress Board'
type: 'feature'
created: '2026-11-02'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - .ai-aftifacts/implementation-artifacts/epic-3-context.md
baseline_commit: 'ac26800'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A plan merges to `staging` and the User sees nothing. `SyncBoardCommand` does not exist:
`modules/publishing/` has three timer use cases and no command handler, `GitHubApi` has no board call at
all, `.factory/board.json` has no writer, and `ExecuteRequestUseCase._merge` ends with `request.done`
(`execute_request_usecase.py:169-174`). FR-6 needs the board to show every Epic and Story after each
merged Plan PR, without the User opening the Factory.

**Approach:** Build `SyncBoardCommand` in `publishing`; the module's `loop` timer sends it when the board
is behind the last Plan merge. One handler refreshes the runner's `staging` tree, reads the plan index and
both flows' BMAD text, opens one issue per Story (label `factory:story`), adds each issue to
`board_project_number`, and sets the two project fields `Epic` (text, `<unit id> · <unit title>`) and
`Order` (number, the Story's 1-based index). Ids are cached in `.factory/board.json`. A board write the
App is refused (`HTTP 403`) is retried once with the Projects-only PAT from the keychain; a sync that
still fails opens the health problem `board:sync`.

## Boundaries & Constraints

**Always:** the board sync is the only board writer of text and structure (AD-11, D15); it creates the
`Epic` and `Order` fields when the board has none and takes their ids from `field-list`; `board.json` is
a runner-owned snapshot with the eight fields `board.schema.json` requires; the sync runs after the
merge is recorded, so a board fault never turns a merged Plan PR into `request.refused`; a second sync
creates no field, issue or item; `shared/domain/` imports the standard library only.

**Never:** write a BMAD file or the plan; set a Story status (`github.md:41`, AD-11); use
`.agents/skills/github-sync`; let the PO or any Agent write the board; build Story 3.7's `main` watch,
Epic 4's board status, Epic 5's readiness re-grade or Epic 7's Wiki publish; edit `_bmad/`,
`.claude/skills/bmad-*`, `.agents/`, `_input/` or any document under `.ai-aftifacts/planning-artifacts/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| FIRST_SYNC | a board with no `Epic` and no `Order` field, no `board.json` | one issue per Story, one item each, two fields created, both set, cache written | N/A |
| SECOND_SYNC | the cache of the first sync | no field, no issue, no item created; both fields set again | N/A |
| CACHE_LOST | issues exist on GitHub, no `board.json` | the issue whose body carries the Story key is reused; one item per issue | N/A |
| CACHE_OTHER_PROJECT | `board.json` names another `project_number` | its `items[]` is ignored; issues are found by key | N/A |
| STALE_STAGING | the gate's `merge/` tree is behind `origin/staging` | the tree is reset to `origin/staging` before it is read | N/A |
| TREE_MISSING | the runner's staging worktree is absent | no board write; health problem | `CF604` |
| APP_FORBIDDEN | the App answers `HTTP 403` on a board call, a PAT is in the keychain | the call is retried once with the PAT | N/A |
| PAT_ABSENT | the App answers `HTTP 403`, no keychain item | no board write; health problem `board:sync` with GitHub's message | `CF502` |
| PAT_REFUSED | the App and the PAT both answer `HTTP 403` | no board write; health problem `board:sync` | `CF502` |
| RATE_LIMIT | the board call answers `HTTP 403` with a rate-limit message | no PAT attempt; the rate-limit wait, then `CF501` | `CF501` |
| NO_STATUS_FIELD | the board has no `Status` field | no board write; health problem | `CF502` |
| BAD_PLAN | `factory-plan.yaml` breaks a rule | no board write; health problem with the plan's message | `CF610` |
| SYNC_OK_AGAIN | a `board:sync` problem is open, the sync succeeds | the problem is removed | N/A |

</frozen-after-approval>

## Open Questions

- **Answered by the build leader on 2026-11-02:** the board issue title is `<story id>: <title>`, for
  example `3-6: The plan on the GitHub Progress Board`. It matches the PR squash-subject convention and
  keeps the id searchable. The body is not a choice: it carries `Epic`, `Order`, `Kind` and the Story's own
  words, then the runner marker the lookup needs. No question is open.

## Code Map

- `runtime/celestia/modules/publishing/publishing_module.py:6` — `timer_entries`; the module has no
  command handler today.
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:169` — `_merge` returns
  `self._done(...)`; the Plan PR branch ends there, and `_done` is `:296`.
- `runtime/celestia/shared/domain/apis/github_api.py:16` — the port: no board method.
- `runtime/celestia/shared/api/impl/github_gh_api.py:268` — `_call` holds the token retry; `:307-310`
  `_spawn` appends `--repo <r>` to every command whose first word is not `api`, which a `gh project`
  command does not accept.
- `runtime/celestia/shared/domain/types/factory_home.py:110` — `gate`, `merge` worktree.
- `runtime/celestia/shared/domain/entities/story.py:29` — `Story.order` is the global index; `unit` is
  the work unit it belongs to.
- `runtime/celestia/shared/domain/entities/config.py:40` — `board_project_number`; `user_github_login`
  is the board owner and the board-PAT account.
- `runtime/celestia/shared/files/repositories/yaml_plan_repository.py:27` — `work_units()` and
  `stories()` over a tree path; it never writes.
- `runtime/celestia/shared/files/repositories/json_snapshot_repository.py:21` — `read`/`replace`, the
  `board.json` store.
- `runtime/celestia/shared/domain/rules/github_watch.py:123` — `_text`: the `synced_at` shape.
- `runtime/celestia/shared/domain/rules/github_writes.py:65` — `agent_marker(id, key)`, the body marker
  the lookup matches.
- `runtime/celestia/shared/domain/apis/keychain_api.py:4` — `read(service, account)` for
  `celestia.<repo>.board-pat`.
- `runtime/celestia/shared/domain/constants/labels.py:3` — `FACTORY_LABELS` holds `factory:story`.
- `runtime/celestia/apps/runner_app.py:214` — `OutsideCalls`; `:276` the `GitHubGhApi` lambda; `:349`
  where it is built; `:607` `_command_handlers`, `:631-634` the module lists.

## Tasks & Acceptance

**Execution:**

- [x] `runtime/celestia/shared/domain/types/board.py` -- `BoardField(name, id, options)` and
  `BoardProject(project_id, fields)` -- the board read returns ids the handler joins to the plan, and a
  value object keeps the three `gh` answers apart.
- [x] `runtime/celestia/shared/domain/apis/github_api.py` -- `board_read`, `board_create_field`,
  `board_add_item`, `board_set` -- the four rows `github.md:39-43` names. `board_set` takes one field
  per call because `gh project item-edit` changes one field of a non-draft item per invocation.
- [x] `runtime/celestia/shared/api/impl/github_gh_api.py` -- the four calls, an optional
  `board_token` reader, the one PAT retry on a plain `403`, and `--repo` left off a `gh project`
  command -- the adapter owns both the argv and the identity switch (`github.md:39-43,81`).
- [x] `runtime/celestia/shared/api/impl/test_github_gh_api.py` -- each board argv, the JSON read, no
  `--repo` on a project command, the PAT retry, no retry on a rate limit, `CF502` when both tokens are
  refused.
- [x] `runtime/celestia/shared/domain/rules/board.py` -- `BOARD`, `BOARD_PROBLEM`, `EPIC_FIELD`,
  `ORDER_FIELD`, `STATUS_FIELD`, `unit_title(unit, document)`, `project_story_text(story, document)`,
  `quick_story_text(story, document)`, `issue_body(epic_label, story, text)` -- the AC's text work is
  pure and table-testable; the Epic title falls back to the unit id, as the approved design says.
- [x] `runtime/celestia/shared/domain/rules/test_board.py` -- table over a project Epic heading, a
  quick `SPEC.md` H1, a missing title, another Epic's number, a Story paragraph, a Story absent from the
  Epic, a `stories.yaml` entry, a `stories.yaml` that is not a list, a body with and without text.
- [x] `runtime/celestia/shared/domain/constants/labels.py` -- `STORY_LABEL`, with `FACTORY_LABELS`
  built from it -- one home for the label the sync and the start share.
- [x] `runtime/celestia/modules/publishing/commands/sync_board_command.py` -- `SyncBoardCommand` with
  no payload -- `publishing` owns it, and the module's `loop` timer sends it (`modules.md:197`).
- [x] `runtime/celestia/modules/publishing/commands/handlers/sync_board_handler.py` -- the sync: refresh
  the staging tree, read the plan and both flows' text, read the board, create a missing field, one
  issue and one item per Story, both fields on every Story, write `board.json`, open or remove
  `board:sync` -- the module's one board writer.
- [x] `runtime/celestia/modules/publishing/commands/handlers/test_sync_board_handler.py` -- the matrix,
  one test per row, with the real `GitCliApi` over a local bare origin and the real snapshot and health
  stores.
- [x] `runtime/celestia/modules/publishing/commands/__init__.py` -- `COMMAND_HANDLERS` -- the list
  `runner_app` builds handlers from.
- [x] `runtime/celestia/modules/publishing/usecases/sync_board_usecase.py` -- read the cache and the last
  `request.done` of a `merge`, send `SyncBoardCommand` only when the board is behind -- the loop tick is
  the send and the retry, and the merge path stays inside its answer timeout.
- [x] `runtime/celestia/shared/domain/rules/board.py` -- `board_is_behind(synced_at,
  last_plan_merge_time)` and `last_plan_merge(records)` -- a pure rule decides the one send, so a
  table can prove it.
- [x] `runtime/celestia/modules/publishing/publishing_controller.py`,
  `modules/publishing/usecases/__init__.py` -- the sync runs between prepare and commit, so the cache
  lands in the same loop's state commit.
- [x] `runtime/celestia/modules/publishing/usecases/test_sync_board_usecase.py`,
  `modules/publishing/test_publishing_controller.py`, `shared/domain/rules/test_board.py` -- behind,
  fresh, absent cache, a failed sync followed by another send, a caught-up cache followed by none, a
  non-merge record ignored, the controller's order.
- [x] `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` -- no board send at all:
  the merge path answers as soon as GitHub answers.
- [x] `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` -- a merged Plan PR
  and a refused one both send no board command.
- [x] `runtime/celestia/modules/publishing/commands/handlers/test_sync_board_handler.py` -- the
  lookup uses the adapter's own substring rule over the issues' bodies, so Story `3-1` and Story `3-10`
  tell each other apart, the project number and owner reach `board_add_item`, and a board without
  `Status` creates no field.
- [x] `runtime/celestia/shared/domain/constants/requests.py` -- `REQUESTS_LOG`, `SUBMITTED`, `DONE`,
  `REFUSED` and `MERGE` in one home, imported by `rules/board.py`, `execute_request_usecase.py` and the
  request model -- the board rule and the merge path share the record kinds instead of copying them.
- [x] `runtime/celestia/modules/publishing/usecases/sync_board_usecase.py` -- `cache_synced_at(document,
  owner, project_number)` reads a cache of another owner or project as absent -- the trigger and the
  handler agree on which cache counts.
- [x] `runtime/celestia/modules/publishing/commands/handlers/test_sync_board_handler.py` -- the fake
  scans the issues newest first, as `gh issue list` does, so the prefix pair test can fail.
- [x] `tests/uat/testcases/TC-3.6-01-*.md`, `TC-3.6-02-*.md` -- each wait is a 180 s budget, a 60 s tick
  plus its paced writes.
- [x] `runtime/celestia/apps/runner_app.py` -- the PEP 723 block declares `pyyaml==6.0.2` beside
  `jsonschema==4.26.0` -- the board reads `factory-plan.yaml` through `PyYamlParser`, and
  `uv run --no-project` installs only what the block names.
- [x] `runtime/celestia/apps/test_app_dependencies.py` -- each app's declared distributions must cover
  every third-party module its import graph reaches -- the declaration can no longer fall behind the
  imports.
- [x] `runtime/celestia/apps/test_runner_app.py` -- the board-PAT reader asks for
  `celestia.acme-shop.board-pat` with the User's login, and a missing item answers `None` without
  failing the start.
- [x] `runtime/celestia/apps/runner_app.py` -- build `SyncBoardHandler`, add
  `PUBLISHING_COMMAND_HANDLERS` to `_command_handlers`, and pass a board-PAT reader to
  `GitHubGhApi` -- the composition root is the only place that reads the keychain and the config.
- [x] `runtime/celestia/apps/runner_app.py`, `runtime/celestia/apps/test_runner_app.py`,
  `runtime/celestia/apps/test_cli_app.py` -- `OutsideCalls.github` takes the board-PAT reader as its
  third argument -- one wiring point, two test lambdas.
- [x] `tests/uat/testcases/TC-3.6-01-*.md`, `tests/uat/testcases/TC-3.6-02-*.md`,
  `tests/uat/test-plan.md` -- the board after a Plan merge, and the 403 fallback to the PAT or the health
  problem -- the User sees this on GitHub.
- [x] `runtime/celestia/shared/domain/rules/github_watch.py`,
  `runtime/celestia/shared/domain/apis/github_api.py`,
  `runtime/celestia/shared/api/impl/github_gh_api.py`,
  `runtime/celestia/modules/observing/usecases/watch_github_usecase.py` -- `main_sha` in the watch
  snapshot, read from `gh api repos/<r>/commits/main` on every loop write -- the approved change made the
  field required, and the writer did not set it, so the snapshot failed its own schema. The cursor is
  written here and consumed by Story 3.7.
- [x] `runtime/celestia/modules/observing/usecases/test_watch_github_usecase.py`,
  `runtime/celestia/shared/domain/rules/test_github_watch.py`,
  `runtime/celestia/shared/api/impl/test_github_gh_api.py`,
  `runtime/celestia/modules/observing/usecases/fakes.py`,
  `runtime/celestia/modules/github_writes/usecases/fakes.py` -- the two named cursor tests, the
  `main_cursor` rows, the adapter's argv, and the fakes' head.

**Acceptance Criteria:**

- Given a Plan PR merged, when the runner runs `SyncBoardCommand`, then it reads `factory-plan.yaml`,
  `epics.md`, `SPEC.md` and `stories.yaml`, and every Story has one GitHub issue (label `factory:story`)
  added to project `board_project_number` with its Epic and order.
- Given a sync that ran, then `project_id`, `status_field_id`, `status_options`, `epic_field_id`,
  `order_field_id` and every item id are cached in `.factory/board.json`, and the sync wrote no BMAD file
  and set no Story status.
- Given the sync runs twice, then no duplicate field, issue or board item is created.
- Given the App cannot write a user-owned board (`HTTP 403`), when a Projects-only PAT is in the
  keychain item `celestia.<repo>.board-pat`, then the runner does the board writes with it; else it
  records the health problem `board:sync` with GitHub's message.

**AC coverage:**

- AC1 → `rules/test_board.py` (`test_should_read_the_epic_title_when_the_unit_is_a_project_epic`,
  `test_should_read_the_h1_title_when_the_unit_is_a_quick_spec`,
  `test_should_read_the_story_paragraph_when_the_epic_holds_that_story`,
  `test_should_read_the_description_when_stories_yaml_holds_the_story`),
  `commands/handlers/test_sync_board_handler.py`
  (`test_should_open_one_issue_per_story_with_the_story_label_when_the_board_is_empty`,
  `test_should_add_each_issue_to_the_configured_project_when_the_sync_runs`,
  `test_should_set_the_epic_and_order_fields_for_every_story_when_the_sync_runs`,
  `test_should_read_the_plan_from_staging_after_the_merge_when_the_gate_is_stale`), TC-3.6-01.
- AC2 → `commands/handlers/test_sync_board_handler.py`
  (`test_should_write_the_board_cache_when_the_sync_runs`,
  `test_should_never_set_the_status_field_when_the_sync_runs`,
  `test_should_leave_the_staging_tree_unchanged_when_the_sync_runs`), TC-3.6-01.
- AC3 → `commands/handlers/test_sync_board_handler.py`
  (`test_should_create_the_epic_and_order_fields_when_the_board_has_none`,
  `test_should_open_no_second_issue_and_add_no_second_item_when_the_sync_runs_twice`,
  `test_should_reuse_the_issues_the_bodies_name_when_the_board_cache_is_lost`,
  `test_should_tell_the_issue_of_3_1_from_the_issue_of_3_10_when_both_are_stories`), TC-3.6-01.
- AC4 → `shared/api/impl/test_github_gh_api.py`
  (`test_should_retry_a_board_call_with_the_board_pat_when_the_app_is_refused_with_403`,
  `test_should_not_retry_with_the_board_pat_when_the_board_call_is_a_rate_limit`,
  `test_should_answer_cf502_when_the_board_pat_is_refused_too`),
  `commands/handlers/test_sync_board_handler.py`
  (`test_should_open_the_board_sync_health_problem_when_the_board_write_is_refused`,
  `test_should_name_githubs_message_in_the_health_problem_when_the_board_write_is_refused`,
  `test_should_remove_the_board_sync_health_problem_when_the_sync_succeeds`), TC-3.6-02.
- The sync trigger → `modules/publishing/usecases/test_sync_board_usecase.py`
  (`test_should_send_one_sync_when_the_cache_is_older_than_the_last_plan_merge`,
  `test_should_send_no_sync_when_the_board_is_fresh`,
  `test_should_send_one_sync_when_the_board_has_no_cache`,
  `test_should_send_again_on_the_next_loop_when_the_sync_wrote_no_cache`,
  `test_should_send_no_second_sync_when_the_cache_caught_up`),
  `modules/publishing/test_publishing_controller.py`
  (`test_should_prepare_then_sync_the_board_then_commit_state_when_loop_runs`),
  `rules/test_board.py` (`test_should_answer_behind_when_the_cache_is_older_than_the_merge`,
  `test_should_answer_fresh_when_the_cache_is_newer_than_the_merge`,
  `test_should_answer_the_newest_plan_merge_time_when_the_records_hold_two`), TC-3.6-01.
- The merge path sends nothing → `modules/delivery/usecases/test_execute_request_usecase.py`
  (`test_should_send_no_board_sync_when_the_plan_pr_merges`,
  `test_should_send_no_board_sync_when_the_merge_is_refused`). `build_runner` fails at start when a
  class in a module's `COMMAND_HANDLERS` has no instance (`runner_app.py`), and every runner test builds
  one.
- The keychain item name → `apps/test_runner_app.py`
  (`test_should_read_the_board_pat_from_its_keychain_item_when_the_runner_is_built`).
- **Matrix coverage:** FIRST_SYNC → `test_should_open_one_issue_per_story_with_the_story_label_when_the_board_is_empty`,
  `…add_each_issue_to_the_configured_project…`, `…set_the_epic_and_order_fields_for_every_story…`,
  `…write_the_board_cache…`; SECOND_SYNC → `…open_no_second_issue_and_add_no_second_item_when_the_sync_runs_twice`;
  CACHE_LOST → `…reuse_the_issues_the_bodies_name_when_the_board_cache_is_lost`; CACHE_OTHER_PROJECT →
  `…read_a_cache_of_another_project_as_empty_when_the_board_number_moved`,
  `…read_a_cache_of_another_owner_as_empty_when_the_board_owner_moved`; STALE_STAGING →
  `…read_the_plan_from_staging_after_the_merge_when_the_gate_is_stale`; TREE_MISSING →
  `…open_the_health_problem_when_the_staging_tree_is_missing`; APP_FORBIDDEN →
  `…retry_a_board_call_with_the_board_pat_when_the_app_is_refused_with_403`; PAT_ABSENT →
  `…answer_cf502_when_no_board_pat_is_configured_and_the_app_is_refused`, `…open_the_board_sync_health_problem…`;
  PAT_REFUSED → `…answer_cf502_when_the_board_pat_is_refused_too`; RATE_LIMIT →
  `…not_retry_with_the_board_pat_when_the_board_call_is_a_rate_limit`,
  `…keep_the_app_token_when_a_command_is_not_a_board_call`; NO_STATUS_FIELD →
  `…open_the_health_problem_when_the_board_has_no_status_field`; BAD_PLAN →
  `…open_the_health_problem_when_the_plan_is_broken`; SYNC_OK_AGAIN →
  `…remove_the_board_sync_health_problem_when_the_sync_succeeds`.

## Implementation Notes

- **BMAD's headings are H3, and the Story id differs from the heading number.** The real `epics.md`
  writes `### Epic 3:` under `## Epic List` and `### Story 3.6:`, while `factory-plan.yaml` holds `epic-3`
  and `3-6`. Both patterns accept any heading level, and the Story heading's `3.6` is compared as `3-6`;
  a first draft matched `## Epic` and a hyphenated `3-6` heading and read no title at all.
- **The plan and BMAD text come from the runner's `merge/` worktree**, the same tree
  `GradeReadinessUseCase` reads, reset to `origin/staging` after a fetch. It is behind after a Plan PR
  merge, and `work/staging` is only refreshed at start.
- **`PyYamlParser` and `YamlPlanRepository` reach production for the first time here.** Story 3.1 wrote
  the reader and only its tests built one; `runner_app` now constructs both.
- **`OutsideCalls.github` takes a third argument.** The board-PAT reader is built in `build_runner` from
  `config_repository` and `repo.slug`, so the game shows three call sites: `runner_app.py`,
  `apps/test_runner_app.py`, `apps/test_cli_app.py`, and `tests/e2e/factory_scratch.py`.
- **`gh project` takes no `--repo`.** `_spawn` appended `--repo <r>` to every command but `gh api`; a
  `gh project view … --repo acme/shop` fails, so the guard now covers `project` too.
- **Two boards in the cache are told apart by owner and number.** A cache written for another login
  points at item ids that belong to another project, and the first write on one is refused.
- **The timer owns the send, not the merge path.** The frozen Boundaries line "the sync runs after the
  merge is recorded" predates decision 10 of the approved proposal. A board sync costs four writes per
  Story plus two field creates at about one per second, so inside the merge it ran past
  `RUNNER_ANSWER_TIMEOUT` (30 s) and the Delivery Manager answered `CF601` after a merge that had
  succeeded. `publishing`'s existing `loop` timer now sends `SyncBoardCommand` through
  `SyncBoardUseCase`, between `PrepareStateUseCase` and `CommitStateUseCase`, so the cache lands in the
  same loop's state commit. `ExecuteRequestUseCase` sends nothing, and a Plan merge answers as soon as
  GitHub answers.
- **The board is behind until its cache is newer than the last Plan merge.** `board_is_behind(synced_at,
  last_plan_merge_time)` compares the cache's own `synced_at` with the newest `request.done` of a
  `merge`; `last_plan_merge(records)` finds that record. No cache, an unreadable time, or a time older
  than the merge means one send; a fresh cache means none; a refused sync leaves `synced_at` where it
  was, so the next loop is the retry.
- **This Story writes the `main` cursor; Story 3.7 consumes it.** The approved change made
  `main_sha` required in `github-watch.schema.json` and the watch snapshot writer did not set it, so the
  snapshot failed its own schema. `WatchGitHubUseCase` now reads the head of `main`
  (`GitHubApi.main_sha`, `gh api repos/<r>/commits/main`, the design's "Watch `main`" row) on every loop
  write and stores it; a document without the cursor is valid input on the first run, and one refused
  read keeps the head the document already holds. Nothing compares it, sends `SyncStagingCommand`, wakes
  the PO or opens `sync:main-staging`: that is Story 3.7's trigger, and its AC keeps it.

## Spec Change Log

- **2026-11-02 — the frozen Approach sentence changed.** The User renegotiated it with the leader
  (sprint change proposal follow-up decision 10, approved): `SyncBoardCommand` is not sent from the Plan PR
  merge but by `publishing`'s `loop` timer, when `board.json` is absent or older than the last
  `request.done` of a `merge`. Why: four board writes per Story at about one per second crossed
  `RUNNER_ANSWER_TIMEOUT` (30 s), so the Delivery Manager answered `CF601` after a merge that had
  succeeded. The rest of the frozen block is unchanged.

## Review Triage Log

Independent review of 2026-11-02, three lenses (content, edge cases, verification gaps). No subagent
isolation was available in this session, so the three instructions were run in-process against the diff at
`git diff ac26800`; the findings below are the ones each lens produced.

| Id | Severity | Finding | Verdict | Proof or reason |
| --- | --- | --- | --- | --- |
| B1 | Low | The board cache was keyed by `project_number` only, so a cache from another board owner was reused and its item ids sent to the wrong project | fixed | `_cached_items(owner, number)` compares both; `test_should_read_a_cache_of_another_owner_as_empty_when_the_board_owner_moved` |
| B2 | Medium | A sync holds the runner's one worker thread until every board write lands: four writes per Story plus two field creates at one per second, about 85 s for a 21-Story plan | deferred | recorded in `deferred-work.md` with the cost and the loop tick it now blocks: the design asks for both fields on every Story on every sync, and a value cache would need fields `board.schema.json` closes |
| B3 | Medium | `find_issue` lists the newest 50 Factory issues, so a lost cache on this repo's 73-Story plan loses about 23 Stories and opens a second issue for them | deferred | recorded in `deferred-work.md`: `--limit 50` is `github.md`'s own number, so closing it needs a design decision (a body-key search or a paged read), not a code patch here |
| B4 | Low | `_story_text` reads and parses `stories.yaml` once per quick Story | accepted | the file holds a few entries; a per-unit cache would add a parameter for no measured gain |
| B5 | Low | An `OSError` on the cache write leaves `board:sync` closed, though the board writes landed | accepted | the next sync finds each issue by its marker, so nothing duplicates, and the next loop retries because `synced_at` never moved |
| V1 | Low | No test covers the composition root's arguments to `SyncBoardHandler` (tree, plan reader, board reader) | closed | the VM run composed the real path: the handler read the plan and both flows' text from `gate/merge` and wrote three issues with the right `Epic`/`Order` values (`run/2026-11-02-11/evidence/tc-3601-checks.txt`) |
| S1 | — | `test_should_move_the_cursor_and_write_the_design_document_when_a_comment_is_reported` failed because the amended `github-watch.schema.json` requires `main_sha` and the watch writer never set it | fixed | the leader asked for the cursor in this session: `WatchGitHubUseCase` writes `main_sha` (`test_should_store_the_main_head_when_the_watch_writes_the_snapshot`, `test_should_read_the_main_head_once_when_the_snapshot_has_no_cursor`), the schema test passes unchanged, and Story 3.7 keeps the trigger |
| C1 | Blocking | The send ran inside the Plan merge, so four board writes per Story at one per second crossed `RUNNER_ANSWER_TIMEOUT` and the DM answered `CF601` after a merge that had succeeded | fixed | the send moved to `publishing`'s `loop` (`SyncBoardUseCase` + `board_is_behind`), and the merge path sends nothing: `test_should_send_one_sync_when_the_cache_is_older_than_the_last_plan_merge`, `test_should_send_no_board_sync_when_the_plan_pr_merges`. Proven on the VM: `request.done` 16:50:13, first `project` call 16:50:16 (`run/2026-11-02-11/evidence/tc-3601-checks.txt`) |
| C2 | Blocking | Nothing proved the timer is the retry path | fixed | `test_should_send_again_on_the_next_loop_when_the_sync_wrote_no_cache` and `test_should_send_no_second_sync_when_the_cache_caught_up` |
| C3 | High | A refused head read on a quiet loop raised, although the document still held a usable cursor | fixed | `_main_sha` keeps the stored cursor and logs; `test_should_keep_the_stored_main_head_when_a_quiet_loop_cannot_read_it` |
| C4 | High | `find_issue` matched the bare key, so `board:story:3-1` also matched the body of `3-10` and the two Stories shared one issue | fixed | the whole marker is passed, whose closing ` -->` separates the pair; the fake now applies the adapter's own substring rule, and `test_should_tell_the_issue_of_3_1_from_the_issue_of_3_10_when_both_are_stories` |
| C5 | High | `Epic` and `Order` were created before `Status` was read, so a board without `Status` gained two fields before the sync failed | fixed | `_status` runs first; `test_should_open_the_health_problem_when_the_board_has_no_status_field` asserts no field and no issue is written |
| S2 | Low | `labels.py` lost its module docstring | fixed | the docstring is back and `STORY_LABEL` sits under it |
| P1 | Low | A docstring carried a Story-provenance sentence | fixed | `_main_sha`'s docstring keeps only the technical rule |
| T1 | Low | The second-sync test asserted an order of lookups instead of behaviour | fixed | it asserts three issues, the three issue numbers, and twelve field writes over two syncs |
| T2 | Low | Nothing proved the second sync sets both fields again | fixed | the same test asserts `12` `board_set` calls for three Stories over two syncs |
| T3 | Low | The merge tests claimed a board send and a retry that the design removed | fixed | both merge tests now assert `world.synced == []`, and the failing-sync test is deleted |
| V2 | High | The fake ignored the project number, so `board_add_item(board.number + 1, …)` kept every test green | fixed | the fake records `(owner, number, issue)`; `test_should_add_each_issue_to_the_configured_project_when_the_sync_runs` asserts `("tannt", 3, 101)` for each. Proven on the VM: `project item-add 3 --owner octocat` and `project_number: 3` in `board.json` (`run/2026-11-02-11/evidence/tc-3601-items.jsonl`, `tc-3601-board.json`) |
| V3 | Medium | No test named the keychain item the board PAT is read from | fixed | `apps/test_runner_app.py::test_should_read_the_board_pat_from_its_keychain_item_when_the_runner_is_built` asserts `celestia.acme-shop.board-pat` with the login, and that a missing item answers `None` with no start fault. Proven on the VM: the runner read `celestia.acme-uat36.board-pat` for account `octocat` and switched every board call to it, and with the item deleted it recorded `board:sync` instead (`run/2026-11-02-11/evidence/tc-3602-run.txt`, `tc-3602-health.json`) |
| N5 | Blocking | The handler test's fake scanned the issues oldest first while `gh issue list` answers newest first, so the `3-1` / `3-10` test passed even with the bare-key lookup the finding was about | fixed | the fake scans `sorted(..., reverse=True)`; restoring `find_issue(key)` makes `test_should_tell_the_issue_of_3_1_from_the_issue_of_3_10_when_both_are_stories` fail with `assert [102, 102] == [101, 102]`, and `find_issue(marker)` passes it |
| N2 | High | `SyncBoardUseCase` read `synced_at` alone, so a cache naming another owner or project looked fresh while the handler ignored it | fixed | `cache_synced_at(document, owner, project_number)` gives `None` for a foreign cache; `test_should_read_a_cache_of_another_owner_as_absent`, `…another_project_as_absent`, and the rule rows in `test_board.py` |
| N7 | Medium | `REQUESTS_LOG`, `DONE` and `MERGE` had two homes, `rules/board.py` and `delivery` | fixed | one home in `shared/domain/constants/requests.py`, imported by the rule, the use case and the request model |
| N6 | Low | Both UAT cases waited 15 × 5 s for a sync that can take a 60 s tick plus paced writes | fixed | each wait is `seq 1 36`, a 180 s budget, in both cases; all five parts of run `2026-11-02-11` finished inside it |
| N1 | Medium | The sync runs on the RPC server's own executor, so a long sync holds every `celestia` call, the 5 s tick and `commit_state`, and a refused one repeats its full cost every loop with no backoff | deferred | recorded in `deferred-work.md`, extending B2: four writes per Story plus two field creates; a cap or a retry interval is a design choice |
| N3 | Low | `last_plan_merge` reads and parses the whole `requests.jsonl` and its rollovers every 60 s | deferred | recorded in `deferred-work.md`: the cost grows with history; a tail read or a size and mtime cursor would bound it |
| N4 | Medium | `request.done` carries no `work_unit` or `story_id`, so an Epic 5 Story merge cannot be told from a Plan merge and will trigger a full board sync | deferred | recorded in `deferred-work.md`: closing it needs a field on the record, which is a design change |
| N8 | Blocking | The runner's PEP 723 block named `jsonschema` only, while its graph imports `yaml` through `PyYamlParser`, so `uv run --no-project runtime/celestia/apps/runner_app.py` died at import and the Factory could not start on the VM | fixed and proven on the VM | the block declares `pyyaml==6.0.2`; `apps/test_app_dependencies.py` walks each app's import graph and fails on an undeclared third-party module (falsified: `{'runner_app.py': ['pyyaml']} != {'runner_app.py': []}`); the VM run started the runner with no `--with` flag and an environment holding `pyyaml-6.0.2.dist-info` and `yaml` (`run/2026-11-02-11/evidence/pyyaml-start-proof.txt`) |

## Design Notes

- **The sync reads the gate's `merge/` worktree, reset to `origin/staging` first.** It is the runner's
  own staging tree (`GradeReadinessUseCase` reads the same path), the merge itself happens on GitHub, and
  the tree is behind after it. Resetting costs one fetch and one `reset --hard`; a `gh api contents` read
  would need an egress row the design does not have, and `work/staging` is only refreshed at start.
- **`board_set(item, fields)` in `shared-domain.md:123` became one field per call.** `gh project
  item-edit` changes one field of a non-draft item per invocation — the design's own row says so. The
  handler calls it twice per Story.
- **`board_add_item` takes an issue number, not a URL.** The adapter holds the repo, so it composes
  `https://github.com/<owner>/<name>/issues/<n>`; the cache keeps the number only, as
  `board.schema.json` closes `items[]` to three fields.
- **The PAT switch lives in `GitHubGhApi`.** `github.md` gives the board rows one identity cell, "bot,
  or the board PAT", so the same port keeps one implementation with two tokens. A `403` that is not a
  rate limit is retried once with the PAT; the keychain read is lazy and its absence is not a start
  fault (`macos-host.md` "Board PAT ... only if R68 needs it").
- **`gh project` takes no `--repo`.** `_spawn` appends `--repo <r>` to every command but `gh api`; a
  `gh project view --repo acme/shop` fails, so the guard widens to `project`. A test holds it.
- **The issue body carries the runner marker, not an Agent header.** `agent_marker("runner",
  "board:story:<id>")` is what `find_issue` matches, the whole marker and not the bare key: the closing
  ` -->` is what keeps Story `3-1` from matching the body of Story `3-10`. The header rule is for Agent
  bodies, and the runner is not an Agent.
- **`stories.yaml` has no Factory schema.** The sync reads it defensively: a document that is not a list,
  or an entry without the Story's id, gives no text and no error. `factory-plan.yaml` stays the one graded
  file (`CF610`).
- **The issue title is `<story id>: <title>`, the leader's decision.** It matches the squash-subject
  convention and keeps the id searchable; the body is `Epic`, `Order`, `Kind`, the Story's own words, then
  the runner marker the lookup needs.
- **The two title sources are the Ticket Tree's own.** The `Epic` field's title is the `Epic <n>:` heading
  of `epics.md`, or the `SPEC.md` H1 for a quick unit; the body text is the Story's paragraph in
  `epics.md`, or its `description` in `stories.yaml`. `factory-plan.yaml` gives the id, the title and the
  order, and the board mirrors the files the plan points at (FR-6).
- **The `merge/` worktree is shared with `SyncStagingCommand`.** Both run on the runner's one worker
  thread, so one sync reads a tree the other is not resetting at the same moment.
- **The board is a minute behind the merge, and that is the approved trade.** The AC reads "after each
  plan merge"; the sync runs on the next `loop` tick, inside 60 s, because four board writes per Story at
  about one per second cannot fit the 30 s the runner must answer a request in. The same tick is the
  retry: a refused sync leaves `synced_at` where it was, so the next one tries again, and a successful
  one moves the cache past the merge so the tick after it sends nothing.
- **The trigger and the handler read the cache the same way.** `cache_synced_at(document, owner,
  project_number)` answers `None` for a cache that names another owner or another project, exactly as
  `_cached_items` ignores such a cache; both layers therefore treat a foreign cache as no cache.
- **The request log has one home.** `REQUESTS_LOG`, `SUBMITTED`, `DONE`, `REFUSED` and `MERGE` live in
  `shared/domain/constants/requests.py`, and `rules/board.py`, `execute_request_usecase.py` and the
  request model import them; the board rule and the merge path cannot drift apart on a record kind.
- **The Status field is read before a field is created.** A board without `Status` cannot fill
  `status_field_id`, so the sync stops before it adds `Epic` or `Order` and leaves the board untouched.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- expected: every file formatted.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- expected: `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  expected: the baseline 2688 plus this Story's tests, all passed.
- `node --test "installer/**/test_*.mjs"` -- expected: `36 pass`, `0 fail`.

**UAT:** run `tests/uat/run/2026-11-02-11/` on `factory-lab`, 5 parts, `5 pass, 0 fail, 0 blocked`:
TC-3.6-01 parts 1–3 and TC-3.6-02 parts 1–2, all PASS (`summary.md`, §3 and §4). The run used the Story
3.5 stand-in `gh` with a local bare origin; TC-3.6-02's scratch keychain item
(`celestia.acme-uat36.board-pat`, a stand-in value) was read by a runner started in the guest's GUI iTerm
session, because macOS refuses that read over SSH (`evidence/tc-3602-keychain-ssh-read.txt`,
`tc-3602-keychain-gui.png`), and it is deleted again. The runner started with no `--with` flag because the
PEP 723 block declares `pyyaml` (`evidence/pyyaml-start-proof.txt`).

**Results (2026-11-03, design at `11c9643`; the leader commits):**
- `ruff format --check`: `909 files already formatted`.
- `ruff check`: `All checks passed!`.
- `pytest -q`: `2762 passed in 83.78s`, no failure. Baseline 2688, so 74 tests added.
- `node --test "installer/**/test_*.mjs"`: `36 pass`, `0 fail`.
- TC-3.6-01 and TC-3.6-02: **PASS**, run `tests/uat/run/2026-11-02-11/`. Part 1: three issues with
  `factory:story`, three `project item-add 3 --owner octocat`, `Epic`/`Order` created and set on every
  item, no `--single-select-option-id`, `board.json` with `project_number: 3` and three items, staging
  tree porcelain empty; `request.done` at 16:50:13 and the first `project` call at 16:50:16, so the
  `loop` timer sent the sync and the merge did not. Part 2: `issues 3 -> 3`, `items 3 -> 3`,
  `edits 6 -> 12`, same ids. Part 3: `issues 3 -> 4`, `items 3 -> 4`, the last issue is
  `3-7: The retry that keeps its place`, field ids unchanged. TC-3.6-02 part 1: 10 board calls, each
  `uat-token-1` then `uat-board-pat`, `board-pat-outside-board: 0`, two items, `health: []`; part 2: one
  `board:sync` problem with `gh project: HTTP 403: Resource not accessible by integration`, carried in
  `celestia status --json`, `items: 4 -> 4`, no `request.refused`.
- **Falsified, then restored:**
  - `board_is_behind` made to answer `False` always: the timer tests went red with
    `assert [] == [SyncBoardCommand()]` in
    `test_should_send_one_sync_when_the_cache_is_older_than_the_last_plan_merge`,
    `test_should_send_one_sync_when_the_board_has_no_cache`,
    `test_should_send_again_on_the_next_loop_when_the_sync_wrote_no_cache` and
    `test_should_send_no_second_sync_when_the_cache_caught_up` — no send at all, and the retry never
    happens. Restored, `26 passed`.
  - `_sync_story` lost its cache short-circuit (`issue = None`): `test_should_open_no_second_issue_and_add_no_second_item_when_the_sync_runs_twice` failed with `assert 6 == 3`. Restored, green.
  - `rules/board.py` set `EPIC_FIELD = "Status"`: `test_should_never_set_the_status_field_when_the_sync_runs` failed. Restored, green.
  - The handler's lookup passed the bare key again instead of the marker, with the fake reading the
    issues newest first: `test_should_tell_the_issue_of_3_1_from_the_issue_of_3_10_when_both_are_stories`
    failed with `assert [102, 102] == [101, 102]`. Restored to the marker, green.
  - The runner's block lost `pyyaml==6.0.2` again:
    `test_should_declare_every_third_party_import_when_an_app_carries_a_script_block` failed with
    `{'runner_app.py': ['pyyaml']} != {'runner_app.py': []}`, and
    `test_should_read_the_declared_dependencies_when_the_runner_block_is_read` failed on the list.
    Restored, green.
- **The runner starts from its own block.** `uv run --no-project
  runtime/celestia/apps/runner_app.py --help` installed `pyyaml` into the ephemeral env (`Installed 1
  package in 7ms`) and printed `usage: runner_app [-h] --home HOME --repo REPO`. `cli_app`, `hook_app`,
  `statusline_app` and `factory_exec` printed their own usage with no dependency added. The UAT run
  `tests/uat/run/2026-11-02-10/` recorded the failure this fixed in
  `evidence/harness-first-start-failure.log`, and run `2026-11-02-11` started the runner with no `--with`
  flag and proved the same on the VM (`evidence/pyyaml-start-proof.txt`: the process line, an environment
  holding `pyyaml-6.0.2.dist-info` and `yaml`, and a bare run reaching `argparse`).

## Deferred items this Story closes

- **G1** — the Epic and order carrier: closed by the `Epic` (text) and `Order` (number) project fields.
- **G2** — the board health key: closed by `board:sync`.
- **G17** — `SyncBoardCommand` as a status writer: the design row is already corrected, and the code
  proves it by never calling `board_set` with the status field.

## Seams left open (named, not built)

- **Epic 4** — Story status on the board (`celestia board status`): `board.json` caches
  `status_field_id` and `status_options` for it, and nothing writes them here.
- **Epic 5** — `grade.readiness` after a merge and the fix Story on a drop.
- **Epic 6** — the drift listing and the Retro branch.
- A Story removed from `factory-plan.yaml` keeps its issue and its board item; no AC names a removal.
