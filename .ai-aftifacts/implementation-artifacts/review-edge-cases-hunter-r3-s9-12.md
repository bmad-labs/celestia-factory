# Edge Cases Hunter — Story 9.12, round 3

Lens: pure path tracer. Only unhandled boundaries. No praise, no severity of style.
Base `16fcaec`; reviewed head `254f261`; context `67de6ed..254f261`.
Round-2 rows S1–S11 are not re-reported. Only a wrong fix is reported.

## Findings

| Id | Severity | Real | Location | One line |
| --- | --- | --- | --- | --- |
| E1 | medium | yes | `quality_contract.py:368-370`, `review_packet.py:128-132` | Paired tail is capped twice, so 10 stderr lines still push stdout out end to end |
| E2 | medium | theoretical | `review_packet.py:79-93` | Two runs with no `id` tie at `-1`; the last listed wins, so a red gate can vanish |
| E3 | medium | yes | `risk_flags.py:110-111` | `-_.` are folded for every ecosystem, so an npm plan `a-b` excuses `a.b` |
| E4 | medium | yes | `health_digest.py:124-134`, `lesson_evidence.py:52-55` | Superseded red runs still raise `staging-failing` and fail lesson evidence |
| E5 | low | yes | `github_gh_api.py:817-820` | A summary of pure tags returns `""`; the title fallback never fires |
| E6 | low | yes | `quality_app.py:203,225` | A timed-out check throws away the partial output that names the hung test |
| E7 | low | yes | `review_packet.py:27`, `set_run_state_usecase.py:57` | One schema limit (4000) is written as two unrelated constants |

### E1 — the S7 fix does not survive the read-back

`quality_contract.py:368-370`:

```python
def _paired(stdout: str, stderr: str) -> str:
    """Each stream capped on its own, stdout first, so stderr cannot push stdout's error out."""
    return "\n".join(part for part in (capped_tail(stdout), capped_tail(stderr)) if part)
```

`review_packet.py:128-132`:

```python
    line = _check_line(run)
    tail = capped_tail(run.summary or "")
    return f"{line} — {tail}" if tail else line
```

`CHECK_TAIL_CHARS = 1000` (`quality_contract.py:51`).

Failing scenario, measured with the real functions:

- stdout = 10 lines × 90 chars, stderr = 10 lines × 90 chars, `min` check, threshold 80.
- `verdict(...).tail` = 1799 chars, 20 lines. The posted `summary` is 1799 chars, above
  `CHECK_TAIL_CHARS`, against the comment at `quality_contract.py:48-51` that "both ends cap it to
  one readable answer".
- The reader caps it again, from the end: `review_refusal` = 973 chars, `STDOUT-9` absent,
  `STDERR-9` present, because stderr is last and `capped_tail` keeps the last 1000 chars.
- So `CF304` and the DM `detail` still carry no stdout line and no measured number. The reason
  (`40 < 80`) lives in `output.title`, which `_check_summary` never reads.

Smallest fix: give each stream half the budget in `_paired` (last 5 lines and 500 chars each), so the
joined text stays under `CHECK_TAIL_CHARS` and the reader's second cap trims only stderr's tail.
The S7 test (`test_quality_app.py:466-480`) asserts the posted summary only; add the read-back.

### E2 — id-less runs tie, fail open

`review_packet.py:87,92-93`:

```python
        if current is None or _attempt(run) >= _attempt(current):
...
    return run.id if run.id is not None else -1
```

Failing scenario, measured: two `factory-quality` runs, both `id=None`, one `failure` and one
`success`. Green listed last → `pr_grade` = **GOLD**; red listed last → **BRONZE**. The result
depends only on list order. The docstring says "a missing id is oldest", but two missing ids compare
equal, so the last one iterated wins.

`test_pr_grade.py:276` (`test_should_answer_bronze_when_one_of_two_gate_runs_is_red`) passes only
because the red entry is last; the same tuple with the order swapped grades Gold. So the test does
not prove what its name says.

`staging_readiness.py:79-97` already holds the same rule (`newest_runs`, `_is_newer`) with the same
tie. This fix added a second copy instead of importing it, so the two can diverge.

Smallest fix: dedupe only a name whose runs all carry an `id`; keep every run when any `id` is
missing (fail closed), and reuse `newest_runs`. Add ids to the two-gate test.

### E3 — one normalization for every ecosystem

`risk_flags.py:110-111`:

```python
def _package_name(name: str) -> str:
    """A package name as the ecosystems compare it: case-folded, and runs of `-`, `_` and `.` as one `-`."""
    return re.sub(r"[-_.]+", "-", name).casefold()
```

PEP 503 makes `.`/`-`/`_` equivalent for Python only. npm and Go treat them as different names.
Failing scenario: plan names `lodash-merge`; the PR adds `lodash.merge` (a real, different npm
package). Both normalize to `lodash-merge`, so `_package_name(name) not in named` is False and no
`unplanned-dependency` flag is raised. A dot/hyphen typosquat reaches Gold.

