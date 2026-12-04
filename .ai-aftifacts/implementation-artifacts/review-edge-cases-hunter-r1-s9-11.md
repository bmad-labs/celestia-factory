# Edge Cases Hunter — Round 1, Story 9.11

Scope: `git diff b1c6633..1057388`, branch `feat/9-11-user-words`. Lens: edge-case path tracing only.
Context range: `6d9e69c..1057388`.
Method: read every changed hunk, then walk each boundary the Story claims to handle. The critical finding
was reproduced against the real `JsonlRecordRepository`; the rest are reasoned from the code and marked
real or theoretical.

Counts: **1 high, 1 medium, 7 low**. No file was edited.

---

## F1 — high, real — An edited comment body kills the whole GitHub watch

**Location:** `runtime/celestia/shared/domain/rules/github_watch.py:196`,
`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:333-338`

Quoted line (`github_watch.py:196`):

```python
        **_words(comment.body),
```

Quoted line (`watch_github_usecase.py:335-337`):

```python
        item = reply_item(issue, comment, opener, now)
        written = self._records.append(inbox_log(opener), item)
        return written if written.id == item.id else None
```

**Failing scenario.** The cursor is stored as the comment's own second (`last_seen`, `github_watch.py:158`).
`new_comments` treats a comment at the cursor second as new (`github_watch.py:148`, `>=`). The first loop
writes `runner:user-reply:<id>` with `text` = body A and saves the cursor at that second. The User then
edits the comment (fix a typo in an answer). The next loop re-reads the comment, builds the item with body B,
and `JsonlRecordRepository.append` sees the same request id with different content and raises
`REQUEST_ID_REUSED` (`jsonl_record_repository.py:74-78`, `CF104`). `_append_item` catches nothing, so the
error leaves `_watch_escalations` and `execute` (line 100) before `_save` (line 117). The cursor never
advances past that second, so **every following loop fails the same way**. The watch writes no items, rings
no Agent and never syncs `staging`, until the User restores the exact original text or the snapshot is
deleted. The same path exists for `plan_reply_item`, `silver_comment_item` and `review_item`
(`github_watch.py:208, 238, 226`), so a Silver review body edit does it too.

Reproduced with the real repository:

```text
second append raised: ErrorCode.REQUEST_ID_REUSED |
agents/delivery-manager/inbox.jsonl: request id runner:user-reply:1003 was used with different input;
use a new request id
```

**Smallest fix.** Guard the write with the pattern already used for issues (`watch_github_usecase.py:245`):
return the first item when the request id exists, or catch `REQUEST_ID_REUSED` and return `None`. Apply it in
`_append_item`, `_append_plan_item` and `_report_silver`.

**Note.** The spec defers this as accepted (`spec…:13`): "the Agent sees the words the first watch read".
That is true only if the second write does not raise. It raises, and takes the whole loop with it.

---

## F2 — medium, real — A quote has a line cap and no character cap

**Location:** `runtime/celestia/shared/domain/rules/silver_review.py:49-58` (`quoted`),
`:82-94` (`escalation_context`), `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:468-472`

Quoted line (`silver_review.py:56-58`):

```python
    if len(kept) <= QUOTE_LINES:
        return "\n".join(kept)
    return "\n".join([*kept[:QUOTE_LINES], ELLIPSIS])
```

**Failing scenario.** `QUOTE_LINES = 12` counts lines only. One added line of 300 000 characters (a vendored
minified file under an `always_review` glob, a generated bundle) gives a 300 KB quote. Two hard limits then
refuse:

1. `escalation_context` repeats the same path's quote once per flag, and the `escalation.opened` schema caps
   `context` at 20 000 characters (`_common.schema.json#/$defs/text`). Measured: one 300 KB line gives a
   300 227-character context, so `OpenEscalationCommand` fails the schema with `CF101` **after** the PR
   comment is already posted.
2. The PR comment carries the same quote, and GitHub caps a comment body at 65 536 characters. `gh` answers
   a refusal, `CF502`.

