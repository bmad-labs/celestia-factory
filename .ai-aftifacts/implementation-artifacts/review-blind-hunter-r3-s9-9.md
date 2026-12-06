# Review round 3 — Blind Hunter, Story 9.9

- Object: `git diff a095c5ed..d96d0755` on `feat/9-9-small-failures-speak-once`; `git diff af9112dc..d96d0755` for context.
- Story: `epics.md:2424-2442`, CAP-9 (FR-27). Model: deepseek-v4.1-flash, effort high.
- Session: `review-blind-hunter-r3-s9-9`. Lens: Blind Hunter only. No source editing.
- Finding floor: diff is 38 kB, `sqrt(38) = 6.16`, `floor(6.16 + 1) = 7`, `min(7, 10) = 7`. Found 7.
- Re-ran the five touched test modules: **121 passed**. `ruff format --check` and `ruff check` on the changed files: clean.
- Round-2 rows not re-reported unless the r3 fix is wrong or incomplete. Round-2 rows still open (L1/F5 same-second clear, F11 same-second absence, L2 coarse dedupe, L3 format checker, L5 hook-wrapped config) are untouched by r3.

Counts: **1 high, 2 medium, 4 low**.

## High

### H1. The `earlier lines omitted` marker cannot fire on any real capture, so a long draft's head is still lost without a word

`runtime/celestia/shared/domain/rules/prompt_draft.py:52`

```python
    if closing is not None and not any(BOX_RULE.search(line) for line in above):
```

What is wrong: the branch needs a visible `❯`, a visible closing rule, and **no** box rule anywhere above the marker. Every real prompt box draws its top rule on the line directly above the marker; `tests/uat/run/2026-12-03-demo/evidence/escalation-29.txt:50-51,67-68` and `tests/uat/run/2026-11-03-01/evidence/tc-11205-po-pane.txt:79-80` show it. So the branch is dead:

- Sweep of every file under `tests/uat/run/` that holds `❯`: 55 files, **50 have a rule above the last marker, 0 produce `earlier lines omitted`** (3 are prose quotes, 2 are truncated panes).
- A current long draft can only lose its marker when the box grows past the pane, and then `rfind` finds no marker at all and the use case refuses `CF302` (`set_hold_usecase.py:119-123`). When the box caps its own height, the top rule stays above the marker, so no marker is added and the record holds the visible tail as if it were the whole draft.
- The only test that adds the marker, `test_prompt_draft.py:130`, builds a capture with **no top rule** (`"❯ " + 300 lines + "\n────\nfooter\n"`). That shape is not a Claude Code box; the sibling test at `:106` builds the real one.

So the r2 F2/F4 fix (the head of a long paste was lost silently) does not hold. Measured:

```text
prompt_line_text("──── Nahida ─\n❯ <300-line tail>\n────…\n  Nahida · …\n")   -> no marker
prompt_line_text("<earlier turn's rule above>❯ <tail>\n────…\n")            -> no marker
```

Smallest fix: stop inferring from the top rule. Read the box from a deeper capture (`capture-pane -S -N` larger than the box) and cut at the last rule-only line; when the capture still cannot show the box top, refuse `CF302` instead of recording a tail. Change the fixture at `test_prompt_draft.py:130` to carry the real top rule so the current code fails on it.

## Medium

### M1. A draft line of U+2500 dashes ends the record, so the destructive tail is dropped silently

`runtime/celestia/shared/domain/rules/prompt_draft.py:45`

```python
    closing = next((index for index, line in enumerate(lines) if BOX_RULE.fullmatch(line)), None)
```

What is wrong: the **first** rule-only line after the marker is taken as the closing rule. A pasted line of `─` (U+2500) — a copied TUI table rule or box border — truncates the draft there. Measured with the real top rule present, so no marker warns the reader:

```text
prompt_line_text("──── Nahida ─\n❯ rm -rf build\n──────────\ngit push --force\n────────────────────────────\n  Nahida · …\n")
-> 'rm -rf build'
```

