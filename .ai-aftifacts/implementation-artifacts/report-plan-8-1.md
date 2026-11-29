# Plan report — Story 8.1 (contacts seed)

**Phase:** plan only. No source file, test or design document was changed. Working tree at baseline
`06d22e1`, branch `main`.

**Spec:** `.ai-aftifacts/implementation-artifacts/spec-8-1-contacts-seed.md`

## 1. What the Story has to fix

Defect D4 (`tests/uat/run/2026-11-10-04/summary.md:35`): a fresh court has no `.factory/contacts.json`,
so no Agent can message another. The only writer today is the Delivery Manager path
(`set_contacts_usecase.py:34-46`), and nothing calls it at `start`. FR-41 (`epics.md:101`), four
acceptance criteria at `epics.md:2048-2063`.

## 2. Contract state — verified, no contradiction found

| Clause | Read at | Holds |
| --- | --- | --- |
| AD-3 | `ARCHITECTURE-SPINE.md:158` | Runner writes at `start`, before the first turn, when the file is absent or a started Role has no list; one list per started Role from the Term Set and the Role map; adds only missing Roles; no existing list rewritten; DM only after |
| AD-11 | `ARCHITECTURE-SPINE.md:344` | `contacts.json (the runner seeds it at start), Lab names` → Delivery Manager |
| AD-5 | `ARCHITECTURE-SPINE.md:202-203` | Snapshot replaced whole by its owner, old version archived; runner is the only `factory/state` committer |
| Schema | `contacts.schema.json:16-21` | `updated_by` `enum: ["runner", "delivery-manager"]` — a seeded file validates |
| Module map | `modules.md:54`, `:277`, `:287` | `SeedContactsCommand` from `talk` at start, before `LaunchSessionCommand`; `SeedContactsUseCase` row exists |

One mismatch, not a blocker: `modules.md:286-287` names the answer `RecordWrittenResponse` for both
`SetContactsUseCase` and `SeedContactsUseCase`, while the code returns `ContactsPresenter`
(`set_contacts_usecase.py:46`). The existing row already disagrees with the code, so the seed follows the
code. Recorded as an open question in the spec; no schema field is missing and no design edit is needed.

## 3. The plan

**One pure rule** at `shared/domain/rules/contacts_seed.py`, standard library plus the domain's own
`TermSet`/`Role` (the `test_domain_imports.py` guard covers it):

```python
def seed_lists(term_set: TermSet, started: tuple[Role, ...]) -> dict[str, list[str]]:
    roles = [role.value for role in SHARED_ROLES if role in started and role.value in term_set.names]
    return {role: [other for other in roles if other != role] for role in roles}
```

The Term Set is a real input, not decoration: a fixed id it does not name cannot be addressed by
`SendMessage`, which takes display names. The file stores ids only (AD-3, `contacts.jsonc:10`).

**One use case** `SeedContactsUseCase(snapshots, config, now)`: read the snapshot, keep every existing
list, add only the missing ids, return before the write when nothing is missing. It writes through
`JsonSnapshotRepository.replace`, so AD-5's archive (`archive/contacts/`), atomic rename and write-journal
line all come from the existing store — no new write path (constraint met).

**One command and handler**: `SeedContactsCommand` (empty) and `SeedContactsHandler` (delegates), added to
`talk/commands/__init__.py` and `talk/usecases/__init__.py`, built in `apps/runner_app.py`.

**One line in `control.start`**, at `start_factory_usecase.py:148` — after
`EnsureInterviewsChannelCommand()` and before `_create_labels()`/`_launch_shared_agents`. The bus is
synchronous (`command_bus.py:18-23`), so the file is on disk before the first `claude` process starts.

**Files to change (16):** 7 new source/test files, 5 changed source files, 1 changed e2e test, 2 changed
UAT documents, 1 new spec. The full table is in the spec, `### Files to change`.

**Edit surface that is easy to miss:** `test_start_factory_usecase.py` holds four exact
`mock_bus.commands` lists (`:176-191`, `:615-620`, `:646-651`, `:682-690`) and two positional
`mock_bus.failures` lists (`:661-668`, `:695`) that shift by one when the seed joins the sequence. Its
`_real_target` (`:430-480`) registers the real handlers on a real `CommandBus` and must register the seed
too, or those tests raise `LookupError` (`command_bus.py:20-22`).

