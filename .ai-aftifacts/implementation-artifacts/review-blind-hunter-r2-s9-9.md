# Review round 2 — Blind Hunter, Story 9.9

- Object: `git diff 87459f9c..a095c5ed` on `feat/9-9-small-failures-speak-once`; `git diff af9112dc..a095c5ed` for context.
- Story: `epics.md:2424-2442`, CAP-9 (FR-27). Model: deepseek-v4.1-flash, effort high.
- Session: `review-blind-hunter-r2-s9-9`. Lens: Blind Hunter only. No source editing.
- Finding floor: diff is 96 kB, `sqrt(96) = 9.79`, `floor(9.79 + 1) = 10`, `min(10, 10) = 10`. Found 12.
- Re-ran: the seven touched test modules, **192 passed** in 31 s; `ruff format --check` and `ruff check` on the touched trees, clean; `tools/check_api.py`, `methods 47, negative cases 280, problems 0`.

Counts: **2 high, 4 medium, 6 low**. Round-1 rows not re-reported. Each row below is a new defect, or a round-1 fix that is wrong.

## High

### H1. The prompt capture now runs past the draft and records Claude Code's footer as text

`runtime/celestia/shared/domain/rules/prompt_draft.py:41`

```python
    lines = _visible_lines(captured[start + len(PROMPT_MARKER) :])
```

What is wrong: the round-1 fix changed "the first line after `❯`" to "every line after `❯`". `TmuxCliApi.prompt_text` captures the whole visible pane (`capture-pane -p -e -t … -S -3`), and the prompt box is not the last thing on screen. A real capture in this repo shows the footer below the prompt:

```text
tests/uat/run/2026-12-03-demo/evidence/escalation-29.txt:64-70
❯ Answer Escalation #29: fix the Quality Contract for Python now through
  linklet.setup-commands (…)
────────────────────────────────────────────────────────────────────────────────
  Nahida · $0.08 · ctx 6 · 5h 1
  ⏵⏵ accept edits on (shift+tab to cycle) · gh auth login for PR status
```

Measured against that shape (`uv run … python`, no repo edit):

```text
prompt_line_text("❯ rm -rf build\n  && git push --force\n────…\n  Nahida · $0.08 …\n  ⏵⏵ accept edits …")
-> 'rm -rf build\n&& git push --force\n────────…\nNahida · $0.08 · ctx 6 · 5h 1\n⏵⏵ accept edits on …'
prompt_line_text("❯ \n────…\n  Nahida · $0.08 …")
-> '\n────────…\nNahida · $0.08 · ctx 6 · 5h 1\n⏵⏵ accept edits …'
```

So `hold.draft-cleared.text` carries the box border, the status line and the mode line; on an empty prompt the sentinel `(empty prompt line)` is never written. The record is the only artifact of what was destroyed, so its text is wrong. The new wrap test (`test_prompt_draft.py:76-86`) passes only because its fixture has no footer.

Smallest fix: after the marker, keep lines until the closing box rule — the first line whose stripped text is only `─` — and join those. Keep the wrap test as is; it has no border. Add one fixture with the real footer above.

### H2. UAT scenario 2 cannot pass: its grep still expects the semicolon the new line removed

`tests/uat/testcases/TC-9.9-01-small-failures-speak-once.md:110`

```bash
grep -E 'was ended \([a-z-]+\);' "$RUN_DIR/evidence/tc-9901-s2-stop.log" \
```

`runtime/celestia/shared/transports/cli/runner_commands.py:369`

```python
        lines.append(f"{name} was ended ({reason}){moment}.")
```

What is wrong: the emitted line is now `Nahida was ended (stop) at 2026-11-02T09:00:00Z.` — no `;`. The grep writes an empty `tc-9901-s2-lines.txt` and `test -s` fails on a correct product. The next two lines (`grep -n 'was ended ('`) are the *only* proof of the "before `Stopped. No Agent runs.`" order the r2 fix claims to add (`:113-115`), so the one order check dies with the first grep.

Smallest fix: `grep -E 'was ended \([a-z-]+\)( at [^ ]+)?\.'`. Keep the line-number compare.

## Medium

### M1. The 404 branch cannot match the adapter's real 404, and the test now asserts that it must not

`runtime/celestia/shared/domain/rules/board.py:27`

```python
    r"could not resolve to a projectv2|http 404[^\n]*\bproject\b",
```

`runtime/celestia/shared/api/impl/github_gh_api.py:673`

```python
    return FactoryError(ErrorCode.GITHUB_REJECTED, f"gh {arguments[0]}: {error}")
```

What is wrong: the adapter prefixes every board fault with the subcommand, so the real line is `gh project: HTTP 404: Not Found`. The word `project` comes *before* `http 404`, so `http 404[^\n]*\bproject\b` cannot match it. The new branch only matches an invented `… HTTP 404 … for project N`. The new table row codifies the miss (`test_board.py:415`):

```python
        ("gh project: HTTP 404: Not Found", False),
```

and the handler test feeds the invented shape (`test_sync_board_handler.py:497`):

