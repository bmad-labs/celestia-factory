# Findings — journey run 2026-12-08-01 (run 2, RETRO-9-05)

Court: `factory-lab`, product `bmad-labs/celestia-factory-test`, runtime `45f5785873dd…`. Court start
19:57:41 UTC. All times UTC. Evidence under `evidence/run2/`; the transcript paths name the guest files.

## J1 — A Story PR that exists is invisible to the DM and the OD (High)

- **Seen:** PR #137 opened 20:10:13 at head `31754492`; `run.build-result in-review` 20:10:34. At 20:22:34
  the DM told the OD: *"Story todo-cli.1 is validated but has no Story PR, and I don't know the next legal
  move… There is no PR record"*. At 20:23:32 the OD answered: *"Albedo (they/them) skipped that step: their
  session ended story-end … and no PR was opened."* Both are false: PR #137 exists at exactly the validated
  SHA and the Dev's own handover names it.
- **Cause, three parts:**
  1. `celestia pr open` leaves no `.factory` record, by design (`designs/09-story-pipeline/obligations.md`:
     "some writes (`pr open`, `comment`, `issue open`) leave no `.factory` record").
  2. The Dev's completion message to the DM was dropped: health digest 20:13:59 `dm-recipient`
     *"lab-1-dev messaged "a1f1fd86d406e0b51", but no Agent has that display name; the message is not
     recorded"*. Its transcript shows the text addressed "to Domain Keeper", so a token, not the display
     name, reached the socket.
  3. Neither the DM nor the OD can read GitHub (D12).
- **Effect:** the DM spent one Lab loop (`validating -> claimed`, 20:23:37, `lab_loop` 0→1) to "open" a PR
  that already existed, and the Review Lead was asked 10 min after validation passed. The Dev's retry
  `celestia pr open` returned the same #137 — no duplicate, by luck or by idempotency.
- **Evidence:** `evidence/run2/pr-137.json`, `dm-od-channel.jsonl`, `health-2033.jsonl`,
  `dev-sessions.jsonl`, `run-todo-cli-1-state.jsonl`; runner log 20:27:00.

## J2 — A send-back re-dispatch deadlocks on an idle Dev session, and no check sees it (High)

- **Seen:** 20:26:48 the Review Lead sent PR #137 back with 3 findings. 20:27:00 the DM moved
  `reviewing -> claimed` (`review_cycle` 1). The runner refused: *"todo-cli.1: the dispatch was refused and
  the next loop retries it: a live Dev Agent session a5b4463d-c768-4c03-b875-ae7e34b558c2 holds Story
  todo-cli.1"*. No later loop retried: `ReconcileRunsUseCase.execute` skips every `claimed` run whose
  `live_dev_session(...)` is not None (`reconcile_runs_usecase.py`, the `if live_dev_session(...) is not
  None: continue` branch). The session was `idle`, had no findings written to it, and no messages. The DM's
  turn at 20:27:12 ended `next: none` — *"waiting for the Lab's new head"*.
- **Why nothing alarmed:** the claimed row has no deadline (`obligations.py:357`), and `refusals` stayed at
  1, below `dispatch_refusal_loops` 3 (`:484`), because the reconcile pass never attempts a second dispatch.
  `STALE_CLAIM` (`health_digest.py:289-292`) fires only for a `claimed` run with **no** live Dev.
- **Recovery:** at 20:45:48 the 15-minute health digest woke the DM, which noticed the stale claim itself and
  nudged the Dev at 20:46:10. The Story stalled 18 min 58 s. No operator action.
- **Evidence:** `run-state-2033.jsonl`, `obligations-2033.jsonl`, `dev-sessions.jsonl`, `dm-turns-2033.jsonl`,
  `runner-log-tail-2033.txt`.

## J3 — A fresh Dev session can start with no worktree; the DM fabricates a `blocked` result (Medium)

