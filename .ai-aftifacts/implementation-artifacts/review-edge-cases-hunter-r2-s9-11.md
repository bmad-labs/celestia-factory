# Review — Edge Cases Hunter, round 2 — Story 9.11

Date: 2026-12-05. Lens: Edge Cases Hunter only. Branch `feat/9-11-user-words`.
Object: `git diff 1057388..1848f05`. Context: `git diff 6d9e69c..1848f05`.
Round-1 triage: `triage-9-11-r1.md`. Code read at `1848f05` from a clean `git archive`.

Method: traced every changed branch, then ran the rules under `runtime/` to measure the
Escalation context, and read `gh` 2.103.0 `pkg/cmd/pr/ready/ready.go` for the already-ready case.
A row is re-reported only when the round-1 fix is incomplete or not retry-safe; the reason is
stated in the finding.

## Findings

### F1 — high, real — A failed `ready_pr` after the approve push leaves the Plan PR impossible to merge

Location: `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:749-755`,
`:1965-1969`, `:734`.

```python
        head, before, after = self._approve(state, unit, decision)   # :749, pushes H1
        ...
        self._merge_pr(                                              # :755
...
        self._ensure_ready(state)                                    # :1967
...
            self._github.ready_pr(state.number)                      # :1969
```

`_approve` pushes the `approved_by:` commit at `:1954` (`self._git.push(...)`), so the PR head
moves from the approved `S0` to `H1`.

Failing scenario: the PO opens the Plan PR as a draft (RD-6), so `state.is_draft` is true on the
first merge. `_check_pr(state, S0)` passes at `:734`; `_approve` pushes `H1`; `_ensure_ready`
calls `gh pr ready`. A network error, a 5xx, or a lost answer raises `CF6xx` before the `try:`
that wraps `merge_pr`. The request fails and the PR stays draft. Every retry re-reads the PR at
`H1`, and `_check_pr(state, sha=S0)` raises `CF101` "ask again at the head SHA". A retry that
names `H1` finds no Decision Record at `H1` (`approves_plan` compares `sha` exactly,
`decision.py:70`), and `_approve` on `H1` would find the line already stamped. No automated path
merges it; manual recovery is needed. The same window already existed for `post_check_run` and a
refused merge; T2's fix adds a third trigger inside it, and this one fires on the normal draft
Plan PR.

Smallest fix: call `self._ensure_ready(state)` **before** `_approve` (at `:748`) so a ready
failure leaves the branch at `S0` and the retry is clean. Stronger: tolerate the runner's own
approve commit on retry, as `_own_done_commit` does for the Story path. One line plus one guard.

### F2 — medium, real — An inline review comment added after the review item is written is lost

Location: `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:196-198`,
`:366-367`; `runtime/celestia/shared/domain/rules/github_watch.py:230`.

```python
        if self._records.find_by_request_id(inbox_log(DM), item.request_id) is not None:  # :366
            return
...
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REVIEW}:{review.id}", fields, now)  # :230
```

Failing scenario: the User submits a review, the watch writes the `user-review` item, then the
User adds an inline comment on a changed line (GitHub lets a review and its inline comments be
submitted separately, and a later review round can add comments to the same review). The review
is not re-listed once the cursor passes its `submitted_at`; if it is re-listed (same second,
`>=`), `_inline_bodies` reads the new comment but the T1 first-item guard drops the rebuilt item.
Either way the inline comment reaches nobody. Also, when the body and the inline comments arrive
together, `review_item` joins the body first (`github_watch.py:228`) and the 4,000 cut can push
the inline comments past the cap.

Smallest fix: make each inline comment its own `user-review` item keyed by the comment id (add
the comment URL to `review_comments`), or key the review item by `review.id` plus a digest of
`text` when the text grew. The T1 first-item rule still applies to a body edit.

### F3 — medium, real — T3 caps one quote, not the Escalation context; 13 flags still overflow 20,000

Location: `runtime/celestia/shared/domain/rules/silver_review.py:97-109`, `:24-25`;
`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:468-473`.

