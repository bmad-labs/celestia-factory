# Efficiency Review — Architecture Spine, Celestia Factory

**Lens:** throughput and flow. How long a Story takes to go from `ready-for-dev` to merged on staging, and how much of that time it spends waiting.
**Reviewed:** `ARCHITECTURE-SPINE.md` (draft, AD-1..AD-13), `.memlog.md` (to 23:05), `research/runner-tradeoffs.md`, `research-backlog.md`, PRD `prd-celestia-factory-2026-10-29/prd.md`.
**Not repeated here:** correctness, security and consistency holes from `review-adversary.md`, `review-reconcile.md`, `review-rubric.md`, `review-security.md` and `review-versions.md`. Where a finding below touches one of theirs, it is cited by id and this review adds only the flow cost.
**Date:** 2026-10-29.

---

## Verdict

**The spine can build Stories, but it will run at about one Lab's throughput whatever the Lab setting says.** Nearly every step goes through two always-on, single-threaded LLM sessions: the Leader (every handoff, every mechanical step, the board sync, a health check every 15 minutes) and the Supervisor (every review of every Lab). Waiting on a human holds a whole Lab, and each Epic boundary drains the pipeline. None of this needs a new paradigm. The runner already owns the clocks, the grade scripts are already yes/no, and the blackboard already exists. The main fix is to **move every mechanical step from an LLM turn to a runner script, and wake the Leader only for decisions.** Review capacity, merges, human waits and Epic boundaries then need one small AD each.

> PRD guardrail: SM-C1 says "more PRs or faster PRs are not success". Nothing below trades away a quality gate. Each change removes **waiting and handoff overhead** around the gates. Where a change does touch quality, the trade-off is stated.

---

## Flow model used (rough; replace with EF-10 telemetry)

The PRD and spine give no timings, so these are assumptions, stated so they can be challenged.

| Step | Assumed agent time | Who |
| --- | --- | --- |
| Claim, worktree, Lab briefing | 2–5 min | Leader |
| `bmad-build-auto` plan → code → test → self-review | 30–90 min | Dev Agent |
| App Validator: acceptance criteria + Holdouts | 10–20 min | App Validator |
| CI | 5–15 min | CI |
| Supervisor full review (every line, one comment per finding) | 10–20 min | Supervisor |
| Comment triage, fix plan, threads | 5–30 min | Leader ↔ Supervisor ↔ Lab |
| Average Review Cycles per Story | 1–2 | — |
| Grade, `done` commit, CI re-run, merge, Readiness Grade, board sync | 10–25 min | Leader + CI |

**Leader turns per Story in the spine as written:** about 12–15. They are: claim, brief the Lab, relay "PR open" to the Supervisor, receive findings, one triage per comment thread, send a fix plan per cycle, relay "fixed" back, receive the approval, run the grade, make the `done` commit, merge, and run board sync on every status change (about 5 changes). On top of that come 4 health-check turns per hour, plus a board sync "each runner loop" (AD-11/T12).

**Why this dominates:** a single-server queue's waiting time grows as ρ/(1−ρ) times the service time, where ρ is utilization. At 2-minute Leader turns and about 22 events per hour (2 Labs), ρ ≈ 0.73. Each hop then waits about 5 minutes, and a Story with about 12 Leader hops spends about **an hour just queueing for the Leader**. At 3-minute turns the Leader saturates (ρ > 1) with only 2 Labs. Little's Law says the same: with throughput capped by one bottleneck, adding Labs (WIP) only makes queues longer [L1][L2].

---

## Ranked summary

| # | Finding | Rough impact | Smallest change |
| --- | --- | --- | --- |
| EF-1 | Leader is the hub for every handoff **and** every mechanical step | **Critical.** About 1 h of queueing per Story at 2 Labs; saturates before 3 Labs | AD: runner scripts own mechanical steps; the Leader is woken only by exceptions |
| EF-2 | One Supervisor session reviews every PR in turn, with a growing context | **Critical.** Caps the Factory at about 2–3 Labs, against a PRD default maximum of 5 | AD: one fresh reviewer subagent per PR, run in parallel; the Supervisor session only dispatches and decides |
| EF-3 | The review loop has too many hops: Bronze found late, per-comment Leader relay, 10-exchange threads, a full re-review each cycle | **High.** 2–4 extra hops and 15–40 min per Review Cycle | AD: review protocol (pre-review gate, one batched fix list, blocking vs non-blocking, time-boxed threads, incremental re-review) |
| EF-4 | Human waits (24 h Escalation, Silver PR, Blueprint Change PR) hold a whole Lab | **High.** At SM-1's ≤ 10/week, 12–25 % of Lab capacity idles | AD: park-and-pull with a WIP cap |
| EF-5 | Each Epic boundary drains the pipeline: tail Story, restarts, Lab re-creation, User approval of the new Epic | **High.** 2–4 h or more per Epic, 25–50 % of a short Epic | Convention: look-ahead Plan PR; "new Epic" means one not in an approved Plan PR |
| EF-6 | Same-area serialization is coarse and judged by an LLM; Story size has no ceiling | **High.** Decides whether 2 Labs give 2× or 1× | Ticket Tree `depends_on` + `touches`; deterministic scheduler; Story size ceiling |
| EF-7 | Merge churn: every merge staleness-checks other PRs; the `done` commit triggers a second CI run | **Medium–High.** One extra CI run per Story; a re-validation per other open PR per merge | Delta on adversary H15/H5: one CI run on the final head; re-validate only on overlap |
| EF-8 | Lab session lives across Stories ([USER] decision); context grows | **Medium.** Slower turns, compaction stalls, lower quality late in an Epic | Runner restarts the Lab session per Story in the same tmux window |
| EF-9 | Blueprint re-read in full by each build and each review | **Medium.** Tokens and minutes per review; poor prompt-cache reuse | Per-Story context pack with a cache-stable prefix |
| EF-10 | No flow telemetry: nobody can see where Stories wait | **Medium (enabler).** The Administrator (FR-23) is blind to bottlenecks | Convention: run-state transition log with timestamps |
| EF-11 | Help-ladder clock starts at send, but busy sessions read late; idle waiting at step 2 | **Low–Medium.** False move-ups, 5–15 min idle per Help Request | Clock starts at pickup; asker keeps working on unblocked parts |
| EF-12 | Smaller items: main→staging sync tied to the 15-min check; interviews interrupt busy Roles; Plan PR review priority | **Low** | Event-driven sync; interviews at idle or Epic boundary; Plan PRs first in the review queue |

