# Verify report — Story 8.1: Every Agent has its contacts from the first minute

Verifier role, independent of the builder. Verified at branch `feat/8-1-contacts-seed`, head `6efd811`,
base `06d22e1`. No product code was edited. The export used for the mutations is
`/tmp/verify-8-1/export` (`git archive 6efd811`), never the repo tree.

## 1. Gates

All four gates ran in the repo on `6efd811`, in this order. Counts, not exit codes.

| Gate | Output |
| --- | --- |
| `ruff format --check` | `1131 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5869 passed in 403.30s (0:06:43)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` |

Baseline `5,859` pytest and `36` node pass. The branch adds `+10` pytest cases: 3 rule, 5 use-case,
1 handler, 1 start-order. The e2e start test was extended, not added. Counts match the builder report.

## 2. Mutations in the export

Each mutation was applied to `/tmp/verify-8-1/export` and reverted there. The repo was not touched.

| # | Mutation | Targeted test | Result |
| --- | --- | --- | --- |
| a | `_document(existing \| missing, …)` → `_document(missing, …)`, so the seed rewrites every list | `test_seed_contacts_usecase.py::test_should_keep_a_delivery_manager_list_when_a_role_already_has_one` | **RED** |
| b | Remove `if not missing: return None` | `test_seed_contacts_usecase.py::test_should_write_no_change_when_every_started_role_has_a_list` | **RED** |
| c | Move `self._bus.execute(SeedContactsCommand())` after `running = self._launch_shared_agents(pin)` | `test_start_factory_usecase.py::test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts` | **RED** |

Red output, verbatim:

(a)

```text
>       assert written["may_message"]["delivery-manager"] == ["review-lead"]
E       KeyError: 'delivery-manager'
test_seed_contacts_usecase.py:78: KeyError
FAILED .../test_seed_contacts_usecase.py::test_should_keep_a_delivery_manager_list_when_a_role_already_has_one
1 failed, 2 passed in 0.44s
```

(b)

```text
>       assert presenter is None
E       AssertionError: assert ContactsPresenter(path='contacts.json', message='Done') is None
test_seed_contacts_usecase.py:102: AssertionError
FAILED .../test_seed_contacts_usecase.py::test_should_write_no_change_when_every_started_role_has_a_list
1 failed, 4 passed in 0.27s
```

(c)

```text
        seeded = mock_bus.commands.index(SeedContactsCommand())
        assert mock_bus.commands.index(EnsureInterviewsChannelCommand()) < seeded
>       assert seeded < mock_bus.commands.index(_launch(ROLES[0]))
E       AssertionError: assert 10 < 5
test_start_factory_usecase.py:209: AssertionError
FAILED .../test_start_factory_usecase.py::test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts
1 failed, 37 deselected in 0.47s
```

Mutation (c) also turned five other order tests red, which is expected: they assert the exact command
list. The named order test fails on its own line, so the guard is specific.

## 3. AC map

One row per acceptance criterion. A criterion with no run test is a GAP.

| AC | Criterion | Test that proves it | Result |
| --- | --- | --- | --- |
| 1 | Runner writes the file before the first Agent's first turn, one `may_message` list per started Role from the Term Set and the Role map | `modules/talk/usecases/test_seed_contacts_usecase.py:19` (absent file → five lists, `runner`, `replaced == ["contacts.json"]`); `modules/control/usecases/test_start_factory_usecase.py:198` (seed between `EnsureInterviewsChannelCommand` and the first `LaunchSessionCommand`); `shared/domain/rules/test_contacts_seed.py:22,35,47`; `tests/e2e/test_factory_lifecycle.py:67-72` (real `start` leaves the file in the state worktree) | **PASS** |
| 2a | An Agent's first turn finds its own entry and its contacts | `modules/talk/usecases/test_seed_contacts_usecase.py:42` (own key, no self id, only started ids); `tests/e2e/test_factory_lifecycle.py:67-72` (five ids, four contacts each) | **PASS** |
| 2b | No Agent reports the file missing | `tests/uat/testcases/TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md:142-143` — pane capture, `no-missing-report True` | **GAP**: the only proof needs a live Claude turn; no code test can observe an Agent's turn. `TC-8.1-01` is written and correct, but `NOT RUN` (UAT is a later phase). |
| 3 | The DM's lists are kept, only missing Roles are seeded, no change when nothing is missing | `test_seed_contacts_usecase.py:58` (DM list and a `lab-1-dev` list survive; four Roles added; `updated_by` → `runner`); `test_seed_contacts_usecase.py:85` (`presenter is None`, `replaced == []`, document unchanged) | **PASS** |
| 4 | A changed file is committed on `factory/state` | `test_seed_contacts_usecase.py:107` (real `JsonSnapshotRepository` + `FileWriteJournal`: `runner_wrote(".factory/contacts.json", journal.paths()) is True`); `modules/publishing/usecases/test_commit_state_usecase.py:34` (a journaled `.factory/` change is committed as `state: …`) | **PASS** by composition |

