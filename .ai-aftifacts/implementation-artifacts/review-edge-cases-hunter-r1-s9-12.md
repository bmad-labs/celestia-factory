# Review — Round 1, Edge Cases Hunter, Story 9.12

Object: `git diff 67de6ed..56060a6` on `feat/9-12-gates-judge-the-real-thing`.
Lens: edge cases only. Path enumeration from the changed hunks. No editing.
Model: deepseek-v4.1-flash, effort high. Session `review-edge-cases-hunter-r1-s9-12`.

Counts: **0 high, 3 medium, 4 low.** No high finding.

Verified by running the changed rules directly (`uv run --no-project python`) and by reading the
callers they reach: `verdict`, `capped_tail`, `review_refusal`, `holdout_results`, `retro_pr_only`,
`dependency_flags`, `_check_summary`, `_blocked`.

## Findings

### F1 — medium, real — a `staging` criterion record is accepted and never read

Location: `runtime/celestia/modules/story/models/requests/holdout_result_request.py:47`
(`if (scenario_id is None) == (criterion is None):`) together with
`runtime/celestia/shared/domain/rules/staging_readiness.py:62`.

Quoted line: `scenario = record.fields.get("scenario_id")`

Failing scenario: the DM asks the App Validator to prove a new `staging` SHA. The Validator sends
`target: staging`, `criterion: "1-2-3"`, `sha: <new>`, `result: pass`. The catalog `anyOf` passes, the
record schema `anyOf` passes, `from_params` passes (only `story_id` is forbidden on staging), and the
use case answers success. `staging_results` then reads `scenario_id` only, so `all_results_present`
and `holdouts_pass` still see the Scenario missing. The Validator is told it recorded a pass; the
Readiness Grade waits out the settle window and reports `no result for HS-xx`.

Smallest fix: refuse the input at the boundary.

```python
if target == STAGING_TARGET and criterion is not None:
    raise FactoryError(ErrorCode.INPUT_INVALID,
        "criterion: a staging result names a Holdout Scenario; record the criterion on its Story")
```

(The other repair, making `staging_results` read `criterion`, does not help: the expected set is
Scenario stems from the Blueprint `holdouts/` folder, so a criterion can never close it.)

### F2 — medium, real — a `zero` check's posted tail drops stdout when stderr holds anything

Location: `runtime/celestia/shared/domain/rules/quality_contract.py:274-278`

Quoted line: `else _failed(name, _last_line(shown), shown)` with `shown = error_output or output`

Failing scenario: contract check `types`, command `uv run mypy .`, exit 1. mypy prints
`x.py:1: error: bad type` on stdout; `uv` prints one resolution or cache line on stderr. `shown` is
stderr, so `tail` is that one line. `check_run_body` posts it as `output.summary`, and `CF304` plus the
DM item carry it. Measured on the real function:

```text
verdict(QualityCheck("types","mypy .","zero"), "x.py:1: error: ...\nx.py:2: error: ...", 1,
        error_output="warning: unused ignore").tail  ->  'warning: unused ignore'
```

The reader who opens the red check, or the DM, sees noise and not the type errors. AC-5 says "the
check's summary and the last lines of its output"; for four of the five preset checks the rule is
`zero`. `pytest` (the `tests` check) also writes its failures on stdout and warnings on stderr.

Smallest fix: prefer stderr for the one-line reason, but build the tail from both streams.

```python
else _failed(name, _last_line(shown), f"{output}\n{error_output}")
```

### F3 — medium, real (design gap) — a Story that has Holdout Scenarios passes the gate on one criterion

Location: `runtime/celestia/shared/domain/rules/review_packet.py:56-58`

Quoted line: `results = holdout_results(holdouts, sha)` then `if not results:` — only emptiness is tested.

Failing scenario: Story `4-2` is covered by `HS-07`. The Validator runs nothing and records
`criterion: "1"`, `result: pass`. `holdout_results` keys by either id, so `results` is non-empty and no
result failed; `CF304` passes and the packet says `criterion 1: pass` with no `HS-07` line. Nothing in
the diff can refuse this, because no Story-to-Scenario list exists to compare against;
`designs/README.md:170` states the `validating → reviewing` row requires "CI green and every acceptance
criterion and Holdout Scenario passed on that SHA". The criterion path is documented as being for "a
Story no Holdout Scenario covers" (`spec-9-12…:33-38`), and no guard enforces that premise. The
`criterion` string is also unconstrained (the record schema has `minLength: 1` only), so any string
proves "a fact".

Smallest fix: give the plan Story entry its expected facts and require all of them, the way
`staging_readiness.all_results_present` already does for staging.

```yaml
# factory-plan.yaml stories[]
holdouts: ["HS-07"]          # the Scenario ids this Story owns
```
```python
missing = [key for key in story.holdouts if key not in results]
if missing:
    return f"no result for {', '.join(missing)} at `{short}`"
```
and refuse `criterion` on `reviewing` when `story.holdouts` is non-empty. Without this list, the
criterion path cannot tell "uncovered Story" from "Validator skipped the Scenarios", which is the
mistake the Story exists to stop.

### F4 — low, real — a plan name and a manifest name that differ only in case or `_`/`-` raise a false flag

Location: `runtime/celestia/shared/domain/rules/risk_flags.py:101`

Quoted line: `if name not in named:`

Failing scenario: `factory-plan.yaml` lists `typing_extensions` under `dependencies` (a natural way to
write it), and the Story adds `typing-extensions>=4` to `pyproject.toml`. These are one distribution
under PEP 503. Measured:

