# Review — Edge Cases Hunter, round 3 — Story 9.11

Date: 2026-12-05. Lens: Edge Cases Hunter only. Branch `feat/9-11-user-words`.
Object: `git diff 1848f05..7d641b1`. Context: `git diff 6d9e69c..7d641b1`.
Round-2 triage: `triage-9-11-r2.md`. Code read at `7d641b1` (`git rev-parse --short HEAD`).

Method: traced each changed branch, then ran the changed rules and use cases against the fixtures to
measure the claims: the retry of a ready failure (`_request` with the default id), the upgrade of an
old-key review record, a persistent inline fault over three loops, the 13-flag context, a 44-flag
comment, and the truncation index. A round-2 row is re-opened only where its fix does not hold.

## Findings

### F1 — high, real — A ready failure is replayed forever: the retry never calls `ready_pr` again

Location: `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:299`, `:389`, `:737`;
`skills/factory-delivery-manager/SKILL.md:232-233`; test `test_execute_request_usecase.py:647`.

```python
        earlier = self._outcome_of(submitted.id)                              # :299
...
            if record.kind == REFUSED and record.fields.get("code") == ErrorCode.PLAN_INVALID.code:  # :389
```

The DM's request id is deterministic per PR and head: `delivery-manager:request:merge:<pr>:<sha12>`
(skill `:233`). `_outcome_of` replays every `request.refused` for that id **except `CF610`**. A
`ready_pr` failure (`gh pr ready` answers `CF501`/`CF502`, not `CF610`) is therefore final for that id.
The Plan section (`:320-326`) names no id of its own, so the only merge pattern the skill pins is the
one that traps the retry.

Measured on this tree: with `world.github.ready_error = CF501` and the default request id, the first
call answers `CF501` and fires `ready` once. The second call, same id, answers the stored `CF501` and
fires no second `ready` (`events == ['ready']`). The Plan PR stays draft; the branch stays at `S0`;
no path in the DM's documented retry reaches `_ensure_ready` again. The P2 fix is correct in order but
unreachable through the caller it was written for.

The new test hides this because it invents `request_id="delivery-manager:request:merge:retry"` at
`test_execute_request_usecase.py:647`. With the default id, that test fails.

Smallest fix: treat the transient GitHub codes as retryable in `_outcome_of`, the way `CF610` is (for
example `code in {CF610, CF501, CF502}`), or state in the DM skill that a retry after a cut call uses a
new request id. The first needs one design clause; the second needs one skill line.

### F2 — medium, real — A draft Story PR refuses after the head push and skips `_hand_back`

Location: `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1440`, `:1449`, `:1069-1072`.

```python
        self._ensure_ready(current, "Story")     # :1440, before the try
...
        try:                                      # :1449
```

`_done_commit` pushes the status commit at `:1071`, so the head is `H1`. `_ensure_ready` then raises
`CF101` **outside** the `try` that calls `_merge_story_refused` → `_hand_back`. The run is already
`merging` (`:1069`), which is exactly the state `_hand_back` exists to prevent
(`"a refused merge never strands the Story at 'merging'", :1477-1478`).

Failing scenario: the User converts a Story PR to draft as a hold and the DM asks for the merge. The
runner moves the run to `merging`, pushes the `done` commit, then refuses `CF101` every retry. The DM's
Gold-merge answer list (`SKILL.md:239-247`) has no `CF101`; the only `CF101` text in the skill
(`:326`) says "the `sha` you sent is not the PR's current head", so the DM re-reads the same head and
asks again. Nothing parks or returns the Story, and the status line says `merging` until the User
clears the draft by hand.

Smallest fix: run the draft check right after `_story_pr(state, story_id)` at `:1061`, before
`_merging` and `_done_commit`, so a held draft moves neither the head nor the run; keep the late
re-read as the retarget guard.

### F3 — medium, real — The upgrade re-announces every old inline comment to the DM

Location: `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:205-211`;
`runtime/celestia/shared/domain/rules/github_watch.py:245-256`.

