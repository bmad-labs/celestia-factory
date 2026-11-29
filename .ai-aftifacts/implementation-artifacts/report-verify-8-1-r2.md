# Verify report — Story 8.1, round 2

Branch `feat/8-1-contacts-seed`, head `37cc425`, base `06d22e1`. Independent of the round's builder. No
product code was edited in the repo. Falsification ran in `/tmp/verify-8-1-r2/`, a `git archive
37cc425` export. No VM was started and nothing was committed.

Round scope: P1 to P8 from `triage-8-1-r1.md` (builder-owned) plus the C1 to C6 case rows
(verifier-owned, committed in this head).

## 1. Gates at `37cc425`

| Gate | Output |
| --- | --- |
| `ruff format --check` | `1131 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5873 passed in 417.65s (0:06:57)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` |

Baseline `5,873` pytest and `36` node. The head matches it: round 1 had 5,869, so the four new cases
(P1 string, P1 number, P3 `may_message: []`, P5 skill text) are the difference. Matches the builder
report.

## 2. Falsification

Two of the brief's three mutations state a causal direction that cannot hold: deleting an assertion
cannot make its test fail. Each was therefore run in both directions — the defect with the assertion
present (fails), then the same defect with the assertion deleted (passes), which shows the assertion is
the only guard. Both results are pasted.

### (a) revert P1's `_is_id_list` guard — red

Mutation: `kept = {… if _is_id_list(members)}` → `kept = dict(existing)`, so a hand-edited value is
coerced again.

```text
        written = snapshots.documents[CONTACTS]["may_message"]
>       assert written["po"] == ["architect", "delivery-manager", "review-lead", "operations-director"]
E       AssertionError: assert ['a', 'r', 'c...'i', 't', ...] == ['architect',...ons-director']
E         At index 0 diff: 'a' != 'architect'
E         Left contains 5 more items, first extra item: 'i'
tests/.../test_seed_contacts_usecase.py:128: AssertionError
FAILED ...::test_should_seed_a_role_when_its_list_is_a_string
FAILED ...::test_should_seed_a_role_when_its_list_is_a_number   (TypeError: 'int' object is not iterable)
2 failed, 6 passed
```

The string is split into characters, which is the defect P1 closed. Both P1 cases are load-bearing.

### (b) e2e mtime assertion, with the seed moved after the launch — red

Mutation: `self._bus.execute(SeedContactsCommand())` moved after `running = self._launch_shared_agents(pin)`.

```text
        contacts_mtime = (target.home.factory_root / "contacts.json").stat().st_mtime
        started_times = [
            datetime.fromisoformat(target.records(agent_id)[0]["time"]).timestamp() for agent_id in ROLES
        ]
>       assert contacts_mtime <= min(started_times)
E       assert 1794334763.1870568 <= 1794334762.547
E        +  where 1794334762.547 = min([1794334762.547, … 1794334763.177])
tests/e2e/test_factory_lifecycle.py:80: AssertionError
FAILED tests/e2e/test_factory_lifecycle.py::test_should_start_and_report_the_shared_agents_when_the_cli_starts_the_factory
1 failed, 3 deselected in 14.73s
```

Same defect with the mtime assertion deleted: `1 passed, 3 deselected in 13.35s`. So the assertion is
what catches a seed written after the first turn; without it the wrong order passes.

### (c) `count == 1`, with the seed sent twice — red

Mutation: a second `self._bus.execute(SeedContactsCommand())` in `control.start`.

```text
        seeded = mock_bus.commands.index(SeedContactsCommand())
>       assert mock_bus.commands.count(SeedContactsCommand()) == 1
E       AssertionError: assert 2 == 1
E        +  where 2 = <built-in method count of list object at 0x107ab1e40>(SeedContactsCommand())
tests/.../test_start_factory_usecase.py:208: AssertionError
FAILED ...::test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts
1 failed, 37 deselected in 0.53s
```

Same defect with the `count == 1` line deleted: `1 passed, 37 deselected in 0.45s`. The index-order
assertions alone do not notice a second send.

## 3. AC map at `37cc425`

| AC | Criterion | Test | Result |
| --- | --- | --- | --- |
| 1 | Runner writes the file before the first Agent's first turn, one `may_message` list per started Role from the Term Set and the Role map | `modules/talk/usecases/test_seed_contacts_usecase.py:20` (absent file, five lists, `runner`); `modules/control/usecases/test_start_factory_usecase.py:198-209` (send once, after `EnsureInterviewsChannelCommand`, before the first launch); `shared/domain/rules/test_contacts_seed.py:22,35,47`; `tests/e2e/test_factory_lifecycle.py:76-80` (real start: file mtime ≤ earliest `session.started` `time`) | **PASS** |
| 2a | An Agent's first turn finds its own entry and its contacts | `test_seed_contacts_usecase.py:43`; `tests/e2e/test_factory_lifecycle.py:67-72` (five ids, four contacts each, no self id) | **PASS** |
| 2b | No Agent reports the file missing | `tests/uat/testcases/TC-8.1-01-…md:150-151` (widened wording, hits file), **NOT RUN** | **GAP** — needs a live Claude turn; no code test can see an Agent's turn. Case is written and correct. |
| 3 | DM lists kept, only missing Roles seeded, no write when nothing missing | `test_seed_contacts_usecase.py:59` (DM list and `lab-1-dev` list survive; four added); `:86` (`presenter is None`, `replaced == []`); `:108`, `:133`, `:158` add the hand-edit variants | **PASS** |
| 4 | A changed file is committed on `factory/state` | `test_seed_contacts_usecase.py:178` (real snapshot store + journal: `runner_wrote(".factory/contacts.json")` true); `modules/publishing/usecases/test_commit_state_usecase.py:34` (a journaled `.factory/` path is committed as `state: …`) | **PASS** by composition; the live commit proof is `TC-8.1-03`, NOT RUN |

