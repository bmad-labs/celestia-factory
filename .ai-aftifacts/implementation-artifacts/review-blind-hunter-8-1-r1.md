# Blind Hunter review — Story 8.1 contacts seed, r1

Lens: Blind Hunter (`bmad-code-review`). Target `git diff 06d22e1..6efd811`, branch `feat/8-1-contacts-seed`.
Read the code, not the report. Method: read the diff, then the subject code (`seed_contacts_usecase.py`,
`contacts_seed.py`, `runner_app.py`, `command_bus.py`, `json_snapshot_repository.py`, `set_contacts_usecase.py`,
`contacts.schema.json`, Role skills), then run the touched suites and the e2e start test.

Verified while reviewing (evidence, not a claim of the report):

- `pytest runtime/celestia/shared/domain/rules/test_contacts_seed.py runtime/celestia/modules/talk runtime/celestia/modules/control/usecases/test_start_factory_usecase.py runtime/celestia/apps/test_runner_app.py` — 168 passed.
- `pytest tests/e2e/test_factory_lifecycle.py -k start_and_report` — 1 passed.
- Merge fault reproduced in a REPL: `{"may_message": {"po": 5}}` raises `TypeError: 'int' object is not iterable`;
  `{"may_message": {"po": "architect"}}` writes `["a","r","c","h","i","t","e","c","t"]`.

Count: **0 high, 6 medium, 5 low.**

## Findings