AC 4 note: no test commits `contacts.json` through a live runner loop. The chain is proven in two
halves — the seed journals `.factory/contacts.json`, and the committer commits any journaled
`.factory/` path. The end-to-end commit proof is `TC-8.1-03`, `NOT RUN`. `target.snapshot()` reads
`FactoryHome.factory_root` = `gate/state/.factory` (`shared/domain/types/factory_home.py:143-149`),
so the e2e proves the file in the state worktree, not in a commit.

AC 2b is the one true GAP for this phase. It is a coverage gap, not a code defect: every cause of a
missing file is removed by AC 1.

## 4. UAT cases

Read: `tests/uat/testcases/TC-8.1-01-…`, `TC-8.1-02-…`, `TC-8.1-03-…`.

| Check | Result |
| --- | --- |
| One scenario per case | PASS: one `###` scenario per file |
| Every GWT line ends with two spaces | PASS: first grep below prints nothing |
| Commands use `$PROJECT_ROOT` / `$RUN_DIR`, no machine path | PASS: second grep below prints nothing |
| Cleanup present | PASS: all three have a `**Cleanup**` block |
| No `kill-server` of the shared tmux server | PASS: `grep -n 'kill-server'` prints nothing; each case uses `tmux -L celestia kill-session -t factory` |
| Run folder `tests/uat/run/<date>-<nn>/` | PASS: cases write only below `$RUN_DIR`; `test-plan.md:153` defines `run/$(date +%Y-%m-%d)-01` |

Grep 1, command and output:

```console
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.1-*.md | grep -v '  $'
(no output)
```

Grep 2, command and output:

```console
$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.1-*.md
(no output)
```

Grep 3 for the tmux rule:

```console
$ grep -n 'kill-server' tests/uat/testcases/TC-8.1-*.md
(no output)
```

### Case problems found and fixed (case files are the verifier's resource)

1. `TC-8.1-03`: the wait could not see the commit.
   `wait_until.sh 300 5 -- git -C "$STATE" log --format=%H -n 1 -- .factory/contacts.json` returns
   **exit 0 with empty output** while no commit names the path, so the wait passed immediately, `SHA`
   was empty, and `git show "$SHA:…"` failed. Also, a commit from the earlier case could satisfy the
   wait while the working copy still held an uncommitted top-up, making `same-as-working` flaky.
   Fixed: the wait now requires both a commit that names the file **and** an empty
   `git status --porcelain -- .factory/contacts.json`.
2. `TC-8.1-01`: the cleanup called `celestia stop`, a shell function defined only in the `**Given**`
   block. A cleanup run in a fresh shell has no such function. Fixed to
   `"$FACTORY_HOME/bin/celestia" stop`, as `TC-8.1-02` and `TC-8.1-03` already do.

No product problem was found in the cases. `TC-8.1-01` reads the five `session.started` records after
`celestia start` returns; `LaunchSessionHandler` appends that record inside the synchronous launch
(`modules/sessions/commands/handlers/launch_session_handler.py:233-250`), so the records exist by then.

## 5. Claim check, from the diff

| Claim | Result |
| --- | --- |
| No new `CF` code | CONFIRMED. `git diff 06d22e1..6efd811 -- runtime` additions hold no `CF<NNN>` token |
| `contacts.schema.json` unchanged | CONFIRMED (not in the 18 changed paths) |
| No design document changed | CONFIRMED (no path under `designs/` or the architecture folder) |
| `epics.md` unchanged | CONFIRMED |
| `skills/` unchanged | CONFIRMED |
| DM path `set_contacts_usecase.py` unchanged | CONFIRMED (not in the changed paths) |
| The seed writes only through `SnapshotRepository.replace` | CONFIRMED: `seed_contacts_usecase.py:43` is the one write, `self._snapshots.replace(CONTACTS, _document(...))`. `JsonSnapshotRepository.replace` archives the old version, writes a temp file with `fsync`, renames, and journals the path (`json_snapshot_repository.py:50-64`). No hand-written file |
| Runner composition | CONFIRMED: `runner_app.py:951` builds `SeedContactsHandler(SeedContactsUseCase(snapshots, config))`; the order list expands `*TALK_COMMAND_HANDLERS`, so the module registration sets the place |

## 6. Verdict

**PASS**

Reason: four gates green with the expected counts; the three mutations each turn the intended test red
for the intended reason; AC 1, AC 3 and AC 4 hold on run tests, and AC 2a holds on a unit test and the
e2e start test; every claim in the builder report matches the diff.

Two facts the leader must carry, neither a code defect:

- AC 2b ("no Agent reports the file missing") has no run test. Its only proof is `TC-8.1-01`, which is
  `NOT RUN`. A FAIL for the Story would need a live turn, so this is a UAT-phase GAP.
- AC 4's commit-level proof is the composition of the journal test and the committer test. The
  end-to-end commit proof is `TC-8.1-03`, `NOT RUN`.

Working tree after this verify: two UAT case files modified (the fixes above), uncommitted; the four
reports and the spec untracked. No product code changed. `/tmp/verify-8-1/export` is scratch and can be
deleted.