The P1/P3/P5/P6/P7/P8 rows each hold on a run test:

- P1: `:108`, `:133`; both red under the mutation above.
- P3: `:158` (`{"may_message": []}` seeds all five).
- P5: `shared/files/repositories/test_skill_sendmessage_names.py:37-46` reads all seven skills.
- P6: `test_start_factory_usecase.py:208`.
- P7: `test_seed_contacts_usecase.py:97,105` (`deepcopy`, equality).
- P8 and P2 are text only.

## 4. UAT cases at `37cc425`

The three case files in this head are byte-identical to the tree (`git diff 37cc425 -- tests/uat/testcases`
is empty), so the committed copies are the reviewed ones.

```console
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.1-*.md | grep -v '  $'
(no output)
```

```console
$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.1-*.md
(no output)
```

| Check | TC-8.1-01 | TC-8.1-02 | TC-8.1-03 |
| --- | --- | --- | --- |
| One scenario (`### TC-8.1-nn`) | 1 | 1 | 1 |
| `**Cleanup**` block | 1 | 1 | 1 |
| `kill-server` | 0 | 0 | 0 |
| Machine path | none | none | none |
| `$PROJECT_ROOT` / `$RUN_DIR` for the case's own files | yes | yes | yes |

C1 to C6 re-checked in the head:

| id | Evidence in the head |
| --- | --- |
| C1 | `TC-8.1-01:89,91` read `started["time"]`; the string `started["at"]` appears nowhere |
| C2 | `TC-8.1-01:76` passes `"$STATE/.factory/contacts.json"`; `:82` stats that path. The evidence copy is still taken, but is no longer the stat target |
| C3 | `TC-8.1-03:45-50` waits on `git log … \| grep -q .` **and** an empty `git status --porcelain` for the path |
| C4 | `TC-8.1-01:111-118` carries the widened pattern and writes `tc-8101-missing-hits.txt`; the pattern re-tested here: 7 of 7 failure wordings hit, 0 of 3 benign lines (including the real skill text at `tests/uat/run/2026-11-09-05/evidence/tc-7501-skill-text-head.txt`) |
| C5 | no `celestia()` definition and no bare `celestia` command in any of the three files; `:67,69` use `"$CELESTIA"` |
| C6 | `TC-8.1-02:80` exports `RUN_DIR PROJECT_ROOT PRODUCT_ROOT FACTORY_HOME BLUEPRINT STATE CELESTIA` |

## 5. Claim check

| Claim | Result |
| --- | --- |
| No new `CF` code | CONFIRMED: no `CF<NNN>` token in the added runtime lines |
| `contacts.schema.json` unchanged | CONFIRMED |
| No design document changed | CONFIRMED: no path under `designs/` or the architecture folder |
| `epics.md` unchanged | CONFIRMED |
| `set_contacts_usecase.py` unchanged | CONFIRMED |
| Seed writes only through `SnapshotRepository.replace` | CONFIRMED: one write, `seed_contacts_usecase.py:47`, `self._snapshots.replace(CONTACTS, _document(kept | missing, self._now()))`. `_document` (:58) only builds the map. No file is written by hand |
| Skills change is only P5 | CONFIRMED: the seven `skills/factory-*/SKILL.md`, one sentence at line 10 each, guarded by `test_skill_sendmessage_names.py:37` |

Changed paths of the round: 20 files, all under `runtime/`, `skills/`, `tests/` and the three case
files. No schema, design, `epics.md` or DM-path file.

## 6. Verdict

**PASS**

Four gates green at the expected counts; each new assertion is load-bearing (three mutations above);
P1 to P8 hold on run tests; C1 to C6 are closed in the committed cases; every claim in the builder
report matches the diff.

Not run, and the only thing left for the Story:

- `TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md` — `NOT RUN`
- `TC-8.1-02-the-delivery-manager-list-survives-a-restart.md` — `NOT RUN`
- `TC-8.1-03-the-seeded-contacts-are-committed-on-factory-state.md` — `NOT RUN`

AC 2b has no run proof until `TC-8.1-01` runs; AC 4 has no live commit proof until `TC-8.1-03` runs.
These are coverage gaps for the UAT phase, not code defects. `/tmp/verify-8-1-r2/` is scratch and can be
deleted.