```python
        lines.extend(_quote_lines(flag, quotes))          # :107, one 1,500-char quote per flag
        lines.extend([recommendation(flag), ""])          # :108
    return "\n".join(lines).rstrip()                      # :109
```

`escalation_context` prints a quote **per flag** and has no total bound. `quoted` caps each quote
at `QUOTE_CHARS = 1500` (`:25`), and two flags on one path print the same quote twice.

Failing scenario: measured with this code, 13 `always-review` paths with a full quote give a
21,232-character context; 14 give 22,860. `P_ESCALATION_OPENED.context` is
`_common.schema.json#/$defs/text` with `maxLength: 20000`. The record append refuses it with
`CF101` **after** `_ask_silver` posted the PR comment, so the Silver PR is never graded and a
retry fails at the same point. This is the aggregate half of r1 F2: T3's required fix (per-line
and per-quote caps, one huge line) is met, but the r1 scenario ("seven flags at 12 lines already
reach ~35,000") is not.

Smallest fix: cap the joined context at 20,000 with `ELLIPSIS`, and budget `QUOTE_CHARS` by
`len(flags)`; print each path's quote once, under the first flag that names it.

### F4 — medium, real — A draft PR that is not the Plan PR is silently marked ready and merged

Location: `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py:60`,
`:65-71`; `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1447`, `:1986-1989`.

```python
            draft=_draft(params.get("draft")),        # :60, no kind check
...
    def _draft(value: object) -> bool:               # :65
...
        if state.is_draft:                            # :1988
            self._github.ready_pr(state.number)       # :1989
```

Failing scenario: a User marks a Story PR (or a Retro PR) as draft to hold the merge, or a Dev
opens a Story PR with `draft: true` (the schema and `_draft` accept it for every kind). The merge
path reads `is_draft=True`, marks the PR ready, and merges it, overriding the hold. RD-6 makes
only the PO's Plan PR a draft. The `_ensure_ready(current)` in `_merge_story_pr:1447` also runs
outside its `try`, so a ready failure there is not mapped by `_merge_story_refused`.

Smallest fix: refuse `CF101` when `draft` is set and `kind != "plan"`; in `_ensure_ready`, mark
ready only a `plan/` head and refuse a draft on the Story/Retro path (`CF101`/`CF402`) instead of
silently clearing it.

### F5 — low, real — `assignee` still accepts an organisation or another user; only the shape is checked

Location: `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py:74-83`.

```python
    if not isinstance(value, str) or not LOGIN.match(value):    # :78
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            "assignee: one GitHub login, letters, digits and hyphens; use the User's `user_github_login`",
```

Failing scenario: the config value is an organisation (org names are login-shaped and pass
`LOGIN`), so `gh pr create --assignee <org>` fails with `CF6xx` after the branch push and the Plan
PR never opens. A different **user** login (a prompt-injected PO, or a skill bug) is accepted and
GitHub notifies that user with the PO's split question. The design says the value is the
`user_github_login`, "never a login it picks"; nothing enforces it. T4's required fix (boolean
`draft`, non-empty login) is met; the org case from r1 F3 remains.

Smallest fix: in `OpenPrUseCase`, when `assignee` is set, compare it case-insensitively with
`config.factory.user_github_login` and raise `CF101` naming `assignee` on mismatch. No extra
GitHub read. A `[bot]` login is already refused by `LOGIN`; that is correct for an assignee.

### F6 — low, theoretical — A review id and a comment id share the `user-review` request-id prefix

Location: `runtime/celestia/shared/domain/rules/github_watch.py:230`, `:242`.

```python
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REVIEW}:{review.id}", fields, now)   # :230
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REVIEW}:{comment.id}", fields, now)  # :242
```

Failing scenario: a review id and a conversation-comment id are different GitHub object types. If
they ever share a value on the same PR, the first item's request id matches the second and the T1
guard drops the second message silently. GitHub ids are globally unique in practice, so this is
theoretical.