```python
            for review in reviews:
                if review.id in fresh_ids or review.author.casefold() != wanted:
                    continue
                inline = self._inline_comments(pr, review)
                if inline is not None:
                    self._report_inline(pr, inline, review.pull_url, now, items, openers)
```

M1's key fix holds: an old record keyed `runner:user-review:PRR_kwDOA` still matches the node id, so
no review item is written twice. But the pre-9.11 `review_item` carried **no** inline bodies (and no
`text` at all); the inline split is new. On the first loop after the upgrade, every parked Silver PR
re-reads its whole review history and writes one new item per old inline comment, then wakes the DM.

Measured: a pre-9.11 record for review `PRR_kwDOA` plus one inline comment at the review of an
already-seen head produces a second item `runner:user-review:9001` and one `WakeAgentCommand` for the
delivery manager. The DM reads `text`, so it acts on a note the User wrote days ago: it can record a
second `silver-pr` decision or send the PR back to the Lab and spend a Review Cycle.

Smallest fix: on the first loop that runs this build, store `inline_since: <now>` in `github-watch.json`,
have `review_comments` return each comment's `created_at` (the adapter drops it today), and report a
non-fresh review's comment only when `created_at >= inline_since`. Comment time, not review time, so a
comment added later to an old review (M2) still arrives. A text-contains check cannot work: the
deployed item holds no `text` at all. The M1 test must cover an old-key record **with** an inline
comment, and the upgrade loop must write no item for it.

### F4 — medium, real — No ceiling on the inline retry, and every loop re-reads every past review

Location: `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:205-217`.

```python
                inline = self._inline_comments(pr, review)                 # once per non-fresh review
...
                min(skipped) if skipped else silver_last_seen(...)        # :215-216
```

Two faults compound. First, the second loop calls `review_comments` once for **every** review the User
ever wrote on the PR, on every 60-second loop, whether or not anything is new; a PR parked for a week
with ten review rounds costs 10 calls a minute forever, inside the GitHub App quota that every other
read shares. Second, a review whose inline read keeps failing pins `silver_moved` at its
`submitted_at` with no ceiling: measured over three loops, the document stayed at
`seen_until 08:30:00Z`, nothing was written and the warning repeated. No words are lost, but the PR's
window never advances and the read cost stays at its peak until the read succeeds.

Smallest fix: read `pulls/<n>/comments --paginate` once per PR per loop and match comments by
`pull_request_review_id` (the M2 alternative), or cap the retries and open a health problem when the
cap is spent.

### F5 — low, real — `_ensure_ready("Plan")` readies the PR before checks that can refuse

Location: `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:737`.

```python
        self._ensure_ready(state, "Plan")
```

Failing scenario: the Plan PR carries the split question as a draft; the DM asks for the merge; the
runner clears the draft, then `_check_paths` refuses `CF402`, `_refuse_running` refuses `CF401`, or
`_merge_inside`'s `_verdict` refuses `CF304`. Nothing merges, but the User's GitHub notification says
the PR is ready and the PO's draft hold is gone. The request is refused with a side effect on GitHub.

Smallest fix: move the call after `_check_paths`/`_refuse_running`/`_check_harmless` (and inside
`_merge_inside` after `_verdict`), still before `_approve`; the P2 retry-safety is unchanged because the
head has not moved at any of those points.

### F6 — low, real — The context cap cuts inside the last quote and drops its recommendation

Location: `runtime/celestia/shared/domain/rules/silver_review.py:112-114`.

```python
    return context[: CONTEXT_CHARS - len(ELLIPSIS)] + ELLIPSIS
```

Measured with 13 `always-review` flags and a full `QUOTE_CHARS` quote each: `len(context) == 20000`,
the cut lands inside flag 13's quote, the closing fence never prints (13 opens, 12 closes) and flag
13's `recommendation` is dropped. The DM reads a flag line and half a quoted block with no next step —
the failure J24 removed.

