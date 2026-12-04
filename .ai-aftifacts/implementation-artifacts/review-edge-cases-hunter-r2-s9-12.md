# Review — Story 9.12, round 2, Edge Cases Hunter

Lens: edge cases only. Object: `git diff 56060a6..16fcaec`; context: `git diff 67de6ed..16fcaec`.
Baseline for round-1 rows: `triage-9-12-r1.md`. No code edited.

Result: **7 findings — 0 high, 4 medium, 3 low.** Four are round-1 rows whose fix is incomplete
(T2, T6, T12), or a new boundary the fix opened.

## Findings

### E1 — medium — real. Planned package name is compared byte-for-byte

`runtime/celestia/shared/domain/rules/risk_flags.py:94`, `:101`

```python
named = frozenset(planned)
...
if name not in named:
```

Failing scenario: the plan lists `zope.interface` (or `PyYAML`). The PR changes `uv.lock`, which
normalizes the same package to `zope-interface` (or `pyyaml`). `dependency_flags` flags a package the
plan named → `unplanned-dependency` → Silver → the User is asked for nothing. Also a plan that writes
`zope_interface` never matches a `pyproject.toml` that writes `zope.interface`. Measured:

```
dependency_flags({'uv.lock': ('', '[[package]]\nname="zope-interface"...')}, ('zope.interface',))
  -> (RiskFlag('unplanned-dependency', 'uv.lock'),)
dependency_flags({'pyproject.toml': ('', '[project] dependencies=["zope.interface>=6"]')}, ('zope_interface',))
  -> (RiskFlag('unplanned-dependency', 'pyproject.toml'),)
```

One planned package cannot satisfy two manifest spellings, because `pyproject.toml` keeps the written
name and `uv.lock` normalizes it (PEP 503). The schema says "as their manifest names", and no single
string is both.

Smallest fix: normalize both sides in `dependency_flags` — `_package_key(name)` =
`re.sub(r"[-_.]+", "-", name).lower()` — and key `named` and the manifest names by it. Add one
fixture with case and `_`/`-` variants.

### E2 — medium — real. HTML strip runs before unescape, so an encoded tag survives

`runtime/celestia/shared/api/impl/github_gh_api.py:813` (regex at `:798`)

```python
return html.unescape(_HTML_TAG.sub("", value))
```

Failing scenario: a check summary holds `&lt;script&gt;alert(1)&lt;/script&gt;` (GitHub HTML-escapes
text the check wrote, and a check may also escape its own output). The regex finds no literal `<`, then
`html.unescape` turns the text into live `<script>alert(1)</script>`. Measured:

```
'&lt;script&gt;alert(1)&lt;/script&gt;' -> '<script>alert(1)</script>'
```

That text reaches the CF304 message and the DM inbox `detail` as markup, so T12 is only half closed.
Measured quote for the literal form is safe: `<script>alert(1)</script>` → `alert(1)`.

Smallest fix: unescape first, then strip, and repeat while the strip changes the text —
`html.unescape(value)` then `_HTML_TAG.sub("", ...)` until stable. Test the entity-encoded form.

### E2b — low — real. `<[^>]*>` deletes ordinary comparison text, across newlines

`runtime/celestia/shared/api/impl/github_gh_api.py:798`

```python
_HTML_TAG = re.compile(r"<[^>]*>")
```

Failing scenario: a Go or Rust assertion prints `E   assert 1 < 2 > 0`, or a diff prints
`expected: <Foo>` and later `>` on another line. `[^>]*` matches newlines, so the strip eats text that
is not a tag. Measured: `'E   assert 1 < 2 > 0'` → `'E   assert 1  0'`. `<br>` also becomes nothing
rather than a newline, gluing the cause onto the previous line (the new test asserts exactly that:
`"moreE   assert 1 == 2"`).

Smallest fix: replace `<br>`, `<br/>`, `</p>`, `</div>` with `\n` before the strip, and keep the regex
anchored to a tag name — `r"</?[A-Za-z][^>]*>"`.

### E2c — low — real. An HTML-only summary skips the title fallback

`runtime/celestia/shared/api/impl/github_gh_api.py:811`

```python
if isinstance(value, str) and value:
    return html.unescape(_HTML_TAG.sub("", value))
```

Failing scenario: `output.summary` is `<br>` or `<!-- x -->`. The raw value is truthy, so the loop
returns `""` instead of the title the docstring promises ("or its title when the summary is empty").
The refusal then names the check with no cause.

