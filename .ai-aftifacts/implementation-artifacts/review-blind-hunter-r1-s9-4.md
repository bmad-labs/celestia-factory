# Review — Blind Hunter, round 1, Story 9.4

- Lens: Blind Hunter only. No other lens used.
- Object: `git diff 48d90174..52d9c01f` on `feat/9-4-setup-story-reaches-main` (32 files, +1007/-60).
- Story: `epics.md:2298-2322`; CAP-4; AD-23, AD-7, AD-6.
- Model: deepseek-v4.1-flash, effort high. Session `review-blind-hunter-r1-s9-4`.
- No file was edited. This report is the only write.

Question asked of every hunk: **what wrong implementation still passes these tests?**

## Findings

### H1 — High — a refused sync loses the `done` forever, so AC-3 and AC-4 contradict each other

`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:254`

```python
        if previous is None or previous == head:
            return
```

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:127`

```python
                self._save(stored, moved, silver, plans, issue_cursor, main, now)
```

The `done` detector is a commit **range** (`previous..head`). `previous` is the watch cursor.
The watch saves the new `main` head in a `finally`, whatever the sync answered (its own comment:
"one head gets one sync (AD-7)"). So when a sync refuses with `CF609`, the cursor has already moved
to the head that holds the merged Setup Story. The DM then merges `main` into `staging` by hand and
runs the retry: `previous == head`, `_write_setup_done` returns at line 254, and the Story's `done`
is **never** written. No other writer exists: `_merge_story` refuses a `setup/` branch
(`execute_request_usecase.py:1190` calls `branch_is_ours` without `setup=True`).

Result: the exact AC-4 recovery (conflict, retry) silently drops AC-3 (`done` on `staging`). The
Story then stays `ready-for-dev`/`in-progress` on the plan and is re-dispatched. The same loss
happens for any Setup Story merged in a range whose sync failed after the merge (a non-409 push
error, an Escalation error, `DONE_DIFF_INVALID`).

Why the tests pass: every test starts from a clean cursor and one clean sync. No test runs a
refused sync and then a successful retry.

Smallest fix: make the detector a **state** check, not a range check — write `done` for every Setup
Story whose merged subject is reachable from `head` (or from `origin/main`) and whose spec on the
merged tree is not yet `done`, and drop the `previous == head` guard. A cheaper fix: persist the
last applied subject, or refuse to advance the cursor on `CF609` — but the watch's AD-7 rule forbids
that, so the state check is the honest one.

### H2 — High — AC-3's "no Ticket Tree file" lets a setup PR carry its own spec, and nothing else checks the PR

`runtime/celestia/shared/domain/rules/protected_path.py:181-182`

```python
        if role in LAB_ROLES and _matches(relative, TICKET_TREE):
            return _own_spec(relative, story_id)
