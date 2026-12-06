# Verification report — Epic 9 second sweep fixes (setup leg)

Branch `fix/epic-9-setup-live`. Stated head: after the skill commit; stated base `main` `296a0256`.

Read state: head is `bcf157b5`; `main` is `6a5048fa`, one commit after the stated base, which adds the
run record. `git merge-base main HEAD` is `296a0256`, so the seven fix commits sit on the stated base
and `main` only adds `tests/uat/run/2026-12-06-01/` and the rewritten `report-uat-epic-9.md`. The run
folder is not on the branch. No product file was changed by this verification; the five mutations were
reverted and the targeted suites pass again.

## Verdict

| Item | Result |
| --- | --- |
| Four gates | PASS — 6756 passed, format 1151, installer 37 |
| Defect 1, setup status and PR base | PASS against run evidence, code and test |
| Defect 2, a Lab title reaches the fixed id | PASS; the failing address was the Term Set title, not `validator_name` |
| Defect 3, help handoff answers twice | PASS against transcript, code and test |
| Defect 4, own spec writable, PR still refuses it | PASS |
| Defect 5, the 90 % claim stop | PASS, the designed rule |
| `factory-dev` tells the Dev `main`, `setup/<slug>`, flip uncommitted | **FAIL** — the three sentences exist, two other lines still tell the Dev to commit the spec |
| Mutations | 5 of 5 red |

Merge: **yes**, the code is sound. Rerun the setup leg: **no, not yet** — the skill contradiction
makes a spec commit likely, and the grade refuses it (`protected_path.py:163`). Fix the skill first;
see finding 1.

## 1. Four gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1151 files already formatted`, exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`, exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `6756 passed in 399.79s`, exit 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, exit 0 |

The fix report's counts match.

## 2. Defects against the run

The run folder is `tests/uat/run/2026-12-06-01/` on `main` at `6a5048fa` (88 evidence files); the
guest copy under `/Users/admin/celestia-factory/` holds the same evidence files. Quotes below are from that folder,
or from the Agent transcripts in the guest home where the run folder keeps no copy.

### Defect 1 — setup status and setup PR base

Evidence:

