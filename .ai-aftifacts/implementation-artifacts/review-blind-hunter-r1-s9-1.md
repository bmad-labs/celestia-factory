# Blind Hunter — Round 1, Story 9.1

- Lens: Blind Hunter only. No other lens applied.
- Object: `git diff 592cef8b..5b0b1067` on `feat/9-1-stop-notice-session`.
- Story: `epics.md:2218-2244` (CAP-1, RD-4; FR-36, NFR-4; AD-1, AD-10, D17).
- Model: deepseek-v4.1-flash, effort high. Session `review-blind-hunter-r1-s9-1`.
- Mode: read only. No file outside this report was edited.

## What I verified

- Read the whole diff, the Story, the spec, `TC-9.1-01`, `inbox.py`, `read_inbox_usecase.py`,
  `start_factory_usecase.py`, `holdout_path.py`, `check_tool_use_request.py`, `record_catalog.py`,
  `jsonl_record_repository.py`, `json_health_problem_repository.py`, `relaunch.py`,
  `launch_session_handler.py`, `bind_caller.py`, `epic_restart_usecase.py`.
- Ran the six touched test modules: **180 passed**.
- Confirmed the shipped `inbox.item` schema and its runtime copy both hold `session_id`
  (`runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_INBOX_ITEM.schema.json:49`),
  so a notice with the field is not refused by the record store.
- Confirmed `session.started` is written to the same `<agent-dir>/sessions.jsonl` that
  `ReadInboxUseCase._visible` reads (`launch_session_handler.py:251`), so the cutoff is real.
- Not verified: a live court. No VM run. No host-side behavioural test.

## Findings

| # | Severity | File:line | One line |
| --- | --- | --- | --- |
| 1 | high | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:358` | Relaunch of an open Lab's Validator has no check that `work/<lab>/validator` exists; `start` dies at tmux when the local `work/` lacks it |
| 2 | medium | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:368` | A refusal in the new Labs loop escapes unwrapped, after five shared Agents are up, and drops the "Agents running" line |
| 3 | medium | `runtime/celestia/modules/control/usecases/start_factory_usecase.py:339` | Health problem `labs` is never removed when the file reads again; the message tells the User to do the one thing that does not clear it |
| 4 | low | `runtime/celestia/shared/domain/rules/holdout_path.py:44` | Only `:(exclude)` exactly is stripped; git's combined magic and a nested shell still deny an exclude pathspec |
| 5 | low | `runtime/celestia/modules/talk/usecases/read_inbox_usecase.py:47` | The sessions read is unguarded, so a bad `sessions.jsonl` line now fails the whole `agent.inbox` |
| 6 | low | `tests/uat/testcases/TC-9.1-01-a-stop-notice-ends-with-its-session.md:38` | No scenario covers AC-5; the "no `guard.alert`, no `holdout_read`" clause is proven only against a fake runner |
| 7 | low | `runtime/celestia/modules/talk/usecases/read_inbox_request.py:24` | Every new inbox test builds the request directly; nothing tests that `of(caller)` carries the session id |
| 8 | low | `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py:1063` | The corrupt-`labs.jsonl` test raises an error the shipped reader never raises for a corrupt line |

Counts: **1 high, 2 medium, 5 low.**

### 1. HIGH — a Validator relaunch assumes its worktree exists, and `start` cannot recover

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:358-365`

```python
            command = relaunch_command(
                agent_id,
                Role.VALIDATOR,
                session.session_id if session is not None else "",
                self._home,
                self._claude_config,
                session.holdout_read if session is not None else False,
            )
