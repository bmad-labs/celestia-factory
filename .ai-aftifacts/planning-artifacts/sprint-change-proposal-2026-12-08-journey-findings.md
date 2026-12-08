---
title: Sprint change proposal — journey findings J1-J7 and N1-N7 into Stories 9.21-9.28
date: 2026-12-08
trigger: RETRO-9-05 journey runs 2026-12-08-01 and 2026-12-08-02 (tests/uat/run/2026-12-08-01/, tests/uat/run/2026-12-08-02/)
mode: batch
status: approved
approved_by: User, 2026-12-08, every recommendation D1-D9 as section 7 and section 10.4 state them (D4 the runner restarts)
owner: the build leader
writer: correct-course subagent
source tree: 98f613e1 (branch feat/epic-9-reliability, Stories 9.15-9.20 closed)
review pack: sprint-change-proposal-2026-12-08-journey-findings.html
---

# Sprint change proposal — the journey findings became eight Stories

> **Amended after run 2026-12-08-02 (section 10).** The re-run of the same journey FAILED RETRO-9-05: it froze
> at the first setup Story (N1) with a deaf DM (N2) and an OD blocked on a pane prompt (N3). The verdict below
> ("The journey passed") is the 2026-12-08-01 verdict only. RETRO-9-05 is open. Section 10 adds Stories
> 9.26-9.28, amends 9.21-9.23, changes the recommendation of D4, adds D6-D9, and replaces the build order.

