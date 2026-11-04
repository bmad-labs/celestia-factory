---
title: '4.10 Shared Agents can see Lab work in progress'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
baseline_commit: 'cf7c950b404d555416cc8515c5554340689c48ce'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/worktrees.jsonc'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.worktree.list.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `.factory/worktrees.json` is written only when a Story worktree is created (4.3) and parked (4.9), so its `head` and `dirty` go stale at once and the App Validator's worktree is never listed. `agent.worktree.list` answers `CF611`, so the five shared Agents cannot see what a Lab is doing right now (FR-7).

**Approach:** make the runner the one writer that keeps the file true: record the App Validator's worktree at Lab create, refresh `head` and `dirty` for every entry on each `loop`, and drop an entry whose worktree is gone. Add the read-only `ListWorktreesUseCase` behind `agent.worktree.list`. Teach the five shared Role skills to read any Lab worktree and never write it, and the two Lab skills to read only their own Lab. The read rule `Read(//<abs>/work/lab-*/**)` already ships with its double slash; pin it.

## Boundaries & Constraints

**Always:** the runner writes `worktrees.json`; `story` reads it and never writes it (AD-11). `head` is the worktree's `HEAD` and `dirty` is `git status --porcelain` truth, read at write time. A loop pass writes only when an entry changed, so no archive file is written per minute. The RPC answers the five shared Roles only; `may_call` refuses a Lab Agent with `CF201` before the handler lookup. The file names Lab worktrees only, `kind` `story` and `validator`, because the contract requires an `owner` and a `staging` or Role worktree has none. `agent.worktree.list` answers `parked` when true and lists `CF101`, because the record and the canon already carry both: the API shape was behind the record, not changing it.

**Never:** no `--add-dir` in any launch argv (it makes Lab paths writable, AD-8). No second copy of the `CF201` rule inside the use case. No write from `ListWorktreesUseCase`. No `kind` in the answer, and no `staging` or Role worktree in the file. No new `CFxxx` code. No hand-edit of a rendered design file: `agent.worktree.list.md`, `agent.worktree.list.schema.json` and `openrpc.json` come from `_api.json` through `designs/tools/render_api.py`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| LOOP_DIRTY | A Dev Agent writes a file, one `loop` passes | Entry keeps its fields; `head` and `dirty` match git | N/A |
| LOOP_GONE | The worktree folder has no `.git` | Entry dropped, file rewritten once | N/A |
| LOOP_QUIET | Nothing changed since the last write | No write, so no archive entry | N/A |
| LOOP_GIT_FAILS | `git` refuses a read | Entry kept as it was; warning logged | Next loop retries |
| LOOP_NO_FILE | `worktrees.json` absent | Nothing written | N/A |
| LIST_FILTER | `lab_id: lab-2` | Only Lab 2's entries | N/A |
| LIST_PARKED | Entry carries `parked: true` | Answer carries `parked: true`; a running entry omits it | N/A |
| LIST_BAD_ENTRY | Entry has no `head` string | Entry skipped, the rest answered | N/A |
| LIST_NONE | No Lab worktree yet | `{"worktrees": []}` | N/A |
| LAB_CREATE | Validator worktree already recorded | One entry, replaced by path | N/A |

</frozen-after-approval>

## Code Map

- `modules/delivery/usecases/dispatch_story_usecase.py:250-296` -- the entry shape to copy: `path`, `kind`, `owner`, `lab_id`, `story_id`, `branch`, `head` (`ref_sha(worktree, HEAD)`), `dirty` (`bool(status(worktree))`); `_record_worktree` replaces by path and by Story.
- `modules/delivery/usecases/park_story_usecase.py:56-70` -- the park mark; leave its write as it is, the loop refreshes the values.
- `modules/delivery/usecases/execute_request_usecase.py:546-564` -- `_validator_worktree` (called at `:343` and `:401`): the App Validator's detached `work/<lab>/validator`; record it here, so a replay records the same entry.
- `modules/delivery/delivery_module.py:18-24` -- the `loop` entry map; `delivery_controller.py:50-56` -- `build_result` and `loop` timer methods.
- `modules/story/usecases/record_holdout_result_usecase.py:1-30` + `story_controller.py:16-30` + `story_module.py:8-13` -- the shape of a read-only Story method, and the note that `CF201` comes from `may_call` (`agent_commands.py:52-57`, `rpc_server.py:196-213`).
- `shared/files/repositories/json_snapshot_repository.py:26-40` -- `read(name)` is `None` when never written; `replace` archives the old version, so write only on change.
- `shared/domain/apis/git_api.py:35-38,88` -- `ref_sha(path, "HEAD")` is `None` when absent; `status(worktree)` counts untracked files (`--untracked-files=all`).
- `shared/domain/rules/render_settings.py:66-74` -- `Read(/{home}/...` renders the double slash; `runtime/settings/po.json:20` carries it for the five shared Roles, `dev.json` and `validator.json` carry no Lab rule. `test_render_settings.py:166-186` already pins the rendered rule.
- `shared/api/impl/claude_cli_process_api.py:80-103` -- `launch_argv`: no `--add-dir` today; pin that.
- `skills/factory-{po,architect,delivery-manager,review-lead,operations-director}/SKILL.md` -- insert after `## Holdout Scenarios`; `skills/factory-{dev,validator}/SKILL.md` likewise. Keep `<!-- commands:start -->` blocks untouched (`tools/render_agent_commands.py`).
- Do not change `ParkStoryUseCase`, `SetRunStateUseCase`, or `DispatchStoryUseCase`'s write.

