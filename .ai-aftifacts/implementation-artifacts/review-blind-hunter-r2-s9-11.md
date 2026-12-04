# Review — Blind Hunter, round 2, Story 9.11

Lens: **Blind Hunter**. One question only: what could still pass while it is wrong?
Object: `git diff 1057388..1848f05` on `feat/9-11-user-words`; context `git diff 6d9e69c..1848f05`.
No file was edited.

Notes on evidence:

- `.ai-aftifacts/implementation-artifacts/triage-9-11-r1.md` is not in the working tree and is not
  in commit `1848f05`. The round-1 rows used here come from the spec's `## Review Triage Log`
  (T1–T13) and `report-build-9-11.md` `## Fix round 1`. The round-1 evidence is therefore not
  reproducible from the branch.
- Round-1 rows are not re-reported unless the fix itself is wrong. FH-1 and FH-3 are cases where the
  fix is wrong or its proof does not hold.

## Findings

### FH-1 — high — a failed inline-comment read is permanent, because the first item wins

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:383`

```python
        except (FactoryError, ValueError) as error:
            logger.warning("the inline comments of review %s did not read: %r", review.id, error)
            return ()
```

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:366`

```python
        if self._records.find_by_request_id(inbox_log(DM), item.request_id) is not None:
            return
```

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:199`

```python
            silver_moved[pr] = silver_last_seen(fresh_comments, fresh_reviews, since or now)
```

What is wrong. On the first pass after a review, a failed `review_comments` read answers `()`.
`review_item` then carries the review body alone, `_report_silver` writes it, and the cursor moves
to the review time. Every later pass re-reads the review (the cursor uses `>=`), now reads the
inline bodies, but `_report_silver` finds the first record and returns. The inline words are read
and thrown away. `ref` is the PR link, and the DM skill now says to read `text` and treat `ref` as
a link, so the words reach nobody. The docstring calls this "one lost read", but the loss is not
recovered; the first-record guard turns a transient read error into permanent loss. One extra REST
call is also made every loop while the review sits at the cursor.

Smallest fix. Make `_inline_bodies` answer `None` on failure. In `_watch_silver`, skip that review
for this pass (write no item) and leave it out of the `silver_last_seen` list, so the next loop
retries the whole item. A review with a broken read then costs a retry, not the User's words.

### FH-2 — medium — the `user-review` idempotency key changed under live records

`runtime/celestia/shared/domain/rules/github_watch.py:230`

```python
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REVIEW}:{review.id}", fields, now)
```

`runtime/celestia/shared/api/impl/github_gh_api.py:287`

```python
                        str(_integer(entry, "id")),
```

What is wrong. On `main`, `pull_reviews` read `gh pr view --json reviews` and `PullReview.id` was
the GraphQL node id (`PRR_kwDO…`, see the old fixture at `1057388`). This branch reads the REST
page and keys the item on the numeric id. `new_reviews` counts a review at the cursor second as new
(`github_watch.py:163`), so the first watch after an upgrade re-reads the review that set the cursor
and finds no record under the new key. It writes a second `user-review` item and wakes the DM a
second time. The DM may record a second Decision Record for the same review. No test covers an
upgrade from a node-id record.

Smallest fix. Keep the node id for the record key: the REST review object carries `node_id`, which
is the same global id the old read used. Carry both ids on `PullReview`; use the numeric id only for
`review_comments`. The summary and the key stay stable across the upgrade.

### FH-3 — medium — the quote-cap test proves neither cap, and the report says it does

`runtime/celestia/shared/domain/rules/test_silver_review.py:101`

```python
    diff = "+" + "x" * 300_000 + "\n"
```

`runtime/celestia/shared/domain/rules/test_silver_review.py:107`

```python
    assert len(text) <= QUOTE_CHARS
    assert text.endswith("…")
```

What is wrong. `_cut_line` cuts the one line at `QUOTE_LINE_CHARS` (200) and appends `…`. The total
is then 200, which is below any `QUOTE_CHARS`. Set `QUOTE_CHARS = 10**9` and the test still passes.
Set `QUOTE_LINE_CHARS = 10**9` and the overall cut answers 1500 with `…`, so the test still passes.
Either bound can be removed and this test stays green. `report-build-9-11.md` row T3 says
"`QUOTE_CHARS = 10**9` fails it"; that claim is false. T3 is therefore not proved.

Smallest fix. Assert the line bound directly (`len(text) == QUOTE_LINE_CHARS` and no newline), and
add a second case of 12 short lines with a long line each, where the whole quote is over
`QUOTE_CHARS`, and assert `len(text) == QUOTE_CHARS` and the trailing `…`. Correct the T3 row.

### FH-4 — medium — the CF208 remedy names paths four Roles cannot take, and the hook test cannot see it

`runtime/celestia/utils/error_codes.py:72`

```python
        "CF208",
        Status.REFUSED,
        (
            "Ask the User on GitHub: the Plan PR for a split, or an Escalation your Role may open; "
            "a question in your pane reaches nobody"
        ),
```

`runtime/celestia/shared/domain/rules/escalation.py:62`

```python
def may_escalate(role: Role) -> bool:
    """True for the Delivery Manager, the Review Lead and the Operations Director (FR-16)."""
    return role in ESCALATION_ROLES
