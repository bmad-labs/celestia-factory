# Blind Hunter review — Story 8.1 contacts seed, round 2

Lens: Blind Hunter (`bmad-code-review`), fresh session. Target `git diff 6efd811..37cc425`; context
`06d22e1..37cc425`. Branch `feat/8-1-contacts-seed`. I read the code, not the reports.

Method: read the fix diff; then the subject code (`seed_contacts_usecase.py`, `contacts_seed.py`,
`json_snapshot_repository.py`, `contacts.schema.json`, `term-set.schema.json`, `load_config.py`,
`display_names.py`, `launch_session_handler.py`, `dispatch_story_usecase.py`,
`execute_request_usecase.py`, the seven Role skills, `tests/e2e/test_factory_lifecycle.py`,
`tests/e2e/factory_scratch.py`, `record.py`); then I reproduced each guard branch in a REPL.

Verified while reviewing (evidence, not a claim of a report):

- `pytest` on the touched suites (talk, `test_contacts_seed.py`, `test_start_factory_usecase.py`,
  `test_skill_sendmessage_names.py`) — **127 passed in 19.97s**.
- `pytest tests/e2e/test_factory_lifecycle.py -k start_and_report` — **1 passed in 15.20s**.
- `ruff format --check` — `1131 files already formatted`; `ruff check` — `All checks passed!`.
- `_is_id_list` matrix: `tuple` True, `dict` False, `str` False, `int` False, `["po"]` True,
  `["po","po"]` True, `["Nahida"]` True, `[]` True, `["po",5]` False, `[["po"]]` False.
- `TermSet.display_name("lab-1-dev")` answers `Domain 1 Dev Agent`; `("po")` answers `Nahida`.
- A top-up with a DM's `lab-1-dev` entry deletes it (reproduced below, finding 4).
- A `po` list of display names with duplicates survives unchanged (reproduced, finding 3).

Count: **0 high, 4 medium, 3 low.**

## Answers to the four focus questions

| # | Question | Answer |
| --- | --- | --- |
| 1 | Does `_is_id_list` accept a tuple? | **Yes** (`isinstance(value, list \| tuple)`, `:53`). Harmless: JSON never yields a tuple, and `_document` normalizes with `list(members)` (`:63`), so nothing tuple-shaped reaches the file. The real gap is the opposite: it checks the *type* of the members, never that they are **ids** (finding 3) |
| 1b | Does it reject a dict value? | **Yes.** `_is_id_list({"po": "architect"})` is `False`, so the Role is seeded and the start goes on. Correct |
| 1c | Does it leave a bad value in place for a Role that is already seeded? | **No for a shared Role** — every shared Role is in `seeded`, so a bad value lands in `missing` and is rewritten. **Yes for a Role the seed does not own** (a `lab-*` entry): `missing` is keyed on `seeded` only, so with all five shared lists present the bad Lab value stays, and it is **deleted** as soon as any other Role triggers a write (finding 4) |
| 2 | Is the rewritten skill sentence true for an Agent that reads the Term Set at Boot step 4, and does it still say what to pass to `SendMessage`? | **True for the five shared Agents, false for the two Lab Agents.** A Dev's and a Validator's name is generated per Lab and stored in `lab.created` (`execute_request_usecase.py:1575-1576`), and that name is what the launch uses (`dispatch_story_usecase.py:309`); `display_names.py:1-5` names `labs.jsonl` as their one source. The Term Set only holds a fallback, `Domain 1 Dev Agent` (measured). The sentence does still say what to pass: "takes a display name only, never a fixed id" |
| 3 | Can the e2e mtime assertion pass when the file is written after the first turn? | **No.** `JsonSnapshotRepository.replace` writes a new temp file, so a write after the earliest `session.started` gives `contacts_mtime > min(started_times)` and the assert fails. `records(agent_id)[0]` is the `session.started` record (line 65 pins it to one record), and `time` is `…Z` with milliseconds (`record.py:29`), which Python 3.14 `fromisoformat` parses as aware, so no time-zone skew. The residual defect is the reverse: the check is **stricter** than AC 1 (finding 6) |
| 4 | Would a reword that keeps the same mistake pass the new skill-text test? | **Yes.** The test forbids one exact 46-character phrase and requires one exact phrase. This sentence passes both and keeps the mistake: "`.factory/contacts.json` lists fixed ids; use the name that file lists." (finding 2) |

## Findings