## Tasks & Acceptance

**Execution:**
- [x] `designs/03-ingress-api/_api.json` -- add `parked` (boolean, optional, "A parked Story keeps its worktree (AD-20)") to `agent.worktree.list`'s `output`, add `["CF101", "Input does not match the schema"]` after `CF207` in its `errors`, and add a second example whose entry holds `"parked": true`; then run `python3 tools/render_api.py` from `designs/` and `uv run --no-project tools/render_agent_commands.py` from the repo root, and never hand-edit `agent.worktree.list.md`, `agent.worktree.list.schema.json` or `openrpc.json` -- the approved detail change: `worktrees.jsonc:15` and `worktrees.schema.json:59-62` already carry `parked`, and `error-codes.md:14` gives `CF101` to every method, so the contract catches up to the record.
- [x] `runtime/celestia/modules/delivery/usecases/refresh_worktrees_usecase.py` -- NEW: `execute()` reads the snapshot, keeps an entry whose `.git` is missing out, recomputes `head` and `dirty` for the rest, and writes only when `worktrees` changed; `record(entry)` upserts one entry by `path`; a `FactoryError` or `OSError` from git keeps that entry and logs -- the one writer.
- [x] `runtime/celestia/modules/delivery/delivery_controller.py` and `delivery_module.py` -- `worktrees()` timer method and `"delivery.worktrees"` first in the `loop` map -- a refresh that also runs while paused.
- [x] `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` -- `_validator_worktree` calls `record` on both paths (the existing worktree and the new one) with `kind: validator`, `owner: <lab>-validator`, `lab_id`, `branch` = `current_branch or origin/staging`, `head`, `dirty` -- the validator worktree is created by Lab create.
- [x] `runtime/celestia/modules/story/usecases/list_worktrees_usecase.py` -- NEW: `execute(lab_id=None)` reads the snapshot, answers entries carrying a `lab_id`, shaped to the contract fields (`path`, `owner`, `lab_id`, `story_id`, `branch`, `head`, `dirty`, `parked` when true), skipping an entry without a string `head` or `owner` -- read-only.
- [x] `runtime/celestia/modules/story/models/presenters/worktree_list_presenter.py` -- NEW: `to_data()` returns `{"worktrees": [...]}`, and `message` defaults to `ErrorCode.OK.message` -- the controller's `Response.ok` shape.
- [x] `runtime/celestia/modules/story/story_controller.py` and `story_module.py` -- `worktree_list` and `"agent.worktree.list"` in the map.
- [x] `runtime/celestia/apps/runner_app.py` -- build `RefreshWorktreesUseCase`, pass it to `ExecuteRequestUseCase` and the controller, and build `ListWorktreesUseCase(snapshots)` for `StoryController`.
- [x] `skills/factory-po`, `factory-architect`, `factory-delivery-manager`, `factory-review-lead`, `factory-operations-director` `SKILL.md` -- a `## Lab work you can read` section: `celestia worktree list` names each Lab worktree with its Story, branch, `head`, `dirty` and `parked`; the paths under `~/.celestia/<repo>/work/lab-*/` are readable, including uncommitted work; writing there is forbidden, and a change belongs in a Plan or Blueprint PR; the Review Lead's per-PR reviewer subagent still sees only its review packet (AD-21).
- [x] `skills/factory-dev`, `skills/factory-validator` `SKILL.md` -- a `## Your Lab only` section: read your own Lab's worktree only; another `work/lab-*/` folder is not yours (AD-8).
- [x] `runtime/celestia/modules/delivery/usecases/test_refresh_worktrees_usecase.py` -- NEW: dirty flips, head moves, a gone folder drops the entry, an unchanged pass writes nothing, a git failure keeps the entry, a missing file writes nothing, `record` replaces by path.
- [x] `runtime/celestia/modules/delivery/usecases/fakes.py` -- a `FakeWorktreeGit` with `ref_sha` and `status` per path and a `failures` hook.
- [x] `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` -- a Lab create records the validator entry once, and a replay records it once.
- [x] `runtime/celestia/modules/story/usecases/test_list_worktrees_usecase.py` -- NEW: the `lab_id` filter, `parked` passed through, a malformed entry skipped, no Lab entry answers empty, and the snapshot is never replaced.
- [x] `runtime/celestia/modules/story/test_story_module.py`, `runtime/celestia/modules/delivery/test_delivery_module.py`, `runtime/celestia/modules/delivery/test_delivery_controller.py`, `runtime/celestia/apps/test_runner_app.py` -- the new method, the new `loop` entry and the fourth `DeliveryController` stub in the expected maps, timer lists and constructors (`test_runner_app.py:294,426-443`).
- [x] `runtime/celestia/shared/transports/rpc/test_rpc_server.py` -- a Lab session calling `agent.worktree.list` answers `CF201` before any handler.
- [x] `runtime/celestia/shared/files/repositories/test_shared_skill_lab_work.py` -- NEW: the five shared skills name `celestia worktree list` and forbid writing, the two Lab skills name their own Lab only.
- [x] `runtime/celestia/shared/api/impl/test_claude_cli_process_api.py` -- a new test that `launch_argv` holds no `--add-dir`; the `Read(//` shape needs no new pin, because `test_render_settings.py:166-186` already asserts the rendered rule for the five shared Roles.

