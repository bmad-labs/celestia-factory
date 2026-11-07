---
title: '6.4 Delivery Manager and Review Lead restart fresh each Epic'
type: 'feature'
created: '2026-11-07'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '4851649de666b4dbf79610ffeecfbdad4c7badb9'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/P_HANDOVER.schema.json'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** the Delivery Manager and the Review Lead run in one session for the whole build. At an Epic
edge they carry a full, stale context into the next Epic, and nothing makes them write down what the next
session must know (FR-35).

**Approach:** the Retro PR merge starts the restart. `ExecuteRequestUseCase._merge_retro` sends one
`EpicRestartCommand`, and `EpicRestartUseCase` puts both Roles into one `restart` record of the one
shutdown order: a notice that asks for the Handover Note before the save, then SIGTERM, then SIGKILL, then
`session.ended` with `end_reason: epic-restart`. Each step carries `Relaunch.fresh`, so the session comes
back on its Role skill with no transcript and reads its own Handover Note first.

## Boundaries & Constraints

**Always:** one record for both Roles, so one order ends them; the notice is keyed by the unit and the
Role, so a repeated ask writes no second item or step; a Story of the unit that still runs holds the
restart back, and the next merged replay asks again; an unreadable plan or run state holds it back too; a
factory stop or a Lab destroy that owns `registry/stop.json` is never joined; a save on an `epic-restart`
step with no `epic` Handover Note since its notice logs a missed handover and the stop goes on.

**Never:** no new record kind, schema, error code or Agent action; no `designs/` or planning edit; the
runner never writes the Handover Note; the restart never waits for the handover, because the stop order
reads the save alone; no second session id is minted for a resumed restart.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| MERGED | a `retro/*` PR merges | one `restart` record, two `NOTICE` steps, one notice and one wake per Role | N/A |
| REPLAY | the same merged PR asked again | no second notice or step | N/A |
| ONE SESSION | the DM has no registry entry | the Review Lead alone is restarted | N/A |
| RUNNING | a Story of the unit is `claimed`…`merging` | nothing written; the log names the Story | N/A |
| PARKED | every Story of the unit is `merged` or `parked` | the restart runs | N/A |
| NO PLAN | the plan does not read, or holds no such unit | nothing written; the log names the wait | one warning |
| STOP OWNS | `registry/stop.json` is a `stop` or `session` record | nothing written; the log names the owner | N/A |
| NO SAVE | the 180 s timeout passes | SIGTERM, then `session.ended` with `final_save: false` | the missed save is logged |
| SAVED | `celestia final-save` arrives | the step is done at once | N/A |
| NO NOTE | a save on an `epic-restart` step with no `epic` note since the notice | the stop goes on and the miss is logged | N/A |
| RELAUNCH | the step is done | a launch with a new session id, no `--resume`, the Role skill prompt | a failed launch retries, then opens a health problem |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/epic_restart.py` — `EPIC_RESTART_ROLES`, `epic_restart_notice`,
  `epic_restart_key`, `unit_last_story`, `unit_still_running`, `review_in_flight`, `epic_handover_written`
- `runtime/celestia/shared/domain/entities/epic_restart_ask.py`,
  `shared/domain/repositories/epic_restart_repository.py`,
  `shared/files/repositories/json_epic_restart_repository.py` — `registry/epic-restart.json`, the ask a
  refusal held back (a file that does not parse raises and is never overwritten)
- `runtime/celestia/shared/domain/rules/retro_pr_only.py` — `retro_unit`, the unit a Retro PR ends
- `runtime/celestia/shared/domain/rules/can_claim.py` — the `restart_pending` gate (`CF413`, `epic-restart`)
- `runtime/celestia/shared/domain/entities/shutdown.py` — `Relaunch.fresh` and its document keys
- `runtime/celestia/modules/sessions/commands/epic_restart_command.py` — `EpicRestartCommand`
- `runtime/celestia/modules/sessions/commands/handlers/epic_restart_handler.py` — the handler
- `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py` — the one record, its keys and its guard
- `runtime/celestia/modules/sessions/usecases/notices.py` — one notice and one wake, shared by three ends
- `runtime/celestia/modules/sessions/usecases/relaunch.py` — `relaunch_command(..., fresh)`
- `runtime/celestia/modules/sessions/usecases/confirm_final_save_usecase.py` — the missed-handover log
- `runtime/celestia/modules/sessions/usecases/stop_session_usecase.py`,
  `restart_on_signal_usecase.py` — both use `send_notice`
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` — `_epic_restart`
- `runtime/celestia/apps/runner_app.py` — the use case, its handler, its snapshot and the final-save store
- `skills/factory-delivery-manager/SKILL.md`, `skills/factory-review-lead/SKILL.md` — `## Handover Note`
  with the FR-35 points, and the DM's duties after a restart
- `tests/uat/testcases/TC-6.4-01…04`, `tests/uat/test-plan.md` — the user-visible proof

## Tasks & Acceptance

- [x] AC 1: the merged Retro PR makes the runner assemble one `restart` record for the DM and the Review
      Lead, each step `epic-restart` with a fresh relaunch, and each Role's notice asks for the Handover
      Note before the save.
- [x] AC 1: `Relaunch.fresh` keeps no transcript, so the new session is a new session id with
      `resumed: false` and its first prompt names the Role skill.
- [x] AC 2 and 3: each Role skill carries a `## Handover Note` section with its FR-35 points, and the DM's
      section names the duties after the restart (new Labs, Lab Wikis, Wiki Proposal).
- [x] AC 4: the restart waits while a Story of the unit still runs, and a repeated ask writes no second
      notice or step.
- [x] AC 4: a save with no `epic` note since the notice logs a missed handover; the stop order is never
      gated on it.