`git push --force` is gone from the only artifact of what was destroyed. Before r3 the record held every line (`a095c5ed` behavior). The footer holds no rule-only line, so the last rule-only line is always the real closing rule.

Smallest fix: take the **last** `BOX_RULE.fullmatch` index, not the first, and add this fixture to `test_prompt_draft.py`.

### M2. `board_is_missing` now matches every `gh project` 404, so a board **write** 404 is reported as a missing board

`runtime/celestia/shared/domain/rules/board.py:27`

```python
    r"could not resolve to a projectv2|^gh project: http 404\b",
```

`runtime/celestia/modules/publishing/commands/handlers/sync_board_handler.py:104-108`

```python
        except FactoryError as error:
            logger.warning("the board sync failed: %s", error.message)
            self._health.add(BOARD_PROBLEM, error.message, self._now())
            if board_is_missing(error.message):
                self._ask_for_the_board()
```

What is wrong: the handler applies the test to **any** failure of `_sync`, and every project call — `item-add`, `item-edit`, `field-create` — writes `gh project: <error>` through `_answer_failure` (`github_gh_api.py:673`). The old pattern needed `project` after `http 404`, so a write 404 did not match; the new anchored pattern matches it. A 404 on a write is therefore reported to the Delivery Manager as "Project N does not exist; create it" and the real refusal is swallowed, while the board exists. The docstring still promises "Only an absent board is an onboarding ask". The new case at `test_sync_board_handler.py:495` cannot see this: `FakeGitHub(refusal=…)` raises on the read first.

Smallest fix: pass the failed operation to `board_is_missing` (or wrap `board_read` alone and match a distinct message), so only a **read** 404 is an onboarding ask.

## Low

### L1. `could not resolve to a projectv2` also matches `ProjectV2Item`, so a stale cached item writes the onboarding ask

`runtime/celestia/shared/domain/rules/board.py:27`

```python
    r"could not resolve to a projectv2|^gh project: http 404\b",
```

What is wrong: the first alternative has no boundary after `projectv2`. `board_set` sends a cached `item_id` (`sync_board_handler.py:207-211`); after the User deletes that item, `gh project item-edit` answers `GraphQL: Could not resolve to a ProjectV2Item with the ID …`, which matches, so the DM is told to create a project that exists and the stale-cache fault is hidden. The r3 table test covers a non-project 404 (`gh issue: …`) but no item-level message.

Smallest fix: `could not resolve to a projectv2\b`, and add the `ProjectV2Item` message as a `False` row to `test_board.py`.

### L2. A first `stop` with no session still records a finished stop and answers `state: "running"`

`runtime/celestia/modules/control/usecases/stop_factory_usecase.py:51-53`

```python
        if not sessions and record is not None and not record.stopping:
            # A retry after the Factory stopped keeps the finished record: its ended Agents are evidence.
            return FactoryStatusPresenter.of("stopped", HEADLINES["stopped"], self._health.problems())
```

What is wrong: the new branch fixes the retry only when a finished record already exists. With `record is None` the same no-session command falls through, saves `stopping=False` with `finished_at=now`, and returns the unchanged `"running"` + `"Stopping. Each Agent saves its work first."` at `:76`. Measured:

```text
state: running
summary: Stopping. Each Agent saves its work first. No health problem.
record stopping/finished: False 2026-11-02 09:00:00+00:00
```

A `control.stop` client that trusts `state` sees "running" for a stop that already finished; `control.status` answers `stopped` for the same record, so the two answers disagree. The second half of the same branch re-prints a finished record's `ended` lines on a much later stop (the record is cleared only by `control.start`).

Smallest fix: return `FactoryStatusPresenter.of("stopped", HEADLINES["stopped"], …)` whenever `steps` is empty, and keep the no-save return only for a record that is already finished. `test_stop_factory_usecase.py:96-105` asserts only the record; add the state.

