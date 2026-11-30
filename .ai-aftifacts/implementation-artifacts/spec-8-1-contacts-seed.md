---
title: '8.1 Every Agent has its contacts from the first minute'
type: 'feature'
created: '2026-11-11'
status: 'planned'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '06d22e1'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/contacts.schema.json'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/contacts.jsonc'
---

# 8.1 Every Agent has its contacts from the first minute

**Source:** `epics.md:2042-2063` (Story 8.1), FR-41 (`epics.md:101`), Epic 8 context
`.ai-aftifacts/implementation-artifacts/epic-8-context.md:18-66`. Defect D4
(`tests/uat/run/2026-11-10-04/summary.md:35`).

As the User,
I want `.factory/contacts.json` to exist before any Agent's first turn,
So that the Agents can message each other instead of reporting a missing file (FR-41).

## Acceptance Criteria

Copied from `epics.md:2048-2063`:

| Line | Text |
| --- | --- |
| 2050 | **Given** a court with no `.factory/contacts.json` |
| 2051 | **When** `start` brings the session up |
| 2052 | **Then** the runner writes the file before the first Agent's first turn, with one `may_message` list per started Role taken from the Term Set and the Role map |
| 2054 | **Given** that file |
| 2055 | **When** an Agent reads it in its first turn |
| 2056 | **Then** it finds its own entry and its contacts, and no Agent reports the file missing |
| 2058 | **Given** `.factory/contacts.json` already holds lists the Delivery Manager wrote with `celestia contacts set` |
| 2059 | **When** the Factory starts again |
| 2060 | **Then** the runner keeps the DM's lists, seeds only the Roles that are missing, and writes no change when nothing is missing |
| 2062 | **Given** the file changed in a run |
| 2063 | **Then** it is committed on `factory/state` like every other `.factory/` record |

`epics.md:2048`, `:2053`, `:2057`, `:2061` carry the heading and the blank lines between the blocks.

## Implementation Notes

### What the defect is

`tests/uat/run/2026-11-10-04/summary.md:35`: "`.factory/contacts.json` is missing on a fresh court, so no
Agent can message another. Four of the five Agents reported it independently". No code writes the file
except the Delivery Manager path, which refuses any other Role with `CF201`
(`set_contacts_usecase.py:34-35`), and nothing calls it at `start`. `control.start`
(`start_factory_usecase.py:143-149`) writes the two Channels, the labels and then launches; the snapshot
store holds no contacts document.

### Contract state — verified, not reopened

C1 was approved and applied 2026-11-10. Read at this baseline:

- AD-3 (`ARCHITECTURE-SPINE.md:158`): "The runner writes it at `start`, before the first Agent's first
  turn, when the file is absent or a started Role has no list … It adds only the Roles that are missing and
  rewrites no list that exists. After that seed, only the Delivery Manager changes it, with
  `celestia contacts set`."
- AD-11 (`ARCHITECTURE-SPINE.md:344`): `| contacts.json (the runner seeds it at start), Lab names | Delivery Manager |`.
- AD-5 (`ARCHITECTURE-SPINE.md:202`): a snapshot is "replaced whole by their single owner. The runner keeps
  the old version in `archive/`"; `:203` keeps the runner the only committer on `factory/state`.
- `designs/06-data-modeling/contacts.schema.json:16-21`: `updated_by` `enum: ["runner", "delivery-manager"]`.
  The earlier blocker (a `const: "delivery-manager"` that a seeded file would break) is gone.
- `designs/01-project-structure/modules.md:54` sends `SeedContactsCommand` "start, before
  `LaunchSessionCommand`"; `:277` gives `talk` the writes "`contacts.json` (seed at `start`; DM)"; `:287`
  gives `SeedContactsUseCase` its row.

No contradiction between the applied text and the code was found, except the answer type named in
`modules.md:286-287` (`RecordWrittenResponse`) against the code's `ContactsPresenter`; see Open questions
row 3.

### The seed, and why each part

The file is written through `JsonSnapshotRepository.replace`, never by hand. That single call gives AD-5
everything it asks: the old version to `archive/contacts/`, a temp file with `fsync` and `rename`
(`json_snapshot_repository.py:50-64`), and one line in the write journal (`:56`), which is what makes the
runner's `loop` commit it (`commit_state_usecase.py:44-56`, `runner_wrote` accepts a journaled
`.factory/` path).

