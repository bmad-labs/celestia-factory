# Review — Blind Hunter, round 3, Story 9.11

Lens: **Blind Hunter**. One question only: what could still pass while it is wrong?
Object: `git diff 1848f05..7d641b1` on `feat/9-11-user-words`; context `git diff 6d9e69c..7d641b1`.
No file was edited. Round-2 rows are not re-reported unless the fix is wrong or its proof does not hold.

Finding floor: the diff is 323,660 bytes ≈ 316 KB; N = min(floor(sqrt(316) + 1), 10) = min(18, 10) = 10.
This report has 11 findings.

Order of the review: the inline-fault retry and its seen-set, the ready-before-push order and a
retry, the stable review key, the later-inline path, the total context cap, the Plan-only ready rule,
and `CF208`. Each finding asks what the fix breaks or leaves reachable.

## Findings

### BH3-1 — high — the ready-failure retry is unreachable with the request id the caller is told to use

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:389`

```python
            if record.kind == REFUSED and record.fields.get("code") == ErrorCode.PLAN_INVALID.code:
                continue
```

`runtime/celestia/utils/error_codes.py:168`

```python
        "GitHub did not answer; call again with the same request id",
```

`runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:637`

```python
def test_should_leave_the_head_at_the_record_when_ready_fails_so_a_retry_merges(tmp_path):
```

What is wrong. P2's fix moves the ready call before the approval push, so a ready failure leaves the
Decision Record at the same SHA. But the retry that this enables cannot run. `execute` appends a
`request.submitted` record keyed by `request.request_id` (`jsonl_record_repository.py:75-78` returns
the first record for the same id), then calls `_outcome_of(submitted.id)` (`:299`). `_refuse` writes
a `request.refused` whose `request_ref` is that first submitted id (`:2021`). `_outcome_of` skips
only `CF610` (`:389`), so a same-id retry finds the stored `CF501` refusal and answers it without
running `_merge_plan` again. `CF501`'s own message tells the caller to do exactly that. The DM skill
fixes the merge id as `delivery-manager:request:merge:<pr>:<sha12>` (`skills/factory-delivery-manager/SKILL.md:233`),
so there is no documented retry id. The new test passes only because it invents
`"delivery-manager:request:merge:retry"`, an id the skill never names. In the real flow the Plan PR
stays unmerged after one transient ready failure. The same replay blocks a retry after the new
draft refusals (`CF101`) once the DM clears the draft.

Smallest fix. In `_outcome_of`, do not replay a refusal whose code has `Status.FAILED` (or name
`CF501` beside `CF610`), so "call again with the same request id" re-runs the path. Add a test that
calls twice with the same `request_id` and asserts the second call merges.

### BH3-2 — high — a draft Story PR is refused after the `done` commit is pushed

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1073`

```python
        head = self._done_commit(state, story_id, sha)
```

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1394`

```python
        self._git.push(self._approve_worktree, state.head_branch, self._app_token.current())
```

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1440`

```python
        self._ensure_ready(current, "Story")
```