Either way the Silver PR is never graded. A retry re-posts nothing (`comment_once` finds its key) and fails
again at the same point. Even short lines add up: seven flags at 12 lines of 400 characters already reach
~35 000 characters of context.

**Smallest fix.** Cap the quote by characters, not lines: cut each kept line (for example 200 characters)
and cut the joined quote (for example 1 500 characters) with the same `ELLIPSIS`. Print one quote per path,
under the first flag that names it, so duplicate flags do not multiply it.

---

## F3 — low, real — `assignee` is any string, and nothing compares it with the configured login

**Location:** `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py:58`,
`runtime/celestia/shared/api/impl/github_gh_api.py:108-109`

Quoted line:

```python
            assignee=assignee if isinstance(assignee, str) and assignee else None,
```

**Failing scenario.** The schema gives `assignee` only `minLength: 1`, for every Role and every PR kind. A
typo, a whitespace-only value or an organisation login reaches `gh pr create --assignee <value>`, after the
branch is pushed. GitHub refuses it, `CF502` is raised, the Plan PR never opens, so the split question never
reaches the User. The docstring says `assignee` is "the `user_github_login` … never a login it picks", and
nothing enforces that.

**Smallest fix.** Add `"pattern": "^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$"` to the field, and refuse a
`draft` request whose `assignee` differs from `factory.toml`'s `user_github_login` with `CF101`.

---

## F4 — low, real — The new matcher test claims every template and skips `dev`

**Location:** `runtime/celestia/shared/domain/rules/test_render_settings.py:269-271`

Quoted line:

```python
@pytest.mark.parametrize("role", (*SHARED_ROLES, Role.VALIDATOR))
def test_should_match_the_pane_question_in_every_shipped_template_when_the_guard_is_rendered(role):
```

**Failing scenario.** `runtime/settings/` holds seven templates, `dev.json` included. `SHARED_ROLES` is five,
plus `Role.VALIDATOR` gives six. The `dev` template is never rendered by this test, so a Dev settings file
that loses `AskUserQuestion` passes the "every shipped template" assertion. Nothing catches it at launch
either: `broken_pins` / `_broken_hook_pins` (`render_settings.py:96-100`) check that the PreToolUse entry runs
the command, not which tools its matcher names. A Dev Agent would then ask in its pane unguarded.

**Smallest fix.** Add `Role.DEV` to the parametrize (or iterate `runtime/settings/*.json`), and have
`render_settings` merge `AskUserQuestion` into the PreToolUse matcher as it merges the holdout deny, so no
template can drop it.

---

## F5 — low, real — A flag path with a backtick or newline breaks the numbered line

**Location:** `runtime/celestia/shared/domain/rules/silver_review.py:108-110`

Quoted line:

```python
    return f"{number}. `{flag.flag}` at `{flag.path}`" if flag.path else f"{number}. `{flag.flag}`"
```

**Failing scenario.** `flag.flag` is a fixed constant, but `flag.path` is data: a changed git path, or a
`path` a Review Lead wrote into a `review.verdict` finding (`P_VERDICT.schema.json` allows any string of
`minLength: 1`). A path such as `` src/a`b.py `` closes the code span early and the line renders wrong. A
newline in a finding's `path` injects a line into the PR comment and the Escalation context.

**Smallest fix.** Escape or strip: replace backticks and collapse whitespace in `_flag_line` before wrapping
the path.

---

## F6 — low, real (pre-existing, touched function) — An issue with a title and no body ends the summary on a separator

**Location:** `runtime/celestia/shared/domain/rules/github_watch.py:282`

Quoted line:

```python
        "summary": summary(f"{hint}{ISSUE_SEPARATOR}{issue.excerpt[: max(0, budget)]}"),