```

`_own_spec` is not gated on the branch. On a `setup/…` branch a Dev PR may therefore carry
`.ai-aftifacts/implementation-artifacts/spec-<id>-*.md`, and `story_pr_offenders` returns no
offender for it. `TICKET_TREE` includes exactly that glob
(`protected_path.py:61`: `f"{IMPLEMENTATION}/spec-*.md"`). Every other Ticket Tree path
(`epics.md`, `sprint-status.yaml`, `.ai-aftifacts/specs/**`) is refused — only the Story's own spec
is exempt.

Nothing checks the files before the User merges:
- `pr open --kind setup` (`open_pr_usecase.py:72-116`) inspects no changed path for this kind.
- `story_pr_offenders` is called only from grading (`execute_request_usecase.py:478`).
- The User merges the setup PR on GitHub; a Bronze grade does not stop that.

The new test cannot catch it: `test_protected_path.py:644` passes `"setup/ci-workflow"` and a
sprint path, and the same assertion holds with `"story/4-4-build"` (compare line 576). It is
branch-insensitive, so it proves nothing about setup branches.

Smallest fix: in `_allowed`, before the Lab-Role exemption, add
`if branch.casefold().startswith(SETUP) and _matches(relative, TICKET_TREE): return False`
(`SETUP` already exists at line 94).

### M1 — Medium — the Escalation, the AC and the UAT all name a command the CLI refuses

`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:237-239`

```python
                        "merge main into staging by hand, push staging, then ask "
                        "`celestia request sync-staging` again"
```

`celestia request` is one command whose words are `("request",)`; a bare positional is refused:

```
InputError: sync-staging is not a flag of celestia request; run `celestia request --help`
```

(`runtime/celestia/shared/transports/cli/agent_command.py:170-171`). The shipped form is
`celestia request --action sync-staging --request-id <id>`. So the product text tells the DM to run
a command that exits `CF101`, and the case does the same:
`tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md:83`. `epics.md:2320` also writes
`` `celestia request sync-staging` ``; that literal form does not work either.

Why the tests pass: `test_sync_staging_handler.py:1364` asserts only
`assert "sync-staging" in ask.recommendation`, which is true for the invalid form.

Smallest fix: write `` `celestia request --action sync-staging` `` in the recommendation, in the
case, and (with `bmad-correct-course`) in `epics.md:2320`; assert the full flag form in the test.

### M2 — Medium — a retry with the same request id after `CF609` never runs the sync

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:397`

```python
            if record.kind == REFUSED and str(record.fields.get("code", "")) in RETRYABLE:
                continue
```

`RETRYABLE` is every `Status.FAILED` code plus `PLAN_INVALID` (line 171-173). `CF609` is
`Status.REFUSED` (`utils/error_codes.py:218-224`), so it is not retryable: a second request with the
same id answers the old refusal and never re-executes the sync. The CLI's own idempotency text says
"Retry with the same key after a cut call" (`agent_command_catalog.py:1015-1018`), and neither the
Escalation nor the case says to use a new id. The test only proves the new-id path
(`test_execute_request_usecase.py:5781`), so a wrong retry contract passes.

Smallest fix: add `ErrorCode.STAGING_CONFLICT` to `RETRYABLE` (the `CF610` precedent exists there
for the same reason: "repair it, then ask again").

### M3 — Medium — setup dispatch reuses the title slug, not the recorded branch

`runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:101-104`

```python
        slug = slug_of(story.title)
        reuse = (
            branch == setup_branch(slug) if story.kind == SETUP else branch_is_ours(command.story_id, branch)
        )
```

A `setup/<slug>` branch carries no Story id, so this exact string match is the only reuse rule. Two
cases break it:
- a plan title edit changes `slug_of(story.title)` while the branch keeps the old slug;
- the first dispatch took the spec slug (`line 114-115`: `slug = spec_slug(specs[0], …)`), so the
  branch is `setup/<spec-slug>`, not `setup/<title-slug>`.

Either way `reuse` is False on the next dispatch, so the worktree is trashed (`_trash`) and a second
branch is cut. The open PR, and any commit not on the branch, are orphaned, and the `done` then
names the wrong branch's merge. The feature flow is immune because the id is in the branch name.

Why the test passes: `test_dispatch_story_usecase.py:912` re-dispatches with the same title, and the
branch it sets is exactly `setup_branch(slug_of(TITLE))`.

Smallest fix: for a setup Story, reuse when `branch == recorded_setup_branch(self._snapshots,
worktree)` (the helper this Story already added in `own_branch.py:51`), falling back to the title
slug only when no record exists.

### M4 — Medium — every quick-flow setup Story is refused its `done`

`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:285`

```python
            if not done_commit.sprint_has_story(sprint_text, story_id):
```

`spec_pattern`/`sprint_status_done` both state that a quick-flow Story (id holds a dot) has no
`sprint-status.yaml` line (`done_commit.py:59, 70`). For such a Story `sprint_has_story` is False,
so `_done_on` logs and returns **before** writing the spec's `status: done`. A `kind: setup` Story
is schema-legal in a quick unit (`_common.schema.json:193-198`; `factory-plan.schema.json:75` places
no flow constraint). The test plan is `flow: project` only.

Smallest fix: skip the sprint gate when the id holds a dot (or compute `sprint_status_done` first
and only warn when the file holds a line for another Story).

### M5 — Medium — a setup PR is graded against `staging`, not `main`

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:653`

```python
        base = self._git.merge_base(self._gate, REMOTE_STAGING_BRANCH, sha)
```

A setup branch starts at `main`, and its PR base is `main` (`pr_base`), but the grade diffs from the
merge base with `staging`. Everything `main` gained since `staging` last merged it lands in
`changed`, so `always_review_flags`, `dependency_flags`, `_quality_flags` and `story_pr_offenders`
judge files the PR does not touch. A correct setup PR can be pushed off Gold by another Story's
workflow change, and a Silver Escalation would quote that other change
(`execute_request_usecase.py:494-498`).

Why the test passes: `_story_head` cuts the test branch from `staging`
(`test_execute_request_usecase.py:3178`: `start="staging"`), so the test never has the real
geometry. The bronze assertion holds for the sprint file alone.

Smallest fix: pick the base from the PR's branch or `state.base_ref` — `main` for a `setup/` head,
else `staging`.

### L1 — Low — the build-result PR proof accepts any `setup/` branch in any Story's worktree

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:323`

```python
        if not branch_is_ours(story_id, branch, setup=True):
```

`setup=True` is unconditional, and unlike push and `pr open` there is no `worktrees.json` `kind`
check here (compare `own_branch.py:63`). A feature Story's worktree left on any `setup/x` branch
would accept a PR at its head and write an `in-review` result for the wrong branch. Smallest fix:
read the worktree's recorded kind and pass `setup=True` only for a `kind: setup` entry.

### L2 — Low — the new Ticket Tree test does not depend on the branch

`runtime/celestia/shared/domain/rules/test_protected_path.py:644`

```python
    target = story_pr_offenders((sprint,), "4-4", "setup/ci-workflow", PRIORITIES, WIKI)
```

The assertion is identical for `"story/4-4-build"` (line 576). The test cannot fail because a setup
branch check is missing — which is how H2 passed review. Smallest fix: assert a path only a setup
branch could admit and a spec path a setup branch must refuse.

### L3 — Low — the case's PR read-back has no producer

`tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md:72`

```bash
gh pr view "$(jq -r '.data.number' "$RUN_DIR/evidence/pr-open.json")" --repo "$PRODUCT_REPO" \
```

No step writes `pr-open.json`; the Dev Agent opens the PR, and the case never captures that answer.
`claim.json`'s `.spec_path` (line 76) is likewise not a field the `run set` answer is shown to hold,
and the `|| true` hides it. Smallest fix: read the PR number from the DM's `build-result` record (or
`gh pr list --head setup/$SLUG`) and drop the `spec_path` read.

## Accepted, with a reason

- `_ask_to_merge` swallows every exception and only logs
  (`sync_staging_handler.py:244-245`). The health problem still opens, and the comment says so. AC-4
  would be silently unmet if the bus refused, but the health row is the documented fallback.
- The squash-subject detector and the `previous is None` (fresh install) case are recorded in the
  spec's `deferred:` list. H1 is not that: H1 is a loss inside the detector's own stated range.
- Two Setup Stories with the same title share one `setup/<slug>` branch, and a second `worktree add`
  of a checked-out branch fails. No test covers it; it needs a title collision to fire. Not raised
  as a finding because AD-7 fixes the branch name as `setup/<slug>`.

## Smell pass on this diff

Shotgun Surgery — no, the branch/kind decision is in one place per layer. Feature Envy — no; the
handler reads the plan through its repository. Data Clumps — one: `head`/`staging_sha` travel
together into `_ask_to_merge` and `_write_setup_done`; acceptable at this size. Long Method — no,
`_done_on` is 45 lines of one job. Duplicated Code — the `previous`/`head` guard repeats the
`_notify` guard's shape; not worth extracting. Primitive Obsession — `kind` stays a bare string, as
the existing plan/record code already does. Dead Code — none. Speculative Generality —
`branch_is_ours(..., setup=True)` (L1) is the one; it serves a caller that cannot tell the kind.

## Verified / not verified

Verified by reading the source at `52d9c01f` and reproducing the CLI refusal:
`params_from(("request","sync-staging",…))` raises `InputError`. Not verified: no test suite run and
no court — this lens reads the diff and the code it lands on.
