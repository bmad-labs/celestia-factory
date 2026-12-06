# Fix report — Epic 9 second court sweep (setup leg)

Date: 2026-12-06. Branch `fix/epic-9-setup-live`, base `main` at `296a0256`.
Source defect report: `report-uat-epic-9.md`; run `tests/uat/run/2026-12-06-01/`.

## Result

| # | Defect | Verdict | Commit |
| --- | --- | --- | --- |
| 1 | Setup status source and setup PR base | **Fixed** | `fix(9-4): target main and read a setup Story's spec from its worktree` |
| 2 | DM to a Lab Term Set title lost (`dm-recipient`) | **Fixed** | `fix(observing): resolve a Lab Term Set title to its fixed id` |
| 3 | Help Request handoff deadlock (`CF302`) | **Fixed** | `fix(help): deliver every helper's answer at one step` |
| 4 | `bmad-build-auto` spec write refused `CF202` | **Fixed** | `fix(guarding): allow a Dev to write its own spec on a setup branch` |
| 5 | Claims stopped at 92 % | **Correct by design** — no code change | — (recorded below) |

Every defect has a test that failed before its fix. The run folder was read from the guest
(`/Users/admin/celestia-factory/tests/uat/run/2026-12-06-01/`) and the DM/Dev/Validator transcripts in
the guest home. The VM was started for diagnosis and stopped before this report.

## 1. Setup status source and setup PR base

**Symptom.** PR #63 targeted `staging`; the setup run never reached `in-review`; the User merged by hand
and Escalation #65 accepted it.

**Verified cause.** Two failures in one live sequence:

1. A setup Story branches from `main`, where its spec does not exist. The Dev transcript shows the workaround:
   "fast-forwarded branch to origin/staging so the spec exists". That put the branch on `staging` history,
   and the Dev then asked for a PR the runner could open only as a Story.
2. `PR_BASES["setup"]` was already `main` (`shared/domain/rules/github_writes.py:31`), so the staging base
   came from a `kind: story` call on the setup worktree. `OpenPrUseCase` read the base from the Agent's
   `kind`, never from the kind the worktree records.

**Fix.**

- `open_pr_usecase.py:123` `_kind`: a recorded `kind: setup` worktree always selects `setup`, so the base is
  `main` whatever kind the Agent typed (AD-23: the Story kind picks the base, never the Agent).
- `read_build_result_usecase.py:422` `_setup_worktree` and `:435` `_worktree_specs`: a setup Story's result
  reads `status:` from its worktree, including the uncommitted flip. Every other Story still reads the
  commit `HEAD` names. The setup PR therefore carries product files only; the spec never enters it.
- The sync's status-only `done` on `staging` already exists
  (`delivery/commands/handlers/sync_staging_handler.py:258` `_write_setup_done`) and its tests pass.

**Tests.**

- `test_should_read_the_setup_spec_from_the_worktree_when_the_flip_is_uncommitted` — red before:
  `status == "blocked"` (`no spec at HEAD`); green: `in-review`, `head == HEAD`, `dirty is True`, the spec
  is in neither the committed tree nor the changed paths.
- `test_should_open_a_setup_pr_on_main_when_the_agent_named_the_story_kind` — red before: `staging`;
  green: `main`.
- `test_should_open_a_setup_pr_on_main_when_the_dev_agent_asks` still passes.
- `test_sync_staging_handler.py`: 71 passed, including the four setup `done` cases.

### 1b. The setup worktree receives the plan spec (verifier follow-up)

**Symptom.** A setup worktree branches from `main`, but the Story spec is a Ticket Tree file that lives on
the plan tree (`staging`). The Dev could not read it, and it must not enter the setup PR.

**Fix.** `dispatch_story_usecase.py:330` `_copy_setup_spec` copies the one spec the plan tree holds for the
Story into the setup worktree as a plain **untracked** file, after the worktree exists and before
`LaunchSessionCommand`. It never stages or commits the file, so `_spec_path` names it in the Dev prompt and
the setup PR still carries product files only. A feature Story never enters this path.

**Tests** (`test_dispatch_story_usecase.py`, real git):

- `test_should_copy_the_plan_spec_untracked_when_a_setup_story_is_dispatched` — red before:
  `FileNotFoundError` on the spec read; green: the file holds the plan text, `git ls-files --others` lists
  it, and `git ls-tree HEAD` does not.
- `test_should_not_copy_the_plan_spec_when_the_story_is_a_feature` — green: no spec in the feature worktree.

## 2. DM to a Lab Term Set title

**Symptom.** The DM messaged `Domain 1 App Validator`; no record; health problem `dm-recipient`.