```

**Failing scenario.** A User files an issue with a title only. `excerpt` is empty, so the DM's item reads
`"The User filed issue #63: Login is blank. Read it, then ask the PO for a fix Story. —"` (measured) and
holds no `text`. The Agent is told to read an issue that had nothing to read.

**Smallest fix.** Add the separator and excerpt only when `issue.excerpt` is non-empty.

---

## F7 — low, theoretical — A `null` body becomes the word `None`

**Location:** `runtime/celestia/shared/api/impl/github_gh_api.py:661-662`

Quoted line:

```python
def _body(entry: Any) -> str:
    return str(entry.get("body", "")) if isinstance(entry, dict) else ""
```

**Failing scenario.** The new call sites pass `_body(entry)` straight into `text`. If `gh` ever answers
`"body": null` for a comment or review, `str(None)` is `"None"`, and the item's `text` holds the word `None`
instead of the User's words. `gh` answers a non-null string for these fields today, so this is a guard
against a schema surprise, not an observed failure.

**Smallest fix.** Read the value, and return `""` unless it is a `str`.

---

## F8 — low, real — A retry finds the earlier PR and silently drops the new `draft` / `assignee`

**Location:** `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:94-96`

Quoted line:

```python
        existing = self._github.find_pr(request.branch)
        if existing is not None:
            return PullRequestPresenter(existing.number, existing.url, base)
```

**Failing scenario.** The PO opens the Plan PR without `draft` (a first, wrong call), sees the mistake and
retries with `draft: true, assignee: …`. The lookup answers the open PR, and the answer looks like success.
The PR stays ready and unassigned, so GitHub notifies nobody and the split question waits where the User does
not look. The spec's "the retry path is unchanged" claim hides this: the retry now also has to reconcile the
two new fields.

**Smallest fix.** Refuse `CF104`-style with a named message when the found PR's draft/assignee differ from
the request, or add a draft/assignee correction step. A refusal at least tells the PO.

---

## F9 — low, real — `draft` is accepted for every PR kind, and no path marks a PR ready

**Location:** `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py:57`,
`runtime/celestia/shared/domain/rules/agent_command_catalog.py:1176-1182`

Quoted line:

```python
            draft=bool(params.get("draft", False)),
```

**Failing scenario.** `draft` is not limited to `kind: plan`, for any Role. A Dev or Review Lead can open a
Story or Blueprint PR as a draft, and the merge path has no `gh pr ready` row. That PR then refuses every
merge. The spec's deferred item names the Plan PR only; the state is reachable from every kind.

**Smallest fix.** Refuse `CF101` when `draft` is set and `kind` is not `plan` (until a ready step exists), or
land the ready step in the same clause.

---

## Hunted paths that hold

- **A body of 4000+ characters:** cut at `WORDS_LIMIT = 4000`; the record and answer schemas both cap 4000.
- **Emoji:** slicing counts code points, the same unit JSON Schema `maxLength` uses. No split surrogate.
- **Invalid UTF-8:** `gh` output is decoded by `_json` before any field is read, so the failure predates this
  Story and is not a new path.
- **A comment edited twice / the cursor across a re-read:** only safe while the content does not change; F1
  is the failure.
- **A deleted comment:** the cursor is a max over the comments read, so a deleted comment cannot hold it; an
  item already written keeps the words it captured. No gap.
- **A review with no body / an issue with no body:** `_words` omits `text` (tested). F6 is the summary edge.
- **Two comments in the same second:** `>=` plus the comment id keys one item each; both are read. Holds,
  because their content does not change.
- **A Silver grade with zero flags:** not reachable — `pr_grade` returns `GOLD` when `ranked` is empty
  (`pr_grade.py:63-66`). `escalation_context` with empty flags stays a non-empty heading.
- **A denied `AskUserQuestion`:** the check runs before `is_write` and before `paths()`, so no missing path
  field can pre-empt it; it writes no alert by decision. Whether Claude Code runs `PreToolUse` for a
  *subagent's* tool call is not proven anywhere in this change (UAT `TC-9.11-01` is NOT RUN), so that path is
  unverified, not unhandled.

## Not covered by this lens

The draft Plan PR cannot merge (no `gh pr ready` row) is a known deferred item, so F9 only extends its
blast radius and is not counted twice.
