# Review — Blind Hunter, round 3, Story 9.5

Object: `git diff 90d8138d..c466acc2` on `feat/9-5-no-work-waits` (12 files, +254/−37). Context:
`git diff c1b09141..c466acc2`. Round-2 rows: `triage-9-5-r2.md`. Only this lens. No edits.

Lines are read from `git show c466acc2:<path>` (the working tree is on `feat/9-4`). I ran the four touched
test files in a detached worktree at `c466acc2` (120 passed), and probed `ps` and `_started_at` on this host.
No court was started; no product code was run.

## Findings

### M1 — MEDIUM — the start-time parse is locale-dependent, so the oldest-child sort silently falls back to pid order

`runtime/celestia/shared/api/impl/posix_process_api.py:46,94-97`

```python
            started = _started_at(fields[2])
```
```python
        return datetime.strptime(" ".join(text.split()), "%a %b %d %H:%M:%S %Y").astimezone()
```

`%a %b %d` is the `lstart` layout only under a C/POSIX `LC_TIME`. macOS `ps` formats `lstart` with the
caller's locale. Measured on this Mac (macOS 26.7.3, `LANG=en_AU.UTF-8`):

```text
$ ps -A -o pid=,ppid=,lstart= | head -1
    1     0 Tue  1 Dec 11:06:54 2026
$ LC_ALL=C ps -A -o pid=,ppid=,lstart= -p 1
Tue Dec  1 11:06:54 2026
```

`_started_at("Tue  1 Dec 11:06:54 2026")` answers `None`. Every child then sorts under
`datetime.max.replace(tzinfo=UTC)` (`:47`) and the sort degenerates to the `ps` index, which is pid order.
Probe with two children of pid 1, 09:00 and 08:00:

```text
children order (en_AU text): [200, 300]
children order (C text):     [300, 200]
```

So on a non-C locale Z6 is not fixed at all: `_oldest_child` names the lowest-pid child again, and AC3's
"its oldest child command" is false. The new unit test cannot catch this: `PS_TABLE` (`test_posix_process_api.py:11-16`)
hand-writes the C layout. Production is C today — `launchctl getenv LANG` is empty and the job sets only
`PATH` and `SSL_CERT_FILE` (`macos_launchd_api.py:48`, `runner_commands.py:79-80`) — but nothing pins it, and
a `--resume`/foreground runner or a User with a non-English system language opens the hole with no red test.

Smallest fix: pin the locale on the one call — `env={**os.environ, "LC_ALL": "C"}` — and add a `PS_TABLE`
line in the real macOS form (`Tue  1 Dec …`) so the test proves the parse, not the fixture. Accepting both
`"%a %b %d …"` and `"%a %d %b …"` also works for English names; `LC_ALL=C` is the smaller and safer one.

### M2 — MEDIUM — the PO's `SendMessage` review ask is unobservable when the Review Lead goes silent, and r3 removed the only escalator

`skills/factory-po/SKILL.md:366-369`, `:394-396`; `modules/clocks/usecases/run_health_digest_usecase.py:216-224`;
`shared/domain/rules/health_digest.py:130-148,151-189`

```markdown
   Manager, so use `SendMessage` for this review ask. Its `verdict` item still goes to the Delivery
   Manager, so wait on that answer and never recheck on a timer.
```

A direct message writes one `channel.message` (`observing/usecases/record_sent_message_usecase.py:61-69`),
never an `inbox.item`. Both new wait checks need an inbox item or a help request: `hung_sessions` reads
`unacked(self._records.records(inbox_log(...)))`, and `unanswered_help_requests` reads `help/requests.jsonl`.
A Review Lead that is live but never answers — busy on another PR, a turn lost, a message to a session that
then dies — therefore produces no `hung-session` and no `health-problem`. The PO waits on "that answer",
the DM waits for a `verdict` item that never comes, and the Plan PR sits: the story's own defect class.

`_report_unnamed` does not cover it: it fires only when the display name maps to no Agent
(`record_sent_message_usecase.py:57-60,94-99`), and the Term Set name maps whether or not a session runs.
The r2 text still allowed "`celestia help-request open` when the review is the blocker"; r3 forbids it, so
the help ladder's 5-awake-minute move-up — the one timer that would surface the silence — is gone for this
ask. (The `help-request` starts at the DM, which is Z2's reason; the DM then routes to the Review Lead, and
the ladder still moves the request up when nobody answers.)

Smallest fix: keep the ladder as the fallback — "if the Review Lead has not answered in 5 awake minutes,
open one `help-request` that names the PR so it moves up" — or add one digest row for a `channel.message`
whose receiver has no live session. The first is text-only and needs no new wiring.

### L1 — LOW — the `ProcessApi` contract still promises no order, but the digest now depends on "oldest first"

`runtime/celestia/shared/domain/apis/process_api.py:15-16`; `modules/clocks/usecases/run_health_digest_usecase.py:250-259`

```python
    def children(self, pid: int) -> list[int]:
        """The direct children of `pid`; empty when it runs none or is gone."""
```

