# Blind Hunter — Round 3, Story 9.1

- Lens: Blind Hunter only. No other lens applied.
- Object: `git diff aae3160b..e1f181a7` on `feat/9-1-stop-notice-session`; context `git diff 592cef8b..e1f181a7`.
- Story: `epics.md:2218-2244` (FR-36, NFR-4; AD-1, AD-10, D17; RD-4). Spec:
  `.ai-aftifacts/implementation-artifacts/spec-9-1-a-stop-notice-ends-with-its-session.md` at `e1f181a7`.
- Model deepseek-v4.1-flash, effort high. Session `review-blind-hunter-r3-s9-1`.
- Mode: read only. This report is the only file written. No source edit.

## What I checked

- Read both diffs and the four round-2 reports. Read the shipped code, not the report's description of it.
- Ran the touched modules: **355 passed** (control, guarding, `test_holdout_path.py`).
- Probed the five focus areas against the shipped code with real `JsonlRecordRepository`:
  tear shapes (kind kept, kind cut, id only, torn `lab.created`, torn multi-byte, envelope-incomplete),
  the `sessions:<agent>` row over three starts, a live Validator with a missing worktree, and a torn line
  beside a whole open Lab.
- Round-2 rows **confirmed fixed and not re-reported**: the byte-safe torn read (bytes + `json.loads` on
  bytes now matches the store, verified on all tear shapes); the per-Lab refusal and lock isolation
  (`except FactoryError` now continues, verified by the two shipped tests); the no-registry live/lock
  check (`session_id` is checked before `relaunch_command`, verified by the two shipped tests); the
  damaged sessions log (`sessions:<agent>` opens and the Validator starts fresh); the closed-Lab clearing
  of `lab-worktree`/`lab-launch`; `:(attr:exclude)`; the nested-shell exclude; `is_repository`.
- Not verified: a live court. The UAT is still NOT RUN, as the spec states.

## Findings

| # | Severity | File:line | One line |
| --- | --- | --- | --- |
| 1 | medium | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:356` | `all_unsafe` launches **no** Validator on the common tear that cuts the line before `kind`, while the spec says the readable Labs are started and AC-4 makes no exception |
| 2 | medium | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:457` | The new `sessions:<agent>` row is never closed on the live/registered path nor for a closed Lab, so the "fix the file, then start again" instruction outlives the fault |
| 3 | low | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:387` | The live/lock path clears `lab-worktree:<lab>` without checking the worktree, so a still-broken folder loses its row |
| 4 | low | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:360` | The `labs` message counts Labs it did not start ("only the 1 Lab(s) read whole were started" with zero launches) |
| 5 | low | `runtime/celestia/shared/domain/rules/holdout_path.py:57` | Git's other exclude magic `:^` is not stripped, so a legitimate exclusion is denied `CF203` with an alert and a `holdout_read` mark |

Counts: **0 high, 2 medium, 3 low.**

### 1. MEDIUM — one unreadable `kind` disables every Lab Validator, and the spec promises otherwise

`start_factory_usecase.py:343-364`

```python
        torn, unsafe, all_unsafe = self._labs_damage()
...
            launchable = [] if all_unsafe else [lab for lab in open_labs if lab not in unsafe]
            detail = (
                "no App Validator was launched, because no Lab's state could be trusted"
                if not launchable
                else f"only the {len(launchable)} Lab(s) read whole were started"
            )
```

`_note_torn_line` (`:496-507`) answers `True`, which sets `all_unsafe`, whenever the torn text holds no
`"kind":"lab.(created|destroyed)"`. `record.to_dict` writes `id`, `time`, `agent` **before** `kind`, so a
crash that truncates the append before that point loses the kind. Measured with the shipped code and one
whole `lab.created` line beside a tail cut after `"agent":"run`:

```text
D launches: [] | labs row: labs.jsonl holds a line that does not read, so no App Validator was launched,
because no Lab's state could be trusted.
```

The safe rule is sound — an unclassified torn line could be that Lab's `lab.destroyed` — but the shipped
text and the spec do not say it. The spec (`spec-9.1-a-stop-notice-ends-with-its-session.md:72`) says

```text
a torn line opens it too, launches only Labs whose records read whole
```

and AC-4 (`epics.md:2236-2239`) says an open Lab whose Validator has no live session comes back, with no
torn-file exception. The new UAT scenario writes `{"kind":"lab.created"` (kind kept, so `unsafe` stays
empty) and cannot see this shape, and no unit test covers a tear before `kind` with a whole Lab beside it
(`test_should_treat_a_torn_multi_byte_line_as_torn_instead_of_crashing` has no whole Lab to lose).

