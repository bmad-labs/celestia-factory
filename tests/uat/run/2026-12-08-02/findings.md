# Findings — run 2026-12-08-02 (validation of Stories 9.15–9.20)

Court: `factory-lab`, product `bmad-labs/celestia-factory-test`, source `feat/epic-9-reliability` at `2599cc19`.
All times UTC (guest clock). Evidence under `evidence/` and `evidence/final/` (records, transcripts, panes,
runner warnings).

## A. Checks of the 2026-12-08-01 claim (RETRO-9-05 PASS)

### P1 — The 2026-12-08-01 court was never stopped, and its summary misses one open PR (Medium)

- **Seen:** at the VM boot (about 03:04) the old launchd runner started again and opened Escalation #154 at
  03:06:20: "item … has waited 301 min for lab-1-dev". Open before this run's reset: issues #147, #148,
  #149, #153, #154; PRs #142 and #152.
- PR #142 ("Plan: add setup Story todo-cli.skeleton…", opened 20:57 by the PO) is not in the 2026-12-08-01
  summary, which says "no Story or Setup PR open; PR #152 (Retro) open".
- The summary's "Final state" lists the court as running. The run had no `celestia stop` step.
- **Evidence:** `evidence/pre-reset-github.txt`, `evidence/prev-run-leftovers.txt`.

### P2 — The six Stories are not closed in the tracking files (Low)

- Each `spec-9-15…spec-9-20` front matter says `status: 'in-progress'`.
- `sprint-status.yaml:158-163`: 9-15, 9-16, 9-19 `ready-for-dev`; 9-17, 9-18, 9-20 `in-progress`.
- "Closed" exists only in commit subjects `98f613e1` and `236dcfdf`.

### P3 — The 2026-12-08-01 PASS rests on a lucky trigger for the plan (Medium)

- In its first pass (19:44-19:56) the court sat idle with no plan for 10 min; the log says "whether the idle
  court is a product defect was not established".
- In run 2 the plan started because staging's red checks made the DM message the PO.
- This run saw the same shape (N6): the plan started only when the sweep re-rang the PO for an unrelated
  message. No obligation row covers "the repo has no plan".

## B. New findings in this run

### N1 — A Setup PR carries the Story spec file, so the `main` → `staging` sync never succeeds (High)

- **Seen:** Setup PR #159 (`todo-cli.setup-gitignore`, branch from `main`) holds two commits:
  `7041968e docs(spec): add Implementation Notes for the .gitignore Story` (adds
  `.ai-aftifacts/specs/spec-todo-cli/stories/setup-gitignore-python-and-task-file.md`, +57) and
  `7b18ce55` (`.gitignore`). `staging` holds the Plan's own copy of the same file. After the User merged #159
  (03:43:16), every `sync-staging` is refused `CF609` "both changed …setup-gitignore-python-and-task-file.md".
- **Cause:** `skills/factory-dev/SKILL.md:65-67` tells every Dev to "write your understanding and your build
  plan in the Story spec under `## Implementation Notes`. Commit that text on its own first", and in the same
  paragraph says "the PR carries product files only (AD-23)" for a `kind: setup` Story. For a setup Story the
  first rule breaks the second. The OD found the same cause at 04:39 (OD transcript).
- **Effect:** the setup Story never reaches `done`, stays `validating`, and holds the Lab's one slot. No other
  Story was claimed after 03:34. The pipeline froze.
- **Escalation #160** offers only "I merged main into staging by hand" or "Leave staging behind main". The
  User refused a hand merge (it is an operator workaround). After the answer the DM retried and got `CF609`
  again; no Role can resolve the conflict.
- **Evidence:** `evidence/pr-159-files.txt`, `evidence/issue-160.txt`, `final/records/requests.jsonl`.

### N2 — After one failed turn, the doorbell never reaches the DM again (High)

- **Seen:** 03:41:14 the DM's wake turn w-4 fails (`authentication_failed`, see N4). The DM transcript holds
  `factory-wake` w-1..w-4 only. The bell file holds w-5..w-13; none reached the session. The runner logs
  "delivery-manager: wake w-N reached no rung" **734 times** 03:41-04:50.
- The keys rung (last rung) stays shut because the pane shows Claude Code's survey "How is Claude doing this
  session? (optional)" under the failed turn.
