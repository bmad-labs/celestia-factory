# Verification Gap review r2 — Story 8.1 (contacts seed)

Lens: Verification Gap Finder. Target: `git diff 6efd811..37cc425`, context `06d22e1..37cc425`.
Head `37cc425` on `feat/8-1-contacts-seed`, tree clean. Round 1: `review-verification-gap-8-1-r1.md`,
routing `triage-8-1-r1.md`.

Method: every claimed fix was re-checked by mutation in a copy at `/tmp/verify-gap-8-1-r2/`. Baseline in
that copy: `pytest` 5873 passed. No VM. Nothing left running.

## Round 1 fixes — is each one pinned?

| # | Fix | Mutation applied in the copy | Result |
| --- | --- | --- | --- |
| C1 | `TC-8.1-01:89` reads `started["time"]` | none (case text) | Correct. A real line `tests/uat/run/2026-11-03-11/evidence/tc-4304-session-records.jsonl:1` holds `"time": "2026-11-03T13:23:46.305Z"` and no `at`. No case in `tests/uat/testcases/` reads `["at"]` any more (grep: no hit). |
| C2 | `TC-8.1-01:76` stats `$STATE/.factory/contacts.json`, not the `cp` copy | none (case text) | Correct. The stat argument is the state worktree file; the `cp` copy at `:71` now serves content only. |
| C3 | `TC-8.1-03:47` waits on `git log … \| grep -q .` plus a clean working copy | scratch repo with the path uncommitted | Correct and live. Uncommitted path → guard exits 1; `git log` alone exits 0 with empty output; after the commit → guard exits 0. |
| P1a | `_is_id_list` guard, string body | `_is_id_list → return True` | Pinned. `test_should_seed_a_role_when_its_list_is_a_string` and `…_is_a_number` both FAILED (`TypeError: 'int' object is not iterable`). |
| P1b | `_is_id_list` guard, number body | same mutation | Pinned by the same two tests. |
| P1c | `_is_id_list` keeps the list side | `_is_id_list → return False` | Pinned. 4 FAILED, including `test_should_keep_a_delivery_manager_list_when_a_role_already_has_one` and `…_write_no_change…`. |
| P4 | e2e mtime vs first `session.started` | `SeedContactsCommand()` moved after `_launch_shared_agents` (`start_factory_usecase.py:150-153`) | Pinned. `tests/e2e/test_factory_lifecycle.py:80` FAILED: `assert 1794334790.023478 <= 1794334789.539`. Margin on a correct run: 274 ms (`DELTA_MS`), so the record's millisecond truncation cannot flip it. |
| P5 | skill-text test | old sentence put back in `skills/factory-po/SKILL.md:10` | Pinned. `test_should_say_the_contacts_file_lists_fixed_ids_when_every_role_skill_is_read` FAILED at `:45` (`{'po': True} != {'po': False}`). See finding 6 for its limit. |
| P6 | `count(SeedContactsCommand()) == 1` | second `self._bus.execute(SeedContactsCommand())` | Pinned. `test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts:208` FAILED: `assert 2 == 1`. |
| P7 | `deepcopy` + `==` in the no-change test | in-place `current["may_message"]["po"] = []` on the no-change path of `execute` | Pinned. `test_should_write_no_change_when_every_started_role_has_a_list:105` FAILED. With the old shape restored (`is before`, no `deepcopy`) the same mutation passes, so `deepcopy` is what adds the pin. |
| P3 | case for a `may_message` body that is no map | `existing = current.get("may_message") or {}` (guard dropped) | **Gap** — all 8 tests pass. Finding 2. |

## Findings

### 1. The element-type half of `_is_id_list` has no test

- **Severity:** medium (false-passing test; a hand-edited list is written back invalid).
- **Changed surface:** `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:51-55` —
  `return all(isinstance(member, str) for member in value)`.
- **Impacted site:** `SeedContactsUseCase.execute:43` keeps any value the guard accepts, so the kept list
  goes into the file unchanged (`:47`).
- **Existing test evidence:** `test_seed_contacts_usecase.py:108-155` covers a *string* body and a *number*
  body. Neither body is a list, so the `all(...)` line never decides anything in them.
- **Missing verification:** a case whose `may_message` value is a **list** with a non-str member, for
  example `{"po": ["architect", 5]}`.
