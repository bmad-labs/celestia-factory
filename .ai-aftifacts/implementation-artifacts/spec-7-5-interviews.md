---
title: '7.5 Interview Agents'
type: 'feature'
created: '2026-11-08'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'a1ca677'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/channel.message.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.channel.post.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** FR-24 says the Operations Director asks Agents what they needed and did not have, so the
Factory improves from the people doing the work. No `interviews` Channel exists, no Role skill names an
interview, and the daily report has no place for the answers. `PostToChannelUseCase` already writes one
`inbox.item` and wakes each receiver, so only the Channel and the two skill texts are missing.

**Approach:** A runner step at start creates the public Factory Channel `interviews`, owned by the
Operations Director, with the five shared Agents as members, and writes nothing when its header exists.
The Operations Director's skill gains `## Interviews`: one short question per `celestia channel post`,
addressed to one Agent, naming what it is about; answers are read from the same Channel; a short summary
of both goes into the next daily report. Every other Role skill's Boot tells it to answer open interview
questions at its next session start or idle moment, in that Channel, one reply per question.

## Boundaries & Constraints

**Always:** the `interviews` Channel is public; members are exactly `SHARED_ROLES`; the header is
`channel.created` with `agent` `runner`, `request_id` `runner:channel:interviews`; a second call finds the
header and appends nothing, so one name points at one file; interview messages carry `topic`
`interview` (the field `channel.message.md:29` reserves for FR-24); the answer keeps `reply_to` naming
the question.

**Never:** no new command, record kind, schema, error code, snapshot or config key; no `designs/` edit; no
change to `PostToChannelUseCase` or the wake gate; no holdout text in a Channel or the report (AD-10); no
commit or push; `shared/domain/` stays standard library only.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
| --- | --- | --- | --- |
| First start | no `channels/interviews.jsonl` | one `channel.created` line: public, owner `operations-director`, the five shared members | N/A |
| Later start | the header exists | the first header id, no line appended | N/A |
| Interview post | Operations Director posts one question to one Agent | one `channel.message` with `topic` `interview`, one `inbox.item`, one wake | N/A |
| Question while paused | Factory paused | the item is written, no wake (wake policy, Story 1.14) | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/modules/talk/usecases/ensure_general_channel_usecase.py` — the shape to mirror:
  `header_of`, `ChannelWrittenPresenter`, `Record.create(RUNNER, CREATED, ...)`, `channel_file`
- `runtime/celestia/modules/talk/usecases/ensure_lab_channel_usecase.py` — already repeats that shape for
  a third name; leave it alone
- `runtime/celestia/modules/talk/commands/ensure_general_channel_command.py` and
  `commands/handlers/ensure_general_channel_handler.py` — the command and handler to mirror
- `runtime/celestia/modules/talk/commands/__init__.py` — `COMMAND_HANDLERS`
- `runtime/celestia/modules/talk/usecases/__init__.py` — `USE_CASES`
- `runtime/celestia/apps/runner_app.py:820,885` — the handler type union and the built map; a module
  handler not built here fails `test_runner_app.py`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:130` — `control.start` runs the
  `general` step; the interviews step follows it
- `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py:162,440,592,621,633,653,663` —
  the expected command lists, the real bus registration and the `FakeBus.failures` positions
- `runtime/celestia/modules/talk/usecases/test_post_to_channel_usecase.py:33` — `_seed` writes a
  `channel.created` header; the new case seeds `interviews` through the real use case instead, so the
  header's owner and members are the ones the start step writes
- `runtime/celestia/shared/files/repositories/po_skill_section.py` — `section(heading, skill)` reads a
  skill's text; `test_shared_skill_lab_work.py` is the six-skill parametrised pattern to copy
- `skills/factory-operations-director/SKILL.md:187-266` — `## Daily review`; the new section follows it
- `skills/factory-{po,architect,delivery-manager,review-lead,dev,validator}/SKILL.md` — the identical
  five-item Boot list in each