What is wrong. M4's rule refuses a draft Story PR, but the check sits in `_merge_story_pr`, which
runs after `_done_commit` has already committed and **pushed** the status-only commit. A draft Story
PR (the User's hold on GitHub) therefore receives a new head whose spec and `sprint-status.yaml` say
`done`, and the request then fails with `CF101`. The run stays at `merging`. The canon note in
`_merge_story` says "a refusal that changes nothing", and this refusal changes the PR. The test
`test_should_refuse_a_draft_story_pr_and_name_the_kind_when_the_merge_asks` asserts only that no
check or merge event was posted (`_story_merge_events(world)[1] == []`); it never reads the branch
head, so the push passes unseen.

Smallest fix. Call `self._ensure_ready(state, "Story")` on the first `state` read in `_merge_story`,
before `_done_commit` (keep the re-read check for the retarget). Add an assertion that the head did
not move when the draft is refused.

### BH3-3 — medium — a refused Plan merge clears the User's draft first

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:737`

```python
        self._ensure_ready(state, "Plan")
```

What is wrong. The ready call is placed before `_git.fetch`, `_merge_base`, `_check_paths`,
`_refuse_running`, `_check_harmless` and `done_diff_only` — every one of which can refuse at
`:739-754`. A draft Plan PR (RD-6's split question, which is how GitHub notifies the User) is marked
ready, and the request is then refused (for example `CF401` when it moves a running Story's spec).
The User's hold is gone, the PR now shows ready for review, and no merge happened. P2 only required
"before the approval commit moves the head", not before the checks.

Smallest fix. Move the call to immediately before `self._approve(...)` (`:752`). It is still before
the push, and no refusal can now clear the draft.

### BH3-4 — medium — the later-inline path re-reads history on every loop and re-wakes old comments

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:205`

```python
            for review in reviews:
```

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:208`

```python
                inline = self._inline_comments(pr, review)
```

What is wrong. The loop walks every user review that is not fresh, and calls `review_comments` for
each, on every 60-second tick, for every parked Silver PR, with no cursor of its own. Cost grows with
the PR's whole review history and never shrinks. Worse, this is the upgrade path: before this round
one inline comment was folded into the review item's `text` under the review's node id. The review
key is preserved (M1, correct), but each inline comment is a **new** key (`runner:user-review:<comment id>`)
that no old record holds. The first watch after deploy therefore writes one item per historical
inline comment on every parked Silver PR and wakes the DM once per comment, which can re-open
decisions the User already answered. The new later-comment test covers one review, one comment, one
loop, so it cannot see this.

Smallest fix. Keep a per-PR inline cursor in the watch snapshot (last review id read, or last comment
id), and re-read one PR's inline comments from that point instead of every review every tick. Seed
the cursor at the highest existing inline comment id on upgrade, so old comments are not re-reported.

### BH3-5 — medium — the inline-comment item key shares a namespace with the PR conversation comment

`runtime/celestia/shared/domain/rules/github_watch.py:242`

```python
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REVIEW}:{comment.id}", fields, now)
```

`runtime/celestia/shared/domain/rules/github_watch.py:258`

```python
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REVIEW}:{comment_id}", fields, now)
```

What is wrong. `silver_comment_item` keys on an `issuecomment-<n>` id (`github_gh_api.py:174` reads
`_comment_number`), and `inline_comment_item` keys on a pull-request review comment id. These are
different GitHub id sequences. Both now write `runner:user-review:<number>` into the DM inbox, and
`_report_silver`'s first-wins guard turns a collision into a silent drop: the second of the two
comments is never written and no one is told. This is a new collision surface: before this round an
inline comment was not its own keyed item. The Story exists to stop exactly this loss.

Smallest fix. Namespace the key by source, for example `runner:user-review:inline:<comment_id>` and
`runner:user-review:pr:<comment.id>`. No migration is needed: both are new in this round except the
PR comment, whose key is unchanged if it keeps the old form.

### BH3-6 — medium — a review with no numeric id is reported wordless instead of retried

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:433`

```python
            except ValueError:
                return ()
```

What is wrong. `_inline_comments` answers `None` for a read fault (retry), but `()` for "the review
has no numeric id and its id is not an integer". `()` means "read fine, no inline comments": the
review item is written without its inline words, the review is added to the cursor, and every later
loop takes the same branch again (the later path re-calls and returns `()`). The docstring promises a
failed read "instead of writing a wordless item and marking the review seen", but this arm does
exactly that, permanently. It is reachable from any adapter written to the current Protocol, whose
`pull_reviews` docstring still describes the node-id-only `gh pr view --json reviews` read
(`shared/domain/apis/github_api.py:85`), so a conforming new adapter sets no `numeric_id`.

Smallest fix. Return `None` here (retry), or skip the review with the warning and keep it out of the
cursor; never map "cannot name the review" to "no comments". Then update the Protocol docstring to
the REST read that carries `id`.

### BH3-7 — medium — the total context cap drops whole flags and their next step with no count

`runtime/celestia/shared/domain/rules/silver_review.py:114`

```python
    return context[: CONTEXT_CHARS - len(ELLIPSIS)] + ELLIPSIS
```

What is wrong. The cap is a blind character cut. With the 13-flag case that motivated M3, the cut
falls inside a flag's fenced quote: the last one or two flags lose their code, their
`recommendation`, and any sign that they existed. The Escalation's question and recommendation say
"Read each flag's code and its next step" (`execute_request_usecase.py:589`), so the User is told to
read instructions that were removed. `…` marks truncation but not how many flags are missing. The
test asserts only `len <= CONTEXT_CHARS` and the trailing `…`. For an Escalation whose whole purpose
is that the User reads every risk, a silent partial list is the wrong shape.