`_oldest_child` takes the first pid that has a command, and its docstring now says "`ProcessApi.children`
answers oldest first". The Protocol does not say so. A second implementation, a fake, or a port to another
platform can return any order and AC3 breaks with no test red, because the usecase test injects
`children_of={PID: [9001, 9002]}` and never calls the sort.

Smallest fix: add "oldest first by start time" to the Protocol docstring, so the contract the new rule relies
on is stated where an implementer reads it.

### L2 — LOW — the digest re-declares the build-result names and reimplements the attempt rule without the head

`runtime/celestia/shared/domain/rules/health_digest.py:46-47,390-398`

```python
BUILD_RESULT = "run.build-result"
IN_REVIEW = "in-review"
```
```python
def _in_review_result(records: Sequence[Record]) -> bool:
    """True when the attempt's newest `run.build-result` after its claim says `in-review`."""
```

`shared/domain/rules/build_result.py:16-18` owns both constants (`BUILD_RESULT`, `IN_REVIEW`), and
`:53-89` already answers "does this attempt have a result", per head (`has_result`, `result_for_head`). The
new copy ignores `head`, so an `in-review` result recorded at an older commit still counts after the branch
moved, and the row can name a Story the Validator can no longer take at its head. Two copies of one rule
drift: this one already differs from the design's per-head result.

Smallest fix: import the two constants from `build_result` and reuse `result_for_head`/`has_result` with the
run's head; if head is deliberately not needed, say why in the docstring with a test that pins it.

### L3 — LOW — the PO's ask does not name the PR and the SHA that the verdict requires

`skills/factory-po/SKILL.md:366,394`; `modules/story/models/requests/submit_verdict_request.py:25-26`

```markdown
   missing one answers `CF401`. Ask the Review Lead for that review with one `SendMessage` to its display
```

```python
    pr: int
    sha: str
```

`celestia review verdict` refuses without `pr` and a full 40-hex `sha` (`_count`, `_commit`), and its key is
the SHA. The new sentence constrains only the addressee, not the content, so the Review Lead must rediscover
both. The DM's Story ask names them ("that names the PR, the SHA", `factory-delivery-manager/SKILL.md:194-195`).
A wrong head posts a verdict the merge cannot use (`CF101`).

Smallest fix: "one `SendMessage` that names the PR number and its head SHA".

### L4 — LOW — Z7's fix names the two new checks but gives neither an answer, and `blocked-session` has no legal one

`skills/factory-delivery-manager/SKILL.md:490-499`; `spec-9-5-no-work-waits-on-an-agent-that-cannot-take-it.md:121`

```markdown
1. Fix it yourself, when the work is yours: re-dispatch a claim whose Dev Agent session is gone, park a
   Story that waits for the User, or ask the right Agent to look at a failing `staging`.
```

The r3 edit added `blocked-session` and `hung-session` to the checks list (Z7) but left the three answers as
they were. For `blocked-session` every answer is wrong or forbidden: the Agent waits on a permission prompt,
so there is nothing to fix; "park a Story that waits for the User" ends a session the User is about to
answer; an Escalation is for a decision or a rescue (`## Ask the User`), and "a status update is not a
message to the User" (`## Write to the User`). The spec's AC6 PASS rests on "the DM `health` item is the
notice", which is an item to the DM. So the fix closed "the names are missing" but not "AC6's notice has no
instruction" — the row's stated harm.

Smallest fix: one line under the answers: "`blocked-session`: the prompt is the User's; ack the item when
the Agent moves. `hung-session`: read the item and command it names, then act on that item."

## Counts

- High: 0
- Medium: 2 (M1, M2)
- Low: 4 (L1–L4)
- Total: 6

## Verified as fixed (not re-reported)

Z1 (the early pass now itemes `new` from `agents` alone and passes that set to `_write`), Z2/Z3 (PO
`SendMessage`, Review Lead answers the asker), Z4 (`is_live` on `blocked-session` and on the `busy` filter),
Z5 (non-due tests for AC2/AC6), Z6 (the sort itself — its real-input proof is M1), Z7 (the two names landed).

## Still open from round 2 (not triaged then)

- r2 L1: the oldest-unacked-item clock in `hung_sessions` is still untested (`health_digest.py:173-177`).
- r2 L2: the DM Plan-PR sentence still covers the new-work-unit path, where no verdict is consumed
  (`factory-delivery-manager/SKILL.md:310-312`). Not in this round's diff.
- r2 L3: the canon still says a digest means "the 15-minute health script ran"
  (`designs/02-factory-records/health.digest.md:10`, `designs/README.md` record table), and `modules.md:125`
  still lists five checks. Not edited here.
- r2 L4: `(W2)` provenance still sits in three docstrings and one comment.

## Not verified

- No court, no live Review Lead turn, no real transcript mtime, no real registry entry whose lock is missing.
- The locale claim is measured with the host's `ps`; the runner's launchd locale was read with
  `launchctl getenv` and the plist writer, not by running the runner.
- The UAT case (`TC-9.5-01`) was not read against a live court; its Scenario 2 Given is the case owner's
  (r2 W10 note) and `waiting` never reaches the registry on this runtime (`session_health.py:53-57`).