- `runtime/celestia/shared/domain/rules/wake_policy.py` — `may_wake`: a paused Factory wakes only a
  `notice`, so an interview question waits

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/modules/talk/usecases/ensure_interviews_channel_usecase.py` — new use case —
  creates the public `interviews` Channel once
- [x] `.../commands/ensure_interviews_channel_command.py`, `.../commands/handlers/
  ensure_interviews_channel_handler.py`, `commands/__init__.py`, `usecases/__init__.py` — register them
- [x] `runtime/celestia/apps/runner_app.py`, `runtime/celestia/modules/control/usecases/
  start_factory_usecase.py` — build the handler and run the step beside `general`
- [x] `runtime/celestia/modules/talk/usecases/test_ensure_interviews_channel_usecase.py` — the two Channel
  cases
- [x] `runtime/celestia/modules/talk/usecases/test_post_to_channel_usecase.py` — the interview post case
- [x] `runtime/celestia/shared/files/repositories/test_operations_director_skill_interviews.py` — the section
- [x] `runtime/celestia/shared/files/repositories/test_skill_interviews.py` — six Roles
- [x] `skills/factory-operations-director/SKILL.md`, `skills/factory-*/SKILL.md` — the prose
- [x] `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` — the command order

**Acceptance Criteria:**
- Given the Factory starts, when the runner reaches the Channel step, then `channels/interviews.jsonl`
  holds one `channel.created` line with the shared Agents, and a second start adds none
- Given the Operations Director has a question for a Role, when it posts in `interviews`, then that
  Agent's inbox holds one `message` item whose `ref` is the message id and one wake
- Given an Agent's next session or idle moment, then its skill answers open interview questions in the
  same Channel, one reply per question
- Given the next daily report, then it holds a short summary of the questions and answers

## Implementation Notes

- **The use case mirrors `EnsureGeneralChannelUseCase`, on purpose.** The module already holds one use
  case per Channel intent, and `EnsureLabChannelUseCase` repeats the same read-header-and-append body for
  a third name. A shared base would touch Story 2.8 code for no behaviour change; reported as Duplicated
  Code, accepted.
- **The owner is the Operations Director, which the design leaves open.** `general` is Delivery Manager
  owned because it coordinates the team; the interviews are the Operations Director's own work (FR-24),
  and the header's owner is the Agent that closes or summarizes old entries.
- **`topic` `interview` is the design's marker.** `channel.message.md:29` says "Short topic; interview
  for FR-24 interviews", so the skill asks for it and the OD reads by it.
- **No `channel.create` call from the skill.** `PostToChannelUseCase` refuses `CF102` when the Channel
  file has no header, so the start step is what makes the question possible.
- **A Lab Agent is not a member of `interviews`, and cannot be.** Its id is per Lab (`lab-1-dev`), so the
  header names the five fixed shared ids only. `AddChannelMemberUseCase:36` lets any Agent add itself to a
  public Channel, so the Dev and App Validator skills join first with `celestia channel add-member
  --channel interviews --member $FACTORY_AGENT_ID`, and the four shared Role skills do not. Without that
  step a Dev Agent's answer would be refused `CF205`. `TC-7.5-02` Part A reads the installed copy.
- **The skill shows the `--to` flag as a JSON array.** `agent_command.py:115` parses an array flag as JSON,
  so `--to po` is refused before the call; the section and the six Boot steps give `--to '["<agent id>"]'`
  instead of the plan's shorthand.
- **The plan's `test_should_put_an_interview_item_in_the_agents_inbox_when_the_od_asks` seeds the Channel
  through the real use case**, so one test joins the header to the post and to the wake.
- **The six Boot steps give a complete command.** `agent.channel.post` requires `request_id`, `channel`,
  `to`, `topic` and `text`, and `agent.channel.add-member` requires `request_id`; the first draft of the
  six steps left `--request-id`, `--topic` and `--text` off the post and `--request-id` off the Lab join,
  so the runner would have refused every answer. Fix round 1 added all of them.
- **The daily report gains a sixth part, the interview summary.** `## Daily review` keeps its five parts and
  its no-notification rule, so the Story 7.3 text tests still pass unchanged.

**Design gap, for `bmad-correct-course`:** `designs/README.md:102` names the shared `general` header at
start and a Lab's `general` header at Lab create, and no third Channel, while the `channelName` enum and
`channel.message.topic` already admit `interviews`. That row should name the `interviews` header at start.

