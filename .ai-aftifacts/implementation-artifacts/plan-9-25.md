# Build plan: Story 9.25 — The Silver ask reads in 30 seconds

**Approved by the build leader, 2026-12-09.** Plan checks pass against `epics.md:2797-2809`, the spec,
FR-17/FR-20, and D18 (pure rules). Leader decisions: **Q1 → (a)** the `**1, 2**:` recommendation prefix;
**Q2 → (a)** only the exact root (`{ editable = "." }`, `{ virtual = "." }`) is skipped, a workspace sibling
stays flagged. `shared-domain.md:49` is reported, not edited (it joins the epic-close correct-course batch).

**Drafted by the plan subagent, 2026-12-09; ready for the build leader's approval.** Plan checks ran against
`epics.md:2797-2809`, FR-17 (`prd.md:353-358`), FR-20 (`prd.md:372-376`), proposal §4.7, J7
(`tests/uat/run/2026-12-08-01/findings.md:95-104`) and D31 (`designs/README.md:248`).

Source: `spec-9-25-the-silver-ask-reads-in-30-seconds.md` (status `ready-for-dev`, the contract).
ACs: `epics.md:2797-2809`; AC1 `:2805-2806`, AC2 `:2808-2809`.
Proposal: `sprint-change-proposal-2026-12-08-journey-findings.md` §4.7, §5 (files column), §8 item 5.
Design: `designs/09-story-pipeline/README.md:9` (Silver appears only in the flow row),
`03-grade-and-merge.puml:58-63` (the Escalation fields, not the text format),
`06-data-modeling/_common.schema.json:91-95` (`text` `maxLength` 20000 → `CONTEXT_CHARS`),
`designs/README.md:248` (D31, no Silver clause). **No design file changes.**

Branch: `story/9-25-the-silver-ask-reads-in-30-seconds`, cut from `feat/epic-9-reliability` @
`c3955cc1` (this session sits on `story/9-27-…`; do not build 9.25 there).

Baseline: every product file below was read with `git show c3955cc1:<path>`. The four files are identical at
`HEAD` (`git diff c3955cc1 HEAD -- …` is empty), so the line numbers hold at both commits. The working tree
holds another Story's artifacts (`current-situation-epic-9-reliability.md`, `tests/uat/run/*`, untracked
`plan-9-*.md`); no product file is dirty. No suite was run for this plan (the Story gate runs it).

## Drift check

Every `file:line` the spec and proposal §4.7 cite, against the code at `c3955cc1`.

| Cites | Current | Symbol, or the quoted line | Verdict |
| --- | --- | --- | --- |
| `epics.md:2797-2809` | 2797-2809 | Story 9.25 block; AC1 2805-2806, AC2 2808-2809 | OK |
| `silver_review.py:101-112` | 101-112 | `review_comment`, loop 104-107, `return body[: COMMENT_CHARS - …]` 112 | OK |
| `silver_review.py:115-136` | 115-136 | `escalation_context` | OK |
| `silver_review.py:139-142` | 139-142 | `_quote_lines` (`:139` def, `:141` `quote = quotes.get(flag.path, "")…`, `:142` return) | OK |
| `quoted_paths :91-98` | 91-98 | `dict.fromkeys(flag.path for flag in flags if flag.path and flag.path in changes)` | OK |
| `_flag_line :155-158` | 155-158 | `f"{number}. \`{flag.flag}\` at \`{flag.path}\`"` | OK |
| `_omitted :145-147` | 145-147 | `f"{ELLIPSIS} and {count} more"` | OK |
| `recommendation(flag) :50` | 50 | the per-flag next step | OK |
| `CONTEXT_CHARS :27` | 27 | `20_000`, "`_common.schema.json#/$defs/text` caps one record's context" | OK |
| `escalation_context` docstring `:116-120` | 116-120 | "each flag's code quoted, then its own next step (FR-33, J24)" | OK |
| `risk_flags.py:358-370` | 358-370 | `_toml_packages`; comprehension 364-370 | OK |
| `dependency_flags :91-121` | 91-121 | loop 103-120, `return found` 121 | OK |
| `_package_lock :327-344` | 327-344 | `name = str(key).rsplit("node_modules/", 1)[-1] if "node_modules/" in str(key) else None` at 338 | OK |
| `_pyproject :266-280` | 266-280 | reads `dependencies`, `optional-dependencies`, `dependency-groups`; never `name` | OK |
| `findings.md:95-104` | 95-104 | J7 heading 95, evidence 104 | OK |
| proposal `silver_review.py:106-112` | 106 | `lines.extend(_quote_lines(flag, quotes))` inside the loop | OK (loop anchor) |
| proposal `:123-137` | 123-136 | blocks 123-126, cap loop 127-134, assembly 135-136; 137 is blank | DRIFT (end +1) |
| proposal `_quote_lines :138-141` | 139-142 | def 139, return 142 | **DRIFT (−1)** |
| proposal `quoted_paths :96-105` | 91-98 | def 91; 99-105 is the blank gap and `review_comment`'s def/docstring | **DRIFT (−5, overruns)** |
| proposal `risk_flags.py:91-120` | 91-121 | loop ends 120, `return` 121 | OK (inside) |
| `designs/README.md` D31 | 248 | names J1-J7 but no Silver text clause | OK, no design change |
| `09-story-pipeline/README.md:9` | 9 | `Review → Grade → User review (Silver only) → Merge → Merged` | OK |
| `shared-domain.md:49` (`risk_flags` row) | 49 | "an added package inside that list raises nothing, and one outside it raises `unplanned-dependency`" | **STALE after this Story** — see Risks; report, do not edit |
| `_common.schema.json:91-95` | 91-95 | `"text": {"maxLength": 20000}` | OK |
| `TC-9.25-01` | exists | 2 scenarios: 1 fence, `< 9260`, 19 flags, none named `todo` | OK, no case change |