Smallest fix: either state the rule the code implements — the spec bullet and the message say a torn line
whose kind cannot be read launches no Validator — or, if AC-4 must hold over a damaged file, capture it
as an open design question instead of leaving the spec sentence false. Add one test: whole `lab-1` line
plus a kind-less torn tail, asserting the launch the chosen rule promises.

### 2. MEDIUM — the `sessions:<agent>` row outlives its fault, exactly as the lab rows did before round 2

`start_factory_usecase.py:457` (removal) and `:385-387` (the only call site's condition)

```python
        self._health.remove(problem)
```

```python
                session_id = session.session_id if session is not None else self._last_session_id(agent_id)
                if session_id and (session_id in live or self._lock_held(agent_id, session_id)):
                    self._clear_lab_problems(lab)
```

`_last_session_id` is the only place the `sessions:<agent>` row is opened **and** the only place it is
removed. When a registry entry exists — which the fresh launch from the damaged-log start itself writes —
the row is never probed again. Measured, two starts sharing one home:

```text
A1 rows after damaged start: ['sessions:lab-1-validator']
A2 rows after clean log + live validator: ['sessions:lab-1-validator']
```

A2 has the log repaired (`_sessions_damaged` would answer `False`) and a live registered Validator, so
the row is false while it stays visible. `_clear_lab_problems` (`:419-421`) and `_closed_labs` (`:423-429`)
clear only the two `lab-*` keys, so a destroyed Lab keeps its sessions row too:

```text
B1: ['sessions:lab-1-validator']
B2 after destroy: ['sessions:lab-1-validator']
```

The row is archived only by `ArchiveStaleHealthUseCase` after `HEALTH_PROBLEM_TTL_HOURS` 24 h
(`constants/limits.py:15`), so the User follows "Fix the file, then run `celestia start` again" and the
message survives the start that fixed it. `HealthProblemRepository.add` keeps the first `since`
(`json_health_problem_repository.py:40-43`), so the age is not reset either.

Smallest fix: probe the sessions log and `remove` its row on the live/registered path (the cheap check is
`self._sessions_damaged(path)`), and add `SESSIONS_PROBLEM.format(agent=f"{lab}-validator")` to
`_clear_lab_problems` so a closed Lab clears it with the other two.

### 3. LOW — the live path clears a worktree row it never re-checked

`start_factory_usecase.py:386-388` and `:419-421`

```python
                if session_id and (session_id in live or self._lock_held(agent_id, session_id)):
                    self._clear_lab_problems(lab)
                    continue
```

```python
    def _clear_lab_problems(self, lab: str) -> None:
        self._health.remove(LAB_WORKTREE_PROBLEM.format(lab=lab))
        self._health.remove(LAB_LAUNCH_PROBLEM.format(lab=lab))
```

Round-2 finding 3 asked for the row to be removed before the live `continue`; this does that without the
condition that makes the removal true — that `work/<lab>/validator` is a worktree again. The row's own
remedy is "Restore the Lab worktree". Measured with the folder present but holding no `.git`:

```text
C live + no .git rows: [] | .git exists: False
```

So a live Validator whose folder was deleted (the round-1 trigger was `rm -rf work/lab-1`) or emptied
loses the only health row that named the fault, and no later start re-opens it while that session lives.

Smallest fix: on the live/lock path, call `_clear_lab_problems(lab)` only when
`self._git.is_repository(self._home.work / lab / "validator")`; otherwise keep the row.

### 4. LOW — the `labs` message counts a launch that did not happen

`start_factory_usecase.py:356-360`

```python
            launchable = [] if all_unsafe else [lab for lab in open_labs if lab not in unsafe]
```

`launchable` is the Labs the loop is *allowed* to visit, not the Labs it started; the loop can still skip
every one of them for a worktree or a refusal. Measured, one torn `lab.created` beside a Lab whose folder
is not a worktree:

```text
launches: []
labs message: labs.jsonl holds a line that does not read, so only the 1 Lab(s) read whole were started.
```

The same branch also says "no Lab's state could be trusted" when no Lab is open at all. The message is
the only thing `celestia status` shows, so it must describe what happened.

Smallest fix: read `len(running)` before and after the loop and word the message from that count (or name
the Labs it skipped), and use a separate sentence when `open_labs` is empty.

### 5. LOW — `:^` is an exclude pathspec too, and the rewritten rule does not know it

`holdout_path.py:53-60`

```python
    if word.startswith(":!"):
        return True
```

Git's own pathspec syntax lists exclude magic as `:!` **or** `:^`; both drop the path. Verified on a
scratch repo:

```text
--- :! ---  a/keep.md
--- :^ ---  a/keep.md
```

A command that uses `:^` therefore keeps the holdout word and is denied `CF203` with a `guard.alert` and a
`holdout_read` mark, which AC-5 forbids for an exclude pathspec. The old regex missed it too; the function
was rewritten in this diff and the new nested-shell recursion spreads the same miss into the inner word.

Smallest fix: `if word.startswith((":!", ":^")):` and one row in `test_holdout_path.py`.

## What the fixes break, in one list

- **Byte-safe read**: nothing found. Reading bytes and parsing each line with `json.loads(bytes)` now
  matches `_read_records` on BOM, multi-byte tear and CRLF. The probe agreed on all five tear shapes.
- **Per-Lab isolation**: nothing aborts any more, but the swallow also took the worktree row with it
  (finding 3) and made the `labs` count a guess (finding 4).
- **Damaged-log health**: the row is opened correctly, but its clearing is tied to a branch that a live
  Validator never takes and a destroyed Lab never reaches (finding 2).
- **No-registry live/lock check**: correct; no finding. A live or locked log-derived id is skipped, and a
  lock that cannot be read is one per-Lab row, not a start refusal.
- **Stale row clearing**: fixed for `lab-worktree`/`lab-launch` and for a closed Lab, but over-clears on
  the live path (finding 3) and does not cover the row this round added (finding 2).
- **Torn-line triage**: `all_unsafe` is the one new rule that changes the AC-4 outcome, and the spec and
  the message still describe the older, weaker rule (finding 1).

## What a wrong implementation could still pass

- Set `all_unsafe = False` always: the kind-less tear test stays green (it only asserts no launch and the
  row), and no test has a whole Lab beside a kind-less tear (finding 1).
- Delete the `_health.remove(problem)` at `:457`: the damaged-log test asserts present, not later absent;
  green (finding 2).
- Drop the `sessions:` key from `_clear_lab_problems`: no test opens one beside a closed Lab (finding 2).
- Clear `lab-worktree` before the live `continue` unconditionally: the shipped
  `test_should_keep_a_live_app_validator_when_the_lab_is_open` asserts `health.open == {}` on an empty
  fixture folder, so it pins the unconditional clear (finding 3).
- Word the message from `launchable` instead of the real count: no test reads the sentence (finding 4).
- Keep `startswith(":!")`: no test uses `:^` (finding 5).

## Smell check on this diff

- **Dead Code** — `if command is None: continue` at `:395` cannot fire for a Validator: `session_worktree`
  (`shared/domain/rules/session_worktree.py:20-21`) always returns `work/<lab>/validator` for
  `Role.VALIDATOR`. Carried from round 1; accepted, but it hides that no Lab skip is unaccounted for.
- **Duplicated Code** — `_labs_damage` and `_sessions_damaged` are the same byte read, the same
  `json.loads`, and the same envelope test; one helper with a `(torn, unsafe)` answer would hold both.
- **Divergent Change** — `StartFactoryUseCase` now owns a second record parser and a raw sessions-log
  reader on top of the start flow; a `RecordRepository` method that reports skipped lines and their raw
  text would delete both probes and keep the dependency rule.
- **Primitive Obsession** — `sessions:<agent>` is a formatted string key with no owner; the two `lab-*`
  keys have `_clear_lab_problems`, the sessions key has none, which is finding 2.

## Verification

- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q
  runtime/celestia/modules/control runtime/celestia/modules/guarding
  runtime/celestia/shared/domain/rules/test_holdout_path.py` — **355 passed**.
- Probes ran against `e1f181a7` with `JsonlRecordRepository(FileWriteJournal, JsonschemaValidator)` and
  the shipped `StartFactoryUseCase`; findings 1–4 quote their real output above. No probe wrote to the
  repo; all homes were `mkdtemp` folders under the session temp directory.
- `:^` verified with a scratch git repo (`/tmp/pstyle`), `git ls-files -- 'a' ':^a/holdouts/HS.md'`.
- Not verified: a live court, the real tmux launch, the real transcript resume. The UAT remains NOT RUN.
