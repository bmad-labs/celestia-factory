# Plan — Story 9.1: A stop notice ends with its session

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** A resumed Agent ignores a shutdown notice written for an earlier run of its session, so `stop`
then `start` gives a court that takes work; and an open Lab's App Validator comes back with the start
(CAP-1, `SPEC.md:31-42`; `epics.md:2218-2244`; D1, D5, D17, J18; FR-36, NFR-4; AD-1, AD-10; RD-4).

**Done.** Each of the five criteria has a test that fails before the change; the four gates pass; no
design edit is needed — the schema landed (`P_INBOX_ITEM.session_id`) and J18 is decided.

## Current state

- The stop notice carries no session: `send_notice` (`control/notices.py:17-27`) writes
  `{to, item, ref, summary}`. `stop_factory_usecase.py:60-70` calls it per session with the request id
  `runner:notice:stop:<session_id>`, so the id names the session and the record does not. The restart path
  has the same gap (`restart_on_signal_usecase._notify`).
- `agent.inbox` returns every unacked item: `ReadInboxRequest.of` keeps only `agent_id`
  (`read_inbox_request.py:17-23`) and `read_inbox_usecase.execute:23-28` scopes nothing. `Caller` already
  carries `session_id` (`types/caller.py:12-18`), and `session.started` records exist
  (`launch_session_handler.py:250`), so both facts the rule needs are close at hand.
- `start` launches shared Agents only (`start_factory_usecase.py:152-155`, `_launch_shared_agents:288-322`);
  it reads no `labs.jsonl`, so an open Lab's App Validator stays down (D17). `live_labs` (`lab_slot.py:24`)
  and `relaunch_command` (`sessions/usecases/relaunch.py:13-42`) already do the resume decision: resume when
  the transcript exists, fresh otherwise, and never resume a holdout-reader but the Validator.
- `is_holdout` (`holdout_path.py:24-27`) matches the text, so a `Bash` command with an exclude pathspec
  (`:!**/holdouts/**`, `:(exclude)**/holdouts/**`) names the folder and is denied (`check_tool_use_request.py:85-86`).
  A 2026-12-03 alert proved it (J18).

## Gaps

**No contract gap.** `P_INBOX_ITEM.session_id` and `inbox.item.md` already say "required when the notice
text is a shutdown" (`003bdec`); RD-4 (`reliability-decisions.md:44-53`) has the rule; AD-1
(`ARCHITECTURE-SPINE.md:125`) has the resume wording. Two tier-detail doc sentences are worth landing with
the code, through the pending clause list, not before it:

- `05-claude-code-integration/hooks.md:33` holdout row: an exclude pathspec (`:!`, `:(exclude)`) is no read
  and sets no `holdout_read` (already scheduled as §9.5).
- `01-project-structure/modules.md` `ReadInboxUseCase` row: name the session scope.

**Decision to confirm (D1, not a gap).** A `labs.jsonl` that cannot be read: refusing the start hides a
broken court, skipping it hides an absent Validator. Recommendation: one health problem naming the file and
the Labs it could not check, and the start still launches the shared Agents; say so in the Story record.

## Files

| File | Change |
| --- | --- |
| `modules/control/usecases/notices.py` | `send_notice(..., session_id: str \| None = None)`; the field goes in only when given. |
| `modules/control/usecases/stop_factory_usecase.py` | Pass `session.session_id` (`:60-70`). |
| `modules/sessions/usecases/restart_on_signal_usecase.py` | Pass the session id in `_notify`'s shutdown item. |
| `modules/talk/models/requests/read_inbox_request.py` | Carry `session_id` from `Caller`; absent is a fresh call that still reads. |
| `modules/talk/usecases/read_inbox_usecase.py` | New pure rule call `visible_items(items, latest_start, ended_ids)`; a hidden shutdown notice is acked with the returned set, then dropped. |
| `shared/domain/rules/inbox.py` | `latest_session_start(records, session_id)` and `is_stale_shutdown(record, latest_start)` (pure). |
| `modules/control/usecases/start_factory_usecase.py` | After the shared Agents, read `labs.jsonl`, and for every open Lab with no live Validator launch it through `relaunch_command`, before the return; add its display name to the headline. |
| `apps/runner_app.py` / `apps/cli_app.py` | Wire the new start dependency (records or the Labs read) and the inbox request's session id. |
| `shared/domain/rules/holdout_path.py` + `modules/guarding/models/requests/check_tool_use_request.py` | `strip_exclude_pathspecs(command)` before `is_holdout` for `Bash` only; the runner's `first_holdout` input scan is untouched. |
| Tests | `test_read_inbox_usecase.py`, `test_shutdown_notice.py`/`test_inbox.py`, `test_stop_factory_usecase.py`, `test_restart_on_signal_usecase.py`, `test_start_factory_usecase.py`, `test_check_tool_use_usecase.py`, `test_holdout_path.py`. |