**Acceptance Criteria:**
- Given a worktree is created, parked or removed, or a loop runs, when the runner writes, then `.factory/worktrees.json` names each Lab worktree's owner, Lab, Story, branch, path, `HEAD` SHA and uncommitted state, and a gone worktree's entry is gone.
- Given a shared Agent runs `celestia worktree list`, when the call reaches the runner, then it answers that list; given a Lab Agent runs it, then it is refused `CF201` with no entry data.
- Given a shared Agent's `--settings`, when it is rendered, then `permissions.allow` holds `Read(//<abs>/work/lab-*/**)` and its launch argv holds no `--add-dir`; its Role skill forbids writing into a Lab worktree.
- Given a Lab Agent, when it reads its Role skill, then the skill tells it to read only its own Lab.

## Deferred

- The `worktree_remove` caller stays Epic 5's merge path (`shared-domain.md:124`); the loop drops an entry whose folder is gone or whose Lab is closed, so no entry outlives its worktree or its Lab. Blocker: Epic 5.
- A Story that merges from `parked` keeps a `parked: true` entry until the folder goes. Blocker: Epic 5's remove.
- Lab worktrees only. `work/staging` and the five `work/<role>` worktrees have no `owner` and no Lab, and the RPC output requires `owner`, so no call can name them. Blocker: `worktrees.schema.json`, which requires `kind` (`:19-25`) while `owner` and `lab_id` stay optional (`:39-44`), so the record cannot mark which entries are listable; the schema change is a design edit outside this Story.
- `modules.md` gains no writer row for `RefreshWorktreesUseCase`, so the design package does not name the `loop` writer. Blocker: the design package; one row in the `delivery` use-case table for `bmad-correct-course`.
- `agent.worktree.list`'s error table keeps `CF611` (`agent.worktree.list.md:44`) after the method is built, so the contract still offers an answer it can no longer give. Blocker: the design package; drop the row from `_api.json` and re-render, outside this Story's approved change.

## Implementation Notes

## Spec Change Log

## Review Triage Log

