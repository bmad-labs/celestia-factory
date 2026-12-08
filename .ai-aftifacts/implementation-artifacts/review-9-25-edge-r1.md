# Edge-case review r1 — Story 9.25, the Silver ask reads in 30 seconds

Lens: forgotten corner cases. Round 1. Reviewer: Edge Cases Hunter subagent (fresh context).

| Item | Value |
| --- | --- |
| Read at | `9775006e` (the range's `to` commit) |
| Range reviewed | `37b5ebaf...9775006e`; code commit `8d687c95` |
| Files under the lens | `runtime/celestia/shared/domain/rules/silver_review.py`, `.../risk_flags.py` |
| Spec | `spec-9-25-the-silver-ask-reads-in-30-seconds.md` |
| Plan | `plan-9-25.md` |
| ACs | `epics.md:2797-2809` (AC1 `:2805-2806`, AC2 `:2808-2809`) |
| Evidence | J7, `tests/uat/run/2026-12-08-01/findings.md:95-104` |
| Report under review | `report-9-25.md` |
| Environment | Host only, `uv run --no-project` on Python 3.14 (AGENTS.md 15 / `current-situation-epic-9-reliability.md:46-60`). `factory-lab` stayed off. No VM, no UAT, no network |
| Own copy | `git worktree add --detach $TMPDIR/celestia-review-edge-9-25/repo 9775006e`; removed after the run |
| Probes | `$TMPDIR/celestia-review-edge-9-25/test_edge_9_25.py`, re-run with `bash run.sh` |
| Test run | 33 probes: **28 pass, 5 fail**. Story's own files at this commit: `83 passed` |

**Verdict: FAIL for this lens. 1 medium, 4 low, 0 high.** Both ACs pass as written. One reachable input
prints a number that no longer points at its flag, and the Story's own new test pins that output.

## Findings

| # | Severity | Location | One line |
| --- | --- | --- | --- |
| F1 | medium | `silver_review.py:157-160` (and `test_silver_review.py:441`) | A path that repeats non-contiguously prints `1.` `3.`, which Markdown renders as `1` `2`, while the next step still says `**3**` |
| F2 | low | `silver_review.py:145-149` | A first-path quote larger than `CONTEXT_CHARS` drops every later path, including one that fits |
| F3 | low | `silver_review.py:123-125` | The comment character cut can end inside a fence and leaves it open; no test checks the comment's fence |
| F4 | low | `risk_flags.py:368-371` | A `[[package]]` row whose `version` is not a string is now dropped outright; the old comprehension stringified it |
| F5 | low | `risk_flags.py:375-380` | AC 2 is not met when the product's own package is a workspace member at a non-`"."` path |

### F1 (medium) — the printed number stops matching its flag once Markdown renumbers

`silver_review.py:157-160`:

```python
covered: dict[str, list[str]] = {}
for number, flag in group:
    covered.setdefault(recommendation(flag), []).append(str(number))
lines.extend(f"**{', '.join(numbers)}**: {text}" for text, numbers in covered.items())
```

Numbers come from `_groups` (`:105`, `enumerate(flags, start=1)`), which keeps the flag list's order while
the body prints in path order. The plan calls this intended (`plan-9-25.md`, rule 3: "flags 1 and 3 then
2"). The plan does not account for the renderer: the escalation `context` goes into the issue body as raw
Markdown (`escalation.py:57`, `self.context.strip()`), and CommonMark takes an ordered list's start number
from its first item and ignores the rest. `1.` then `3.` renders as `1` `2`.

Input, from the real pipeline (not a synthetic flag list):

```python
paths = ("pyproject.toml", "src/other.py")
flags = risk_flags(
    always_review_flags(paths, ("pyproject.toml", "src")),
    finding_flags(({"path": "pyproject.toml"},), paths),
)
```

`risk_flags` sorts `(flag, path, subject)` (`risk_flags.py:224`), so the order is
`always-review pyproject.toml`, `always-review src/other.py`, `breaking-api pyproject.toml`. Rendered body:

```text
1. `always-review` at `pyproject.toml`
3. `breaking-api` at `pyproject.toml`
```diff … ```
**1**: Read the area's logic before you approve: this path is one you always review.
**3**: Check every caller of the changed API.
```

The reader sees items `1` and `2`, and a next step that says `**3**`. The same list renumbering appears in
`review_comment` (`:117-120`), where two groups can print the number `2` twice.

Consequence: the only link between a next step and its flag is a number that the User cannot find. A
workspace member is not needed; one path that holds two flag kinds is enough, because the flag name is the
first sort key.

Fix: number in body order. Group first, then renumber the ordered groups before either renderer prints:

```python
groups = _groups(flags)
ordered = [(number, flag) for number, (_, flag) in enumerate(
    (item for group in groups for item in group), start=1)]
```

then group `ordered` by path for display. `_groups` stays the grouping function; the number stops carrying
the flag-list order. Change `test_silver_review.py:441` (`assert numbered == ["1", "3", "2"]`) to
`["1", "2", "3"]`; that test now pins the defect.

Probes: `test_should_print_numbers_in_body_order_when_a_path_repeats_after_another` and
`test_should_number_the_next_step_against_the_rendered_list_when_a_path_repeats` — both fail
(`['1', '3', '2'] != ['1', '2', '3']`).

### F2 (low) — an oversized first quote starves every later path

`silver_review.py:145-149`:

```python
if index == 0:
    block, kept_flags = _prefix_that_fits(lines, group, quotes, len(flags))
    if kept_flags:
        kept.append(block)
break
```

`_prefix_that_fits` (`:170-180`) returns `("", 0)` when even one flag line plus the quote does not fit. The
loop then breaks, so a later group that would fit is never tried.

Input: two flags, one per path, `quotes["a"]` 30 000 characters, `quotes["b"]` one line. Output: the heading
and `… and 2 more`. No flag line, no fence, path `b` dropped.

Not reachable from `_grade`: `execute_request_usecase.py:507` builds every quote through `quoted()`, which
caps at `QUOTE_CHARS` (1 500). It is reachable through the function's own contract, which accepts any
`Mapping[str, str]`, and through any future caller.

Fix: skip an unfit group instead of ending the loop, so a shorter later block still fits:
`if not _fits(...): continue` after the first-group prefix attempt. Or cut the quote at `CONTEXT_CHARS`
inside `_quote_lines` so no single path can starve the list.

Probe: `test_should_read_the_later_path_when_the_first_path_quote_alone_exceeds_the_cap` — fails.

### F3 (low) — the comment cut leaves a fence open

`silver_review.py:123-125`:

```python
if len(body) <= COMMENT_CHARS:
    return body
return body[: COMMENT_CHARS - len(ELLIPSIS)] + ELLIPSIS
```

Input: 44 flags, each path quoted 1 500 characters. Output length is 65 000, the body ends `xxxxxxxxxxx…`,
`body.count("```diff") == 1` and `body.count("```") == 1`. The fence never closes.

The `report-9-25.md` "Deviations" section states this limit and calls it pre-existing, and it is: the cut
predates the Story. What is new is that the cut now lands inside the one quote the story deliberately keeps,
so the truncated block is the whole diff. `test_silver_review.py:151` asserts the length only; the
escalation has a fence-integrity assertion (`:179`) and the comment has none.

Fix: close the fence before the ellipsis. Count fences in the kept prefix; when the count is odd, cut at the
last `"\n"` and append `"\n```"` before `ELLIPSIS`, or drop the unfinished fence block entirely.

Probe: `test_should_close_the_fence_when_the_comment_cap_cuts_the_quote` — fails (`2 != 1`).

### F4 (low) — a non-string version drops the row instead of stringifying it

`risk_flags.py:368-371`:

```python
name, version = entry.get("name"), entry.get("version")
if not isinstance(name, str) or not isinstance(version, str) or _is_project_root(entry):
    continue
```

Before this Story, `_toml_packages` returned `{str(entry["name"]): str(entry["version"]) …}`. TOML parses
`version = 0.1` (unquoted) as a float, so the old code flagged `lib 0.1` and the new code flags nothing.

Input: `[[package]]\nname = "lib"\nversion = 0.1\n` at the head, empty base. Observed: `()`. Expected by
the old code: one `unplanned-dependency` with subject `lib 0.1`.

A well-formed `uv.lock` or `poetry.lock` always quotes the version, so this only fires on a hand-edited or
damaged lock, and a damaged lock also fails the quality gate. The row silently leaves the flag set instead
of raising, which matches the "one damaged record must not stop the caller" rule elsewhere.

Fix: keep the coercion for the version alone, `version = entry.get("version")` then
`if not isinstance(version, str): version = str(version) if isinstance(version, (int, float)) else None`,
and skip on `None`.

Probe: `test_should_drop_a_row_whose_version_is_not_a_string_when_the_lock_is_malformed` — fails, and it
names the old behaviour so the change is visible.

### F5 (low) — AC 2 misses a workspace-member product

`risk_flags.py:375-380` matches `"."` only. A product whose own package sits at
`source = { editable = "packages/todo" }` — a uv workspace member — still raises
`unplanned-dependency todo 0.1.0`.

Input: `[[package]]\nname = "todo"\nversion = "0.1.0"\nsource = { editable = "packages/todo" }\n`. AC 2
(`epics.md:2808-2809`) says no `unplanned-dependency` flag names the product's own package.

`plan-9-25.md` open question 2 chose this on purpose (Q2 (a): "a sibling package is a separate dependency
the plan should list"), and the build leader approved it. So this is an accepted limit that contradicts the
literal AC, not a defect the builder introduced. It is a forgotten corner in one way only: **no test pins
the chosen behaviour in the product tree.** A later change from `== "."` to `startswith(".")` or to "any
`editable`" would silently change this and no test would fail.

Fix (either): widen `_is_project_root` to compare the entry name with `[project].name` read from
`pyproject.toml`, or record the limit at `shared-domain.md:49` and add the sibling test to
`test_risk_flags.py` under the accepted behaviour.

Probe: `test_should_flag_a_workspace_sibling_when_the_uv_lock_marks_it_editable_at_a_sub_path` — passes,
and it is the only test anywhere that pins Q2 (a).

## The hunt, case by case

| # | Hunt case | Result | Input / observed | Test |
| --- | --- | --- | --- | --- |
| 1 | Zero flags | Handled | Heading only, `87` characters, no marker; comment = heading, blank, `ACTION` | `…_when_no_flag_raised`, `…_when_no_flag_raised_on_the_comment` |
| 2 | One flag | Handled | flag line, fence, `**1**:` next step | `…_when_one_flag_raised` |
| 3 | 200 flags on one path, 200 k-char quote | Handled, minus the content | Escalation `103` chars, `… and 200 more`, no fence, ≤ 20 000; comment 65 000, one fence | `…_two_hundred_flags_hold_a_two_hundred_thousand_char_quote` (both renderers) |
| 4 | A quote that alone exceeds the cap | **F2** | 2 paths, first quote 30 000 chars → `… and 2 more`, path `b` lost | `…_when_the_first_path_quote_alone_exceeds_the_cap` (fails) |
| 5 | A path with a newline / a tab | Handled as raw text | `at \`a\nb.py\`` and `at \`a\tb.py\`` print verbatim; no crash. `changed` paths come from `git diff --name-only`, which C-quotes such a path, so it reaches the flagger as `\n` escapes, not a newline | `…_when_the_path_holds_a_newline`, `…_when_the_path_holds_a_tab` |
| 6 | A flag whose path is `""` | Handled | `1. \`unplanned-dependency\`: p 1.0`, no fence, `quotes[""]` never read (`:185`); two pathless flags = two blocks | `…_when_a_flag_names_no_path`, `…_when_two_name_no_path` |
| 7 | Two paths alternating | Grouping handled, numbering **F1** | `1.` `3.` on `p1`, then `2.` on `p2`; `**1, 3**` | `…_when_a_path_repeats_after_another` (fails) |
| 8 | A recommendation that is empty | Not constructible | All six `RECOMMENDATIONS` values are non-empty and `.get` has a non-empty default (`:64`); an unknown flag name prints `Read this flag's changed lines before you approve.` | none needed |
| 9 | A recommendation equal after case folding | Handled as distinct | `covered` keys on exact text (`:157-159`), so `read this` and `Read this` print two lines. Not reachable from the constants: the six values differ beyond case, and the dependency text embeds the subject. "Identical" in the spec means identical | none needed |
| 10 | A cap cut mid-line | Comment **F3**; escalation handled | Comment ends mid-quote with an open fence; the escalation keeps whole flag lines (`_prefix_that_fits:175-179`) so it never cuts a line | `…_when_the_comment_cap_cuts_the_quote` (fails) |
| 11 | `uv.lock` `source = { editable = "packages/foo" }` | Flagged (Q2 a) | one flag `lib 0.1.0`; no product test pins it → **F5** | `…_when_the_uv_lock_marks_it_editable_at_a_sub_path` |
| 12 | `uv.lock` `source = { virtual = "." }` | Skipped | `()` | `test_should_not_flag_a_virtual_root_when_uv_lock_marks_it_virtual` |
| 13 | `uv.lock` `source = { registry = "…" }` | Flagged | one flag; the 19 `UV_REGISTRY` rows in the Story's fixture carry this source | `test_should_still_flag_a_new_registry_package_when_uv_lock_adds_one` |
| 14 | A comment line in the lock | Handled | `tomllib` ignores `# …`; the row still flags | `…_when_a_comment_line_sits_before_the_package` |
| 15 | A `[[package]]` without `source` | Flagged | one flag; `_is_project_root` returns False when `source` is absent or not a table | `…_when_the_uv_lock_row_holds_no_source` |
| 16 | `poetry.lock` with a root entry | Handled, with a naming wart | A uv-style `{ editable = "." }` row is skipped even under `poetry.lock` — the guard never checks the file name, though its docstring says "A `uv.lock` row". Poetry's own path form (`[package.source] type/url`) stays flagged | `…_when_the_poetry_lock_names_the_project_root`, `…_when_a_poetry_lock_marks_a_directory_source` |
| 17 | `package.json` with `name`, lock without a root | Handled | `_package_json` (`:257-262`) reads `dependencies` and `devDependencies` only; `{"name": "todo"}` raises nothing; `packages: {}` raises nothing | `…_when_package_json_declares_only_the_name`, `…_when_the_package_lock_holds_no_root` |
| 18 | `pyproject.toml` with no `[project]` | Handled | `[dependency-groups] dev = ["ruff==0.17.3"]` still flags; `project = 1` (not a table) raises nothing | `…_when_the_pyproject_has_no_project_table`, `…_when_the_project_key_is_not_a_table` |
| 19 | A lock that cannot be parsed | Handled, silently | `except ValueError, tomllib.TOMLDecodeError` (`:247`, PEP 758, valid on 3.14) → `{}`; a corrupt head that names a new package says `()`. `TOMLDecodeError` subclasses `ValueError`, so the second name is redundant | `…_when_a_lock_cannot_be_parsed`, `…_when_a_parsed_head_hides_a_new_package` |

Additional check outside the list: `except ValueError, tomllib.TOMLDecodeError:` is PEP 758 syntax and the
repo targets `py314` (`pyproject.toml:10`), so it is not a syntax fault.

## What this pass did not check

- Anything that needs the runner: the UAT case, the issue body, the real `quotes` map. The rendering claim in
  F1 rests on CommonMark's ordered-list start rule, not on an observed GitHub render. No VM was started.
- Modules that only consume these strings: `execute_request_usecase.py` was read at `:495-515` and
  `:601-650` to confirm the call signature and the `quoted()` cap, and its own tests were not run.
- `tests/uat/testcases/TC-9.25-01-…md` was not opened, per the run rules.