Smallest fix: cut at the last newline before the cap, and drop whole flags from the end (each printed
flag keeps its fence and its recommendation), rather than cutting the byte stream.

### F7 — low, real — `review_comment` has no total cap, so a wide always-review PR cannot post its ask

Location: `runtime/celestia/shared/domain/rules/silver_review.py:88-96`.

```python
    return "\n".join(lines)      # no total bound
```

`always_review_flags` yields one flag per changed path, with no count bound. Measured: 44 flags, each
with a `QUOTE_CHARS` quote, give a 68,370-character comment; GitHub's comment body caps at 65,536, so
`comment_once` refuses `CF502` after `_ask_silver` and the Silver grade cannot be published. The
constant comment at `:24` claims the character bounds keep the comment inside the cap; at 44 flags they
do not.

Smallest fix: apply the same `CONTEXT_CHARS`-style bound to `review_comment`, or budget `QUOTE_CHARS`
by `len(flags)`.

### F8 — low, real — An inline item points at the PR, not at the comment

Location: `runtime/celestia/shared/domain/rules/github_watch.py:254`.

```python
        "ref": pull_url,
```

The comment id is in hand (`:245`), and GitHub's anchor is `#discussion_r<id>`, so the link is
constructible. The DM reads `summary` "The User commented on Silver PR #n" and `ref` opens the PR; on
a PR with many threads it cannot find the line it must answer. The r2 F2 asked for "the comment URL";
this half is not met for inline comments.

Smallest fix: `"ref": f"{pull_url}#discussion_r{comment_id}"`.

### F9 — low, theoretical — A review with no `numeric_id` and a node id loses its inline words

Location: `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:429-434`.

```python
        review_id = review.numeric_id
        if review_id is None:
            try:
                review_id = int(review.id)
            except ValueError:
                return ()
```

`()` reads as "no inline comments": the review is written, the cursor advances, and the words are gone
for good. `GitHubGhApi.pull_reviews` always sets `numeric_id`, so this needs a caller that builds
`PullReview` without it (the fakes do). Returning `None` would retry and preserve the P1 rule.

Not a re-report of M5: M5 asked for the `FactoryError` half, which is now tested.

## Round-2 rows

Re-opened with evidence: P2 (F1: the ready fix is not reachable through the documented retry; F2: the
Story half refuses after the push). M1 is fixed for the review key (F3 reports the inline half only).
M2, M3, M4, M6 are fixed as required. Accepted, not re-reported: M5's remaining parts, L1.

## Hunt checklist

| # | Scenario | Result |
| --- | --- | --- |
| 1 | A ready failure, then the documented retry | **F1** (high). |
| 2 | An inline fault that persists for several loops | **F4**: cursor pinned, no ceiling, no health problem. |
| 3 | A review seen without its comments, then success | No finding. P1's rule holds; measured, the body and the comments arrive on the loop that succeeds. |
| 4 | A ready failure after the head push on a retry | **F2** for a Story; for a Plan no ready call follows the push (F1 covers why a retry cannot get there). |
| 5 | A Plan PR already ready | No finding. `_ensure_ready` returns before `gh pr ready`; `pr ready` on a ready PR exits 0. |
| 6 | A Story draft that is also a Plan kind | No finding. The merge kind comes from the head branch: `_check_plan_pr` refuses a `story/` head, `_check_retro_pr`/`_merge_plan` route on the prefix. |
| 7 | The old node-id key against a numeric id | No finding for the review key. The old record matches; the inline split still re-announces old comments (**F3**). |
| 8 | A total cap that cuts mid-emoji | No finding for validity: Python slices on code points and the schema counts code points. The cut's line/fence damage is **F6**; a split ZWJ sequence is cosmetic. |
| 9 | 13 flags with one huge quote | **F6**; the total is capped, the cut is not clean. |
| 10 | The `CF208` deny for the DM itself | No finding. The DM may raise an Escalation, and C16 names it; the deny is a route, not a dead end for the DM. F8's old design gap for Dev/Validator/Architect is unchanged and accepted. |