```python
    refusal = FactoryError(ErrorCode.GITHUB_REJECTED, "gh project: HTTP 404: Not Found for project 3")
```

So a board read that fails with a plain 404 — no GraphQL sentence — writes no onboarding item, and AC2's fallback is dead.

Smallest fix: scope the 404 to the board subcommand, `r"could not resolve to a projectv2|^gh project: http 404\b"`, and use `"gh project: HTTP 404: Not Found"` in the table and the handler test.

### M2. `_ended_views` gives one Agent two `agents` rows with two display names

`runtime/celestia/modules/control/usecases/get_status_usecase.py:66`

```python
        agents = _agent_views(sessions, control.holds) + _ended_views(ended, sessions, self._display_names())
```

`…/get_status_usecase.py:151-162` appends a `down` row per ended Agent not in the registry; `_agent_views:185` already adds a row for a hold whose Agent has no session, and a stopped Factory keeps its holds. Measured with a stop record, no sessions and `control.json` holding `po`:

```text
agents: [('po', 'down', True, 'held', 'po'), ('po', 'down', False, 'down', 'Nahida')]
```

What is wrong: the same `agent_id` appears twice, once `held` with the fixed id as its display name and once `down` with the Term Set name. `_ended_lines` still prints the right name because the last row wins, but `control.status --json` now answers a duplicated Agent, and the round-1 fix (F13: display names ride `agents`) bought the name with a contract change: `agents` was one entry per registered Agent.

Smallest fix: build `agents` by id once — session id, else hold id, else ended id — and take the display name from the Term Set for all three. Or skip an ended id already present and pass the names map into `_agent_views` so the hold row carries its name.

### M3. AC2's "a second sync writes no second item" is proven only against a frozen clock

`runtime/celestia/modules/publishing/commands/handlers/test_sync_board_handler.py:508-517`

```python
def test_should_write_no_second_notice_on_the_next_sync(tmp_path):
    world = _world(tmp_path, github=FakeGitHub(refusal=MISSING_BOARD))
    world.target.execute(SyncBoardCommand())
    world.target.execute(SyncBoardCommand())
    assert len(world.records.records) == 1
```

What is wrong: `_world` defaults to `now=lambda: NOW` (`:268`), so both syncs and the health problem carry the same second. The r2 fix keys the id on the health problem's start (`sync_board_handler.py:121-127`), but had it keyed on `self._now()` instead, this test would still pass. In production a later sync would write a new notice every second, and no test can see it. The "second fixture at a later time" exists only for the return-and-vanish case, which also passes with `self._now()`.

Smallest fix: give the world a moving clock and run the second sync one minute after the first, then assert one record. One line each.

### M4. Clause 30's approval record contradicts itself and is dated in the future

`.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-12-04-epic-9-contracts.html:7`

```text
  The thirty clauses were approved by the User on 2026-12-04 ("Approve all five"; clause 6
```

`…epic-9-contracts.html:658`

```html
  <li><span class="badge done">approved 2026-12-04</span> <b>Carry the stopped Agents in <code>control.status</code>.</b> …
```

`…epic-9-contracts.md:133`

```text
**Direct adjustment.** Thirty clauses: twenty-six approved by the User on 2026-12-04, and C27–C30 settled by
the leader on 2026-12-05 to 2026-12-07; …
```

What is wrong: the HTML says all thirty were put to the User on 2026-12-04 and badges clause 30 `approved 2026-12-04`; the md says C30 was settled by the leader on 2026-12-05, one day after. Today is 2026-12-05 and the md also names 2026-12-07, two days from now. C30 changed `designs/01-project-structure/modules.md` and `designs/03-ingress-api/_api.json` during this Story's build, which the Policy allows only through `bmad-correct-course` with the User's approval. The artifact cannot be both a user approval and a leader decision.

Smallest fix: make both files say C30 was a leader decision of 2026-12-05 and drop the "thirty" approval sentence and the badge; or record the User's answer to C30 and then keep one date.

## Low

### L1. A second clear in the same second with a different draft reports success and sends no key

`runtime/celestia/modules/control/usecases/set_hold_usecase.py:134-140`

```python
        try:
            saved = self._records.append(inbox_log(agent_id), record)
        except FactoryError as error:
            if error.error_code is not ErrorCode.REQUEST_ID_REUSED:
                raise
            return
```

What is wrong: the request id has 1-second granularity. A first clear, then a new pasted draft and a second `--clear-draft` inside the same second, produce the same request id with different `text`; the real store refuses `CF104`, the use case returns, and the caller answers "draft was cleared" while nothing was cleared and no record was written. The test that exercises this path (`test_set_hold_usecase.py:283-300`) only covers the already-empty line, where the no-op is correct.

Smallest fix: let the `CF104` escape (a refusal after nothing was sent is safe), or add microseconds or a text digest to the request id.

### L2. UAT scenario 1's health-key command fails on the real file shape

`tests/uat/testcases/TC-9.9-01-small-failures-speak-once.md:79`

