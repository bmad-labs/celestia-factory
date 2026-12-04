# Blind Hunter — Story 9.12, round 3

Lens: Blind Hunter only. Object: `git diff 16fcaec..254f261` on
`feat/9-12-gates-judge-the-real-thing`, context `67de6ed..254f261`. Round-2 fixed rows are not
re-reported unless the fix is wrong.

Finding floor: diff 152,468 bytes = 148.9 kB; `sqrt(148.9) = 12.2`; `+1 = 13.2`; `floor = 13`;
`min(13, 10) = 10`. Found 12.

Focus: the tail on every rule, the presenter detail, the whole-refusal cap, the package
normalization, the unescape/strip order, the newest-attempt rule, the separate caps.

## Findings

### F1 — HIGH — the second cap throws the stdout error away again

`runtime/celestia/shared/domain/rules/review_packet.py:131`

```python
    tail = capped_tail(run.summary or "")
```

**What is wrong.** `_paired` (`quality_contract.py:370`) writes up to 10 stdout lines plus 10
stderr lines into the check summary. `_failure_line` then caps that joined text a second time to
the last 10 lines / 1000 chars. One stdout error plus 10 stderr lines loses the stdout error. This
is exactly the case round-2 row S7 fixed. Measured on the shipped code:

```text
partner: stdout-error + stderr-1..10 -> CF304 "... — stderr-1\n...\nstderr-10"
```

`stdout-error` is gone from both `CF304` and the DM `detail`, so the two do not carry the check's
own summary (AC-5). `test_should_keep_the_stdout_error_when_ten_stderr_lines_follow_it`
(`test_quality_app.py:466`) reads the posted body only, so it stays green and hides the loss.

**Smallest fix.** Do not re-cap the posted summary. Keep `run.summary` whole in `_failure_line`
and rely on the 4000-char refusal cap. Move the 64 KB assertion to the whole-refusal cap, or
re-cap at the `2 * CHECK_TAIL_*` the writer allows.

### F2 — MEDIUM — the tag list misses common HTML elements

`runtime/celestia/shared/api/impl/github_gh_api.py:801`

```python
    r"</?(?:a|abbr|b|blockquote|br|code|del|details|div|em|h[1-6]|hr|i|img|ins|kbd|li|ol|p|pre|s|"
```

**What is wrong.** S5 replaced strip-all with a name list, but the list holds no `iframe`,
`object`, `embed`, `form`, `input`, `button`, `svg`, `math`, `video`, `audio`, `template`, `meta`,
`link`, `base`, `noscript`, `textarea` or `select`. Measured on the shipped regex:

```text
"<iframe src=x></iframe>" -> "<iframe src=x></iframe>"
"<svg onload=alert(1)>"   -> "<svg onload=alert(1)>"
```

The old `<[^>]*>` removed these; the new one keeps them. AC-5 wants HTML off the review prompt and
the DM. Both new tests cover `<script>` and `<nil>` only, so a wrong list still passes.

**Smallest fix.** Add the missing element names to the alternation and add one `<iframe>`/`<svg>`
case to `test_github_gh_api.py`.

### F3 — MEDIUM — the whole-refusal cap hides later red checks

`runtime/celestia/shared/domain/rules/review_packet.py:44`

```python
    return None if refusal is None else refusal[:REFUSAL_LIMIT]
```

**What is wrong.** Each failure line carries up to 1000 chars. Six red checks exceed 4000, so the
cut drops whole checks. Measured with six failing checks:

```text
len 4000  limit 4000
check-1 True ... check-4 True, check-5 False, check-6 False
```

`_not_passing` and `pr_grade._failed` promise "one answer names all of them instead of hiding the
second behind the first". The new test `test_should_cap_the_whole_refusal_when_six_checks_fail`
asserts only `len(refusal) == REFUSAL_LIMIT`, so an answer that names 4 of 6 passes.

**Smallest fix.** Give each failure line a share of the cap (for example `REFUSAL_LIMIT // count`,
or 300 chars) so every check name survives, and assert all six names in the test.

### F4 — MEDIUM — the DM keeps a stale refusal at one SHA

`runtime/celestia/modules/story/usecases/set_run_state_usecase.py:326`

```python
            if self._records.find_by_request_id(log, request_id) is not None:
```

**What is wrong.** The key is `runner:review-blocked:<story>:<sha>`, but the refusal at one SHA
changes. A move while CI still runs writes `factory-quality: in_progress` with no summary. The
later red move finds the key and writes nothing, so the DM never gets the check summary AC-5
names. A re-run of the same check name at the same SHA changes the summary the same way, and the
item keeps the old text. The "same review twice" test reuses one refusal, so it passes.

**Smallest fix.** Write the item only when the refusal names a failing check, or add a short cause
discriminator to the request id. The second option needs the design owner, because the record
says one item per (Story, head).

### F5 — MEDIUM — the retry tests cannot tell id order from list order

`runtime/celestia/shared/domain/rules/test_review_packet.py:296`

```python
        CheckRun("factory-quality/tests", "completed", "failure", 41),
```