- **Seen twice.** `todo-cli.3`, 21:46:55: the Dev's own record — *"Domain Keeper asked: move to building so
  the runner reports blocked (no worktree) and re-dispatches a fresh session"*. 21:47:57 `run.build-result
  blocked`, `spec_path ".ai-aftifacts/specs/spec-todo-cli/stories/3-*.md"`, `head` all zeros, reason *"the
  worktree has no HEAD: no commit to read"*. `todo-cli.4`, 21:56:45, the same with `4-*.md`.
- **Cost:** each block spends one Lab loop (`lab_loop` 0→1). Both Stories then built in about 2 minutes once
  a fresh session got a worktree (`work/lab-1/story-todo-cli.3`, `story-todo-cli.4`).
- **Side defect:** the blocked record carries a **glob** as `spec_path` (`3-*.md`) and a zero SHA, so the
  record cannot name the Story's spec file.
- **Evidence:** `run-todo-cli-3-blocked.jsonl`, `dev-sessions-2150.jsonl`; runner log 21:47:57 and 21:56:45.

## J4 — Each Setup PR merge invalidates the in-flight Story grade (`CF402`), forcing rebase and re-review (Medium)

- **Seen:** 21:02:31 merge of PR #137 at `71982bee` refused — *"`staging` moved since the grade 73df020 by
  README.md … the Lab rebases and the PR is validated, reviewed and graded again"*. 21:29:28 the same for
  PR #145 at `c3b6a288` — *"`staging` moved since the grade a35a4cf by .github/pull_request_template.md"*.
  After the first rebase, PR #137 graded Silver again at `00565bae` and needed a second User approval.
- **Conflict:** the PO's Plan PR #136 gap list says the three setup PRs *"don't block the feature Stories,
  which build on `staging`"*. In practice each setup merge moves `main` → `staging` → every open Story PR's
  grade is void. `.1` and `.2` each paid a rebase, a re-validation, a re-review and a re-grade; `.1` paid a
  second escalation.
- **Evidence:** `requests.jsonl` (two `request.refused` `CF402` rows); `run-todo-cli-1-state.jsonl`;
  `run-todo-cli-2-state.jsonl`; issue #138.

## J5 — `sync-staging` after a Plan merge still answers the pre-merge SHA; the first claim is `CF411` (Low, J10 recurrence)

- **Seen:** DM turn 20:06:09 — *"The first claim of `todo-cli.1` was refused (`CF411`, not in
  factory-plan.yaml). A `sync-staging` request answered "main and staging agree at 30c6fd18", which is the
  old SHA. Retrying the claim right after succeeded."* Plan PR #136 merged at 20:05:22 (`73df020`).
- **Evidence:** `dm-turns.jsonl`; `decisions.jsonl`.

## J6 — An interactive permission prompt blocks a shared Agent for the whole run; the escape hatch is not actionable (High)

- **Seen:** from about 21:05 the Operations Director sits in its pane at *"Do you want to make this edit to
  SKILL.md? 1. Yes"* (an `Edit` to `.claude/skills/factory-po/SKILL.md`, its Proposal work). Health digest
  21:05:39: `blocked-session operations-director: waiting for the User`. It never moved again; at 22:05 it is
  still `waiting`, with 9 unread items.
- **User cost:** the obligation sweep opened three separate Escalations — #147 (21:42:45), #148 (21:44:02),
  #149 (21:47:46) — each *"has waited 30 min for Asmoday to record an outcome"*, each with the same
  recommendation *"Restart the owner's session"* and the same default. The User answered all three at 22:01.
- **Not actionable:** no Role command restarts one session (`sessions.restart-on-signal` is a runner
  signal path; the DM skill names no restart command). The runner delivered the three answers as
  `user-reply` items to the DM at 22:00:21, but the DM's 22:05:36 and 22:06:49 turns say *"Only the known
  Operations Director digest"* — the answers were not acted on, and #147–#149 were still open at the stop.
  The only lever the operator has is a `celestia stop`/`start`, which the journey map does not give the User.
- **This is J6 of 2026-12-03** (an Agent asks in its pane) reached through a tool-permission prompt, now with
  User Escalations that lead nowhere.
- **Evidence:** `od-pane-waiting-2106.txt`; `health-2033.jsonl` (21:05:39); `escalations-2150.jsonl`;
  issue bodies #147–#149.

## J7 — The Silver Escalation is unreadable: the same 662-line lock diff 20 times (Medium)

- **Seen:** issue #138 at 20:50:15 lists 20 `unplanned-dependency` flags, every one on `uv.lock`, every one
  carrying the identical `@@ -0,0 +1,662 @@` diff of the whole lock file — including the product package
  `todo 0.1.0` and dev-only tools. `FR-17`/`FR-20` ask for a point the User understands in 30 s, the code
  quoted inline, a recommendation and a default. The recommendation is generic: *"Read each flag's code and
  its next step; approve only when every answer is acceptable."*
- **Mitigation seen:** the DM's comment at 21:13:13 explained the single real flag in one paragraph, which is
  what made the second approval a one-liner. The runner's own text stays unreadable.
- **Evidence:** `escalations.jsonl` (issue 138 context); issue #138 comments.

## AC 6 — product commit trailer

First product commit `d5b71e5` (20:09:20):

```
todo-cli.1: task store and the Python project the Quality Contract runs on

Factory-Agent: lab-1-dev
Factory-Role: dev
```

`Co-Authored-By` is **absent**. Evidence: `evidence/run2/commit-d5b71e5.txt`.

## Not findings

- `board:sync` fails every loop (`Could not resolve to a ProjectV2 with the number 1`): the documented User
  setup gap, `board_project_number = 1` points at nothing.
- The readiness grade was still bronze at the stop (only start and 20:35 rows; "waits at PR 151: no result
  for holdouts"). The 30-minute settle window had not closed, so this is not called a defect.
- `todo/tasks.json` sitting inside the package folder is the Blueprint's open question, not a Factory defect;
  the Release report asks the User.
- One Wiki publish PR #135 (19:59:57, merged 20:00:02) had no work item: the publishing loop working as
  designed.