- **Demonstration:** `_is_id_list` replaced by `return isinstance(value, list | tuple)` — 116 talk and
  control tests pass. A probe on the mutated copy prints `po after seed: ['architect', 5]`, so the seed
  writes the bad member through. That file fails `designs/06-data-modeling/contacts.schema.json:26-31`
  (`items` is `agentId`, a string).
- **Consequence:** a court starts with a `contacts.json` that no longer matches its schema, and the guard
  that exists to repair a hand edit silently keeps the bad value.
- **Disposition:** `patch` — add `test_should_seed_a_role_when_its_list_holds_a_non_id` with
  `{"po": ["architect", 5]}`, asserting the seeded list and the untouched `lab-1-dev` list.

### 2. The "no map" test cannot fail while the `isinstance` guard is gone

- **Severity:** medium (false-passing test; the start dies on a truthy non-map body).
- **Changed surface:** `seed_contacts_usecase.py:36-39` — the `isinstance(existing, dict)` branch.
- **Impacted site:** the same `execute`, reached from `control.start` through
  `SeedContactsCommand` (`start_factory_usecase.py:150`).
- **Existing test evidence:** `test_seed_contacts_usecase.py:158-175` passes `may_message: []`. That value
  is falsy, so `current.get("may_message") or {}` gives the same `{}` and the branch body never matters.
- **Missing verification:** a **truthy** non-map body, for example `{"may_message": "po"}` or
  `{"may_message": ["po"]}`.
- **Demonstration:** `if not isinstance(existing, dict): existing = {}` replaced by
  `existing = current.get("may_message") or {}` — all 8 tests pass. A `"may_message": "po"` file then
  reaches `second.items()` and raises `AttributeError` inside `start`, the `CF999` failure the guard
  exists to stop.
- **Consequence:** the guard can be deleted and the suite stays green, then a hand-edited court refuses to
  start.
- **Disposition:** `patch` — add `test_should_seed_every_role_when_the_may_message_body_is_a_string` with
  `may_message: "po"`.

### 3. `TC-8.1-01` pane regex fails on a correct court

- **Severity:** medium (false FAIL on a correct product, so the case proves nothing).
- **Changed surface:** `tests/uat/testcases/TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md:116`.
- **Impacted site:** `no-missing-report` at `:138`, which gates the Then at `:150-151`.
- **Existing test evidence:** no test runs this regex; the case text is the whole check.
- **Missing verification:** a regex that survives a present-report sentence and that catches the wording a
  real report uses.
- **Demonstration:** with the shipped pattern, `grep -Ein` on sample pane lines hits
  `nothing missing, contacts.json is present` and `No contacts were changed this turn.` — both are correct
  reports — and misses `could not find the contacts file`. The first hit comes from the
  `(missing|absent|…)…contacts` alternative, which has no negation guard; the second from the
  `no (\.factory/)?contacts` alternative under `-i`.
- **Consequence:** a green court reports FAIL, and the operator learns to ignore the check.
- **Disposition:** `patch` — drop the bare `no contacts` alternative, require a failure word that is not
  preceded by `no`/`nothing`/`not` within the window, add `could not find`, and put both sample lines in
  the case's own `tc-8101-missing-hits.txt` note so a reader can judge a hit.

### 4. The empty list a DM chose has no test

- **Severity:** low (behavior correct today; only a later edit can break it unseen).
- **Changed surface:** `seed_contacts_usecase.py:43` with `_is_id_list` accepting `[]`, which is
  triage-8-1-r1's EC3 decision: "An empty list is a list the DM chose".
- **Impacted site:** the second `start` after `celestia contacts set` empties a list.
- **Existing test evidence:** `test_should_write_no_change…:86-105` and
  `test_should_keep_a_delivery_manager_list…:59-83` use non-empty lists only.
- **Missing verification:** a case with `{"po": []}` that starts again and asserts `po` stays `[]` and
  `replaced == []`.
- **Demonstration:** `if not isinstance(value, list | tuple) or not value: return False` added to
  `_is_id_list` — 116 talk and control tests pass, and the runner would top up a list the DM emptied.
- **Consequence:** none today. A future "skip empty lists" edit silently overwrites the DM's choice, and
  nothing reports it.
- **Disposition:** `patch` — one use-case case, in the same shape as the no-change test.

### 5. The pane capture still reads 200 lines