Order: the command goes between `EnsureInterviewsChannelCommand()` (`start_factory_usecase.py:147`) and
`self._create_labels()` (`:149`), and every `LaunchSessionCommand` comes later from
`_launch_shared_agents` (`:150`, `:283-310`). The bus is synchronous (`command_bus.py:18-23`), so the file
exists on disk when the first `claude` process starts.

The map: the started Roles are `SHARED_ROLES` (`role.py:15`, five fixed ids); each list holds every other
started Role by fixed id. That reproduces the DM row of the design's own example
(`contacts.jsonc:9`: `"delivery-manager": ["review-lead", "po", "architect", "operations-director", …]`)
and it is what lets a seeded court work with no DM turn. The Term Set is read because AD-3 says the list
comes "from the Term Set and the Role map": a fixed id the Term Set does not name cannot be addressed by
`SendMessage`, so it is not seeded. The file stores ids only; the display names stay derived (AD-3,
`contacts.jsonc:10`). The rule walks `SHARED_ROLES`, so the order is stable and only the Roles a `start`
brings up appear: a Lab Role starts inside a Story, not at `start` (`role.py:16`).

The existing lists are kept: `missing` is the seeded map minus the ids `may_message` already holds. A DM
list, and a Lab list a DM added for `lab-1-dev`, is never touched and never reordered. When `missing` is
empty the use case returns before the write, so no archive entry and no journal line appear either.

`updated_by` is `runner` on a seeded or topped-up file: it names the writer of the version on disk, which
is the runner until the next `celestia contacts set`. The schema accepts both values.

### Files to change

| File | Where | Change |
| --- | --- | --- |
| `runtime/celestia/shared/domain/rules/contacts_seed.py` | new | Pure `seed_lists(term_set, started) -> dict[str, list[str]]`: one list per started Role the Term Set names, holding every other such Role. Standard library only plus the domain's own `TermSet`/`Role` |
| `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py` | new | `SeedContactsUseCase(snapshots, config, now)`: read the snapshot, add only the missing lists, replace whole, return `ContactsPresenter \| None` |
| `runtime/celestia/modules/talk/commands/seed_contacts_command.py` | new | `SeedContactsCommand(Command)`, empty |
| `runtime/celestia/modules/talk/commands/handlers/seed_contacts_handler.py` | new | `SeedContactsHandler.execute` delegates to the use case, returns `None` like its three siblings |
| `runtime/celestia/modules/talk/commands/__init__.py` | `COMMAND_HANDLERS` (`:1-12`) | Append `SeedContactsHandler` |
| `runtime/celestia/modules/talk/usecases/__init__.py` | `USE_CASES` (`:12-21`) | Append `SeedContactsUseCase` |
| `runtime/celestia/modules/talk/usecases/fakes.py` | after `FakeSnapshots` (`:41-52`) | `FakeConfig`: `load()` answers a `Config` the test built |
| `runtime/celestia/modules/control/usecases/start_factory_usecase.py` | imports (`:23`), `execute` after `:147` | `self._bus.execute(SeedContactsCommand())` with its one-line comment |
| `runtime/celestia/apps/runner_app.py` | talk handler import (`:175`), talk use case import (`:190`), union (`:865-872`), `built` (`:944-947`), order list (`:969-976`) | `SeedContactsHandler(SeedContactsUseCase(snapshots, config))` |
| `runtime/celestia/shared/domain/rules/test_contacts_seed.py` | new | Three rule cases |
| `runtime/celestia/modules/talk/usecases/test_seed_contacts_usecase.py` | new | The four use-case cases plus the journal case |
| `runtime/celestia/modules/talk/commands/handlers/test_seed_contacts_handler.py` | new | One handler case |
| `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` | `:176-191`, `:615-620`, `:646-651`, `:682-690`, `:661-668`, `:695`, `_real_target` (`:430-480`) | Add `SeedContactsCommand()` to four exact lists; one more `None` in two `failures` lists; register the real seed handler in `_real_target`; one order test |
| `tests/e2e/test_factory_lifecycle.py` | start test (`:40-76`) | Read `contacts.json` from the scratch state worktree: `updated_by`, the five ids, four contacts each, and the file's mtime not later than the first `session.started` |
| `tests/uat/testcases/TC-8.1-01-*.md`, `-02-`, `-03-` | new | The three cases |
| `tests/uat/test-plan.md` | `## 5. Test Case Index` (`:192`) | Three rows |