Smallest fix: `f"{RUNNER}:{USER_REVIEW}:review:{review.id}"` and
`f"{RUNNER}:{USER_REVIEW}:comment:{comment.id}"`.

### F7 — low, theoretical — `_body` turns a JSON `null` body into the text "None"

Location: `runtime/celestia/shared/api/impl/github_gh_api.py:669-670`; new call sites `:292`
(`pull_reviews`), `:399` (`review_comments`).

```python
def _body(entry: Any) -> str:
    return str(entry.get("body", "")) if isinstance(entry, dict) else ""
```

Failing scenario: a review or issue whose JSON body is `null` yields `str(None)` = `"None"`;
`_words` sees words and the DM reads "None" as the User's answer. The current REST schema types
the review `body` as `string`, so this is theoretical (GHES or a changed field would trigger it);
the empty-body test uses `""` and passes.

Smallest fix: `value = entry.get("body"); return value if isinstance(value, str) else ""`.

### F8 — low, design gap — CF208 names no route for a Role that can neither plan nor escalate

Location: `runtime/celestia/utils/error_codes.py:71-78`;
`runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:49-51`.

```python
            "Ask the User on GitHub: the Plan PR for a split, or an Escalation your Role may open; "
            "a question in your pane reaches nobody"
```

Failing scenario: Dev, Validator and Architect may not open a Plan PR (`PR_KIND_ROLES`) or an
Escalation (`ESCALATION_ROLES`); for them the sentence names no route, so the deny is still a
dead end. This is the T6 defect for another Role set. The text matches the approved C15 clause
verbatim, so this is a design gap, not a code divergence, and AC 9.11-2 does not fail.

Smallest fix: build the sentence from `request.role` (the usecase has it): the Plan PR for the
PO; the Escalation for the DM/Review Lead/Operations Director; a named path for the others. Needs
a design clause first.

## Hunt checklist

| # | Scenario | Result |
| --- | --- | --- |
| 1 | Comment edited twice; first item kept, second edit lost | No finding. T1 guard keeps the first item and advances the cursor. The spec's deferred row accepts "the Agent sees the words the first watch read". |
| 2 | Review edited | No finding. Same rule; the review id keys the item and the cursor still advances. |
| 3 | Inline comment added after the review | **F2**. |
| 4 | Draft PR whose `ready_pr` fails, then retries | **F1**. |
| 5 | PR already ready | No finding. `_ensure_ready` skips when `is_draft` is false; `gh` 2.103.0 `pr ready` on an already-ready PR prints a warning and exits 0 (`ready.go`), so even a stale flag is safe. |
| 6 | Draft that is not the Plan PR | **F4**. |
| 7 | `assignee` with an org or a bot | **F5** for an org and another user. A `[bot]` login fails `LOGIN` (brackets), which is correct. |
| 8 | Login with a space | No finding. `LOGIN` refuses it with `CF101`. |
| 9 | 4,001-character body with an emoji at the boundary | No finding. `user_words` cuts at 3,999 code points plus `…` = 4,000; Python `str` never splits a surrogate pair, and `jsonschema` `maxLength` counts code points. A ZWJ/VS16 sequence can split between code points but stays valid text. Cosmetic only. |
| 10 | Minified 300 KB line | No finding for one line. `_cut_line` 200, `QUOTE_CHARS` 1,500. The aggregate is **F3**. |
| 11 | Settings template rendered twice | No finding. `render_settings` is a pure placeholder replace; the output goes to `<agent_id>.json` under the rendered folder, separate from the template. A second render of the template is identical; a render of a rendered document is a no-op (no placeholder remains), and no caller does that. |
| 12 | CF208 deny from a Role with no escalation right | **F8** (design gap). |

## Round-1 rows

Not re-reported: T1, T5, T6, T7, T8, T9, T10, T11 (fixed as required). T12 and T13 accepted.
Re-opened with evidence: T3 (F3, aggregate remains), T4 (F5, org/other-user remains), T2 (F1,
the new ready step is not retry-safe).
