---
id: SPEC-factory-reliability
companions:
  - issue-map.md
  - reliability-decisions.md
  - ../../implementation-artifacts/demo-issues-2026-12-03.md
sources: []
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability. The findings document under `companions:` carries the evidence quotes; `issue-map.md` maps each finding to the capability that fixes it; `reliability-decisions.md` holds the accepted settings and the reasoning.

# Factory court reliability

## Why

**A pain to solve.** The live court run of 2026-12-03 stalled three times and never finished a Story,
although every part of the pipeline had passed review. The Delivery Manager froze for fifteen minutes
on a shell that never exited. After a `stop`, the resumed Agents read the old shutdown notice and
refused new work. A Story was accepted as `in-review` with no PR, and the Review Lead then refused it
because the run was not at `validating`. The budget meter claims about 880 USD while the Agent panes
total about 139 USD.

The design already forbids each of these outcomes: `01-claim-and-build.puml` puts the push and the PR
before the build-result and has the runner wake the App Validator itself, `02-validate-and-review.puml`
refuses review with `CF304` until validation passes, and `AD-13` keys every meter reading by session.
So the gap is execution against a written contract, not a missing design. This spec holds the contract
that closes the gap, so the User can restart a run and trust what the screen and `status` say.

## Capabilities

- **CAP-1 Restart-safe court** (D1)
  - **intent:** The User can stop the Factory and start it again, and every Role takes new work without
    manual state repair.
  - **success:** After `stop` then `start`, `celestia inbox` returns no shutdown notice written before
    the session's latest `session.started`, whether the session is new or resumed with the same id, and
    the runner acks that notice itself (`reliability-decisions.md`, RD-4). Every open Lab in
    `labs.jsonl` has its App Validator session again before `start` answers, as `AD-1` says for every
    session that is not live. An inbox item handed to each Role is accepted within one clock tick.
    `AD-1` sends the shutdown and `FR-36` requires the final save, while `NFR-4` says any session can
    restart and continue; the two hold at once only when the notice ends with the run it was written
    for. The holdout tripwire reads an exclude pathspec (`:!`, `:(exclude)`) as no read, so a false alert
    never marks a session `holdout_read` and never costs it its resume (J18).

- **CAP-2 A call never waits on its own input** (D2)
  - **intent:** A `celestia` call always ends, whatever stdin the shell gives it.
  - **success:** A call with flags never reads stdin. A call with no flags reads stdin only when input is
    ready at once, and treats an open stdin with no data as no input. A test runs `celestia inbox` with
    an open, silent socket as stdin and gets an answer within the runner answer timeout. Claude Code
    gives a command that holds a `<` character anywhere (a heredoc, or a quoted `<title>` in a text) an
    open stdin socket that never closes, so a call in that command with no input of its own used to wait
    forever (`agent_command.py:59`). The Role skills keep heredocs.

- **CAP-3 Provable build handoff** (D4, D5)
  - **intent:** A Story reaches review only after the sequence the design fixes: the branch is pushed and
    the PR is open, the build-result names that head, the App Validator has moved the run to
    `validating`, and only then does the Review Lead start.
  - **success:** The runner writes no `in-review` build-result, and does not end the Dev session, until
    the Story branch on the remote holds the local `HEAD` and an open Story PR has that head
    (`07-sequences/01-claim-and-build.puml:92-104`). A Dev turn that ends before that leaves the session
    running. With no PR after `build_pr_wait_min`, the result is `blocked` with the reason
    `no PR at <head>`. On the written result the runner wakes the Delivery Manager and the Lab's App
    Validator (`01:108`). The Review Lead's `reviewing` move still refuses `CF304` until CI and
    validation pass at that SHA (`07-sequences/02-validate-and-review.puml:62-71`). A turn end is not a
    run end: with the spec at `draft`, `ready-for-dev` or `in-progress`, a turn end writes nothing and
    stops nothing, because a background subagent may still build (J11). When the PR for a head that
    already has a result appears, the runner rings the Delivery Manager and the App Validator once for
    that head (J19). A Dev session that ran `final-save` with no stop in progress ends `story-end`, so the
    reconcile pass can re-dispatch (J20), and every session record keeps the stop's own reason (J12).