No change to `set_contacts_usecase.py`, `talk_controller.py`, `talk_module.py`, `contacts.schema.json`, any
other design file, `epics.md`, `skills/`, the CLI or `ExecuteRequestUseCase`.

### The code

`shared/domain/rules/contacts_seed.py`:

```python
from celestia.shared.domain.entities.config import TermSet
from celestia.shared.domain.enums.role import SHARED_ROLES, Role


def seed_lists(term_set: TermSet, started: tuple[Role, ...]) -> dict[str, list[str]]:
    """The lists a first `start` writes: every started Role, and every other started Role as its contact.

    The Term Set names each fixed id, so an Agent can address a contact by the display name `SendMessage`
    takes; the file keeps the ids alone, because a name is derived and never stored (AD-3, FR-37).
    """
    roles = [role.value for role in SHARED_ROLES if role in started and role.value in term_set.names]
    return {role: [other for other in roles if other != role] for role in roles}
```

`modules/talk/usecases/seed_contacts_usecase.py`:

```python
CONTACTS = "contacts.json"
RUNNER = "runner"


class SeedContactsUseCase:
    """`control.start`: `contacts.json` holds a list for every started Role before the first Agent turn.

    AD-3 gives the runner one write, at `start`, and only for a Role that has no list: a Delivery Manager
    list is the DM's and is never replaced. The whole document goes through the snapshot store, so AD-5's
    archive and the `factory/state` commit hold. None answers a start that found nothing missing.
    """

    def __init__(
        self,
        snapshots: SnapshotRepository,
        config: ConfigRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._snapshots = snapshots
        self._config = config
        self._now = now

    def execute(self) -> ContactsPresenter | None:
        current = self._snapshots.read(CONTACTS) or {}
        existing = current.get("may_message")
        if not isinstance(existing, dict):
            # A hand-edited file must not block a start: a body that is no map is no list at all.
            existing = {}
        seeded = seed_lists(self._config.load().term_set, SHARED_ROLES)
        missing = {role: members for role, members in seeded.items() if role not in existing}
        if not missing:
            return None
        self._snapshots.replace(CONTACTS, _document(existing | missing, self._now()))
        return ContactsPresenter(CONTACTS)


def _document(may_message: Mapping[str, Sequence[str]], now: datetime) -> dict[str, Any]:
    """`contacts.schema.json`: when, by whom, and the whole `may_message` map."""
    return {
        "updated_at": now.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "updated_by": RUNNER,
        "may_message": {agent: list(members) for agent, members in sorted(may_message.items())},
    }
```

The timestamp expression and the sorted document match the DM writer
(`set_contacts_usecase.py:50-55`) character for character, so one file has one shape whoever writes it.
The five lines are duplicated rather than shared: `_document` there takes a `SetContactsRequest`, and this
Story does not change the DM path.

`start_factory_usecase.py`, after `:147`:

```python
        # Every started Agent has its contacts before the first session starts (Story 8.1, FR-41).
        self._bus.execute(SeedContactsCommand())
```

`command_bus.py:18-23` runs the handler in the caller's thread, so the write has landed when
`_launch_shared_agents` (`:150`) sends its first `LaunchSessionCommand`.

### Tasks, in order