---

## Findings

### EF-1 — The Leader is the hub for every handoff and every mechanical step [Critical]

**What slows the flow.** AD-11 and the Capability Map put most of the Story path on one always-on LLM session:
- Story pick and claim.
- Live run status (`.factory/runs/`), `contacts.json` and Lab creation.
- Comment handling (FR-10) and running the grade scripts.
- The `done` commit and the merge (implied, and unowned per adversary H12).
- Board sync after every status change **and** "when the runner asks each loop" (memlog [USER]).
- Lab Wiki curation.
- Step 3 of every Help Request.
- A health-check turn every 15 minutes (AD-12).

Messages to a busy session are read only at a turn boundary or between tool calls (runner research Q5). Every handoff therefore waits for whatever the Leader is doing at that moment. Most of these steps need no judgement: picking the next ready Story is a graph walk over `stories.yaml`, and grading is already a script.

**Rough impact.** See the flow model: about 12–15 Leader turns per Story. At 2 Labs that is about 1 h of queueing per Story, and saturation before 3 Labs. There are also 96 health-check turns a day, most of which find nothing, and the per-loop board sync turns.

**Smallest change: new AD "EF-1 Mechanical steps are runner scripts; LLM turns are for decisions".**
- The runner, acting on records, runs these as scripts with no LLM turn:
  - pick and claim the next ready Story (EF-6 scheduler);
  - create and remove worktrees;
  - run the grade;
  - make the `done` commit (adversary H5 mechanics) and merge (EF-7);
  - run the Readiness Grade;
  - update the board fields;
  - rewrite `contacts.json` from the Leader's naming record;
  - age Help Requests;
  - apply Escalation deadlines and safe defaults.
- The Leader keeps **ownership** of the record, as AD-11 states. The script writes on the Leader's behalf, under the Leader's fixed id in the trailer, from a rule the Leader skill defines. This keeps the [USER] board-sync and `done` ownership decisions intact. Only the executor changes.
- **The health check becomes a digest.** The runner computes the FR-27 digest every loop: stuck claims, no-progress runs, red staging CI, dependencies touched by a merged Blueprint Change PR. It wakes the Leader **only when the digest has an exception**. A quiet 15 minutes costs no Leader turn. FR-27 says "every 15 minutes the Leader checks". The check still runs every 15 minutes; the Leader reads its result only when there is something to act on.
- **Board sync becomes diff-triggered.** The runner keeps the last synced status per Story and calls sync only on a change. `github-sync` ([ADOPTED T12], "not modified") stays the tool for creating issues and for the post-Plan-PR sync. Plain status field moves go through `gh project item-edit` from a script. If the User wants `github-sync` for every move, run it in a short `claude -p` side job rather than in the Leader's main session.
- Leader wakes are left for: blocked Stories and intent gaps (FR-30), contested findings (EF-3), deferred work (FR-30), Help Request step 3, replans after 3 failed loops (FR-8), Escalation authoring, Release reports, and Handover.

**Trade-off.**
- **Cost:** lower, because there are fewer turns.
- **Quality:** neutral. The removed turns made no judgement calls.
- **Risk:** scripts need tests, and a scripted merge must be correct (H12, rubric H4). The User sees fewer "Leader thinking" lines in the Leader's tmux pane. The runner's own pane, or `factory status`, shows the scripted steps instead.

**Relation to other reviews.** Adversary H12 and rubric H4 ask **who** merges. This finding says the merge, and everything around it, should be a script, not a Leader turn.

---

### EF-2 — One Supervisor session reviews every PR in turn [Critical]

**What slows the flow.** AD-1 makes the Supervisor one always-on session per Epic. It must:
- review the whole PR, every line, with one inline comment per finding (FR-9);
- re-review each cycle;
- debate threads with the Leader (FR-10, up to 10 exchanges);
- review every in-Epic Plan PR (AD-6).