**What is wrong.** The green retry (id 42) is the later tuple element, in both this test and
`test_pr_grade.py:322-326`. A `last-wins` implementation that never reads `CheckRun.id` passes
both. GitHub may list a superseded attempt in either order. Two `id=None` runs, and an older id
after a newer one, are untested, although `_attempt` has a branch for each.

**Smallest fix.** Put the green retry first (42 before 41) and add one pair whose ids run out of
list order. Add one pair with `id=None`.

### F6 — LOW — the gate comment now says the opposite of the code

`runtime/celestia/shared/domain/rules/pr_grade.py:78`

```python
    # Every Factory `factory-quality` run must be green: a second one cannot mask a red gate.
```

**What is wrong.** `checked = newest_checks(checks)` on line 75 drops the second gate run, so a
red gate followed by a green retry passes. That matches the spec ("one run per check name"), but
the comment and the plural `gates` promise a red gate is never masked. No test pins either
behavior.

**Smallest fix.** Rewrite the comment: the newest gate attempt decides.

### F7 — LOW — the tail's documented cap can double

`runtime/celestia/shared/domain/rules/quality_contract.py:374`

```python
    """A failed verdict with the already-capped output tail the grade reads as its summary."""
```

**What is wrong.** `_paired` caps each stream at `CHECK_TAIL_LINES` 10 and `CHECK_TAIL_CHARS`
1000, so `CheckVerdict.tail` and `output.summary` can hold 20 lines and 2001 chars.
`CHECK_TAIL_CHARS` (line 51) and the `CheckVerdict` docstring say 1000. No test pins the joined
length, so a writer that doubles the cap passes.

**Smallest fix.** State the per-stream rule in both docstrings, or name the joined total
(`2 * CHECK_TAIL_CHARS`) and cap the join with it.

### F8 — LOW — case folding joins case-sensitive Go module paths

`runtime/celestia/shared/domain/rules/risk_flags.py:111`

```python
    return re.sub(r"[-_.]+", "-", name).casefold()
```

**What is wrong.** `go.mod` module paths are case-sensitive. An added `github.com/Evil/Lib`
matches a planned `github.com/evil/lib` and raises no `unplanned-dependency` (RD-8). PEP 503, npm
and Cargo normalize case; Go does not. The two new tests are Python and dotted names only.

**Smallest fix.** Apply `casefold` only for the case-insensitive manifests (`*.toml`, `*.json`,
lock files); compare `go.mod`/`go.sum` names exactly. Add one Go pair.

### F9 — LOW — two independent 4000s, plus the schema's third

`runtime/celestia/modules/story/usecases/set_run_state_usecase.py:57`

```python
DETAIL_LIMIT = 4000
```

**What is wrong.** `review_packet.py:27` holds its own `REFUSAL_LIMIT = 4000`, and
`P_INBOX_ITEM.schema.json` caps `detail` at 4000 again. Change one and the DM item or the refusal
desyncs with no failing test.

**Smallest fix.** Import `REFUSAL_LIMIT` as the detail cap, or define one named limit used by both
layers.

### F10 — LOW — the tail is untested for `max` and `no-new`

`runtime/celestia/shared/domain/rules/test_quality_contract.py:260`

```python
    assert result == expected
```

**What is wrong.** `CheckVerdict.tail` is `compare=False` (`quality_contract.py:108`), so this
table asserts nothing about the tail. Only the `min` case (`test_quality_app.py:449`) pins S1. An
implementation that attaches the tail only in the `min` branch passes. No case covers `max`,
`no-new`, `no threshold`, or `unknown rule`.

**Smallest fix.** Assert `result.tail` in the table, or add app cases for a failing `max` and a
failing `no-new` check.

### F11 — LOW — the detail test is not a DM item

`runtime/celestia/modules/talk/usecases/test_read_inbox_usecase.py:199`

```python
    _item(records, "review-blocked", detail=detail)
```

**What is wrong.** `_item` writes `"to": "lab-1-dev"` and `"item": "help-reply"`, so the test
never reads a `health` item from the Delivery Manager's log. A presenter that exposed `detail`
only for the DM's `health` items would still pass the test whose name says "a dm item".

**Smallest fix.** Seed a `health` item for the Delivery Manager and read that inbox.

### F12 — LOW — a `>` inside an attribute leaves tag residue

`runtime/celestia/shared/api/impl/github_gh_api.py:802`

```python
    r"script|span|strong|style|sub|summary|sup|table|tbody|td|th|thead|tr|u|ul)\b[^<>]*>",
```

**What is wrong.** `[^<>]*` stops at the first `>`, even inside a quoted attribute. Measured:
`<a title="a>b">t</a>` becomes `b">t`, so a tag fragment still reaches the prompt.

**Smallest fix.** Let the attribute part hold quoted values
(`(?:[^<>"']|"[^"]*"|'[^']*')*`) before the closing `>`, with a test.

## Scope note

Only `16fcaec..254f261` is judged. The UAT evidence and the `2026-12-05-02` run folder are read as
context, not as code. No file was edited.