- The DM worked once more, at 04:36:53-04:37:42, only because the OD sent it a `SendMessage`. After that its
  inbox filled again: two health items, two User replies (#161, #162), one health item, all unread at stop.
- **Effect:** a live, idle, logged-in Agent is deaf. The health digest names nothing about it; the sweep's
  rows and Escalations blame the owner ("Domain Keeper has not acted").
- **Evidence:** `final/transcripts/delivery-manager-626137ce.jsonl`, `final/panes/DomainKeeper.txt`,
  `final/no-rung-count.txt`, `final/runner-warnings.txt`.

### N3 — J6 reproduces: a permission prompt blocks the Operations Director (High)

- **Seen:** about 04:38 the OD, fixing N1, tries to edit `.claude/skills/factory-dev/SKILL.md` in its
  worktree. Pane: "Do you want to make this edit to SKILL.md? ❯ 1. Yes". The OD stays `waiting` to the stop;
  the registry marks it `blocked`. The stop had to force-end it (and the deaf DM) after 192 s.
- **Cause (audit):** every Role starts with `"defaultMode": "acceptEdits"` (`runtime/settings/*.json:13`).
  `acceptEdits` still asks before a write under `.claude/`. Story 9.19 removed `AskUserQuestion` only; no
  rule covers a tool-permission prompt.
- **Evidence:** `evidence/od-pane-0438.txt`, `final/transcripts/operations-director-5b1eb7da.jsonl`.

### N4 — A lost Claude login is not a health problem (Medium; the login loss itself is an environment fault)

- **Seen:** 03:39:52 the Factory's keychain item `Claude Code-credentials-c1908255` was rewritten (a token
  refresh); from 03:41:14 turns fail `authentication_failed`. Session `5b1eb7da` (OD) failed about every 20 s
  from 03:51:37 to 04:35.
- Runner: "the turn failed with 'authentication_failed'; not a plan limit, so nothing pauses".
- `celestia auth` (03:53): "Claude Code is not logged in; run `celestia login`". `celestia status` at the same
  time: "Running. 6 idle. Budget used today: 8 %. 3 health problems. 1 question for you." — no word about the
  login. No health problem and no Escalation asked the User to log in.
- The User fixed it with `celestia login` and `celestia login --code` (04:34-04:35). The DM then recovered
  without a restart (but stayed deaf to the doorbell, N2).
- **Evidence:** `evidence/auth-failure-0355.txt`, `evidence/celestia-auth-status-0356.txt`.

### N5 — The sweep's Escalations recommend an action no Role can take (Medium, J6 of 2026-12-08-01 again)

- #161 (04:19:54) and #162 (04:25:38) both recommend "Restart the owner's session: 2 rings got no outcome".
  The User chose it at 04:47:25. The answers went to the deaf DM as `user-reply` items and stayed unread.
- One stuck owner produced two Escalations, each naming the owner as slow, none naming the cause (N2, N4).
- **Evidence:** `final/records/escalations.jsonl`, `evidence/user-actions.txt`.

### N6 — The PO names its next step and stops (Low)

- 03:12:47 PO `turn.ended` `next: none`: "… Next: plan the Todo CLI and open the draft Plan PR with the split
  question on GitHub." The court then sat silent 03:15:38-03:24:50.
- The plan started only after `obligation.overdue rering` 03:24:50 on the Architect's message to the PO.
  `turn done` lets an Agent end with an open next step; nothing checks the reason text.

### N7 — The Architect's Blueprint Change PR #157 is not assigned to the User (Low)

- #156 (PO) is assigned to `thuantan2060`; #157 (Architect, same kind of PR to `main`) has `assignees=[]`.

## C. What worked

- **9.20 sweep:** re-ring of the PO at 03:24:50 started the plan; re-rings, `obligation-overdue` health (to the
  OD when the DM owns the row) and runner Escalations all fired on time.
- **9.15 AC 3:** 03:39:54 the runner assigned Setup PR #159 to the User with one comment, "Validated at
  7b18ce554729 by the App Validator. Ready for you to merge into main."
- **9.19:** every `turn.ended` carries a plain reason; 0 `unsettled`; no `AskUserQuestion` call.
- **9.17:** while awake, the DM read and recorded the User's #160 answer (`escalation.answered`,
  `decision.recorded` 04:37:00).
- **UJ-1:** Plan PR #158 merged 2 min 43 s after the User's "yes", after one `CF402` re-head that the PO and
  DM handled alone.
- No `Co-Authored-By`, no hung `celestia` call, no secret in the evidence.