| Id | Layer | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- | --- |
| R1-1 | blind, edge | A destroyed Lab's validator entry stays listed, and a refused launch records an entry for a Lab it then closes | fixed | patch | `refresh_worktrees_usecase.py:_closed_labs` drops an entry whose latest `lab.*` record is `lab.destroyed`; `test_should_drop_only_the_entry_of_a_closed_lab` |
| R1-2 | blind, edge, verification-gap | `list_worktrees_usecase` checks only `head` and `owner`, so an entry missing `branch`, `path` or `dirty` breaks the answer against the schema | fixed | patch | `list_worktrees_usecase.py:REQUIRED` checks every required field and its type; the schema test validates the answer |
| R1-3 | blind, edge | `_record_validator` runs git reads on the existing-worktree path, so a git failure fails a Lab create or its replay | fixed | patch | `execute_request_usecase.py:_record_validator` catches `FactoryError`/`OSError`, logs, and lets the create continue |
| R1-4 | blind | `record` replaces the whole entry by path, dropping any field a caller omits | fixed | patch | `refresh_worktrees_usecase.py:record` merges into the existing entry; `test_should_keep_the_fields_a_caller_omits_when_the_same_path_is_recorded` |
| R1-5 | blind | The five shared skills claim no launch adds `--add-dir`, so the path stays read-only, but a `Bash` write is not blocked in the MVP | fixed | patch | Each skill says a file-tool write is refused, a `Bash` write is forbidden though not blocked until AD-15, and the Agent must not do it |
| R1-6 | blind, verification-gap | `runner_app.py:616` wiring has no test | fixed | patch | `test_should_answer_the_worktree_list_when_a_bound_po_session_calls_it` builds the runner and lists as a bound PO |
| R1-7 | blind, verification-gap | A git that cannot resolve `HEAD` has no test | fixed | patch | `test_should_keep_the_entry_when_git_cannot_resolve_head` |
| R1-8 | blind, verification-gap | The required-field validation has no test | fixed | patch | Three missing-field cases, five wrong-type cases, and the schema test in `test_list_worktrees_usecase.py` |

## Design Notes

- **Approved 2026-11-04.** Q1: `parked` and `CF101` are a detail change to `agent.worktree.list` — the record and the canon already carried both, so the `_api.json` edit and its render catch the contract up and no generated file is hand-edited; `parked` is the one fact the answer cannot derive, so shipping without it would show a parked Story as live work. Q2: the file names Lab worktrees only — `staging` and Role worktrees have no `owner` for the contract, and listing them would need a writer at `control.start` and at each shared session launch; the exclusion is deferred with `worktrees.schema.json` as the blocker. Also accepted: the separate `loop` entry; write only on change; a missing `.git` drops the entry while a failed git read keeps it; a park does not refresh `head` or `dirty`; `parked` only, not `kind`; G32 is already satisfied and pinned by `test_render_settings.py:166-186`; the `modules.md` writer row is deferred with the design package as its blocker.
- **Where the boundary sits.** `worktrees.jsonc:15` already carries `// "parked": true` and `worktrees.schema.json:59-62` declares it; `error-codes.md:14` gives `CF101` to every method; `agent.worktree.list.md:43` already carries `| refused | CF201 | ROLE_NOT_ALLOWED | Lab Agents cannot list other Labs |`. The output and the error table were the two places behind the record, so the API shape was behind the record, not changing it.
- **Why a separate `loop` entry, not `ReconcileRunsUseCase`.** Reconcile returns early when the Factory is paused or the registry does not read (`reconcile_runs_usecase.py:74-76`), and the AC says every loop; a file refresh inside it is Divergent Change.
- **Why `execute()` compares `worktrees` and not `updated_at`.** `replace` archives the old file (`json_snapshot_repository.py:50-66`), so a minute-by-minute write would fill `archive/`. `updated_at` is the time of the last real change, which is what the field means to a reader.
- **Why a missing `.git` drops the entry but a failed git read keeps it.** A folder without `.git` is a removed worktree; a git that refuses says nothing about the worktree, and dropping a live Story's entry would hide work.
- **Why a park does not refresh its own `head` and `dirty`.** The mark write keeps the last values and the next loop (≤60 s) makes them true; the Dev session has already stopped, so nothing changes the worktree in between. A git read inside `ParkStoryUseCase` would cost a second write per park and change five existing tests.
- **Why `parked` and not `kind` in the answer.** The contract requires `owner`, so `staging` cannot be listed; a Story entry has `story_id` and a validator entry does not, so `kind` adds nothing a reader cannot see. `parked` is the one fact the answer cannot derive.
- **The read rule is not what grants the read today.** `permissions.allow` also holds the bare `Read` (`runtime/settings/po.json:13-21`), so the rule is the designed carrier for AD-15's sandbox, not the MVP gate. The AC asks for its presence and shape, and the skill is the MVP control that keeps a Lab Agent inside its Lab.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- 914 files already formatted, clean.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- All checks passed.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- 3897 passed (baseline 3883, +14 new: 4 refresh, 9 list, 1 record-failure), no skips.
- `node --test "installer/**/test_*.mjs"` -- 36 passed, unchanged.
- From `designs/`: `python3 tools/render_api.py` then `V tools/check_api.py` -- methods 44, negative cases 270, problems 0; and `V <skill>/scripts/validate_json.py 03-ingress-api .` -- BAD 0.
- `uv run --no-project tools/render_agent_commands.py --check` -- no drift after the render (the `CF101` row reaches the catalog; the output change does not).