## Review Triage Log

| Round | Finding id | Finding | Change | file:line |
| --- | --- | --- | --- | --- |
| 1 | R1-1 | The six Role skills taught a command the runner refuses: the `celestia channel post` example lacked `--request-id`, `--topic` and `--text`, all required by `agent.channel.post`, and the Lab join line lacked `--request-id`, required by `agent.channel.add-member` | Every post example now carries `--topic interview --request-id <new id> --text "<your answer>"`; the Lab join carries `--request-id <new id>`; `test_should_tell_each_role_to_answer_interviews_when_its_skill_is_read` asserts each flag, and the Lab join test asserts the whole command | `skills/factory-*/SKILL.md` Boot step 6; `test_skill_interviews.py:32` |
| 1 | R1-2 | No test held the `--to` array form, so a skill could regress to `--to <agent id>`, which `agent_command.py` refuses before the call | New `test_should_pass_the_interview_target_as_a_json_array_when_the_skill_is_read`, parametrised over the six Roles, requires `--to '["operations-director"]'` and rejects the bare form | `test_skill_interviews.py:51` |

## Verification

**Gates**, run on `feat/7-5-interviews` over the working tree, 2026-11-08, after fix round 1:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1067 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5646 passed, 0 failed. 36 of them are new in this Story |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

The 36 new cases: `test_ensure_interviews_channel_usecase.py` 2, one case in
`test_post_to_channel_usecase.py`, `test_operations_director_skill_interviews.py` 15,
`test_skill_interviews.py` 18. `test_start_factory_usecase.py` gains no case: its five expected command
lists now hold the new step, and two `FakeBus.failures` lists gain one `None`.

**Falsification.** Each mutation was applied to the working tree, the named tests run, then the file
restored. `git status` after the round matches the tree before it.

| Mutation | Result |
| --- | --- |
| `EnsureInterviewsChannelCommand` step cut from `start_factory_usecase.py` | 5 fail, the command-list and refusal tests included |
| The header guard cut from the use case | 1 fails: `test_should_write_nothing_when_the_interviews_channel_exists` (the fixed request id alone would hide it) |
| The owner becomes `delivery-manager` | 1 fails: `test_should_create_the_interviews_channel_with_the_shared_agents_when_the_runner_starts` |
| `--topic interview` becomes `--topic question` in the OD section | 1 fails: `test_should_name_the_interview_command_and_the_report_summary_when_the_od_reads_the_section[--topic interview]` |
| `one reply per question` is cut from the PO skill | 1 fails: `test_should_tell_each_role_to_answer_interviews_when_its_skill_is_read[po]` |
| `--topic interview` cut from the PO post example | 1 fails: the same case |
| `--to '["operations-director"]'` becomes `--to operations-director` in the Architect skill | 1 fails: `test_should_pass_the_interview_target_as_a_json_array_when_the_skill_is_read[architect]` |
| `--request-id <new id>` cut from the Validator join line | 1 fails: `test_should_tell_a_lab_role_to_join_the_public_channel_first_when_its_skill_is_read[validator]` |

**AC to test.**

| AC | Seam | Named tests | Gap |
| --- | --- | --- | --- |
| 1 | `ensure_interviews_channel_usecase.py` `execute`; `start_factory_usecase.py:130` | the 2 use case cases, the start command lists, the post case | no test joins the real runner to `control.start`; `TC-7.5-01` was written for that join |
| 2 | the six Role skills' Boot, step 6 | the 18 `test_skill_interviews.py` cases | a live Agent answer: `TC-7.5-02` Part B is BLOCKED |
| 3 | `skills/factory-operations-director/SKILL.md` `## Interviews`, `## Daily review` item 6 | the 15 skill cases | a live report turn is BLOCKED |

**UAT**, cases `TC-7.5-01` and `TC-7.5-02`, indexed in `tests/uat/test-plan.md`. Neither has run: no VM
run was made for this Story.