All of this is serial, and the session's context grows with each review until compaction. Reconcile A6 covers the **isolation** problem (each review must see only Blueprint, Story, diff and results). The flow problem is **capacity**: with about 30 min of Supervisor work per Story (1.5 cycles), 2 Labs (≈ 1.3 Stories/h) already use about 40 min of each hour, which is ρ ≈ 0.65. At 3 Labs the Supervisor saturates. The PRD's default maximum of 5 Labs (FR-7) cannot be reached.

Each finding is also posted as a separate tool call, so a review with 15 findings is 15 GitHub calls. GitHub warns that creating content quickly triggers secondary rate limits [G2].

**Rough impact.**
- Above 2 Labs, PRs queue for review, and the queueing grows without bound as Labs are added.
- Inside one review, late-Epic reviews run slower and miss more as context fills.
- With review the bottleneck, adding Labs gives no more throughput. Industry data on AI-assisted teams shows the same pattern: generation got faster and review became the constraint. Review time per PR rose sharply in 2025–2026 analyses, though the figures are secondary and indicative [R1][R2][R3].

**Smallest change: new AD "EF-2 One fresh reviewer per PR; the Supervisor session dispatches and decides".**
- For each PR that passes the pre-review gate (EF-3), the Supervisor session starts **one reviewer subagent**. It uses the Supervisor Profile's model, which must differ from the Dev model (FR-9). Its input is only that PR's context pack (EF-9), the diff and the holdout results. The isolation that reconcile A6 asks for comes as a side effect.
- Reviewer subagents for different PRs run **in parallel**. The Supervisor session merges each result into a verdict, owns thread replies, and keeps the Epic-level memory the Handover Note needs (recurring findings, agreed readings).
- The subagent writes its findings as one JSON file. A script posts them as **one GitHub review** (`POST /pulls/{n}/reviews` with a `comments[]` array). FR-9 still holds: each finding remains its own inline comment. The script uses one call instead of N.
- The review queue is ordered by priority: Plan PRs first (they unblock Labs), then re-reviews, then first reviews. The order is a script rule, not a judgement.