**Verified cause.** `lab.created` held `validator_name: Keqing`, but after the restart the session listed as
`Domain 1 App Validator` (the DM transcript `ListAgents` output; the handover note says "use that name with
SendMessage, not Keqing"). `display_name_index` indexed only the names held by `lab.created` and the Term
Set's shared names, so the Term Set's own Lab title had no mapping. The health digest at 19:27:14Z quotes:
`delivery-manager messaged "Domain 1 App Validator", but no Agent has that display name`.

**Fix.** `display_names.py:71` `_lab_titles` adds the Term Set's title for each open Lab member
(`Domain 1 App Validator`, `Domain 1 Dev Agent`) as a second address for the same fixed id. The
`lab.created` name still resolves; both point at one id.

**Tests.**

- `test_should_map_the_termsets_lab_title_when_a_session_lists_under_it` — red before: `KeyError`.
- `test_should_record_the_dm_when_the_receiver_is_a_labs_termset_title` — the message is recorded to
  `lab-1-validator`, one inbox item, one wake; no health problem.

## 3. Help Request handoff deadlock

**Symptom.** The Validator answered and deferred to the DM; the DM's answer was refused `CF302`; the Dev held
`d64e818` for ~36 min.

**Verified cause.** A Lab request named two helpers: `["lab-1-validator", "delivery-manager"]` (the DM is a
member of the Lab `general` Channel). `ReplyHelpUseCase` refused every answer once the step was `answered`,
so the first helper's deferral closed the step and the DM's substantive answer was lost. DM transcript:

```text
18:04:14  celestia help-request reply ... --help-id 01a24760-...
          {"status": "refused", "code": "CF302",
           "message": "Help Request 01a24760-... is answered; nothing waits for a reply"}
```

The state refusal is `reply_help_usecase.py:67` reading `is_open`, which is false for any answer.

**Fix.** A step may take one answer per helper asked there: a second answer by the **same** helper is still
`CF302`, and a `moved-up` step still refuses every answer. The requester gets one `help-reply` item and one
wake per answer, so the DM's decision ends the handoff at the same ladder step. `help_request.py:74`
`answered_by` holds the pure check.

**Tests.**

- `test_should_deliver_a_second_helpers_answer_when_another_helper_answered_first` — red before: `CF302`;
  green: two replies, two items, two wakes, status `answered`.
- `test_should_refuse_a_second_answer_from_the_same_helper_when_it_already_answered` — still `CF302`.
- `test_should_refuse_an_answered_request_when_it_is_moved_up` — unchanged, `CF302`.

## 4. `bmad-build-auto` spec write refused `CF202`

**Symptom.** Every spec write on the setup branch was refused `CF202`; the Dev built by hand.

**Verified cause.** The Dev's help request names the exact path and branch:
`.ai-aftifacts/specs/spec-todo-cli/stories/setup-toolchain.md` on
`setup/add-the-toolchain-pyproject-toml-uv-lock-gitignore`. The hook's AD-23 row excluded the Story's own
spec on every `setup/*` branch (`protected_path.py`, old line `_own_spec(...) and not
branch.startswith(SETUP)`). That also broke `bmad-build-auto`'s status flip and hand-off commit.

**Fix.** `protected_path.py:176` `_allowed` takes `setup_spec`: the write path allows the Dev's own spec on
its setup branch, while `story_pr_offenders` (`:163`) still refuses a setup PR that carries it. The flip
stays uncommitted; the grade still keeps the PR product-only (AD-23, J13).

**Tests.**

- `test_should_allow_the_storys_own_spec_when_the_branch_is_a_setup_branch` (project and quick flows) —
  red before: `False`; green: `True`.
- `test_should_allow_the_storys_own_spec_when_a_setup_branch_write_names_it` (hook level) — green.
- `test_should_refuse_the_storys_own_spec_when_a_setup_pr_carries_it` — unchanged, still refused.

## 5. Budget guard at 92 %

`budget.json` at stop:

```json
{"day": "2026-12-05", "budget_usd": 100.0, "spent_usd": 92.2044,
 "guard": "claims-stopped", "guard_reason": "budget"}
```

The designed rule stops claims at **90 %** of the daily budget
(`shared/domain/constants/limits.py:5`, `CLAIM_STOP_SHARE = 0.90`; spine AD-13; configuration.md:12
"claims stop at 90 %"). The meter pass reads the last status-line total, so the reading that turned the
guard on was at or above 90 %, and spend kept rising to 92.20 % from Agents already running. This is the
designed rule, not an early stop. No code change. Existing tests cover 89.99 / 90.0 / 100.0.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | 1151 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | **6758 passed**, 0 failed, 394 s |
| `node --test "installer/**/test_*.mjs"` | 37 tests, 37 pass, 0 fail |

## Deferred and proposed doc corrections

- **Help reply contract.** `designs/03-ingress-api/rpc/agent.help-request.reply.md` says CF302 when "the
  request is no longer open". The code now allows one answer per helper on an `answered` step; a design row
  needs that nuance. Not edited here (no design edits).
- **Setup status source.** AD-6 says the result reads the commit `HEAD` names; the leader decision makes a
  setup Story read its worktree. The spine/design row needs the exception. Not edited here.
- **Skill wording.** `factory-dev` now names the setup exception (`bcf157b5`, `598aa3bd`). Its sentence sits
  before the build step, so the `## Before you code` section still ends with the `bmad-build-auto` handoff the
  skill test reads.
- **Live UAT.** TC-9.4-01 and the help-handoff case were not rerun. This report is the code fix; the court
  run is the User's next step.
- Not touched: the standing findings (Wiki `CF412`, board item, PO compaction/worktree).