No new dependency; no new record field.

## First failing test

`runtime/celestia/modules/talk/usecases/test_read_inbox_usecase.py`:

`test_should_hide_and_ack_a_shutdown_notice_older_than_the_callers_latest_start_when_the_session_resumes`

Arrange: a `session.started` at 08:20 for session `be58`, a shutdown notice written 08:19:56 for session
`96ba` (the 2026-12-03 D1 pair), then a notice at 08:30 for `be58`, and one `story-dispatch` item. Act:
`target.execute(ReadInboxRequest("review-lead", session_id="be58"))`. Assert: the answer holds the 08:30
notice and the dispatch item, not the 08:19 one; the ack record lists all three ids; a second call returns
nothing new. It fails today at `read_inbox_usecase.py:25` (every unacked item).

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 each shutdown notice carries its `session_id` | `test_should_put_the_session_id_in_every_stop_notice_when_five_sessions_live` in `test_stop_factory_usecase.py`; the restart case in `test_restart_on_signal_usecase.py` |
| 2 an older notice is hidden, acked, the next item returned, accepted within one tick | the first test; a fresh-session case (same id, new start) and a "no `session_id` on the item" legacy case (returned) |
| 3 a notice after the latest start is returned and the Agent saves | `test_should_return_a_notice_written_after_the_latest_start_when_the_session_ends` |
| 4 `start` relaunches every open Lab's App Validator before it answers and names it | `test_should_launch_the_app_validator_of_an_open_lab_when_start_runs` and a resume case in `test_start_factory_usecase.py`; a closed Lab launches nothing |
| 5 an exclude pathspec is not a read: no deny, no `guard.alert`, no `holdout_read` | `test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_when_the_pathspec_is_a_negation` and the `:(exclude)` form, in `test_check_tool_use_usecase.py`; `test_holdout_path.py` for the two strings |

## Behaviour

- **Notice.** `session_id` is written on a `stop`, `epic-restart` and `runtime-update` notice — every
  shutdown text. A pause keeps no session id: it stops no process and asks for no save.
- **Inbox.** The caller's latest `session.started` for its own `session_id` is the cutoff. A shutdown notice
  whose `session_id` differs, or whose `time` is before that start, is acked and not shown. Everything else
  is returned and acked in one write, so one call both accepts and acks (`AC4`'s "one tick" is this write).
- **start.** For each open Lab, if no live Validator session holds its id, `relaunch_command` the Validator
  into `work/<lab>/validator` on `origin/staging`; a transcript resumes it, none starts fresh, and the name
  joins the headline.
- **Guards.** `strip_exclude_pathspecs` removes `:!<path>` and `:(exclude)<path>` words (both spellings, with
  and without a glob) from a `Bash` command before `is_holdout` runs; the command that reads the folder
  outside a pathspec is still refused.

## Risks

- **The ack ordering.** The ack must list the hidden notice before the read answers, or a resumed Agent
  re-reads it for ever. One write, one request id, as today (`_ack:30-38`).
- **The resume.** A resumed session keeps its id, so id alone cannot hide the notice; the start time must.
  A session with no `session.started` in its log keeps today's behaviour (show it) rather than hiding a
  real stop.
- **The Lab read.** A corrupt `labs.jsonl` (see the decision) must never crash `start`; a missing
  `work/<lab>/validator` must be created, not reused.
- **The holdout rule.** Strip only inside a `Bash` command; the same text in an `agent.*` input still
  refuses `CF103`, which is the decided behaviour (AD-10).

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: the honest case is the next `factory-lab` run — `stop`, `start`, then a Role takes a new item with no
manual state edit, and an open Lab's Validator returns in its pane. BLOCKED until a court exists; the
product's report is never the observation.