### Claims the spec or proposal makes that the code changes

1. **Proposal §4.7 fix 2 is superseded by the spec.** The proposal says "read `[project].name` from
   `pyproject.toml` and `name` from `package.json`, and treat it as planned". The spec instead skips the
   `uv.lock` root row. The spec is right and smaller: `_pyproject:266-280` reads only `dependencies`,
   `optional-dependencies` and `dependency-groups`; `_package_json:252-263` reads only `dependencies` and
   `devDependencies`; `package-lock.json`'s root (`""` key) is already dropped at `:338`. The product's name
   is therefore never a dependency key in any of those three, so there is nothing to plan. The only manifest
   that puts the product in its package list is `uv.lock`. No second mechanism.
2. **The epics wording is looser than the spec's order.** AC1 says "one code block for that path and one line
   per flag under it"; the spec's Implementation Notes say the numbered flag lines come **first**, then the
   quote once, then the recommendations. Follow the spec: a number line must sit at the top of its block for
   `review_comment`'s existing layout (`body.splitlines()[2]` and the `"1. \`flag\` at \`path\`"` assertions) and
   for the UAT grep (`^[0-9]*\. \`unplanned-dependency\``).
3. **No existing test changes.** Every assertion in `test_silver_review.py` and `test_risk_flags.py` survives
   the grouping (measured: the 13-flag cap test lands at 19 766 characters, inside its `> 19_000` and
   `<= 20_000` bounds; the 44-flag comment test still cuts at exactly 65 000). Unlike 9.26, this Story edits
   no shipped test; it only adds tests.

## The grouping algorithm (exact)

One helper produces the groups; both renderers consume it. Numbering is assigned once, over the flag list
as received, so a number never depends on its group.

```python
def _groups(flags: Sequence[RiskFlag]) -> list[list[tuple[int, RiskFlag]]]:
    """The flags grouped by path in first-seen order; a flag with no path is a group of its own."""
    keys: list[object] = []
    grouped: dict[object, list[tuple[int, RiskFlag]]] = {}
    for number, flag in enumerate(flags, start=1):
        key: object = flag.path if flag.path else object()
        if key not in grouped:
            keys.append(key)
            grouped[key] = []
        grouped[key].append((number, flag))
    return [grouped[key] for key in keys]
```

Rules, in the order they must hold:

1. **First-seen path order.** A group's position is the position of its first flag. `risk_flags()`
   (`risk_flags.py:217-224`) already sorts `(flag, path, subject)`, so the order is deterministic; the
   grouping itself adds no set.
2. **A flag with no path keeps its own group.** No two pathless flags share a block; `quotes[""]` is never
   read (`_quote_lines:139-142` keeps its `if flag.path else ""` guard).
