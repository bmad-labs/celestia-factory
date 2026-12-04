# Verification-gap review — Story 9.11 (round 1)

- Lens: Verification Gap Finder only.
- Object: `git diff b1c6633..1057388` on `feat/9-11-user-words`; context `git diff 6d9e69c..1057388`.
- Story: `epics.md:2461-2480`, CAP-11. Record:
  `.ai-aftifacts/implementation-artifacts/spec-9-11-the-users-words-reach-the-agent.md`.
- Commands I ran on this tree: `pytest -q` → **6107 passed in 396.83s**; `ruff format --check` →
  **1137 files already formatted**. Both match the record. The record's count claim holds.
- I read every added or changed test named in the record's `## AC to test` table; every one of the 23
  test names exists (one definition each).

## Findings

### F1 — The draft Plan PR can never merge, and no test or Story owns the merge

- **Severity**: high
- **Changed surface**: `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:112`
  `draft=request.draft,` opens the Plan PR as a draft (AC3). The merge path still calls the same
  command as before, `runtime/celestia/shared/api/impl/github_gh_api.py:310`:
  `arguments = ["pr", "merge", str(number), "--squash", "--match-head-commit", sha]`, from
  `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1963`
  `self._github.merge_pr(pr, head)`.
- **Gap**: `gh pr merge` refuses a draft PR, and no `gh pr ready` exists anywhere in the repo
  (`grep -rn "pr ready" .ai-aftifacts/planning-artifacts/epics.md` → no row). The blocker is recorded
  as deferred at `spec-9-11-…md:9-10` with `owner: '9.11 follow-up / correct-course'`. That owner is
  not a Story id and no issue, epic AC or correct-course clause exists for it. Story 9.12 has no
  `gh pr ready` AC (`epics.md:2482-2500`: Holdout, last stdout number, planned packages, quick-flow
  Retro).
- **Demonstration**: the first split Plan PR opens as a draft (AC3 passes), the PO records the answer
  at the head, the DM asks for the merge, GitHub refuses, `_merge_pr` re-reads the PR, sees no merge
  and re-raises. No new work unit is ever planned. No test would fail: `test_open_pr_usecase.py:115`
  stops at the request; `test_github_gh_api.py:1051` asserts only the `pr merge` argv; the fake GitHub
  in `test_execute_request_usecase.py:153` never refuses.
- **Smallest closing test**: in `test_execute_request_usecase.py`, a plan-merge request whose fake
  `merge_pr` raises until a `ready` call is made, asserting the merge path issues the ready step (or
  answers a named `CF` code). Today that test would fail, which pins the blocker. Close the owner gap
  with a correct-course clause plus an epic AC; do not leave the owner as a free-text label.

### F2 — AC2's deny is proven at one Role only; a role gate passes every test

- **Severity**: medium
- **Changed surface**: `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:54-57`:
  ```python
  if request.tool_name == PANE_QUESTION_TOOL:
      # Before the write and holdout branches: a question is refused for every Role and path.
      return HookDecisionResponse.denied(ErrorCode.PANE_QUESTION_DENIED)
  ```
- **Gap**: the added test `test_check_tool_use_usecase.py:45-66` builds its request from
  `ENVIRONMENT` (`test_check_tool_use_usecase.py:18` `"FACTORY_ROLE": "review-lead",`). It is the only
  test that names `AskUserQuestion` in the whole runtime (`grep -rn AskUserQuestion runtime/celestia`).
  The write branch it must precede and the `if request.role is not Role.VALIDATOR:` branch at
  `check_tool_use_usecase.py:58` are Role-sensitive.
- **Demonstration**: `if request.tool_name == PANE_QUESTION_TOOL and request.role is not Role.VALIDATOR:`
  passes the new test and every existing test. A Validator that asks the User in its pane would be
  allowed, which contradicts the docstring's "refused for every Role and path".
- **Smallest closing test**: parametrize the existing CF208 test over
  `(*SHARED_ROLES, Role.VALIDATOR)`, as `test_render_settings.py:269` already does for the matcher.

### F3 — AC3's "the question at the top" is never asserted by an executed test

- **Severity**: medium
- **Changed surface**: nothing asserts the request the PO builds. `test_open_pr_usecase.py:127-129`
  passes the body in from the test and asserts only its header:
  ```python
  assert opened.body.startswith(
      "**[Nahida · PO]**\n\n**What I understood**\n\nEpic 2 splits into four Stories."
  )
  ```