- **Severity:** low (a report that scrolled out passes the check).
- **Changed surface:** `TC-8.1-01:108` — `capture-pane -p -S -200`. Round 1 asked for `-S -`.
- **Impacted site:** `tc-8101-missing-hits.txt` and the `no-missing-report` check.
- **Existing test evidence:** none; the capture is the observation.
- **Missing verification:** the whole scrollback.
- **Demonstration:** a first turn whose text is longer than 200 lines plus the visible screen puts an early
  "contacts file is missing" line outside the capture, and the count stays `0`.
- **Consequence:** AC 2's second half reads green on a run that did report the file missing.
- **Disposition:** `patch` — `-S -`, as round 1 asked.

### 6. The skill test pins one wording, and no test sends a message

- **Severity:** low.
- **Changed surface:** `skills/factory-*/SKILL.md:10`, pinned by
  `runtime/celestia/shared/files/repositories/test_skill_sendmessage_names.py:37-47`.
- **Impacted site:** every Agent's boot text.
- **Existing test evidence:** the test is a source-text check, which this lens does not count as behavior
  verification. It does fail on the old sentence (mutation above).
- **Missing verification:** (a) any wording but the exact phrase
  `the name `.factory/contacts.json` lists` is allowed — adding
  ``SendMessage` takes a display name only: use the names `.factory/contacts.json` lists.` beside the
  correct sentence leaves 8 tests passing; (b) no test sends a message to a display name, so nothing
  observes that an Agent can reach a contact.
- **Demonstration:** the reworded contradiction above passes; the file the seed writes holds fixed ids
  (`contacts_seed.py:11`), so an Agent that follows that sentence reaches nobody.
- **Consequence:** the conflict round 1 named can come back in a different wording.
- **Disposition:** `defer` — prose has no runtime check, and the `SendMessage` path belongs to Story 8.3;
  the DM-pane message send is the case that would observe it.

### 7. The spec still credits the e2e start test with AC 2

- **Severity:** low.
- **Changed surface:** `.ai-aftifacts/implementation-artifacts/spec-8-1-contacts-seed.md:236` (AC 2 row).
- **Impacted site:** the AC-to-test table a reader trusts.
- **Existing test evidence:** that row's assertion is `target.snapshot("contacts.json")` contents, which is
  AC 1's artifact. AC 2's "an Agent finds its entry" is proved by
  `test_should_hold_its_own_entry_its_contacts…` and by `TC-8.1-01`'s panes.
- **Missing verification:** none in code; the table is wrong.
- **Demonstration:** P8 moved the AC 4 row only; the AC 2 row claims the same contents assertion.
- **Consequence:** a reader counts the e2e start test twice as AC 2 evidence.
- **Disposition:** `patch` — move the row to AC 1, or name the use-case test that owns AC 2.

## Checked and clean

- **The three `session.started` reads and every other record field.** `kind`, `time`, `agent_id`,
  `window_id` (`Session`, `runtime/celestia/shared/domain/entities/session.py:17-31`), `status` (`idle` is a
  `SessionStatus` value), `may_message`, `updated_by`, and `code` (`runtime/celestia/utils/response.py:38-45`)
  all exist. No `["at"]` read anywhere in `tests/uat/testcases/`.
- **The rest of the C1 fix.** `agents/<id>/sessions.jsonl` is the current record path
  (`tests/e2e/factory_scratch.py:354-362`), and the `time` value parses with the `.replace("Z", "+00:00")`
  form.
- **`TC-8.1-02`'s command contract.** `celestia contacts set --request-id uat:8.1:1 --contacts '{…}'` matches
  `agent_command_catalog.py:479-515`: `request_id` is 8-128 chars of the allowed set, `--contacts` is parsed
  as JSON (`agent_command.py:115-119`), `updated_by` is the caller id (`set_contacts_usecase.py:53`), and
  the whole map is replaced, so `before["may_message"] == {"delivery-manager": dm}` can hold.
- **`TC-8.1-03`'s commit contract.** The subject is `state: <iso>`
  (`commit_state_usecase.py:55`), so `commit-subject` can pass.
- **The `deepcopy` change costs nothing.** The no-change path is the only one the equality protects, and
  `replaced == []` still covers a rewrite.

Commands run in `/tmp/verify-gap-8-1-r2/`: full `pytest` 5873 passed; the talk, control and skill subsets
after each mutation; `tests/e2e/test_factory_lifecycle.py -k start_and_report` (1 passed, 14.6 s) and the
order mutation (1 failed at `:80`); a scratch `git` repo for the TC-8.1-03 wait. Working tree of the real
repo unchanged (`git status`: untracked reports only). No VM. Nothing left running.