## 4. Tests, one per acceptance criterion

| AC | File | Test |
| --- | --- | --- |
| 1 | `modules/talk/usecases/test_seed_contacts_usecase.py` | `test_should_write_one_may_message_list_per_started_role_when_the_file_is_absent` |
| 1 | `modules/control/usecases/test_start_factory_usecase.py` | `test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts` |
| 1 | `shared/domain/rules/test_contacts_seed.py` | `test_should_list_every_other_started_role_when_the_seed_reads_the_role_map`; `test_should_store_fixed_ids_when_the_active_term_set_names_differ`; `test_should_list_only_the_roles_that_started_when_the_court_names_two` |
| 2 | `modules/talk/usecases/test_seed_contacts_usecase.py` | `test_should_hold_its_own_entry_and_its_contacts_when_a_started_agent_reads_the_seeded_file` |
| 2 | `tests/e2e/test_factory_lifecycle.py` | `test_should_start_and_report_the_shared_agents_when_the_cli_starts_the_factory` (extended) |
| 3 | `modules/talk/usecases/test_seed_contacts_usecase.py` | `test_should_keep_a_delivery_manager_list_when_a_role_already_has_one` |
| 3 | same | `test_should_write_no_change_when_every_started_role_has_a_list` |
| 4 | same | `test_should_journal_the_contacts_file_when_the_seed_writes_it` (real store + journal, `runner_wrote`) |
| 4 | `tests/e2e/test_factory_lifecycle.py` | the same start test reads `target.snapshot("contacts.json")` from the state worktree |
| — | `modules/talk/commands/handlers/test_seed_contacts_handler.py` | `test_should_seed_the_contacts_when_control_sends_the_command` |

Every test body uses `# Arrange` / `# Act` / `# Assert`, `target` for the subject and `mock_<name>` for
stubs.

## 5. Gates

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

No design file changes, so no `designs/tools/` run.

## 6. UAT on the VM

Runnable; no case is BLOCKED.

| Case | Proves | Key evidence |
| --- | --- | --- |
| `TC-8.1-01` fresh court | AC 1, AC 2 | `contacts.json` mtime before the five `session.started` stamps; five pane captures with no "missing file" |
| `TC-8.1-02` DM list survives a restart | AC 3 | three copies of the file around `contacts set`, `stop`, `start` |
| `TC-8.1-03` committed on `factory/state` | AC 4 | `git log factory/state -- .factory/contacts.json` and `git show factory/state:.factory/contacts.json` |

Two `start`s on `factory-lab` (headless); the VM is stopped before the run summary.

## 7. Open questions

| Question | Answer |
| --- | --- |
| New `CF` code? | No. The only failure path is `config.load()`, already reached before the seed by `RequireLoginCommand` (`login_coordinator.py:59`) |
| Is the Term Set an input if the file stores ids? | Yes, as a filter: an id the Term Set does not name has no display name for `SendMessage` |
| `modules.md:287` says `RecordWrittenResponse` | Pre-existing: `:286` says the same of `SetContactsUseCase`, whose code returns `ContactsPresenter`. The seed follows the code, returns `ContactsPresenter \| None` |
| Seed in `control.start` or in the launch? | `control.start`, per `modules.md:54`; one write for the court, not five racing launch handlers |
| Non-object body in the file? | `JsonSnapshotRepository.read` raises `ValueError` (`:43-47`) and the start refuses — the store's answer for every snapshot, unchanged here. An object with no `may_message` map is seeded as if absent |
| Does a seeded file break `celestia contacts set`? | No. The DM path replaces whole and ignores `updated_by`; the schema accepts both values |

**Contract problem: none.** C1 is applied and consistent with the code; no schema field is missing.

## 8. Deferred

None. Every criterion has a unit or e2e test, and all three UAT cases can run on `factory-lab`.

## 9. Notes for the leader

- The `ExecuteRequestUseCase` split (`sprint-status.yaml` RETRO-7-05) is **not** in this Story; the spec
  names it out of scope.
- The seed's document builder duplicates the five lines of `set_contacts_usecase._document`. Accepted:
  sharing it would change the DM path, which this Story must not touch.
- Files written: this report and the spec only.