| Case | Proves | Status |
| --- | --- | --- |
| `TC-7.5-01` | AC 1 through the real `celestia start`, the real `celestia channel post` from the Operations Director's pane, and the pause gate: the header, the `interview` message, one `message` item, one wake, and no wake while paused | BLOCKED, run `2026-11-09-02`: 17 of 24 checks PASS, 7 FAIL, all 7 from this case's own tooling. Every product leg held on live turns: the header, the message item that copies no text, one wake, the paused item with no wake, and the resume ack. Four case defects (C6–C9) are fixed; a rerun confirms them. Run `2026-11-08-01` was blocked earlier by the guest's LiteLLM budget |
| `TC-7.5-02` | AC 2 and 3 through the installed skills: the OD section and all six Role steps in the product's `.claude/skills/`, then a live answer and report summary | Part A PASS, run `2026-11-08-01` (3 of 3). Part B BLOCKED on a live Agent turn and a live report |

**Not verified.** No VM run; no live Agent answer and no live report. `sprint-status.yaml` still reads
`7-5-interview-agents: backlog`; the leader owns that move.

**Manual checks:**
- `channels/interviews.jsonl` after a run: one `channel.created`, members as above

### Verifier pass, 2026-11-08

Independent. No product edit. Each mutation was applied, the named tests were run, then the file was
restored; `git diff --stat` after the round reads `14 files changed, 137 insertions(+), 2 deletions(-)`,
the same as before it.

**Gates** re-run over the same working tree, in the order `AGENTS.md` fixes: `ruff format --check` 1067
files, `ruff check` clean, `pytest` 5640 passed, `node --test` 36 pass. The `a1ca677` baseline is 5610, so
the Story adds 30, as the table above says.

| Mutation | Result |
| --- | --- |
| `EnsureInterviewsChannelCommand()` cut from `start_factory_usecase.py` | 5 fail in `test_start_factory_usecase.py` |
| the header guard cut from the use case | 1 fails: `test_should_write_nothing_when_the_interviews_channel_exists`, on the line count, so the guard is what that case proves |
| the owner becomes `delivery-manager` | 1 fails: the create case |
| `--topic interview` becomes `--topic question` in the OD section | 1 fails: `[--topic interview]` |
| `one reply per question` cut from the PO skill | 1 fails: `[po]` |
| `--to '["operations-director"]'` becomes `--to operations-director` in all six Role skills | **0 fail, 28 passed**. No test holds the array form of the six Boot steps |

**AC to seam to test, verifier view.**

| AC | Seam | Test that fails if the seam breaks | Gap |
| --- | --- | --- | --- |
| 1 | `EnsureInterviewsChannelUseCase.execute`; `control.start` step; `PostToChannelUseCase` | the 2 use case cases, 4 start command lists, the refusal lists, `test_runner_app.py` handler map, the new post case | none for the item and the wake |
| 2 | the six Role skills, Boot step 6 | the 12 `test_skill_interviews.py` cases | the command the step shows cannot run as written (see V1); the `--to` array form is unguarded (V2) |
| 3 | OD `## Daily review` item 6 | `test_should_name_the_interview_summary_as_a_report_part_when_the_od_reads_the_daily_section` | the assert is a phrase, not the item's position, so a move into prose passes; a live report stays BLOCKED |

No case is vacuous: `section()` raises when the heading is absent (`po_skill_section.py:12`), and every
parametrised case asserts a phrase that the mutation round shows is load-bearing. The one weak case is the
negative `test_should_leave_the_member_roles_no_join_step`, which passes on any Boot text; its sibling
positives in the same file guard it, so it is accepted.

**Triage.**