3. **Numbering is unchanged across groups.** `enumerate(flags, start=1)` before grouping. A path that repeats
   after another path prints its numbers out of body order (flags 1 and 3 then 2). Intended: the numbers
   carry the flag list's order, the blocks carry the reading order.
4. **One quote per path.** `_quote_lines(path, quotes)` is called once per group; a path whose quote is empty
   prints no fence.
5. **Identical recommendations print once, with the numbers they cover.** Within a group, insertion-ordered
   `dict[text, list[number]]`; the line is `f"**{', '.join(numbers)}**: {text}"`, emitted at the first flag
   that produced that text. `unplanned-dependency` texts differ per subject, so J7 keeps one line per
   package; three `always-review` flags on one path print one line `**1, 2, 3**: Read the area's logic…`.
6. **The caps count flags left out.** `review_comment` keeps `COMMENT_CHARS` (65000) and its char cut
   unchanged. `escalation_context` keeps `CONTEXT_CHARS` (20000) and `_omitted`, but the count is now flags,
   not blocks: the marker is `_omitted(len(flags) - kept_flags)`.
   - Groups are kept as a prefix; the first group that does not fit ends the loop, so the flags left out are
     always a contiguous tail and the count is honest.
   - If the **first** group alone does not fit, keep the largest prefix of that group's flags that fits with
     its quote and their recommendations, and mark the rest. If even one flag does not fit, the context is
     the heading plus `… and N more` (today's outcome for one unfittable block, preserved).
   - The fit test is today's, byte for byte:
     `len("\n\n".join([*lines, *kept, block, _omitted(omitted)]).rstrip()) <= CONTEXT_CHARS`.

Rendering, exact:

```python
def _group_block(group: list[tuple[int, RiskFlag]], quotes: Mapping[str, str]) -> str:
    path = group[0][1].path
    lines = [_flag_line(number, flag) for number, flag in group]
    lines.extend(_quote_lines(path, quotes))
    covered: dict[str, list[str]] = {}
    for number, flag in group:
        covered.setdefault(recommendation(flag), []).append(str(number))
    lines.extend(f"**{', '.join(numbers)}**: {text}" for text, numbers in covered.items())
    return "\n".join(lines)
```

`review_comment` prints no recommendations (unchanged contract): heading, blank, then per group the flag
lines, the fence, a blank; `ACTION` stays the last line. `escalation_context` prints `_group_block` per kept
group joined by `"\n\n"`, heading first, marker last.

The sizes and counts quoted in this plan (19 766 for the 13-flag cap test, 65 000 for the 44-flag comment,
~5 100 for J7, 88 kept of 200) come from a scratch reimplementation of this algorithm in a temporary folder.
No product file was touched and no test ran.

Worked example — issue #138, 20 `unplanned-dependency` flags on one `uv.lock` path. Line kinds only; `Q`
is the 662-line diff quoted once (9 260 characters today, ~5 100 after).

| Line | Before | After |
| --- | --- | --- |
| 1 | number + flag + subject (ast-serialize) | number + flag + subject (ast-serialize) |
| 2 | fence, `@@`, `+version = 1`, …, fence | number + flag + subject (chardet) |
| 3 | "Approve if ast-serialize…" | … 20 number lines in total |
| 4 | number + flag + subject (chardet) | fence, `Q`, fence — once |
| 5 | fence, `Q`, fence | `**1**: Approve if ast-serialize…` |
| 6 | "Approve if chardet…" | `**2**: Approve if chardet…` |
| … | 20 number lines, 20 fences, 20 next steps | 20 number lines, 1 fence, 20 next steps |

## AC 2 — the `uv.lock` root skip, and the other manifest forms

`_toml_packages` becomes a loop with one guard; `poetry.lock` keeps its shape (it has no root row).

```python
def _toml_packages(text: str) -> dict[str, str | None]:
    """`poetry.lock` and `uv.lock`: one `[[package]]` table per dependency, never the project itself."""
    document = tomllib.loads(text)
    packages = document.get("package")
    if not isinstance(packages, list):
        return {}
    found: dict[str, str | None] = {}
    for entry in packages:
        if not isinstance(entry, Mapping):
            continue
        name, version = entry.get("name"), entry.get("version")
        if not isinstance(name, str) or not isinstance(version, str) or _is_project_root(entry):
            continue
        found[name] = version
    return found


def _is_project_root(entry: Mapping[str, object]) -> bool:
    """A `uv.lock` row that is the product's own package: `source = { editable = "." }` or `{ virtual = "." }`."""
    source = entry.get("source")
    if not isinstance(source, Mapping):
        return False
    return source.get("editable") == "." or source.get("virtual") == "."
```

`source = { editable = "." }` and `source = { virtual = "." }` are the two forms uv writes for the product
(`virtual` when the project has no build step). `source = { registry = … }`, `{ git = … }`, `{ url = … }` and
`{ editable = "packages/foo" }` stay flagged; the last one is a workspace sibling, not the product (Open
question 2).

| Form | Root row? | Today | After |
| --- | --- | --- | --- |
| `uv.lock` | yes, `[[package]]` + `source` | flagged | **skipped** when `editable`/`virtual` is `"."` |
| `poetry.lock` | no root row | n/a | unchanged |
| `package-lock.json` v2/v3 | `packages[""]` with `name` | already skipped: `:338` keeps only `node_modules/` keys | unchanged |
| `package-lock.json` v1 | `dependencies` map holds dependencies only | already skipped | unchanged |
| `package.json` | `name` beside `dependencies` | never read (`_package_json:257-262`) | unchanged |
| `pyproject.toml` | `[project].name` beside `dependencies` | never read (`_pyproject:266-280`) | unchanged |
| `pnpm-lock.yaml` | `importers["."]`, no `name@version:` line | never matched (`_YAML_PACKAGE:51-53`) | unchanged |
| `yarn.lock` | no root entry | never matched | unchanged |
| `go.mod` / `go.sum` | `module`, not `require` | never matched | unchanged |

Side effect to keep and test: a product version bump in the root row no longer raises `major-upgrade`
(0.1.0 → 0.2.0 already raised nothing, 1.0.0 → 2.0.0 did). The product's own version is not a dependency
upgrade.

## Tasks

Each task is TDD: write the named test, run it red, then the code. Test names are
`test_should_<outcome>_when_<condition>`, bodies split `# Arrange` / `# Act` / `# Assert`, subject `target`,
fakes `mock_<name>`. Fixtures are local to each test file (no new `conftest.py`: the rules folder has none).

### 1. AC 1 — `_groups` and the PR comment

- `runtime/celestia/shared/domain/rules/silver_review.py`:
  - Add `_groups` (above) after `quoted_paths` (98).
  - `review_comment` (101-112): loop `_groups(flags)`; per group `_flag_line` for each member, then
    `_quote_lines(group[0][1].path, quotes)`, then `""`. Heading, blank line and `ACTION` unchanged; the
    `COMMENT_CHARS` cut unchanged.
  - `_quote_lines` (139): take `path: str` instead of `flag: RiskFlag` (only the two renderers call it).
  - `review_comment` docstring (102) and the module docstring (3-5): "each path's changed lines quoted once".
- `runtime/celestia/shared/domain/rules/test_silver_review.py` — add:
  - `test_should_print_each_path_quote_once_when_two_paths_hold_flags` — 3 flags, 2 paths, 2 non-empty
    quotes; `target = review_comment`; assert `body.count("```diff") == 2`, each quote once, all three
    numbers present.
  - `test_should_number_every_flag_when_flags_are_grouped_by_path` — flags p1, p2, p1; assert the number
    lines appear in the order `1.`, `3.`, `2.` (block order), each number once.
  - `test_should_keep_the_answer_last_when_the_flags_share_a_path` — three flags on one path; last line
    starts `**Approve** it and I merge it as it is.`
- Contract: AC 1; FR-20; D31 (no design change). Pure rules only.

### 2. AC 1 — the Escalation context, its recommendations and the cap

- `runtime/celestia/shared/domain/rules/silver_review.py`:
  - Add `_group_block` (above) and `_fits(lines, kept, block, omitted)` (today's candidate test).
  - `escalation_context` (115-136): keep groups as a prefix; on a first-group overflow keep the largest
    prefix of its flags; the marker counts flags; docstring 116-120 gains "one block per path, one next step
    per distinct recommendation".
- `runtime/celestia/shared/domain/rules/test_silver_review.py` — add:
  - `test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it` — **first, from the run**.
    `ISSUE_138` holds the 20 `name version` strings in J7's order (including `todo 0.1.0`);
    `flags = tuple(RiskFlag("unplanned-dependency", "uv.lock", subject) for subject in ISSUE_138)`;
    `quotes = {"uv.lock": UV_LOCK_QUOTE}` where `UV_LOCK_QUOTE` is `"@@ -0,0 +1,662 @@\n"` + 11 `+line N`
    lines + `"\n…"`. Assert `context.count("```diff") == 1`, 20 lines match `^\d+\. `, and
    `len(context) < 9260`.
  - `test_should_print_one_recommendation_line_when_flags_share_it` — 3 `always-review` flags on one path;
    `context.count("Read the area's logic") == 1` and `"**1, 2, 3**: "` in it.
  - `test_should_count_the_flags_left_out_when_the_context_cap_cuts_a_group` — 200
    `unplanned-dependency` flags on one path with distinct subjects and a 1500-character quote; parse the
    flag-line count `kept` and the marker integer, assert `kept + marker == 200`, `context.count("```diff")
    == 1`, and `len(context) <= 20_000`. (Measured with the exact texts: 88 kept, `… and 112 more`.)
- Contract: AC 1; FR-17 (the context), FR-20; `CONTEXT_CHARS` = the record schema cap.

### 3. AC 2 — the `uv.lock` root skip

- `runtime/celestia/shared/domain/rules/risk_flags.py`: `_toml_packages` loop + `_is_project_root` (above),
  placed immediately after it.
- `runtime/celestia/shared/domain/rules/test_risk_flags.py` — add the fixture helpers and tests:
  - `UV_REGISTRY`: the 19 J7 packages without `todo`, in order. `ROOT = '[[package]]\nname = "todo"\nversion
    = "0.1.0"\nsource = { editable = "." }\n'`. `_uv_lock(*packages, root=ROOT)` renders `[[package]]`
    blocks with `source = { registry = "https://pypi.org/simple" }`.
  - `test_should_not_flag_todo_0_1_0_when_uv_lock_marks_it_editable` — **first, from the run**. Base `""`,
    head `_uv_lock(*UV_REGISTRY)`, `planned=()`; 19 flags, subjects `[f"{name} {version}" …]`, none `todo`.
  - `test_should_not_flag_a_virtual_root_when_uv_lock_marks_it_virtual` — `root` with
    `source = { virtual = "." }`; same 19.
  - `test_should_still_flag_a_new_registry_package_when_uv_lock_adds_one` — base `_uv_lock(*UV_REGISTRY)`,
    head adds `left-pad 1.3.0`; exactly one flag, `left-pad 1.3.0`.
  - `test_should_not_flag_a_major_version_when_the_product_bumps_its_own_version` — root `1.0.0` → `2.0.0`,
    no other change; `()`.
  - `test_should_not_flag_the_project_name_when_pyproject_declares_it` — `[project]\nname = "todo"\n
    dependencies = []\n`; `()`.
  - `test_should_not_flag_the_root_package_when_package_lock_holds_only_the_root` —
    `'{"packages": {"": {"name": "todo", "version": "0.1.0"}}}'` against `'{"packages": {}}'`; `()`.
- Contract: AC 2; FR-33, RD-8; `shared-domain.md:49` semantics. Pure rules only.

### 4. AC 1 + AC 2 — the consumers, the gates and the UAT

- No consumer code change. `execute_request_usecase.py:505-510` builds `quotes` from `quoted_paths` and
  passes them to both renderers; `_ask_silver:601` and `_escalate_silver:644` keep their signatures.
- Run the consumer tests that read the ask text: `test_should_post_one_comment_with_the_code_when_the_grade_is_silver`
  (`test_execute_request_usecase.py:5679`) and
  `test_should_carry_the_pr_and_the_sha_when_a_silver_review_asks`
  (`help/usecases/test_open_escalation_usecase.py:114`) — both assert substrings that grouping preserves.
- Run the four gates in AGENTS.md 9, in order.
- UAT `tests/uat/testcases/TC-9.25-01-the-silver-ask-reads-in-30-seconds.md` on `factory-lab`
  (AGENTS.md 15): `tart-box start`, sync the guest, build the fixture `uv.lock` (root row + the 19 registry
  rows), run both scenarios, copy the evidence to the host **before** any sync, `tart-box stop`. Record
  PASS/FAIL/BLOCKED and the run folder in the spec's `## Verification`. The case needs no edit; it already
  expects 1 fence, `< 9260` characters and 19 flags.
- Report (do not edit) the two design lines this Story makes imprecise: `shared-domain.md:49` and the
  proposal §4.7 citations above.

## First failing test per AC

Verbatim from the spec's map; the file is added by this plan.

| AC | Test | File |
| --- | --- | --- |
| 1 | `test_should_print_the_uv_lock_quote_once_when_issue_138_has_20_flags_on_it` | `shared/domain/rules/test_silver_review.py` |
| 1 | `test_should_number_every_flag_when_flags_are_grouped_by_path` | same |
| 1 | `test_should_print_each_path_quote_once_when_two_paths_hold_flags` | same |
| 1 | `test_should_count_the_flags_left_out_when_the_context_cap_cuts_a_group` | same |
| 2 | `test_should_not_flag_todo_0_1_0_when_uv_lock_marks_it_editable` | `shared/domain/rules/test_risk_flags.py` |
| 2 | `test_should_not_flag_a_virtual_root_when_uv_lock_marks_it_virtual` | same |
| 2 | `test_should_still_flag_a_new_registry_package_when_uv_lock_adds_one` | same |

Tests the spec's map misses, added by this plan:

| Test | File | Why |
| --- | --- | --- |
| `test_should_print_one_recommendation_line_when_flags_share_it` | `test_silver_review.py` | the spec's "identical recommendations print once, followed by the numbers" has no test |
| `test_should_keep_the_answer_last_when_the_flags_share_a_path` | `test_silver_review.py` | the `ACTION` line must stay last once a group holds several flags |
| `test_should_not_flag_a_major_version_when_the_product_bumps_its_own_version` | `test_risk_flags.py` | the root row also carried `major-upgrade`; the skip removes it |
| `test_should_not_flag_the_project_name_when_pyproject_declares_it` | `test_risk_flags.py` | AC2 says "a manifest", not only `uv.lock`; pins `_pyproject` |
| `test_should_not_flag_the_root_package_when_package_lock_holds_only_the_root` | `test_risk_flags.py` | pins the `''`-key skip at `risk_flags.py:338` |

## Proof each check can go red

Measured against `c3955cc1`'s code; the J7 fixture is the same 20-flag `uv.lock` input.

| Check | Today | Red |
| --- | --- | --- |
| AC1, one fence (20 flags) | `escalation_context:123-126` calls `_quote_lines` per flag → 20 fences; the 2026-12-08-01 record is 9 260 characters with 20 `@@ -0,0 +1,662 @@` hunks | `count("```diff") == 1` fails at 20 |
| AC1, numbering across groups | flags p1, p2, p1 print `1.`, `2.`, `3.` in body order | the `1.`, `3.`, `2.` order assertion fails |
| AC1, one fence per path (comment) | 3 flags on 2 paths → 3 fences | `count == 2` fails |
| AC1, cap counts flags | 200 flags on one path → 200 fences, no marker | `kept + marker == 200` fails (`kept = 0`-ish, marker absent) |
| AC1, one recommendation line | 3 identical lines | `count(...) == 1` fails at 3 |
| AC2, editable root | `_toml_packages:364-370` returns `todo` too → 20 flags | the 19-flag and "no todo" assertions fail |
| AC2, virtual root | same | same |
| AC2, product version bump | root row present → `major-upgrade` at 1.0.0 → 2.0.0 | the empty-tuple assertion fails |
| AC2 registry still flagged | guard: passes today (the registry row is a dependency) | stays green; it proves the skip is narrow |
| AC2 pyproject name | guard: passes today (`_pyproject` never reads `name`) | stays green |
| AC2 package-lock root | guard: passes today (`:338`) | stays green |

## Test plan

| AC | Level | Command |
| --- | --- | --- |
| 1 | unit (pure rule) | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/shared/domain/rules/test_silver_review.py -q` |
| 2 | unit (pure rule) | `… pytest runtime/celestia/shared/domain/rules/test_risk_flags.py -q` |
| 1 + 2 | unit (consumers) | `… pytest runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py -q -k "silver or grade"` and `… pytest runtime/celestia/modules/help/usecases/test_open_escalation_usecase.py -q` |
| all | four gates, in order | `ruff format --check`, `ruff check`, `pytest` (full), `node --test "installer/**/test_*.mjs"` (AGENTS.md 9) |
| UAT | runner functions on `factory-lab` | `tests/uat/testcases/TC-9.25-01-the-silver-ask-reads-in-30-seconds.md` |

Do not run the full suite while planning; the four gates are the Story's job after implementation.

## Contract check

- **Pure rules only (D18).** The change stays in `shared/domain/rules/`. New code is `list`, `dict`,
  `Mapping`, `Sequence`, `enumerate` and `object()` — no I/O, no subprocess, no HTTP. `silver_review` already
  imports `risk_flags` (a sibling rule); no new import in either file. The `shared/domain/` import guard test
  is unaffected.
- **No contract change.** `review_comment(pr, flags, quotes)` and `escalation_context(pr, sha, flags, quotes)`
  keep their signatures and return `str`; `_quote_lines` gains `path` but is private. `quoted_paths` is
  untouched, so the `quotes` map keeps one diff per path.
- **Caps hold.** The Escalation `context` stays ≤ 20 000 (`_common.schema.json:91-95`); the PR comment stays
  ≤ 65 000 (`COMMENT_CHARS`, GitHub's 65 536). The marker still ends a capped context.
- **No record, schema, RPC, config or error-code change.** No new `CF<NNN>`; `escalation.opened` keeps its
  fields (only `context`'s text changes, still ≤ 20 000); the PR comment is a GitHub write, not a record; no
  `_api.json` or renderer run; no installer change.
- **No design change (D31).** The design package never fixes the ask's layout; `09-story-pipeline/README.md:9`
  and `03-grade-and-merge.puml:58-63` stay true. `shared-domain.md:49` becomes under-descriptive (reported).
- **Determinism.** `dict` insertion order only; no set in the output path, so one input set still yields one
  text and `comment_once` still finds the earlier comment.

## Risks

- **The Escalation's own `recommendation` field stays generic** (`execute_request_usecase.py:646-648`:
  "Read each flag's code and its next step…"). J7 named that sentence as part of the problem. The spec puts
  the per-flag next steps in the context and leaves the field alone, so the ask now holds both: a generic
  top line and 20 specific ones. Accept for this Story; name it in the retro if the User still reads the top
  line first.
- **Transitive packages still flag** (`markupsafe`, `mdurl`, …). Out of scope by the spec; a fresh 662-line
  lock still raises ~19 flags. The ask is readable now, not shorter in flag count.
- **A cap inside one group reads as a truncated file list.** 200 flags on one path keep 88 lines and say
  `… and 112 more`; the User must open the Escalation issue for the rest. Same limit as today, now counted in
  flags.
- **Char cut still splits a fence.** `review_comment` cuts at 65 000 characters mid-block, as today; a
  fenced block can end without its closing fence line. Pre-existing; unchanged by this Story.
- **`shared-domain.md:49` goes stale.** The row lists the planned-package behaviour and not the new silent
  root case. Editing it needs a correct-course approval (Policy); report it, do not edit.
- **Irreversibles:** none. No migration, no data mutation, no deploy trigger. The UAT writes only to the
  scratch repo and its own run folder.
- **Footprint:** 2 product files (`silver_review.py`, `risk_flags.py`), 2 test files, 1 plan, 1 spec
  `## Verification` edit, 1 UAT run folder. No new module, dependency, record, RPC or config key.

## Open questions

**Q1 (leader confirmation, not a blocker). Which recommendation-line prefix?**
The spec fixes the content and the "numbers they cover", not the punctuation.

- (a) `**1, 2**: Read the area's logic…` — bold, reads as a sentence, renders in GitHub and in the issue body.
- (b) `1, 2: Read the area's logic…` — plain text, three characters shorter per line.

**Recommendation: (a).** It cannot be confused with the numbered flag lines, and the 20-flag block then has
two visually different line kinds.

**Q2 (leader confirmation, not a blocker). Does a workspace sibling stay flagged?**
`source = { editable = "packages/foo" }` is a workspace member, not the product. The spec skips only `"."`.

- (a) Keep the spec: skip `"."` only; a workspace sibling still raises `unplanned-dependency`.
- (b) Skip every `editable`/`virtual` source, whatever its path.

**Recommendation: (a).** AC2 names "the product's own package"; a sibling package is a separate dependency
the plan should list. No current product uses a workspace. Record (b) for the retro if it recurs.

**No other intent gap remains.** The two choices this plan took without asking — the spec's flag-lines-then-
quote order, and the per-group prefix fit for the cap — follow the spec's Implementation Notes and today's
cap behaviour; neither changes what the User sees as correct or wrong.