**Trade-off.**
- **Cost:** each subagent reads its context pack again. The pack is small and has a cache-stable prefix (EF-9), so this costs less than one long session re-sending a 150k context on each turn.
- **Quality:** expected to improve, because each review starts fresh (the PRD's own intent in FR-35).
- **Risk:** in-session memory of "what this Lab keeps getting wrong" must be passed to each reviewer. Add it to the pack as a short "recurring findings" list kept by the Supervisor session.
- If `bmad-code-review` (already installed) fits FR-9's output rules, it is a ready-made parallel reviewer. Check this as part of the review-skill design.

---

### EF-3 — The review loop has too many hops [High]

**What slows the flow.** As written:
- Bronze (CI red, App Validator fail) is found only **after** the Supervisor review (FR-33 order), so a full review is spent on a PR that cannot merge.
- Each Supervisor comment goes to the Leader, who handles it per thread (FR-10). The fix plan goes Leader → Lab, and "fixed" goes Lab → Leader → Supervisor. That is 4–6 hops per cycle, each waiting on a busy session (EF-1).
- A contested thread may run 10 exchanges. Each exchange is two turns in two busy sessions, so 20 turns per thread in the worst case. The PR gets no grade until **every** thread agrees.
- Every Review Cycle repeats a whole-PR review, even when the fix touched 3 lines.
- "Could be better" findings (FR-9 description) have the same blocking power as "wrong".

**Rough impact.** 15–40 min of handoff per cycle, separate from the review work itself. One stubborn thread can hold an otherwise approved PR for hours. Non-blocking suggestions drive Review Cycles, which pushes SM-5 (first-pass approval) down and lead time up.

**Smallest change: new AD "EF-3 Review protocol".**
1. **Pre-review gate (script).** The Supervisor is asked to review only when CI is green **and** the App Validator passed at the PR head SHA (adversary H11's SHA binding). A gate fail goes straight back to the Lab. It counts as one Review Cycle, the same as Bronze does today (FR-33), but no Supervisor turn is spent.
2. **One batched fix list per cycle.** The verdict and all findings go to the Lab as one message, with the Leader copied (read-only). The Leader is woken only if the Lab marks a finding `contest` or `unclear`, or the Supervisor marks one `scope?`. FR-10 says the Leader "can" ask why, contest, or send a fix plan, and it keeps all three on exception. If the User reads FR-10 as "the Leader must relay every fix plan", use the compliant variant: the Leader handles all findings of one cycle in **one** turn, never one turn per thread.
3. **Every finding is `blocking` or `non-blocking`**, citing its Blueprint, criterion or holdout source (FR-9).
   - Blocking findings hold the grade.
   - A non-blocking finding is closed by turning it into a deferred-work Story (FR-30, "Leader drops it with a reason or asks the PO Agent to add it"). Gold's "no open findings" (FR-33) then holds.
4. **Time-boxed threads.** After 3 exchanges per thread, each side writes a one-paragraph position. The Leader then decides (scope) or escalates (meaning). FR-10 already allows escalating "earlier when both see that more discussion will not lead to agreement". The convention just makes "earlier" the default at exchange 3, with 10 as the hard cap.
5. **Incremental re-review.** Cycle 1 reviews the whole PR (FR-9). Cycle n > 1 reviews the open findings plus the diff since the last reviewed SHA. A whole-PR re-review runs only if that diff touches more than a set share of the PR's files (for example 30 %).

**Trade-off.**
- Item 3 can build up "could be better" debt as deferred Stories. NFR-5 (maintainability) is protected only if the PO actually schedules them. Add "deferred non-blocking count per Epic" to the Administrator's metrics.
- Item 5 can miss a regression in lines the fix did not touch. Holdouts and CI still run at every cycle, which bounds that risk.
- Item 2 cuts Leader visibility per comment. Copying the Leader keeps the record. FR-19's "written record" is satisfied by the PR thread.

**Relation to other reviews.** Adversary H24 owns **how** threads and cycles are counted. This finding changes **how many** hops a cycle takes.

---

### EF-4 — Waiting on a human holds a whole Lab [High]

**What slows the flow.** FR-7 gives a Lab one Story at a time, and the spine has no rule for releasing a Lab while its Story waits. Waits of hours are built in:
- an Escalation (24 h default, FR-17);
- a Silver PR waiting for User review (FR-33);
- a Blueprint Change PR waiting for a User merge (FR-26);
- the help ladder's last step.

FR-17 and FR-26 already say "the waiting Story pauses and other work continues". The spine gives "other work" nowhere to run inside a Lab.

**Rough impact.** SM-1 targets ≤ 10 interruptions a week. Suppose the median User response is 2–4 h (the User is away by design, JTBD "Contextual"). That is 20–40 Lab-hours a week idle, about 12–25 % of 2 Labs running about 80 h each. A Silver PR also keeps its Lab bound after the Lab's work is done.

**Smallest change: new AD "EF-4 Park and pull".**
- When a Story's run enters a human wait (`escalated`, `silver-waiting`, `blueprint-waiting`), the runner marks it `parked`. The worktree and branch are kept, and the Lab is released. The scheduler (EF-6) gives the Lab the next ready Story.
- A Silver PR releases its Lab at grade time. Any User comment comes back as a new Review Cycle, assigned to whichever Lab is free, preferring the original one.
- **WIP cap:** at most `labs × 1` parked Stories (setting). At the cap, a Lab whose Story parks waits instead of pulling. Little's Law: unbounded parking makes everything slower [L1].
- When a parked Story resumes, the scheduler gives it priority over new Stories, and its branch is rebased first (EF-7).
- Add `parked` to the live run states in Conventions (`.factory/runs/`).

**Trade-off.**
- More WIP means more open branches to keep current (EF-7), and some re-orientation cost on resume. EF-8 (fresh context per Story) keeps that cost small, because the resumed Story's context comes from its own records anyway.
- Parked Stories that block dependents still block them. The scheduler handles that (EF-6).
- **Quality:** none.

---

### EF-5 — Each Epic boundary drains the pipeline [High]

**What slows the flow.** At an Epic boundary everything is serial:
1. The last Stories of Epic N finish. Often one is in its 2nd–5th Review Cycle while the other Lab is idle.
2. Leader and Supervisor write Handover Notes, do the final save, and restart (FR-35, AD-1).
3. The Leader promotes Handover content to the Wikis.
4. Labs are destroyed and re-created with new generated names (FR-37, AD-1).
5. The PO opens the new Epic's Plan PR, which needs **User approval** (FR-5, AD-6).
6. Only then is the first Story assigned.

Step 5 is a human wait (EF-4) that stops every Lab, not just one.

**Rough impact.** The tail effect plus restarts take about 30–60 min. User approval latency adds hours (overnight: up to a day). For an Epic of about 8 Stories (about 6–8 h at 2 Labs), that is 25–50 % extra elapsed time per Epic.

**Smallest change: convention plus a sentence in AD-6 and AD-1.**
- **Look-ahead Plan PR.** When Epic N has ≤ `labs` Stories not yet `in-review`, the PO opens Epic N+1's Plan PR. User approval then overlaps the tail. FR-5 still holds: no Story of N+1 starts before the approval exists.
- **"New Epic" means an Epic not in an already approved Plan PR.** If the first split lists all Epics with their Stories and the User approves it, later Epics need no second approval unless their Stories change. That is the in-Epic change rule, reviewed by the Supervisor. This reading respects FR-5 ("a new Epic does [need approval]"). It moves the approval cost to the start, where the User is already engaged (UJ-1). The User may still prefer per-Epic approval; the look-ahead keeps that cheap.
- **The restart is a script-led sequence.** The runner runs final save, then Handover, then restart with the new id, then "read your Handover Note". Lab re-creation is a runner step using names the Leader generated during the tail. The Leader needs one naming turn (FR-37), not a turn per Lab.
- **Lab rename without destroy.** If the only reason to destroy a Lab is new display names, the runner restarts the Lab sessions with the new `--name` at their next Story start (EF-8 already restarts per Story). Adversary H19/H20 own the identity details.

**Trade-off.**
- Look-ahead means the PO may plan Epic N+1 before Epic N's lessons are in. FR-31's retrospective at the end of each Epic still runs, and Plan changes inside N+1 stay cheap (Supervisor review, auto-merge).
- Approving all Epics up front gives the User less control per Epic. That is the User's call; state it in the read-back.

---

### EF-6 — Parallelism is coarse and judged by an LLM; Story size has no ceiling [High]

**What slows the flow.**
- FR-4 orders "Stories that would change the same area of code" one after another. The spine leaves "area" to PO judgement inside a single ordered list. Reconcile A7 notes there is no field for dependencies or area at all.
- With only an ordered list, a careful PO serializes too much, and 2 Labs run like 1.
- Nothing bounds Story size. FR-33 rightly says size is not a **grade** risk flag, but nothing says size is a **planning** limit.
- Review cost and miss rate both rise with diff size. The classic Cisco/SmartBear data puts the effective limit at 200–400 LOC per review sitting; it is vendor-reported and for humans [S1]. DORA 2025 ties AI-inflated batch size to more instability [D1][D2].

**Rough impact.** This decides whether 2 Labs deliver about 2× or about 1×. Oversized Stories add Review Cycles (EF-3) and merge conflicts (EF-7).

**Smallest change: convention plus scheduler.**
- Each Story carries `depends_on: [story ids]` and `touches: [path globs or module names]`. This is the home reconcile A7 asks for. If BMAD v6 `stories.yaml` rejects extra keys (check under R6/R22), put them in a sidecar `stories.factory.yaml` beside it. The PO writes it, and it changes only by Plan PR (AD-6).
- **Scheduler (runner script, EF-1):** the next Story is the first one in build order whose `depends_on` are all `done` and whose `touches` do not overlap any in-flight or parked Story. The same input always gives the same result. The Leader may override with a reason (logged).
- **PO skill rule:** target ≤ about 400 changed non-test lines and ≤ about 15 files per Story. Split larger ones, and record any exception with a reason.
- The FR-8 **lighter loop** gets a concrete definition: Readiness fix Stories, FR-14 feedback Stories under the size limit, and Silver comment fixes skip the Leader brief and the plan checkpoint. They never skip the App Validator or the Supervisor (FR-8).

**Trade-off.**
- Smaller Stories mean more fixed overhead per Story: claim, CI, review set-up, grade, merge. That is why EF-1 (cutting the fixed overhead) must come first.
- `touches` globs can be wrong, so two Stories that do collide end up running in parallel. EF-7's conflict handling and the Readiness Grade catch it after the fact.
- The Administrator can tune the glob granularity from conflict data (EF-10).

---

### EF-7 — Merge churn and the `done` commit's second CI run [Medium–High]

**Already covered elsewhere.** Adversary H15 (serialized merge queue; "reviewed version" means the patch, by patch-id), adversary H5 (mechanics of the `done` commit) and rubric H4 (who merges). This finding adds only the flow cost and how to cut it.

**What slows the flow.**
- [USER] `done` is a commit **inside** the Story PR, made after approval and grade. It changes the head SHA, so required CI runs again on that SHA: a second full CI run per Story, waited on in series.
- Under H15, every merge makes the other open PRs stale. Each needs fresh CI **and** fresh App Validator runs (H11) before it can merge. With N open approved PRs, each merge costs N−1 re-validations.
- GitHub's native merge queue would batch this. It is only available for organization-owned public repos, or private repos on Enterprise Cloud [G1][G3]. A single User's private product repo likely cannot use it, so the Factory must run its own train.

**Rough impact.** One extra CI run (5–15 min) on every Story's critical path. Re-validation churn grows with the number of Labs. At 2 Labs it is small. At 5 Labs it is a constant background load on the App Validators.

**Smallest change (delta to H15/H5).**
- **Put the `done` change before the final CI, not after it.** The grade runs in two passes:
  1. The checks that do not need a final SHA: Supervisor approved, no open blocking findings, risk flags.
  2. The `done` status line is pushed.
  3. CI and the App Validator verdict are bound to **that** head.
  CI then runs once on the SHA that merges. This needs H5's rule that `diff(X,Y)` is exactly the status line, so the approval survives the push. If the User keeps the order as written, make CI treat a status-only commit as a no-op: a required job that passes when the diff is only `stories/<id>-*.md` frontmatter. A plain path filter is not enough, because GitHub leaves skipped required checks pending.
- **Re-validate only on overlap.** After a clean rebase in the merge train, re-run CI always. Re-run the App Validator only if the commits pulled in touch the Story's `touches` set (EF-6) or shared test fixtures. Otherwise keep the Validator verdict, recorded against the patch-id.
- **Train order:** oldest approved first, resumed parked Stories next. A Silver PR waiting for the User is not in the train and does not block it.

**Trade-off.**
- Skipping re-validation on a non-overlapping rebase can miss a semantic conflict across areas. CI on the rebased head and the Readiness Grade after merge (FR-32, which includes all Holdouts at Gold) catch it one step later.
- A two-pass grade is a little more script logic.

---

### EF-8 — Lab sessions live across Stories [Medium]

**User decision and its cost.** [USER] "Dev Agent runs `bmad-build-auto` once per Story inside its long-lived Lab session." The cost:
- Context from Story k is carried into Story k+1. Turns get slower as context grows.
- Auto-compaction pauses arrive mid-Story at unpredictable points.
- Compaction summaries mix two Stories' details. This is a quality risk as well as a speed one.
- `bmad-build-auto` describes itself as "one iteration of an unattended development loop" and likely assumes a clean start (R35, open).

Adversary H6 notes the separate cwd and worktree clash and asks to "pick one". From a flow view the choice is clear.

**Rough impact.** Turn latency and token use rise steadily through an Epic. Compaction stalls cost minutes each. The measured fresh-start cost is small: about 35k tokens of cache write for a minimal job (runner research, local test). Real Factory skills will be larger (R16).

**Smallest change.** Keep the [USER] decision's purpose (always-on, visible, typable tmux windows per Agent). Change only the conversation lifetime:
- **The runner restarts each Lab Agent's session at Story start, in the same tmux window, with a new runner-set session id and cwd set to the Story worktree.** The window, the display name and the User's ability to watch and type stay the same.
- The Lab Wiki and the Diary carry what should persist between Stories (FR-22: "A Lab keeps its Wiki across the Stories it builds").
- An alternative is `/clear` inside the live session. Only use it if a spike (R-E2) shows it keeps the session's `--name`/`SendMessage` address and gives the runner the new session id. Otherwise the watchdog's `--resume <id>` would restore the pre-clear conversation.

**Trade-off.**
- The restart costs a few seconds and a cache write.
- It loses implicit "what I learned last Story" memory. The Lab Wiki exists for exactly that, and it is the record the Administrator can see.

---

### EF-9 — Each build and review re-reads the Blueprint in full [Medium]

**What slows the flow.** Several rules make every session read the whole Blueprint:
- FR-9: the review sees the Blueprint.
- FR-28: every Agent reads User Priorities and Blueprint terms before work.
- `bmad-build-auto` reads the spec and planning documents.
- The Supervisor session re-reads the Blueprint per review (EF-2).

The full Blueprint (intent, PRD, architecture, technical design, UX) is easily 50–150k tokens. Read again per build, per review subagent and per Review Cycle, it costs input time and tokens. Prompt cache reuse is poor unless the shared material sits in a stable prefix. The cache's default TTL is 5 minutes and it is extendable to 1 hour; the runner research relied on the 1-hour TTL [C1][C2].

**Rough impact.** Minutes of input processing per review or build. Most of the token cost belongs to the cost review. The flow cost is slower first turns and earlier compaction (EF-8).

**Smallest change: convention "Story context pack".**
- At claim time, a runner script builds `.factory/runs/<story>/pack.md`. It holds:
  - the Story file;
  - the Blueprint sections the Story traces to (FR-4 already demands that trace);
  - the glossary and Term Set;
  - User Priorities;
  - the ADs listed in the Story;
  - the "always review" list;
  - the Supervisor's recurring-findings list (EF-2).
- Order the pack the same way every time (glossary → Priorities → ADs → sections → Story), so the shared prefix is cache-identical across Stories in an Epic.
- Dev and reviewer read the pack first and open full Blueprint files only on demand. Reads are logged so the Administrator can see when packs are missing sections.

**Trade-off.**
- A reviewer working only from the pack may miss a conflict with a Blueprint section the Story does not trace to. Mitigations: include a Blueprint section index in every pack, and make "opened a section outside the pack" a signal the Administrator reviews (if it happens often, the trace is wrong).
- Holdouts are never in the pack (AD-10).

---

### EF-10 — No flow telemetry [Medium, enabler]

**What slows the flow.** FR-23 asks the Administrator to "analyze the Factory's efficiency". The spine records live run **states** in `.factory/runs/` but not **when** each state was entered. It also records nothing on handoff latency (sent vs picked up) or session queue length. Without these, every number in this review stays a guess, and the Administrator cannot propose targeted Proposals (UJ-4).

**Smallest change: convention.**
- Each `.factory/runs/<story>.jsonl` gets one line per state transition: `{time, from, to, actor, sha}`. The runner writes it, because the runner is the only committer (AD-5).
- Channel records get `picked_up` time, set by the receiving Agent's first read through the channel script.
- The runner keeps a per-session `busy/idle` sample from `claude agents --json` (R28) to estimate utilization ρ for the Leader and the Supervisor.
- Derived metrics for the daily report: wait time per state, Review Cycle time, Leader and Supervisor utilization, parked time, time Epic boundaries spend drained.
- **SM-C1 caution:** these metrics are for finding where work waits. They are not targets. The report shows them next to SM-2, SM-3 and SM-5.

**Trade-off.** A few lines of runner code and a small log. None to quality.

---

### EF-11 — Help-ladder clock semantics [Low–Medium]

**What slows the flow.**
- AD-12 times each step from `.factory/` timestamps. A message to a busy session is read only between tool calls or at turn end (runner research Q5). A Leader in the middle of a 4-minute triage turn then "misses" a 5-minute step that it never saw. The request moves up, and the PO, Architect or User gets a question the Leader could have answered.
- The asker sits idle for up to 15 minutes before the User step.
- Step 2's helper is the App Validator, who by design does not write code and often knows less about the code than the asker.

Reconcile A11 covers the missing "working on it" state. This finding is about **when the clock starts**.

**Smallest change: convention.**
- The step timer starts at `picked_up` (EF-10), with a hard ceiling (for example 10 min from send) so a stuck session cannot hold a request forever.
- While the request is open, the asker keeps working on any part of the Story that is not blocked, and records the fact in the Help Request.
- If nothing is unblocked and the wait reaches the User step, EF-4 parks the Story.

**Trade-off.** In the worst case, an answer arrives up to 5 minutes later than the strict 5-minute reading. A ceiling bounds it. The ladder order (FR-34, "no Agent skips a step") is unchanged.

---

### EF-12 — Smaller items [Low]

- **main→staging sync waits up to 15 min.** AD-7 ties it to the Leader's health check. Make it a runner step triggered by a merged PR to `main` that the runner sees in its loop poll. Stories blocked on a Blueprint gap (FR-26) then resume within one loop, and no Leader turn is needed.
- **Administrator interviews (FR-24) interrupt the bottleneck Roles.** An interview question in the Factory Channel arrives during the Leader's or Supervisor's working turns. Rule: the Administrator sends interviews only to sessions that are `idle` (R28). For the Leader and the Supervisor, it collects them for the Epic boundary, where the Handover already reflects on the Epic.
- **In-Epic Plan PRs compete with code reviews.** These include the deferred-work Stories that EF-3 creates. They go first in the Supervisor's queue (EF-2), because they unblock Labs. A size limit keeps them reviewable in one pass.
- **Readiness Grade fix Stories** "at the front of the build order" (FR-32) go through the EF-6 lighter loop.
- **Lab names** for the next Epic are generated during the Epic tail, in one Leader turn (EF-5).

---

## Mechanical step → script inventory

| Step | Today in the spine (implied) | Proposed executor | LLM still needed for |
| --- | --- | --- | --- |
| Pick next ready Story | Leader turn | Scheduler script (EF-6) | Overrides with a reason |
| Claim, run record, worktree create and remove | Leader / unowned | Runner | — |
| Lab briefing | Leader message | Context pack (EF-9) + the Story file | Only for stories with an intent gap |
| Relay "PR open" / "fixed" to the Supervisor | Leader message | Runner event → review queue | — |
| Pre-review gate (CI, Validator at SHA) | After review (FR-33) | Script (EF-3) | — |
| Post review comments | N tool calls | One GitHub review API call (EF-2) | Writing the findings |
| Review Cycle count, thread state | Leader / Supervisor | Script over the review log (adversary H24) | — |
| PR Grade | Grade scripts, run by the Leader | Runner runs them (EF-1) | — |
| `done` status commit | Leader turn | Script under the Leader's id (H5 + EF-7) | — |
| Merge, rebase, CI watch | Unowned | Runner merge train (EF-7, H15) | Conflict resolution → Lab |
| Readiness Grade | Script | Runner after each merge | Fix Story text → PO |
| Board status fields | Leader `github-sync` turn per change + per loop | Diff-triggered script; `github-sync` for creation and Plan PRs | — |
| Health check | Leader turn every 15 min | Runner digest; wake on exception (EF-1) | Acting on exceptions |
| Help Request aging, move-up | Runner (AD-12) | Runner, clock from `picked_up` (EF-11) | Answering |
| Escalation deadline, safe default | Runner (AD-12) | Runner | Writing the Escalation |
| main→staging sync | Leader health check | Runner on a merged PR to `main` (EF-12) | Conflicts → Escalation |
| `contacts.json` | Leader rewrite | Script from the Leader's naming record | Generating names |
| Epic restart sequence | Leader + Supervisor | Runner-led sequence (EF-5) | Handover content |
| Handover Note skeleton | Agent writes from memory | Script pre-fills open items from `.factory/` + GitHub | Judgement, lessons |

---

## Effect on [USER] decisions (respected; costs stated)

| [USER] decision | Kept? | Flow cost | Mitigation here |
| --- | --- | --- | --- |
| Always-on interactive sessions (runner B) | Kept | Every handoff waits for a busy turn; no per-turn cost signal | EF-1 fewer turns; EF-10 pickup timing |
| Dev runs `bmad-build-auto` per Story inside a long Lab session | **Changed in lifetime only** | Context growth, compaction stalls | EF-8 restart per Story in the same window |
| `done` commit inside the Story PR | Kept | A second CI run per Story | EF-7 two-pass grade or a no-op CI job |
| Leader owns board sync | Kept (ownership) | Leader turns per change and per loop | EF-1 diff-triggered script under the Leader's id |
| Keep FR-35 restarts per Epic | Kept | Epic boundary drain | EF-5 look-ahead + script-led restart |
| Plan changes only via a PO Plan PR (no plan-commit script) | Kept | Plan PRs wait for Supervisor review | EF-12 Plan PRs first in the queue |
| SendMessage between live sessions | Kept | Delivery latency to busy sessions is unmeasured (R30) | R-E1 measure; EF-11 |

---

## Proposed research items (add to `research-backlog.md`)

| # | Point | Why |
| --- | --- | --- |
| R-E1 | Measure `SendMessage` delivery latency to a busy session (between tool calls vs turn end) and to an idle one, on 2.1.308 | Sets the real handoff cost in EF-1 and EF-11 |
| R-E2 | Does `/clear` in a named interactive session keep `--name` and the SendMessage address, and how does the runner learn the new session id? | Decides EF-8 restart vs `/clear` |
| R-E3 | Can a Supervisor session run 2–3 reviewer subagents in parallel with a different model, and what is the wall-clock gain? | EF-2 capacity |
| R-E4 | Is the GitHub merge queue available for the product repo's owner type and plan? | EF-7 own train vs native |
| R-E5 | Does BMAD v6 `stories.yaml` tolerate extra keys (`depends_on`, `touches`), or is a sidecar needed? | EF-6 |
| R-E6 | Baseline timings from the first Epic: per-state durations, Leader and Supervisor utilization | Replace the assumptions in this review |

---

## What is already efficient (keep)

- **The runner spends no tokens and owns every clock** (AD-12). This is the right base for EF-1. Extend it; do not replace it.
- **Grades are yes/no scripts** (FR-32, FR-33). Same input, same grade, no LLM turn.
- **Worktree per Story** (AD-8). Real file isolation allows parallel Labs.
- **One `.factory/` with a single committer** (AD-4, AD-5). No merge conflicts on state, and no Agent turns spent on git for state.
- **Append-one-entry helper CLIs** (memlog [USER], extends AD-5). Agents never re-read long files to add to them, which saves the same kind of input as EF-9.
- **Gold auto-merge with no size or cycle risk flag** (FR-33). It keeps the User off the critical path for most PRs (SM-4).

---

## Sources

- [L1] Kanban University, "Exploring Little's Law" (2022): https://kanban.university/wp-content/uploads/2022/09/Exploring-Littles-Law-KGS-2022.pdf
- [L2] Umbrex, "Little's Law": https://umbrex.com/resources/frameworks/operations-frameworks/littles-law/
- [G1] GitHub Docs, "Managing a merge queue" (build concurrency, merge groups): https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue
- [G2] GitHub Docs, REST "Pull request reviews" (one review with a `comments[]` array; secondary rate-limit warning): https://docs.github.com/en/enterprise-server@3.22/rest/pulls/reviews
- [G3] GitHub Changelog, "Pull request merge queue is generally available" (org public repos; private repos on Enterprise Cloud): https://github.blog/changelog/2023-07-12-pull-request-merge-queue-is-now-generally-available/ ; Buildkite, "Using GitHub merge queue in pipelines": https://buildkite.com/blog/using-github-mergequeue-in-pipelines
- [R1] Addy Osmani, "Agentic Code Review": https://addyosmani.com/blog/agentic-code-review/
- [R2] "The Review Bottleneck: Why Faster Code Generation Isn't Faster Delivery" (cites Faros AI and LinearB data; secondary): https://dev.to/code-board/the-review-bottleneck-why-faster-code-generation-isnt-faster-delivery-cb7
- [R3] "The Human Review Bottleneck: Practical Code Review Strategies for Agent Output" (2026-05-24): https://codex.danielvaughan.com/2026/05/24/human-review-bottleneck-code-review-strategies-agent-output/
- [S1] SmartBear, "Best Practices for Peer Code Review" (Cisco study, 200–400 LOC; vendor-reported): https://smartbear.com/learn/code-review/best-practices-for-peer-code-review/
- [D1] TechTarget, "Google DORA: Software delivery caught up to AI coding tools": https://www.techtarget.com/searchsoftwarequality/news/366631712/Google-DORA-Software-delivery-caught-up-to-AI-coding-tools
- [D2] DX Engineering Enablement, "DORA's 2025 research on the impact of AI": https://newsletter.getdx.com/p/doras-2025-research-on-the-impact
- [C1] Google Cloud, "Claude prompt caching" (5-min default TTL, 1-h option, write and read multipliers): https://docs.cloud.google.com/vertex-ai/generative-ai/docs/partner-models/claude/prompt-caching
- [C2] ClaudeLog, "What is promptCacheTtl in Claude Code" (third-party; unverified key names): https://claudelog.com/faqs/what-is-prompt-cache-ttl-in-claude-code/
- [A1] Anthropic, "Building effective agents" (predefined code paths vs model-directed; use the simplest solution): https://www.anthropic.com/research/building-effective-agents
- [W1] Augment Code, "Git worktrees for parallel AI agent execution" (stale views, conflicts at merge time): https://augmentcode.com/guides/git-worktrees-parallel-ai-agent-execution
- Local: `research/runner-tradeoffs.md`: SendMessage delivery to busy sessions (Q5), about 35k-token fresh-start cache write, 1-h cache TTL assumption, `claude agents --json` status (all measured or observed on Claude Code 2.1.308, 2026-10-29).