```

`relaunch_command` builds `cwd = work / lab_of(agent_id) / "validator"` and never checks that it
exists (`runtime/celestia/modules/sessions/usecases/relaunch.py:27`). Nothing else in `start`
creates it: `_prepare_work_clone` creates `work/staging` and one worktree per `SHARED_ROLES`
(`start_factory_usecase.py:232-258`), and the Validator worktree is created only at lab-create
(`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1878-1886`). The launch
handler then hands `command.cwd` to tmux (`launch_session_handler.py:151`), and `tmux new-session -c`
of a missing folder fails. `_launch_window` retries once and raises `CF999`, which `_launch_open_labs`
does not catch, so `celestia start` answers an error and nothing else.

Trigger: any home whose `.factory` state names an open Lab while the local `work/` does not hold its
Validator folder. `factory/state` is a separate worktree and a reinstall restores it; the local
`work/` is not in it. `rm -rf work/lab-1`, `git worktree prune`, or a restored state on a new Mac is
enough. Before this diff, `start` ignored Labs and answered normally. After it, every start fails and
no `lab-create` can fix it, because the Lab is already open.

Smallest fix: skip and report rather than launch blind.

```python
            if command is None:
                continue
            if not command.cwd.is_dir():
                self._health.add(LAB_PROBLEM, f"{command.cwd} is gone, so {agent_id} was not launched; "
                                               "restore the Lab worktree, then run `celestia start` again.",
                                 self._now())
                continue
```

### 2. MEDIUM — the Labs loop has no refusal wrapper, so a late failure hides the court

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:368`

```python
            running.append(self._bus.execute(replace(command, display_name=names.get(lab))))
```

The shared loop wraps the same call and appends what already runs (`:314-321`):

```python
            except FactoryError as error:
                if not running:
                    raise
                raise FactoryError(
                    error.error_code, f"{error.message}. Agents running: {', '.join(running)}"
                ) from None
```

The Labs loop does not. Two paths raise there: `_check_free` refuses `CF602`/`CF603` for a live
holder, and `_lock_held` (`:355`, contract at `:371-378`) raises `CF602` when it cannot read the lock.
Either one now aborts `start` after the five shared Agents are up and the window worktrees were
refreshed, and the answer no longer names them — the Epic 9 symptom this Story is meant to remove
("the court stops without saying why"). `_hold_awake` (`:164`) is also skipped.

Smallest fix: wrap the loop the way `:314-321` does, and let the message name `running`.

### 3. MEDIUM — health problem `labs` outlives the fault it reports

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:339`

```python
            self._health.add(LAB_PROBLEM, message, self._now())
```

Nothing removes the key: `grep` finds `"labs"` written only here. `JsonHealthProblemRepository.add`
keeps the first `since` for an existing key
(`runtime/celestia/shared/files/repositories/json_health_problem_repository.py:40`), so each later
failure re-stamps the old time. Only `ArchiveStaleHealthUseCase` removes it, after
`HEALTH_PROBLEM_TTL_HOURS = 24`. The message itself says `"Fix the file, then run celestia start
again."` — and a start that reads `labs.jsonl` fine still shows the problem. Compare
`_refresh_role_worktree`, which removes `worktree-stale:<role>` on the next clean read
(`start_factory_usecase.py:289`).

Smallest fix: after the successful `records(LABS_LOG)` read, `self._health.remove(LAB_PROBLEM)`.

### 4. LOW — the exclude-pathspec strip misses two shapes the AC names

`runtime/celestia/shared/domain/rules/holdout_path.py:44`

```python
    return word.startswith((":!", ":(exclude)"))
```

Git accepts other spellings of the same magic: `:(exclude,glob)…`, `:(top,exclude)…`,
`:(icase,exclude)…`. Only the literal `:(exclude)` prefix is dropped, so those still match
`HOLDOUT_FOLDER` and are denied — the AC-5 shape ("an exclude pathspec for the holdout folder") in a
different order. A pathspec inside `bash -c "git diff ':!…/holdouts/**'"` is also one shell word that
does not start with `:!`, so it stays denied.

Smallest fix:

```python
EXCLUDE_MAGIC = re.compile(r":(?:!|\([^)]*\bexclude\b[^)]*\))")
```

and test against `EXCLUDE_MAGIC.match(word)`, or strip on the raw text with a negative-lookbehind so
the nested shell is covered too.

### 5. LOW — a bad `sessions.jsonl` line now fails the whole inbox

`runtime/celestia/modules/talk/usecases/read_inbox_usecase.py:47`

```python
        latest = latest_session_start(self._records.records(path), request.session_id)
```