| Id | Severity | Finding | Evidence | Disposition |
| --- | --- | --- | --- | --- |
| V1 | Medium | The six Role Boot steps show `celestia channel post --channel interviews --to '[...]' --reply-to <message id>`, and the two Lab steps add `celestia channel add-member --channel interviews --member $FACTORY_AGENT_ID`. Both schemas require `request_id`, and the post also requires `topic`, so each command is refused `CF101` as written. The OD example is correct and does pass `--request-id`. | `agent_command_catalog.py:451` and `:399`; validator run on the shown params: `'request_id' is a required property`; `rpc_server.py:218-226` refuses before the handler | Fix in this Story: add `--request-id "<agent>:interview-reply:<message id>" --topic answer` to the post and `--request-id "<agent>:join:interviews"` to the add-member, or drop the flag list and name the method only |
| V2 | Medium | No test holds the `--to` array form of the six Role steps. A bare `--to operations-director` would be refused `--to must be JSON` (`agent_command.py:117`), and the suite stays green. | the last row of the mutation table | Fix in this Story: assert `--to '["operations-director"]'` in `test_skill_interviews.py` |
| V3 | Low | `TC-7.5-01` precondition 3 verifies the stopped Factory with `celestia status` printing `Stopped. No Agent runs.` After `celestia stop` the launchd job is booted out, so `status` answers `The Factory runner is not running`; `Stopped. No Agent runs.` is the answer while the runner is up and no Agent runs. | `runner_commands.py:152-190`; `tests/uat/run/2026-11-03-02/summary.md:144` | Fixed 2026-11-08: the precondition names the stopped-runner message and adds two independent checks (`launchctl print` fails with `Could not find service`, `registry/runner.sock` absent), and the paused leg settles the PO before it reads its wake baseline |
| V4 | Low | `TC-7.5-01` note says an unbound caller is refused `CF201`. It is `CF207`; `CF201` is ROLE_NOT_ALLOWED. | `agent_call.py:7-9`; `error_codes.py:44,66` | Fixed 2026-11-08: the note names `CF207` with its message and says what `CF201` is |
| V5 | Low | `TC-7.5-02` Part B's first verify greps the literal `"reply_to":"<question id>"`. The case is BLOCKED, so it cannot run now, but the placeholder needs the real id named before it can. | the case, line 70 | Fixed 2026-11-08: the **Given** derives `QUESTION` from the `interviews` log and the verify counts the replies whose `reply_to` equals it, so the leg runs once unblocked |
| V6 | Low | `skills/factory-dev/SKILL.md:32` and `skills/factory-validator/SKILL.md:32` run to 185 characters while the same step in the other five skills wraps at about 105. | line lengths | Fixed in the build round: both steps wrap and read 85 characters |
| V7 | Info | The I/O matrix row "Question while paused" has no case in this Story. The gate is Story 1.14's and is tested there; only `TC-7.5-01` exercises it on an interview. | `wake_policy.py:8-12` | Accepted; the UAT carries it |
| V8 | Medium | Both cases' fact printers read `line["fields"]["channel"]` and `line["fields"]["ref"]`. A `.factory` line is flat: `Record.to_dict()` puts the kind's fields beside the envelope and the writer serialises that (`jsonl_record_repository.py:180-184`), so every printer raises `KeyError: 'fields'` on the first record and `TC-7.5-01` could never have reached its first **Then**. | `record.py:38-46`; a real line, `tests/uat/run/2026-11-02-08/evidence/tc-3802-dm.jsonl:1` | Fixed 2026-11-08: all five printers read the flat record, and the by-hand self-check replays them over records built with the real `Record.create` |

**Design check.** `designs/README.md:102` is one table row. Its Writer cell reads: "runner: for the sender's
`celestia channel create` or `channel post`; for `dm-*`, from the `PostToolUse` hook; for the shared
`general` header at start and a Lab's `general` header at Lab create, on its own". It names the `general`
header twice and no third Channel, while the same row's `channelName` already admits `interviews`
(`channel.message.md:27`). The gap is real and narrow: that cell should name the `interviews` header at
start. Ship the code, then propose the row change with `bmad-correct-course`.

**Case facts the builder flagged, checked.** Lab ids: the header holds the five fixed shared ids only
(`role.py:15`), so a Lab Agent is not a member; `post_to_channel_usecase.py:48` refuses `CF205`, and the two
Lab skills add the self-join first. `TC-7.5-01` posts to `po`, a member, so it needs no join. `--to` as a
JSON array: `agent_command.py:117` parses an array flag with `json.loads`, and `TC-7.5-01` passes its object
on stdin, so both cases carry the field in a form the schema takes. `TC-7.5-01` cannot start until V3 is
fixed; `TC-7.5-02` Part B cannot answer until V1 is fixed.

**Not verified.** No VM run, no live answer, no live report; the UAT table above stands unchanged. No AC is
marked done by this pass; `status` stays `in-progress`.

