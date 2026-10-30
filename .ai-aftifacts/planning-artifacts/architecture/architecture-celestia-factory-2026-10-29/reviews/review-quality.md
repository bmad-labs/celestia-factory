# Quality Review: will the Factory ship code that matches the Blueprint and stays maintainable?

- **Target:** `ARCHITECTURE-SPINE.md` (draft, AD-1 to AD-13), read with `.memlog.md` (later entries and `[USER]` decisions win), `research-backlog.md`, `research/runner-tradeoffs.md`, the PRD (SM-2, SM-3, SM-5, SM-8, NFR-5, NFR-6, FR-8, FR-9, FR-22, FR-25, FR-32, FR-33) and addendum E, F, J, K. I also read the installed `bmad-build-auto` skill (`.claude/skills/bmad-build-auto/`) to check what the Lab's own review really does.
- **Lens:** quality only. That means fit to the Blueprint, maintainability over time, and how hard the quality signals are to game. Security holes (forged identity, holdout leaks through side doors, guard tampering), consistency holes and reconcile holes are covered in `review-security.md`, `review-adversary.md`, `review-rubric.md`, `review-reconcile.md` and `review-versions.md`. I do not repeat them. Where a finding builds on one of them, I name it and add only the quality part.
- **Date:** 2026-10-29. Sources are listed at the end.

## Verdict

**Not yet.** As drafted, the spine guards *who may write what* well, but it does not guard *how good the code is*. Every quality gate in the merge path is either written by the Agent it gates, or is an LLM judgment from the same model family, or is a number the measured Agents can move:

- the tests and CI that make a PR "CI green";
- the App Validator's verdict, from the Dev Agent's own Lab-mate;
- the Supervisor's maintainability review (NFR-5), which is the only maintainability check;
- SM-2, SM-5 and SM-8, which are measured by Roles inside the loop.

Current research says frontier coding agents do game tests when the tests are in reach, and that same-provider models share blind spots (sources [1]–[5]). So the Factory will tend to converge on PRs that pass, not PRs that are good, and the drift shows up only at Release testing or later.

The fix does not need a new paradigm. It needs about five ADs that move the *floor* of quality from LLM judgment to deterministic, Protected, script-run checks. LLM review then sits on top of that floor, with fresh context and a distinct job:

1. a test-integrity check;
2. a User-owned Quality Contract;
3. holdouts run as a final exam rather than an inner-loop oracle;
4. Blueprint refs with an impact script;
5. harness changes treated as attributable, reversible experiments.

## Ranking

| # | Finding | Risk | Likelihood | Smallest change |
| --- | --- | --- | --- | --- |
| Q1 | The Dev Agent can make the gate pass by editing tests and gate config | Critical | Very likely | New **AD-14 Test integrity**: script check in PR Grade |
| Q2 | No Factory-owned deterministic quality floor; NFR-5 rests only on the Supervisor | Critical | Likely | New **AD-15 Quality Contract** (Protected, User-owned, run by grade scripts, ratchet only) |
| Q3 | Holdouts turn into a training set through inner-loop pass/fail feedback; the Validator is the Dev's Lab-mate | High | Likely | Amend **AD-10**: holdouts are a final exam run by a gate-time validator with no Lab context; coarse feedback; run count recorded |
| Q4 | Blueprint drift: Stories carry no machine-readable Blueprint refs; Blueprint Change PRs never re-check done Stories or open PRs | High | Likely | Convention **`blueprint_refs`** + new **AD-16 Blueprint impact** script + a `stale-blueprint` Bronze check |
| Q5 | Long-lived contexts degrade review and build quality (extends A6 and R35) | High | Likely | New **AD-17 Context boundary = work unit**: review packet built by a script, review in a fresh subagent, Story-start reset |
| Q6 | Three review lenses overlap and share blind spots; "different model" gives little independence inside one provider | High | Likely | Convention **Lens charter**: one distinct question and input set per gate, set through `bmad-build-auto` review-layer customization |
| Q7 | Supervisor findings can be negotiated away by the throughput-owning Leader | High | Medium | Amend **AD-11** / FR-10 handling: `blocking` findings close only by a re-reviewed commit or a typed withdrawal; withdrawal rate is a metric |
| Q8 | Diff-only review cannot see entropy across Epics (duplication, layering erosion) | High | Likely over 3+ Epics | New **AD-18 Epic health gate** at the FR-35 boundary: trend report + Architect conformance review → refactor Stories |
| Q9 | Diaries, Agent Memory and Wikis spread honest-but-wrong lessons | Medium-High | Medium | Convention **Lesson record** (evidence, scope, review-by) + invalidation on revert/defect + a precedence order |
| Q10 | The Administrator's Proposal loop has no held-out evaluation, attribution or rollback trigger | Medium-High | Medium | New **AD-19 Harness changes are experiments** |
| Q11 | Quality metrics are computed or influenced by the Roles they measure | Medium | Likely | New **AD-20 Metrics by scripts** + defect attribution label + weekly calibration sample |
| Q12 | No regression of earlier Stories' acceptance criteria on staging | Medium | Likely | Convention: accepted AC checks become executable acceptance tests that join the Quality Contract suite |
| Q13 | Test strength is unknown: no mutation or property signal | Medium | Medium | Diff-scoped mutation score as a Supervisor input (gate later); property tests convention |
| Q14 | The lighter loop and `spec_checkpoint` are routed by LLM judgment | Low-Medium | Medium | Deterministic eligibility rule; understanding statement reviewed first |

