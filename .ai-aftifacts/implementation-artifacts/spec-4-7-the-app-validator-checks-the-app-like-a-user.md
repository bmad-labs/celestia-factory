---
title: 'Story 4.7: The App Validator checks the app like a user'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
baseline_commit: 'aa7c84f'
context:
  - '.ai-aftifacts/implementation-artifacts/epic-4-context.md'
deferred:
  - summary: >-
      The two Gold readiness checks still answer no: `holdouts-on-staging` has no reader of the
      `holdout.result` records this Story writes.
    evidence: >-
      `readiness_grade.py:14` lists the check and `grade_readiness_usecase.py:78-85` answers six checks
      only, so the two Gold ones fall to `answers.get(check, False)`. This Story makes the records exist
      (`grades/staging-holdouts.jsonl`); grading them is Story 5.9 (`epic-4-context.md:602`). Blocker: the
      grading path, which no Epic 4 Story builds.
  - summary: >-
      `holdout_read` never carries the App Validator's own reads, so nothing records that its transcript
      holds holdout text.
    evidence: >-
      AD-10 sets the flag from a denied call (`ARCHITECTURE-SPINE.md:321`), and the guard exempts the
      Validator (`check_tool_use_usecase.py:51-55`), so its allowed reads write no alert; `relaunch.py:30-33`
      then resumes it, which is correct for the one Role that may read them. What is missing is a carrier
      for "this transcript holds holdout text" that does not depend on the Role. Blocker: a per-transcript
      flag or a design clause; AD-10 names the session flag as the only carrier.
  - summary: >-
      The app lifecycle — clean checkout, start, drive, stop, port kill, cleanup — is skill text, so only a
      UAT and the skill-text test can prove it.
    evidence: >-
      The design's API list holds no app command (`designs/README.md:137-146`), AD-16 keeps the runner out
      of product code (`ARCHITECTURE-SPINE.md:424`), and `app-under-test.md:5` puts every step in the
      Validator's own `Bash`. Blocker: a runner-side lifecycle command, which the design does not have.
  - summary: >-
      A Validator session that dies mid-run leaves its `.app` checkout, its `.runs/<sha12>/` output and the
      app process behind.
    evidence: >-
      Cleanup is the Validator's own last step (`app-under-test.md:16`), and nothing on `session.ended`
      removes a Lab worktree's folders (`stop_session_usecase.py`, AD-1). The next run recovers: the port
      kill frees the range and `rm -rf .app .runs` clears the folders. Blocker: an owner for a dead Lab
      session's leftovers, which the design gives to no Story.
  - summary: >-
      `agent.holdout.result` declares no `CF103`, yet the RPC layer refuses a holdout path in every `agent.*`
      input with it, so the method's error table and its response schema are narrower than the code.
    evidence: >-
      `rpc_server.py:215-229` checks `first_holdout` for every agent method, and
      `agent.holdout.result.schema.json`'s failure `code` enum holds six codes without `CF103`. TC-4.7-02
      therefore proves `CF101` for a bad `scenario_id`, and the holdout-path refusal stays with TC-2.1-03,
      which runs a `channel post`. Blocker: the design package, which this Story may not change.
  - summary: >-
      Ringing the App Validator from the runner, instead of relaying through the Delivery Manager, needs a
      new `inbox.item` value.
    evidence: >-
      `ReadBuildResultUseCase._ring` writes one `build-result` item to the DM and wakes it
      (`read_build_result_usecase.py:234-251`); ringing `lab-<n>-validator` the same way needs a `validation`
      value in `P_INBOX_ITEM.schema.json`'s `item` enum (`:17-33`) and a re-render. That is a design change
      for `bmad-correct-course`, so this Story relays through the DM skill instead. Blocker: the record
      schema, not this code.
  - summary: >-
      The app's environment, including every `app.env` secret, stays visible in `ps -E` for the life of the
      app process.
    evidence: >-
      `set -a; . secrets/app.env` exports the names into the app's own process, and no MVP step scrubs that
      environment before `app_start_command` runs. AD-22's MVP accepts the exposure
      (`ARCHITECTURE-SPINE.md:556`) and passes the secrets only into the app under test. Blocker: a design
      clause that names how the app reads its secrets without the process environment.
  - summary: >-
      `app-start-<sha12>.log` is kept at the worktree root and never scrubbed, so a failed start's log can
      hold a value the app echoed.
    evidence: >-
      The start log sits outside `.runs/<sha12>/`, and `app-under-test.md:15` deletes the run output only,
      so the design names the kept log; the Help Request at step `lab` needs that path. Blocker: a design
      clause that says when the log is removed and how a secret it echoed is redacted.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A Story reaches `in-review` and nothing ever runs its app. `agent.holdout.result` is in the
contract and answers `CF611` (`rpc_server.py:163-169`), the `story` module serves `agent.run.set` alone
(`story_module.py:9-10`), no command carries the Lab's ports or the app's secrets into a session
(`session_environment.py:28-49`), and `skills/factory-validator/SKILL.md` has no step that starts an app.
So every PR would reach review unproven, and the two Gold readiness checks can never turn yes.