## Implementation Notes

- **One sender, on both merge outcomes.** `_merge_retro` sends the command after `_merge_pr` and on the
  `merged_at` short-circuit, so a replay after a crash still restarts. A merge request that names no
  `work_unit` is not a lost restart: the unit comes from the request, else the `retro/<unit>` branch, else
  the retrospective document the PR carries (`retro_pr_only.py:51`), and a PR that answers none of the
  three is refused `CF101` before the merge, because a unit ended with no restart carries its context on.
- **One record, both Roles.** `EpicRestartUseCase` writes `Shutdown(mode=RESTART)` with one `NOTICE` step
  per Role, so `AdvanceStopUseCase` sends the notice, waits for the save or `FINAL_SAVE_TIMEOUT`, signals,
  records `session.ended` and closes the window, and `RestartOnSignalUseCase` relaunches each done step and
  deletes the record. No second stop order was written.
- **The key is the unit, its last Story and the Role.** `runner:notice:epic-restart:<unit>:<last-story>:<role>`
  is looked up before the append. The unit's last Story marks one ending: a re-planned unit answers a new
  key and restarts again, and a plan that names no Story falls back to `unit_key`'s path digest
  (`plan_lookahead.py:33`).
- **A notice is not a landed restart.** The key suppresses a second notice only. Every Role gets its step
  even when its key exists, so a crash between the notices and `_stop.save` still ends both sessions; and
  a Role counts as landed only when its Epic step is in the record or its launch wrote `session.ended`
  with `end_reason: epic-restart` after the notice (`epic_restart_usecase.py:181`). A replay after a
  finished restart therefore writes no second step.
- **The guard reads every run state, and only `merged` or `parked` ends a Story.** A Story of the unit
  with no run state holds the restart, because a read that failed is not a merge; a `reviewing` or
  `validating` run of any unit holds it too, because the Review Lead ends with the Epic.
- **A refusal keeps the ask, up to twenty tries.** `EpicRestartUseCase` writes
  `registry/epic-restart.json` (`{work_unit, story_id, requested_at, attempts}`) before it returns on any
  refusal, and the `loop` entry `sessions.epic-restart` retries it. The twentieth try opens the health
  problem `epic-restart:<unit>` naming the blocker and drops the ask, so a vanished unit or a Role that
  never goes idle cannot retry for ever. `registry/stop.json` stays the only stop order.
- **A snapshot that does not parse is kept.** The repository raises instead of answering "no ask", the use
  case opens `epic-restart:registry` and writes nothing, so a cut file is never overwritten and the User
  can fix it. A claim then answers `CF413` naming the restart rather than starting the next unit.
- **A Role that is not idle holds both.** One order ends the two Roles, so a Delivery Manager mid-answer
  is not killed to restart beside an idle Review Lead; the next loop tick asks again.
- **The notice goes first, then the record.** A crash between the two leaves notices and no kill, which is
  the safe half; the ask is on disk before either, and the next tick writes the missing steps without a
  second notice.
- **A foreign restart is upgraded, not joined.** A `signal-restart` step at `NOTICE` gets its own Epic
  notice unless its key exists, a fresh relaunch, `end_reason: epic-restart` and a reset `noticed_at`, so
  the Agent hears the handover before the signal; a step at `TERM` or `DONE` is left to its record.
- **A restart record cannot wedge the factory.** When the runtime deploy does not read and every step is
  `DONE`, `RestartOnSignalUseCase` keeps the record for `RELAUNCH_ATTEMPTS` reads, then opens the
  `restart` health problem and clears it, so `registry/stop.json` stops answering `CF410` to every request.
  A record with no step left is cleared at once.
- **The claim waits for the restart.** `can_claim` answers `CF413` with the reason `epic-restart` for a
  Story of another unit while an ask still holds the Delivery Manager (`can_claim.py:143`), fed from the
  same snapshot in `SetRunStateUseCase`. This is AC 4's "before the DM claims the first Story of the next
  Epic"; the deferred entry it closed is gone.
- **The merge is a fact.** `_epic_restart` catches `Exception` (`# noqa: BLE001`), so a `KeyError` from a
  bad record cannot turn a landed merge into `CF999` or lose its `request.done`.
- **The handover is observed, not enforced.** The stop order reads the save. `ConfirmFinalSaveUseCase`
  reads the Agent's own `handover/notes.jsonl` and logs a warning when an `epic-restart` save arrives with
  no `scope: epic` note at or after the step's notice. The notice prints
  `celestia handover write --scope epic --work-unit <unit> --request-id <id> --text <note>`, every flag the
  schema requires. A quick unit is the longest id, `spec-` plus twenty characters, and the line is 193
  characters then: the command and `SAVE` alone fill it, so the fixed prose is gone and `send_notice` still
  passes every summary through `inbox.summary()`.
- **`Relaunch.fresh` is a document key.** `to_document` writes `fresh: true` only when set, so a
  `signal-restart` record keeps the shape it had, and `from_document` reads a missing key as False.
- **The notice loop is one helper.** `send_notice` holds the append, the wake and the log line the three
  ends shared; `cause` names the end in the warning, so the existing "stop notice" and "restart notice"
  lines stay.
- **Three design spots disagree with the code.** `modules.md` gives `EpicRestartHandler` "`StopSessionCommand`
  then `LaunchSessionCommand`", which would launch beside a live process; the one shutdown order is used
  instead. `modules.md:150` lists the Epic restart after a Story merge; it now hangs off the Retro merge.
  `01-project-structure/README.md:124` lists the runner's `registry/` files and omits `epic-restart.json`,
  and the sessions entry table has no `loop` row for `sessions.epic-restart`. `can_claim`'s documented
  order and the `shared-domain.md` rule table do not name the restart check either. All are reported for
  `bmad-correct-course`; `designs/` stays unedited.