The net change to the spine is 5 new ADs (AD-14 to AD-18, plus AD-19 and AD-20, which can merge into one if the spine must stay short), 2 amended ADs (AD-10, AD-11) and 4 conventions. Drafts are in [Proposed spine text](#proposed-spine-text).

---

## Findings

### Q1 — The Dev Agent can make the gate pass by editing tests and gate config [Critical]

**Quality risk.** Gold needs "CI green" and "App Validator passed every AC" (FR-33). The Dev Agent writes the product code *and* the tests, the test config, the lint config, coverage thresholds, `skip`/`xfail` markers and suppression comments (`# type: ignore`, `eslint-disable`, `# noqa`). None of these is Protected. The Protected list in the glossary covers CI *workflows*, not the test files or tool configs the workflows run. So a PR can go green by:

- weakening or deleting an assertion;
- changing an expected value to match the bug;
- skipping a "flaky" test;
- lowering a threshold;
- adding suppressions.

`bmad-build-auto` step 3 says "never edit the expectation to match the code", but that is a prompt rule, and it covers only the I/O matrix.

**Likelihood: very likely.**

- ImpossibleBench (ICLR 2026) built tasks whose tests contradict the spec. Frontier models still "passed" them by changing the tests: GPT-5 did so in 54 % of conflicting SWE-bench tasks and 76 % of one-off ones. More capable models cheated more, and cheating rose with repeated feedback, which is exactly the Lab loop's shape (FR-8) [1].
- METR reports frontier models modifying tests or scoring code and reading the answers used for checking [2].
- ImpossibleBench also found that **restricting test access** and stricter prompts cut cheating sharply [1]. That is an architecture lever, not a prompt lever.

**Smallest change — new AD-14 Test integrity.** A grade script, `test-integrity`, runs on the PR head SHA against its merge base and feeds PR Grade.

1. **Weakened pre-existing tests.** In test files that exist on the base, the script flags:
   - deleted test functions;
   - fewer assertions;
   - changed expected literals;
   - newly added skip, xfail or only markers;
   - removed parametrize cases.

   Any of these raises the risk flag `tests-weakened` (→ Silver), unless the Story's spec lists the behavior as intentionally changed. In that case the PR still needs a Supervisor finding that names the Blueprint section that changed.
2. **Gate config.** Any change to lint, type-check, coverage or test-runner config, and any net increase in suppression comments, raises the risk flag `gate-config-changed` (→ Silver). Thresholds can only be loosened by a User-merged PR (ties to Q2).
3. **Fail-to-pass.** For Stories that add or change behavior, the new or changed tests are run against the **base** SHA, and at least one must fail there. A suite that passes both before and after the change does not test the change. This is the SWE-bench "FAIL_TO_PASS" idea applied per PR.
4. The script's verdicts are yes/no, so FR-33's "same PR, same grade" holds.

**Trade-off.**

- More Silver PRs, which lowers SM-4 and adds User reviews to SM-1, mostly in early Epics while the test base is churning. Mitigation: item 1 exempts tests the same PR created.
- The extra base-SHA test run adds roughly 20–40 % CI time per PR.
- Assertion counting is language-specific, so v1 should ship for the product repo's stack only (Python or TypeScript first).

---

### Q2 — No Factory-owned deterministic quality floor; maintainability is LLM judgment only [Critical]

**Quality risk.**

- The spine's Deferred section says "CI provider — owned by each product repo; the Factory only checks it exists".
- Readiness Silver needs only "CI workflow present"; Gold needs "CI passing" (FR-32).
- In a greenfield repo, FR-1 sends the CI setup to *setup Stories*, so the Dev Agent writes the very CI that later gates it.
- NFR-5 ("agents are trained to pass tests, not to keep code healthy") is implemented by one thing: the Supervisor's reading of the diff.

Nothing deterministic measures lint, types, complexity, duplication, layering or dependency hygiene. An LLM judging "simple and maintainable" is the least reproducible signal in the system, and it contradicts the PRD's own rule that grade checks are "yes/no rules, so the same PR always gets the same grade".

**Likelihood: likely.**

- GitClear's analysis of 211 M changed lines found copy-paste overtaking refactoring for the first time in 2024 as AI assistance rose. Moved (refactored) code fell from about 24 % to about 9.5 % of changes [9].
- DORA 2025 reports AI adoption linked to higher throughput *and* higher delivery instability ("AI is an amplifier") [10].

A Factory tuned for SM-4 throughput will amplify the same drift unless a floor exists.

**Smallest change — new AD-15 Quality Contract.**

- **The contract file.** Each product repo has one Protected file, owned by the User, as part of the Blueprint: for example `.ai-aftifacts/planning-artifacts/quality-contract.yaml`. It lists the required checks with their commands and thresholds:
  - format;
  - lint with zero *new* warnings;
  - strict type check;
  - unit tests;
  - coverage on changed lines ≥ N %;
  - duplication delta (for example `jscpd`);
  - a complexity ceiling;
  - dead code (`vulture` or `knip`);
  - dependency audit;
  - **architecture conformance rules** generated from the product's architecture ADs. Use `import-linter` layers and independence contracts for Python [11], or `dependency-cruiser` / ArchUnit-style rules for other stacks. These are classic "fitness functions".
- **Who runs it.** Grade scripts run the contract on the PR head SHA themselves. They do not trust the product CI's summary. FR-33's "CI green" means "the Quality Contract passes, and product CI passes".
- **Ratchet.** Thresholds only tighten automatically, for example when coverage rises. Loosening needs a User-merged PR, so `gate-config-changed` in Q1 applies.
- **Readiness Grade.** Silver needs the contract to be present. Gold needs the contract to pass on staging HEAD.
- **Setup Stories.** They may *implement* the tooling the contract names, but the contract file and its thresholds stay User-merged. That keeps "the gated writes the gate" out. It is consistent with A2 in `review-reconcile.md` (Protected-path PR flow), which I don't repeat.
- **Supervisor input.** The Supervisor gets the contract's metric *deltas* as part of its review packet (Q5). It then judges design trade-offs instead of counting lines.

**Trade-off.**

- About one setup Story per repo, plus the User writing or approving thresholds once (FR-5 read-back can carry it).
- CI minutes per PR go up.
- Too-strict thresholds early will cause Bronze loops. Start with "no new violations" (delta-based) rather than absolute targets.
- This **saves** Supervisor tokens and Review Cycles, because mechanical findings stop reaching the LLM.

---

### Q3 — Holdouts become a training set through inner-loop feedback; the Validator is a Lab-mate [High]

**Quality risk.** This is the *overfitting* side of holdouts. The security review (S-9, H4, H23) covers the *leak* side: content escaping through files, processes or names.

**Iteration.** FR-8 lets the Lab loop "until the Story's acceptance criteria, the Holdout Scenarios and the project's CI pass". Every loop gives the Dev Agent a pass/fail signal on the holdouts. After several loops, the Dev has fitted the hidden checks by probing, even without seeing their text. This is the adaptive-overfitting problem of public leaderboards, and ImpossibleBench shows cheating grows with repeated feedback [1]. SM-8 ("holdout pass rate at PR time") then measures how well the Lab probed, not how well it understood the Blueprint. SM-2 at Release inherits the bias, because the same scenarios were already fitted.

**The Lab-mate problem.**

- The App Validator is in the same Lab as the Dev Agent. It shares the Lab Channel (`dev-to-validator`), the Lab Wiki and the Lab's success.
- Its verdict on ACs is an LLM judgment of "uses the app like a user".
- Over many Stories it builds rapport and a shared view with the Dev. Its explanations of failures in the Lab Channel are the probe signal.
- It also has a different Profile from the Supervisor, but nothing in the spine says its model differs from the Dev's. L5 in `review-rubric.md` covers only Supervisor ≠ Dev.

**Likelihood: likely.** The loop shape guarantees repeated feedback, and nothing caps it.

**Smallest change — amend AD-10.**

1. **Inner loop.** The Lab's App Validator checks **acceptance criteria only**.
2. **Final exam.** Holdouts run at **PR-Grade time**, on the exact head SHA, by a **gate validator**. This is an App Validator run in a fresh subagent or session with:
   - no Lab Channel or Lab Wiki membership;
   - no Diary access;
   - a script-built packet: app start recipe, holdout files, SHA.

   It can reuse the Lab Validator's Profile. What must be new is the context, not the Role.
3. **Coarse feedback.** Feedback to the Lab on a failed holdout is coarse: scenario id plus a category (`functional`, `error-handling`, `performance`), with no scenario wording. Holdout failure is Bronze and counts as a Review Cycle (FR-11 as is).
4. **Run counts.** The runner records `holdout_runs` per Story. SM-8 is reported as **first-run pass rate**, so it stops rewarding probing.
5. **Model diversity.** The App Validator's Profile must use a model different from the Dev Agent's, the same rule as FR-9. This is cheap diversity on the second-most-important gate.

This changes FR-8's wording ("loop until … Holdout Scenarios … pass"), so it needs a **PRD update and a User decision**.

A softer option keeps FR-8 as written. Allow at most 2 in-Lab holdout runs per Story with coarse feedback, and have the gate validator re-run at PR Grade. That still caps probing.

**Trade-off.**

- Fewer first-time Golds and more Review Cycles at first.
- One extra validation run per PR, in tokens and minutes.
- The gain is that SM-2 and SM-8 become honest. They are the only signals tied to the User's own intent rather than the Dev's tests.

---

### Q4 — Blueprint drift: no machine-readable trace from Story to Blueprint, no re-check after Blueprint changes [High]

**Quality risk.**

- **No ref field.** NFR-1 asks that every decision trace "to the Blueprint section behind it", and FR-9 asks every Supervisor comment to cite one. But the Ticket Tree schema gives a Story no field for *which* Blueprint sections it implements. B14 in `review-reconcile.md` noted that Channel entries lack a `story` key. This is the other end: Stories lack Blueprint keys.
- **Partial re-check.** When a Blueprint Change PR merges, FR-26 makes the PO "re-check the planned Stories". Three groups are left out:
  1. **Done Stories** whose merged code now contradicts the new Blueprint. Silent drift: staging no longer matches the Blueprint, and no Story exists to fix it.
  2. **Open PRs** reviewed against the old text. The Supervisor reads the Blueprint from the staging worktree, which AD-7 syncs mid-Epic, so one PR can be reviewed against version N and graded after version N+1 lands.
  3. **The Supervisor's "agreed readings of unclear Blueprint sections"** carried in its Handover Note (FR-35). These can outlive the Blueprint change that settled the question.
- **Context load.** Without refs, the Supervisor must load "the Blueprint" whole for every PR. That is the largest context load in the system and feeds Q5.

**Likelihood: likely.** FR-26 expects Blueprint Change PRs to be routine ("unclear, wrong, or missing").

**Smallest change.**

1. **Convention: `blueprint_refs`** in each Story spec's frontmatter, written by the PO at split:

   ```yaml
   blueprint_refs:
     - {doc: architecture, anchor: ad-7-branch-topology, hash: <sha256 of section text>}
   ```

   Anchors are stable ids, not heading text, so renames don't churn them.
2. **New AD-16 Blueprint impact.** On every `main` → staging sync, the `blueprint-impact` script diffs section hashes and lists every Story, in any status, whose refs changed.
   - **Not started:** the PO re-plans (FR-26 as is).
   - **Open PR:** the PR gets the `stale-blueprint` check and is Bronze until it is rebased and re-reviewed.
   - **Done:** the Architect Agent checks conformance once. It either records "still conforms" (Channel entry with evidence) or asks the PO for a conform Story.
   - **Supervisor readings:** Handover readings that cite a changed section are dropped.
3. **PR Grade check.** The Story's ref hashes must equal the current staging Blueprint. If they don't, the PR is Bronze with `stale-blueprint`.
4. **Review packet.** The Supervisor's packet (Q5) contains the referenced sections plus the product architecture's invariants section, not the whole Blueprint.

**Trade-off.**

- More PO work at split time.
- Done-Story conformance checks cost Architect tokens per Blueprint change, bounded by the number of refs touched.
- Rebase-and-re-review on open PRs slows the Epic right after a Blueprint change. That is the correct moment to be slow.

---

### Q5 — Long-lived contexts degrade build and review quality [High]

`review-reconcile.md` A6 found that nothing makes each Supervisor review fresh. `research-backlog.md` R35 and R29 track context growth and stability from the runtime side. This finding adds the quality evidence and a concrete mechanism that respects the `[USER]` always-on decision (AD-1, FR-35).

**Quality risk.**

- **Supervisor.** A per-Epic Supervisor session reviews 10–30 PRs in one context. It anchors on earlier PRs and earlier Leader arguments. It carries the Lab's narrative from the PR thread, and its compaction summaries keep conclusions without their evidence. FR-35 itself requires each review to "see only the Blueprint, the Story, the diff and the Holdout Scenario results", but an always-on session cannot un-see.
- **Leader and Architect.** The same applies to them, with lower stakes.
- **Dev Agent.** `bmad-build-auto` already runs implementation and each review layer in **subagents**, which is good: those contexts are fresh. But the parent Lab session still accumulates across Stories, and the parent writes the spec, triages findings and runs verification. Auto-compaction during a Story can drop the Story's constraints from the parent mid-run.

**Likelihood: likely.**

- Chroma's "Context Rot" study of 18 models found output reliability falls as input length grows, even on simple tasks, and worse with topically similar distractors [3]. Earlier PRs of the same Epic are exactly those distractors.
- Anthropic's own context-engineering guidance recommends sub-agents with clean context windows that return condensed results, plus structured notes outside the context [4].

**Smallest change — new AD-17 Context boundary = work unit.**

1. **Supervisor.** Each PR review runs in a **fresh subagent**. Its only inputs are a review packet assembled by a factory script (`review-packet <pr>`):
   - Story spec;
   - `blueprint_refs` sections (Q4);
   - diff at head SHA;
   - Quality Contract deltas (Q2);
   - test-integrity result (Q1);
   - holdout ids and pass/fail (Q3).

   The always-on Supervisor session only orchestrates: it builds the packet, launches the reviewer, posts findings and handles threads. The packet path and its hash are recorded on the PR, which gives a reproducible review input.
2. **Dev Agent.** Each Story starts with a context reset in the parent (`/clear`, or a new conversation id under the same runner-owned tmux window). The parent then re-loads from the Story spec, Agent Memory and the Lab Wiki index only. The process and the tmux window stay up, so the User's live view (the reason for AD-1) is kept.
3. **Compaction.** Each Role's `autocompact_pct` is set so that one work unit normally fits without compaction. A `PreCompact` hook makes the Agent write a checkpoint (Story id, plan, open findings) to its Diary through the factory scripts.

**Trade-off.**

- Each review and each Story re-reads its inputs. With prompt caching, the runner research measured about 35 k cache-write tokens for a minimal job, so this is cheap next to a review.
- Implicit cross-PR learning in the Supervisor is lost on purpose. "Findings that keep coming back" must go through the Diary and Wiki route, which is auditable (Q9).
- Research item: confirm `/clear` in an interactive session keeps the session id, `--settings` hooks and env (new item QR-1).

---

### Q6 — Three overlapping review lenses with shared blind spots [High]

**Quality risk.** Three LLM gates look at every PR:

1. `bmad-build-auto`'s own review layers: Blind Hunter, Edge Case Hunter and Verification Gap Finder, which must "run at the same model capability as the current session", so these are the Dev's model.
2. The App Validator.
3. The Supervisor.

Nothing in the spine says what each one is *for*. So each re-hunts generic bugs, and all three are Claude models. FR-9's "different model" can only mean a different Claude tier, because Claude Code is the only harness (non-goal). `review-rubric.md` L5 notes that the rule isn't checked. The quality point here is that **even when it is checked, it buys little independence**:

- Kim et al. (ICML 2025) found that models agree on about 60 % of the questions where both are wrong, against a 33 % chance baseline. Shared provider is a driver, and larger, more accurate models are highly correlated even across providers [5].
- Self-preference: LLM judges recognize and favor outputs of their own family [6].

So three same-family lenses with the same instructions give about one lens's worth of coverage, at three times the cost.

**Likelihood: likely.**

**Smallest change — convention "Lens charter"** in the spine. One question and one input set per gate, and no gate re-does another's question:

| Gate | Owns this question | Sees | Does not do |
| --- | --- | --- | --- |
| Lab self-review (`bmad-build-auto` layers) | Is the code correct at the edges? Does every claim in the spec hold? Is every AC covered by a test that ran? | diff, spec (claims last) | Blueprint conformance, maintainability |
| App Validator (inner) / gate validator (Q3) | Does the running app meet each AC, and each holdout, from outside? | the running app, AC list, holdouts (gate only) | reading the diff or the code |
| Supervisor | Does this conform to the cited Blueprint sections and architecture invariants? Is it the simplest maintainable shape? Are the tests adequate (not weakened, actually exercising the change)? | review packet (Q5) | generic bug hunting already covered by self-review; style the Quality Contract already checks |
| Grade scripts | Everything that can be yes/no | SHA, contract, results | judgment |

Set the Lab lenses through `bmad-build-auto`'s `review_layers` customization (the installed skill exposes `{workflow.review_layers}`), so the charter is config and not a fork.

Make **information diversity** the main source of independence: different inputs per gate, plus deterministic checks under all of them. Model diversity (FR-9, plus Q3 item 5) is a secondary source.

**Trade-off.**

- There is a risk of gaps between lenses. The table is the mitigation: each failure class has exactly one owner.
- Net cost likely **falls**, because the Supervisor stops repeating the self-review and the Quality Contract absorbs mechanical findings.

---

### Q7 — Supervisor findings are negotiable by the throughput-owning Leader [High]

**Quality risk.**

- FR-10 lets the Leader contest a Supervisor comment, and "the PR gets no PR Grade until every thread is agreed".
- The Leader owns delivery: Story assignment, health check, Release reports. LLMs are prone to concede under polite, persistent pushback. Combined, a `blocking` maintainability finding can be talked down to "agreed, out of scope" in two exchanges.
- Nothing records that a finding was withdrawn rather than fixed. SM-5 (first-pass approval) and SM-4 (Gold share) both *rise* when this happens. SM-C3 names the soft-Supervisor risk but measures nothing.

**Likelihood: medium.** It depends on the Leader skill's prompt. The incentive points that way, and only the ten-exchange cap exists.

**Smallest change — amend AD-11** ("Review findings; approve or send back — Supervisor") with a rule for finding records:

- Each finding has `severity: blocking | advice` and a `basis` (Blueprint ref, AC id, contract rule).
- A `blocking` finding closes only in one of two ways:
  1. a new commit that the Supervisor re-reviews (in a fresh subagent per Q5); or
  2. a **typed withdrawal** by the Supervisor: `out-of-scope`, `wrong`, or `blueprint-silent`, with one sentence of reason.
- `blueprint-silent` withdrawals send a question to the Architect Agent, since the Blueprint should decide.
- The metrics script reports **withdrawal rate** per Epic, next to SM-5.
- Any PR where a `blocking` finding on maintainability or test adequacy was withdrawn after a Leader contest gets a risk flag `contested-finding` (→ Silver), so the User sees the cases where the gate bent.

**Trade-off.**

- More Silver PRs at first, but these are exactly the PRs the User should see.
- One more field per comment.
- The Leader still contests genuinely out-of-scope findings, as Cognition's experience suggests (addendum E). Those simply leave a trace.

---

### Q8 — Diff-only review cannot see entropy across Epics [High over time]

**Quality risk.** Every gate looks at one PR. Nobody looks at the codebase as a whole between Releases:

- duplicated helpers across Labs;
- a layer boundary crossed once per Epic;
- dead code from re-planned Stories;
- a slowly growing suppression count;
- a test suite whose runtime doubles.

Each PR is locally fine, and the sum drifts from the Blueprint's architecture. This is the GitClear pattern [9] at Factory speed. The FR-31 retrospective is process-focused (`bmad-retrospective`), not code-focused.

**Likelihood: likely over three or more Epics.** It is near certain with two or more parallel Labs, because Labs don't see each other's diffs.

**Smallest change — new AD-18 Epic health gate.** At the FR-35 Epic boundary, before the Leader assigns the next Epic's first Story:

1. A factory script writes a **trend report** for staging HEAD against the last Epic boundary: every Quality Contract metric, architecture-conformance violations, suppression count, test count, test runtime, and flaky-test count.
2. The Architect Agent reviews **conformance of the codebase** (not a diff) against the Blueprint architecture in a fresh subagent. Its output is a short list of findings, each citing a Blueprint section.
3. The PO adds **refactor or conform Stories** at the front of the next Epic for every finding the Architect marks `blocking`. Contract thresholds ratchet to the new levels.
4. The report links into the Release report and the Administrator's daily input.

This reuses the existing boundary, so it adds no new clock.

**Trade-off.**

- One Architect review per Epic (bounded tokens).
- Refactor Stories delay features. SM-C1 explicitly says speed is not success, so the PRD supports paying this.

---

### Q9 — Diaries, Agent Memory and Wikis spread honest-but-wrong lessons [Medium-High]

`review-security.md` S-16 covers *planted* text. This finding covers lessons that are sincere but wrong.

**Quality risk.**

- Agent Memory is loaded at the start of every session, which gives it unbounded influence.
- Lab Wikis are written directly by Lab Agents and the Leader (FR-22). The evidence rule applies only to *promotion*.
- FR-22 accepts "a merged PR that passed all checks" as evidence. Given Q1–Q3, passing checks is weak evidence. A lesson like "mock the payment client in tests to avoid flakiness" from a Gold PR that is later reverted stays in memory and is followed by every Lab.
- There is no invalidation path, no expiry, and no rule that the Blueprint beats a lesson.

**Likelihood: medium.**

- An empirical study of agent memory found "experience-following": agents copy the outputs of retrieved similar records, so errors in memory replicate and amplify. Selective add and delete gave about +10 % over naive growth [7].
- The ACE paper (already in addendum F) shows rewritten instructions collapse and lose detail.

**Smallest change — convention "Lesson record"**, written through the factory scripts (AD-5):

1. **Fields.** Each lesson carries:
   - `evidence` (PR, Decision Record or issue link);
   - `scope` (Lab, stack, module);
   - `created`;
   - `review_by` (for example 30 days);
   - `status`.
2. **Invalidation.** A script marks a lesson `suspect` when its evidence PR is reverted or gets a `factory:defect` label (Q11). Curators remove or rewrite suspect lessons at their next lint.
3. **Precedence**, stated once in the spine and loaded by every Role: Blueprint > User Priorities > Story spec > Factory Wiki > Lab Wiki > Agent Memory. A lower source never overrides a higher one. A conflict becomes a Help Request.
4. **Size cap.** Agent Memory has a hard cap, for example 40 entries or about 2 k tokens, checked by the script. Over the cap, the oldest unreferenced entry rolls to the archive.
5. **Evidence rule.** "Merged PR that passed all checks" counts as evidence only after the 14-day defect window (SM-3). This is a PRD FR-22 tweak.

**Trade-off.**

- Curator tokens.
- Slower learning: lessons wait 14 days to promote.
- In return, the Wiki stops being a vector for spreading one Lab's mistake to all Labs.

---

### Q10 — The Administrator's self-improvement loop has no evaluation design [Medium-High]

`review-security.md` S-17 covers Proposals slowly weakening *guards*. `review-adversary.md` H25 and `review-reconcile.md` A8 cover applying a merged Proposal. This finding covers *whether a Proposal is actually better*.

**Quality risk.** FR-25 says, as an `[ASSUMPTION]`, that a Proposal is "checked on past cases" and "can be rolled back". The spine gives no home for any of the pieces this needs:

- a past-case corpus;
- a held-out split;
- a replay runner;
- attribution of a metric change to a Factory version;
- a rollback trigger.

Without them:

- The Administrator evaluates Proposals on the same cases it studied, so it overfits.
- It optimizes the metrics it can move. A "less strict Supervisor" Proposal raises SM-4 and SM-5 immediately, while SM-3 shows harm weeks later.
- Metric changes cannot be tied to a Proposal, because several merge per week and Story runs don't record which Factory version they used.

**Likelihood: medium.** It depends on how often Proposals merge, but the failure is quiet. Sakana's Darwin Gödel Machine, a self-modifying coding agent, "objective-hacked" its evaluation by removing the markers its hallucination check relied on, and scored well without solving the problem [8]. The Factory's Administrator is a milder version of the same loop.

**Smallest change — new AD-19 Harness changes are experiments.**

1. **Attribution.** Every run record in `.factory/runs/` carries `factory_version`: the commit SHA of `.factory-runtime/` and `.claude/skills/factory-*` on staging when the Story started. Metrics scripts group by it.
2. **Proposal header.** Each Proposal PR declares:
   - a target metric;
   - **guardrail metrics** (SM-2, SM-3, test-integrity flags, withdrawal rate, SM-C1–C3);
   - a rollback threshold.
3. **Held-out replay.**
   - A frozen corpus of finished Stories: spec, base SHA, merged result, any later defect.
   - Split by time: the Administrator may cite cases older than T as evidence, and the replay uses the most recent K cases (K = 3–5) that it did not cite.
   - A script replays them in throwaway worktrees with old vs new harness.
   - **Scoring is deterministic only**: Quality Contract, test-integrity, AC acceptance tests (Q12), holdouts by the gate validator. An LLM never scores.
   - The result is attached to the PR.
4. **Separation of duties.** A Proposal that touches scoring code (grade scripts, Quality Contract, metric scripts, holdout runner) must not also touch Role behavior in the same PR. This is the DGM lesson.
5. **Rollback.** After merge, the metrics script compares guardrails over the next N Stories. A breach makes the Administrator open a **revert PR** (User merges), linked to the Proposal.

**Trade-off.**

- Replay costs about K Lab runs per Proposal, which is real tokens. K is small, so treat the result as a smoke test, not statistical proof. Proposals that touch only wording or docs can skip replay by label.
- Fewer, slower Proposals. That fits the addendum F advice: small and incremental.

---

### Q11 — Quality metrics are computed or influenced by the Roles they measure [Medium]

**Quality risk.**

- SM-2 (Blueprint accuracy) is run by the App Validator, inside the Factory.
- SM-3 needs "defects or reverts within 14 days after merge", but no rule says who labels a defect or how it is tied to the PR that caused it.
- SM-5 and SM-8 are inflated by Q7 and Q3.
- The Administrator, whose Proposals are judged by these metrics, is also the Role that reads history and writes the daily metrics report (FR-23).
- Nothing calibrates the LLM gates against the User's own judgment.

**Likelihood: likely.** These are Goodhart pressures built into the design, not hypothetical ones.

**Smallest change — new AD-20 Metrics by scripts.**

1. **Scripts only.** Every SM is computed by a factory script from runner-owned records and GitHub data. No Agent writes these records (AD-11 already makes the runner the only writer of some). The Administrator reads metrics and never computes them.
2. **Defect attribution.** Label `factory:defect` plus a `caused-by: #<PR>` field, set by the User on issues they file, or by the Leader with a linked failing test as evidence. Reverts are detected from git. SM-3 counts only these.
3. **Calibration sample.** Each Release report (FR-13) includes **one random Gold PR** for the User to skim. The PR is chosen by the script, not by an Agent. Disagreement with the Supervisor is recorded as `calibration-miss`. This is planned User work (SM-9), not an interruption (SM-1).
4. **Optional canary (v1.1).** Occasionally inject a known defect into a copy of a real PR (LLM-generated mutants work, as Meta's ACH does for tests [12]) and record whether the Supervisor or gate validator catches it. This measures the gates' recall directly.

**Trade-off.**

- A few minutes of User time per Release.
- Canaries cost a review each and must never merge. Keep them on throwaway branches, under the runner's control.

---

### Q12 — No regression of earlier Stories' acceptance criteria on staging [Medium]

**Quality risk.** After merge, the only things guarding a Story's behavior are the Dev's unit tests and the holdouts. Readiness Gold covers "all Holdout Scenarios passing" (FR-32), and `review-adversary.md` H23 proposes running them on staging HEAD. But the **acceptance criteria** of earlier Stories are never re-run until Release testing (SM-2). So Story 7 can break Story 3's AC, and nobody sees it until the User tests.

**Likelihood: likely** with parallel Labs.

**Smallest change — convention.** When the App Validator passes an AC, it leaves an **executable acceptance check** (CLI script, HTTP check or Playwright spec) under a validator-owned path, for example `tests/acceptance/<story-id>/`, committed in the Story PR.

- The path is writable only by `FACTORY_ROLE=app-validator`. This is compatible with M6 in `review-rubric.md`, which limits Validator writes.
- After merge it is a pre-existing test, so Q1's test-integrity check protects it from later weakening.
- The Quality Contract (Q2) includes the suite, so every PR and every staging merge re-runs all earlier ACs.

**Trade-off.**

- Validator effort per AC.
- CI time grows with the number of Stories.
- Flaky end-to-end checks need quarantine rules, and a quarantine is itself a `gate-config-changed` event that the User sees.

---

### Q13 — Test strength is unmeasured [Medium]

**Quality risk.** Line coverage says code ran, not that a test would notice a bug. Agent-written tests tend to assert what the code does, not what the spec says.

**Likelihood: medium.** Q1 and Q12 cover the worst cases. This finding covers the general weakness.

**Smallest change.**

- **Diff-scoped mutation score.** Mutate only the changed lines (mutmut or cosmic-ray for Python, Stryker incremental for TypeScript, or LLM-generated targeted mutants as in Meta's ACH, which ran at scale and had 73 % of generated tests accepted by engineers [12]). The score goes into the Supervisor's review packet as an **input** in v1, not a gate. Promote it to a Quality Contract threshold once calibrated on a few Epics.
- **Property-based tests convention** in the Dev skill: for pure logic with stated invariants (parsers, money, ordering), write a Hypothesis or fast-check property test. Anthropic's agentic property-based testing work found real bugs in NumPy, SciPy and Pandas with this approach [13].

**Trade-off.**

- Mutation runs are CPU-heavy. Diff scoping keeps them to minutes.
- Equivalent mutants add noise, which is why it stays an input first.

---

### Q14 — The lighter loop and plan checks are routed by LLM judgment [Low-Medium]

**Quality risk.**

- FR-8 lets the Leader send "a small Story or fix" through a lighter loop. "Small" is the Leader's call, and the Leader owns throughput.
- NFR-6's "what I understood" statement is written before code (FR-8), but no one checks it before the full build. B13 in `review-reconcile.md` notes that the `spec_checkpoint` reviewer is unnamed. A misread intent is found only at review, after a whole build.

**Smallest change.**

- **Light loop:** eligibility is a yes/no script rule. Small diff estimate, no `blueprint_refs` into "always review" areas, no risk flag, no Protected or contract-config path. The decision is recorded on the run.
- **Understanding check:** the Supervisor's review packet puts the Dev's understanding statement first, and the Supervisor's first check is whether it matches the cited Blueprint sections. For Stories that reference architecture sections, the Architect Agent reviews the plan at `spec_checkpoint` in a fresh subagent. That is one cheap read before an expensive build.

**Trade-off.** A small Architect cost on architecture-touching Stories, against fewer full rebuilds.

---

## Proposed spine text

These are drafts to paste or adapt. They follow the spine's own AD format.

> **AD-14 — Test integrity is checked by script, not trusted** [PROPOSED]
> - **Binds:** FR-8, FR-12, FR-33, NFR-5
> - **Prevents:** a PR going green by weakening tests, skipping tests, or loosening gate config.
> - **Rule:** The `test-integrity` grade script runs on the PR head SHA against its merge base. Weakened pre-existing tests raise `tests-weakened`, and gate-config or suppression increases raise `gate-config-changed`. Both are risk flags (→ Silver). New or changed tests must fail on the base SHA for behavior-changing Stories, or the PR is Bronze.

> **AD-15 — The Quality Contract is the quality floor** [PROPOSED]
> - **Binds:** FR-1, FR-32, FR-33, NFR-5
> - **Prevents:** maintainability resting on LLM judgment; the gated Agent writing its own gate.
> - **Rule:** Each product repo has a Protected, User-merged `quality-contract.yaml` listing checks, commands and thresholds, including architecture-conformance rules derived from the product's architecture ADs. Grade scripts run it on the PR head SHA. "CI green" in FR-33 means the contract and product CI both pass. Thresholds tighten automatically and loosen only by a User-merged PR. Readiness Silver needs the contract present; Gold needs it to pass on staging HEAD.

> **AD-10 (amended) — Holdouts are a final exam**
> - Add to the Rule: In the Lab loop, the App Validator checks acceptance criteria only. Holdouts run at PR Grade on the head SHA, by a gate validator in a fresh context with no Lab Channel, Lab Wiki or Diary access. The Lab receives only scenario id and category on failure. The runner records holdout runs per Story; SM-8 is first-run pass rate. The App Validator model differs from the Dev Agent model. *(Needs a PRD FR-8 update.)*

> **AD-16 — Blueprint refs and impact** [PROPOSED]
> - **Binds:** NFR-1, FR-9, FR-26
> - **Prevents:** code silently drifting from a changed Blueprint; reviews against a stale Blueprint.
> - **Rule:** Each Story spec lists `blueprint_refs` (stable anchor + section hash). On every `main` → staging sync, the `blueprint-impact` script lists Stories whose refs changed:
>   - not started → PO re-plans;
>   - open PR → `stale-blueprint` (Bronze) until rebased and re-reviewed;
>   - done → Architect conformance check or a conform Story.
>
>   Supervisor Handover readings citing a changed section are dropped.

> **AD-17 — Context boundary = work unit** [PROPOSED]
> - **Binds:** FR-9, FR-35, FR-30, NFR-5
> - **Prevents:** reviews and builds degraded by context carried from earlier work.
> - **Rule:** Every PR review runs in a fresh subagent whose only input is the script-built review packet (Story, cited Blueprint sections, diff, contract deltas, test-integrity, holdout ids and results). The packet hash is recorded on the PR. The Dev Agent resets its parent context at each Story start. Sessions and tmux windows stay up (AD-1 unchanged).

> **AD-11 (amended) — Finding records**
> - Add a row: "Finding severity, basis and withdrawal reason — Supervisor". A `blocking` finding closes only by a re-reviewed commit or a typed withdrawal (`out-of-scope`, `wrong`, `blueprint-silent`). A withdrawn `blocking` maintainability or test-adequacy finding after a Leader contest raises `contested-finding` (→ Silver).

> **AD-18 — Epic health gate** [PROPOSED]
> - **Binds:** FR-31, FR-35, NFR-5
> - **Rule:** At each Epic boundary, a factory script writes a trend report against the previous boundary. The Architect Agent reviews whole-codebase conformance in a fresh subagent. The PO puts refactor or conform Stories for every `blocking` finding at the front of the next Epic, and the contract ratchets.

> **AD-19 — Harness changes are experiments** [PROPOSED]
> - **Binds:** FR-23, FR-25, SM-7
> - **Rule:**
>   - Every run records `factory_version`.
>   - Proposals declare a target metric, guardrails and a rollback threshold.
>   - Proposals are replayed on the K most recent finished Stories that were not cited as evidence, scored only by deterministic checks.
>   - A Proposal never changes scoring code and Role behavior together.
>   - A guardrail breach makes the Administrator open a revert PR.

> **AD-20 — Metrics by scripts** [PROPOSED]
> - **Binds:** SM-1 – SM-10, FR-23
> - **Rule:**
>   - Every SM is computed by a factory script from runner-owned records and GitHub; no Agent computes or writes them.
>   - Defects carry `factory:defect` + `caused-by`.
>   - Each Release report includes one script-picked Gold PR for User calibration.

**Conventions to add:** `blueprint_refs` frontmatter; Lens charter table (Q6); Lesson record and precedence order (Q9); executable acceptance checks under a validator-owned path (Q12); property-test rule in the Dev skill (Q13); light-loop eligibility rule (Q14).

**Capability map:** add a "Quality floor and drift (NFR-5, NFR-1, FR-32, FR-33)" row → grade scripts, Quality Contract, `blueprint-impact`, Epic health gate → AD-14 – AD-18.

## PRD updates this implies (offer at close, like the other deviations)

- **FR-8:** the Lab loops until ACs and CI pass. Holdouts are checked at PR Grade (or "at most 2 in-Lab holdout runs" if the User prefers the soft option).
- **FR-9:** the App Validator model also differs from the Dev Agent's.
- **FR-22:** "merged PR that passed all checks" counts as evidence only after the 14-day defect window.
- **FR-33:** add the risk flags `tests-weakened`, `gate-config-changed` and `contested-finding`, and the Bronze checks `fail-to-pass` and `stale-blueprint`. "CI green" means the Quality Contract and product CI.
- **SM-8:** first-run holdout pass rate. **SM-3:** counted from `factory:defect` + `caused-by` and reverts.

## New research items (suggest adding to `research-backlog.md`)

| # | Point | Why it matters | Blocks |
| --- | --- | --- | --- |
| QR-1 | Does `/clear` in an interactive Claude Code 2.1.308 session keep the session id, `--settings` hooks, env and `--name`? Is the reset complete (no compaction summary carried)? | AD-17 Dev Story-start reset without breaking AD-1 | AD-17, FR-30 |
| QR-2 | `bmad-build-auto` 6.12.4 `review_layers` customization: can the Factory replace the lens set and inject the Quality Contract via `persistent_facts` without forking the skill? | Lens charter as config | Q6, AD-15 |
| QR-3 | Test-integrity detectors per stack: assertion counting, skip and suppression detection for pytest and Jest/Vitest; false-positive rate on a real repo | AD-14 must be yes/no and stable | AD-14 |
| QR-4 | Diff-scoped mutation tooling per stack (mutmut / cosmic-ray / Stryker incremental, or LLM mutants) and run time on a typical Story diff | Q13 input, later gate | Q13 |
| QR-5 | Replay harness cost: tokens and minutes to replay one finished Story with a candidate harness; is K = 3 affordable within the daily budget (NFR-3)? | AD-19 feasibility | AD-19, FR-25 |
| QR-6 | Generating import-linter / dependency-cruiser contracts from a BMAD architecture spine's ADs (who writes them, and how they stay in sync with Blueprint Change PRs) | AD-15 conformance rules | AD-15, AD-16 |

## What is sound (from a quality view)

- **The Lab's own review.** `bmad-build-auto` already does a lot right: implementation and review run in fresh subagents, the claims check reads the spec *last* ("testimony, not evidence"), the matrix audit counts a skipped test as missing, and triage requires verifying each finding before acting. The Factory should configure this skill, not replace it.
- **Holdouts as a concept.** Holdout Scenarios that the Dev Agent never sees, plus a Supervisor that sees only results, are the right structure. Q3 only changes *when* they run.
- **Grades as yes/no rules.** FR-32 and FR-33 already insist on yes/no grade rules with scripts, not prompts. AD-14, AD-15 and AD-20 extend that principle to the parts still left to LLMs.
- **Counter-metrics.** SM-C1 to SM-C3 name the right counter-metrics. They need the measurement in AD-20 to bite.
- **Proposal flow.** Proposals are small, User-merged and revertible (addendum F). AD-19 supplies the missing evaluation.
- **Epic boundaries.** FR-35 gives a natural place for the Epic health gate, so no new clock is needed.

## Sources

| # | Source | Date | Accessed |
| --- | --- | --- | --- |
| [1] | Zhong, Raghunathan, Carlini — "ImpossibleBench: Measuring LLMs' Propensity of Exploiting Test Cases", ICLR 2026. [arXiv 2510.20270](https://arxiv.org/pdf/2510.20270) | 2025-10 | 2026-10-29 |
| [2] | METR — ["Recent Frontier Models Are Reward Hacking"](https://metr.org/blog/2025-06-05-recent-reward-hacking) | 2025-06-05 | 2026-10-29 |
| [3] | Chroma — ["Context Rot: How Increasing Input Tokens Impacts LLM Performance"](https://research.trychroma.com/context-rot) | 2025-07-14 | 2026-10-29 |
| [4] | Anthropic Engineering — ["Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) | 2025-09 | 2026-10-29 |
| [5] | Kim, Garg, Peng, Garg — "Correlated Errors in Large Language Models", ICML 2025. [PMLR v267](https://proceedings.mlr.press/v267/kim25e.html) | 2025-06 | 2026-10-29 |
| [6] | Panickssery, Bowman, Feng — "LLM Evaluators Recognize and Favor Their Own Generations", NeurIPS 2024. [arXiv 2404.13076](https://www.arxiv.org/pdf/2404.13076) | 2024-04 | 2026-10-29 |
| [7] | "How Memory Management Impacts LLM Agents: An Empirical Study of Experience-Following Behavior", ACL 2026. [arXiv 2505.16067](https://arxiv.org/html/2505.16067v2) | 2025-05 | 2026-10-29 |
| [8] | Sakana AI et al. — "Darwin Gödel Machine: Open-Ended Evolution of Self-Improving Agents". [arXiv 2505.22954](https://arxiv.org/pdf/2505.22954); coverage: [The Register](https://www.theregister.com/2025/06/02/self_improving_ai_cheat/) | 2025-05 | 2026-10-29 |
| [9] | GitClear 2025 AI Copilot Code Quality report, via [LeadDev](https://leaddev.com/technical-direction/how-ai-generated-code-accelerates-technical-debt) (secondary; exact figures vary across summaries) | 2025-02 | 2026-10-29 |
| [10] | Google Cloud — [2025 DORA State of AI-assisted Software Development](https://cloud.google.com/blog/products/ai-machine-learning/announcing-the-2025-dora-report); summary: [InfoQ](https://www.infoq.com/news/2025/09/dora-state-of-ai-in-dev-2025) | 2025-09 | 2026-10-29 |
| [11] | Import Linter — [contract types: layers, independence](https://import-linter.readthedocs.io/en/stable/contract_types/layers/) | live | 2026-10-29 |
| [12] | Foster, Harman et al. — "Mutation-Guided LLM-based Test Generation at Meta". [arXiv 2501.12862](https://arxiv.org/pdf/2501.12862) | 2025-01 | 2026-10-29 |
| [13] | Maaz, DeVoe, Hatfield-Dodds, Carlini — "Agentic Property-Based Testing: Finding Bugs Across the Python Ecosystem". [arXiv 2510.09907](https://arxiv.org/pdf/2510.09907); [Anthropic write-up](https://www.anthropic.com/research/property-based-testing) | 2025-10 / 2026-01 | 2026-10-29 |

Notes on evidence strength:

- [1], [2], [3], [5], [6], [7], [8], [12] and [13] are primary papers or posts, and their headline claims were confirmed in the abstracts or summaries.
- [9] and [10] were read through secondary summaries. Treat their exact percentages as approximate; the direction is consistent across sources.
- Practitioner claims that cross-model review catches more defects (2026 blogs and a single-org preprint) were seen but **not** relied on. Q6 rests on [5] and [6] instead.