Smallest fix: pass the manifest kind and normalize only for `pyproject.toml`, `poetry.lock`,
`uv.lock`; compare raw names for `package.json`, `package-lock.json`, `go.mod`, `go.sum`.

### E4 — the newest-attempt rule reaches 3 of 6 readers

`health_digest.py:130-134`:

```python
    return tuple(
        Problem(STAGING_FAILING, check.name, f"{check.name} ended {check.conclusion}")
        for check in checks
        if check.conclusion is not None and check.conclusion not in PASSING
    )
```

`lesson_evidence.py:55`:

```python
    return bool(checked) and all(run.status == "completed" and run.conclusion in PASSING for run in checked)
```

Failing scenario: SHA `X` has `factory-quality` id 41 red and id 42 green. The review gate and
`pr_grade` pass (fixed). `failing_checks` still raises `staging-failing` for id 41 on every 15-minute
digest, so the DM chases a red that is already superseded. `all_checks_passed` fails the same way, so
a merged PR loses its lesson evidence. Both read the same `check_runs(sha)` call.

Smallest fix: call `newest_runs` (or `newest_checks`) inside `failing_checks` and `all_checks_passed`.
Scope note: neither file is in the diff hunk, but both are the same rule the diff established.

### E5 — a summary of pure tags returns empty, so the title is dropped

`github_gh_api.py:817-820`:

```python
    for field in ("summary", "title"):
        value = output.get(field)
        if isinstance(value, str) and value:
            return _HTML_TAG.sub("", html.unescape(value))
```

Failing scenario, measured: summary `<div></div>` → `""`; `<p> </p>` → `" "`. Both are truthy in the
payload, so the loop returns at once and the title is never read. The docstring says "or its title
when the summary is empty". Result: `_failure_line` has no tail and the DM `detail` names no cause.

Smallest fix: `stripped = _HTML_TAG.sub("", html.unescape(value)).strip(); if stripped: return stripped`.
The double-encoded `&amp;lt;script&amp;gt;` stays as text and is safe (one unescape, no live tag).

### E6 — a timed-out check throws its output away

`quality_app.py:203` and `:225`:

```python
        return CheckVerdict(f"{CHECK_PREFIX}{check.name}", FAILURE, TIMED_OUT)
...
        return None, "", ""
```

Failing scenario: a test command hangs on one test. `subprocess.TimeoutExpired` carries the partial
stdout/stderr, but `_run` returns empty strings and the verdict carries no tail, so the DM item says
only "timed out" and cannot name the hung test. S1's rule ("attach the output tail when output
exists") is not met on this path. `_tests_verdict` (`:186`) has the same gap.

Smallest fix: return `capped_tail(error.stdout or "")`, `capped_tail(error.stderr or "")` from the
`TimeoutExpired` handler and pass them as `tail`.

### E7 — one limit, two constants

`review_packet.py:27` `REFUSAL_LIMIT = 4000` and `set_run_state_usecase.py:57` `DETAIL_LIMIT = 4000`
both encode the `inbox.item.detail` schema cap. If the schema moves, one is missed and the record
fails validation or is cut in the wrong place. Smallest fix: import `REFUSAL_LIMIT` in
`set_run_state_usecase` or move the limit to one shared constant.

## Hunt list — each asked-for case

| Asked case | Result | Evidence |
| --- | --- | --- |
| `PyYAML` planned as `pyyaml` and reverse | handled | `_package_name` folds case both sides; test `test_risk_flags.py:421-431` |
| Dot-vs-hyphen name | handled for Python; **E3** for npm/Go | measured: both sides fold to `zope-interface` |
| Old red + new green of one name | handled at the gate; **E4** elsewhere | `pr_grade.py:75`, `review_packet.py:61,105` |
| A check with no id | **E2** | measured Gold vs Bronze on tuple order |
| A summary of pure tags | **E5** | `""` and `" "` returned, title unread |
| `&lt;script&gt;` / `&amp;lt;script&amp;gt;` | handled | measured: `alert(1)`; `&lt;script&gt;` stays text |
| 4001-char cap with multi-byte | handled | measured: 4000 code points; `maxLength` counts code points, so 16 KB of emoji still validates |
| 10 stdout + 10 stderr lines | **E1** | measured: tail 1799 chars, refusal drops every stdout line |
| `min` check, empty output | handled | `NO_RESULT` with stderr tail; `summary` falls back to `reason` |
| `no-new` failure with output | handled | `quality_contract.py:294` passes the capped tail |

Deletion check: `_pair` → `_paired` and the removed cap in `_failed` keep their contract; every
`_failed` caller passes an already-capped tail. No deletion finding.

## Counts

- Total: 7. High 0, medium 4 (E1–E4), low 3 (E5–E7).
- Real: 6. Theoretical: 1 (E2 needs an id-less payload, but it fails open).
- Highest: E1, medium — the S7 fix is defeated by the reader's second cap, measured end to end.
