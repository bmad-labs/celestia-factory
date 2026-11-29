# Build report — Story 8.1: Every Agent has its contacts from the first minute

Branch: `feat/8-1-contacts-seed`, from `06d22e1`.

Status: implementation and the four gates are done. The UAT run is a later phase and did not run.

## What changed, per file

### New: the pure rule

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/shared/domain/rules/contacts_seed.py` | 1-12 | `seed_lists(term_set, started)`: one list per started `SHARED_ROLES` id that the Term Set names, holding every other such id. Standard library plus the domain's own `TermSet` and `Role` only. |
| `runtime/celestia/shared/domain/rules/test_contacts_seed.py` | 1-55 | Three cases: every other started Role; fixed ids under a Term Set with other names; only the two Roles that started. |

### New: the use case, and the fake it needs

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py` | 1-53 | `SeedContactsUseCase(snapshots, config, now)`: reads the snapshot, treats a body with no `may_message` map as absent, adds only the missing lists, replaces the whole document through `SnapshotRepository.replace`, returns `ContactsPresenter \| None`. `_document` matches the DM writer's timestamp and sorted map shape. |
| `runtime/celestia/modules/talk/usecases/fakes.py` | 55-63 | `FakeConfig`: `load()` answers the `Config` the test built. |
| `runtime/celestia/modules/talk/usecases/test_seed_contacts_usecase.py` | 1-123 | Five cases: absent file; an Agent's own entry and contacts; the DM list and a Lab list survive while four Roles are added; no write when every list exists; real `JsonSnapshotRepository` + `FileWriteJournal` make `runner_wrote` true. |

### New: the command, the handler, the handler case

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/modules/talk/commands/seed_contacts_command.py` | 1-8 | Empty frozen `SeedContactsCommand(Command)`. |
| `runtime/celestia/modules/talk/commands/handlers/seed_contacts_handler.py` | 1-16 | `command_type`, one dependency, `execute` delegates and returns `None`. |
| `runtime/celestia/modules/talk/commands/handlers/test_seed_contacts_handler.py` | 1-21 | The handler runs the real use case, and the fake store holds the document. |

### Registrations

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/modules/talk/commands/__init__.py` | 10, 16 | Import `SeedContactsHandler`, append it to `COMMAND_HANDLERS`. |
| `runtime/celestia/modules/talk/usecases/__init__.py` | 10, 21 | Import `SeedContactsUseCase`, append it to `USE_CASES`. |

### `control.start` and the runner composition

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/modules/control/usecases/start_factory_usecase.py` | 25, 149-150 | Send `SeedContactsCommand()` after `EnsureInterviewsChannelCommand()` and before `_create_labels()` and every launch. |
| `runtime/celestia/apps/runner_app.py` | 180, 191, 869, 951 | Import the handler and the use case, add `SeedContactsHandler` to the union, and build it as `SeedContactsHandler(SeedContactsUseCase(snapshots, config))`. |

The order list at `runner_app.py:976-985` needed no edit: it expands `*TALK_COMMAND_HANDLERS`, so the new
handler takes its place in the module's own order.

### Tests of the start order

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` | 41-43, 185, 197-209, 452-462, 483-485, 640, 672, 690-691, 710, 720 | New imports; `SeedContactsCommand()` in the four exact command lists; one more `None` in the two `failures` lists; the seed registered in `_real_target`; `test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts`. |

### End-to-end

| File | Lines | Change |
| --- | --- | --- |
| `tests/e2e/test_factory_lifecycle.py` | 66-72 | The start test reads `contacts.json` through `target.snapshot` (the state worktree) and checks `updated_by`, the five ids, four contacts each, no self id. |

### UAT (written, not run)

| File | Change |
| --- | --- |
| `tests/uat/testcases/TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md` | AC 1 and 2: file present before the first `session.started`, five lists, no missing report in the panes. |
| `tests/uat/testcases/TC-8.1-02-the-delivery-manager-list-survives-a-restart.md` | AC 3: the DM's list survives `stop` and `start`, four lists added once, stop writes nothing. |
| `tests/uat/testcases/TC-8.1-03-the-seeded-contacts-are-committed-on-factory-state.md` | AC 4: one `state: ` commit names the file, committed copy equals the working copy. |
| `tests/uat/test-plan.md` | Three index rows under the Story 8.4 rows. |

The cases use `$PROJECT_ROOT` and `$RUN_DIR`, plus `$PRODUCT_ROOT` and `$FACTORY_HOME` as precondition
variables, as TC-E2E-01 does. No machine path is written. Each line of Given/When/Then ends with two spaces.

## Test counts

| Run | Result |
| --- | --- |
| `pytest` at `06d22e1` (reported baseline) | 5,859 passed |
| `pytest` with this branch | 5,869 passed |
| Difference | +10: 3 rule cases, 5 use-case cases, 1 handler case, 1 order case |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail (same as baseline) |

## Gates

Run from the repo root, in order:

```text
uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5869 passed in 356.94s

node --test "installer/**/test_*.mjs"
tests 36 / pass 36 / fail 0
```

## Do the tests fail for the right reason

Three mutations were applied and reverted:

| Mutation | Test that failed |
| --- | --- |
| Remove `if not missing: return None` | `test_should_write_no_change_when_every_started_role_has_a_list`: the use case returned a presenter and wrote. |
| Replace `existing \| missing` with `missing` | `test_should_keep_a_delivery_manager_list_when_a_role_already_has_one`: `KeyError: 'delivery-manager'`. |
| Remove the `SeedContactsCommand()` send from `control.start` | The extended e2e start test: `FileNotFoundError` reading `contacts.json` in the state worktree. |

## Deviations and notes

- The runner composition's order list is not edited by hand. It expands `TALK_COMMAND_HANDLERS`, so the
  module registration is the one place that sets the order. `test_runner_app.py` passes with it.
- The UAT cases name `$PRODUCT_ROOT` and `$FACTORY_HOME` as precondition variables, because the guest court is
  the installed Factory home and the scratch product repo, as in TC-E2E-01. Only `$PROJECT_ROOT` and `$RUN_DIR`
  are required to be set by the runner of the cases.
- The UAT run is not part of this phase. The three rows say `NOT RUN`.
- `set_contacts_usecase.py`, `talk_controller.py`, `talk_module.py`, `contacts.schema.json`, the design
  package, `epics.md`, `skills/`, the CLI and `ExecuteRequestUseCase` are unchanged.
- No new `CF` code.
- The spec and this report are left untracked for the leader's own artifact commit; the branch commit holds
  the product code, tests and UAT documents.
- No pre-existing smell was fixed. The `_document` five lines are duplicated from the DM path on purpose, as
  the plan says: that function takes `SetContactsRequest`, and this Story does not change the DM path.

## Commit

`6efd811 feat(talk): seed the contacts file before the first Agent turn` (one commit on
`feat/8-1-contacts-seed`).