- **CAP-4 A setup Story reaches `main`** (D18)
  - **intent:** A `kind: setup` Story is built where its Protected files may change, and its PR goes to
    `main`, as `AD-23` says.
  - **success:** Dispatch of a `kind: setup` Story creates `setup/<slug>` from `main` and records
    `kind: setup` in `worktrees.json`; `celestia push` accepts that branch; `celestia pr open` with
    `kind: setup` targets `main`. A `feature` or `fix` Story still gets `story/<id>-<slug>` from
    `staging`. A setup PR carries product files only, never a Ticket Tree file, and the runner writes the
    Story's `done` on `staging` after the User's merge (J13, J14). A `main` → `staging` sync that does
    not merge opens one Escalation naming the conflicting paths, and `celestia request sync-staging`
    retries it (J10, J14).

- **CAP-5 No work waits on an Agent that cannot take it** (D2, D6, D17)
  - **intent:** Work addressed to an Agent that is absent or stuck becomes visible within one loop.
  - **success:** One health problem appears within one loop when: a Story's run state needs a next owner
    with no live session (an App Validator for `building` with an `in-review` result, for example); a
    help request is addressed to an Agent with no live session; or an Agent is `busy` with unacked inbox
    items and its transcript has not grown for `busy_no_progress_min`. The problem names the Agent, the
    item and, for a busy Agent, its oldest child command. Nothing is killed. The wake rule sends nothing
    to a `busy` Agent (`AD-12`), so a stuck background shell used to hide its inbox for good. The PO asks
    the Review Lead to review an in-Epic Plan PR itself (J15). A `lab-create` adds the Lab's Agents to
    `contacts.json`, and no Role promises a timed recheck: it waits on an inbox item (J19). A `waiting`
    Agent is one health problem and one notice to the User (J6).

- **CAP-6 Install preflight** (D3)
  - **intent:** The User learns that a required skill is missing before a Role discovers it, and before
    the Run starts.
  - **success:** Removing any skill a Role skill names, including its fallback, makes `install-check` and
    `start` refuse with a `CF` code and one sentence naming the missing skill, the product path and the
    BMAD-METHOD 6.12.4 install command. This follows the existing refusal rule for a missing Blueprint
    document (`FR-1`) and for an empty setting or a wrong Claude Code version (`AD-22`). The Factory never
    installs or patches BMAD itself; the User owns it, as the Blueprint was made with it.

- **CAP-7 Truthful surfaces** (D7, D8, D9)
  - **intent:** The Labs tab and the budget total show what the records hold, so the User can read the
    run from the screen.
  - **success:** `open_view` marks the placeholder pane with a tmux pane option, and the runner finds it
    by that option and kills it from its own process when the first Lab Agent opens
    (`04-egress-api/tmux.md:9`); every open Lab shows one pane per Agent; a session that ends leaves its
    pane with `session ended <reason> at <time>`; destroying a Lab closes its panes
    (`reliability-decisions.md`, RD-5). A session the runner first sees with a reading written before the
    current local day counts $0 for today (`AD-13`, RD-3), and the Role of a session no longer registered
    comes from its `sessions.jsonl` line; a test with an old reading file proves it. Every Factory
    Agent's status line also names its Role, its model and effort, and the number of subagents it has
    running now, so the User sees from the panes which Agent works through a subagent, which one only
    waits, and which Profile it runs on (D19); the line reads
    `<display name> · <Role> · <model> <effort> · <n> sub · $<cost> · ctx <%> · 5h <%>` (for example
    `Thoma · Dev Agent · sonnet-5.5 high · 1 sub · $0.76 · ctx 9 · 5h 2`), and `0 sub` is shown, not left
    out. Model and effort are the ones the session runs with: a session's Profile never changes while it
    runs (`AD-1`).

