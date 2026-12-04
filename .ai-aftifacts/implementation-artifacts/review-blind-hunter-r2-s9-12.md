# Blind Hunter — Story 9.12, round 2

Lens: Blind Hunter. Session `review-blind-hunter-r2-s9-12`.
Base `67de6ed`; object `56060a6..16fcaec`; head `16fcaec`. No file edited.
Finding floor: 123,758 bytes = 120.9 kB; `floor(sqrt(120.9) + 1) = floor(10.99 + 1) = 11`; `min(11, 10) = 10`.
14 findings.

Round-1 rows checked and not re-reported: T1 wiring is tested and fails when the argument is removed;
T3 staging `criterion` is refused; T4 the guard covers lookup, build and append; T5 both remedies are named;
T7 the `reviewing` move has a criterion test; T11 the head SHA is in the key; T13 the two ids keep their kind.
T2 and T6 are fixed for the case they named; F1 and F8 show what the fix did not cover.

---

## F1 — high — the two number rules never carry the output

`runtime/celestia/shared/domain/rules/quality_contract.py:296-301` (also `:291-293`)

```python
    if check.rule in ("min", "max"):
        passed = measured >= check.threshold if check.rule == "min" else measured <= check.threshold
        comparison = (">=" if passed else "<") if check.rule == "min" else ("<=" if passed else ">")
        return CheckVerdict(
            name, SUCCESS if passed else FAILURE, f"{measured:g} {comparison} {check.threshold:g}"
        )
```

**Wrong.** Only the failure branches that go through `_failed` attach `tail`. A failure decided by the
number — `min`, `max`, and `no-new` at `:291-293` — returns a bare `CheckVerdict`, so `tail` is empty.
Every shipped preset fails coverage this way (`installer/presets/python/quality.toml:12-15`, `rule = "min"`;
`diff-cover` exits 0 without `--fail-under`) and duplication the same way (`rule = "no-new"`). Measured with
the shipped rule:

```text
CheckVerdict(name='factory-quality/coverage-changed-lines', conclusion='failure', reason='40 < 80')
{'title': '40 < 80', 'summary': '40 < 80'}
```

The posted check, the `CF304` refusal and the DM `detail` then carry no line of the report that AC5 names.
The 64 KB tests pass because they use an exit-1 command.

**Smallest fix.** Build both returns from the same pair: keep the comparison as the reason and pass the
output as the tail, e.g. `_failed(name, f"{measured:g} {comparison} {check.threshold:g}", tail)`, and the
same for `no-new`. Add one test per rule whose command exits 0 and whose output has a report line.

---

## F2 — high — the Delivery Manager cannot read the detail the item promises

`runtime/celestia/modules/story/usecases/set_run_state_usecase.py:332-333`

```python
                "item": HEALTH,
                "ref": f"pr:{request.pr}:sha:{sha}" if request.pr is not None else f"sha:{sha}",
```

`runtime/celestia/modules/talk/models/presenters/inbox_presenter.py:35` (the item the DM reads)

```python
            text if isinstance(text, str) and text else None,
```

**Wrong.** Three breaks in one chain.

1. `agent.inbox` builds `InboxItem(id, time, item, ref, summary, text)`; `detail` is never copied, so the
   check's tail never reaches the DM's read.
2. `summary` is cut to 200 characters (`inbox.py:SUMMARY_LIMIT`), so any tail past about 150 characters
   is cut off before its lines start.
3. `ref` is not a record id and not a link, so the DM's documented read fails. Its own instructions say a
   `health` item names a digest: `skills/factory-delivery-manager/SKILL.md:486`
   ``the digest it names with `celestia records show` `--record health` `--id <ref>` ``. A `health` item
   for a review refusal also overloads the kind the digest owns (`SKILL.md:490`).

The record carries the tail (tests assert it); the consumer has no path to it. AC5's DM half does not land.

**Smallest fix.** Copy `detail` into `InboxItem` and its `to_data` (the schema already allows it), set
`ref` to a value the DM can resolve — a PR/checks link, or the id of the `inbox.item` record itself — and
teach the DM skill one sentence for a review-blocked item. Use `notice`, or a kind the digest does not own,
if the DM read must stay a pointer (D10).

---

## F3 — medium — the other `CF304` on a red check writes no item

`runtime/celestia/modules/story/usecases/submit_verdict_usecase.py:209-211`