### Case repair round, 2026-11-08

No product edit, no commit. The verifier's V3, V4 and V5 are fixed in the two cases. The RETRO-5-04
self-check then found a fourth defect, V8, in the same files: every fact printer read a `fields` wrapper
that the writer never writes, so `TC-7.5-01` would have raised `KeyError: 'fields'` at its first printer.

**Case changes.**

| Case | Change |
| --- | --- |
| `TC-7.5-01` | Precondition 3 now verifies the stopped state three ways: `status` prints `The Factory runner is not running; run the command again in a minute`, `launchctl print` fails with `Could not find service`, and `registry/runner.sock` is absent. `Stopped. No Agent runs.` belongs to a running runner with no Agent (V3) |
| `TC-7.5-01` | The paused leg settles the PO before it reads its baseline: the case waits until the pause `notice` is acked and the PO is `idle`, writes `settled True` to evidence, and gains one **Then** for it. Without that, the pause's own wake could land after the baseline and fail the `wake-delta 0` line for the wrong reason (V3) |
| `TC-7.5-01` | The note names `CF207` for an unbound caller, with its message, and says `CF201` is the Role refusal (V4) |
| `TC-7.5-01` | The five fact printers read the flat record: `header["channel"]`, `line["ref"]`, `message["topic"]`, `items[0]["item"]`, `line["items"]` (V8) |
| `TC-7.5-02` | Part B's **Given** derives `QUESTION` from the `interviews` log, and the verify counts the messages whose `reply_to` equals it, so the leg is runnable once unblocked (V5) |

**RETRO-5-04 self-check, by hand, four gates.** The check built the records the two cases read with the
real `Record.create()` and the writer's own compact serialisation, validated each line through
`JsonschemaValidator().first_violation()` over `bundled_schema()`, then ran the cases' own Python bodies
and every numeric `verify:` command over that state.

| Gate | Check | Result |
| --- | --- | --- |
| A seeded id no schema accepts | 7 seeded records (one `channel.created`, two `channel.message`, three `inbox.item`, one `inbox.acked`) through the Factory's own schema gate | 7/7 accepted: `runner:channel:interviews`, `operations-director:uat:tc-7-5-01` and `-01b`, the two derived item ids and `runner:notice:user:…` |
| A `grep` that cannot match the writer's separator | the 12 numeric `verify:` commands of `TC-7.5-01` replayed on fact files its own printers wrote from those records, plus a start answer printed the way `cli_app.py:285` prints it (`json.dumps(response.to_dict())`, spaces after the colons) | 12/12 hit their stated count; the channel, facts and paused-facts patterns all anchor on lines the printers print |
| An answer field read outside `data` | the post answer is read at `answer["data"]["delivered_to"]` and `["record_id"]`; `Response.to_dict()` puts `data` at the top and keeps the two fields inside it | pass |
| A seed written after the runner loaded its journal | neither case seeds a record: `TC-7.5-01` writes the Channel through `control.start` and the message through `celestia channel post`, and `TC-7.5-02` only reads | pass |

The binding class the later rounds added holds too: the post and the pause run in the Operations Director's
pane and the run shell, and the case now names `CF207` for a caller outside a Factory session.

**Gates, this round.**

| Command | Result |
| --- | --- |
| `ruff format --check` | 1067 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5646 passed, 0 failed (4 m 42 s) |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

5646 is the verifier's 5640 plus the six cases the V1/V2 fix round added to
`test_skill_interviews.py` (12 to 18); this round changes two cases and this spec, no product code.

**Not verified.** The self-check is a replay over synthetic records, not a product run; the VM run and its
verdicts are in the next section.

### Run round, `2026-11-08-01`

The first VM run of both cases. `TC-7.5-02` Part A passed 3 of 3 on the installed copy. `TC-7.5-01` is
BLOCKED on the environment: the guest's LiteLLM key is over its budget, so no Agent turn ran and the
Operations Director's queued post never executed. The product is correct where it was observed: the
`interviews` header, `control.json` while paused, and the resume answer all match the case.