```text
dependency_flags({"pyproject.toml": (base, head)}, ("typing_extensions",))
  -> (RiskFlag('unplanned-dependency', 'pyproject.toml'),)
dependency_flags(..., ("typing-extensions",)) -> ()
```

Same for `Httpx` in the plan against `httpx` in `package.json`. The result is a Silver grade and a User
question for a package the plan did name — the false flag the rule's own docstring says must not be
spent.

Smallest fix: normalise both sides before comparing.

```python
named = frozenset(_package_key(name) for name in planned)
...
if _package_key(name) not in named:
```
```python
def _package_key(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).casefold()
```

### F5 — low, real — a whitespace-only `output.summary` shadows a non-empty `title`

Location: `runtime/celestia/shared/api/impl/github_gh_api.py:804-806`

Quoted line: `if isinstance(value, str) and value:`

Failing scenario: a check run reports `output.summary: "\n"` and `output.title: "3 tests failed"`.
`"\n"` is truthy, so `_check_summary` answers it and never reads the title. `capped_tail` strips it to
`""`, so `_failure_line` keeps only `factory-quality/tests: failure`, and the DM item and `CF304` name no
cause although the run did report one. The new test covers `summary: ""` only.

Smallest fix:

```python
if isinstance(value, str) and value.strip():
    return value.strip()
```

### F6 — low, real (narrow) — a damaged DM inbox replaces `CF304` with an internal error

Location: `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:325`

Quoted line: `if self._records.find_by_request_id(log, request_id) is not None:`

Failing scenario: `_blocked` runs before the `raise FactoryError(REVIEW_NOT_READY, …)` at line 313. The
`find_by_request_id` call and `Record.create` sit outside the `try` that starts at line 337 and covers
only `append`. `find_by_request_id` builds the index from `_read_records`, which tolerates bad JSON but
not a line that is valid JSON without the envelope keys (`Record.from_dict` raises `KeyError`), and
`read_bytes` can raise `OSError`. A hand-edited or half-migrated
`agents/delivery-manager/inbox.jsonl` then makes the reviewing move answer an internal error, and the
`CF304` refusal is lost — contradicting the method docstring: "The item never hides the `CF304`
refusal."

Smallest fix: move the find inside the same `try` (or wrap both in one).

```python
try:
    if self._records.find_by_request_id(log, request_id) is not None:
        return
    self._records.append(log, item)
except Exception as error:  # noqa: BLE001
    ...
```
`Record.create` itself does not validate, so it stays outside without risk.

### F7 — low, real (renderer-dependent) — `output.summary` HTML reaches a prompt and the inbox unescaped

Location: `runtime/celestia/shared/domain/rules/review_packet.py:98-102`

Quoted line: `return f"{line} — {tail}" if tail else line`

Failing scenario: a product check writes `<img src=x onerror=…>` or `![x](…)` into
`output.summary` (fixture output, a test name, a URL). `_failure_line` inserts it verbatim into the
`CF304` message and, through `_blocked`, into `inbox.item.detail`, which the Delivery Manager reads as a
prompt. The refusal is also returned to the Validator as the error message. Nothing escapes or strips
it. If any surface renders the item as Markdown or HTML, the check output becomes page content or
prompt content.

Smallest fix: keep the last lines, drop the markup characters the readers never need.

```python
_HTML = re.compile(r"<[^>]{0,200}>")
tail = _HTML.sub("", capped_tail(run.summary or ""))
```

## Hunted paths checked and guarded

| Hunted case | Result |
| --- | --- |
| a Story that has Scenarios also gets a criterion | **F3** |
| a plan with no `dependencies` key | Guarded. `yaml_plan_repository.py:161` defaults to `()`. The schema (`factory-plan.schema.json:122-130`, `additionalProperties: false`) rejects `null`, a bare string, an empty string and duplicates before `_story` runs, so the entity never sees a non-list. |
| a dependency case-variant | **F4** |
| a quick-flow retro that edits the status file | Guarded. Measured: `retro_pr_only([sprint, doc], [sprint, doc]) -> None`. The new condition only refuses a changed-and-dropped file; an edit passes. |
| a check summary that is empty | Guarded for `""` (falls to `title`, test at `test_github_gh_api.py:2008`); whitespace-only is **F5** |
| a check summary that is 64 KB | Guarded. `_check_summary` returns it whole, `capped_tail` cuts to 10 lines / 1000 chars at both readers; measured refusal of a 70 000-char multibyte summary is 1076 chars. |
| `output.summary` with HTML | **F7** (no escape). Length-wise safe. |
| a check run from another App | Guarded. `github_gh_api.py:344` filters with `_factory_run` before the element is built, so a foreign run's `output` is never read; a foreign app can only enter by posting a `factory-quality…` name as `github-actions`, which `:751-753` names as a deliberate transport limit. |
| a red check with no output | Guarded. `summary is None` → `capped_tail("")` → `""` → `_failure_line` returns `name: failure` alone. |
| a `CF304` at a SHA with no checks | Guarded. `review_packet.py:52-53` returns `no check ran at <sha>` before `_not_passing`, so no `": "` with an empty list. |
| the 4000 cap with multi-byte text | Guarded. `[:DETAIL_LIMIT]` slices code points and the schema limit is `maxLength` code points (`jsonschema` counts `len`), so 4000 emoji pass and 4001 fail predictably; no byte cap exists on the log line. |

No deletion regression found: the removed `str` result return of `result` in `_grade`/`pr_grade` is
re-established by `HoldoutOutcome.result` at `pr_grade.py:83`, and the combined-stream output of `_run`
is replaced deliberately (the narrower tail is **F2**).