1. Add `contacts_seed.py` and its three cases. *Verify:* `pytest runtime/celestia/shared/domain/rules/test_contacts_seed.py` and `pytest runtime/celestia/shared/domain/test_domain_imports.py`.
2. Add `SeedContactsUseCase`, `FakeConfig`, and the use-case cases. *Verify:* `pytest runtime/celestia/modules/talk/usecases/test_seed_contacts_usecase.py`.
3. Add the command, the handler, its case, and both `__init__.py` entries. *Verify:* `pytest runtime/celestia/modules/talk`.
4. Wire the handler in `runner_app.py` and send the command in `start_factory_usecase.py`; update the four exact lists, the two `failures` lists and `_real_target`; add the order test. *Verify:* `pytest runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` and `pytest runtime/celestia/apps/test_runner_app.py`.
5. Extend the e2e start test. *Verify:* `pytest tests/e2e/test_factory_lifecycle.py -k start`.
6. Run the four gates in order (below) over the whole tree. *Verify:* the exit status of each.
7. Write the three UAT cases and the three index rows; run them on `factory-lab`; record the result in `## Verification`. *Verify:* evidence files under `tests/uat/run/<date>-<nn>/evidence/`, and `tart-box status` prints `tart-box: factory-lab is off`.
8. Commit on branch `feat/8-1-contacts-seed`, one Conventional Commit, no trailer.

### Tests, one line per acceptance criterion

| AC | File | Test |
| --- | --- | --- |
| 1 | `runtime/celestia/modules/talk/usecases/test_seed_contacts_usecase.py` | `test_should_write_one_may_message_list_per_started_role_when_the_file_is_absent` — empty store; `updated_at`, `updated_by` `runner`, the five ids as keys (the document sorts them), four ids each, `replaced == ["contacts.json"]` |
| 1 | `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` | `test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts` — `commands.index(SeedContactsCommand())` sits after `EnsureInterviewsChannelCommand` and before the first `LaunchSessionCommand` |
| 1 | `runtime/celestia/shared/domain/rules/test_contacts_seed.py` | `test_should_list_every_other_started_role_when_the_seed_reads_the_role_map`; `test_should_store_fixed_ids_when_the_active_term_set_names_differ`; `test_should_list_only_the_roles_that_started_when_the_court_names_two` |
| 1 | `tests/e2e/test_factory_lifecycle.py` | the same extended start test reads the file through `target.snapshot("contacts.json")`, which is the state worktree; the file holds the five ids, four contacts each, and its mtime is not later than the first `session.started` record's `time` |
| 2 | `runtime/celestia/modules/talk/usecases/test_seed_contacts_usecase.py` | `test_should_hold_its_own_entry_and_its_contacts_when_a_started_agent_reads_the_seeded_file` — for each of the five ids the key exists, the list is not empty, holds no self id, and names only started ids |
| 2 | `tests/e2e/test_factory_lifecycle.py` | `test_should_start_and_report_the_shared_agents_when_the_cli_starts_the_factory` (extended) — the real `start` leaves the file in the scratch state worktree with the five ids |
| 3 | `runtime/celestia/modules/talk/usecases/test_seed_contacts_usecase.py` | `test_should_keep_a_delivery_manager_list_when_a_role_already_has_one` — a DM list and a `lab-1-dev` list survive untouched, the four missing Roles are added, `updated_by` becomes `runner` |
| 3 | same | `test_should_write_no_change_when_every_started_role_has_a_list` — `replaced == []`, the document is unchanged |
| 3 | same | `test_should_seed_a_role_when_its_list_is_a_string`; `test_should_seed_a_role_when_its_list_is_a_number`; `test_should_seed_a_role_when_its_list_holds_a_value_that_is_no_id`; `test_should_keep_an_entry_the_seed_does_not_own_when_its_value_is_no_id_list` — a Role the seed seeds is replaced when its value is no list of ids, and an entry another writer owns is copied through unchanged |
| 3 | same | `test_should_seed_every_role_when_the_may_message_body_is_no_map`; `test_should_seed_every_role_when_the_may_message_body_is_a_list`; `test_should_seed_every_role_when_the_may_message_body_is_a_string` — a `may_message` body that is no map is read as no lists, and all five Roles are seeded |
| 4 | same | `test_should_journal_the_contacts_file_when_the_seed_writes_it` — real `JsonSnapshotRepository` + `FileWriteJournal` in `tmp_path`; `runner_wrote(".factory/contacts.json", journal.paths())` is `True` and `read` answers the seeded document |
| — (delegation) | `runtime/celestia/modules/talk/commands/handlers/test_seed_contacts_handler.py` | `test_should_seed_the_contacts_when_control_sends_the_command` — the handler builds nothing itself: it runs the real use case and the fake store holds the document |