**Approach:** Four small code pieces and two skill sections. The runner loads `app_env_keys` into
`~/.celestia/<repo>/secrets/app.env` at `celestia start`, refusing `CF604` with the key's name; a
Validator session's env gains `FACTORY_LAB_PORT_BASE`, `FACTORY_LAB_DB` and `FACTORY_LAB_PROJECT`; the
`story` module serves `agent.holdout.result` and writes `{target, story_id, scenario_id, sha, result}` to
`runs/<id>/holdouts.jsonl` or `grades/staging-holdouts.jsonl`. The `factory-delivery-manager` skill then
says: on an `in-review` `build-result` item, send the Lab's Validator one `SendMessage` to start
validation. The `factory-validator` skill then says, in order: take the Story with `run set`
`to: validating` at the build result's `head`, make a clean checkout of that SHA, source `app.env`, free
only its own port range, start, retry once, drive with Playwright, `pexpect` or `curl`, check each
criterion, run each Scenario and record it, tell the Dev Agent in plain words, then stop the app and
delete the run output whatever happened.

## Boundaries & Constraints

**Always:** the app runs from a clean checkout of the committed SHA, never from the Validator's own tree
(`app-under-test.md:8`); a holdout result leaves as `{scenario_id, sha, result}` and nothing else, with
`target` `story` or `staging` and no `story_id` for `staging` (`holdout.result.md:25-30`); the Validator
never changes product code (FR-7); one retry, then a Help Request at step `lab` with the start log path
(`app-under-test.md:22`); a port kill names only the Lab's own hundred ports (`app-under-test.md:24`); the
run output is deleted and the app and its containers stop at the end of every run, failure included
(`:15-16`); the DM relays an `in-review` build result to the Lab's Validator with one `SendMessage`;
`shared/domain/` imports the standard library only.

**Never:** do not let the runner start product code (AD-16 `:424`); do not ring a Validator from the runner
until the record schema holds a `validation` item; do not write holdout text to a Channel,
Wiki, Diary, message, PR or record; do not read the holdouts from git history; do not add a new record kind
or error code; do not change the design package in this Story; do not touch the two Gold readiness checks.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| STORY_RESULT | `target: story`, `story_id`, `scenario_id`, `sha`, `result` | One `holdout.result` in `runs/<id>/holdouts.jsonl`, `data.record_id` | N/A |
| STAGING_RESULT | `target: staging`, no `story_id` | One record in `grades/staging-holdouts.jsonl` | `target: story` with no `story_id` is `CF101` from the contract |
| REPEAT | The same `request_id` and fields | The first record's id, nothing appended | Different fields is `CF104` |
| SECRET_MISSING | `app_env_keys` names an item the keychain does not hold | No `app.env`, no session launched | `CF604` naming the key |
| SECRETS_EMPTY | `app_env_keys = []` | A stale `app.env` is removed | N/A |
| SECRETS_QUOTED | A value with a space, a quote or `$` | One `NAME=<quoted value>` line | N/A |
| LAB_ENV | A Validator session in `lab-2` | `FACTORY_LAB_PORT_BASE=4200`, `FACTORY_LAB_DB=lab-2`, `FACTORY_LAB_PROJECT=lab-2` | N/A |
| NOT_A_VALIDATOR | A Dev Agent calls `agent.holdout.result` | Refused before any handler | `CF201` |

</frozen-after-approval>

## Open Questions

None. The wake question is answered B (leader, 2026-11-04): after the Delivery Manager reads its
`build-result` item, it sends the Lab's Validator one `SendMessage` (`lab.created.validator_name`) to start
validation. Ringing the Validator from the runner would need a new `inbox.item` value, so it waits for
`bmad-correct-course` (see the `deferred:` entry).

## Code Map