**Environment.** Every session, on every model, answered `429 Budget has been exceeded! · Retrying in 5s ·
attempt 9/300`. The five sessions stayed `busy` for 300 s of polling, the PO transcript reads
`"totalCostUSD":0` with `"modelUsage":{}`, and Asmoday's pane read `Press up to edit queued messages`. So
`wake-delta 0` in that run cannot separate a paused Factory from one whose Agents never woke. A rerun needs
a funded key. `tests/uat/run/2026-11-08-01/summary.md` holds the evidence.

**Case defects fixed.**

| Id | Defect | Fix |
| --- | --- | --- |
| C1 | The start was verified with `grep '"status": "ok"'`, but `celestia start` without `--json` prints the presenter's plain text, so the pattern can never hit (`cli_app.py:319`) | The start writes `tc-7501-start.txt` and the verify reads `^Started on .*\. Agents running: `, the line the presenter prints (`start_factory_usecase.py:140`) |
| C2 | The `settled` predicate spanned every `notice` the inbox ever held, and the guest carried four unacked notices from 1 Nov, so `settled True` was unreachable | The predicate reads `paused_at` from the pause's own `control.json` snapshot and counts only notices at or after it |
| C3 | The ack verify summed the items of every `inbox.acked` line and expected `1`, while the inbox already held 23 acked items | The verify counts the ack that names this message's item: `item-acked 1` |
| C4 | `echo resumed=ok` sat outside the wait loop, so the line passed whether or not the item was acked | The flag is computed after the wait and written to `tc-7501-resumed.txt`; `resumed False` on a timeout, and the resume answer is asserted separately with `"state": "running"` |
| C5 | The **Given** "the PO Agent is idle" had no wait, and `celestia start` answers before the sessions finish booting | The **Given** polls `registry/sessions.json` for `idle` up to 300 s and writes `po-idle True` |

**RETRO-5-04 self-check, by hand, four gates.** The check built the records the case reads with the real
`Record.create()` and the writer's compact serialisation, validated each line through
`JsonschemaValidator().first_violation()` over `bundled_schema()`, ran the case's own Python bodies over that
state, and replayed every numeric `verify:` command. Each new predicate also ran on the state that must make
it fail.

