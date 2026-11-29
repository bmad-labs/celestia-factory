# Verification Gap review r1 — Story 8.1 (contacts seed)

Lens: Verification Gap Finder. Target: `git diff 06d22e1..6efd811` on branch
`feat/8-1-contacts-seed`. Story: `epics.md:2044-2063`. Plan:
`.ai-aftifacts/implementation-artifacts/spec-8-1-contacts-seed.md`.

The working tree was dirty at review time: `TC-8.1-01` (cleanup line) and `TC-8.1-03` (the
`wait_until` line) hold uncommitted edits. Every finding below is written against `6efd811`, and each
one says whether that uncommitted edit already touches it.

## Findings

| # | Severity | `file:line` | Code | Why it cannot fail | Fix |
| --- | --- | --- | --- | --- | --- |
| 1 | high | `tests/uat/testcases/TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md:87` (and `:89`) | `at = datetime.fromisoformat(started["at"].replace("Z", "+00:00")).timestamp()` | A `session.started` line has no `at` key. `JsonlRecordRepository` writes `"time"` (see a real line in `tests/uat/run/2026-11-03-11/evidence/tc-4304-session-records.jsonl:1`, and the shape test at `runtime/celestia/shared/files/repositories/test_jsonl_record_repository.py:98`). The block raises `KeyError: 'at'` and prints nothing, so `tc-8101-mtimes.txt` is empty, `"contacts-first True" in mtimes` is False (`:129`), `checks-ok` is False, and the Then at `:139` fails on a correct product. The script has no `set -e`, so the case runs on and reports FAIL. Reproduced in `/tmp` with one record line: `KeyError 'at'`. | Read `started["time"]` on `:87` and `:89`. |
| 2 | high | `tests/uat/testcases/TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md:80` with `:71` | `cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8101-contacts.json"` … `contact_mtime = os.stat(contacts).st_mtime` | `contacts` is `sys.argv[2]`, the evidence **copy**. `cp` without `-p` stamps the copy with the time of the copy, which is after `celestia start` returned and so after every `session.started`. `contact_mtime <= min(starts)` (`:91`) is therefore False even when the seed really wrote before the first launch. Reproduced: source mtime `…399.66`, copy mtime `…406.79`, min start `…400.66` → source says True, the case would say False. This is a second, independent false-fail in the same check. | `cp -p`, or `stat -f '%m' "$STATE/.factory/contacts.json"` on the source, as the plan says at `spec-8-1-contacts-seed.md:272`. |
| 3 | high | `tests/uat/testcases/TC-8.1-03-the-seeded-contacts-are-committed-on-factory-state.md:46-47` | `"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- \` / `  git -C "$STATE" log --format=%H -n 1 -- .factory/contacts.json` | `git log --format=%H -n 1 -- <path>` exits 0 with empty output when no commit names the path (verified in a scratch repo: `exit=0`, no output). `wait_until.sh` treats exit 0 as met, so the wait returns on attempt 1 and never waits for the 60 s `loop` tick. `SHA` is then empty (`:48`), `git show ":..."` fails (`:50`), `tc-8103-state-show.json` is empty, the checks script dies on `json.loads` (`:60`), and `checks-ok True` is never printed. Correct product, FAIL reported. **An uncommitted edit already replaces this with `git log … \| grep -q .` plus a clean-working-copy test; confirm it lands in the commit.** | Wait on a non-empty commit: `sh -c 'git -C "$1" log --format=%H -n 1 -- .factory/contacts.json \| grep -q .' _ "$STATE"`. |
| 4 | medium | `tests/uat/testcases/TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md:110` (capture window `:106`) | `grep -Eic 'contacts\.json.*(missing\|no such file)\|(missing\|no such file).*contacts\.json'` | The only check for AC 2's "no Agent reports the file missing" is a two-word regex. "I cannot see `.factory/contacts.json`", "the contacts file is absent", "no contacts file" all read as a pass; so does a report that scrolled past `capture-pane -S -200`. No run records the wording of the D4 reports (`grep -ri contacts tests/uat/run/2026-11-10-01` returns nothing), so the regex is a guess. | Capture the whole pane (`-S -`) and widen to `contacts` near `missing\|absent\|not found\|no such file\|cannot`. Better: assert a positive fact from each Agent's pane, for example that `celestia records show contacts.json` answered `ok`. |
| 5 | medium | `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:36-38` | `if not isinstance(existing, dict):` / `# A hand-edited file must not block a start: a body that is no map is no list at all.` / `existing = {}` | The comment states the behaviour and no test pins it. Replaced with `existing = current.get("may_message") or {}` in `/tmp/verify-gap-8-1`, all 113 talk and control tests still pass. With the guard gone, a hand-edited `{"may_message": []}` raises `TypeError` inside `start`, so the start refuses; with `{}` it seeds as absent. Neither the `{}` body nor the non-map body has a test. | Add two use-case cases: body `{}` and body `{"may_message": []}`; assert the seed writes the five lists and returns the presenter. |
| 6 | low | `runtime/celestia/modules/talk/usecases/test_seed_contacts_usecase.py:42-55` | `lists = snapshots.documents[CONTACTS]["may_message"]` | The name says "a started agent reads the seeded file", but the test reads the dict the use case passed to `FakeSnapshots.replace`. It observes the same object as AC 1's test at `:19-39`, so it adds no coverage, and `FakeSnapshots` never serializes. AC 2's real evidence is the e2e read at `tests/e2e/test_factory_lifecycle.py:67-72`. | Either drop it, or read through a real `JsonSnapshotRepository` in `tmp_path` the way the journal test does, so the assertion is on a file. |
| 7 | low | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:149-150`, `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:39` | `self._bus.execute(SeedContactsCommand())` / `seeded = seed_lists(self._config.load().term_set, SHARED_ROLES)` | AC 1 says "one `may_message` list per **started** Role". The seed always passes all five `SHARED_ROLES`, never the `running` set from `_launch_shared_agents`. The refusal tests (`test_should_name_the_agents_already_running_when_a_later_launch_is_refused`, `:681`) use `FakeBus`, so no test observes the file after a partial start and nothing pins whether a non-launched Role may appear. Impact is small while `may_message` is unread in the MVP (`ARCHITECTURE-SPINE.md:160`). | Add one `_real_target` case with a refused launch and assert which ids the file holds, or record the choice in AD-3. |

## Checked and clean

- **Order test is real.** Moving `SeedContactsCommand()` after `_launch_shared_agents` in
  `/tmp/verify-gap-8-1` fails 6 tests, including
  `test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts` (`:198`). It cannot
  pass with the seed after the launch.
- **No-change test is real.** Dropping `if not missing: return None` makes
  `test_should_write_no_change_when_every_started_role_has_a_list` fail on `presenter is None` and
  `replaced == []`. A rewrite of identical bytes is caught because `FakeSnapshots.replace` records the
  call.
- **E2E evidence is not a fixture.** `target.snapshot` reads `FactoryHome.factory_root`, which is
  `gate/state/.factory` (`runtime/celestia/shared/domain/types/factory_home.py`), the real scratch
  state worktree. `prepare()` seeds no `contacts.json`. Deleting the `SeedContactsCommand()` line
  makes the start test fail with `FileNotFoundError: …/gate/state/.factory/contacts.json` (verified).
  `pytest` runs it: `testpaths = ["runtime", "tests"]`.
- **AC 4's unit test is real.** `test_should_journal_the_contacts_file_when_the_seed_writes_it` uses a
  real `JsonSnapshotRepository` and a real `FileWriteJournal`, then reads the file back through the
  repository. It does not fake the journal.
- **AC 1 and AC 3 unit tests are real.** Exact document equality, `replaced`, the DM list, the
  `lab-1-dev` list, and `updated_by` are asserted on the document.
- **Handler test asserts a fake call only** (`test_seed_contacts_handler.py:20-21`). The plan labels it
  "delegation"; it is not counted as AC evidence here either.

Commands run: the four changed test files, 47 passed; `pytest tests/e2e/test_factory_lifecycle.py -k
start_and_report`, 1 passed in 11.8 s. No VM. Nothing left running.

## Other findings

- **medium** — `skills/factory-po/SKILL.md:10` (and the same line in the other six Role skills) says
  "`SendMessage` takes a display name only: use the name `.factory/contacts.json` lists, never a fixed
  id (`po`, `operations-director`)". AD-3 (`ARCHITECTURE-SPINE.md:158`) and
  `designs/06-data-modeling/contacts.schema.json` store fixed ids and derive display names. The seed
  now makes that conflict live: every Agent opens the file and finds `po`, `architect`, … where the
  skill promises names. No test sends a message, so nothing would catch an Agent that still cannot
  reach a contact. `skills/` is outside this Story's file list, so propose the wording through
  `bmad-correct-course`: the file lists fixed ids; the display name comes from the Term Set.
- **low** — `spec-8-1-contacts-seed.md:238` lists the extended e2e start test as AC 4 evidence, but
  that assertion reads the working copy. The commit is proven by the journal unit test and by
  TC-8.1-03 only. Move the row from "AC 4" to "AC 1".
