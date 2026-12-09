# Story 9.22 blind hunter review, round 2

Range: `b961fdbf...c2081154` on `story/9-22-the-pr-an-agent-opened-is-a-fact-the-court-can-read`.
Read at `c2081154`. Fix commit `c2081154` (219 insertions, 20.4 kB diff).

Method: own copy `$TMPDIR/celestia-review-blind-9-22-r2/tree` from `git archive c2081154`. Read the
three round-1 reports, the ACs (`epics.md:2741-2756` at `c2081154`), the spec (status `in-review`), and
`report-9-22.md` (`## Round 2` / `## Review fixes`). Probes in the same folder: `probe.py` (key forms,
rule, end-to-end JSONL), `probe2.py` (128/129, whitespace, surrogate), `probe3.py` (bool `pr`). Ruff: clean
on the four changed product files. Targeted suites: 245 passed (five files), 358 passed (github_writes,
observing, delivery file, `test_display_names.py`). No VM, no `tests/uat/` edit, no planning edit,
nothing left running.

Counts: **0 high, 1 medium, 4 low**.

## Findings

### Medium

#### M1. The fix made the spec and the report contradict themselves about the retried Blueprint open

`spec-9-22-the-pr-an-agent-opened-is-a-fact-the-court-can-read.md:82` (at `c2081154`):

```markdown
- An existing PR (`:99-101`) returns before the open; it is not re-assigned (the assign happens at open).
```

`report-9-22.md:70`:

```markdown
The existing-PR return stays before the open, so a found PR is not re-assigned.
```

The same commit added, at `spec-9-22-the-pr-an-agent-opened-is-a-fact-the-court-can-read.md:152` and the report's `## Review fixes`, "an existing Blueprint PR
is assigned on a retry". The code now does exactly that (`open_pr_usecase.py:102-105`). So each artifact
states both the old and the new behavior. A reader of the Implementation Notes still believes M2 is open or
will reintroduce it; AGENTS.md section 3 says an artifact records what the system is, not its history.

Fix: replace the two sentences with the additive behavior and its test, e.g. "An existing open PR on the
branch returns before the open; for `kind == blueprint` the User is added with `assign` (`--add-assignee`)."
No code change.

### Low

#### L1. A lone surrogate in `to` still makes the notice fail, so the ring is lost for one more address form

`runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:170`:

```python
    return f"{head}{hashlib.sha256(request.to.encode('utf-8')).hexdigest()[:KEY_DIGEST]}"
```

`REQUEST_ID_SAFE.fullmatch` rejects a lone surrogate, so the digest branch runs, and strict UTF-8 encoding
raises. Probe (`probe2.py`, two calls, real `JsonlRecordRepository`): `to="\ud800"` → `items=0`, `wakes=0`,
`UnicodeEncodeError('utf-8', '\ud800', 0, 1, 'surrogates not allowed')`. A JSON tool input can carry
`\ud800`; the health problem is written first, so the sender sees a problem and no notice. That is the H1
failure the fix exists to remove, on one more input.

Fix: `request.to.encode("utf-8", "surrogatepass")` (or `errors="replace"`), and add the value to the
`test_should_write_one_notice_when_to_cannot_be_a_request_id` parametrize.

#### L2. The late ring names the proved PR only in the item; the pre-9.22 record still holds no `pr`

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:804-808`:

```python
        named = record.fields.get("pr")
        if not isinstance(named, int):
            named = pr
        if isinstance(named, int):
            text = f"{text} at PR #{named}"
```

AC 1 says "the record holds `pr`". For a record written before the field existed, the record is immutable
(the key cannot move), so the item is the only carrier. That is defensible, but neither the spec's AC 1 note
nor the report says it; round 1 M1 asked for "write a corrected record or state that the upgrade path keeps
no `pr`", and the fix does neither. No consumer reads the build-result `pr` except `_ring`, so the behavior
is safe; the artifact is silent on the limit.

Fix: state in the spec and report that a pre-9.22 record keeps no `pr` and the late item carries the proved
number; no code change.

#### L3. The touched `pr` guard still reads a bool as a PR number

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:807`:

```python
        if isinstance(named, int):
```