## Verification

**Verifier.** Independent pass on `feat/6-4-epic-restart` over the working tree, 2026-11-07, round 5, after
the UAT runs `2026-11-07-05` and `2026-11-07-06`. No acceptance criterion is marked done.

**Gates.**

| Command | Result |
| --- | --- |
| `ruff format --check` | `1006 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5310 passed in 271.86s` (baseline 5203, so 107 new) |
| `node --test "installer/**/test_*.mjs"` | `36 pass, 0 fail` |

**Targeted suites.**

| Suite | Result |
| --- | --- |
| 15 suites this Story touches, `--collect-only` | `370 tests collected` |
| `test_execute_request_usecase.py` | `243 passed` at the gate |

**Mutation check.** One seam per finding removed, the named tests run, the seam restored. Each restore left
the builder's tree byte-identical (sha256 per file, then `git diff --stat` reads `30 files changed, 703
insertions(+), 90 deletions(-)` and `git status --short` 51 entries, two of them UAT run folders).

| # | Finding | Mutation | Tests that failed |
| --- | --- | --- | --- |
| 1 | N1 | `epic_restart_usecase.py:191`: `_landed` ends `return True` instead of reading `session.ended` | `test_epic_restart_usecase.py:572`, `:597` (2 failed, 8 passed) |
| 2 | N2 | `epic_restart_usecase.py:280`: `_due` appends `(entry, upgraded, False)`, so an upgraded step gets no notice | `test_epic_restart_usecase.py:502`, `:527` (2 failed, 3 passed) |
| 3 | N3 | `epic_restart.py:47`: `handover_command` drops `--request-id <id>` | `test_epic_restart.py:104` (1 failed, 60 passed) |
| 4 | N4 | `epic_restart_usecase.py:340`: `if ask.attempts >= ATTEMPT_CAP:` → `if False:` | `test_epic_restart_usecase.py:121`, `:137` (2 failed) |
| 5 | N5 | `json_epic_restart_repository.py:22`: a parse failure answers `()` again | `test_epic_restart_usecase.py:150` (1 failed, 32 deselected) |
| 6 | N6 | `restart_on_signal_usecase.py:109`: `if self._deploy_misses < RELAUNCH_ATTEMPTS:` → `if False:` | `test_restart_on_signal_usecase.py:498` (1 failed, 2 passed) |
| 7 | N7 | `can_claim.py:143`: `if restarting is not None:` → `if False:` | `test_set_run_state_usecase.py:587` (1 failed, 1 passed) |
| 8 | N8 | `execute_request_usecase.py:815`: the unit is no longer derived from the branch | `test_execute_request_usecase.py:5288` (1 failed, 1 passed) |

**AC → seam → test.**

| AC | Seam | Named tests |
| --- | --- | --- |
| 1, sender and unit | `execute_request_usecase.py:767` (merged short-circuit), `:791` (`_merge_retro`), `:801` `_retro_unit`, `:1204` `_epic_restart` | `test_execute_request_usecase.py:5252`, `:5264`, `:5277`, `:5288`, `:5302` |
| 1, one record, both Roles | `epic_restart_usecase.py:97` `execute`, `:208` `_guard`, `:246` `_due`, `:275` `_step`, `:293` `_upgrade` | `test_epic_restart_usecase.py:248`, `:267`, `:280`, `:328`, `:347`, `:502`, `:527`, `:551`, `:674`, `:692` |
| 1, notice, key, 200-char cap, request id | `epic_restart.py:37` `epic_restart_notice`, `:46` `handover_command`, `:51` `epic_restart_key`, `:60` `unit_last_story`; `notices.py:20` `send_notice` | `test_epic_restart.py:70`, `:81`, `:93` both params, `:104`, `:116` both params, `:127`, `:138`, `:149`; `test_epic_restart_usecase.py:310` both params; `test_notices.py:18` |
| 1, a landed restart, not a notice | `epic_restart_usecase.py:172` `_unlanded`, `:181` `_landed`, `:132` `_land`; `epic_restart.py:97` `epic_session_ended` | `test_epic_restart_usecase.py:328`, `:572`, `:597`, `:619` |
| 1, fresh relaunch | `relaunch.py:33`; `shutdown.py:41`, `:132`, `:199` | `test_relaunch.py:113`; `test_shutdown.py:243`, `:265`; `test_epic_restart_usecase.py:248`, `:502` |
| 1 and 4, a refusal keeps the ask | `epic_restart_usecase.py:126` `retry`, `:329` `_hold`, `:357` `_drop`, `:345` `_give_up`, `:48` `ATTEMPT_CAP`, `:316` `_asks`; `json_epic_restart_repository.py:14` `read`; `sessions_module.py:41` | `test_epic_restart_usecase.py:121`, `:137`, `:150`, `:381`, `:394`, `:411`, `:651`; `test_json_epic_restart_repository.py`; `test_sessions_module.py` |
| 1, the claim waits for the restart | `can_claim.py:143`; `set_run_state_usecase.py:343` `_restart_pending` | `test_can_claim.py` restart rows; `test_set_run_state_usecase.py:587`, `:605` |
| 4, waits for a running Story or a review | `epic_restart.py:67` `unit_still_running`, `:78` `review_in_flight`; `epic_restart_usecase.py:208`–`:244` | `test_epic_restart.py:182`, `:194`, `:206`, `:218`, `:230`, `:243`, `:255`; `test_epic_restart_usecase.py:428`, `:445`, `:462`, `:480` |
| 4, missed handover is logged, never gated | `epic_restart.py:87` `epic_handover_written`; `confirm_final_save_usecase.py:53`–`:54`, `:57` | `test_epic_restart.py:266`, `:277`, `:288`, `:299`, `:310`; `test_confirm_final_save_usecase.py:115`, `:127`, `:141` |
| 2, DM note and the duties after the restart | `factory-delivery-manager/SKILL.md:33`, `:40`, `:47`, `:50`, `:109` | `test_delivery_manager_skill_restart.py:36` (6 params), `:47`, `:58`, `:69`, `:87` |
| 3, Review Lead note | `factory-review-lead/SKILL.md:33`, `:40`, `:45`, `:50` | `test_review_lead_skill_restart.py:35` (6 params), `:46`, `:57`, `:68` |

**Weak tests and gaps.**

- `test_epic_restart_usecase.py:310` still writes `request_id` and `text` itself, so it proves the schema and
  not the printed flags; the flag half now hangs on `test_epic_restart.py:104` alone.
- AC 2 and AC 3 have no UAT case. They live in skill text, which a run cannot observe, so the unit tests are the
  only proof; say so if a case is expected.
- No unit test lands a restart through `retry()` after a *running Story* ends: `:394` retries after a stop
  record, and `:411` lands after the Story ends but calls `execute`. The composition is proven only by
  `TC-6.4-04`'s second leg in `tests/uat/run/2026-11-07-07/`.
- `TC-6.4-01` asserts the Delivery Manager's bell holds two wake lines (the notice and the merge's own
  outcome). That count comes from `WakeAgentHandler`'s re-arm rule, read by hand; no run has observed it.

**UAT.**

| Case | Proves | Plan check | Result |
| --- | --- | --- | --- |
| `TC-6.4-01` | AC 1: the merged Retro PR writes one `restart` record for both Roles; each notice is keyed `runner:notice:epic-restart:epic-6:6-3:<role>`, gives the Handover command first with `--work-unit epic-6` and `--request-id <id>`, then the save; the merge's own `request-outcome` item is told apart; each bell rings for the notice | plan valid for the real `YamlPlanRepository`; ids, two-space endings, `bash -n` on 3 blocks | **PASS** 2026-11-07-05, twice (`tc-6401`, `tc-6401b`): 11/11 lines |
| `TC-6.4-02` | AC 1: with no save, the 180 s timeout ends both sessions with `end_reason: epic-restart` and logs both misses | same | **PASS** 2026-11-07-05: 8/8 lines |
| `TC-6.4-03` | AC 1: both come back with a new session id, no `--resume`, a first prompt naming the Role skill, and the Term Set names; each save answers `data.acknowledged` | same | **PASS** 2026-11-07-06: 10/10 lines |
| `TC-6.4-04` | AC 4: a Story of the unit still `building` holds the restart back, sends no notice, keeps `registry/epic-restart.json`, refuses a claim of Story `7-1` with `CF413` and reason `epic-restart`, and logs the wait; once the Delivery Manager parks Story `6-2` through `celestia run set`, the `loop` entry lands the restart with keys on `6-2` and drops the ask | same | **PASS** 2026-11-07-07: 13/13 lines |

**UAT run 2026-11-07-05.** The VM `factory-lab`, headless; evidence in `tests/uat/run/2026-11-07-05/`.
`TC-6.4-01` proved the whole AC 1 record path end to end: one `restart` record, both steps `epic-restart`
with `fresh: true`, one keyed notice per Role, the merge's own item told apart, and 2 + 1 wakes.
`TC-6.4-02` proved the timeout half: both `session.ended` records read `epic-restart` with
`final_save: false`, the registry loses both entries, the record is gone, and both misses are logged.
`TC-6.4-03` observed the behaviour it exists to prove (new session id, `resumed: false`, the Role skill
prompt in both relaunches, 8 of 10 lines green) but two lines could not pass: the save answer is plain
text unless `--json`, and the Review Lead's relaunched name is the Term Set's `Neuvillette`, not the
name the case registered. `TC-6.4-04` observed the held ask, the silent merge and the `CF413` refusal
(8 of 11 lines) but its second leg hand-edited `runs/6-2/state.jsonl`, which the runner's write journal
discards, so the guard kept blocking.

Both defects were in the cases. The fixes: `celestia final-save --json` and a `data.acknowledged` read;
`Neuvillette` as the expected launch name; a tolerant `grep -c … || true` for the zero-match check; and
the park now runs as a real move, `celestia run set parked` from the registered Delivery Manager, which
is the canon's `building → parked` writer and still proves "merged or parked".

**UAT run 2026-11-07-06.** The VM `factory-lab`, headless; evidence in `tests/uat/run/2026-11-07-06/`.
`TC-6.4-03` passed 10/10: both saves answered `data.acknowledged`, both sessions ended `epic-restart`
with their save, and both came back with a new session id, `resumed: false`, no `--resume`, the Role
skill prompt and the Term Set names `Domain Keeper` and `Neuvillette`. `TC-6.4-04` reached 12 of 13
lines in two runs: the held ask, the silent merge, the `CF413` refusal, the park answering `ok` and the
restart landing with keys on `6-2` all held; only line 231 failed, because it grepped `"to": "parked"`
while the runner writes records with `separators=(",", ":")`
(`jsonl_record_repository.py:182`), so the record reads `"to":"parked"`.

The fix is case-only: the state log is seeded in the runner's compact shape and both state assertions
use the compact pattern. Every other pattern in the four cases reads a fact file the case's own Python
prints, a harness line or the runner's text log, so no other pattern can meet this defect. `TC-6.4-04`
then passed 13/13 in run `tests/uat/run/2026-11-07-07`: the merge answered `ok` with no restart record,
the ask survived as `epic-6/6-2`, the claim was refused `CF413`, and the park landed both steps and both
notices.

AC 2 and AC 3 remain BLOCKED: the two Handover Note sections live in skill text, which no run observes,
so the unit tests are their only proof; a UAT case would need a rendered note, not a text match.

**RETRO-5-04 self-check (by hand, five classes).**

| Class | Check | Result |
| --- | --- | --- |
| Seeded id no schema accepts | each case's `factory-plan.yaml` through the real `YamlPlanRepository`, and each Plan through `factory-plan.schema.json` | 4/4 accepted; `6-3`, `6-2` and `7-1` resolve with `spec_file: None` |
| `grep` cannot match the writer's separator | 50 `grep -c` patterns replayed against synthetic fact files and runner-log lines built from the writer's format | 50/50 hit their stated count |
| Answer field read outside `data` | `celestia request`, `run set` failures answer `{status, code, message}`; the save answer is `{acknowledged}` inside `data` | `TC-6.4-01`/`-02`/`-04` read `status`; `TC-6.4-04` reads the claim's `code` and `message`; `TC-6.4-03` reads `["data"]["acknowledged"]` |
| Seed written after the runner loaded its journal | every seed precedes `start-harness.sh`; run states and the plan are read per call | OK |
| An agent call the runner cannot bind | every `celestia request`, `run set` and `final-save` runs inside the subshell whose pid `write-session.py` registered; a call from the case's shell would answer `CF207` (`agent_call.py:19`) | all four cases fixed this round; see V3-4 |

**Design check.**

| Line | State |
| --- | --- |
| `modules.md:81` `EpicRestartCommand` | Stale: says the handler runs `StopSessionCommand` then `LaunchSessionCommand`; the code writes one `restart` record and lets `AdvanceStopUseCase` and `RestartOnSignalUseCase` end and start both |
| `modules.md:79` `StopSessionCommand` sent by `EpicRestartHandler` | Stale: the handler sends no `StopSessionCommand` |
| `modules.md:150` merge row | Stale twice: it says the Epic restart belongs to Story 6.3 and that no other command leaves the merge path, while `:791` sends `EpicRestartCommand` from it |
| `modules.md` sessions use-case and timer tables (`:63`–`:68`) | Missing `EpicRestartUseCase`; no `loop` row for `sessions.epic-restart`; the `ConfirmFinalSaveUseCase` row omits the missed-handover log |
| `shared-domain.md` pure rules table (`:44`–`:63`) | Missing an `epic_restart` row (`EPIC_RESTART_ROLES`, `epic_restart_notice`, `handover_command`, `epic_restart_key`, `unit_last_story`, `unit_still_running`, `review_in_flight`, `epic_handover_written`, `epic_session_ended`); `can_claim`'s row (`:50`) omits the Epic restart snapshot and the Escalation log |
| `01-project-structure/README.md:124` | Stale: the `registry/` list omits `epic-restart.json` |
| `shared-domain.md` repository table (`:97`–`:116`) | Would need an `EpicRestartRepository` row; the table already omits `StopRepository`, so this is the same class |

AD-11 holds: `handover.written` keeps its owner-Agent writer (`README.md:99`), and the runner only reads it
(`confirm_final_save_usecase.py:57`). `registry/stop.json` and `registry/epic-restart.json` stay runner-owned.
No new record kind, `CF<NNN>` code or Agent action was added; the claim refusal reuses `CF413`, `epic-restart`
was already in `EndReason` (`shared-domain.md:158`), and `Relaunch.fresh` is a document key inside the
runner-owned stop snapshot.

## Review Triage Log

| Round | Finding id | Finding | Change | file:line |
| --- | --- | --- | --- | --- |
| 1 | F-1 | The restart notice tells the Agent to run `` `celestia handover write --scope epic` ``, which the command schema refuses with `CF101` because `scope: epic` also requires `work_unit`. Both `## Handover Note` sections repeat the same line, so the one instruction the Agent has is not runnable as written | Fixed: `epic_restart_notice(work_unit)` prints `--work-unit <unit>`; both skills print the same command; the use-case test parses the line and validates it against `agent.handover.write` | `runtime/celestia/shared/domain/rules/epic_restart.py:37`, `:46`; `skills/factory-delivery-manager/SKILL.md:40`; `skills/factory-review-lead/SKILL.md:40`; `runtime/celestia/modules/sessions/usecases/test_epic_restart_usecase.py:310` |
| 1 | F-2 | Mutation 7 survives: `test_should_keep_an_epic_restart_step_out_of_the_handover_check_when_the_reason_is_another` asserts a list the use case never writes, so a stop that is not an Epic restart could log a false missed-handover warning with no test to catch it | Fixed: the test asserts the ordinary stop logs no `Handover Note` warning, so the `end_reason` branch is now load-bearing | `runtime/celestia/modules/sessions/usecases/test_confirm_final_save_usecase.py:141`; `runtime/celestia/modules/sessions/usecases/confirm_final_save_usecase.py:53` |
| 1 | F-3 | Mutation 8 survives: the DM skill's order test compares only the two backticked commands, so the prose "Write the note before your save." can become "after" and stay green | Fixed: the order test asserts the prose sentence `Write the note before your save` and its place before `celestia final-save`; the Review Lead's copy is tightened the same way | `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_restart.py:47`; `runtime/celestia/shared/files/repositories/test_review_lead_skill_restart.py:46`; `skills/factory-delivery-manager/SKILL.md:49` |
| 1 | F-4 | `TC-6.4-01` expects `items delivery-manager 1` and `wakes delivery-manager 1`, but the merge request itself appends one `request-outcome` item and rings one wake for the DM (`execute()` → `_ring`), so a real run writes 2 of each and the case fails on a correct product | Reported; count only `fields["item"] == "notice"` | `tests/uat/testcases/TC-6.4-01-the-retro-merge-starts-one-restart-for-both-roles.md:129`, `:148`, `:151`; `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:296`, `:1916` |
| 1 | F-5 | `TC-6.4-04` expects `items delivery-manager 0` for the same reason: the merge rings the DM once, so the inbox holds 1 item and the case fails | Reported; the same filter fixes it | `tests/uat/testcases/TC-6.4-04-a-running-story-holds-the-restart-back.md:136`, `:142` |
| 1 | F-6 | Four design spots are stale against the code: the `EpicRestartCommand` handler pattern, its `StopSessionCommand` caller row, the merge row's "Story 6.3" and "no other command from this path", and the missing use-case and rule rows | Reported only; `designs/` stays unedited and needs a `bmad-correct-course` fix | `designs/01-project-structure/modules.md:79`, `:81`, `:150`, `:63`–`:68`; `designs/01-project-structure/shared-domain.md:44`–`:63` |
| 1 | F-7 | `TC-6.4-01` reads `summary.index("Handover Note")`, a phrase the notice no longer carries, and expects the old key `runner:notice:epic-restart:epic-6:<role>` and an old opening sentence | Reported; the case must read the command (`--request-id`), take the key `epic_restart_key` builds (its plan holds no Story, so the marker is the path digest) and drop the `why` line, because the fixed prose is gone to keep `SAVE` under 200 | `tests/uat/testcases/TC-6.4-01-the-retro-merge-starts-one-restart-for-both-roles.md:133`, `:134`, `:149` |
| 1 | B2 | A refusal loses the restart: an in-flight `session`/`stop` record, a non-IDLE Role, an unreadable plan or a vanished unit returns from `EpicRestartUseCase`, and the merge never asks again | Fixed: the ask is written to `registry/epic-restart.json` before any refusal, and the `loop` entry `sessions.epic-restart` retries each pending unit until the steps land or the keys are written | `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:83`, `:111`, `:257`; `runtime/celestia/modules/sessions/sessions_module.py:41`; `runtime/celestia/shared/domain/entities/epic_restart_ask.py:17` |
| 1 | B3 | `_due` skips a Role whose step already exists, so an in-flight `signal-restart` step is relaunched resumed after an Epic restart | Fixed: a step that is not `DONE` is replaced with `fresh=True` and `end_reason: epic-restart`; a `DONE` step waits for its record to clear | `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:223`, `:241` |
| 1 | B4 | The key `runner:notice:epic-restart:<unit>:<role>` is permanent per unit, so a re-planned unit never restarts twice | Fixed: the key carries the unit's last Story, and falls back to `unit_digest` when the plan names none | `runtime/celestia/shared/domain/rules/epic_restart.py:49`; `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:225` |
| 1 | B5 | The record was saved before the notices, so a crash left steps and no notices | Fixed: each notice is written first and the record after it; the ask is on disk before both | `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:102`, `:124` |
| 1 | B6 | `_due` never read `entry.status`, so a Role mid-work was killed | Fixed: a Role that is not `IDLE` holds both Roles and the ask is retried on the next `loop` tick | `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:208` |
| 1 | M1 | `unit_still_running` counted an absent run state as merged, so a unit whose state did not read restarted | Fixed: the rule holds unless every Story of the unit reads `merged` or `parked` | `runtime/celestia/shared/domain/rules/epic_restart.py:65` |
| 1 | M2 | The Review Lead was killed mid-review of another unit | Fixed: a `reviewing` or `validating` run of any unit holds the restart | `runtime/celestia/shared/domain/rules/epic_restart.py:76` |
| 1 | M3 | `notices.py` appended the summary raw, so a long notice was stored unshortened | Fixed: `send_notice` passes every summary through `inbox.summary()` | `runtime/celestia/modules/sessions/usecases/notices.py:20`, `:40` |
| 1 | M4 | A restart record with `DONE` steps and no deploy read kept `registry/stop.json`, and `CF410` refused every request | Fixed: `RestartOnSignalUseCase` opens the `restart` health problem and clears the record | `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:77`, `:95` |
| 1 | M5 | `_epic_restart`'s catch was too narrow, so a `KeyError` after a landed merge answered `CF999` and `request.done` never landed | Fixed: `except Exception` with `# noqa: BLE001 -- the merge is a fact` | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1195` |
| 2 | V2-1 | F-1, F-2 and F-3 verified fixed from the code side: the notice prints a command the handover schema accepts, an ordinary stop no longer logs a handover warning that nothing catches, and the DM skill's prose order is load-bearing | Mutations 1–3 of the verification table each fail their named test; before the fixes, mutations 2–3 failed nothing | `runtime/celestia/shared/domain/rules/epic_restart.py:44`; `runtime/celestia/modules/sessions/usecases/confirm_final_save_usecase.py:53`; `skills/factory-delivery-manager/SKILL.md:50` |
| 2 | V2-2 | F-4 fixed: `TC-6.4-01` now counts only notices keyed `runner:notice:epic-restart:` and asserts the merge's own `request-outcome` item beside them, so a correct product passes | The case filters on the prefix and prints `notices` and `outcomes` apart; its bell count names the notice and the outcome | `tests/uat/testcases/TC-6.4-01-the-retro-merge-starts-one-restart-for-both-roles.md:146`, `:170` |
| 2 | V2-3 | F-5 fixed: `TC-6.4-04` counts notices and outcomes apart, so the merge's own item no longer breaks the zero | The case prints `notices` and `outcomes` per Role and asserts `0` / `1` / `0` / `0` | `tests/uat/testcases/TC-6.4-04-a-running-story-holds-the-restart-back.md:146`, `:155` |
| 2 | V2-4 | F-7 fixed: `TC-6.4-01` reads `Handover first`, expects `The Epic is done.` and the key `epic_restart_key` builds. The plan gained Story `6-3` with a `merged` run state, so the key's marker is a Story id and not a path digest | The case's plan carries one merged Story; its key assertions name `epic-6:6-3` | `tests/uat/testcases/TC-6.4-01-the-retro-merge-starts-one-restart-for-both-roles.md:56`, `:168` |
| 2 | V2-5 | Three more case drifts found after the fix round: `TC-6.4-04` expected the retired wait line, `TC-6.4-03` read `acknowledged` outside `data`, and no case proved the pending ask | `TC-6.4-04` expects `epic-6: Story 6-2 has not ended; the Epic restart waits`, `TC-6.4-03` reads `["data"]["acknowledged"]`, and `TC-6.4-04` gained a second leg: the ask survives the refusal, then the `loop` entry lands the restart and drops it | `tests/uat/testcases/TC-6.4-04-a-running-story-holds-the-restart-back.md:155`, `:190`; `tests/uat/testcases/TC-6.4-03-both-sessions-come-back-fresh.md:147` |
| 2 | V2-6 | The design list grows to six stale spots: `registry/epic-restart.json` is missing from the `registry/` layout, and the sessions timer table has no `loop` row for `sessions.epic-restart` | Reported only; `designs/` stays unedited and needs a `bmad-correct-course` fix | `designs/01-project-structure/README.md:124`; `designs/01-project-structure/modules.md:63`–`:68` |
| 2 | V2-7 | No unit test lands a restart through `retry()` after a running Story ends: `:312` retries after a stop record clears and `:329` lands after the Story ends but calls `execute` | Reported; the composition is proven only by `TC-6.4-04`'s second leg, which is NOT RUN | `runtime/celestia/modules/sessions/usecases/test_epic_restart_usecase.py:312`, `:329` |
| 1 | N1 | A notice is not a landed restart: the key skipped the step, so a crash between the notices and `_stop.save` lost the restart, and one between the two notices restarted only one Role | Fixed: the key suppresses a second notice only; every Role always gets its step; a Role counts as landed only with an Epic step in the record or a `session.ended` after its notice | `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:172`, `:181`, `:246`; `runtime/celestia/shared/domain/rules/epic_restart.py:97` |
| 1 | N2 | The upgrade skipped the handover notice, so a Role whose signal restart was in flight restarted with no Epic note | Fixed: an upgraded `NOTICE` step gets the notice unless keyed, a reset `noticed_at`, `fresh` and `epic-restart`; a `TERM` or `DONE` step is left to its record | `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:264`, `:293` |
| 1 | N3 | The notice cut `SAVE` for a long quick-unit slug and printed no `request_id`, which the schema requires | Fixed: the command prints `--request-id <id>` and the fixed prose is gone, so the line ends with `SAVE` at 200 for `spec-` plus twenty characters; the printed command validates with only its two placeholder values filled | `runtime/celestia/shared/domain/rules/epic_restart.py:37`, `:46`; `runtime/celestia/shared/domain/rules/test_epic_restart.py:93`; `runtime/celestia/modules/sessions/usecases/test_epic_restart_usecase.py:310` |
| 1 | N4 | `attempts` was written and never read, so a vanished unit or a Role that never goes idle retried for ever with only a log | Fixed: the twentieth try opens `epic-restart:<unit>` naming the blocker and drops the ask | `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:48`, `:340`, `:345` |
| 1 | N5 | A snapshot that did not parse answered "no ask", and the next hold overwrote whatever it held | Fixed: the repository raises, the use case opens `epic-restart:registry` and writes nothing, and a claim refuses `CF413` naming the restart | `runtime/celestia/shared/files/repositories/json_epic_restart_repository.py:20`; `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:316`; `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:343` |
| 1 | N6 | The deploy-read clear fired on the first miss, so one failed read could drop a restart a later tick could have launched | Fixed: the record is kept for `RELAUNCH_ATTEMPTS` reads, then the problem is opened and the record cleared | `runtime/celestia/modules/sessions/usecases/restart_on_signal_usecase.py:96` |
| 1 | N7 | AC 4's "before the DM claims the first Story of the next Epic" had no gate; it was the deferred entry | Fixed: `can_claim` refuses `CF413` with the reason `epic-restart` for another unit's Story while an ask holds the DM, fed from the snapshot in `SetRunStateUseCase`; the deferred entry is removed | `runtime/celestia/shared/domain/rules/can_claim.py:143`; `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:343`; `.ai-aftifacts/implementation-artifacts/deferred-work.md` |
| 1 | N8 | A Retro merge with no `work_unit` restarted nothing, and the merge had already landed | Fixed: the unit comes from the request, the branch or the Retro document, and a PR that names none is refused `CF101` before the merge | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:767`, `:801`; `runtime/celestia/shared/domain/rules/retro_pr_only.py:51` |
| 3 | V3-1 | N1, N2 and N4–N8 verified from the code side: a notice alone no longer counts as a landed restart, an upgraded step gets its notice and keeps its clock, the attempt cap opens a health problem, a corrupt snapshot raises, the deploy miss is counted, the claim waits for the ask, and the unit is derived from the branch | Mutations 1, 2 and 4–8 each fail their named tests; mutation 3 (N3) fails nothing, see V3-2 | `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py:181`, `:293`, `:345`; `runtime/celestia/shared/domain/rules/can_claim.py:143`; `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:801` |
| 3 | V3-2 | N3's request-id half was unproven: `test_should_print_a_command_the_handover_schema_accepts…` fills `request_id` and `text` itself after parsing the flags, so a command that prints no `--request-id` still validated and dropping the flag left 58 tests green | Fixed test-only: `test_should_print_the_request_id_flag_in_the_handover_command` asserts the flag is printed, and `test_should_end_with_the_save_sentence_when_the_restart_notice_is_written` asserts the save sentence ends the notice for `epic-7` and the 25-character quick id. Mutation 3 now fails the first | `runtime/celestia/shared/domain/rules/test_epic_restart.py:104`, `:116` |
| 3 | V3-3 | Case drift on the new notice and command: `TC-6.4-01` read `Handover first` and the retired opening sentence, and expected a command without `--request-id`; the key is unchanged and already matched | The case reads `celestia handover write --scope epic` before `celestia final-save`, asserts `--work-unit epic-6` and `--request-id <id>`, and the `why` line is gone; the counts keep the notice/outcome split | `tests/uat/testcases/TC-6.4-01-the-retro-merge-starts-one-restart-for-both-roles.md:163`, `:182` |
| 3 | V3-4 | All four cases made every agent call from the case's own shell while `write-session.py` registered a separate stand-in pid, so the runner would bind no session and answer `CF207` before the merge. No case had run, so it was latent | Fixed: each `celestia request`, `run set` and `final-save` runs inside the subshell whose pid is registered, and that subshell waits on a go file so the Given/When order holds. This is the pattern `env.sh` documents and `TC-6.3-02` uses | `tests/uat/testcases/TC-6.4-01-the-retro-merge-starts-one-restart-for-both-roles.md:112`; `TC-6.4-02…:93`; `TC-6.4-03…:95`; `TC-6.4-04…:132`; `runtime/celestia/modules/github_writes/models/requests/agent_call.py:19` |
| 3 | V3-5 | `TC-6.4-04` proved the ask survived but not what it refuses. AC 4 names the claim of the next unit's first Story as the edge the restart must precede | The plan gained unit `epic-7` with Story `7-1`, and the case claims it while the ask holds: `CF413` with reason `epic-restart`, naming `epic-6` | `tests/uat/testcases/TC-6.4-04-a-running-story-holds-the-restart-back.md:75`, `:189` |
| 3 | V3-6 | The design list is now seven stale spots: `can_claim`'s row omits the Epic restart snapshot and the Escalation log, and the repository table would owe an `EpicRestartRepository` row | Reported only; `designs/` stays unedited and needs a `bmad-correct-course` fix | `designs/01-project-structure/shared-domain.md:50`, `:97`–`:116`; `designs/01-project-structure/modules.md:79`, `:81`, `:150`, `:63`–`:68`; `designs/01-project-structure/README.md:124` |
| 4 | V4-1 | `TC-6.4-03:165` reads `data.acknowledged` from `celestia final-save`, but that command is one of the two the CLI keeps out of the response-object path (`cli_app.py:280`, `:298`): it printed `Done`, so `json.load` raised | Fixed case-only: both saves call `celestia final-save --json`, whose answer carries `{"data": {"acknowledged": true}}` | `tests/uat/testcases/TC-6.4-03-both-sessions-come-back-fresh.md:100`, `:106`, `:165` |
| 4 | V4-2 | `TC-6.4-03:167` expected the Review Lead's relaunched name `Ashblade`, the name the case registered. A relaunch takes the fixed Role's Term Set name (`launch_session_handler.py:109`), and `term-sets/teyvat.toml:13` is `review-lead = "Neuvillette"` | Fixed case-only: the expectation is `Neuvillette`, and the case says the name comes from the Term Set | `tests/uat/testcases/TC-6.4-03-both-sessions-come-back-fresh.md:167`; `runtime/config/term-sets/teyvat.toml:13` |
| 4 | V4-3 | `TC-6.4-03:168` ran `grep -c -- '--resume'` for a zero match, which exits `1`; the block's exit status then failed a passing check | Fixed case-only: the command ends `|| true`, so it prints `0` and the case's exit reflects the assertion | `tests/uat/testcases/TC-6.4-03-both-sessions-come-back-fresh.md:168` |
| 4 | V4-4 | `TC-6.4-04`'s second leg appended `runs/6-2/state.jsonl` by hand. The runner owns that file and its journal discards a change it did not write, so the guard kept blocking and the restart never landed. `celestia run set merged` would not work either: `(building, merged)` is not in the canon table | Fixed case-only: the Delivery Manager parks the Story with `celestia run set parked` from its own process, the canon's `building → parked` move (AD-11), which still ends the unit. The leg also asserts the park answered `ok` and the Story reads `parked` | `tests/uat/testcases/TC-6.4-04-a-running-story-holds-the-restart-back.md:130`, `:197`; `runtime/celestia/shared/domain/entities/run.py:26` |
| 4 | V4-5 | AC 2 and AC 3 have no case and none can be written that a run observes: the Handover Note content is skill text | Reported; they stay BLOCKED on the unit tests | `skills/factory-delivery-manager/SKILL.md:33`; `skills/factory-review-lead/SKILL.md:33` |
| 5 | V5-1 | `TC-6.4-04:231` grepped `"to": "parked"` against `runs/6-2/state.jsonl`, but the runner writes every record with `separators=(",", ":")`, so the line reads `"to":"parked"` and the check printed `0`. The same defect sat in `:156`, whose pattern only matched because that line was the case's own spaced seed | Fixed case-only: the state log is seeded compact and both assertions use `"to":"building"` and `"to":"parked"`. Audited every other 6.4 pattern: they read a fact file the case's Python prints, a harness line or the runner's text log, and 50 of 50 replay against the writer's output | `tests/uat/testcases/TC-6.4-04-a-running-story-holds-the-restart-back.md:88`, `:156`, `:231`; `runtime/celestia/shared/files/repositories/jsonl_record_repository.py:182` |