```python
        refusal = review_refusal(checks, holdouts, request.sha, before.validated_sha)
        if refusal is not None:
            raise FactoryError(ErrorCode.REVIEW_NOT_READY, refusal)
```

**Wrong.** AC5 names the refusal, not one producer. The Review Lead's verdict runs the same gate and
raises the same `CF304` (a check re-run red after the `reviewing` move, or a verdict posted before it), and
that path writes no DM item. The item is attached to the caller, not to the fact. A wrong implementation
passes the AC5 tests because they drive `_reviewing` only.

**Smallest fix.** Move the item write next to the refusal — a small helper both use cases call with the
Story, PR and SHA — and add the verdict-path test.

---

## F4 — medium — the dedupe key ignores the reason

`runtime/celestia/modules/story/usecases/set_run_state_usecase.py:324`

```python
            request_id = f"runner:review-blocked:{request.story_id}:{sha}"
```

**Wrong.** T11 fixed the head, but the cause is still outside the key. At one SHA the evidence changes:
a result recorded after the first refusal, or a check that goes red later. The refusal text changes, the
lookup finds the first item, and the method returns; the DM never sees the new fact. The two new tests
cover "same review twice" and "two heads", never "same head, other cause".

**Smallest fix.** Add a short digest of `refusal` (or of the first failed check name) to `request_id`, and
test two refusals at one SHA with different text.

---

## F5 — medium — the strip runs before the unescape, so escaped tags survive

`runtime/celestia/shared/api/impl/github_gh_api.py:813`

```python
            return html.unescape(_HTML_TAG.sub("", value))
```

**Wrong.** The strip sees `&lt;img ...&gt;` as text and keeps it; the unescape then turns it into a live
tag. Measured:

```text
'&lt;img src=x onerror=alert(1)&gt;'  ->  '<img src=x onerror=alert(1)>'
```

This is the value that reaches the review prompt and the DM inbox, which is the reason the strip exists.
The new test only covers raw tags.

**Smallest fix.** `_HTML_TAG.sub("", html.unescape(value))` (strip after decoding), with an escaped-tag
test.

---

## F6 — medium — block tags join the words they separate

`runtime/celestia/shared/api/impl/github_gh_api.py:798`

```python
_HTML_TAG = re.compile(r"<[^>]*>")
```

**Wrong.** Every tag is deleted with no separator. A check that writes `<br>` or `</p>` has two lines
merged. The new test fixes the damage as expected output (`runtime/celestia/shared/api/impl/test_github_gh_api.py`):
`assert run.summary == "3 tests failed & moreE   assert 1 == 2"` — `more` and `E   assert` are one word now,
so the "last lines of output" that AC5 promises are corrupt.

**Smallest fix.** Replace the break/block tags with a newline first
(`re.sub(r"<br\s*/?>|</(?:p|div|li|pre|tr)>", "\n", value, flags=re.I)`), then strip the rest, then
unescape; change the test to expect `more` and `E   assert` on separate lines.

---

## F7 — medium — a criterion stands in for the Holdout Scenarios at the merge gate

`runtime/celestia/shared/domain/rules/pr_grade.py:81-83`

```python
    results = holdout_results(holdouts, sha)
    # Fail closed on no result: a Story whose Scenarios all went unrecorded proves nothing.
    all_passed = bool(results) and all(outcome.result == PASS for outcome in results.values())
```

**Wrong.** `holdout_results` now returns criteria too, so a Story that *has* Holdout Scenarios grades
**Gold** on criterion records alone: the hidden Scenarios never ran and nothing fails closed. T14 accepted
this for `CF304` only ("A Story that has Scenarios can pass `CF304` on a criterion record"); this diff
extends the same root to the merge to `staging`. The 5.6 gap is the cause, but the grade's blast radius is
larger than the triage row.

**Smallest fix.** Keep the accepted gap, but record it in T14's wording as the PR Grade too, or have
`pr_grade` require one Scenario result when the Story's `spec` names Scenarios — the plan read is already
in `_grade`.

---

## F8 — low — the refusal has no total cap

`runtime/celestia/shared/domain/rules/review_packet.py:94-99`

```python
    return ", ".join(
        _failure_line(run)
        for run in checks
        if run.status != COMPLETED or run.conclusion not in REVIEW_PASSING
    )
```