- **Gap**: the only assertion that `**The question**` exists is a source-text check on the skill:
  `test_po_skill_plan_approval.py:35` `"`**The question**`",` inside a list of phrases searched in
  `SKILL.md`. The other skill test (`:70`) checks the order of prose steps, not the PR body layout.
  The one oracle that reads the real body is `TC-9.11-01` scenario 3, and it is NOT RUN (F4).
- **Demonstration**: a PO that passes `summary` = read-back and `body` = the gaps list first, with the
  question only in the `summary` or omitted, passes every added test and every skill text test. The PR
  then opens as a draft whose top does not carry the question, and the User answers a question it
  cannot see.
- **Smallest closing test**: extend `test_po_skill_plan_approval.py` to assert the command example's
  own `body` order (read-back, then `**The question**`) if the repo will accept skill-text proof, and
  run `TC-9.11-01` scenario 3 on `factory-lab` for the real body. A `test_open_pr_usecase.py` case
  cannot close it: the usecase receives the body, it does not write it.

### F4 — UAT is NOT RUN, and the case names no missing harness

- **Severity**: medium
- **Changed surface**: `tests/uat/testcases/TC-9.11-01-the-users-words-reach-the-agent.md:8-9`
  `**Status**: NOT RUN — the live leg needs a court on factory-lab and a real GitHub App comment.`
  The same case says at `:15` `**Harness gate**: Control PARTIAL — the agent can start the VM, start a
  court on the scratch repo, and post a comment with the guest's App token.` and at `:23`
  `A court run costs 2+ hours and real subscription tokens, and the leader schedules court runs`.
  `tests/uat/test-plan.md:631` repeats the reason and adds
  `the unit tests and the PO skill tests prove every decision`.
- **Gap**: AGENTS.md §9 says the harness gate comes first, a case the harness cannot run is marked
  BLOCKED with the missing harness, and a runnable case runs at the end of the Story on the VM. This
  case states the control and observation legs exist, then gives cost and scheduling as the reason
  not to run. No missing harness is named.
- **Demonstration**: the four ACs whose output is produced by a model or by GitHub — AC1's end-to-end
  comment, AC3's PR body and assignee, AC4's issue body — have no observation. The record's PASS rests
  on unit tests and on source-text tests of `SKILL.md`; the record itself says "the product's own
  report is not the observation". F3 is exactly the clause that would have been caught.
- **Smallest closing test**: run the plan's four scenarios on `factory-lab` (VM started and stopped by
  the agent), or mark the case BLOCKED and name the harness that is absent. A court being expensive is
  not a harness gap.

### F5 — The Silver quote map is proven with one flag; issue #44's two-flag shape is not replayed

- **Severity**: medium
- **Changed surface**: `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:468-471`
  builds the shared map:
  ```python
  quotes = {
      path: quoted(self._git.diff(self._gate, base, sha, (path,)))
      for path in quoted_paths(grade.risk_flags, changed)
  }
  ```