Smallest fix. Cut at a flag boundary and append a line naming how many flags were left out (for
example "3 flags omitted; read the PR comment"), or lower the per-quote budget so the flag count that
can occur fits the cap. Assert the omitted count in the test.

### BH3-8 — low — the inline read no longer catches `ValueError`, so one bad page fails the whole tick

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:437`

```python
        except FactoryError as error:
```

`runtime/celestia/shared/api/impl/github_gh_api.py:527`

```python
            document, index = decoder.raw_decode(output, index)
```

What is wrong. Round 2 caught `(FactoryError, ValueError)` here. The fix narrowed the catch to
`FactoryError`, but `_documents` calls `raw_decode` without a guard, and a truncated or malformed
page raises `json.JSONDecodeError` (a `ValueError`). That now escapes `_watch_silver`, and the watch
saves no cursor for the pass, so a single bad inline page repeats every tick. The old behaviour (drop
one review) was wrong for words; a whole failed poll is also wrong.

Smallest fix. Catch `(FactoryError, ValueError)` and answer `None` (retry that review next loop).
Optionally make `_documents` raise `FactoryError` for a malformed page so one contract covers both.

### BH3-9 — low — `CF208` now names a route two Roles do not need and none can ask for

`runtime/celestia/utils/error_codes.py:75`

```python
            "Ask the User on GitHub: the Plan PR for a split, or an Escalation the Delivery Manager "
```

What is wrong. M6's required fix named the Delivery Manager, and the new sentence does. But the
Review Lead and the Operations Director may open an Escalation themselves
(`shared/domain/rules/escalation.py:30`), and the sentence now tells them the Delivery Manager raises
it. For a Dev, Architect or Validator, "the Delivery Manager raises" is correct but never says how to
reach the DM, so it is not an action the reader can take. The two tests that read the constant
(`test_check_tool_use_usecase.py:739`, the skill text) derive from the same sentence, so the fix
cannot fail them.

Smallest fix. "an Escalation your Role may open, or one the Delivery Manager raises for you". Keep
the design sync test on the literal.

### BH3-10 — low — a permanent inline fault holds the PR cursor forever with no signal

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:215`

```python
            silver_moved[pr] = (
                min(skipped) if skipped else silver_last_seen(fresh_comments, tuple(reported), since or now)
```

What is wrong. The retry is unbounded and silent: a review whose inline read always fails (a `403` or
`404` from `reviews/<id>/comments`, or a wrong numeric id) keeps `skipped` non-empty, so the cursor
never advances past that review. Every tick re-reads and re-scans from that time, logs one warning,
and never delivers the review body — which read fine. No alert, no cap, no record tells the DM that
a review is stuck. `_inquire`/`guard.alert` exists for other stuck paths.

Smallest fix. Count the failures per review in the snapshot; after a small cap, deliver the review
body alone with a named missing-inline note and write a `guard.alert`, then advance the cursor.

### BH3-11 — low — the "leave the head" assertion is a tautology

`runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:651`

```python
    assert approved == world.head
```

What is wrong. `approved` is captured from `world.github.state.head_sha` before either call, and
`world.head` is a separate attribute that the failing ready call cannot change. The assertion is true
whatever the implementation does. The test's name claims the head was left at the record; only the
second call's success proves that, and it proves it indirectly. The same pattern hid the push in
BH3-2.

Smallest fix. After the failed call, read the origin branch head with `run_git("rev-parse", ...)` and
assert it equals `sha`; or delete the line and say in the docstring that the merge on retry is the
proof.

## What the fixes get right

- The retry/seen-set split is sound: a failed inline read writes neither the review nor its comments,
  the review is left out of `silver_last_seen`, and `min(skipped)` can never move the cursor
  backwards because `new_reviews` selects `>= since`. The fault-then-success test proves the retry.
- The review key is the node id again, with the numeric id only for the inline read, and the old-key
  test seeds a real node-id record. M1 holds.
- `user_words` keeps the cut inside the 4000 cap and `_words` omits an empty `text`; the schema's
  `minLength: 1` is respected.
- The total-cap constant matches `_common.schema.json#/$defs/text` (`maxLength: 20000`) and the
  truncation is exactly 20 000 characters including the marker.
- The Story and Retro draft refusals name the kind, and a non-draft merge still calls no `ready_pr`.