| # | Sev | File:line | Code | Fix |
| --- | --- | --- | --- | --- |
| 1 | medium | `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:52` | `"may_message": {agent: list(members) for agent, members in sorted(may_message.items())},` | Guard each existing value: keep only `list`/`tuple` of `str`; a bad value is treated as missing, not coerced. Today a numeric value raises `TypeError` (socket turns it into `CF999`) and aborts `start` after `GradeReadinessCommand`; a string value is written as one list element per character, silently. |
| 2 | medium | `runtime/celestia/shared/domain/rules/contacts_seed.py:11` | `roles = [role.value for role in SHARED_ROLES if role in started and role.value in term_set.names]` | Seed from the Role map alone (Term Set only names things), or refuse `CF604` when a started Role is unnamed. With a Term Set that names fewer than five, a started Role loses its own entry and disappears from every other list, and with none named the rule answers `{}`, `missing` is empty at `seed_contacts_usecase.py:41` (`if not missing:`), so `start` reports success with no `contacts.json` at all. `test_contacts_seed.py:35-44` locks this partial behaviour in. |
| 3 | medium | `runtime/celestia/shared/domain/rules/contacts_seed.py:8-9` | ``The Term Set names each fixed id, so an Agent can address a contact by the display name `SendMessage` takes; the file keeps the ids alone`` | Make the id→name source explicit and identical in both places. The seeded file holds ids only (`"po": ["architect", …]`), while `skills/factory-po/SKILL.md:10` (and the four other Role skills) tells the Agent "use the name `.factory/contacts.json` lists, never a fixed id" — so the file lists exactly the values `SendMessage` rejects, and the derived name has no documented source. Fix the Role skills (correct-course) or record the name map in the file. |
| 4 | medium | `tests/uat/testcases/TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md:69` | `celestia start "$BLUEPRINT" 2>&1 \| tee "$RUN_DIR/evidence/tc-8101-start.txt"` | Put the exports and `celestia()` in an env script (the `env84.sh` pattern of `TC-8.4-01:56,92`) and source it in every fence, or use `"$FACTORY_HOME/bin/celestia"`. `celestia()` is defined only at `:50` in the Given fence; the When fence (`:68-71`) and the Cleanup fence (`:149`) are separate shells, so `celestia`, `$STATE` and `$PROJECT_ROOT` are empty there. `TC-8.1-03-…md:46` has the same defect (`"$PROJECT_ROOT/tests/uat/harness/wait_until.sh"` with no export in that fence). |
| 5 | medium | `tests/uat/testcases/TC-8.1-02-the-delivery-manager-list-survives-a-restart.md:80` | `export RUN_DIR PROJECT_ROOT FACTORY_HOME BLUEPRINT STATE` | Add `PRODUCT_ROOT` and `CELESTIA` to that export line. `:81` runs `cd "$PRODUCT_ROOT"` and `:82`/`:84` run `"$CELESTIA" stop` / `"$CELESTIA" start`; both names were set in the Given fence only, so the case cannot run as written. |
| 6 | medium | `tests/e2e/test_factory_lifecycle.py:66-72` | `contacts = target.snapshot("contacts.json")` … `assert contacts["updated_by"] == "runner"` | Assert the order too: `mtime(contacts.json) <= min(session.started.at)`, as `TC-8.1-01` does. The e2e reads the file only after `start` returned, so a seed placed after `_launch_shared_agents` still passes; AC 1's "before the first Agent's first turn" rests on a `FakeBus` index check (`test_start_factory_usecase.py:207`) that never runs the write. |
| 7 | low | `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py:207` | `seeded = mock_bus.commands.index(SeedContactsCommand())` | Also assert `mock_bus.commands.count(SeedContactsCommand()) == 1`. `index` passes with two seeds, so an accidental second send is invisible. |
| 8 | low | `runtime/celestia/modules/talk/usecases/test_seed_contacts_usecase.py:104` | `assert snapshots.documents[CONTACTS] is before` | `before = copy.deepcopy(snapshots.documents[CONTACTS])`, then `assert snapshots.documents[CONTACTS] == before`. `FakeSnapshots.read` returns the stored dict itself (`fakes.py:48-49`), so an in-place mutation of `existing` would leave the identity true — the "no change" claim then rests on `replaced == []` alone. |
| 9 | low | `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:36` | `if not isinstance(existing, dict):` | Add the missing case (`{"may_message": []}`) and narrow the comment: a top-level `[]`/`null` body still raises `ValueError` in `json_snapshot_repository.py:43-48`, so "A hand-edited file must not block a start" is true only for a `may_message` of the wrong type. No test covers either branch. |
| 10 | low | `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:50-51` | `"updated_at": now.astimezone(UTC)…,` / `"updated_by": RUNNER,` | On a top-up, keep the DM's `updated_at`/`updated_by` when `existing` is non-empty (the schema only needs the fields present). Today a restart stamps a fresh `updated_at` over lists the DM wrote and replaces `delivery-manager` with `runner`, so nothing records when the kept lists were set; `designs/06-data-modeling/contacts.jsonc:2` still says "Writer: the Delivery Manager only", and `test_seed_contacts_usecase.py:77` pins the new behaviour. |
| 11 | low | `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:47-53` | `def _document(may_message: Mapping[str, Sequence[str]], now: datetime) -> dict[str, Any]:` | Move the builder (and `CONTACTS`, `:12`) to one place shared with `set_contacts_usecase.py:12,49-56`. Duplicated Code: the five lines, the name and the timestamp expression exist twice, so a contacts shape change must touch two files. |

## Notes on the hints that found nothing

- The `may_message` *top-level* non-dict body is handled and cannot crash; only the nested values can (finding 1).
- The sorted document matches the DM writer character for character (`set_contacts_usecase.py:55`), so the two
  writers cannot disagree on key order. No finding.
- The handler and use case do reach the bus: `runner_app.py:564` registers every `_command_handlers` entry by
  `command_type`, and `TALK_COMMAND_HANDLERS` now carries `SeedContactsHandler` (`commands/__init__.py:10-15`).
  The e2e start test proves the wired composition writes the file. No finding.
- `seed_lists` does not produce an empty list with a schema-valid Term Set (all five names are required by
  `shared/config/schemas/term-set.schema.json:24-34`), so the empty-list consequence is finding 2's unreachable
  path, not a live defect.