The use-case cases use the `config` fixture (`runtime/celestia/conftest.py:8-11`, the installed default
config with the real `teyvat` Term Set) and `FakeSnapshots`; the "names differ" case replaces `term_set`
with `dataclasses.replace(config, term_set=TermSet("other", "…", {...}))`.

`_real_target` (`test_start_factory_usecase.py:430-480`) registers the real handlers on a real
`CommandBus`; it must register `SeedContactsCommand` too, or those tests raise
`LookupError: SeedContactsCommand has no handler` (`command_bus.py:20-22`). It registers the real use case
with the real `JsonSnapshotRepository` it already builds (`:441`), so the scratch start writes the file.

### Gate commands

From the repo root, in this order:

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

No design file changes, so no `designs/tools/` render or check run.

### UAT on the VM

Harness gate: **YES for all three cases.** The agent drives the real runner, the real CLI, real tmux panes
and real `git`, and observes files and commits — never the product's own report. A live court is needed
because the defect is only visible on a real `start`; each `start` launches five real sessions and spends
the day's Claude budget (`current-situation-epic-8.md:34`), so the plan uses two.

| Case | Command and setup | Evidence |
| --- | --- | --- |
| `TC-8.1-01` a fresh court has the file before the first turn | Guest, sync at `06d22e1`. Reset the scratch product's state branch as `TC-E2E-01` does, so no `contacts.json` exists. `celestia start "$BLUEPRINT"`, then `stat -f '%m' "$GATE/state/.factory/contacts.json"` — the state worktree's own file, never the `cp` copy — and each agent's first `session.started` `time` from `agents/<id>/sessions.jsonl` | `evidence/tc-8101-contacts.json`, `-mtimes.txt` (contact mtime first, then the five start stamps), `-checks.txt` |
| `TC-8.1-02` the DM's list survives a restart | In the same court, send `celestia contacts set --request-id uat:8.1:1 --contacts '{"delivery-manager": ["review-lead"]}'` into the `delivery-manager` pane and wait on the file (`wait_until.sh 120 5 -- grep -q review-lead "$GATE/state/.factory/contacts.json"`); copy the file; `celestia stop`; `celestia start` again; copy the file again | `evidence/tc-8102-before.json`, `-after-stop.json`, `-after-restart.json`, `-checks.txt` (`delivery-manager` list equal in all three, the other four ids added once) |
| `TC-8.1-03` the change is committed on `factory/state` | The court from `TC-8.1-01` after one `loop` tick: `wait_until.sh 300 5 -- git -C "$GATE/state" log --format=%H -n 1 -- .factory/contacts.json` | `evidence/tc-8103-state-log.txt` (`state: <date>` commit, its SHA), `-state-show.json` (`git show factory/state:.factory/contacts.json`) |

`TC-8.1-02` proves AC 3 end to end; `TC-8.1-01` proves AC 1 and AC 2's first half. AC 2's "no Agent
reports the file missing" is read from the five panes after the first turn: `tmux -L celestia capture-pane`
per pane into `evidence/tc-8101-panes.txt`. A pane line is a hit only when it mentions `contacts` and holds an
unambiguous error — `no such file`, `cannot find`, `does not exist`, `failed to open`, `not found`, `is
missing`, `is absent`, or `missing` beside `contacts.json` — unless the same line also says `present`,
`nothing missing`, `exists` or `is there`. A line that only names the file is not a hit.

Both `start`s run headless (`tart-box start`); the VM is stopped with `tart-box stop` before the run
summary, and `tart-box status` plus `tart list` are read last.

## Verification

Gates at `8116761` plus the UAT fixes: `ruff format --check` 1131 files already formatted, `ruff check`
all checks passed, `pytest` **5878 passed**, `node --test` **36 pass, 0 fail**.

UAT on `factory-lab` (guest checkout, real runner, five real Claude sessions, real tmux panes). The
original folder `tests/uat/run/2026-11-29-05/` was lost to a sync; the cases were re-run on 2026-11-30 as
`tests/uat/run/2026-11-30-07/` (01 and 02) and `tests/uat/run/2026-11-30-08/` (03):

