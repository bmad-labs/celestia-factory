# Review 9.22 — Verification gap, round 2

Lens: can each round-2 fix regress with the suite green?

- Range: `b961fdbf...c2081154` (`c2081154`). Read at `c2081154` in an own copy at
  `$TMPDIR/celestia-review-gap-9-22-r2/tree` (`git archive c2081154`). Mutants ran only in that copy and
  were reverted with `git checkout --` after each run.
- Baseline: 204 passed over the four touched test files.
- Restore check: the eight changed product and test files hash to their `c2081154` blobs after every
  mutant (table at the end).
- No UAT, no VM, no planning edit, no edit outside the copy.
- No high, 4 medium, 1 low.

**Verdict: FAIL.** Each reverted fix turns one test red. But four medium gaps stay: two tests pass a
coarser key, and the existing-PR assign has no negative or PO case. One 48-bit digest collision exists
and no test covers it (low).

## Round-2 fix verification

| # | Fix | Mutation (revert) | Result | Red test |
| --- | --- | --- | --- | --- |
| 1 | Safe notice key | `_ring_sender` builds `f"runner:dm-recipient:{sender}:{request.session_id}:{request.to}"` | 3 failed, 21 passed | `test_should_write_one_notice_when_to_cannot_be_a_request_id` [`test_record_sent_message_usecase.py:375`] — ids `with-space`, `leading-space`, `too-long` |
| 2 | Safe key pattern | `fullmatch` → `match` at `record_sent_message_usecase.py:168` | 1 failed, 23 passed | same test, id `with-space` |
| 3 | `"-"` no-match | drop `(plain and …)` at `display_names.py:72` | 1 failed, 41 passed | `test_should_answer_none_when_the_address_is_only_dashes` [`test_display_names.py:256`] |
| 4 | Late ring number | `_ring_late` calls `_ring(…)` without `pr=proof.number` at `read_build_result_usecase.py:649` | 1 failed, 5 passed | `test_should_name_the_proved_pr_when_a_record_written_before_the_field_is_rung_late` [`test_read_build_result_usecase.py:1287`] |
| 5 | Existing-PR assign | remove the `if request.kind == BLUEPRINT: assign(…)` block at `open_pr_usecase.py:102-105` | 1 failed, 54 passed | `test_should_assign_the_user_when_a_blueprint_pr_already_exists` [`test_open_pr_usecase.py:271`] |

The four fixes are pinned against a full revert. The mutants below are the same fixes, one step subtler.

## Findings

### The digest branch is not proven per address, so a constant digest keeps every test green

- **Changed surface:** `_notice_key`, `runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:170`:
  the digest input is `request.to`.
- **Untested branch:** the digest key is stable but not proven unique per address.
- **Existing test evidence:** `test_should_write_one_notice_when_to_cannot_be_a_request_id`
  (`test_record_sent_message_usecase.py:375-390`) sends **one** address twice. The per-address test
  `test_should_ring_the_sender_for_each_lost_address_when_one_session_sends_two` (`:352-372`) sends
  `"Sucrose"` and `"a1f1fd86d406e0b51"`; both match `REQUEST_ID_SAFE` and stay on the raw branch.
- **Missing verification:** two **distinct unsafe** addresses in one session must write two notices and
  two wakes.
- **Demonstration:** replace the digest input with `b"constant"` at `:170`. All 24 tests pass. A second
  lost address such as `"Domain 1 App Validator"` then hits the first notice's request id; the store
  returns the first record and `_ring_sender:157-158` returns before the wake. The second message is
  silent.
- **Consequence:** the r1 finding (a coarser key leaves the second lost message silent) is closed only
  on the raw branch. The digest branch, which is the branch this fix added, has no address-scoped test.
- **Disposition:** `patch` — in `:352`, make both addresses unsafe (e.g. `"Sucrose "` and
  `"a1f1fd86d406e0b51 "`) or add one sibling test asserting two items and two wakes. The constant-digest
  mutant then fails.

### The notice key's session component has no test, so a dropped `session_id` keeps every test green

- **Changed surface:** `_notice_key`, `record_sent_message_usecase.py:167`:
  `head = f"runner:dm-recipient:{sender}:{request.session_id}:"`.
- **Untested branch:** the session scoping of the key.
- **Existing test evidence:** every notice test uses the module `SESSION` constant
  (`test_record_sent_message_usecase.py:83`); no test varies `session_id`. `:352-372` varies the address
  only. r1 finding 1 named both halves; round 2 pins the address half only.
- **Missing verification:** the same lost address in a new `session_id` must write a new notice.
- **Demonstration:** set `head = f"runner:dm-recipient:{sender}:"` (drop the session). All 24 tests pass.
  A restarted session (new `session_id`, same `agent_id`) that loses the same address is deduped against
  the old session's notice and gets no wake.
- **Consequence:** a sender that restarts and resends to the same bad address hears nothing; only the
  first session's notice exists.
- **Disposition:** `patch` — add a second call with `_request(session_id="<other uuid>", to=…)` and assert
  two items. It fits the existing `:352` test.

### The existing-PR assign is keyed on kind but tested only for the Architect

- **Changed surface:** `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:102-105`:
  `if request.kind == BLUEPRINT: assign(existing.number, …)`.
- **Untested branch:** the kind guard on the retry path for a PO.
- **Existing test evidence:** `test_should_assign_the_user_when_a_blueprint_pr_already_exists`
  (`test_open_pr_usecase.py:271-292`) uses `_target(…, role="architect")` and `_request(ARCHITECT, …)`.
  The PO Blueprint test at `:206` covers the **open** path only; no PO test reaches the existing-PR path.