**Manual checks (if no CLI):**
- `runtime/settings/po.json` carries `Read(/{{home}}/work/lab-*/**)`, which renders to `Read(//`; `test_render_settings.py` pins the rendered rule for the five shared Roles. No template change was needed.
- `execute_request_usecase.py:589-594` catches `FactoryError`/`OSError` from the worktree record so a Lab create still finishes. `test_should_accept_the_lab_create_and_log_a_warning_when_the_worktree_record_fails` raises `OSError` from `FakeWorktrees.record` and checks the accepted answer, the `lab.created` record, and the warning. Delete the `try`/`except` and the test fails (`KeyError: 'outcome'`: the create turns into a refusal).

### UAT

Run `tests/uat/run/2026-11-04-13/` on the VM `factory-lab`, headless: 4 PASS, 0 FAIL, 0 BLOCKED; 24 of 24 checks passed. No product defect. No real Claude Code turn ran and no real GitHub, product repo or User keychain was touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.10-01 | PASS | `tests/uat/run/2026-11-04-13/` | One loop rewrote the stale entry to `head` `4d1ed7d3b083daa84cdf314f00b16d51280ad7c2` (equal to `tc-4101-head.txt`) with `dirty: true`, and the pass 70 s later wrote no second version (`archive-diff=0`, `quiet.json` equal to `worktrees.json`) (6/6) |
| TC-4.10-02 | PASS | `tests/uat/run/2026-11-04-13/` | The PO answered `ok 2` with both `lab-1` entries, `parked: true` on Story 4.9 only, and the Dev answered `refused` `CF201` with `exit=3` and no `worktrees` key (7/7) |
| TC-4.10-03 | PASS | `tests/uat/run/2026-11-04-13/` | The relaunched PO's `po.json` allow list held `Read(//tmp/cfuat-37/home/work/lab-*/**)`, and the recorded argv row and the live argv both held no `--add-dir` (6/6) |
| TC-4.10-04 | PASS | `tests/uat/run/2026-11-04-13/` | Both Lab skills read `own=True nothing-else=True another=True cf201=True shared=False`, only those two carry `## Your Lab only`, and the five shared skills kept the read rule and the write ban (5/5) |

Run `tests/uat/run/2026-11-04-12/` failed TC-4.10-01 (2/6) and TC-4.10-03 (3/8) on case material only, not on the product: the seeded `worktrees.json` landed after the runner had read its write journal, so `CommitStateUseCase` moved it to `archive/rejected/` before the first refresh read it; and `start-harness.sh fresh` left no tmux server, so `RefreshSessionStatusUseCase` kept every status and never relaunched the dead-pid PO. Both cases were corrected (stop the runner before the seed; create the `factory` session) and passed in `2026-11-04-13`.

**AC coverage:** AC 1 is proved by TC-4.10-01 for the `loop` refresh — one pass makes `head` the real `HEAD` and `dirty` true, and a quiet pass writes nothing; the drop of a gone worktree and of a closed Lab's entry has unit proof only (`test_refresh_worktrees_usecase.py`), because no case removes a worktree. AC 2 by TC-4.10-02. AC 3 by TC-4.10-03 (the rendered `Read(//<abs>/work/lab-*/**)` and no `--add-dir` in both argv records) and by the five shared skills in TC-4.10-04, which forbid a write. AC 4 by TC-4.10-04.

## UAT cases

- `tests/uat/testcases/TC-4.10-01-worktrees-json-follows-the-worktree.md` -- Given a running Factory with a claimed Story, when the Dev Agent writes an uncommitted file and one loop passes, then `worktrees.json` carries that entry with `head` = `git rev-parse HEAD` and `dirty` true.
- `tests/uat/testcases/TC-4.10-02-shared-lists-and-lab-is-refused.md` -- Given the PO and Dev tmux panes, when each runs `celestia worktree list`, then the PO gets the entries (with `parked` on a parked Story) and the Dev gets `CF201`.
- `tests/uat/testcases/TC-4.10-03-settings-allow-the-lab-read.md` -- Given the PO's rendered settings and live `claude` argv, then the allow rule holds `Read(//` and the argv holds no `--add-dir`.
- `tests/uat/testcases/TC-4.10-04-a-lab-reads-its-own-lab.md` -- Given the Dev and Validator skills, then each names its own Lab only.