Smallest fix: strip first into a local, then `if stripped: return stripped` and let the loop fall
through to `title`.

### E3a — medium — real. Two runs with one name: a green retry still refuses and quotes the old summary

`runtime/celestia/shared/domain/rules/review_packet.py:71`, `:94-98`; claim at
`runtime/celestia/shared/domain/types/github_objects.py:63-64`

```python
return all(run.status == COMPLETED and run.conclusion in REVIEW_PASSING for run in checks)
```

Failing scenario: `factory-quality/tests` fails, the user re-runs it and it passes. GitHub lists both
runs for the SHA; `check_runs` returns both, and nothing reads `CheckRun.id`. The gate sees the old
failure and refuses, and `_not_passing` quotes the superseded summary. Measured with a failed run id 10
and a green run id 11:

```
factory-quality is not green at `aaaaaaa`: factory-quality/tests: failure — old failure tail
```

The `CheckRun` docstring says "the id is the fact that decides which attempt is the newest"; no code
does it. The pass/fail half predates this Story, but the quoted old summary is new in this range.

Smallest fix: keep the newest run per name before judging —
`newest = {run.name: run for run in sorted(checks, key=lambda r: r.id or 0)}` — and judge and name
from `newest.values()`. Test an old failure plus a green retry.

### E3b — low — real. The CF304 message is capped per check, not in total

`runtime/celestia/shared/domain/rules/review_packet.py:94-96`, `:55` (residual of T6)

```python
return ", ".join(
    _failure_line(run)
    for run in checks
```

Failing scenario: five checks fail, each carrying a 1,000-character tail. The refusal is 5,201
characters, above the 1,200 the T6 test asserts for one check and above the 4,000-character DM
`detail` cap, so the last checks are cut out of the item. Measured with five failing checks:
`len(review_refusal(...)) == 5201`.

Smallest fix: cap the composed `_not_passing` result too — apply `capped_tail` (or a named
`REFUSAL_LIMIT`) to the joined string. Test three failing checks.

### E4 — medium — real. The stdout+stderr pair is capped after the join, so one stream can vanish

`runtime/celestia/shared/domain/rules/quality_contract.py:370`, `:365` (residual of T2)

```python
return "\n".join(part for part in (stdout, stderr) if part)
```

Failing scenario: pytest writes the assertion to stdout and twelve warnings to stderr. `capped_tail`
keeps the last ten lines of the joined text, so all of stdout is dropped and the title names a warning.
Measured with `out="E   assert 1 == 2"` and twelve stderr lines:

```
reason='warning 11'
tail='warning 2\n...\nwarning 11'
```

The new docstring says "the carried tail holds stdout and then stderr so no error line is lost", and
commit `16fcaec` says "a failed check carries both streams"; both are false under the cap. The fixed
order is also not chronological, so a check that writes stderr first reads backwards.

Smallest fix: cap each stream before joining —
`"\n".join(part for part in (capped_tail(stdout), capped_tail(stderr)) if part)` — or capture both
into one pipe in `_run` so order and the cap are real. Test a check with a verbose stderr.

## Checked, no finding

- Planned package listed for another Story: `shared-domain.md:49` and RD-8 say "the Story's planned
  packages", so flagging it is correct. `execute_request_usecase.py:664-674` reads the Story's entry.
- Criterion at `staging` with a `story_id`: `holdout_result_request.py:36-40` refuses the `story_id`
  first; both paths answer `CF101` and write nothing.
- DM inbox failing only on `find_by_request_id`: fixed at `set_run_state_usecase.py:323-340`; the test
  raises for the DM path only and expects `CF304`. Handled.
- 64 KB summary with a multi-byte tail: all caps are character slices (`capped_tail` 1,000,
  `summary` 200, `detail` 4,000) and the schema counts characters, so no split code point. Handled.
- Scenario and criterion ids equal: `holdout_results` keys `(bool, id)`; both callers (`review_refusal`,
  `review_packet`) and `pr_grade` (values only) are correct; tests cover refusal and packet order.
- A check that writes stdout after stderr: captured separately, so the pair orders by stream, not by
  time. Reported under E4, because that is where the loss happens.

## Claims falsified

- `16fcaec`: "HTML is stripped at the check read" — false for entity-encoded tags (E2).
- `16fcaec`: "a failed check carries both streams" — false when one stream fills the cap (E4).
- `quality_contract.py:268`: "so no error line is lost" — false under the 10-line cap (E4).