**Wrong.** T6 capped one check's tail at 1000 characters; the message is still `N x 1000`. Forty red
checks give a ~40 KB `CF304`, and the DM `detail` then loses every check after the fourth. The 64 KB test
uses one check, so it cannot see this.

**Smallest fix.** Cap the joined answer once, with the same named constants, and keep the count of the
checks it dropped.

---

## F9 — low — the packet still calls all of it a Scenario

`runtime/celestia/shared/domain/rules/review_packet.py:79` and `:146`

```python
    lines += ["", f"## Holdout Scenarios at {short}"]
```

```python
    return f"Holdout criterion {outcome.key}" if outcome.criterion else f"Holdout Scenario {outcome.key}"
```

**Wrong.** A Review Lead reads a `criterion 1-2-3: pass` line under a "Holdout Scenarios" heading, and a
failed criterion is called a "Holdout criterion" — a criterion is not a Holdout. The module docstring at
`:1-9` was updated; these two were not.

**Smallest fix.** `## Holdout and criterion results at <sha>` and `criterion <id> failed at <sha>`.

---

## F10 — low — the generic Retro refusal tells a quick unit to keep a file it has no

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1960` and `:1966-1972`

```python
        if offender == DM_SPRINT_STATUS and DM_SPRINT_STATUS not in tree:
```

```python
            f"PR {pr} changes {offender}; a Retro PR keeps `sprint-status.yaml`, adds or updates at "
```

**Wrong.** The "when it has one" wording was added to the deletion branch only. A quick-unit Retro PR
that touches one other path still reads "keeps `sprint-status.yaml`", its one impossible instruction —
the same defect T5 fixed for the review remedy. The `and DM_SPRINT_STATUS not in tree` test is also always
true when the offender is that path (`retro_pr_only` returns it only under that condition), so the branch
tests its own precondition.

**Smallest fix.** Give both messages the "when it has one" clause and drop the redundant condition.

---

## F11 — low — the fallback docstring states the opposite of the code

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:665-668`

```python
        The grade already fails closed on a plan it cannot read (`_drifted`), so an empty answer here
        keeps a retry from flagging packages the plan named.
```

**Wrong.** Returning `()` means no package is planned, so every new package flags. The fallback does not
stop a flag; it adds flags. The behavior is safe (more review, never less); the sentence is not.

**Smallest fix.** Say that an unreadable plan flags every added package on purpose, and that `_drifted`
refuses the grade first.

---

## F12 — low — a blank criterion counts as a proven fact

`runtime/celestia/modules/story/models/requests/holdout_result_request.py:42` and `:81-82`

```python
def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None
```

**Wrong.** `criterion: " "` is a non-empty string, so it passes the exactly-one rule, the schema
(`minLength: 1`, no pattern) and then `holdout_results`, which counts it as the proof the review gate
needs. The Scenario path cannot do this: its schema has a pattern. A whitespace id is not a proven
criterion.

**Smallest fix.** Strip in `_text` (`stripped = value.strip()`) and refuse an empty result.

---

## F13 — low — a third-party check's detail in `output.text` is dropped

`runtime/celestia/shared/api/impl/github_gh_api.py:810`

```python
    for field in ("summary", "title"):
```

**Wrong.** A GitHub check run has three output fields; the detail of a check that writes only `output.text`
(a tool or CodeQL action) is never read, so a red third-party check shows only its title in `CF304`. The
Factory's own runs write `summary`, so this is an outside-check gap, not the main path.

**Smallest fix.** Add `text` as the third candidate, after `summary` and `title`.

---

## F14 — low — the grade's docstring and comment still name only Scenarios

`runtime/celestia/shared/domain/rules/pr_grade.py:3` and `:82`

```python
Gold means the PR merges alone: every check finished green, every Holdout Scenario passed at the SHA, the
```

```python
    # Fail closed on no result: a Story whose Scenarios all went unrecorded proves nothing.
```

**Wrong.** `holdout_results` now counts criteria, so both sentences describe a rule the code no longer
applies. A reader trusts the docstring over the diff.

**Smallest fix.** Say "Holdout Scenario or criterion result" in both.

---

## Counts

| Severity | Count |
| --- | --- |
| high | 2 |
| medium | 5 |
| low | 7 |
| **total** | **14** |

Highest: F1 — the `min`/`no-new` failures of the shipped presets carry no output, so the `CF304` and the DM
item for a red coverage check name only `40 < 80`.