- **Missing verification:** a PO's retried Blueprint open must assign the User.
- **Demonstration:** change the guard to `request.role.value == "architect"`. All 55 tests pass. A PO
  retry then returns the existing PR with no assign — AC 3 says "opened by any Role".
- **Consequence:** the exact N7 retry, from the PO, stays `assignees=[]` while the suite is green. This
  is r1 finding 2 on the path round 2 added.
- **Disposition:** `patch` — add `test_should_assign_the_user_when_the_po_retries_a_blueprint_pr_open`
  with `_target(…, role="po")` and an existing PR. The Role mutant then fails.

### The existing-PR assign has no negative case, so it can assign the User to every kind

- **Changed surface:** same guard, `open_pr_usecase.py:102-105`.
- **Untested branch:** the guard's false side on the existing-PR path.
- **Existing test evidence:** `test_should_return_the_open_pr_and_write_nothing_when_the_lookup_finds_it`
  (`test_open_pr_usecase.py:256-268`) uses `kind="plan"` and asserts `lookups` and `pulled`, never
  `github.assigned`. `test_should_open_no_second_draft_pr_when_the_first_one_exists` (`:288`) also omits
  it.
- **Missing verification:** an existing plan (or story, or proposal) PR must not be assigned to the User.
- **Demonstration:** remove the `if request.kind == BLUEPRINT:` line and call `assign` unconditionally.
  All 55 tests pass. Every retried non-Blueprint open adds the User as assignee.
- **Consequence:** the User is assigned to plan and story PRs on any retry, which the AC does not ask for
  and the plan path does not expect.
- **Disposition:** `patch` — add `assert github.assigned == []` to `:256`, or a story-kind retry test.
  The unconditional mutant then fails.

### A 48-bit digest collision is reachable, and no test covers it

- **Changed surface:** `record_sent_message_usecase.py:170`: `sha256(address)[:12]` = 48 bits.
- **Untested branch:** two distinct unsafe addresses with the same 12 hex.
- **Existing test evidence:** no test sends two distinct unsafe addresses in one session. The digest test
  (`:375`) sends one address twice; the per-address test (`:352`) sends two safe addresses.
- **Demonstration:** `sha256("collision 10054453")[:12] == sha256("collision 49390026")[:12] ==
  34c4d9d16154` (verified with `hashlib`; found by birthday search). A probe test in the copy — send both
  in one session, expect two notices — fails today: one item is written, and the second `append` returns
  the first record. The probe was removed after the run.
- **Consequence:** two lost addresses that collide share one notice; the second wake is skipped. A
  birthday search needs about 2^24 addresses, so this is not a plausible typed value. No test catches
  it; a fixed-pair test would fail today.
- **Disposition:** `defer` — record the 48-bit collision risk, or widen the digest to 16 hex. If the
  contract must hold for every address, add the fixed pair as a test; it fails on 12 hex.

## Other findings

- `isinstance(named, int)` at `read_build_result_usecase.py:804` still accepts `True` as a PR number. The
  schema rejects a bool at write time, so no code path reaches it. Pre-existing from r1; not filed as a
  gap.

## Mutants

| # | File:line | Mutation | Result | Killing test |
| --- | --- | --- | --- | --- |
| 1 | `record_sent_message_usecase.py:150` | raw address in `_ring_sender` | 3 failed, 21 passed | `test_should_write_one_notice_when_to_cannot_be_a_request_id` (3 ids) |
| 2 | `record_sent_message_usecase.py:168` | `fullmatch` → `match` | 1 failed, 23 passed | same, `with-space` |
| 3 | `record_sent_message_usecase.py:170` | digest ignores the address | 24 passed | **none — finding 1** |
| 4 | `record_sent_message_usecase.py:167` | drop `request.session_id` from `head` | 24 passed | **none — finding 2** |
| 5 | `display_names.py:72` | drop the `plain and` guard | 1 failed, 41 passed | `test_should_answer_none_when_the_address_is_only_dashes` |
| 6 | `read_build_result_usecase.py:649` | drop `pr=proof.number` | 1 failed, 5 passed | `test_should_name_the_proved_pr_…_rung_late` |
| 7 | `open_pr_usecase.py:102-105` | remove the existing-PR assign | 1 failed, 54 passed | `test_should_assign_the_user_when_a_blueprint_pr_already_exists` |
| 8 | `open_pr_usecase.py:102` | guard → `request.role.value == "architect"` | 55 passed | **none — finding 3** |
| 9 | `open_pr_usecase.py:102` | remove the kind guard (assign every kind) | 55 passed | **none — finding 4** |
| 10 | `record_sent_message_usecase.py:170` | fixed colliding pair sent in one session (probe test in copy) | probe 1 failed | **none in suite — finding 5** |

## Restore check

After the last mutant, `git status --porcelain` in the copy is empty, and each file hashes equal to
`c2081154`:

| File | Blob |
| --- | --- |
| `modules/observing/usecases/record_sent_message_usecase.py` | `45797e94` |
| `shared/domain/rules/display_names.py` | `d1222db1` |
| `modules/delivery/usecases/read_build_result_usecase.py` | `0a965d16` |
| `modules/github_writes/usecases/open_pr_usecase.py` | `f0daf78c` |
| `modules/observing/usecases/test_record_sent_message_usecase.py` | `ce9cc6d6` |
| `shared/domain/rules/test_display_names.py` | `aa380c55` |
| `modules/delivery/usecases/test_read_build_result_usecase.py` | `623b6d95` |
| `modules/github_writes/usecases/test_open_pr_usecase.py` | `5192970c` |

## Counts

| Severity | Count |
| --- | --- |
| High | 0 |
| Medium | 4 |
| Low | 1 |