- `runtime/celestia/shared/domain/entities/run.py:21-45` -- `RUN_STATE_MOVES` already holds `(BUILDING, VALIDATING): "validator"`, and `move` owns the Lab loop counters. Nothing changes here.
- `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:126-140` -- `_fields` writes `sha` for a move that names one, so `to: validating` already records the validated commit.
- `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py:530-546` -- the `reviewing` `CF611` test; the `building → validating` row has no test yet.
- `runtime/celestia/shared/domain/rules/record_files.py:26-46,74-83` -- `record_source("holdouts", story_id=…)` and `record_source("staging-holdouts")`; `lab_of` reads `lab-<n>` off an agent id.
- `runtime/celestia/shared/domain/rules/record_catalog.py:65-84` -- `holdouts` → `runs/{story_id}/holdouts.jsonl`, `staging-holdouts` → `grades/staging-holdouts.jsonl`. Both already exist.
- `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_HOLDOUT_RESULT.schema.json` -- five fields, `story_id` optional; a log append is schema-checked (`jsonl_record_repository.py:127-133`), so a wrong field is `CF101` at the append.
- `runtime/celestia/shared/domain/rules/holdout_path.py:15-26` -- `is_holdout`; the RPC layer refuses a holdout path in any `agent.*` input with `CF103` (`rpc_server.py:215-229`), `holdout result` included.
- `runtime/celestia/shared/domain/rules/agent_commands.py:52-57` + `rpc_server.py:198-213` -- `may_call` refuses a Role the catalog omits with `CF201` before the handler lookup; `agent.holdout.result` is Validator-only (`agent_command_catalog.py:817-861`).
- `runtime/celestia/modules/story/story_controller.py`, `story_module.py:9-10`, `usecases/__init__.py` -- where the new controller entry, module entry and `USE_CASES` entry join.
- `runtime/celestia/modules/memory/models/presenters/record_written_presenter.py` -- the `{record_id}` shape a write answers; the `story` module gets its own copy.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:98-131` -- the start's order; the secrets load goes before `_launch_shared_agents`.
- `runtime/celestia/shared/domain/types/factory_home.py:85-87` -- `app_token_file` is `root/secrets/app-token`; `secrets` and `app_env_file` join it.
- `runtime/celestia/shared/files/repositories/factory_files.py:60-75` -- `replace_file(path, data, mode=0o600)` is the one whole-file write.
- `runtime/celestia/shared/api/impl/macos_keychain_api.py:22-46` -- `read(service, account)`; `None` when the item is absent, `CF604` when the keychain cannot answer.
- `runtime/celestia/shared/api/impl/github_app_token_api.py:100-107` -- the existing item naming `celestia.<slug>.<name>` with the App id as account; the app keys take the repo slug instead.
- `runtime/celestia/shared/domain/rules/session_environment.py:28-49` -- the one env every session gets; `SECRET_NAME` keeps secret-looking names of the User's login out.
- `runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:133-136` -- the only caller of `session_environment`.
- `runtime/celestia/shared/domain/rules/lab_slot.py:35-37` + `constants/timings.py:14-16` -- `port_base("lab-2")` is `4200`; reuse, never recompute.
- `runtime/celestia/apps/runner_app.py:237-251,283-320,802-821` -- the two construction sites; `OutsideCalls` holds the one `KeychainApi`, so a test replaces it.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:234-251` -- `_ring`: the DM item and wake. It stays unchanged; the DM relays the start (Open Question B).
- `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_LAB_CREATED.schema.json:35` -- `lab.created.validator_name`, the display name the DM messages.
- `skills/factory-delivery-manager/SKILL.md:44-65` -- the `## Labs` section; the relay step follows it, and `:10` already says another Agent is reached by its display name.
- `skills/factory-validator/SKILL.md:29-41` -- the `## Holdout Scenarios` section the new section follows; `:1-8` holds the Role line.
- `runtime/celestia/shared/files/repositories/test_dev_skill_story_pr.py` + `po_skill_section.py:8-22` -- the skill-text test shape to copy, `section(heading, skill=…)`.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/app_environment.py` -- `APP_ENV_NAME = "app.env"`, `app_env_text(values)` answering one `NAME=shlex.quote(value)` line per key, `""` for no keys -- the file the Validator sources is the only carrier of the app secrets (AD-22 `:556`) -- `test_app_environment.py` (plain, space, single quote, `$HOME`, empty value, no keys).
- [x] `runtime/celestia/shared/domain/types/factory_home.py` -- `secrets` and `app_env_file`; `app_token_file` reads through `secrets` -- one name per path (D6) -- `test_factory_home.py`.
- [x] `runtime/celestia/shared/files/repositories/file_app_env_repository.py` -- `write(values)` via `replace_file(..., 0o600)` and `clear()` -- a whole-file replace leaves no stale key -- `test_file_app_env_repository.py` (mode, content, clear).
- [x] `runtime/celestia/modules/control/usecases/load_app_environment_usecase.py` -- for each `app_env_keys` entry, the entry is both the env name and the keychain item's service; read `KeychainApi.read("celestia.<repo>.app-env", entry)`, so the service is the item and the account is the entry (`macos-host.md:48`); a `None` refuses `CF604` naming the entry and writes nothing; a name that is not `[A-Z_][A-Z0-9_]*` refuses `CF608` naming it; an empty list clears the file -- AD-22 `:555-556`, `configuration.md:24` -- `test_load_app_environment_usecase.py` (all present, first missing, second missing, empty list removes a stale file, unreadable item keeps its message).
- [x] `runtime/celestia/modules/control/usecases/start_factory_usecase.py` -- take the loader and call it before `_launch_shared_agents` -- a missing key must refuse before any session exists -- `test_start_factory_usecase.py` (a `CF604` loader starts no session and launches nothing).
- [x] `runtime/celestia/shared/domain/rules/session_environment.py` -- for `Role.VALIDATOR`, add the three Lab values from `lab_of(agent_id)` and `port_base`; no other Role gets them -- `app-under-test.md:9`, AD-20 `:522` -- `test_session_environment.py` (a Validator of `lab-2`, a Dev, a shared Role, a Validator id with no Lab).
- [x] `runtime/celestia/modules/story/models/requests/holdout_result_request.py` + `models/presenters/holdout_result_presenter.py` -- `from_params` through `bound_caller`; `data` is `{record_id}` -- `agent.holdout.result.md:17-28` -- `test_story_controller.py`.
- [x] `runtime/celestia/modules/story/usecases/record_holdout_result_usecase.py` -- path from `record_source("holdouts"|"staging-holdouts")`, fields `{target, scenario_id, sha, result}` plus `story_id` when `story`; a repeat `request_id` answers the first record; a Story the Lab does not hold in `validating` is `CF101`, a `staging` result that names a `story_id` is `CF101`, and a catalog miss is `CF102` -- `holdout.result.md:25-30`, `modules.md:284` -- `test_record_holdout_result_usecase.py` (story run, staging run, repeat id, `CF104`, the record holds no other field, each refusal).
- [x] `runtime/celestia/modules/story/story_controller.py`, `story_module.py`, `usecases/__init__.py` -- `holdout_result` on `agent.holdout.result`; `USE_CASES` gains the class -- `modules.md:278-284` -- `test_story_module.py` (both methods, in catalog order), `test_story_controller.py`.
- [x] `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py` -- pin `building → validating` by the Validator, with the `sha` in the record -- `run.py:25`, `designs/README.md:165` -- that test.
- [x] `runtime/celestia/apps/runner_app.py` -- build `RecordHoldoutResultUseCase` into `StoryController`; build `LoadAppEnvironmentUseCase(config, outside.keychain, FileAppEnvRepository(home.app_env_file), repo.slug)` into the start, so `OutsideCalls` carries the one keychain -- `test_runner_app.py` (the pinned method list gains `agent.holdout.result`).
- [x] `skills/factory-validator/SKILL.md` -- `## Validate a Story` after `## Holdout Scenarios`: take the Story with `run set` `to: validating` at the result's `head`; `git show <sha>:<spec_path>` for the criteria; `git worktree add --detach .app <sha>` and `cd .app`; `app_start_command` from `.app/.factory-runtime/config/factory.toml`; `lsof -ti tcp:$FACTORY_LAB_PORT_BASE-$((FACTORY_LAB_PORT_BASE+99)) | xargs -r kill`, and no port outside the range; one `Bash` call that runs `mkdir -p .runs/<sha12>`, sources `set -a; . "$FACTORY_HOME/secrets/app.env"; set +a`, starts `app_start_command` into `app-start-<sha12>.log` and `unset`s the names, because each call is a new shell and no secret may reach a transcript, Channel or PR; one retry then `celestia help-request open` at step `lab`; Playwright, `pexpect` or `curl`; each criterion and each Scenario; `celestia holdout result` per Scenario with `target: story`, or `target: staging` with no `story_id`; `SendMessage` the Lab's Dev Agent in plain words with no Scenario text; then `docker compose -p "$FACTORY_LAB_PROJECT" down`, stop the process, `git worktree remove --force .app`, `rm -rf .runs/<sha12>`, `git worktree prune` whatever happened -- `epics.md:1359-1378`, `app-under-test.md` -- `test_validator_skill_validation.py` (one wording per clause, the secrets kept in the start call, one `.runs/` path, and the section's place after `## Holdout Scenarios`).
- [x] `skills/factory-delivery-manager/SKILL.md` -- a `## Validate a Story` step: when a `build-result` item reads `in-review`, read the Story's run record for its `lab_id`, read the `lab.created` row for that id, add that Validator to `contacts.json`, and send one `SendMessage` by its `validator_name` naming the Story and the result's `head`; a `blocked` result sends none -- Open Question answer B, AD-12 `:363` -- `test_delivery_manager_skill_validation.py` (the relay step, the run's `lab_id`, the matching Lab row, the contact step, and no message on `blocked`).
- [x] `.ai-aftifacts/implementation-artifacts/deferred-work.md` -- add this spec's `deferred:` entries and narrow the Gold-check entry to Story 5.9 -- the register rule.
- [x] `tests/uat/testcases/TC-4.7-*.md` + `tests/uat/test-plan.md` -- one case per line under `## UAT cases` -- `manual-testing` convention.

**Acceptance Criteria:**
- Given a Story result `in-review` at a committed SHA, when the Validator runs `celestia run set` `to: validating` with that `sha`, then one `run.state-changed` `building → validating` records it (`epics.md:1359-1360`, `designs/README.md:165`).
- Given that SHA, when the Validator starts the app, then it runs from a clean checkout of that commit with `FACTORY_LAB_PORT_BASE`, `FACTORY_LAB_DB`, `FACTORY_LAB_PROJECT` and the `app.env` secrets in its environment (`epics.md:1361`, `app-under-test.md:8-10`).
- Given each Holdout Scenario run, then one `holdout.result` carries `{scenario_id, sha, result}` and nothing else, with `target` `story` or `staging` and no `story_id` for `staging` (`epics.md:1365-1366`).
- Given a failed criterion or Scenario, then the Dev Agent hears what failed in plain words with no Scenario text (`epics.md:1368-1369`).
- Given the run ends, then `.runs/<sha12>/` is deleted and the app and its containers are stopped, on a failure as on a pass (`epics.md:1371-1372`).
- Given an app that does not start, then one retry, then one Help Request at step `lab` naming the start log path (`epics.md:1374-1375`).
- Given a port in the Lab's range in use, then only that range is killed and the start retried once (`epics.md:1377-1378`).
- Given `app_env_keys` names a key the keychain does not hold, then `celestia start` refuses `CF604` naming it and writes no `app.env` (`configuration.md:24`, AD-22).
- Given every `app_env_keys` entry is a keychain item whose service is `celestia.<repo>.app-env` and whose account is the entry, then `secrets/app.env` is mode `0600` and holds one `NAME=<quoted value>` line per entry.
- Given a `build-result` item reads `in-review`, then the Delivery Manager sends the Lab's Validator one `SendMessage` naming the Story and the SHA; a `blocked` result sends none.

## Implementation Notes

## Spec Change Log

- 2026-11-04, review round 1: the keychain pair was wrong. `macos-host.md:48` fixes the item as service
  `celestia.<repo>.app-env`, account `<key>`, so `LoadAppEnvironmentUseCase` reads that pair and TC-4.7-08
  adds the same item. D8 recorded the old pair; it now records the design's.
- 2026-11-04, review round 1: `agent.holdout.result` refuses a Story its caller's Lab does not hold in
  `validating`, a `staging` result that names a `story_id`, and a catalog miss (`CF102`); every refusal is
  `CF101` or `CF102`, both of which the contract declares. TC-4.7-01 and TC-4.7-07 seed the `validating` run.
- 2026-11-04, review round 1: the Validator skill starts `app_start_command` in the same `Bash` call that
  sources `secrets/app.env` and unsets it, and names `.runs/<sha12>` in both places. The Delivery Manager
  relays to the Lab that holds the Story's `lab_id` and adds that Validator to `contacts.json` first.
- 2026-11-04, review round 2: the Validator's `run set` `to: validating` names its `lab_id`, and
  `SetRunStateUseCase` keeps the Story's Lab on that record when the call names none, so the Delivery
  Manager's `records tail --n 1` finds it.
- 2026-11-04, review round 2: the Delivery Manager reads the inbox item's `ref` with `celestia records
  show` `--record run-state` `--id <ref>` for `head` and `status`; the summary carries neither.
- 2026-11-04, review round 2: every Role but the App Validator denies `Read` on `secrets/**`; the Validator
  alone sources `secrets/app.env`.
- 2026-11-04, review round 2: a repeated `request_id` answers the first `holdout.result` before the
  ownership check, and the `validating` state gate is dropped while ownership stays, so a re-run after
  `fail → claimed → building` records.
- 2026-11-04, review round 2: the start block is self-contained from the worktree root (`cd .app` …
  `cd ..`), and `secrets/app.env` is removed before the keys are read, so a missing key leaves no stale
  file for the Validator to source.

## Review Triage Log

Round 1, 2026-11-04. Every item is fixed; no item is deferred except where the `deferred:` entry says so.

1. Blocker — the keychain pair was swapped. `LoadAppEnvironmentUseCase` now reads service
   `celestia.<repo>.app-env`, account `<key>`, the unit test asserts the pair, and TC-4.7-08 adds the item
   under the same pair.
2. Major — the skill made `.runs/<sha12>` and removed `.runs/<sha>`; both are `<sha12>` now, and
   `test_should_name_one_run_folder_when_the_section_makes_and_removes_it` parses both paths and asserts one.
3. Major — `set -a; . app.env` exported every secret into the Validator's shell. The secrets now live in the
   start call only, the text forbids echoing the environment, and the skill test asserts both.
4. Major — sourcing and starting were separate `Bash` calls. One call now sources, starts and `unset`s.
5. Major — the Delivery Manager rang the newest Lab. It reads the Story's `run-state` `lab_id`, then the
   matching `lab.created` row, and TC-4.7-09 opens two Labs with the Story in `lab-2`.
6. Major — the Validator was never in `contacts.json`. The relay step adds it first, and the test asserts it.
7. Major — the use case depended on `FileAppEnvRepository`. `AppEnvRepository` joins
   `shared/domain/repositories/` and the use case is typed on it (D18).
8. Major — an `app_env_keys` entry could break or execute on `source`. `is_env_name` refuses anything outside
   `[A-Z_][A-Z0-9_]*` as `CF608`, with a rule test and a use-case test.
9. Major — `assert path is not None` vanished under `-O`. A catalog miss is `CF102`; a Story not in
   `validating`, a run held by another Lab, and `target: staging` with a `story_id` are `CF101`; each has a
   test.
10. Major — the keychain was built inline in `runner_app.py`. `OutsideCalls.keychain` carries it, and
    `test_should_write_the_app_env_mode_0600_when_control_start_passes_with_one_app_key` builds the runner.
11. Major — only a PO launch tested the env. A `lab-2-validator` launch test asserts the three Lab values.
12. Major — the skill named `app_start_command` without running it, and did not say a port outside the range
    survives. Both wordings are in the section and asserted.
13. Major — TC-4.7-02 expected `CF103` from a method that declares none. It now asserts `CF101` for a bad
    `scenario_id`, TC-2.1-03 keeps the `CF103` proof, and all 20 `**Given/When/Then/And**` lines carry their
    two trailing spaces.

Round 2, 2026-11-04. Every item is fixed; two items are deferred with a named blocker.

1. Blocker — the DM read `lab_id` off a `building → validating` record that held none. The Validator's
   `run set` now names `$FACTORY_LAB_PROJECT`, and `_fields` keeps the Story's Lab on that move; the skill,
   `test_set_run_state_usecase.py` and TC-4.7-03 assert it.
2. Blocker — the DM never read the item's `ref`, so the result's `head` was unreachable. The skill now reads
   `celestia records show` `--record run-state` `--id <ref>`, and
   `test_should_read_the_result_by_its_ref_before_the_lab_lookup_when_the_dm_reads_the_section` pins it.
3. Blocker — `secrets/app.env` was readable by every Role. Every template but the Validator's now denies
   `Read(//<home>/secrets/**)`, the render test asserts the three rules, and the `factory_home.py` docstring
   says who may read it.
4. Major — a retried `request_id` after the run left `validating` answered `CF101`. `execute` now resolves
   the first record by `request_id` before the ownership check, and `_answer_again` keeps `CF104`.
5. Major — the `validating` gate refused a legitimate re-run. The state gate is gone; ownership, the
   `staging`/`story_id` rule and the no-Lab refusal stay, with a re-run test.
6. Major — the start block started the app from the Validator's worktree. It now runs `cd .app`, sources,
   starts, `unset`s and returns with `cd ..`; the log and `.runs/` are at the worktree root, and the block
   tests pin `cd .app` before the start line and one `unset $(sed -n …)` line.
7. Major — a missing key left the previous `secrets/app.env` in place. `LoadAppEnvironmentUseCase` clears
   the file before it reads, and `test_should_remove_the_stale_file_before_a_missing_key_refuses_the_start`
   proves it.
8. Major — the section mixed paths from three directories. Every step now names its path from the worktree
   root, and `test_should_name_every_app_and_run_path_from_the_worktree_root_when_the_validator_reads_the_section`
   checks each `.app` and `.runs/` mention against the block.

Deferred, with named blockers: the app's environment is visible in `ps -E` for the life of the process, and
`app-start-<sha12>.log` is kept and never scrubbed. AD-22's MVP accepts the process-env exposure
(`ARCHITECTURE-SPINE.md:556`) and the design names the kept log (`app-under-test.md:15`); a scrub step needs
a design clause.

## Design Notes

- **D1 — the app lifecycle is skill text, and only the four facts a model cannot compute are code.** The
  design puts every app step in the Validator's `Bash` (`app-under-test.md:5`) and keeps the runner out of
  product code (AD-16 `:424`), so no RPC starts an app. What code must own: the `holdout.result` record
  (schema, path, idempotency), the three Lab env values (a model that computes `4000 + 100·n` will one day
  compute it wrong), the secret file (a model cannot read the keychain safely), and the `CF604` refusal.
- **D2 — the start command and the secrets come from the SHA's own tree and from `app.env`.** The tree's
  `.factory-runtime/config/factory.toml` is what that commit says, and `GradeReadinessUseCase:36-38` already
  reads the graded tree's own copy for the same reason. `secrets/app.env` is one file, one `source` line, so
  the skill needs no loop over `app_env_keys`.
- **D3 — the validated SHA is `run.build-result.head`, not the Story worktree's `HEAD`.** The result names
  the commit the PR carries (`build_result.py:51-71`), and the Dev Agent's tree may hold uncommitted work
  after that read. A second `git rev-parse` would name a commit nobody validated.
- **D4 — no role check inside `RecordHoldoutResultUseCase`.** `may_call` refuses a foreign Role with `CF201`
  before the handler lookup (`rpc_server.py:212-213`), and the catalog already holds `validator` alone
  (`agent_command_catalog.py:817-821`). A second copy of that rule in the use case would be Duplicated Code
  with no new answer; the `CF201` proof is a catalog and RPC test.
- **D5 — `CF604` at start, not a refusal at validation time.** The runner is the only reader of the keychain
  (AD-22 `:555`), and a missing item would fail every validation of every Story, so the start names it once
  instead of the Validator meeting it a hundred times. `app_start_command` empty is not a refusal: D28 makes
  a not-set stack setting a setup Story's job, and `GradeReadinessUseCase._app_start_set` already answers no.
- **D6 — the app env file is `secrets/app.env`, not `secrets/<key>`.** `secrets/app-token` already lives
  there (`factory_home.py:85-87`), so a key named `app-token` would collide; one file also keeps the skill to
  one line.
- **D7 — the clean checkout is a detached worktree at `.app` inside the Validator's worktree.** `git archive`
  was the other option: it needs no worktree registration, but it leaves no `.git`, and a build that stamps
  the commit fails. `git worktree remove --force` plus `git worktree prune` covers the registration.
- **D8 — an `app_env_keys` entry is the env name and the keychain item's account; the service is
  `celestia.<repo>.app-env`.** One list, one mapping: `DATABASE_URL` names both the variable and the account,
  so the config needs no second lookup table, and the service scopes every item to the repo, as
  `macos-host.md:48` fixes it (`security find-generic-password -s celestia.<repo>.app-env -a <key> -w`). The
  file is `secrets/app.env`, mode `0600`, because a value with a space or a quote still sources as one
  assignment (`shlex.quote`); a name outside `[A-Z_][A-Z0-9_]*` is refused, because a `source` of
  `DB URL=…` breaks and `$(…)` runs code.
- **Not changed on purpose — the `.runs/` and `.app` folders are untracked inside the Validator's worktree.**
  That worktree is never committed and never read by `worktrees.json` (AD-8 names `validator` as a kind, not
  its subfolders); the folders leave with the next cleanup.

## UAT cases

The verifier writes one case file per line.

- From a pane registered as `lab-1-validator`, with Story `4-7`'s run in `validating` in `lab-1`, `celestia holdout result` with `target: story` writes one `holdout.result` in `runs/<id>/holdouts.jsonl` with `{story_id, target, scenario_id, sha, result}` and prints a `record_id`; the same `request_id` again adds nothing.
- The same call with `target: staging` and no `story_id` writes to `grades/staging-holdouts.jsonl`; `target: story` without `story_id` is `CF101`; a `scenario_id` outside `[A-Za-z0-9][A-Za-z0-9._-]*` is `CF101` naming the field; the same call from a `lab-1-dev` pane is `CF201`. The holdout-path refusal is `CF103` on a `celestia` command, proved by TC-2.1-03: `agent.holdout.result` declares no `CF103`.
- `celestia run set` `to: validating` with a `sha` from a `lab-1-validator` pane writes one `run.state-changed` `building → validating` carrying that `sha`; the same move from the Dev pane is `CF303`.
- A scratch app starts from a clean checkout of the SHA: a file left uncommitted in the Validator's own worktree is absent from the app's tree, and the app's environment carries `FACTORY_LAB_PORT_BASE=4100`, `FACTORY_LAB_DB=lab-1`, `FACTORY_LAB_PROJECT=lab-1` and the value from `secrets/app.env`.
- A listener inside the Lab's range is killed by the skill's `lsof` line and the start succeeds on the retry; a listener on port 4300 (another Lab's range) survives.
- An `app_start_command` that exits 1 twice gives two start attempts, then one `help.request` at step `lab` whose `blocked` names `app-start-<sha12>.log`.
- After a run that recorded one `fail`, `.runs/<sha12>/` is gone, the app process is gone, `docker compose -p lab-1 ps` is empty, and the start log is still on disk.
- `celestia start` with an `app_env_keys` entry the keychain lacks refuses `CF604` naming it and writes no `secrets/app.env`; with the entry present as the item's service and the repo slug as its account, `secrets/app.env` is mode `0600` and holds `NAME=<value>`.
- With two Labs open and the Story held by `lab-2`, an `in-review` `build-result` item in the Delivery Manager's inbox makes it add `lab-2-validator` to its contacts and `SendMessage` that Validator by its display name with the Story and SHA; the `lab-1` Validator hears nothing, and a `blocked` result sends no message.

## Verification

**Commands:** run from the repo root.
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- no file would be reformatted: 902 files already formatted
- `uv run --no-project --with ruff==0.17.3 ruff check` -- no error: All checks passed
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- 3764 passed (baseline 3635 plus 129 new)
- `node --test "installer/**/test_*.mjs"` -- 36 pass, 0 fail

**Manual checks:**
- `agent.holdout.result` is served by the built runner for a Validator and refused `CF201` for a Dev Agent, and the
  served call appends one record to `runs/4-7/holdouts.jsonl` — proved by
  `test_runner_app.py::test_should_serve_agent_holdout_result_and_write_one_record_when_a_validator_records_it` and
  `::test_should_refuse_cf201_when_a_dev_session_records_a_holdout_result`
- A Story result is refused `CF101` when no Lab holds the Story or its run belongs to another Lab, a
  `staging` result that names a `story_id` is `CF101`, and a catalog miss is `CF102` — proved by
  `test_record_holdout_result_usecase.py::test_should_refuse_cf101_and_write_nothing_when_no_lab_holds_the_story`,
  `::test_should_refuse_cf101_and_write_nothing_when_another_lab_holds_the_story`,
  `::test_should_refuse_cf101_when_a_staging_result_names_a_story` and
  `::test_should_refuse_cf102_when_the_catalog_holds_no_holdouts_file`
- A re-run after `fail → claimed → building` records one result, and a repeated `request_id` after the run left
  `validating` answers the first record — proved by
  `test_record_holdout_result_usecase.py::test_should_record_a_rerun_when_the_story_came_back_to_building_after_a_failed_validation`
  and `::test_should_answer_the_first_record_when_the_request_id_repeats_after_the_run_left_validating`
- The record holds `{story_id, target, scenario_id, sha, result}` and a `staging` record holds no `story_id`; a repeated
  `request_id` answers the first record and a different one is `CF104` — proved by
  `test_record_holdout_result_usecase.py::test_should_write_one_story_result_when_the_validator_records_a_scenario`,
  `::test_should_write_to_the_grades_file_without_a_story_when_the_target_is_staging`,
  `::test_should_answer_the_first_record_and_write_nothing_when_the_request_id_repeats` and
  `::test_should_refuse_cf104_when_the_request_id_repeats_with_another_result`
- A `building → validating` move by a Validator records the SHA and the Lab, the same move with no `lab_id` keeps the
  Story's Lab, and the Dev Agent's move of the same state is `CF303` — proved by
  `test_set_run_state_usecase.py::test_should_write_one_validating_move_with_the_sha_and_lab_when_the_validator_takes_the_story`,
  `::test_should_keep_the_storys_lab_when_the_validating_move_names_none` and the existing
  `::test_should_refuse_cf303_when_a_dev_agent_claims`
- A Validator session of `lab-2` gets `FACTORY_LAB_PORT_BASE=4200`, `FACTORY_LAB_DB=lab-2` and
  `FACTORY_LAB_PROJECT=lab-2`; a Dev, a shared Agent and a Validator id with no Lab get none — proved by
  `test_session_environment.py::test_should_add_the_lab_values_when_the_session_is_an_app_validator` and its three
  sibling tests, and by
  `test_launch_session_handler.py::test_should_add_the_lab_values_when_a_lab_two_validator_session_launches`
- Each item is read as service `celestia.<repo>.app-env`, account `<key>`; a missing item refuses `CF604` naming the key
  and leaves no `app.env`; a key that is not `[A-Z_][A-Z0-9_]*` refuses `CF608` naming it; an empty list clears a stale
  file; the file is mode `0600` and holds one quoted line per key — proved by
  `test_load_app_environment_usecase.py::test_should_read_each_item_with_the_key_as_its_account_when_the_keys_are_loaded`,
  `::test_should_refuse_cf604_naming_the_key_and_write_nothing_when_an_item_is_missing`,
  `::test_should_remove_the_stale_file_before_a_missing_key_refuses_the_start`,
  `::test_should_refuse_cf608_naming_the_entry_and_read_nothing_when_a_key_is_not_a_name`,
  `::test_should_remove_a_stale_file_when_the_key_list_is_empty` and
  `test_file_app_env_repository.py::test_should_write_the_values_mode_0600_when_the_app_env_is_written`
- Every Role but the App Validator denies `Read` on `secrets/**`, with the double slash the holdout rules use; the
  Validator's template carries no deny rule — proved by
  `test_render_settings.py::test_should_carry_the_holdout_and_secrets_deny_rules_when_a_non_validator_template_is_rendered`,
  `::test_should_carry_no_holdout_or_secrets_deny_rule_when_the_validator_template_is_rendered` and
  `test_launch_session_handler.py::test_should_render_the_holdout_and_secrets_deny_rules_when_a_non_validator_session_launches`
- The built runner loads the secrets through `OutsideCalls.keychain`, so `celestia start` writes `secrets/app.env` mode
  `0600` with one quoted line — proved by
  `test_runner_app.py::test_should_write_the_app_env_mode_0600_when_control_start_passes_with_one_app_key`
- `celestia start` refuses before any session when the secrets cannot be loaded — proved by
  `test_start_factory_usecase.py::test_should_load_the_app_environment_before_the_shared_agents_when_every_check_passes`
  and `::test_should_refuse_cf604_and_launch_nothing_when_the_app_secrets_cannot_be_loaded`
- The Validator skill states every app step from the worktree root, starts the app in the call that sources `app.env`
  and unsets it, returns with `cd ..`, never kills a port outside its range, and names `.runs/<sha12>` in both places;
  the Delivery Manager skill reads the item's `ref` with `celestia records show`, relays to the Lab that holds the
  Story's `lab_id`, and adds that Validator to `contacts.json` first — proved by
  `test_validator_skill_validation.py::test_should_name_one_run_folder_when_the_section_makes_and_removes_it`,
  `::test_should_start_inside_the_app_and_return_to_the_root_when_the_validator_reads_the_block`,
  `::test_should_name_every_app_and_run_path_from_the_worktree_root_when_the_validator_reads_the_section`,
  `::test_should_keep_the_secrets_in_the_start_call_when_the_validator_reads_the_section` and
  `test_delivery_manager_skill_validation.py::test_should_read_the_result_by_its_ref_before_the_lab_lookup_when_the_dm_reads_the_section`,
  `::test_should_relay_to_the_lab_that_holds_the_story_when_two_labs_are_open`,
  `::test_should_add_the_validator_to_the_contacts_before_the_relay_when_the_dm_reads_the_section`

### UAT

Runs `tests/uat/run/2026-11-04-07/` and `tests/uat/run/2026-11-04-08/` on the VM `factory-lab`, headless: 8 PASS
(one with a BLOCKED compose check), 0 FAIL, 1 BLOCKED; 63 checks ran in the first run (61 PASS, 1 FAIL, 1 BLOCKED)
and the corrected case ran 7/7 in the second. No product defect. No real Claude Code turn ran and no real GitHub,
product repo or User keychain was touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.7-01 | PASS | `tests/uat/run/2026-11-04-07/` | Two calls with one `request_id` answered `ok ok True` with the same `record_id` at exit 0 twice, and `holdouts.jsonl` holds one `holdout.result` from `lab-1-validator` with exactly `result, scenario_id, sha, story_id, target` and no Scenario text (8/8) |
| TC-4.7-02 | PASS | `tests/uat/run/2026-11-04-07/` | The `staging` record has no `story_id`, both bad shapes are `CF101` (the second names `scenario_id`), the Dev Agent's call is `CF201` at exit 3, and the refused calls wrote nothing (9/9) |
| TC-4.7-03 | PASS | `tests/uat/run/2026-11-04-08/` | With the Dev Agent's call first from `building`, it exits 3 with `CF303` and leaves the log at two rows; the Validator's move answers `ok` and appends one `run.state-changed` reading `3 lab-1-validator building validating lab-1 3f9a1c2b7d4e…` (7/7) |
| TC-4.7-04 | PASS | `tests/uat/run/2026-11-04-07/` | The app's `HEAD` equals the pushed SHA, `dirty_in_app=1`, and it saw `PORT_BASE=4100`, `DB=lab-1`, `PROJECT=lab-1`, `SECRET=s3cr3t value`; the start command comes from the SHA's own tree (6/6) |
| TC-4.7-05 | PASS | `tests/uat/run/2026-11-04-07/` | The 4105 listener is gone, the 4300 listener still holds its port (`17900` twice), and the app started on 4100 (5/5) |
| TC-4.7-06 | PASS | `tests/uat/run/2026-11-04-07/` | Both attempts exit 1 and the kept log holds `start attempt failed` twice; one Help Request is open at `lab 4-7` and its `blocked` names `app-start-<sha12>.log` (6/6) |
| TC-4.7-07 | PASS (1 BLOCKED) | `tests/uat/run/2026-11-04-07/` | The Scenario recorded `ok`/`fail_exit=0`; `runs_left=1`, `app_alive=1`, `log_kept=0`, no `.app` worktree row. The compose assertion is BLOCKED: `docker_present=0` in `evidence/tc-4707-docker.txt` (10/11) |
| TC-4.7-08 | PASS | `tests/uat/run/2026-11-04-07/` | The loader refused `CF604` naming `UAT_APP_SECRET` and wrote no `app.env`; with the item present it answered `ok`, wrote mode `600`, one line `UAT_APP_SECRET='a value with a space'`, and sourcing exports the value whole (9/9) |
| TC-4.7-09 | BLOCKED | `tests/uat/run/2026-11-04-07/` | Not run: the relay is one `SendMessage` from a live Delivery Manager turn, at the User's provider cost |

Run `tests/uat/run/2026-11-04-06/` found case-material defects only, no product defect: 1 PASS, 6 FAIL,
2 BLOCKED. TC-4.7-02 expected `dev_exit=0` for a `CF201` refusal where the CLI exits 3; TC-4.7-03 seeded no plan
holding Story `4-7` (`CF411` for both callers) and copied `$STATE` from a shell that never set it; TC-4.7-04 to -07
never fetched the branch they had just pushed, so `git worktree add` failed `fatal: invalid reference`; TC-4.7-06
grepped the wrong log for `start attempt failed`; TC-4.7-08 was BLOCKED because the guest's deployed runtime had no
app-env step. A diagnostic run of each failing case with the defect bypassed showed the product doing what the Story
asks. All but TC-4.7-03 were corrected and re-run in `2026-11-04-07/`; TC-4.7-03 needed the call order changed and
passed in `2026-11-04-08/`.

To close the two open results, the User runs TC-4.7-09 on the VM with a live Delivery Manager turn and two Labs open,
spending one real Claude Code turn, and runs TC-4.7-07's `docker compose -p lab-1 ps` assertion in a guest with
Docker; the relay text stays unit-proved by `test_delivery_manager_skill_validation.py`, and TC-4.7-07's other ten
checks stand, until then.