The 2026-12-08-01 journey passed. All four RETRO-9-05 pass criteria hold (`summary.md:30-38`): UJ-1 to UJ-3 PASS, no
operator workaround, no silent gap over 30 min, one `factory:release` issue (#153). The seven findings are
quality follow-ups. **No finding blocks the close of `feat/epic-9-reliability`.**

The findings still cost real time and three User answers that led nowhere. Three of them (J1, J2, J6) are
High. They are the class of defect the pass criteria measure, and they gate the next journey run.

| # | Finding | Tier | Owning Story | Blocks the branch close |
| --- | --- | --- | --- | --- |
| J1 | a Story PR that exists is invisible to the DM and the OD | **approval** (D2) | 9.22 | No |
| J2 | a send-back re-dispatch deadlocks on an idle Dev; no check sees it | **approval** (D1) | 9.21 | No |
| J3 | a fresh Dev session starts with no worktree; the DM fabricates `blocked` | **approval** (D3) | 9.21 | No |
| J4 | every Setup merge voids the in-flight grade (`CF402`) | **approval** (D5) | 9.24 | No |
| J5 | `sync-staging` answers the `main` head; the first claim answers `CF411` | detail | 9.21 | No |
| J6 | a blocked Agent session stops for 60 min; the escape hatch has no action | **approval** (D4) | 9.23 | No |
| J7 | one 662-line lock diff printed 20 times | detail | 9.25 | No |

Five approval items, two detail findings. Every behaviour finds its home in a **new** Story: no closed
Story's acceptance criteria change (section 6).

## 1. Issue summary

Source run: `tests/uat/run/2026-12-08-01/` (court `factory-lab`, 19:57:41-22:06 UTC, 2 h 08 min). Findings
`findings.md:6-104`; passed criteria `summary.md:30-38`.

| # | What happened | Evidence | Cost |
| --- | --- | --- | --- |
| J1 | PR #137 opened 20:10:13 at `31754492`; `run.build-result in-review` 20:10:34. At 20:22:34 the DM said *"There is no PR record"*, and the OD agreed at 20:23:32. Both false. | `findings.md:6-25`; health 20:13:59 `dm-recipient` | one Lab loop; the Review Lead asked 10 min late |
| J2 | Send-back 20:26:48; re-dispatch refused 20:27:00 by an idle live Dev session. No later loop retried, no row was overdue, `STALE_CLAIM` needs *no* live Dev. The 15-min digest woke the DM at 20:45:48. | `findings.md:27-42` | 18 min 58 s |
| J3 | `todo-cli.3` claimed 21:43:06 while `lab-1-dev` still ran `todo-cli.2` (ended 21:46:01). The dispatch could not take the Lab, so no worktree existed. The DM asked the Dev to write `blocked` *"so the runner ... re-dispatches a fresh session"*. Same at 21:56:45 for `.4`. | `findings.md:44-54`; `run-todo-cli-3-blocked.jsonl` | one Lab loop each; a glob `spec_path` and a zero SHA in the record |
| J4 | `CF402` at 21:02:31 (README) and 21:29:28 (PR template): every Setup PR merge moves `staging`, so every open Story PR's grade dies. `.1` needed a second Silver approval. | `findings.md:56-67`; AD-16 `:476` | 2 rebases, 2 re-reviews, 2 re-grades, 1 extra User answer |
| J5 | `sync-staging` answered *"main and staging agree at 30c6fd18"* — the old `main` head — at 20:06:09. The first claim answered `CF411`; the retry succeeded. | `findings.md:69-74`; `runner_app.py:565-567` | 1 false refusal, 1 wasted turn |
| J6 | Operations Director sat in a pane at *"Do you want to make this edit to SKILL.md?"* from about 21:05 to the stop. Three Escalations (#147-#149) asked the same question with the recommendation *"Restart the owner's session"*. No Role command restarts one session. The User answered all three at 22:01; the DM called them *"Only the known Operations Director digest"*. | `findings.md:76-93`; health 21:05:39 | 60+ min of one Role, 3 User answers with no action |
| J7 | Issue #138 listed 20 `unplanned-dependency` flags, each carrying the same `@@ -0,0 +1,662 @@` `uv.lock` diff, including the product package `todo 0.1.0`. | `findings.md:95-104` | the User had to read 20 identical blocks |

One record shows the court is otherwise healthy: the product commit `d5b71e5` carries no `Co-Authored-By`
(`findings.md:106-117`).

## 2. Impact analysis

### Epic and Stories

Epic 9 gains five Stories: 9.21-9.25. No Story is removed. No closed Story's AC text changes.
`epics.md` gains the five Story blocks, and the coverage map gains their rows.

| Story | Title | Findings | Effort |
| --- | --- | --- | --- |
| 9.21 | A claim ends in a dispatch or a visible refusal | J2, J3, J5 | medium |
| 9.22 | The PR an Agent opened is a fact the court can read | J1 | low |
| 9.23 | One blocked session, one question, one restart | J6 | medium |
| 9.24 | A Setup merge never voids a graded Story PR | J4 | low |
| 9.25 | The Silver ask reads in 30 seconds | J7 | low |

### Artifacts

| Artifact | Change | Story |
| --- | --- | --- |
| `designs/09-story-pipeline/obligations.md:20` | the `claimed` row gains a time deadline | 9.21 |
| `designs/01-project-structure/configuration.md:102` | one row for `claim_wait_min` | 9.21 |
| `designs/06-data-modeling/factory-config.schema.json:141` | one property `claim_wait_min` | 9.21 |
| `designs/02-factory-records/P_BUILD_RESULT.schema.json` | one property `pr`, then `render_records.py` | 9.22 |
| `designs/03-ingress-api/_api.json` | one method `agent.session.restart`, then `render_api.py` | 9.23 |
| `designs/09-story-pipeline/obligations.md:56-69` | one Escalation per owner, not per row | 9.23 |
| `designs/01-project-structure/shared-domain.md` | one row for the address form a `SendMessage` may carry | 9.22 |
| `ARCHITECTURE-SPINE.md` AD-6 | the runner may write the `parked` move a refused dispatch implies | 9.21 (D3) |
| `ARCHITECTURE-SPINE.md` AD-16 `:476` | unchanged; 9.24 changes the **plan**, not the rule | 9.24 |
| `skills/factory-po/SKILL.md` | each feature Story depends on its unit's Setup Stories | 9.24 |
| `skills/factory-delivery-manager/SKILL.md` | the restart command; the answer step reads a `user-reply` | 9.23 |

### Design checks

| Check | Effect |
| --- | --- |
| `tools/render_records.py` | **Runs** for 9.22 (the `pr` field) |
| `tools/render_api.py` | **Runs** for 9.23 (the new method) |
| `tools/check_data.py`, `check_records_negative.py`, `check_api.py`, `check_states.py` | **Run** after the two renders |
| `tools/check_gh.py` | no run: no `gh` span changes |

### Code that this proposal names

`reconcile_runs_usecase.py:100-106`, `obligations.py:357-358,482-485`, `health_digest.py:286-293`,
`dispatch_story_usecase.py:168-193`, `set_run_state_usecase.py:201-211`, `can_claim.py:56-150`,
`story_spec_files.py:11-14`, `read_build_result_usecase.py:746-753,783`,
`record_sent_message_usecase.py:71-74,122-142`, `display_names.py:19-21`,
`execute_request_usecase.py:422-433,2182-2203`, `runner_app.py:565-567`,
`sweep_obligations_usecase.py:152-183`, `sessions_module.py:41`, `sessions_controller.py:108-109`,
`silver_review.py:96-141`, `risk_flags.py:91-120`.

## 3. Proposed Story set, order and dependency

```
   9.21  a claim ends in a dispatch or a visible refusal   (J2, J3, J5)
     |
     +--> 9.23  one blocked session, one question, one restart   (J6)

   9.22  the PR an Agent opened is a fact the court can read  (J1)   independent

   9.24  a Setup merge never voids a graded Story PR   (J4)   independent

   9.25  the Silver ask reads in 30 seconds   (J7)   independent
```

Recommended order: **9.21, 9.23, 9.22, 9.24, 9.25.**

Why this order:

1. **9.21 first.** It is the only Story that edits the obligation ledger and the claim path. J2 and J3 are
   the same fault seen twice: a claim whose dispatch did not happen, with nothing to say so. It removes
   the longest silent stall and makes the next run's 30-minute criterion hold by design, not by luck.
2. **9.23 second, not first.** It edits the same sweep file (`sweep_obligations_usecase.py`) for the
   one-Escalation-per-owner rule. After 9.21 that file changes once, not twice. It carries the largest
   observed loss (60+ min and three User answers), so it must not wait beyond second.
3. **9.22 third.** It adds the record field and the address fallback the DM needs to read a PR and a
   dropped direct message. It is the fact 9.23's answer path also reads.
4. **9.24 fourth.** A plan rule with no code conflict. It removes a repeat of a 20-minute cycle.
5. **9.25 last.** Text and one parse rule. Nothing depends on it.

Only one hard dependency exists: **9.21 -> 9.23** (one file). 9.22, 9.24 and 9.25 touch disjoint files and
may run in parallel with any other.

## 4. Detailed change proposals

### 4.1 J2 — the `claimed` row gets a deadline (Story 9.21)

Tier: **approval** (D1). Blocks the branch close: **no**.

Evidence: `findings.md:27-42`. Claim 20:27:00, refused 20:27:00, DM turn `next: none` 20:27:12, nudge
20:46:10 (18 min 58 s). `obligations-2033.jsonl` shows the claimed row with no deadline.

Cause, two facts that meet:

- `obligations.py:357-358` returns `None` for the `claimed` state:
  `if state is RunState.CLAIMED: return None`.
- `obligations.py:482-485` then judges the row overdue by the refusal count alone:
  `return row.refusals >= settings.dispatch_refusal_loops`. The refusal count cannot reach 3, because
  `reconcile_runs_usecase.py:100-106` never makes a second attempt:
  `live_dev_session(...) is not None: continue`.

So the row has no deadline in time and no deadline in count. `health_digest.py:286-293` fires `STALE_CLAIM`
only when the Dev is *not* live, so the digest missed it too.

Smallest fix. OLD (`obligations.py:357-358`):

```python
    if state == RunState.CLAIMED:
        return None
```

NEW:

```python
    if state == RunState.CLAIMED:
        return opened_at + timedelta(minutes=settings.claim_wait_min)
```

and `_overdue` (`:482-485`) drops its `row.deadline is None` branch. New setting `claim_wait_min = 10` in
`TimeoutSettings` (`config.py:32-45`), `factory-config.schema.json:141` and `configuration.md:102`; the
claimed row's cell at `obligations.md:20` reads `claim_wait_min after the claim`.

Effect: at 20:37:00 the sweep rings the DM, which is the owner; the next digest names it; at 21:07 one
Escalation would reach the User. In the run, the DM would have been rung 9 minutes before the digest woke it.

Considered and not chosen: making `ReconcileRunsUseCase` retry anyway. The dispatch would refuse again
(`CF602`), which spends a refusal and logs a warning per loop. The table already owns the fact; the row
needs a deadline, not a louder retry.

### 4.2 J3 — a refused dispatch says so, and the runner parks the claim (Story 9.21)

Tier: **approval** (D3). Blocks the branch close: **no**.

Evidence: `findings.md:44-54`. `todo-cli.3` claim 21:43:06 (`run-todo-cli-3-blocked.jsonl`); no
`session.started` until 21:49:16 with `cwd=.../story-todo-cli.3` (`dev-sessions-2150.jsonl`), because
`lab-1-dev` was live on `todo-cli.2` until 21:46:01. At 21:46:55 the Dev wrote the `building` move with the
reason *"Domain Keeper asked: move to building so the runner reports blocked (no worktree) and
re-dispatches a fresh session"*.

Cause. `set_run_state_usecase.py:201-211` sends the dispatch after the claim and drops a refusal:

```python
        except (FactoryError, OSError, LookupError) as error:
            logger.warning("%s: the dispatch after the claim was refused: %s", request.story_id, error)
```

The refusal is `CF602` from `dispatch_story_usecase.py:168-193`, whose `live_lab_dev` branch names the
other Story. Nothing writes it to a record, so the DM sees a claim and no Dev. `can_claim.py:56-150` has no
live-session check, so the claim was legal.

Smallest fix (recommended). On a `CF602` refusal after a claim, the runner writes the run `to: parked`, with
a reason that names the holder, and rings the DM. That is one move the runner already knows how to make
(`ParkStoryCommand`, used by `_park` at `:213-223`), and it matches the `building` move AD-6 already lets
the runner write for a fix-loop head. The DM then resumes the Story when the holder's session ends; no
fabricated `blocked` is needed.

Design line: AD-6's exception list gains "a claim whose dispatch a live session refused is parked by the
runner, and the park names the holder".

Also in this Story, a detail fix: the `blocked` record must name a real path.
`story_spec_files.py:11-14` returns `folder.glob(spec_pattern(...))`, so a Story with no spec yet yields the
literal glob (`3-*.md`). `read_build_result_usecase.py:749` writes it into `spec_path`. Fix: write the
intended folder plus the spec pattern's stem only when the file does not exist, or leave `spec_path` empty;
`P_BUILD_RESULT.schema.json` already allows no empty string, so the description gains "a real path, never a
glob".

Considered and not chosen: `can_claim` refuses `CF405` while the Lab's Dev session is live. It is the
cleanest rule, but it changes the claim order and the DM's skill, and it still needs the refusal to be
visible. Park the claim, then decide the rule with D3.

### 4.3 J5 — the sync reads back both heads, and the plan tree is fresh at the merge (Story 9.21)

Tier: **detail**. Blocks the branch close: **no**.

Evidence: `findings.md:69-74`. DM turn 20:06:09; Plan PR #136 merged 20:05:22 at `73df020`; `main` was
`30c6fd18`.

Cause, two parts. `execute_request_usecase.py:429-432` reads `refs/remotes/main` and writes:

```python
        head = self._git.ref_sha(self._gate, f"refs/remotes/{REMOTE_MAIN_BRANCH}")
        short = head[:GRADE_SHORT_SHA] if head is not None else "no main head"
        return self._done(
            request, submitted, now, f"main and staging agree at {short}", f"sync-staging:{head}"
        )
```

A Plan merge moves `staging`; `main` does not move. The answer is true and useless: it names the one head
the DM did not ask about. Second, the claim's plan view is the gate's merge tree, and the code already says
so at `runner_app.py:565-567`:

```python
    # The plan and `origin/staging` come from the gate's merge tree, the tree the board sync resets, so a
    # Story merged less than one loop ago can answer `CF411` until that sync runs.
```

Smallest fix:

1. The read-back names both heads: *"`main` at `<sha>`, `staging` at `<sha>`"*, so the DM sees that the sync
   moved `staging`. One f-string.
2. The merge path resets the merge tree to the new `staging` head before `request.done`, so the first claim
   after a merge reads the plan at the new head. `SyncBoardHandler._refresh_staging_tree`
   (`sync_board_handler.py:200-208`) holds the operation; the merge path needs the same call or a small
   command that does it. If that call crosses modules, it becomes a `RefreshPlanCommand` in `delivery`.

### 4.4 J1 — the PR is a field of the result the runner already proves (Story 9.22)

Tier: **approval** (D2). Blocks the branch close: **no**.

Evidence: `findings.md:6-25`. PR #137 at 20:10:13; `run.build-result in-review` 20:10:34;
health 20:13:59 `dm-recipient` *"lab-1-dev messaged "a1f1fd86d406e0b51", but no Agent has that display
name"*; DM 20:22:34 *"There is no PR record"*.

Cause, three parts:

1. `open_pr_usecase.py:111-121` opens the PR and returns a presenter; no `.factory` record exists, by design
   (`obligations.md:33-40`: `pr open` is an *outcome*, not a record). `:99-101` also returns an existing PR
   with no record.
2. The build result has no `pr`. `read_build_result_usecase.py:746-753` writes six fields; the PR proof
   (`_pr_at_head`, `:542`) is used and dropped.
3. The DM message was dropped. `record_sent_message_usecase.py:71-74` maps `request.to` through
   `display_name_index` and then `_session_agent` (`:122-130`), which accepts only a `uds:<pid>.sock`
   address (`display_names.py:19-21`). A bare hex token matches neither, so `:132-142` opened the health
   problem and wrote nothing.

Smallest fix, three clauses:

- **The fact.** `run.build-result` gains `pr` when the status is `in-review`. The number is the one
  `_await_pr` already resolved. Files: `read_build_result_usecase.py:746-753` adds
  `fields["pr"] = proof.number`; `P_BUILD_RESULT.schema.json` adds `"pr": {"$ref":
  "../06-data-modeling/_common.schema.json#/$defs/prNumber"}` (or a plain integer with `minimum: 1`); then
  `render_records.py`. The DM and the OD read it with `celestia records show`, which every Role has.
- **The ring.** `read_build_result_usecase.py:783` reads
  `text = f"Story {story_id} build result: {outcome.status}"`; it gains `at PR #<n>`. The DM's item then
  names the PR in the inbox, not only in the record.
- **The address.** A `SendMessage` `to` value resolves against the display names, then `agent_id`, then
  `session_id`, then a unique prefix of either. The form observed in the run (`a1f1fd86d406e0b51`, 17 hex)
  is reproduced as a unit test first; whichever registry field it matches decides the fallback order. A
  value that matches nothing keeps the health problem, which already names it.

Tier note: the record field is a contract change, so D2 asks it. The address fallback is a tolerance: AD-3
still says a display name is the documented form, so no design line changes beyond one `shared-domain.md`
row.

Considered and not chosen: a `pr.opened` record. It contradicts `obligations.md:33` for a fact the build
result already proves, and adds a record kind, a schema, a catalog row and a render for no new fact.

### 4.5 J6 — one blocked session, one question, one restart (Story 9.23)

Tier: **approval** (D4). Blocks the branch close: **no**.

Evidence: `findings.md:76-93`. OD blocked from about 21:05 (`od-pane-waiting-2106.txt`); health 21:05:39
`blocked-session operations-director: waiting for the User`; Escalations #147 21:42:45, #148 21:44:02,
#149 21:47:46; User answers 22:01; DM 22:05:36 and 22:06:49 *"Only the known Operations Director digest"*.

Cause, three parts that must all be fixed or the others do not help:

1. **One question per row.** `sweep_obligations_usecase.py:152-183` keys each Escalation by
   `request_key(row.key, "escalation")`, so three overdue `item:` rows of one owner opened three issues.
   `health-final.jsonl` names the three rows (`item:01a25250-…`, `item:01a25251-…`, `item:01a25255-…`) and
   every digest lists them together.
2. **The recommendation has no action.** `sweep_obligations_usecase.py:180` writes
   `recommendation=f"Restart the owner's session: {action.attempt} rings got no outcome."` and offers the
   option *"Restart the owner's session"*. No Role command restarts one session: the catalog
   (`agent_command_catalog.py`, every `celestia` command) has none, and `sessions.restart-on-signal`
   (`sessions_module.py:41`, `sessions_controller.py:108-109`) is a runner tick with no target.
3. **The answer is not acted on.** The runner delivered the three answers as `user-reply` items at 22:00:21;
   the DM read them as the digest. The item summary does not name the issue or the session.

Smallest fix:

- One open Escalation per owner: `_escalate` first reads the open Escalations and asks one question that
  names every overdue row of that owner. Design: `obligations.md:56-69` gains that sentence. Detail.
- One command the DM may run: `agent.session.restart` with an `agent_id`, over the existing
  `RestartOnSignalUseCase`. It is an outcome (filled in the registry), so a DM turn that restarts the OD
  ends the turn legally. Approval (D4): a new RPC method and a skill line.
- The `user-reply` item for an Escalation answer names the issue number and the owner in its summary, and
  the DM skill's answer step reads that item before the digest. Detail.

Alternative for D4: the runner restarts a session blocked on a pane prompt for `blocked_session_restart_min`
without a Role. It is simpler for the User and removes the question. It is also a runner that acts on a
session without an Agent's decision, so AD-1's restart limits and the `hold` flag must bound it.

### 4.6 J4 — the plan sequences Setup Stories before feature Stories (Story 9.24)

Tier: **approval** (D5). Blocks the branch close: **no**.

Evidence: `findings.md:56-67`; `requests.jsonl` two `CF402` rows 21:02:31 and 21:29:28; `.1` graded Silver
again at `00565bae` and asked a second time.

Cause. The rule is correct. AD-16 (`ARCHITECTURE-SPINE.md:476`) says a move that brings a product file, such
as a `main` -> `staging` setup sync, is `stale-base`; `execute_request_usecase.py:2182-2203`
(`_check_harmless`) enforces it. README, `.gitignore` and the PR template are product files. The **plan** put
feature Stories and their Setup Stories in flight together: the PO's gap list said the setup PRs *"don't
block the feature Stories, which build on `staging`"*. They do, because the sync that lands them moves
`staging`.

Smallest fix (recommended): every feature Story of a unit lists that unit's Setup Stories in `depends_on`.
`can_claim.py:85-90` already refuses a Story whose `depends_on` is not `done`, so no code changes. The PO
skill writes the rule, and the plan's gap list stops claiming otherwise. A unit then pays no rebase at all.

Alternative for D5: the `main` -> `staging` sync defers while a Story PR in that unit is unmerged. It keeps
merge order free for the User, and delays the Setup Story's `done`; the deferred sync needs its own
obligation row. Not recommended for the MVP.

Considered and not chosen: allowing a `staging` move whose paths are disjoint from the PR's paths. It
weakens AD-16's "merge only the graded SHA" for a gain the plan can get for free.

### 4.7 J7 — the Silver ask groups flags by path (Story 9.25)

Tier: **detail**. Blocks the branch close: **no**.

Evidence: `findings.md:95-104`; issue #138 at 20:50:15, 20 flags, each with the same 662-line diff.

Cause, two parts. `silver_review.py:106-112` (`review_comment`) and `:123-137` (`escalation_context`) loop
over flags and each call `_quote_lines(flag, quotes)` (`:138-141`), which prints the whole quote for
`flag.path`. The quotes map is deduplicated by path (`quoted_paths`, `:96-105`), so one path with 20 flags
prints one quote 20 times. Second, `risk_flags.py:91-120` (`dependency_flags`) flags every name the head
manifest adds, including the product's own package (`todo 0.1.0`, from `[project] name`).

Smallest fix:

1. Group flags by path; print the fenced quote once per path, then one numbered line per flag under it. The
   `CONTEXT_CHARS` cap already truncates; it no longer truncates a repeated block.
2. Skip the manifest's own package: read `[project].name` from `pyproject.toml` and `name` from
   `package.json`, and treat it as planned.

Success: issue #138's 20 flags read as one `uv.lock` block, 20 package lines, one recommendation each.

## 5. Files each Story changes

| Story | Design | Code | Tests |
| --- | --- | --- | --- |
| 9.21 | `obligations.md:20`, `configuration.md:102`, `factory-config.schema.json:136-141`, AD-6 exception line | `obligations.py:357-358,482-485`, `config.py:32-45`, `set_run_state_usecase.py:201-211`, `execute_request_usecase.py:429-432`, merge-tree reset, `read_build_result_usecase.py:749` | `test_obligations.py`, `test_set_run_state_usecase.py`, `test_execute_request_usecase.py`, `test_read_build_result_usecase.py` |
| 9.22 | `P_BUILD_RESULT.schema.json`, `shared-domain.md` row | `read_build_result_usecase.py:746-753,783`, `display_names.py`, `record_sent_message_usecase.py:122-142` | `test_read_build_result_usecase.py`, `test_display_names.py`, `test_record_sent_message_usecase.py:239,313` |
| 9.23 | `_api.json` + render, `obligations.md:56-69`, DM skill | `sweep_obligations_usecase.py:152-183`, `sessions_controller.py:108-109` + module entry, `inbox.py` summary | `test_sweep_obligations_usecase.py`, `test_sessions_module.py` |
| 9.24 | PO skill, `epics.md` note | none (the rule exists) | `test_po_skill_plan_approval.py` (a feature Story names its Setup Stories) |
| 9.25 | none | `silver_review.py:106-141`, `risk_flags.py:91-120` | `test_silver_review.py`, `test_risk_flags.py` |

## 6. How a closed Story is touched

Three rules apply to every clause above:

1. **New behaviour goes to a new Story.** 9.21-9.25 carry every change. No AC line of 9.15-9.20 is edited.
2. **A design line a closed Story's build wrote is amended by the new Story.** The `claimed` row at
   `obligations.md:20` was written by 9.20; 9.21 amends it. The amendment's owner is 9.21, and 9.20's spec
   and record stay as they are.
3. **An AC amendment needs the User.** None is proposed. If a review finds one, this proposal is updated with
   the exact clause and the Story id, and the User approves it before the build.

Two findings sit close to a closed Story's AC without changing it:

- J2 is the shape 9.20's AC 1 promises ("each with an owner, a deadline"). The `claimed` row's "deadline" is
  a refusal count, which the run showed cannot move. 9.21 adds the time deadline; 9.20's AC text stays.
- J3 is the shape 9.15's AC 1 promises ("the runner writes the `building` move"). The runner wrote nothing
  here because the dispatch never ran. 9.21 makes the refusal a fact; 9.15's AC text stays.

## 7. Decisions for the User

| # | Question | Recommendation | Cost if refused |
| --- | --- | --- | --- |
| D1 | Does the `claimed` row get a time deadline (`claim_wait_min`, 10 min)? | Yes. AD-26 says every row has a deadline; this row has none that can move. | the 19-minute stall returns, and can pass 30 min |
| D2 | Does `run.build-result` gain a `pr` field? | Yes. The runner already proves the number; the DM and OD cannot read GitHub (D12). | the DM re-opens a PR that exists, one loop each time |
| D3 | On a dispatch refused by a live session, does the runner park the claim? | Yes. A real state beats a fabricated `blocked`. Alternative: refuse the claim with `CF405`. | the DM invents a `blocked` result and spends a loop |
| D4 | Who restarts a blocked session: the DM by command, or the runner after a wait? | The DM by command (`agent.session.restart`), with one Escalation per owner. | a blocked Role stays down for the run; the User answers Escalations that do nothing |
| D5 | How do Setup merges stop voiding a grade? | Every feature Story depends on its unit's Setup Stories (`depends_on`); no code change. | 2 rebases, 2 re-reviews, 1 extra User answer per unit |

D1 and D3 are one sign-off: both make a refused claim visible, and both change the claim path.

## 8. Implementation handoff

Scope: minor to moderate. Five Stories, one of them (9.21) touches the obligation ledger and the claim path.
No User answer is needed while a Story is built, after D1-D5.

Order and success criteria:

1. **9.21.** Given a `claimed` run with no `building` move for `claim_wait_min`, the sweep rings the DM and
   writes one `obligation.overdue` `rering`; given a claim whose dispatch `CF602` refused, the run is
   `parked` with the holder named; given a `sync-staging` after a Plan merge, the answer names the `staging`
   head and the first claim is not `CF411`.
2. **9.23.** Given one owner with three overdue rows, one Escalation opens and names all three; given the
   User's answer, the DM's `user-reply` item names the issue and the owner; given
   `agent.session.restart`, the named session stops and resumes, and the call is an outcome.
3. **9.22.** Given an `in-review` build result, its record holds `pr` and the DM's item names `PR #<n>`;
   given a `SendMessage` whose `to` is the token from the 20:13:59 health problem, one `channel.message` is
   written to `delivery-manager` and the health problem is not raised twice.
4. **9.24.** Given a unit with Setup Stories, every feature Story of that unit lists them in `depends_on`,
   and the build of a feature Story starts only after their `done`.
5. **9.25.** Given 20 flags on one path, the ask prints one code block for that path; given a manifest that
   declares the product's own package, no `unplanned-dependency` flag names it.

Gates after each Story: the four commands in `AGENTS.md` section 9, plus `render_records.py` /
`render_api.py` and the four design checks where section 2 names them.

UAT: one case per Story in `tests/uat/testcases/TC-<story>-<nn>-<slug>.md`, run on `factory-lab`. 9.21's
case replays the 20:27 send-back stall; 9.23's case blocks an Agent on a pane prompt and checks that one
Escalation opens and one command clears it.

Next journey run: repeat UJ-1 to UJ-4 with the same map. Success: the four pass criteria, plus **no
finding of J1, J2 or J6 shape** in the new `findings.md`.

## 9. Checklist record

| Section | Result |
| --- | --- |
| 1. Trigger and context | Done — `tests/uat/run/2026-12-08-01/findings.md:6-104`, `summary.md:30-38` |
| 2. Epic impact | Done — Epic 9 gains 9.21-9.25; no re-slice; no closed AC changes |
| 3. Artifact conflicts | Done — seven design artifacts, two renders, two skills; AD-16 unchanged |
| 4. Path forward | Done — five Stories, one dependency, this proposal and the review pack |
| 5. Proposal content | Done — this document and `sprint-change-proposal-2026-12-08-journey-findings.html` |
| 6. Final review | Open — D1-D5 need the User; the build leader records the answer |

## 10. Amendment — run 2026-12-08-02 (the same journey, re-run to validate 9.15-9.20)

Source run: `tests/uat/run/2026-12-08-02/` (court `factory-lab`, 03:09-05:19 UTC). Findings `findings.md`,
verdict `summary.md`. Same reset, same map, branch `feat/epic-9-reliability` at `2599cc19`. The four repo
checks pass at that commit (7161 tests, 37 installer tests).

**Verdict: FAIL.** UJ-1 passed. UJ-2 froze at the first setup Story and never recovered; no feature Story was
claimed, so UJ-3 never started. The 2026-12-08-01 PASS needed a lucky trigger for the plan (P3), and its
court was never stopped (P1). RETRO-9-05 stays open. N1, N2 and N3 block the next journey run.

### 10.1 What happened

| # | What happened | Evidence | Cost |
| --- | --- | --- | --- |
| N1 | Setup PR #159 (branch from `main`) carried commit `7041968e` "docs(spec): add Implementation Notes…", which adds the Story spec file. `staging` holds the Plan's copy. After the User merged #159, every `sync-staging` answered `CF609` "both changed …setup-gitignore-python-and-task-file.md". The setup Story stayed `validating` and held the Lab's one slot. Escalation #160 offered only "I merged main into staging by hand". | `findings.md` N1; `evidence/pr-159-files.txt`, `evidence/issue-160.txt` | the pipeline froze from 03:43 to the stop |
| N2 | 03:41:14 the DM's wake turn failed (`authentication_failed`). After it, no doorbell wake reached the DM: its transcript holds w-1..w-4, the bell file w-1..w-13. The runner logged "wake w-N reached no rung" 734 times. The keys rung stayed shut because the pane showed the survey "How is Claude doing this session? (optional)". The DM worked once more only because the OD sent it a `SendMessage`. | `findings.md` N2; `final/no-rung-count.txt`, `final/panes/DomainKeeper.txt` | the DM was deaf from 03:41 to the stop, with the login back from 04:35 |
| N3 | About 04:38 the OD (fixing N1) edited `.claude/skills/factory-dev/SKILL.md` and stopped at "Do you want to make this edit to SKILL.md?". J6 again. | `findings.md` N3; `evidence/od-pane-0438.txt` | the OD was down from 04:38 to the stop |
| N4 | The Factory's Claude login expired at 03:41 (environment). The runner logged "the turn failed with 'authentication_failed'; not a plan limit, so nothing pauses". `celestia status` said "Running. 6 idle"; no health problem, no Escalation asked for `celestia login`. | `findings.md` N4; `evidence/auth-failure-0355.txt` | 54 min until the operator read `celestia auth` |
| N5 | Runner Escalations #161 and #162 recommended "Restart the owner's session" for the deaf DM. The User chose it; the answers went to the deaf DM and stayed unread. | `findings.md` N5 | 2 User answers with no action |
| N6 | 03:12:47 the PO ended `next: none` with the reason "… Next: plan the Todo CLI and open the draft Plan PR". The plan started only after the sweep re-rang the PO at 03:24:50 for an unrelated message. No row covers "the repo has no plan". | `findings.md` N6, P3 | 12 min; in 2026-12-08-01 the first pass sat idle with no plan |
| N7 | Blueprint Change PR #157 (Architect, to `main`) had no assignee; #156 (PO) was assigned to the User. | `findings.md` N7 | the User gets no notice for one of two Blueprint PRs |

The read-only audit of 9.15-9.20 at `2599cc19` adds two code gaps the run did not reach:

- **A3.** `pr open`, `comment` and `issue open` write no record, and `_item_settled`
  (`shared/domain/rules/obligations.py:202-214`) reads records only. The registry mark `obligations.md:32-35`
  names for exactly these writes is not read, so an item answered by one of them rings falsely.
- **A4.** The `claimed` row's refusal count lives in memory (`dispatch_refusals.py:13`), so a restart loses
  it. D1's time deadline makes the count unneeded.

### 10.2 Cause and smallest fix

#### N1 — a Setup PR carries product files only, in fact (new Story 9.26)

Cause, three facts that meet:

- `skills/factory-dev/SKILL.md:65-67` tells every Dev: "write your understanding and your build plan in the
  Story spec under `## Implementation Notes`. Commit that text on its own first". The same paragraph says a
  `kind: setup` Story keeps its flip uncommitted because "the PR carries product files only (AD-23)". For a
  setup Story the first rule breaks the second.
- `dispatch_story_usecase.py:400-411` copies the spec into the setup worktree as an untracked file, and
  `protected_path.py:211-229` allows the write; the comment says "the grade still refuses a committed spec".
  A setup PR is never graded: 9.15 hands it to the User on the validation pass
  (`announce_setup_ready_usecase.py`). No check reads the setup PR's paths.
- The `main` -> `staging` sync stops on any conflict and asks the User to merge by hand.

Smallest fix:

1. **Skill (detail).** The Dev skill: for a `kind: setup` Story the Implementation Notes stay uncommitted in
   the worktree, like the flip; the Story Handover Note carries them.
2. **Push check (detail).** `celestia push` on a `setup/` branch refuses when `main..HEAD` touches a Ticket
   Tree path, with a message that names the file and says "drop that commit; the spec stays uncommitted on a
   setup branch". A refused write is a check, not a routing choice (AD-26).
3. **Sync (approval, D6).** When `main` -> `staging` conflicts only on Ticket Tree paths, the sync keeps
   `staging`'s side for those paths and goes on. `staging` owns the Ticket Tree (AD-9, AD-23). Any product
   file conflict still stops and asks, as today.

Fix 3 also clears a setup PR that already merged with a spec, which nothing else can do without a User git
step. Fixes 1 and 2 stop new ones.

#### N2 — a session that ignores its wakes is visible and restarted (amends Story 9.23)

Cause, two parts. One is known; one needs a probe:

- **Known.** The keys rung is the last rung. `prompt_draft.py:24-33` keeps it shut when the prompt line shows
  any text, and the survey line counts as text. Claude Code turns the survey off with
  `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1` or the setting `feedbackSurveyRate: 0` (Claude Code docs,
  `env-vars`, `settings-reference`; the docs describe 2.1.337).
- **Unknown.** Why the `FileChanged` doorbell stopped waking the DM after one failed turn, while the session
  still took a `SendMessage`. The pre-build probe in 10.5 answers it on 2.1.308.

Smallest fix:

1. Every Role's settings `env` sets `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1` (detail).
2. `wake_agent_handler.py:131-145`: a wake that stays unproven while the session is `idle` for
   `deaf_wake_min` (default 10) writes one health problem `deaf-session` that names the session and the last
   proven wake (detail).
3. A `deaf-session` or `blocked-session` row is restarted as D4 decides (below). The restart is the cure for
   both, whatever the probe finds.

#### N3 — no Agent ever waits on a permission prompt (new Story 9.27)

Cause: every Role starts with `"defaultMode": "acceptEdits"` (`runtime/settings/*.json:13`). Claude Code
prompts for a write to its protected paths (`.claude/` among them) in `acceptEdits`, whatever the `allow`
rules say (Claude Code docs, `permission-modes`, "Protected paths"). AD-23 gives the OD `.claude/**`
(`protected_path.py:86`), so the Factory's own guard allows a write that Claude Code still prompts for.
Story 9.19 removed `AskUserQuestion` only.

Smallest fix (approval, D7): a `PermissionRequest` hook for every Role. It answers from the Factory's guard,
the one authority on paths (AD-23): `allow` when `protected_path` allows the Role's write, `deny` with a
reason otherwise. A prompt then never reaches the pane. Design: one `hooks.md` row and the hook I/O schema.
The hook answers in the hook process (guarding), as `PreToolUse` does, so it works while the runner is down;
no runner method is added.

Alternative for D7: `defaultMode: "dontAsk"`. Claude Code then denies every call that would prompt. It needs
no new hook, but it denies the OD's legal `.claude/` write too, and every tool a Role uses must sit in
`allow`, or it is denied.

#### N4 — a lost Claude login pauses the Factory and asks the User once (new Story 9.28)

Cause: `handle_rate_limit_usecase.py:51-58` acts only on `rate_limit`. Every other `StopFailure` error is a
log line. `celestia auth` knows the state; `celestia status` and the health digest do not read it.

Smallest fix (approval, D8): on `StopFailure` `authentication_failed`, the runner reads
`claude auth status --json` (the existing `ClaudeAuthApi`). When it says `loggedIn: false`:

- it pauses waking and dispatch, as the rate-limit pause does (AD-13);
- it writes one health problem `claude-login`;
- it opens one Escalation to the User: "Run `celestia login`", with the default "the Factory stays paused";
- `celestia status` names it in its first line.

The pause ends when `auth status` says `loggedIn: true`: the existing login coordinator already reads it at
`celestia login --code`. One Escalation per outage, keyed by the outage start.

#### N5 — the restart has an owner (changes the recommendation of D4)

N2 shows the DM can itself be the deaf session, so a DM command cannot restart the DM. **D4 now recommends
the runner:** a session in `blocked-session` or `deaf-session` for `blocked_session_restart_min` (default 10)
is restarted by the runner (`RestartOnSignalUseCase` with a target), bounded by AD-1's restart limits and
the `hold` flag. The restart is session health, not routing (AD-26): the restarted Agent reads its inbox
and decides. Only when the limit is reached does one Escalation open, naming the cause the runner knows
(`blocked-session`, `deaf-session`, `claude-login`), not "the owner has not acted". 9.23's
one-Escalation-per-owner rule stays.

#### N6, A3, A4 — the ledger settles on every outcome and covers the missing plan (amends Story 9.21)

- **N6 (detail).** A new obligation row `plan:<repo>`: opened when the loop finds no `factory-plan.yaml` at
  `staging`'s head and no Plan branch push since the start; owner the PO; deadline `plan_wait_min` (default
  15); settled by a `branch.pushed` on a `plan/` branch or a `decision.recorded` with subject `split`. It
  rings the PO; it does not choose for the PO (AD-26). One row in `obligations.md`.
- **A3 (detail).** `_item_settled` also settles on the owner's registry outcome mark after the ack, as
  `obligations.md:32-35` already says.
- **A4.** Covered by D1: the time deadline replaces the in-memory count.

#### N7 — every Blueprint Change PR reaches the User (amends Story 9.22)

Detail. `open_pr_usecase.py:118` passes `request.assignee` as given. A PR from a `blueprint/` branch to
`main` gets the User's `user_github_login` as assignee whatever the Role passed, as a Plan PR does (RD-6).

### 10.3 The Story set after the amendment

| Story | Title | Findings | Effort | Blocks the next run |
| --- | --- | --- | --- | --- |
| **9.26** (new) | A Setup PR carries product files only | N1 | low | **yes** |
| **9.27** (new) | No Agent waits on a permission prompt | N3 (J6 cause) | low | **yes** |
| **9.28** (new) | A lost Claude login pauses the Factory and asks once | N4 | medium | no |
| 9.21 (amended) | A claim ends in a dispatch or a visible refusal; every row settles | J2, J3, J5, N6, A3, A4 | medium | no |
| 9.23 (amended) | One blocked or deaf session, one restart, one question | J6, N2, N5 | medium | **yes** |
| 9.22 (amended) | The PR an Agent opened is a fact the court can read | J1, N7 | low | no |
| 9.24 | A Setup merge never voids a graded Story PR | J4 | low | no |
| 9.25 | The Silver ask reads in 30 seconds | J7 | low | no |

**Build order (replaces section 3): 9.26, 9.27, 9.21, 9.23, 9.28, 9.22, 9.24, 9.25.**

1. **9.26 first.** It is the blocker of the run, and its first two fixes are a skill line and one push check.
2. **9.27 second.** It removes the prompt that took the OD down in both runs, with one hook.
3. **9.21 then 9.23**, as before (one shared file). 9.23 now also carries N2's detection and the runner restart.
4. **9.28** after 9.23: its pause uses the same health and Escalation paths.
5. **9.24 after 9.26, never before.** 9.24 makes every feature Story wait on its Setup Stories. With N1 open,
   one stuck setup Story would hold every feature Story.

### 10.4 Decisions for the User (added and changed)

| # | Question | Recommendation | Cost if refused |
| --- | --- | --- | --- |
| D4 (changed) | Who restarts a blocked or deaf session? | **The runner**, after `blocked_session_restart_min`, inside AD-1's limits; one Escalation only when the limit is reached. A DM command cannot restart a deaf DM (N2). | a deaf or blocked Role stays down for the run, as in both runs |
| D6 | When `main` -> `staging` conflicts only on Ticket Tree paths, does the sync keep `staging`'s side? | Yes. `staging` owns the Ticket Tree; a product-file conflict still stops and asks. | one setup PR with a spec freezes the pipeline until the User merges by hand |
| D7 | How does a permission prompt never reach a pane? | A `PermissionRequest` hook that answers from the Factory's guard. Alternative: `dontAsk`, which also denies the OD's legal `.claude/` write. | J6 returns in every run that edits a skill |
| D8 | On a lost Claude login, does the runner pause and ask once? | Yes: pause waking and dispatch, one `claude-login` health problem, one Escalation "Run `celestia login`". | every turn fails in silence; `celestia status` says "Running" |
| D9 | Do 9.15-9.20 close while RETRO-9-05 stays open? | Yes. Their ACs are built and tested (audit at `2599cc19`); the gate is a property of Epic 9. The build leader sets each spec's `status` and `sprint-status.yaml` to `done` (today they say `in-progress` / `ready-for-dev`, P2) and keeps RETRO-9-05 open. | the tracking files keep saying the Stories are unbuilt |

### 10.5 Pre-build probes on Claude Code 2.1.308 (`factory-lab`, before 9.23 and 9.27)

The docs read describe 2.1.337. Each probe can change a Story before its build:

1. A `PermissionRequest` hook fires for a `.claude/skills/x/SKILL.md` edit in `acceptEdits`, and its
   `allow` and `deny` are obeyed with no prompt (9.27).
2. `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1` in the settings `env` keeps the survey off after a failed turn (9.23).
3. After one failed turn (force an API error), does a `FileChanged` `asyncRewake` doorbell still wake the
   session? This finds N2's cause. If it does not, the restart in D4 is the only cure, and 9.23 says so (9.23).
4. `StopFailure` carries `error: authentication_failed` on 2.1.308. The runner log of 2026-12-08-02 already
   shows it (`final/runner-warnings.txt`), so this probe confirms only the payload field name (9.28).

### 10.6 Handoff changes

- Scope: moderate. Eight Stories; three of them (9.26, 9.27, 9.23) gate the next journey run.
- Design artifacts added to section 2: `09-story-pipeline/obligations.md` (`plan:` row, settle on the registry
  mark, the runner restart), `05-claude-code-integration/hooks.md` (`PermissionRequest` row; `StopFailure`
  `authentication_failed` row), `05-claude-code-integration/hook-io.schema.json` (`PermissionRequest`),
  `01-project-structure/configuration.md` and the config schema (`deaf_wake_min`, `blocked_session_restart_min`,
  `plan_wait_min`), the Dev skill (setup notes), every `runtime/settings/*.json` (`PermissionRequest`, the
  survey `env`), `ARCHITECTURE-SPINE.md` AD-1 (the runner restarts a blocked or deaf session) and the sync
  rule (D6).
- UAT harness facts for `AGENTS.md` section 9 (operator, no design change): a UAT run ends with
  `celestia stop` before `tart-box stop`, because a launchd runner left running restarts at the next boot
  (P1); read `celestia auth` at the start and at every SILENT signal, because the Factory's login can expire
  mid-run (N4).
- The review pack `sprint-change-proposal-2026-12-08-journey-findings.html` predates this section; it is
  regenerated after the User's decisions.
- Next journey run: the same map and reset. Success: the four RETRO-9-05 criteria, plus no finding of J1, J2,
  J6, N1, N2 or N3 shape.

### 10.7 Checklist record (amendment)

| Section | Result |
| --- | --- |
| 1. Trigger and context | Done — `tests/uat/run/2026-12-08-02/findings.md`, `summary.md`; audit at `2599cc19` |
| 2. Epic impact | Done — Epic 9 gains 9.26-9.28; 9.21-9.23 amended; RETRO-9-05 open |
| 3. Artifact conflicts | Done — AD-23 grants the OD `.claude/**` while Claude Code prompts on it (N3); the Dev skill contradicts AD-23 for setup Stories (N1) |
| 4. Path forward | Done — direct adjustment; three gating Stories first |
| 5. Proposal content | Done — this section |
| 6. Final review | Open — D1-D9 need the User |