`isinstance(True, int)` is true. Probe (`probe3.py`, a record with `pr: true`): the DM summary is
`Story 4-5 build result: in-review at PR #True`. The write schema rejects a bool, so a hand-edited record is
the only source. Round 1 L8 asked for `type(pr) is int`; the fix moved the check into `named` and kept the
hole.

Fix: `if type(named) is int:` (and the same on the record value) or reject `bool` before the text.

#### L4. The new assign is not pinned to `BLUEPRINT`; removing the kind guard leaves the suite green

`runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:102-105`:

```python
            if request.kind == BLUEPRINT:
                # A retried N7 open returns the PR the first call made; the assign happens only at open,
                # so the User is added here too. `assign` is idempotent (AD-16).
                self._github.assign(existing.number, self._config.load().factory.user_github_login)
```

Probe: remove the `if request.kind == BLUEPRINT:` line (keep the assign) and run
`test_open_pr_usecase.py` → 55 passed. No test sends a story or plan request whose PR already exists and
asserts `github.assigned == []`, so a regression assigns the User to every existing PR while the suite is
green.

Fix: add `test_should_not_assign_the_user_when_a_story_pr_already_exists` (or plan), asserting
`github.assigned == []`. The comment's "AD-16" is also the wrong reference: idempotency comes from
`gh pr edit --add-assignee` (`github_gh_api.py:325-327`), not AD-16 (merge gate).

## Probed, no finding

- **The safe-key boundary.** With the real 36-char session, head is 68 chars. A 60-char safe address gives a
  127-char key; 61 gives exactly 128 and stays raw; 62, 128 and 129 digest to a 79-char key. All validate
  against `requestId` (`minLength 8`, `maxLength 128`, `^[A-Za-z0-9:._/-]+$`). `probe2.py` shows one item
  and one wake after two calls for 60, 61, 62.
- **Space, leading space, unicode, emoji, tab, newline, two spaces, `"- "`.** Each digests; two calls write
  one notice, one wake, no error. `"-"`, `"--"`, `" "`, `"\t"`, `"\n"`, `"  "` all answer `None` from
  `message_recipient` with one session (`probe.py`), so the dash fix holds for the whole whitespace class.
- **A 12-hex digest collision.** The tag is 48 bits. Two *random* unsafe addresses collide with birthday
  probability at ~2^24 addresses. A safe address can also be chosen equal to another address's tag, but the
  key includes sender and session, so only the same sender's own second notice can be lost, and the
  notice record has identical fields, so the JSONL store returns the first item instead of raising. Not
  reachable by accident; no finding. (If a hard guarantee is ever wanted, the safe form needs escaping, not
  a longer cut.)
- **Late ring for a pre-9.22 record.** `probe3.py` and
  `test_should_name_the_proved_pr_when_a_record_written_before_the_field_is_rung_late` produce
  `Story 4-5 build result: in-review at PR #42`. The fallback order (record int, then proof) is right.
- **An existing Blueprint PR.** `test_should_assign_the_user_when_a_blueprint_pr_already_exists` asserts
  `[(41, "phanes")]`. The real call is additive (`--add-assignee`), so a PR already assigned to someone else
  keeps that assignee and gains the User. That meets AC 3.
- **Empty `to`.** `message_recipient("")` still answers the sole session (round 1 L2, not fixed, blocked
  upstream by `RecordSentMessageRequest.from_params`). The dash fix is for the non-empty dash form; not
  re-filed.
- **The `pr` guard in `_write`.** `outcome.pr` is set only for `in-review` with a present proof; a
  blocked outcome keeps no `pr`. Unchanged and correct.
- **Layers (D18).** `hashlib` and `re` are standard library; `display_names.py` imports no I/O.

## Acceptance check, as read

| AC | Verdict | Why |
| --- | --- | --- |
| 1 record holds `pr`, item names `PR #<n>` | PASS on new records; item PASS on the late ring; record clause silent for pre-9.22 | L2 |
| 2 one `channel.message`; a miss keeps one problem and rings once | PASS on all probed shapes | L1 only on an unpaired surrogate |
| 3 a Blueprint PR is assigned | PASS at open and on a retried existing PR | L4 is coverage, not behavior |

## Verdict

**FAIL** — 0 high, 1 medium, 4 low. The four code fixes are right; the medium is the spec/report
self-contradiction the fix commit introduced, and the lows are one robustness gap, one silent upgrade
limit, one remaining bool guard, and one missing negative test.