| # | Sev | File:line | Code | Fix |
| --- | --- | --- | --- | --- |
| 1 | medium | `skills/factory-dev/SKILL.md:10`, `skills/factory-validator/SKILL.md:10` | ```SendMessage` takes a display name only, never a fixed id: `.factory/contacts.json` lists fixed ids, and the display name for one comes from the active Term Set that Boot step 4 tells you to read.``` | Say the two classes apart. For the five shared Roles the Term Set is right; for a Lab Role the name is the one its Lab's `lab.created` record holds: `dev_name` / `validator_name` (`execute_request_usecase.py:1575-1576`), read with `celestia records tail --record lab.created --n 1` (in both command lists). Today a Dev that follows the Term Set addresses `Domain 1 Dev Agent`, a name no session has, while its real name is the DM's generated one — `display_names.py:1-5` states that rule and the skill now contradicts it |
| 2 | medium | `runtime/celestia/shared/files/repositories/test_skill_sendmessage_names.py:45-46` | ```assert claims == dict.fromkeys(ROLES, False)``` / ```assert all("`.factory/contacts.json` lists fixed ids" in text for text in prose.values())``` | Test the shape, not one string. Also forbid the file as the *source of the name*: `assert not re.search(r"use the name[^.]{0,60}contacts\.json", text)` and `assert "the name that file lists" not in text`, and require the permitted source per Role class (`Term Set` for the five, `lab.created` for dev/validator). A paraphrase of the mistake passes all three assertions today |
| 3 | medium | `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:51-55` | ```return all(isinstance(member, str) for member in value)``` | Check the content, not only the type: a member must be a fixed id (`Role` value or `LAB_AGENT.fullmatch`, as `display_names._is_agent` does, `display_names.py:40-42`), and duplicates must be dropped — `contacts.schema.json` requires `items: agentId` and `uniqueItems: true`. Measured: `{"po": ["Nahida","Nahida"]}` is kept whole and the seed answers `None`, so a hand edit that writes display names — exactly the confusion AD-3 and FR-37 warn about — is never repaired, and the file stays schema-invalid. The same guard keeps a non-agent key: `{"bogus": ["po"]}` survives a top-up |
| 4 | medium | `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py:43` | ```kept = {role: members for role, members in existing.items() if _is_id_list(members)}``` | Do not filter keys the seed does not own: `if role not in seeded or _is_id_list(members)`. Reproduced: `{"po": ["architect"], "lab-1-dev": "po", "lab-2-validator": ["po"]}` plus four missing shared Roles writes back without `lab-1-dev` — the DM's Lab entry is deleted by a runner seed that has no list to add for it. The same file keeps the bad value when nothing else is missing, so one hand edit has two outcomes depending on an unrelated Role. AD-3: the seed "adds only the Roles that are missing" |
| 5 | low | `skills/factory-*/SKILL.md:10` (all seven) | ```...comes from the active Term Set that Boot step 4 tells you to read.``` | Name the file. Boot step 4 (`skills/factory-po/SKILL.md:23-24`) says "the display names of the active Term Set" and gives no path; the file is `.factory-runtime/config/term-sets/<active_term_set>.toml`, and `<active_term_set>` is read from `factory.toml` (`load_config.py:150`). The fix made that step the only route to the name, so its vagueness is now load-bearing |
| 6 | low | `tests/e2e/test_factory_lifecycle.py:76-80` | ```assert contacts_mtime <= min(started_times)``` | Say what the check proves, or widen it. It measures "not later than the earliest `session.started`", a launch record, while AC 1 names the first **turn**; a seed that runs after the launch records but before the turn is compliant and fails. One line in the comment, or a turn marker (`records` already carries the Agent's first turn in a later run), closes the gap |
| 7 | low | `.ai-aftifacts/implementation-artifacts/spec-8-1-contacts-seed.md:272`, `:278-279`, `:181`, `:187` | ```then `stat -f '%m' "$GATE/state/.factory/contacts.json"` and each agent's first `session.started` `at```` | Re-state the case as it now is: the mtime of `$STATE/.factory/contacts.json` (not the `cp` copy) against the `time` field, and the widened fail list ("missing, absent, no such file, cannot find, not found"), since `:278-279` still says one two-word grep. Same drift in the embedded code: `:181` and `:187` still show the pre-fix comment and `_document(existing \| missing, …)` |

## Notes on the hints that found nothing

- **The fixed `count(...) == 1`** (`test_start_factory_usecase.py:207`) is sound: placed after `index`, it
  still fails a double send, and the suite passes.
- **`deepcopy` equality** (`test_seed_contacts_usecase.py:97-105`) is stronger than the old identity
  check, not weaker: `FakeSnapshots.read` returns the stored dict itself, so an in-place mutation of the
  stored document breaks the equality. Verified by reading `fakes.py:41-52`.
- **`contacts_seed.py:6-10`** is now true: `term-set.schema.json:24-34` requires all nine names, the five
  shared ids among them, and `load_config.py:152` validates before the seed runs. `:23-33` in the
  docstring is one line above the `required` block; not worth a change.
- **`seed_contacts_usecase.py:36-38`** narrows its claim correctly: a non-object body does raise
  `ValueError` in `json_snapshot_repository.py:42-47`, before the branch.
- **The new `{"may_message": []}` case** (`test_seed_contacts_usecase.py:158-174`) covers the branch the
  comment now describes. No finding.
- **The widened pane regex** (`TC-8.1-01:116-119`) reads correctly: `-i` makes `[^a-z]` exclude capitals
  too, the hits file is written even when empty (`|| true` before `wc -l`), and the count still lands in
  `-missing-count.txt` where `checks.py` reads it.
- **`tuples` in the guard** and **the `list | tuple` union type**: no product effect (focus answer 1).
- **`_document` still duplicated with `set_contacts_usecase.py:49-56`**: pre-existing, triaged BH11. Not
  reopened.
