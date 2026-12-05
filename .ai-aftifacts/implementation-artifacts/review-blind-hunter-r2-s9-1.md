# Blind Hunter — Round 2, Story 9.1

- Lens: Blind Hunter only. No other lens applied.
- Object: `git diff 5b0b1067..aae3160b` on `feat/9-1-stop-notice-session`; context `git diff 592cef8b..aae3160b`.
- Story: `epics.md:2218-2244` (FR-36, NFR-4; AD-1, AD-10, D17; RD-4). Spec:
  `.ai-aftifacts/implementation-artifacts/spec-9-1-a-stop-notice-ends-with-its-session.md`.
- Model deepseek-v4.1-flash, effort high. Session `review-blind-hunter-r2-s9-1`.
- Mode: read only. This report is the only file written.

## What I checked

- Read both diffs, the spec, and the four round-1 reports (blind, edge, verification-gap, verify-r1).
- Ran the touched modules: **483 passed** (start, stop, talk, guarding, holdout, inbox, sessions).
- Probed the fix paths: `strip_exclude_pathspecs` on a nested shell; `Path.read_text` on invalid UTF-8;
  `json.loads` on a str with a BOM vs on bytes; `UnicodeDecodeError` is a `ValueError`.
- Round-1 rows confirmed fixed and **not** re-reported: the session-log resume happy path (blind #1/edge
  F1), the `labs` row removal on a clean read (blind #3/edge F2), the binding controller test (blind
  #7/ver F1), the non-notice older-item test (ver F2), the combined exclude magic (blind #4/edge F4), the
  transcript-missing test (ver F4), the lock-held and two-Lab tests (ver F6/F7), UAT Scenario 4 (blind #6).
- Not verified: a live court. The UAT is still NOT RUN, as the spec states.

## Findings

| # | Severity | File:line | One line |
| --- | --- | --- | --- |
| 1 | high | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:425` | The torn-line probe decodes the whole file with `read_text`, so the crash-torn multi-byte line it exists to catch raises `UnicodeDecodeError` and aborts `start` |
| 2 | medium | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:346` | A torn line opens the `labs` problem but the code still launches from the partial record set; a torn `lab.destroyed` resurrects the Lab's Validator, and the message is false |
| 3 | medium | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:397` | `lab-worktree:<lab>` is removed only on the successful-launch path; the live/held and closed-Lab paths never remove it |
| 4 | medium | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:394` | The Lab-loop "isolation" still aborts the whole start on the first refused Lab; the `if not running` guard is dead |
| 5 | medium | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:374` | The new resume path skips the live/lock check the registry branch has, so a live Validator with no registry entry is refused and aborts the start |
| 6 | low | `runtime/celestia/shared/domain/rules/holdout_path.py:47` | The word-wise regex still misses an exclude pathspec inside a nested shell; AC-5's command shape is denied |
| 7 | low | `runtime/celestia/modules/talk/usecases/read_inbox_usecase.py:59` | The guard covers the read, not `latest_session_start`/`is_stale_shutdown`; a naive or mixed-offset `time` raises outside it and still bricks `agent.inbox` |
| 8 | low | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:381` | `command.cwd.is_dir()` accepts a present but empty or non-worktree folder, so a half-deleted Lab boots a Validator with no git repo |
| 9 | low | `runtime/celestia/modules/talk/usecases/read_inbox_usecase.py:39` | `_visible` reads the session log even when `waiting` is empty, so every `agent.inbox` call now parses an extra log |
| 10 | low | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:420` | `_last_session_id` picks the newest by string time, not by the parsed time `latest_session_start` uses |

Counts: **1 high, 4 medium, 5 low.**

### 1. HIGH — the torn-line probe is less robust than the reader it guards

`start_factory_usecase.py:422-439`

```python
        try:
            text = (self._home.factory_root / LABS_LOG).read_text(encoding="utf-8")
        except FileNotFoundError:
            return False
        except OSError:
            return True
```

A crash mid-write leaves a cut line. If the cut falls inside a multi-byte UTF-8 character, `read_text`
raises `UnicodeDecodeError`. That is a `ValueError`, not an `OSError`, so it escapes this function. The
call at `:335` is outside the `try` at `:336`, so it escapes `_launch_open_labs` and `execute`, after the
five shared Agents are up and before `_hold_awake` and the answer. `JsonlRecordRepository` handles the
same bytes: `_read_records` calls `json.loads` on bytes and catches `ValueError`, so the store skips the
line. The probe therefore crashes on the exact corruption it was added to report.

The same decode mismatch gives a false positive: a BOM-prefixed first line fails `json.loads(str)` here,
while `json.loads(bytes)` in the store detects `utf-8-sig` and reads it. I verified both:

```text
str json.loads raises JSONDecodeError
bytes json.loads -> dict
read_text raises UnicodeDecodeError is ValueError: True
```

Smallest fix: read bytes and parse each line with `json.loads(bytes)`, exactly as the store does:

```python
        lines = (self._home.factory_root / LABS_LOG).read_bytes().splitlines()
```

and keep the `except OSError` only around that read. Add a case that cuts a multi-byte character; the
new `test_should_open_the_labs_problem_when_the_real_reader_skips_a_torn_line:1237` only writes ASCII.

### 2. MEDIUM — a torn line is reported but the partial record set is still acted on

`start_factory_usecase.py:346-364`

```python
        if torn:
            message = (
                f"{LABS_LOG} holds a line that does not read, so no open Lab it names was checked. "
```

After this message the code falls through to `names = {...}` and `for lab in live_labs(records)`. So the
Labs on the readable lines **are** checked and launched; the message is false. Worse, the store silently
skips the cut line, so if the cut line is the `lab.destroyed` record, `live_labs` still holds the Lab and
`start` relaunches its Validator — a Lab the User destroyed comes back. The test writes a single torn line
and no readable Lab, so it cannot see this.

Smallest fix: when `torn` is true, add the problem and `return` (the shared Agents already run, so the
start still answers). If the intent is to keep launching the readable Labs, change the message to say so
and make the partial line safe another way.

### 3. MEDIUM — the new worktree health row outlives the fault on three paths

`start_factory_usecase.py:367-397`

```python
            self._health.remove(LAB_WORKTREE_PROBLEM.format(lab=lab))
```

That is the only removal. The `continue` for a live or lock-held Validator (`:367-370`), the `command is
None` branch (`:379`), and a Lab no longer in `live_labs(records)` never reach it. `HealthProblemRepository.add`
keeps the first `since` for an existing key, and only `ArchiveStaleHealthUseCase` removes it after 24 h, so
a row opened when a worktree was gone survives after the worktree is restored (if the Validator is already
live), or after the Lab is destroyed. This is the same defect round 1 fixed for `labs`, reintroduced under a
new key. `test_should_clear_the_labs_health_row_when_the_file_reads_again:1163` only tests the launch path.

Smallest fix: remove the row at the top of the loop whenever `self._home.work / lab / "validator"` is a
directory (before the live `continue`), and remove rows whose lab is not in the current `live_labs` set.

### 4. MEDIUM — the Lab loop is not isolated; it aborts the start

`start_factory_usecase.py:389-396`

```python
            except FactoryError as error:
                if not running:
                    raise
                raise FactoryError(
                    error.error_code, f"{error.message}. Agents running: {', '.join(running)}"
                ) from None
```

`running` is the five shared Agent names, so `if not running` is dead and this always raises. One refused
Lab (for example `CF603` for its `validator_name`) cancels the start after the shared Agents are up, skips
every later Lab, and skips `_hold_awake`. Round 1 edge F3 asked for a per-Lab problem and `continue`; this
fix only decorates the error. The spec's note ("a refused launch names the Agents already running") matches
the code, so the design choice must be settled: either keep aborting and delete the "isolation" claim, or
catch, open one problem per Lab, and continue. The missing-worktree path already does the latter.

### 5. MEDIUM — the resume path bypasses the live/lock check

`start_factory_usecase.py:367-374`

```python
            if session is not None and (
                session.session_id in live or self._lock_held(agent_id, session.session_id)
            ):
                continue
            command = relaunch_command(
                agent_id,
                Role.VALIDATOR,
                session.session_id if session is not None else self._last_session_id(agent_id),
```

The liveness check runs only when a registry entry exists. When it is gone, `_last_session_id` supplies an
id that is never compared with `live` or `_lock_held`. A live or locked Validator whose registry entry was
lost (a kill that outlived the tick, or a lost registry write) is handed to `_check_free`, which raises
`CF602`/`CF603`, and the wrapper in finding 4 turns that into a failed start. The graceful behaviour is to
skip it, as the registry path does.

Smallest fix: compute `resume_id` first, then run the same check on it before calling `relaunch_command`.

### 6. LOW — a nested-shell exclude pathspec is still denied

`holdout_path.py:40-47`

```python
    return " ".join(word for word in words if not _is_exclude_pathspec(word))
...
    return EXCLUDE_MAGIC.match(word) is not None
```

`shlex.split` keeps the inner command as one word, so the word starts with `bash`/`sh`, not `:`; the
holdout text survives and `is_holdout` denies. Verified:

```text
"bash -c git diff -- ':!.ai-aftifacts/planning-artifacts/holdouts/**'" -> True
'sh -lc git status -- ":(exclude).../holdouts/**"' -> True
```

AC-5 says a Bash command with an exclude pathspec gives no deny. Round 1 blind #4 asked for the raw-text
form too; the fix covers only the top-level word.

Smallest fix: also strip on the raw command text, or recurse into the quoted argument of `sh -c`/`bash -c`.

### 7. LOW — the inbox guard does not cover the time comparison

`read_inbox_usecase.py:51-62`; `inbox.py:57,75,80`

```python
        latest = latest_session_start(records, request.session_id)
```

The `try` ends before this line. `latest_session_start` takes `max(moments)`, and `is_stale_shutdown`
compares `moment < latest_start`; a `session.started` or notice whose `time` has no offset makes one side
naive and the other aware (or mixes offsets inside `max`) and raises `TypeError`. That escapes
`_visible`, so `agent.inbox` still fails on a log fault — the outcome the new guard's comment says it
prevents. `test_should_show_the_item_when_the_session_log_does_not_read:1310` covers a `TypeError` from
the read, not from the comparison.

Smallest fix: wrap the `latest`/filter lines in the same `except` tuple, or make `_moment` return
`parsed.replace(tzinfo=UTC)` when `tzinfo is None`.

### 8. LOW — existence is not the worktree

`start_factory_usecase.py:381`

```python
            if not command.cwd.is_dir():
```

A folder whose `.git` was removed, or an empty `work/<lab>/validator`, passes. The Validator then boots in a
folder with no repository and its git commands fail. The round-1 trigger (`rm -rf work/lab-1`) is covered;
the half-deleted case is not.

Smallest fix: check the worktree marker (`(command.cwd / ".git").exists()`) or the git API's
`is_repository`, and report the same `lab-worktree:<lab>` problem.

### 9. LOW — every empty inbox read parses the session log

`read_inbox_usecase.py:38-52`

```python
        visible = self._visible(request, waiting)
```

`_visible` returns after `session_id is None`, not after an empty `waiting`. With a caller session id, an
`agent.inbox` call with no items still resolves the session path and parses the whole log (and its
archives). Before this Story the call read the inbox only.

Smallest fix: `if not waiting: return waiting` at the top of `_visible`, or read the session log only when
`waiting` holds a shutdown notice.

### 10. LOW — two "newest start" orders

`start_factory_usecase.py:420` vs `inbox.py:48-57`

```python
        return str(max(started, key=lambda record: record.time).fields["session_id"])
```

`max` compares ISO strings; `latest_session_start` parses them. All current writers use `Record.create` with
milliseconds and `Z`, so they agree today. A legacy or hand-edited record with another offset or timespec
makes the start resume an id the inbox cutoff would not consider newest.

Smallest fix: reuse one helper (parse the time, or order by the UUIDv7 id) in both paths.

## What a wrong implementation could still pass

- Change `_labs_has_torn_line` to return `False` always: the new torn test stays green? No — it fails. But
  make it `read_text` only ASCII-safe: green, and finding 1 ships.
- Delete the `self._health.remove(LAB_WORKTREE_PROBLEM...)`: the clearing test fails. Delete only the
  live/closed-path removals: there are none, so green (finding 3).
- Replace the Lab refusal wrapper with a bare `raise`: the "Agents running" test fails. Continue instead:
  the test fails, but that is the behaviour edge F3 asked for (finding 4).
- Drop the live/lock check for `session is not None`: the lock-held test fails. Drop it only for the
  `_last_session_id` branch: no test covers it (finding 5).
- Keep the word-wise exclude strip: all current tests pass; the nested shell is untested (finding 6).
- Keep the guard only around the read: the new bad-read test passes; the naive-time case is untested
  (finding 7).
- Use `is_dir()`: all tests create real folders; the empty-folder case is untested (finding 8).
- Keep `_visible` reading with an empty `waiting`: no test counts reads (finding 9).

## Smell check on this diff

- **Dead Code** — `if not running: raise` at `start_factory_usecase.py:392` cannot fire; `running` always
  holds the shared Agents. The `if not isinstance(document, dict): return True` in `_labs_has_torn_line`
  cannot fire alone: a non-dict line already makes `records()` raise, and that path returns first. Both
  accepted as guards, but the dead `if not running` hides that the Labs loop always aborts.
- **Duplicated Code** — the refusal wrapper at `:389-396` is copied from `_launch_shared_agents:317-324`,
  and the copy did not bring the "continue" half edge F3 asked for.
- **Primitive Obsession** — the session id is a bare `str` in five places, and "newest" is a bare string
  comparison (finding 10).
- **Divergent Change** — `StartFactoryUseCase` now owns raw file reads (`read_text`), the lab record read,
  the session-log read, and a filesystem existence check, on top of the start flow. The raw reads bypass
  the `RecordRepository` (dependency rule 2 in `designs/01-project-structure/README.md`); a repository
  method that reports skipped lines would remove all three.