```

`runtime/celestia/modules/guarding/usecases/test_check_tool_use_usecase.py:739`

```python
    assert reason == f"CF208 {ErrorCode.PANE_QUESTION_DENIED.message}"
```

What is wrong. The guard denies `AskUserQuestion` for every Role, and the new test renders all seven
templates. Only the Delivery Manager, the Review Lead and the Operations Director may open an
Escalation, and only the PO opens a Plan PR. An Architect, Dev or Validator is told to use two
actions it cannot take. The spec's T6 row says the sentence names "the Role's own path"; the sentence
is Role-blind. The hook test derives its expectation from the same constant, so it passes whatever
the sentence says. The design sync test (`utils/test_error_codes.py`) pins the sentence, but it does
not test that the sentence is actionable for the Role that reads it.

Smallest fix. Compose the reason per Role in `CheckToolUseUseCase` (for the PO: the Plan PR; for the
three escalation Roles: an Escalation; for the rest: ask the DM in a message, or comment on the PR
the Role is on). This needs the clause-15 sentence changed, so raise it with `bmad-correct-course`;
until then, pin the literal in the hook test.

### FH-5 — low — `is_draft is False` and "no ready call" are untested

`runtime/celestia/shared/api/impl/test_github_gh_api.py:407`

```python
    assert (pull.number, pull.url, pull.head_sha, pull.state) == (42, PR_URL, "abc123", "MERGED")
```

`runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:630`

```python
    assert kinds.index("ready") < kinds.index("merge")
```

What is wrong. No test asserts `is_draft is False` on a normal read, and no successful non-draft
merge test asserts that `ready_pr` was not called. An implementation that answers `is_draft=True`
always, or calls `ready_pr` unconditionally, passes every test. `_ensure_ready`
(`execute_request_usecase.py:1988`) would then run `gh pr ready` on every merge. The egress doc says
readying twice is harmless; GitHub's mutation refuses a PR that is not a draft, so if that claim is
wrong, every Plan and Story merge breaks and the suite stays green.

Smallest fix. Add `assert pull.is_draft is False` to the default read test, and assert the event
list of one non-draft merge success case contains no `"ready"` event.

### FH-6 — low — the Protocol still documents the old review read and omits `isDraft`

`runtime/celestia/shared/domain/apis/github_api.py:85`

```python
        """`gh pr view <n> --json reviews`: every review of the PR, oldest first (D21, `github.md:45`)."""
```

`runtime/celestia/shared/domain/apis/github_api.py:69`

```python
        """`gh pr view <n> --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName,title`."""
```

What is wrong. The adapter and the egress design changed; the interface docstrings did not. A new
adapter written from the Protocol returns node ids, and `_inline_bodies`'s `int(review.id)` then
answers `ValueError` and drops the words silently (same loss path as FH-1). The `read_pr` docstring
also hides the new `isDraft` read.

Smallest fix. Update both docstrings to the REST read and add `isDraft` to the field list.

### FH-7 — low — the login pattern accepts logins GitHub refuses

`runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py:14`

```python
LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
```

What is wrong. The pattern accepts `ab-` and `a--b`. GitHub logins allow single hyphens only and
never end with one. `CF101` is not raised, and `gh pr create` fails later with a less actionable
`CF502`. The config schema (`shared/config/schemas/factory-config.schema.json:40`) checks only
`minLength`, so a bad configured login now fails every split PR with a message that tells the Agent
to use that same bad value.

Smallest fix. Use `^[A-Za-z0-9]+(?:-[A-Za-z0-9]+){0,19}$` with a total length of at most 39, and add
the two refused cases to the parameter test.

### FH-8 — low — the design settings examples still omit `AskUserQuestion`

`.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/settings/dev.settings.json:62`

```json
        "matcher": "Bash|Read|Edit|Write|MultiEdit|NotebookEdit|Grep|Glob",
```

What is wrong. `hooks.md:33` requires the `PreToolUse` matcher to name `AskUserQuestion`. The runtime
templates were corrected and the new test renders `runtime/settings/*.json`, but the design's own
settings example (and `project.settings.json`) still lacks the tool. `check_settings.py` and any
reader of the design package see a hook that never fires for the question tool. `report-build-9-11.md`
lists this as an open question instead of correcting it.

Smallest fix. Raise it with `bmad-correct-course` and add `AskUserQuestion` to the design examples, or
state in the design that the examples are illustrative and `runtime/settings/` is the source. Keep
the new test on `runtime/settings`.

## What the diff gets right

- The three edit guards use the comment/review id, which is stable across a body edit. They stop
  `CF104` and keep the item. The trade-off (first words win, `ref` shows the current text) is the
  accepted deferral.
- `user_words` puts `CUT_MARKER` inside the 4000 cap, and the test pins the exact string.
- `_draft` refuses a non-boolean; `_assignee` refuses a non-string or blank value, naming the field.
- `read_pr` reads `isDraft`, `ready_pr` runs before the merge on the Plan, Story and Wiki paths, and
  the Plan path has a test that proves the order.
- `review_comments` is the right REST read for one review's inline comments, and the fake and the test
  prove the body reaches `text`.