### L3. The clause 29 badge still says the User approved it, one line after the fix said the leader did

`.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-12-04-epic-9-contracts.html:664`

```html
  <li><span class="badge done">approved 2026-12-04</span> <b>Record the view's exits and probe.</b> Leader decision 2026-12-05, amended 2026-12-07 after round 3: …
```

What is wrong: the r3 header now says twenty-six clauses were user-approved and C27–C30 were leader decisions, and clause 30's badge was changed (`:665`, `leader 2026-12-05`). Clause 29's badge was not, so the row still carries a User-approval badge over a leader decision, and its "amended 2026-12-07" date is two days after today (2026-12-05). Line 666 carries another `leader 2026-12-07` badge. Round-2 M4 asked for one date per decision; one row still contradicts the header.

Smallest fix: change `:664` to `leader 2026-12-05`, and move the C29/C31 amendment to the date it happens (or mark it "planned"), so no badge is dated after today.

### L4. The new held-ended test does not assert the ended line survives, so the fix can be half-reverted green

`runtime/celestia/modules/control/usecases/test_get_status_usecase.py:350`

```python
    [agent] = [view for view in result.agents if view.agent_id == "po"]
```

What is wrong: the fix's whole claim is "one `agents` row, **and** `ended` still names the Agent" (`get_status_usecase.py:154-172`). The test checks only that one row exists with the display name; `result.to_data()["ended"]` is not read. An implementation that drops the ended Agent from both `agents` and `ended` (or filters `_ended_steps` by `holds`) passes every test, and the CLI then prints no `<name> was ended (…)` line for a held Agent — the AC3 evidence disappears exactly when a hold is set. `_ended_steps` does not look at `holds` today, so the product is right and only the test is short.

Smallest fix: assert `result.to_data()["ended"] == [{"agent_id": "po", "reason": "stop", "at": "2026-11-02T09:00:00Z"}]` in the same case.

## What a wrong build could still pass

| AC | Passes a wrong build because |
| --- | --- |
| 9.9-2 | A write 404 writes the onboarding ask (M2); an item-level "Could not resolve to a ProjectV2Item" also writes it (L1). The clock test now pins the `since` key. |
| 9.9-3 | A held ended Agent may lose its `ended` line unseen (L4); a no-session `stop` still answers `running` (L2). |
| 9.9-4 | The omitted-head marker is dead on real panes (H1); a draft line of `─` cuts the record (M1). The box-foot fix and the empty-prompt sentinel do hold. |

## Clean

- The closing-rule cut drops the status meter and the mode line from the record; the empty real box returns `""`, so `EMPTY_DRAFT` is reachable again. `test_prompt_draft.py:106` is a real shape.
- The retried-stop branch keys on `not record.stopping`; a `restart` record keeps `stopping=True` until `RestartOnSignalUseCase` deletes it and a `session` record is cleared by `AdvanceStopUseCase._finish_when_done`, so no non-stop record is mistaken for a finished stop.
- The held-ended merge: `_ended_views` skips an id a hold names, `_agent_views` gives that id the Term Set name, and the order keeps one row per Agent. The two duplicate rows of r2 M2/F9 are gone.
- `^gh project: http 404\b` does match the adapter's real line (`github_gh_api.py:673`) and stays case-insensitive; the older `for project N` shape is correctly dropped.
- The AC2 test now moves the target clock one minute (`test_sync_board_handler.py:508-521`) and the health problem's `since` comes from `add(…, self._now())` with the existing value preserved, so a `self._now()` key writes a second notice and fails.
- UAT scenario 2's new grep matches both `Nahida was ended (stop) at …` and `X was ended (lab-destroyed).` (measured with BSD `grep -E`); the name comes from `agents`, and the held row supplies it.
- `term_at` guard and Term Set fault cases answer without an error; the r2 L4/M1 gaps are closed.