- **Gap**: the only usecase test of that wiring,
  `test_execute_request_usecase.py:3784-3810`, makes one flag (`always_review=("src/payments",)`,
  `:3788`) and asserts one quoted line (`"+REFUND = True"`). The multi-flag case exists only at the
  rule layer (`test_silver_review.py:142`), where the `quotes` mapping is built by the test itself.
  Issue #44, which AC4 names, was two flags on two paths (`unplanned-dependency at pyproject.toml;
  unplanned-dependency at uv.lock` — `tests/uat/run/2026-12-03-journey/findings.md:342`).
- **Demonstration**: `quoted_paths(grade.risk_flags, changed)[:1]`, or a map keyed by flag index
  instead of path, passes the one-flag usecase test; a two-flag Escalation would then quote one path's
  code twice or leave the second flag unfenced, which is the J24 defect again.
- **Smallest closing test**: extend the usecase test to two flags whose paths both changed and assert
  both fenced lines appear in `escalation.fields["context"]`.

### F6 — The 4000 cap and the record schema's maxLength are two constants, with no test tying them

- **Severity**: low
- **Changed surface**: `runtime/celestia/shared/domain/rules/github_watch.py:35` `WORDS_LIMIT = 4000`
  cuts at `:295` `return body.strip()[:WORDS_LIMIT]`. The schema has its own copy:
  `designs/02-factory-records/P_INBOX_ITEM.schema.json`, `"maxLength": 4000`.
- **Gap**: the 4001 and 4000 tests (`test_github_watch.py:206`, `:219`) call the rule builder only.
  No test appends a capped `text` through `JsonlRecordRepository`, whose append validates against the
  schema, and the watch test's comment helper has no body:
  `test_watch_github_usecase.py:70-73` constructs `IssueComment` with four arguments.
- **Demonstration**: change the design `maxLength` to 3000 (or set the runtime bundled copy to 3000)
  and every test passes; a 3500-character comment then fails to append in a real run with a schema
  error, and no test observes it. The runtime copy
  `runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_INBOX_ITEM.schema.json`
  is byte-identical today, but no test asserts that either.
- **Smallest closing test**: one watch-usecase test that writes a 4001-character comment through the
  real `JsonlRecordRepository` and asserts the stored item's `text` is exactly 4000 characters.

### F7 — The "#44 replay" compares the text, but the fixture is a summary line, not a captured body

- **Severity**: low
- **Changed surface**: `test_github_watch.py:171-172`:
  ```python
  # The User's answer to Silver Escalation #44 (tests/uat/run/2026-12-03-journey/log.md:28).
  words = "yes, approve the merge"
  ```
- **Gap**: the text is compared, not merely checked for presence
  (`assert item.fields["text"] == words` at `:180`), and `ref` is compared at `:181`. That part is
  sound. But the fixture is typed from a log summary; the raw comment body is in no evidence file —
  the report's own open question says `evidence/uj2-escalation-44.txt` holds the runner's Escalation,
  not the User's comment. `user_words` strips (`github_watch.py:295`), and nothing asserts the strip.
- **Demonstration**: `return body[:WORDS_LIMIT]` with the strip removed passes every test, because no
  fixture body has leading or trailing whitespace. A real comment that GitHub delivers with a trailing
  newline keeps it in `text`; with the strip removed, a body inside a quoted reply keeps the quote
  marker too. The `#44` case cannot tell either way.
- **Smallest closing test**: add `body="  yes  \n"` to the reply test and assert `text == "yes"`; keep
  a captured comment JSON in the run's evidence if one exists.

## Checked and matched

| Check | Result |
| --- | --- |
| AC1 text vs presence | Text is compared exactly (`test_github_watch.py:180`), `ref` too (`:181`); the #44 words match `log.md:28`. |
| AC1 cap at 4000 and 4001 | 4001 → exactly 4000 characters (`:206-216`); 4000 kept whole (`:219-229`). Pinned. |
| AC2 seven settings | `test_render_settings.py:269` parametrizes `(*SHARED_ROLES, Role.VALIDATOR)`; the seven `runtime/settings/*.json` files carry the matcher and the existing exact-hooks test pins the rendered string. |
| AC2 I/O | Deny shape and `runner.calls, spool.reports == ([], [])` are asserted at `test_check_tool_use_usecase.py:63-66`. |
| AC3 draft/assignee on `gh` | `test_github_gh_api.py:182-215` pins `--draft` and `--assignee <login>` present when set and absent when not; the retry test opens no second PR. |
| AC4 per-flag quote + recommendation | `escalation_context` numbers each flag, fences its code and prints its own sentence; the three-flag rule test and the one-flag usecase test both assert it; the old generic sentence is asserted absent. |
| Schema copies | Design and runtime `P_INBOX_ITEM.schema.json` are identical; `text` is `minLength 1`, `maxLength 4000`. |
| Record counts | 6107 passed, 1137 formatted — both confirmed on this tree. |

## Other findings

- **Severity**: low — **Design/code divergence without a scheduled owner.**
  `designs/05-claude-code-integration/hooks.md:33` says the `PreToolUse` row "reports each deny", but
  `check_tool_use_usecase.py:54-57` answers `CF208` without `_report`. The divergence is deliberate and
  recorded at `spec-9-11-…md:11-12` with `owner: 'contract change, not scheduled'`. A free-text owner
  with no clause, Story or issue leaves the design and the code disagreeing with nothing to close it.
  Smallest closing action: a correct-course clause that either adds the sixth `P_ALERT.rule` value or
  amends `hooks.md`. (Not a test gap; the new test correctly pins the chosen behaviour.)

## Files read

`spec-9-11-…md`, `report-build-9-11.md`, `tests/uat/testcases/TC-9.11-01-…md`,
`tests/uat/test-plan.md:631`, `epics.md:2461-2500`, `skills/…` diff, `_api.json`/`openrpc.json` diff,
`P_INBOX_ITEM`/`P_ESCALATION_OPENED` schemas, and every runtime file and test in the diff.