```bash
jq -r '.[].key' "$FACTORY_HOME/registry/health.json" \
```

What is wrong: `JsonHealthProblemRepository._write` stores `{"problems": [...], "updated_at": ...}`, so `.[]` yields an array and `.key` fails: `jq: error (at h.json:0): Cannot index array with string "key"`, exit 5. The evidence file is empty and the `test … = 0` after it fails. The row predates r2 but the case is the Story's only AC1 evidence.

Smallest fix: `jq -r '.problems[].key'`.

### L3. The schema test cannot catch a bad `at`, and skips itself silently

`runtime/celestia/modules/control/usecases/test_get_status_usecase.py:361-364`

```python
    from jsonschema import Draft202012Validator

    resolved = resolve(output)
    return resolved, Draft202012Validator(resolved)
```

What is wrong: `Draft202012Validator` does not enforce `format` unless given a format checker, and `at` is `{"type": "string", "format": "date-time"}` with no pattern or length bound. Measured: `Draft202012Validator({"type": "string", "format": "date-time"}).iter_errors("not a date") == []`. So the new test that claims to validate C30 accepts `at="not a date"`. It also `pytest.skip`s when the design package is absent (`:346`) and reads `_api.json` rather than the rendered `control.status.schema.json`.

Smallest fix: `Draft202012Validator(resolved, format_checker=Draft202012Validator.FORMAT_CHECKER)`, add `rfc3339-validator` to the documented pytest command, and read the rendered `data` block.

### L4. The new `term_at` filter — the round-1 L1 fix — has no test

`runtime/celestia/modules/control/usecases/get_status_usecase.py:147`

```python
        if step.phase is ShutdownPhase.DONE and step.term_at is not None
```

What is wrong: the only ended tests were amended to add `term_at=NOW` (`test_get_status_usecase.py:244, 264, 309, 323`). No fixture holds a `DONE` step without `term_at`, so neither the omission nor the `_date(None)` crash it prevents is proven. A build that dropped the filter and passed `now` would pass every test.

Smallest fix: one case with `SessionShutdown("po", ShutdownPhase.DONE, NOW)` and no `term_at`, asserting `ended == []` and no `agents` row for `po`.

### L5. `control.status` — a read — now runs the start's config hook

`runtime/celestia/apps/runner_app.py:672` and `:1118`

```python
    start_config = _ConfigWithGoodLoadHook(config_repository, config_is_good)
```

`runtime/celestia/modules/control/usecases/get_status_usecase.py:96`

```python
            term_set = self._config.load().term_set
```

What is wrong: the repository passed to `GetStatusUseCase` is the hook-wrapped one, so every status answer (and every 2 s `celestia stop` poll) calls `config_is_good`, which removes the `config` health problem and may register the publishing timers (`runner_app.py:503-525`). A read command now mutates health and the timer table.

Smallest fix: pass the raw `config_repository` to `GetStatusUseCase`; the status needs only `term_set`.

### L6. Non-SGR escape bytes still reach the record

`runtime/celestia/shared/domain/rules/prompt_draft.py:13`

```python
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
```

What is wrong: the round-1 F10 fix removes OSC and a bare ESC, but not the bytes after a non-SGR escape. Measured: `prompt_line_text("❯ a\x1b(Bb")` returns `'a(Bb'` — the charset escape's `(B` survives as visible text. Low, because `capture-pane -e` normally emits SGR and OSC 8 only, but the rule now promises "controls removed".

Smallest fix: drop every `ESC` and the sequence it starts (`\x1b\[[0-9;?]*[A-Za-z]`, `\x1b\][^\x07]*\x07`, `\x1b.`) before `_tokens`.

## What a wrong build could still pass

| AC | Passes a wrong build because |
| --- | --- |
| 9.9-1 | Nothing new. The new base is populated and the new Story is in `epic-3` (`test_execute_request_usecase.py:1221-1234`); `is_new` is id-based and set from `story.id not in before`. The digest half of the UAT row is not asserted in the unit test, but it follows from the absent health key. |
| 9.9-2 | A 404 with no GraphQL sentence writes no item (M1); a second sync a minute later writes one notice per second (M3). |
| 9.9-3 | The `term_at` filter is untested (L4); `at` may be any string (L3); the UAT's evidence greps cannot pass (H2, L2). |
| 9.9-4 | A captured footer becomes the "draft" (H1); a same-second second draft is reported cleared with no key (L1). |

## Clean

- `changed_dependencies` and `_reconcile_dependencies` keep the previous-list rule and the `before` digest; the r2 message test is a real `3-2 → 3-3` move.
- The C30 `ended` object is declared in `_api.json`, regenerated into `openapi`/schema/md, optional, no `additionalProperties` leak; `check_api` agrees.
- `SetHoldRequest` `hold: null` → `CF101`, no-session clear → `CF102`, copy mode and unreadable prompt refused before any key; the record-first order holds.
- The board notice id keeps one item per absence on the real repository (`add` preserves `since`), and the r2 key includes the project number and the start.
- Both fakes now model `same_content` and `CF104`.