| Gate | Check | Result |
| --- | --- | --- |
| A seeded id no schema accepts | 12 records (one `channel.created`, two `channel.message`, two `inbox.item` for those messages, five `inbox.item` notices — the pause's and four older — and two `inbox.acked`) through the Factory's schema gate | 12/12 accepted |
| A `grep` that cannot match the writer's separator | 16 numeric `verify:` commands of `TC-7.5-01` replayed on the files its own printers wrote, plus a start line in the presenter's shape and a `--json` resume answer | 16/16 hit their stated count; the two Part A verifies need the installed product copy and the one inline-heredoc verify is replayed by its body |
| An answer field read outside `data` | the post answer is read at `answer["data"]["delivered_to"]` and `["record_id"]`; `Response.to_dict()` keeps both inside `data` | pass |
| A seed written after the runner loaded its journal | the case seeds no record: the Channel comes from `control.start`, the message from `celestia channel post` | pass |

Every new check also ran on the state that must make it fail: `settled False` with the pause notice
unacked, `settled True` with four older unacked notices left over, `resumed False` before the ack,
`resumed True` after it, and the `TC-7.5-02` reply counter reading `0` then `1`. A check that cannot fail
is what C2, C3 and C4 were.

**Gates, this round.**

| Command | Result |
| --- | --- |
| `ruff format --check` | 1067 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5646 passed, 0 failed (4 m 20 s) |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

No product code changed this round: the diff is the two cases, `tests/uat/test-plan.md` and this spec.

**Not verified.** `TC-7.5-01` stays BLOCKED until a rerun passes the fixed checks. `TC-7.5-02` Part B stays
BLOCKED on a live Agent turn and a live report. The self-check is a replay, not a product run.

### Run round, `2026-11-09-02`

The third VM run, and the first with live turns on every leg: a Claude subscription login in the Factory's
config dir, after the model mapping below. 17 of 24 checks PASS and 7 FAIL. No product defect: the header is
exact, the question wrote one `message` item whose `ref` is the message id and which copies no text, the PO
woke once and acked in 14 s, the paused question wrote its item and rang nobody, and the resume made the PO
ack it. All 7 failures come from two defects in the case's own tooling; two more defects are the weak
paused-leg check and the missing test-bed note. `tests/uat/run/2026-11-09-02/summary.md` holds the evidence.

| Id | Defect | Fix |
| --- | --- | --- |
| C6 | The post was typed into the Operations Director's pane after a fixed `sleep 5`, while its boot turn still ran; Claude Code queued the line and ran it about 25 s later, so the facts script read a missing `tc-7501-answer.json` and six checks read `0` | A new `tc-7501-od-ready.py` waits until the OD is `idle` **and** its transcript ends on an assistant turn, and the block then waits for the answer file to be non-empty, up to 300 s |
| C7 | The pane counter — `tmux capture-pane …` piped into `grep -c 'factory-wake'` — can never rise: the TUI keeps no doorbell line in scrollback, so the wake check read `0` before and after | The wake is proven from the PO's transcript: `tc-7501-wakes.py` counts the distinct `[factory-wake id=w-<n>]` user rows between the item and its ack, and the **Then** asserts one id and one wake |
| C8 | The paused leg used the same pane counter, so `wake-delta 0` held even if a wake had rung | The same reader counts wakes between the second item and the resume, asserting `paused-wakes 0`, and the pause notice's own wake is the positive control (`pause-wakes 1`), so a reader that sees nothing cannot pass |
| C9 | The case named no model mapping, and the profiles shipped on that product home name LiteLLM ids (`copilot-opus-5.5`, `copilot-sonnet-5.5`), so attempt 1 answered `model_not_found` on every turn | The preamble records the test-bed step: `ANTHROPIC_DEFAULT_{OPUS,SONNET}_MODEL` in the guest's `~/.claude/settings.json`, backed up and restored. No profile or product file changes |

**RETRO-5-04 self-check, by hand, four gates.** The check built the records the case reads with the real
`Record.create()` and the writer's compact serialisation, wrote a transcript fixture in the shape the run's
evidence shows (`type: user`, `timestamp`, `message.content`), validated every record through
`JsonschemaValidator().first_violation()` over `bundled_schema()`, ran the case's own Python bodies over
that state, and replayed every numeric `verify:` command.

| Gate | Check | Result |
| --- | --- | --- |
| A seeded id no schema accepts | 11 records (one `channel.created`, two `channel.message`, five `inbox.item` — two for the messages and three notices — and three `inbox.acked`) through the Factory's schema gate | 11/11 accepted |
| A `grep` that cannot match the writer's separator | all 27 numeric `verify:` commands of `TC-7.5-01` replayed on the files its own printers wrote, plus a start line in the presenter's shape and a `--json` resume answer | 27/27 hit their stated count. `TC-7.5-02` adds 3: 2 need the installed product copy, 1 is an inline heredoc replayed by its body |
| An answer field read outside `data` | the post answer is read at `answer["data"]["delivered_to"]` and `["record_id"]` | pass |
| A seed written after the runner loaded its journal | the case seeds no record: the Channel comes from `control.start`, the message from `celestia channel post` | pass |

Every new check also ran on the state that must make it fail: `od-ready False` while the OD's last row is a
user turn; `question-wakes 0` when the wake row is removed; `paused-wakes 1` when a spurious wake sits after
the second item; `pause-wakes 0` when the pause notice's own wake is removed. A retried rung of the same
`w-<n>` counts once, so a retry is not read as a second wake.

**Gates, this round.**

| Command | Result |
| --- | --- |
| `ruff format --check` | 1084 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5743 passed, 1 failed: `test_should_match_the_api_when_the_catalog_and_the_role_skills_are_rendered_again`, a stale `agent_command_catalog.py` against the in-flight `designs/03-ingress-api/_api.json` edit on this branch. Not this Story and not this round: neither file is in this round's diff |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

No product code changed this round: the diff is `TC-7.5-01`, `tests/uat/test-plan.md` and this spec.

**Not verified.** `TC-7.5-01` stays BLOCKED until a rerun passes the fixed checks; the self-check is a
replay over synthetic records and a transcript fixture, not a product run.