Before this diff `agent.inbox` read only the inbox. Now it also reads the sessions log. A line that
parses as JSON but is not an object, or lacks an envelope field, raises out of
`Record.from_dict` (`jsonl_record_repository.py:228`) — `JsonlRecordRepository.records` guards nothing
— and an unreadable file raises `OSError`. Either one fails every `agent.inbox` for that Agent, so a
stale-notice optimisation can stop all work delivery. `_launch_open_labs` catches exactly this tuple
for the same reason (`start_factory_usecase.py:333`).

Smallest fix: `except (FactoryError, OSError, KeyError, TypeError, ValueError): return waiting` — the
safe direction, as `latest is None` already is.

### 6. LOW — AC-5 has no UAT scenario

`tests/uat/testcases/TC-9.1-01-a-stop-notice-ends-with-its-session.md:38,61,99`

The case holds three scenarios: stop notices, the resumed Agent, and the Validator. AC-5 (`epics.md:2241-2243`)
— no deny, no `guard.alert`, no `holdout_read` mark — has none. The only evidence is
`test_check_tool_use_usecase.py`, whose runner is a fake, so the hook chain that writes the alert and
the mark (`check_tool_use_usecase.py:83-99`) is never exercised end to end.

Smallest fix: add Scenario 4 — a Role runs `git diff -- ':!<blueprint>/holdouts/**'`, then assert no
new `holdout-read` row in `spool/hooks.jsonl`/`guard.alert` and no `holdout_read` on its session.

### 7. LOW — the caller binding is untested

`runtime/celestia/modules/talk/usecases/read_inbox_request.py:24`

```python
        return cls(caller.agent_id, caller.session_id)
```

All six new inbox tests call `ReadInboxRequest(REVIEW_LEAD, session_id=RESUMED)` directly. The only
production path is `TalkController.agent_inbox` → `ReadInboxRequest.of(caller)`
(`talk_controller.py:48`), and no test asserts that the field survives it. A change that dropped it
there would keep the suite green while AC-2 failed in the court.

Smallest fix: one controller test that hides a notice through `agent_inbox(CALLER, {})`, where
`CALLER.session_id` is the resumed id.

### 8. LOW — the corrupt-file test proves a shape the reader does not produce

`runtime/celestia/modules/control/usecases/test_start_factory_usecase.py:1063`

```python
            raise FactoryError(ErrorCode.INPUT_INVALID, "labs.jsonl: the line is not an object")
```

The shipped reader skips an unparseable line instead of raising
(`jsonl_record_repository.py:225-227`): `continue`. So the common corruption — a torn last line — opens
no health problem and relaunches nothing. The catch at `start_factory_usecase.py:333` is reachable only
for a line that parses to a non-object or lacks an envelope field. The test names neither.

Smallest fix: keep the test, and add one that writes a torn `lab.created` line through the real
`JsonlRecordRepository`, then assert what the product actually does (silence) or make the reader
report the torn line and test that.

## What a wrong implementation could still pass

- Drop `session_id` from `Caller` or from `ReadInboxRequest.of`: all new tests pass (finding 7).
- Hide the notice but ack only the visible items: the new tests assert the ack names all three ids, so
  this one is caught — good.
- Hide on `latest_start` only and ignore a differing session id: caught by the rule test, and the
  use-case test never covers it (only `test_inbox.py` does).
- Never remove `labs`: no test reads health after a second good start (finding 3).
- Relaunch a Validator whose folder is gone: no test uses a real filesystem for the worktree; every
  test fakes `cwd` (finding 1).
- Fail the start on a refusal in the Labs loop: no test triggers `CF602`/`CF603` there (finding 2).
- Deny a combined exclude magic: only the two literal forms are tested (finding 4).

## Smell check on this diff

- **Dead Code** — `if command is None: continue` at `start_factory_usecase.py:366` cannot fire for
  `Role.VALIDATOR`; `relaunch_command` answers None only for a Dev Agent. Harmless, kept as a guard
  against a future role. Accepted.
- **Duplicated Code** — `_launch_open_labs` repeats the live-set, registry map and lock check of
  `_launch_shared_agents` (`:303-311` vs `:348-355`). Two callers, so not speculative; the duplicated
  part is six lines. Accepted, but finding 2 comes from this duplication: the error wrapper was not
  copied with it.
- **Primitive Obsession** — the empty-string session id at `:361` stands in for "no session". Accepted;
  `relaunch_command` already takes `str`.
