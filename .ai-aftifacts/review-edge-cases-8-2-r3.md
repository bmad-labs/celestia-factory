# Edge Cases Hunter — Story 8.2, round 3 (closing)

Lens: `edge-cases-hunter` (`bmad-code-review`). Scope: `git diff c4e3c2f..a1d7d24` on
`feat/8-2-po-asks-first`, with `81a3a61..a1d7d24` for context. Read only; no edits; nothing started.

E3, E8 and E12 stay deferred (`triage-8-2-r2.md`). This pass hunts the corners the round-2 text
creates.

## What I read

- `skills/factory-po/SKILL.md:15-35` (Boot), `:381-462` (Plan PR and approval) whole.
- `skills/factory-delivery-manager/SKILL.md:308-337` (Merge a Plan PR).
- The code each new sentence reaches:
  `runtime/celestia/shared/domain/rules/agent_command_catalog.py:727-787` (`celestia decision record`
  schema), `:1194-1228` (`celestia comment` schema), `:1265-1295` (`records tail`),
  `runtime/celestia/shared/domain/rules/record_catalog.py:63-67` (record name `decisions`),
  `record_files.py:34-54` (name lookup), `decision.py:50-72` (`same_decision`, `approves_plan`),
  `runtime/celestia/modules/help/usecases/record_decision_usecase.py:54-96`,
  `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:704-780` (`_merge_plan`),
  `:1848-1868` (`_check_pr`, `_approval`), `:1923-1942` (`_approve`),
  `runtime/celestia/shared/domain/rules/plan_change.py:30-71` (`stay_refusal`),
  `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:45-67` (Bash guard).
- The two new skill tests.

## The five asked corners

| Corner | Answer |
| --- | --- |
| User agrees to one unit, refuses another | Defect E13: the refused unit's drafted Stories have no rule, and two agreed units in one PR can never both approve (E14) |
| Boot re-ask before or after the interview answers; loop when the User never answers | Defect E16: the re-ask sits before step 6 and "stop before any other step" skips it on every start; the check also cannot run (E15) |
| The comment carries the read-back, the DM reads the body | Clean: the DM skill's Plan path reads the head and the record, never the body (`factory-delivery-manager/SKILL.md:308-337`) |
| One request id per head; retry of the same head | Retry is safe (`same_decision` returns the first answer), but a changed answer at the same head is not (E18) |
| A full 40-character SHA: `celestia pr show` does not exist; does the skill name a runnable command | Clean: `git rev-parse HEAD` runs; the Bash guard denies only `gh` writes and holdout reads (`check_tool_use_usecase.py:45-67`) |

## Findings

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| E15 | high | `skills/factory-po/SKILL.md:21` | The Boot check reads `--record decision`, but no record file has that name: the canon name is `decisions` (`record_catalog.py:63-67`), and the lookup is exact (`record_files.py:34-54`), so the call answers `CF102` and the D2 re-ask never runs | Change to `--record decisions`, in the skill and in `test_po_skill_plan_approval.py:158` |
| E14 | high | `skills/factory-po/SKILL.md:424-436` | "Plan only the units the User agreed to" (plural) and "one `request_id`" collide: `approves_plan` matches one `work_unit` (`decision.py:66-72`), `_approve` stamps one unit (`execute_request_usecase.py:1928`), and the first squash merge closes the PR (`:727-732`), so a second agreed unit never gets `approved_by:` and its Stories answer `CF413` for good | Say one Plan PR carries one work unit; a second agreed unit takes its own PR, record and merge |
| E16 | medium | `skills/factory-po/SKILL.md:22` | "ask the question again in your pane and stop before any other step" stops Boot itself, so steps 2-6 (memory, priorities, `SendMessage`, interview answers) never run while the question waits, on every start | Stop the plan work, not Boot: run the remaining Boot steps, then wait in the pane |
| E13 | medium | `skills/factory-po/SKILL.md:421-424` | After "restate the rest in your pane and wait again", step 3 writes and opens the PR with no rule for the refused unit's drafted Stories, so its files can ride in, and a split's cut to the agreed unit is never undone | Name it: leave the refused unit's files out of the commit, put the agreed unit back as the User approved it, ask the refused unit as its own question |
| E17 | medium | `skills/factory-po/SKILL.md:21-22` | "no record covers that unit at the head the note names": a Handover Note holds no head (`agent_command_catalog.py:135-177`), and no head exists when the question is asked, so an older record for the unit passes the check and the re-ask is skipped | Test "no record covers that unit" (add the head only after a PR exists), and search with `celestia records search --record decisions` instead of a fixed last 5 |
| E18 | medium | `skills/factory-po/SKILL.md:437-440` | `CF104` tells the PO to call again with a new `request_id` at the same head, but `approves_plan` returns the first matching record (`decision.py:80-90`), so the corrected words never approve, and `:457` forbids the second record | Say a changed answer needs a new head; never write a second record at one head |
| E19 | medium | `skills/factory-po/SKILL.md:426-428` | The only sentence for AC 2's "or is updated" names `celestia comment` with none of its required fields: `request_id`, `target`, `number` and `text` (`agent_command_catalog.py:1194-1228`), so the call answers `CF101` | Name them: `target: pr`, the PR's `number`, the read-back as `text`, one `request_id` for this comment |

## Deletion check

No behavior lost. The old step 3 field `sha` "AS SHOWN ON THE PR" is replaced by "that 40-character
head", and the failure of a `decision record` call gains a branch. No orphan.

## Claims check

- Build report D2 says Boot "checks `celestia records tail --record decision --n 5`" — false: the name
  is `decisions`, so the call is `CF102`. E15.
- Build report D4 says `celestia pr show` does not exist and `git rev-parse HEAD` is the accepted read —
  true, and the command runs for the PO.
- Build report D5 says a new head takes a new `request_id` — true; `same_decision` returns the first
  answer on a same-head retry (`decision.py:50-57`).
- Build report D3 says no command edits a PR body — true (`open_pr_usecase.py:70-72`).
- "No sentence was dropped": true for the seven-step loop; the old five steps all survive.

## Not verified

- No run: the diff is prose and prose tests. Every finding above is a path trace against the code.
- E14 needs a Plan PR that adds two units; I traced it in `_merge_plan` and `stay_refusal`, not by
  running the runner.
- E18 needs a `CF104` at one head; I traced `_answer_again` and `approves_plan`, not a call.