- `evidence/tc-9401-pr63.json` starts `{"baseRefName":"staging", ...`. The Dev body says:
  "**Branch base.** The Lab branch was cut from `main`; I fast-forwarded it to `staging` for the plan
  PR (#61) and rebased onto #62." and "**Auto Run Result.** Status: in-review (hand-built).
  `bmad-build-auto` could not run: every spec write (`status`, Auto Run Result, hand-off commit) is
  refused with `CF202`".
- `evidence/tc-9501-health.jsonl` at 18:55:33Z: `"stuck-lab","todo-cli.setup","building in lab-1
  with no record for 52 minutes"`. No `run.build-result` exists for the setup Story, so it never
  reached `in-review`. The hand merge is in `evidence/tc-9401-plan66.json`.

Code:

- `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:123` `_kind` reads the recorded
  setup branch and returns `setup`, so `pr_base` picks `main` whatever kind the Agent typed. The
  call is `base = pr_base(self._kind(request.kind, worktree))` at `:85`.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:422` `_setup_worktree` and
  `:435` `_worktree_specs` read the spec text from the worktree for a recorded `kind: setup` worktree.
  Every other Story still reads `_committed_specs`.

Test: `test_should_read_the_setup_spec_from_the_worktree_when_the_flip_is_uncommitted` asserts
`in-review`, `spec_path == SETUP_SPEC`, `head == HEAD`, `dirty is True`, and that the spec is in
neither the commit tree nor the changed paths. `test_should_open_a_setup_pr_on_main_when_the_agent_
named_the_story_kind` asserts `("main", "main")`.

### Defect 2 — a Lab title does not reach the fixed id

The user's item says `validator_name`; the evidence names the Term Set title instead. `Keqing` is the
`validator_name` and already resolves through `_lab_names` (`test_display_names.py:66`). The lost
address was `Domain 1 App Validator`.

Evidence:

- `evidence/tc-9101-stop.txt` and `evidence/tc-9801-s1-stop.err`: `delivery-manager messaged
  "Domain 1 App Validator", but no Agent has that display name; the message is not recorded`.
- `evidence/tc-9501-dm-health.jsonl` carries `health-problem dm-recipient` at 19:11:09Z and
  19:27:14Z.

Code: `runtime/celestia/shared/domain/rules/display_names.py:71` `_lab_titles` adds
`term_set.display_name(f"lab-1-{member}")` for each open Lab member, pointing at the same fixed id.
The `lab.created` name still maps, so both addresses reach one Agent.

Tests: `test_should_map_the_termsets_lab_title_when_a_session_lists_under_it` asserts
`names["Domain 1 App Validator"] == "lab-1-validator"`; `test_should_record_the_dm_when_the_receiver_
is_a_labs_termset_title` asserts one channel record, one inbox item and one wake for
`lab-1-validator`.

### Defect 3 — the help handoff answers twice

Evidence:

- Guest transcript `~/.celestia/bmad-labs-celestia-factory-test/claude/projects/…/work-delivery-
  manager/e59a9662-….jsonl:184` at `2026-12-05T18:04:14.677Z`:
  `{"status": "refused", "code": "CF302", "message": "Help Request 01a24760-89d1-764c-acdc-
  ecd6b26c3646 is answered; nothing waits for a reply"}`.
- The Validator's own answer was refused at `18:41:30.461Z` for help `01a24782-a3d6-…` after the DM
  answered it (`666d0a2c-….jsonl:143`), the reverse order of the same rule. The UAT report records
  the Dev held `d64e818` for ~36 min.

Code: `runtime/celestia/modules/help/usecases/reply_help_usecase.py:67` now refuses only when the
step is `moved-up` or the same helper already answered; `help_request.py:74` `answered_by` holds the
pure check. A `wait` reply still leaves the step open.

Tests: `test_should_deliver_a_second_helpers_answer_when_another_helper_answered_first` asserts two
replies, two items and two wakes. `test_should_refuse_a_second_answer_from_the_same_helper…` and
`test_should_refuse_an_answered_request_when_it_is_moved_up` stay `CF302`.

### Defect 4 — own spec writable, PR still refuses it

Evidence:

- Guest transcript `…/work-lab-1-story-todo-cli-setup/b670c98b-….jsonl:138`:
  `PreToolUse:Edit hook error: CF202 This path is Protected for your Role and PR kind; propose the
  change through the right PR`.
- `evidence/tc-9401-pr63.json` lists no spec in `files`, so the hand-built PR carried product files
  only, as the previous guard required.

Code: `runtime/celestia/shared/domain/rules/protected_path.py:169` `_allowed` takes `setup_spec`;
`may_write` passes `True`, `story_pr_offenders` passes `False` at `:161`. The write is allowed and
the grade still refuses a committed spec.

Tests: both allow cases (project and quick flow) pass; `test_should_refuse_the_storys_own_spec_when_
a_setup_pr_carries_it` still refuses; the hook-level allow case passes.

### Defect 5 — claims stopped at 90 %

Evidence:

- `evidence/tc-9801-s1-stop.out`: `Budget used today: 92 %. Guard on: claims stopped. 6 health
  problems.`
- `evidence/tc-9701-s4-budget-before.json`: `spent_usd 88.7906`, `guard "normal"` at 19:25:38Z, so
  the guard turned on between that read and the stop.
- The fix report's budget record reads `spent_usd 92.2044`, `guard "claims-stopped"`,
  `guard_reason "budget"`. The UAT report says `$90.28`; the two reports disagree on the dollar
  figure, but both are at or above 90 % of 100.

Code: `runtime/celestia/shared/domain/constants/limits.py:4` is `CLAIM_STOP_SHARE = 0.90`;
`shared/domain/rules/budget_guard.py:26` returns `BUDGET_LIMIT` when `spend_share >= 0.90`. AD-13 and
`configuration.md:12` state the same rule. The yesterday seed in `tc-9701-s4-old-reading.json`
(`104.83`, an unseen session) is baselined to itself, so it adds $0; the s4 PARTIAL is the status
line's model and shape, not the guard.

Verdict: the stop is the designed rule, not an early stop. No code change is right. The fix report's
line reference `limits.py:5` is line 4.

## 3. The `factory-dev` skill

The three statements exist:

- `skills/factory-dev/SKILL.md:72-73`: "one Story PR on `staging` (on `main` for a `kind: setup`
  Story)".
- `:75-76`: "`setup/<slug>` for a `kind: setup` Story".
- `:80-81`: "For a `kind: setup` Story, leave the spec's `in-review` flip **uncommitted**".

They are contradicted twice in the same file:

- `:65-67`: "write your understanding and your build plan in the Story spec under
  `## Implementation Notes`. Commit that text on its own first".
- `:154-155`: "Every commit of a `bmad-build-auto` run carries both trailers, the hand-off commit that
  moves the spec to `in-review` included."

A Dev that follows those lines commits the spec. `story_pr_offenders` then refuses it, so the setup
PR is not product-only and the grade fails. The fix report lists this as a proposed skill sentence,
but the branch already changed this file, so the branch leaves the contradiction in place.

The skill also never says how the spec reaches a `main`-based worktree: `main` holds no
`.ai-aftifacts/specs/` (see `evidence/deploy-refs.txt`, which lists the planning folders), so the
Story's spec exists only on `staging`. The live Dev solved that by fast-forwarding the branch to
`staging`, which is why PR #63 had the whole `staging` history as its diff. A rerun needs one sentence
that names a spec source (for example `git show origin/staging:<spec> > <spec>`), with no commit.

## 4. Mutations

Each fix was removed, the named test run, then the file restored with `git checkout HEAD --`.

| Removed | Edit | Failure |
| --- | --- | --- |
| worktree read | `specs = self._committed_specs(worktree, head, story_id)` | `AssertionError: assert 'blocked' == 'in-review'` at `test_read_build_result_usecase.py:340`; 1 failed |
| base from the record | `base = pr_base(request.kind)` | `AssertionError: assert ('staging', 'staging') == ('main', 'main')` at `test_open_pr_usecase.py:373`; 1 failed |
| Lab title mapping | `names.update(_lab_titles(term_set, lab_records))` → `pass` | `KeyError` in `test_display_names.py`; `ValueError: not enough values to unpack (expected 1, got 0)` at `test_record_sent_message_usecase.py:145`; 2 failed |
| per-helper answer | `if not help_request.is_open:` | `FactoryError: Help Request … is answered; nothing waits for a reply` at `reply_help_usecase.py:68`; 1 failed |
| product-only PR | `setup_spec=False` → `True` in `story_pr_offenders` | `AssertionError: assert () == ('.ai-aftifacts/…/spec-4-4-a-build.md',)` at `test_protected_path.py:699`; 1 failed, 2 passed (both allow cases) |

After the reverts, `git diff` is empty for the product tree and 415 targeted tests pass across the
seven touched suites.

## 5. Findings

1. **The skill still tells the Dev to commit the spec (blocker for the rerun).** Cite
   `skills/factory-dev/SKILL.md:65-67` and `:154-155` against `:80-81`. The grade refuses the commit
   (`protected_path.py:163-165`). Fix the two lines and add the spec source before rerunning the setup
   leg; otherwise the run can fail at the grade for a new reason.
2. **The fix report contradicts the branch on the design edit.** Its "Deferred" section says "Setup
   status source … Not edited here (no design edits)", but `7502f8a0` edits `ARCHITECTURE-SPINE.md`
   (AD-23 bullet) and `designs/01-project-structure/modules.md:178` as clause C33, and the
   correct-course proposal records "user 2026-12-06". That edit is present; the report sentence is
   stale.
3. **The run folder is on `main`, not on the branch.** The fix report points to it as a source; a
   reader of the branch alone cannot open it. It is at `main` `6a5048fa`, also in the guest. Merge
   brings it in, so no action is needed, but the pointer is branch-external.
4. **Dollar figure disagree.** The fix report says `92.2044`; the UAT report says `$90.28`. The guard
   threshold and the stop output both agree on 92 %, so the defect verdict holds; the two documents
   should carry one figure.
5. **Minor line drift.** `limits.py:5` is line 4, `protected_path.py:176` is line 169. No behaviour
   change.

## Limits

- No UAT run was made and no product change was made. The evidence was read from `main` at
  `6a5048fa` and from the guest at `/Users/admin/celestia-factory/tests/uat/run/2026-12-06-01/`. The
  VM was started for the guest read; `tart-box status` now says `factory-lab is off`.
- The setup leg was not rerun. The claim that a live setup Story now reaches `in-review` and opens a
  `main` PR rests on the unit tests and the code path, not on a process observation.
