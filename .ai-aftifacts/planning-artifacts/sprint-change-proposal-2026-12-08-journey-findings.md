---
title: Sprint change proposal — journey findings J1-J7 into Stories 9.21-9.25
date: 2026-12-08
trigger: RETRO-9-05 journey run 2026-12-08-01 (tests/uat/run/2026-12-08-01/)
mode: batch
status: proposed, awaiting the User's decisions D1-D5
owner: the build leader
writer: correct-course subagent
source tree: 98f613e1 (branch feat/epic-9-reliability, Stories 9.15-9.20 closed)
review pack: sprint-change-proposal-2026-12-08-journey-findings.html
---

# Sprint change proposal — the seven journey findings became five Stories

The journey passed. All four RETRO-9-05 pass criteria hold (`summary.md:30-38`): UJ-1 to UJ-3 PASS, no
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