| Case | Result | The observation |
| --- | --- | --- |
| `TC-8.1-01` | PASS | re-run: seed `10:47:04.90Z`, first turn `10:47:08.895Z` (+3.99 s); five Roles, four contacts each, no self, `updated_by` runner; **0** missing-file reports in the transcripts and **0** in the panes |
| `TC-8.1-02` | PASS | the DM's own `celestia contacts set` wrote one list; `stop` wrote nothing; the restart kept that list, added the four missing Roles once, and marked the file `runner` |
| `TC-8.1-03` | PASS | re-run: commit `21a0dfc` `state: 2026-11-30T11:00:59.430726+00:00` names `.factory/contacts.json` with five lists; PR #17 had to be closed first, because the publishing step runs before the state commit |

Two harness facts this run forced, both now in the cases:

- `celestia start` reloads the launchd job only when the running runner answers another tree than
  `registry/runtime.json` names. The case reset used to delete that record, so an old runner was reused
  and the seed never ran. The record is now kept and the case refuses to start when the deployed tree has
  no seed.
- `tmux send-keys` without `-l` sends nothing usable to the Delivery Manager's pane; the case now sends
  the command literally.

Two defects outside the Story's plan came out of the live run and are recorded, not fixed here: the
publishing loop runs the Wiki publish before the state commit, so one unmergeable leftover Wiki PR stops
every `state:` commit; and the agent sessions resumed the folder's previous conversation recap (display
only, the transcripts show fresh sessions).

> **Evidence note.** The original run folder was created in the guest and destroyed by a repo sync
> (`rsync --delete`) before it reached the host. The cases were re-run on 2026-11-30 and their folders are
> on the host: `2026-11-30-07` and `2026-11-30-08`. A sync now excludes `tests/uat/run/`.

### Open questions

| Question | Answer, with the evidence |
| --- | --- |
| Does the seed need a new `CF` code? | **No.** It can fail in one way only, `config.load()` (`CF604`/`CF608`), and `control.start` already loads the config before the seed through `RequireLoginCommand` → `LoginCoordinator` (`login_coordinator.py:59`). A broken config refuses before any file is written. No other branch writes |
| Is the Term Set really an input, when the file stores ids? | **Yes, as a filter.** AD-3 (`:158`) says the list comes "from the Term Set and the Role map". A fixed id the Term Set does not name cannot be addressed by `SendMessage`, which takes display names (`skills/factory-dev/SKILL.md:10`); the rule seeds the intersection. The term-set schema already requires all five names (`shared/config/schemas/term-set.schema.json:14-20`), so the filter never drops a shared Role today |
| `modules.md:287` says `SeedContactsUseCase` returns `RecordWrittenResponse`; this plan returns `ContactsPresenter` or `None` | **Pre-existing naming, no new conflict.** The row above it (`:286`) says the same of `SetContactsUseCase`, whose code returns `ContactsPresenter` (`set_contacts_usecase.py:46`). `contacts.json` is a snapshot, not a record, so a record response would be wrong; the code reuses the answer the DM path already gives, and the handler discards it |
| Does the seed belong in `control.start`, or in the `sessions` launch? | **`control.start`.** `modules.md:54` puts `SeedContactsCommand` at "start, before `LaunchSessionCommand`", and one write for the court is cheaper than five Launch handlers racing one snapshot |
| What if `.factory/contacts.json` holds JSON that is not an object? | `JsonSnapshotRepository.read` raises `ValueError` for a non-object body (`json_snapshot_repository.py:43-48`) and the start refuses. That is the store's existing answer for every snapshot; this Story does not change it. A body that *is* an object but has no `may_message` map is seeded as if the file were absent |
| Does a seeded file break the DM's `celestia contacts set`? | **No.** The DM path replaces the document whole and ignores `updated_by` (`set_contacts_usecase.py:44-46`); the schema accepts `delivery-manager` (`contacts.schema.json:16-21`). Nothing reads `may_message` in the MVP (AD-3 `:160`, the hook block is post-MVP) |

## Deferred

None. Every acceptance criterion is closed by a unit or e2e test, and all three UAT cases can run on
`factory-lab`.