- **CAP-8 Terminal answers** (D10, D11, D12)
  - **intent:** Every command ends with one sentence that says what happened, including when it failed.
  - **success:** `stop` prints its terminal sentence, `status` reports `stopped` as a state with exit 0
    as `control.stop` already defines, `open` reports a failed view with a `CF` code and never prints a
    raw AppleScript error, and `open` opens a window when iTerm2 is closed even if a stale tmux client
    exists (`AD-1`, D26: the view is opened from the User's own session).

- **CAP-9 Obvious failures speak once** (D13, D14, D15)
  - **intent:** A health row, a queued input line, and a stop that ends a step each cost the User one
    clear sentence, not an investigation.
  - **success:** A plan merge produces no `depends_on changed from none` rows; a queued draft can be
    cancelled by a command, since `04-egress-api/tmux.md` "Draft check" makes a draft block every wake;
    and `stop` names every Agent it terminated mid-step, as `AD-1` already requires a missed save to be
    logged per Agent.

- **CAP-10 Agents address each other correctly** (D20)
  - **intent:** Every display name carries its pronouns, so an Agent refers to another Agent, and to the
    User, the way the Term Set says, in messages, PRs, issues and reports.
  - **success:** Each name in a Term Set has a `pronouns` value next to it (for example
    `review-lead = { name = "Neuvillette", pronouns = "he/him" }`); the shipped Teyvat and Enterprise sets
    fill every Role, and a name with no value reads `they/them`. The Lab naming prompt also returns
    pronouns for each generated member, and `lab.created` records them beside the names (`FR-37`). Every
    Role skill reads the pronouns with the names at boot, and the contacts an Agent sees show them
    (`Neuvillette (he/him)`). The User's pronouns come only from the value the User writes in the Term
    Set; with none, every Agent uses `they/them` for the User and never guesses from a name. A test reads
    each shipped Term Set and fails on a name without pronouns.

- **CAP-11 The User's words reach the Agent** (J5, J6, J8, J24)
  - **intent:** What the User writes on GitHub reaches the Agent that must act on it, and every question
    to the User goes to GitHub, the only place where the User and the Factory meet (`intent.md`, C12).
  - **success:** A `user-reply`, `user-review` or `user-issue` inbox item carries the User's own words in
    `inbox.item.text` (cut at 4000 characters, link kept in `ref`); a test replays a GitHub comment and
    the Agent's inbox holds its text. The `PreToolUse` hook denies every `AskUserQuestion` call with
    `CF208`. The PO asks the split question in the Plan PR, opened as a draft and assigned to the User,
    with the read-back and the question at the top (RD-6). A Silver Escalation names each risk flag with
    the code it is about, quoted inline, and a real recommendation (`FR-33`, `FR-20`).

- **CAP-12 Gates judge the real thing** (J16, J17, J21, J22, J23, J25)
  - **intent:** Every gate decides on the fact it names, so no Story is stopped or passed by a mistake in
    the gate.
  - **success:** `celestia holdout result` accepts `criterion` as its contract says, the App Validator
    records each proven criterion, and the `CF304` text names criterion records; a Story no Holdout
    Scenario covers then reaches review. `quality_app` reads a check's value from stdout only; a test
    puts a number on stderr and the value is stdout's. A package the Story's `dependencies` list in
    `factory-plan.yaml` names raises no risk flag (RD-8). A quick-flow Retro PR merges: the check refuses
    only a real deletion of `sprint-status.yaml`. The `CF304` refusal and the Delivery Manager's inbox
    item carry the failing check's summary and the last lines of its output.

- **CAP-13 The runner runs the code it deployed** (J7, J26)
  - **intent:** A runner fix merged through a Proposal (`FR-25`) takes effect without the User starting
    the Factory again.
  - **success:** The launchd job always names the deployed runtime, from the first `start` on; after the
    sessions of a deploy restart, the runner restarts itself from the new runtime and adopts the live
    sessions (`AD-1`). A test merges a runner change and the next request runs the new code.

- **CAP-14 Guards judge the command, not its text** (J2, J3, J4)
  - **intent:** A guard refuses what a command does, never words in its data, and its refusal names the
    real reason.
  - **success:** The `gh` tripwire reads only commands in command position; a heredoc body is data, so
    `celestia wiki write <<'MD'` with `The User's board` passes. A command it cannot parse is refused with
    its own code and message, not as a GitHub write. `gh run list` and `gh run view` are reads. A write
    outside the worktree is refused with a message that says so, not "Protected".

- **CAP-15 Every handoff has an owner the runner checks** (R10, R21, R8, R12)
  - **intent:** No Story waits on a step that only a model remembers to take.
  - **success:** After a pass the Delivery Manager decides the next step (RD-10, as replaced); CAP-20 makes
    sure it does. The build-result reader reads a run in `claimed` or
    `building` while a Dev session holds it, so a fix-loop head pushed without the `building` move is read
    and the Delivery Manager is rung. When a setup Story passes validation, the runner assigns its Setup
    PR to the User and posts one "ready for you to merge" comment. Stalled Stories are found by CAP-20.

- **CAP-16 A setup Story ends when the User merges it** (R14, R11, R24, R6, R7)
  - **intent:** A setup Story the User merged never holds a Lab, a parked slot or a Release.
  - **success:** The `main` → `staging` sync that writes a setup Story's `done` also writes its run state
    `merged` (`AD-7`), so it leaves the Lab's parked count; a DM merge request for a merged Setup PR
    accepts the Story's recorded `setup/` branch. A dispatch checks that the Lab's Dev session is free
    before it makes a worktree, and a launch that still fails removes the branch and worktree it made; a
    test refuses a launch and the next dispatch of that setup Story starts. A setup worktree holds the
    unit's `SPEC.md`, untracked. The Release report fires when every feature and fix Story of the unit is
    merged, whatever state a setup Story is in, and lists any open setup Story with its PR (RD-11).

- **CAP-17 Every User answer is heard, and each question is asked once** (R18, R22, R16, R14b, R1, R13)
  - **intent:** The User answers a question once, in one place, and that answer always reaches an Agent.
  - **success:** The runner watches an Escalation until its issue closes, so a User comment after the first
    answer still becomes a `user-reply` item. A Silver PR keeps one Escalation: a new SHA comments on the
    open issue, and the runner closes it when the PR merges or closes. The Silver Escalation names every
    new package, and its licence when the lock file holds it; the PO lists each Story's planned packages in `dependencies` (RD-8). An
    Agent reads a PR's state before it escalates about that PR. `board_owner` (RD-7) is built, and
    `board_project_number = 0` means no board: no sync and no health problem (RD-13).

- **CAP-18 Gates and reviews stay stable** (R15, R17, R19, R23, R4, R9, R2, R5)
  - **intent:** The same code gets the same gate and review answer, and no gate fails on files the Story
    never wrote.
  - **success:** The python preset's duplication check ignores `.venv`, `.claude`, `.factory-runtime`,
    `_bmad`, `.ai-aftifacts` and `report/`. A graded Story PR stays mergeable when `staging` moved only by
    Ticket Tree files (RD-12); Plan, Epic and Retro PRs keep today's rule. The Review Lead gives each reviewer subagent the Story's plan entry. A spec at `done`
    while the Dev session is live writes no build result: it is the override's commit before its flip. The guard lets a session write under its own
    Claude Code scratchpad folder. Product commits carry no `Co-Authored-By` trailer. The start message
    and the Plan PR template read correctly.

- **CAP-19 Every turn ends with an outcome** (R10, R21, J6, J8; AD-26, RD-14, RD-15)
  - **intent:** No Agent turn ends silently, and no Agent asks the User outside GitHub.
  - **success:** The `Stop` hook of every Role calls `hook.turn-check`. A turn with no outcome is blocked
    with a reason that names the session's open obligations, the Role's outcome commands and
    `celestia turn done`; a turn whose last message asks the User a question with no Escalation opened is
    blocked with "ask the owning Agent, or open an Escalation"; a turn with background tasks passes. After
    8 blocks in a turn, counted by the runner, the stop is allowed and `turn.ended` `next: unsettled` is
    written. `celestia turn done --reason` writes `turn.ended` `next: none`. Every launch passes
    `--disallowedTools AskUserQuestion`. A test replays the R10 DM turn and it is blocked once, then settled.

- **CAP-20 Every obligation has an owner and a deadline** (R10, R12, R21; AD-26)
  - **intent:** A missed step is always found, rung, and made visible, whatever the model or the hook did.
  - **success:** Each loop the runner derives the open obligations from the records
    (`designs/09-story-pipeline/obligations.md`): inbox items and live run states, each with an owner, a
    deadline and its settling records. An overdue row is rung again up to `rering_cap`, then becomes one
    `obligation-overdue` health problem, then one Escalation after `escalate_after_min`; each action writes
    `obligation.overdue`, and a late settling record stops the sweep with no duplicate. A restart rebuilds
    the same rows. A test replays the R10 evidence and the DM is rung within `review_wait_min` with no
    operator step.

## Constraints

- A fix that needs a spine decision stops and goes through `bmad-correct-course` before any code.
- Every fix ships with a regression test that fails before the fix and passes after it.
- No new runtime dependency; `shared/domain/` keeps the standard library only (AD-18).
- No fix requires manual surgery in `FACTORY_HOME`; a command must repair the state.
- Budget and meter data are never deleted or reset to clear a guard.
- BMAD is installed into the product, never forked or patched.
- A new or changed record field carries its `P_*` schema and record schema change in the same Story
  (`02-factory-records/`); a record is never extended in code alone.
- The Labs tab has one writer, `open_view` (`04-egress-api/tmux.md:9`); no second process draws into it.
- The sequence diagrams in `07-sequences/` are the order of record: a fix that changes who calls whom
  updates its diagram in the same Story.
- Timed values are named in `reliability-decisions.md`, never hard-coded in a module.

## Non-goals

- Sandbox, permission, or TCC work: the post-MVP sandbox stays out.
- Any change to the Linklet product; the scratch repo is test material only.
- Performance, throughput, or cost reduction.
- A new visual design for the iTerm2 view; only its truthfulness changes.
- Rewriting the 2026-11 UAT records.
- Changing `factory start <blueprint path>` into a no-argument command. The intent fixes the skill
  signature (`intent.md`, C5), so the positional path stays.

## Success signal

A fresh court runs the documented demo end to end on `factory-lab` with no manual state edit: plan,
claim, build, validate, review, merge. A `stop` and `start` in the middle of that run resumes it. The
Labs tab, the Story state, and the budget total each match the records for the whole run. The User journey
(`tests/uat/run/2026-12-03-journey/journey-map.md`) runs from the same reset with no operator workaround
and ends with a Release report.

## Assumptions

- The findings document is authoritative, and its quoted evidence is accurate.
- `factory-lab` stays the only test bed for these fixes.

## Open Questions

Answered from the design package, recorded here so the answer is not relitigated:

- **A PR is not recorded on the build-result, but it exists before it.** `run.build-result` carries
  `status`, `head` and `dirty` (`02-factory-records/run.build-result.md:27-30`), while
  `01-claim-and-build.puml:92-104` has the Dev push and open the PR before the Stop hook writes the
  result. D4 is a broken order, not a missing field.
- **Review is gated by the run state, not by a PR field.** `02-validate-and-review.puml:62-71` refuses
  `reviewing` with `CF304` until CI and validation pass at that SHA.
- **The runner wakes the App Validator itself.** `01-claim-and-build.puml:108` does it from the
  build-result. The Delivery Manager relaying that request at 09:00 was the defect, not the design.
- **The Labs tab belongs to the transport.** `open_view` makes the window with a placeholder pane, and
  the first Lab Agent kills that pane (`04-egress-api/tmux.md:9`).
- **A positional blueprint path is the intended interface.** `intent.md`, C5 and the `factory start
  <blueprint path>` signature in `designs/README.md`. D16 is dropped from scope.
- **Who installs BMAD?** The User, as for the Blueprint. The Factory checks and names the command.
- **Where do the subagent count and the effort come from?** Not yet verified. The status-line input of
  Claude Code 2.1.308 may not carry a count of running subagents or the effort level; the Story checks
  the real input first. When the input has no subagent count, it comes from the session's transcript
  (subagent starts without a matching end). When it has no effort, the effort comes from the session's
  `session.started` record, which holds the Profile's `model` and `effort` (`AD-1`).
- **Where does the PO ask the split question?** In a draft Plan PR assigned to the User (RD-6).
- **Where does the Progress Board live for an org repo?** At `board_owner` (RD-7).
- **How is a dependency planned?** By the Story's `dependencies` list in `factory-plan.yaml` (RD-8).
- **How many Labs per work unit?** One, as `AD-1` says (RD-9).
- **Does the Factory kill a stuck child?** No. The stdin rule of CAP-2 removes the only unbounded wait in
  a `celestia` call, whose socket call already has `RUNNER_ANSWER_TIMEOUT`. Any other stuck child is
  reported by CAP-5, not killed.

No question remains open. The four decisions are recorded in `reliability-decisions.md`:

- A shutdown notice is scoped to its session and its start time (RD-4).
- The liveness keys are fixed (RD-1), and a first-seen old meter reading counts $0 today (RD-3).
- An ended session keeps its pane with one end line; a destroyed Lab closes its panes (RD-5).
- A stuck draft is cleared by `celestia hold <agent> --clear-draft` (RD-2).
