---
title: 'technical research: BMAD 6.12.4 build, plan and retro flows inside the Factory (R6, R22, R35, R39, R56, R57, R58)'
type: 'technical'
topic: 'How bmad-build-auto, bmad-sprint-planning, bmad-retrospective and github-sync behave when the Factory runs them unattended in mixed quick and project flows'
decision: 'Close R6, R22, R35, R39, R56, R57, R58 in research-backlog.md and amend AD-1, AD-6, AD-9, AD-11, AD-21, AD-23'
source: 'code reading of the installed BMAD 6.12.4 skills and _bmad/scripts, plus script runs on copies in a scratch folder (no claude sessions)'
status: complete
created: '2026-10-30'
updated: '2026-10-30'
---

# BMAD flows inside the Factory

**Scope.** BMAD 6.12.4 as installed in this repo (`_bmad/_config/manifest.yaml:2`). Skills read end to end: `bmad-build-auto`, `bmad-build` (for contrast), `bmad-sprint-planning`, `bmad-retrospective`, `github-sync`. Scripts read: `render_skill.py`, `config_utils.py`, `resolve_customization.py`, `sprint_plan.py`, `sprint_status.py`, `git_evidence.py`, `parse-artifacts.py`.

**Method.** Code reading with file:line evidence. Claims marked **[tested]** were proven by running the real BMAD scripts on copies in a scratch folder. No `claude` session was run. Nothing in the repo was changed.

Paths below are short forms:

- `BA/` = `.claude/skills/bmad-build-auto/`
- `SP/` = `.claude/skills/bmad-sprint-planning/`
- `RE/` = `.claude/skills/bmad-retrospective/`
- `GS/` = `.claude/skills/github-sync/`
- `SC/` = `_bmad/scripts/`

## Short summary

- **`bmad-build-auto` writes status only into the story spec frontmatter.** It never touches `sprint-status.yaml` or `stories.yaml`. Only interactive `bmad-build` syncs `sprint-status.yaml`.
- **It ends a good run with `status: done` and a local commit.** A `_bmad/custom/bmad-build-auto.toml` with an `on_complete` hook can flip that to `in-review` in one more commit. The same file can turn off the `blind-hunter` and `intent-alignment` review layers. **[tested]** with the real renderer.
- **The epic context staleness rule is file time.** It is judged by the model, not by a script. In a fresh worktree, git writes `implementation-artifacts/` before `planning-artifacts/`, so the epic context is always older. **[tested]** 3 of 3 fresh worktrees saw it as stale. One `touch` after `git worktree add` fixes it. **[tested]**
- **A recompile inside a Lab dirties the tree.** Step 1 then requires a clean tree. The run likely halts `blocked`, or the file leaks into the Story PR.
- **The skill is built for one run per session.** It keeps run state in the conversation. It also needs `{project-root}` and the working directory to be the Story worktree. One session across many Story worktrees fights both.
- **`factory-plan.yaml` is ignored** by every script that reads the folder. **[tested]**
- **`github-sync` does not read BMAD 6.12.4 story files at all.** Its scanner found 0 stories in both flows. **[tested]** It also writes into story files on push and pull.
- **The retrospective supports both flows, but only with an explicit target.** Stories mode writes only `RETROSPECTIVE.md` in the spec folder. Sprint mode also writes `sprint-status.yaml`. A retro write and a Plan PR both rewrite `last_updated`, so they conflict in git. **[tested]**

---

## R6 — `bmad-build-auto` unattended: inputs, exits, status, detection

**Question.** How does it pick the story? What are its exit signals? Where does it write status? How can a runner tell `built` from `blocked`?

### Evidence

**Inputs: three dispatch shapes.**

1. **Spec file path.** If the prompt points to a spec with a known `status`, the run jumps by status: `draft` goes to plan, `ready-for-dev` or `in-progress` goes to implement, `in-review` goes to review, `blocked` halts, `done` starts a follow-up review pass (`BA/step-01-clarify-and-route.md:20-25`).
2. **Folder + id (quick flow).** The prompt gives a spec folder and a story id (`BA/step-01-clarify-and-route.md:27`).
   - It reads only that entry's `title` and `description` from `stories.yaml`. It never reads `invoke_dev_with` or the checkpoint fields (`:29`).
   - Any extra prompt text is planning context, not a second intent (`:27`).
   - It finds an existing spec by id prefix, `stories/<id>-*.md`, so a re-dispatch resumes by status (`:31-36`).
   - It never moves to another id (`:39`).
3. **Free intent, including an epic story id (project flow).** The prompt is the intent. The model decides by reasoning, not by regex, whether it is an epic story (`:41`, `:49`). Details are under R57.

**Halt after planning.** The phrase `Halt after planning.` stops at `ready-for-dev` (`BA/step-02-plan.md:22`). This fits a Factory spec checkpoint.

**Exit signals.** Every exit is a HALT with a final status (`BA/workflow.md:7-43`).

- `done`: written in Finalize, after a local commit and a clean-tree check (`BA/step-04-review.md:109-116`). It does not push (`:113`).
- `blocked`: about 25 named blocking conditions. Examples are `no stories.yaml found`, `story id not found in stories.yaml`, `ambiguous story file match`, `story already blocked`, `unclear intent`, `context compilation verification failed`, `missing previous-story continuity decision`, `version-control metadata not writable`, `intent gap`, `spec failed ready-for-development standard`, `implementation verification failed`, `matrix test audit failed`, `review repair loop exceeded 5 iterations (non-convergence)`, `patch verification failed`, `finalization left repository dirty`, `no subagents` and `no active review layers`. They are in `BA/step-01…step-04` and `BA/workflow.md:53`.
- `ready-for-dev`: only with `Halt after planning.`
- `{workflow.on_complete}` runs last, after the write-back (`BA/workflow.md:45-49`).

**Where status lands.**

- The story spec frontmatter `status`. It moves `draft` → `ready-for-dev` (`BA/step-02-plan.md:22`) → `in-progress` (`BA/step-03-implement.md:24`) → `in-review` (`BA/step-04-review.md:11`) → `done` (`:111`).
- On a HALT, the run also appends details under `## Auto Run Result` (`BA/workflow.md:16`, `:31`).
- **Folder + id:** a halt always writes to `stories/<id>-<slug>.md`, or to `<id>-unresolved.md` or `<id>-ambiguous.md` (`BA/workflow.md:11-29`).
- **Other dispatches:** a halt before the spec exists writes `implementation-artifacts/bmad-build-auto-result-<slug-or-timestamp>.md` (`BA/workflow.md:32`). That is an untracked file outside the Story's own spec.
- An `intent gap` in review also saves a patch file in `implementation-artifacts` (`BA/step-04-review.md:71`).
- **The skill never writes `sprint-status.yaml` or `stories.yaml`.** `grep` finds `sprint-status` only in `bmad-build`, which syncs `in-progress` and `review` (`.claude/skills/bmad-build/step-03-implement.md:27`, `step-05-present.md:17`, `sync-sprint-status.md:1`). `bmad-build-auto` has no such step.

**Extra machine-readable fields.** The frontmatter also carries:

- `baseline_revision` (`BA/step-03-implement.md:20`);
- `review_loop_iteration`;
- `followup_review_recommended` (`BA/step-04-review.md:107`);
- `warnings` such as `oversized` or `multiple-goals` (`BA/step-02-plan.md:15`);
- `deferred`, a list of findings left for later (`BA/step-04-review.md:84`).

**No process exit code.** In an interactive session the run just ends its turn. Subagents must run in the foreground. The only allowed way to end a turn is HALT (`BA/workflow.md:55`).

### Verdict: answered

The runner can detect the result without any parsing of model text:

| Signal | `built` (good run) | `blocked` |
| --- | --- | --- |
| Spec frontmatter `status` | `done` (stock) or `in-review` (with the R39 override) | `blocked` |
| Git in the Story worktree | HEAD is past `baseline_revision`, tree clean | usually dirty, no new commit |
| Extra files | none | maybe `bmad-build-auto-result-*.md` or a saved patch in `implementation-artifacts/` |
| Last line (R39 override) | `FACTORY_RESULT status=in-review spec=… head=…` | `FACTORY_RESULT status=blocked spec=…` |

The trigger is the end of the turn. A Claude Code `Stop` hook or the next runner loop can read the spec file and `git status` in the worktree. The `FACTORY_RESULT` line is a human-readable echo. The file and git state are the truth.

### Recommended spine change

- **AD-6 (Dev Agent dispatch row).** Quick flow: `bmad-build-auto` with the spec folder and story id. Project flow: on first dispatch, the epic story id plus where its text lives (see R57). On any re-dispatch, always pass the existing spec file path.
- **AD-6 (Story PR).** The Lab treats `bmad-build-auto-result-*.md` and `intent gap` patch files as run evidence. They go to `.factory/runs/`, never into the Story PR.
- **AD-12 / runner.** The run result is read from the spec frontmatter plus `git status` and `HEAD` vs `baseline_revision`. The trigger is the Dev Agent's `Stop` hook or the next runner loop. Never parse the model's text.

---

## R22 — Status writes and the later status-only `done` commit

**Question.** How does the skill write Story status? Does a later `done` commit by another actor trigger anything or conflict?

### Evidence

- **Writes.** It writes only the story spec frontmatter (see R6). It never writes `sprint-status.yaml` or `stories.yaml`. `stories.yaml` must never hold a status (`.claude/skills/bmad-spec/assets/stories-schema.md:20`).
- **Different words in each file.**
  - Story spec: `draft`, `ready-for-dev`, `in-progress`, `in-review`, `done`, `blocked` (`BA/spec-template.md:5`).
  - `sprint-status.yaml` story: `backlog`, `ready-for-dev`, `in-progress`, `review`, `done` (`SP/scripts/sprint_plan.py:57`). There is no `in-review` and no `blocked`.
- **`sprint-planning` does not see `bmad-build-auto` spec files.** It raises a story to `ready-for-dev` only when a file named `<key>.md` exists (`SP/scripts/sprint_plan.py:274-281`). `bmad-build-auto` names files `spec-<key>.md`. **[tested]** A `spec-1-1-….md` with `status: done` left `1-1-…: backlog`. So the only path to `done` in `sprint-status.yaml` is the Factory's status-only commit. That matches AD-6.
- **What `done` triggers later.**
  - **In `bmad-build-auto`.** A re-dispatch of a `done` spec starts a new follow-up review pass. It resets `review_loop_iteration` and sets `followup_pass` (`BA/step-01-clarify-and-route.md:25`). Nothing runs unless someone dispatches it.
  - **In `bmad-build-auto`, project flow.** The next story of the same epic loads the highest lower-numbered `done` spec for continuity. If none is `done` but a lower one is `in-review`, it halts `blocked` with `missing previous-story continuity decision` (`BA/step-01-clarify-and-route.md:63`). AD-6 adds `done` at merge, so staging never holds an `in-review` spec. That is safe. A Story spec merged to staging at `in-review` would block the next Story of that Epic.
  - **In `bmad-retrospective`.** Any story not `done` lands in `pending_stories` and forces the verdict to `rejected` (`RE/SKILL.md:48`, `:57`).
  - **In `bmad-sprint-planning`.** A regenerate never downgrades `done` (`SP/references/generate-tracking.md:16`).
- **Git conflicts.**
  - **[tested]** A status-only `done` commit on staging (story line plus epic line) merged cleanly with a Plan PR that regenerated `sprint-status.yaml` to add a new Epic.
  - **[tested]** A retrospective `sprint_status.py update` conflicted with the same Plan PR. Both scripts rewrite `last_updated:` (`RE/references/retro-document.md:54`), and the retro line sits next to the new Epic block.
  - The `done` commit stays clean only if it never touches `last_updated:`.
- **Narrative copy.** On a HALT, `## Auto Run Result` may hold a `Status: <final>` line (`BA/workflow.md:27`). That text is history, not a status field.

### Verdict: answered

A status-only `done` commit by the merge action is safe. Nothing reacts to it unless someone dispatches the spec again.

### Recommended spine change

- **AD-6.**
  - The `done` commit changes only the frontmatter `status:` line of the spec, plus the story and epic lines in `sprint-status.yaml`. It never touches `last_updated:` or the `## Auto Run Result` text.
  - Never re-dispatch a `done` spec: that starts a paid follow-up review.
  - Never merge a Story spec to `staging` at `in-review`.
- **AD-11 (single owner).** `sprint-status.yaml` has three writers: the PO (Plan PR), the merge action (`done`) and the retrospective (retro key and `action_items`). The gate never text-merges a Plan PR over a newer `sprint-status.yaml`. It re-runs `sprint_plan.py generate` on the new `staging`. That run is deterministic, merges, and never downgrades.

---

## R35 — One session for many Stories

**Question.** Does `bmad-build-auto` assume a clean session per Story? What state does it carry between Stories? How fast does context grow?

### Evidence

- **Design intent.** The skill describes itself as "One iteration of an unattended development loop" (`BA/SKILL.md:3`). There is "no event loop to resume a yielded turn" (`BA/workflow.md:55`). It never moves to another story (`BA/step-01-clarify-and-route.md:39`). Caller-only fields such as `spec_checkpoint` and `done_checkpoint` exist for an outside loop (`.claude/skills/bmad-spec/assets/stories-schema.md:12-14`).
- **State in the conversation, not on disk.**
  - Run variables: `spec_file`, `spec_folder`, `story_id` and `followup_pass` (`BA/step-01-clarify-and-route.md:1-6`), plus `diff_file`, `claims_file` and `verbatim_intent`.
  - The handle of the implementation subagent. A patch fix must reach "the same one … a fresh launch is not re-engagement" (`BA/step-04-review.md:73`).
  - In a second run in the same session, all of this is still in context from the first run.
- **State on disk.**
  - The spec file. Status routing makes every run resumable from it.
  - Git.
  - A render snapshot under `_bmad/render/<skill>/<project-slug>-<root-hash>/<generation>/`. It is keyed by the absolute project root (`SC/render_skill.py:347-365`) and ignored by git (`_bmad/render/.gitignore`).
  - Cross-story memory is rebuilt from disk each run. Quick flow loads every other story spec's Code Map, Design Notes, change log, tasks and run results (`BA/step-01-clarify-and-route.md:34`, `:37`). Project flow loads the previous `done` spec of the epic (`:63`).
- **Working directory is load-bearing.**
  - The skill must run "without changing the current working directory" with `{project-root}` set to the project root (`BA/SKILL.md:6`).
  - `{project-root}` paths resolve from the working directory (`BA/workflow.md:72`).
  - `resolve_customization.py` tries the working directory first (`SC/resolve_customization.py:59-74`).
  - The clean-tree check runs git in place (`BA/step-01-clarify-and-route.md:74`).
  - Problem: one Dev Agent session per Epic moves across `lab-<n>/story-<id>/` worktrees (AD-8). Its start directory and its loaded `{skill-root}` stay pinned to the first Story's worktree. That worktree is removed after merge.
- **Context growth per Story.** These are estimates from file sizes.
  - Fixed instructions the main session reads: `workflow.md`, four step files and `spec-template.md`. Together they are 42 KB, about 10–11k tokens. `workflow.md` is read twice (`BA/step-02-plan.md:19`). Step 3 is read again on each `bad_spec` loop (`BA/step-04-review.md:72`).
  - Variable: the full unified diff, read into context on purpose (`BA/step-03-implement.md:38`). Also the spec (900–1600 tokens), the epic context (800–1500 tokens), the implementation report, and 2–4 reviewer reports.
  - Quick flow adds the accumulated sections of every earlier story in the folder, so later Stories cost more.
  - Rough total: 30–80k tokens per Story. One session per Epic reaches auto-compaction within a few Stories. Compaction mid-run can drop the HALT protocol or the subagent rules.
- **Subagents cannot wrap the run.** The run needs subagents, or it halts with `no subagents` (`BA/workflow.md:53`). So the Dev Agent cannot push a whole run into one subagent to keep its own context small.

### Verdict: answered

The skill does not strictly require a new session. All state it needs is on disk. But it is designed for one run per session. Reuse carries stale run variables and a stale subagent handle, grows context fast, and fights the working-directory and `{skill-root}` rules.

### Recommended spine change

**AD-1 (Dev Agent exception).** Start a fresh Dev Agent session for each Story.

- Its working directory is that Story's worktree.
- The runner gives it a Lab Handover Note.
- BMAD already reloads the cross-story memory from disk.

**If one session per Epic must stay**, use this weaker fallback:

- Before each Story, `factory-dev` `cd`s into the Story worktree.
- It runs `render_skill.py` with `--project-root <story worktree>` and `--skill <story worktree>/.claude/skills/bmad-build-auto`.
- It never relies on the launch directory.
- Parked Stories resume by spec file path.
- Accept the context growth risk.

---

## R39 — Override: stop at `in-review`, keep two review lenses

**Question.** Can `_bmad/custom/` stop the run at `in-review` instead of `done`? Can it run only the edge-case and verification-gap lenses? What is the exact file, and how does the merge work?

### Evidence

- **What can be overridden.** The renderer replaces only `{workflow.<key>}` tokens that exist in the skill's Markdown (`SC/render_skill.py:32`, `:216-228`). For this skill the keys are:
  - `activation_steps_prepend`
  - `activation_steps_append`
  - `persistent_facts`
  - `on_complete`
  - `implementation_handoff`
  - `review_layers`

  They are listed in `BA/customize.toml:13-119`. The step text itself cannot be overridden. The Finalize step always writes `status: done` (`BA/step-04-review.md:111`).
- **Merge.** Layers are merged in this order: skill `customize.toml`, then `_bmad/custom/bmad-build-auto.toml`, then `_bmad/custom/bmad-build-auto.user.toml` (`SC/config_utils.py:110-119`).
  - Tables merge key by key.
  - Strings replace.
  - Plain lists append.
  - A list of tables that all carry `id` (or `code`) merges by that key: a matching id replaces the whole table, a new id is added (`SC/config_utils.py:57-88`).
  - `*.user.toml` is ignored by git (`_bmad/custom/.gitignore:1`). So the Factory must use the team file.
- **Turning off a lens.** A layer with an empty `instruction` is skipped (`SC/render_skill.py:165`). `name` falls back to `id` (`:87`). You cannot delete a list entry. You blank it.
- **`on_complete`.** HALT runs it as "the final terminal instruction", after the status write-back (`BA/workflow.md:45-49`).
  - Text you insert is not scanned again for tokens (`SC/render_skill.py:265`). So `{{.implementation_artifacts}}` inside an override stays literal. Use plain words.
  - `{spec_file}` stays literal too, and the model fills it in at run time, as everywhere else.
  - `{skill-root}` is expanded inside override text (`SC/render_skill.py:238-243`).
- **[tested]** We copied `_bmad/` and the skill to a scratch project and added the file below.
  - `resolve_customization.py --key workflow.review_layers` returned `blind-hunter` (instruction length 0), `edge-case-hunter` (630), `verification-gap` (551) and `intent-alignment` (0).
  - `render_skill.py` printed `read and follow …/workflow.md`.
  - The rendered `step-04-review.md` held only the "Edge Case Hunter" and "Verification Gap Reviewer" sections.
  - The rendered `workflow.md` held the `on_complete` text under "On Complete" and both persistent facts.

### Verdict: answered, with one limit

- The lens change is exact and deterministic.
- The stop at `in-review` is a post-step. The run still writes `done` and commits. Then `on_complete` flips the spec to `in-review` in a second commit.
- The model performs the flip. It is not a script. The runner must verify the final state from the file (R6).
- The Story PR branch history briefly shows `done`. Squash merge hides it.
- Forking the step file is the only stronger option. Do not do it: the files say "DO NOT EDIT — overwritten on every update" (`BA/customize.toml:1`).

### Proposed file: `_bmad/custom/bmad-build-auto.toml` (Protected, committed)

```toml
# Celestia Factory override for bmad-build-auto (BMAD 6.12.4).
# Team layer: committed, Protected (AD-9). Merged over the skill's customize.toml
# by _bmad/scripts/config_utils.py: strings replace, lists append,
# [[review_layers]] merge by `id`.

[workflow]

# Appended to the default empty list (R56, R57).
persistent_facts = [
  "Celestia Factory Lab run. The file `epic-<N>-context.md` in the implementation artifacts folder is compiled and committed by the PO Agent in a Plan PR. Treat it as valid when it exists, is non-empty and starts with `# Epic <N> Context:` for the right epic number. Do not compare file modification times. Never compile, write or commit it. If it is missing or invalid, HALT with status `blocked` and blocking condition `epic context missing`.",
  "Celestia Factory Lab run. `factory-plan.yaml` in the implementation artifacts folder is a Factory index. It is not intent or planning context. Do not read it and do not edit it.",
]

# String: replaces the default "" (R39). HALT runs this after its write-back.
on_complete = """
Celestia Factory hand-off. Do steps 1 to 4 only when the final status is `done`. For any other final status, skip to step 5.
1. In `{spec_file}` frontmatter, change `status: done` to `status: in-review`. Change nothing else.
2. Under `## Auto Run Result` in `{spec_file}`, if a line reads `Status: done`, change it to `Status: in-review`.
3. Commit only `{spec_file}` with the message `chore: hand off story at in-review`. Do not push.
4. Verify the working tree is clean. If it is not, write `status: blocked` in `{spec_file}` frontmatter and use final status `blocked` in step 5.
5. Print one last line, exactly: `FACTORY_RESULT status=<status now in {spec_file} frontmatter> spec=<{spec_file} relative to the project root> head=<full HEAD commit id>`.
"""

# Keyed by `id`: an empty `instruction` disables the layer (render_skill.py
# _format_review_layers). edge-case-hunter and verification-gap stay as shipped (R39, AD-21).
[[workflow.review_layers]]
id = "blind-hunter"
instruction = ""

[[workflow.review_layers]]
id = "intent-alignment"
instruction = ""
```

Check command (safe, read-only):

```bash
uv run --no-cache _bmad/scripts/resolve_customization.py \
  --skill "$PWD/.claude/skills/bmad-build-auto" --project-root "$PWD" \
  --key workflow.review_layers --key workflow.on_complete
```

### Recommended spine change

- **AD-6.** Replace "A `_bmad/custom/` override stops `bmad-build-auto` from writing `done`" with this: "`_bmad/custom/bmad-build-auto.toml` `on_complete` flips the final `done` to `in-review` in a second local commit. The runner verifies the spec status and a clean tree."
- **AD-9.** Add `_bmad/custom/bmad-build-auto.toml` to the Protected globs. AD-23 already routes `_bmad/custom/**` through a Proposal PR.
- **AD-21.** The lens charter is met by blanking `blind-hunter` and `intent-alignment` in that file.

---

## R56 — Project flow `epic-<N>-context.md` staleness

**Question.** What is the staleness rule? Do fresh worktrees break it? Is there an override, a content-hash option, or a minimal change so Labs never recompile it?

### Evidence

- **The rule.** A cached epic context is valid when all four hold (`BA/step-01-clarify-and-route.md:55`):
  1. it exists;
  2. it is non-empty;
  3. it starts with `# Epic <N> Context:`;
  4. "no file in `{{.planning_artifacts}}` is newer".

  The same text is in `bmad-build` (`.claude/skills/bmad-build/step-01-clarify-and-route.md:55`). The model judges it. No script runs.
- **What "planning artifacts" covers.** `planning_artifacts` resolves to all of `.ai-aftifacts/planning-artifacts` (`_bmad/config.toml:22`). That includes the architecture folder, research notes and `holdouts/`.
- **If stale, the run recompiles.** A subagent scans the planning artifacts and writes the file (`BA/step-01-clarify-and-route.md:59`, `BA/compile-epic-context.md:9`). That has three bad effects:
  1. the subagent tries to read `holdouts/`, which the hook blocks (AD-10);
  2. it spends tokens;
  3. it writes a tracked file before the clean-tree check (`BA/step-01-clarify-and-route.md:74`). The run then halts `blocked`, or the model commits the file into the Story PR.
- **There is no setting for this rule.** It is step text, not a `{workflow.*}` token. No content hash exists.
- **[tested] Fresh worktrees always look stale.**
  - We made a repo with 41 planning files and one committed `epic-1-context.md`.
  - After `git worktree add`, `find planning-artifacts -newer epic-1-context.md` returned 41 files, in 3 of 3 fresh worktrees.
  - The cause: git checks files out in path order, and `.ai-aftifacts/implementation-artifacts/` sorts before `.ai-aftifacts/planning-artifacts/`.
- **[tested] The fix.** After `git worktree add`, running `git ls-files -z -- '.ai-aftifacts/implementation-artifacts/epic-*-context.md' | xargs -0 touch` gave 0 newer files. `git status` stayed clean.

### Verdict: answered

The rule is file time. In a fresh worktree it always fails. Use three layers of defense, all small, none forking BMAD:

1. **Runner (deterministic).** Touch the committed `epic-*-context.md` files right after `git worktree add`, before the Dev Agent starts.
2. **Override (model level).** The persistent fact in `_bmad/custom/bmad-build-auto.toml` (R39). It says: ignore file times, never compile, and halt `blocked` with `epic context missing` if the file is absent.
3. **Hook (deterministic guard).** Make `.ai-aftifacts/implementation-artifacts/epic-*-context.md` Protected for Lab sessions. A compile attempt then fails, and the step's own check halts `blocked` with `context compilation verification failed` (`BA/step-01-clarify-and-route.md:61`). It never leaks into a PR.

### Recommended spine change

- **AD-6.** The PO compiles `epic-<N>-context.md` in the Plan PR. Labs never compile it.
- **AD-8.** The runner touches the committed epic context files after it creates a Story worktree.
- **AD-9.** Add `epic-*-context.md` to the Lab write-deny list.

---

## R57 — Extra `factory-plan.yaml`; epic-story dispatch unattended

**Question.** Do the four skills ignore an extra `factory-plan.yaml` in `implementation-artifacts`? Does epic-story dispatch work unattended with a given story id?

### Evidence: `factory-plan.yaml`

- **`bmad-sprint-planning`.**
  - The script reads only the epic files passed with `--epic-file` (`SP/scripts/sprint_plan.py:172-213`).
  - It reads only `*.md` names in the stories folder (`:274`).
  - The readiness gate scans `planning_artifacts`, not `implementation-artifacts` (`SP/references/readiness-gate.md:5`).
  - **[tested]** `generate` with `factory-plan.yaml` present: no warning about it, no key from it.
- **`bmad-retrospective`.** It reads `sprint-status.yaml`, the spec folder, `*architecture*`, `*prd*` and earlier retros (`RE/SKILL.md:37-44`). It never reads `factory-plan.yaml`. **[tested]** `detect-epic` was not affected.
- **`github-sync`.** Its scan globs `*.md` only (`GS/scripts/parse-artifacts.py:139-140`). **[tested]** It ignored the file.
- **`bmad-build-auto`.** Step 1 lists `implementation-artifacts` (`BA/step-01-clarify-and-route.md:47`). The free-intent path loads files by name pattern (`:65-72`). `factory-plan.yaml` matches no pattern. Risk is low. The persistent fact in R39 makes it explicit.

### Evidence: epic-story dispatch

- **No dedicated input.** There is no "epic story id" input. A prompt such as `Epic 3 Story 3.2: <title>` is free intent. The model then decides it is an epic story by reasoning (`BA/step-01-clarify-and-route.md:41`, `:49-53`).
- **The epic context lacks story details.** When valid, the epic context is the primary planning context, and "raw planning docs (PRD, architecture, UX, etc.)" are not loaded (`:56`). But the epic context lists stories by title only ("No story-level details", `BA/compile-epic-context.md:53`). The story's acceptance criteria live in `epics.md`. If the model does not read `epics.md`, intent may be thin or halt with `intent gap` (`BA/step-02-plan.md:14`).
- **The model picks the file name.** The spec file is `spec-<slug>.md`, and the slug leads with the id, e.g. `3-2-digest-delivery` (`BA/step-01-clarify-and-route.md:80`). The model chooses the slug words.
- **Re-dispatch by id makes a second file.** If the derived spec file already exists and is not `draft`, the run adds `-2` (`:80`). So a re-dispatch by id after `blocked` or `in-review` creates a second spec. Only a spec file path resumes in the project flow (`:20`).
- **Unattended is fine otherwise.** Every unclear point halts `blocked`. Nothing asks a human. The branch check accepts a branch that "fits the intent" (`:74`), so `story/3-2-<slug>` is fine.

### Verdict

- `factory-plan.yaml` is ignored: **answered**.
- Epic-story dispatch: **partly answered**. It works unattended, but only with these three rules:
  1. The first dispatch must carry the story text, or point at it.
  2. Every re-dispatch must use the spec file path.
  3. The merge action must find the spec by the glob `spec-<epic>-<story>-*.md`.

### Recommended spine change

**AD-6, Dev Agent dispatch, project flow.** `factory-dev` sends:

> `Implement Epic <N> Story <N>.<M>: <title>. The story's text and acceptance criteria are under "### Story <N>.<M>" in .ai-aftifacts/planning-artifacts/epics.md; read that section.`

On any later run it sends the path of the existing `spec-<N>-<M>-*.md`.

**AD-6 also records** that the spec slug is chosen by the model. The Factory keys only on the prefix `spec-<N>-<M>-`. The Delivery Manager rejects a Story PR that adds a second `spec-<N>-<M>-*` file.

---

## R58 — Mixed flows in one project: retrospective and `github-sync`

**Question.** How do `bmad-retrospective` (stories mode vs sprint mode) and `github-sync` handle a quick spec folder next to project Epics?

### Evidence: `bmad-retrospective`

- **Two modes, chosen by the target.**
  - A named folder means stories mode, "whether or not sprint status exists".
  - A named epic number means sprint mode.
  - With neither, it uses sprint mode if `sprint-status.yaml` exists. In headless mode it must "stop and require an explicit folder" when more than one candidate exists (`RE/SKILL.md:46`).
  - The stable automation input is `-H <epic>` (`RE/SKILL.md:22`).
- **Stories mode.**
  - It reads `stories.yaml` order and each story's frontmatter `status`.
  - Stories not `done` are pending.
  - It does not read or write `sprint-status.yaml` (`RE/SKILL.md:48`).
  - It writes only `{spec-folder}/RETROSPECTIVE.md` (`RE/SKILL.md:63`, `:94`).
  - The diff range per story starts at its `baseline_revision` and ends at the next story's baseline. The skill says this is "exact because neither skill adds a commit of its own after the work" (`RE/references/evidence-gathering.md:20`).
- **Sprint mode.**
  - It reads `sprint-status.yaml` through `detect-epic --epic <N>` (`RE/SKILL.md:52`).
  - It writes `implementation-artifacts/epic-<N>-retro-<date>.md`.
  - It runs `sprint_status.py update` to set `epic-<N>-retrospective: done`, add `action_items` and bump `last_updated` (`RE/references/retro-document.md:7`, `:43-54`).
- **Previous retro lookup crosses no flow boundary.** Sprint mode finds `epic-{prev}-retro-*.md` (`RE/SKILL.md:43`). Stories mode finds only its own `RETROSPECTIVE.md` (`RE/references/evidence-gathering.md:18`). Action items from a quick unit never reach `sprint-status.yaml`, and the next Epic's retro never checks them.
- **Commit attribution matches story ids in commit subjects** at word boundaries (`RE/scripts/git_evidence.py:147-152`). Quick ids are bare numbers such as `"1"` (`.claude/skills/bmad-spec/assets/stories-schema.md:9`). So `\b1\b` matches many unrelated subjects. In the Factory, merge commits, review-fix commits, `done` commits and other Labs' commits sit between baselines. The "exact" range claim does not hold.
- **[tested]** A retro `update` on staging conflicted in git with a Plan PR that regenerated `sprint-status.yaml`. The conflicts were in `last_updated:` and next to the new Epic block. See R22.
- **The verdict is not machine-written to `sprint-status.yaml`.** A gate must read the retro document's frontmatter (`RE/references/retro-document.md:23`).
- **No write route yet.** AD-23 gives no PR kind for `epic-*-retro-*.md` or `RETROSPECTIVE.md`.

### Evidence: `github-sync`

- **It is not part of BMAD 6.12.4.** It is absent from `_bmad/_config/skill-manifest.csv`. It targets an older file shape:
  - story files named `N-N-slug.md` or `N.N-slug.md` (`GS/scripts/parse-artifacts.py:30-33`);
  - a `Status:` body line (`:104-112`);
  - an H1 of `# Story N.N: Title` (`:115-131`);
  - sprint data from `sprint-plan.md`, not `sprint-status.yaml` (`GS/SKILL.md:103`, `:258`, `:343`).
- **[tested]** `--mode scan` found **0 stories** in `implementation-artifacts` (`spec-1-1-….md`). It also found 0 in a quick `stories/` folder (`1-thing.md`).
- **[tested]** `--mode epics` parsed a 6.12.4 `epics.md` correctly (`## Epic N:` / `### Story N.M:`).
- **It writes into story files.**
  - A push replaces the story H1 with a link (`GS/SKILL.md:309`).
  - A pull rewrites `Status:` lines (`GS/SKILL.md:438`).
  - Both break AD-6 (status only via the Story PR and the `done` commit) and AD-11 (single owner).
- **No quick-flow support.** It has no reader for `stories.yaml` or `SPEC.md`.
- **One board for both flows is possible only with custom work.**

### Verdict: answered

The retrospective handles both flows, but only with an explicit target. It needs a write route for its outputs. Cross-flow follow-through is missing. `github-sync` cannot drive the board for either flow as it stands.

### Recommended spine change

- **AD-6 / FR-35 (retro dispatch).**
  - The Delivery Manager runs the retro headless with an explicit target: `-H <N>` for an Epic, `-H <spec folder path>` for a quick unit.
  - It passes the previous unit's retro document path, from `factory-plan.yaml` order, as extra context.
  - Through a `bmad-retrospective` persistent fact, it tells the retro to pass Factory Story ids (`<spec-slug>.<id>`) to `git_evidence.py`.
  - The gate's squash-merge subject starts with the Factory Story id. Then commit attribution is exact.
- **AD-23.** Add a **Retro PR**, or extend the Plan PR globs, for `.ai-aftifacts/implementation-artifacts/epic-*-retro-*.md`, `.ai-aftifacts/specs/*/RETROSPECTIVE.md` and the retro's `sprint-status.yaml` update. Serialize it with Plan PRs. On conflict, regenerate (R22).
- **AD-11 and the Capability map.** Replace `github-sync` with a Factory board sync.
  - It reads `factory-plan.yaml` for both flows and the global order, `epics.md` for project text, and `SPEC.md` + `stories.yaml` for quick text.
  - It never writes into BMAD files.
  - Status stays with `factory_board_status`.
  - If `github-sync` is kept, use only `--mode epics`, and never push or pull story files.

---

## Proposed spine edits, by AD

| AD | Change | From |
| --- | --- | --- |
| AD-1 | Dev Agent: fresh session per Story, working directory = Story worktree (fallback: explicit `--project-root`/`--skill` per Story) | R35 |
| AD-6 | Dispatch rules: quick folder+id; project first dispatch points at the `epics.md` story section; every re-dispatch by spec path; never re-dispatch `done`; never merge `in-review` to staging; `done` commit leaves `last_updated` and Auto Run Result alone; run evidence files go to `.factory/runs/` | R6, R22, R57 |
| AD-6 | `on_complete` override flips `done` to `in-review`; runner verifies | R39 |
| AD-6 / FR-35 | Retro headless with explicit target, previous-unit retro path, Factory ids in commit subjects | R58 |
| AD-8 | Runner touches `epic-*-context.md` after `git worktree add` | R56 |
| AD-9 | Protect `_bmad/custom/bmad-build-auto.toml`; Lab write-deny on `epic-*-context.md` | R39, R56 |
| AD-11 | Three writers of `sprint-status.yaml`; gate regenerates instead of text-merging | R22 |
| AD-11, map | Replace `github-sync` with a Factory board sync over `factory-plan.yaml` | R58 |
| AD-12 | Result = spec frontmatter + git state, read on `Stop` hook or runner loop | R6 |
| AD-21 | Lens charter implemented by blanking `blind-hunter` and `intent-alignment` | R39 |
| AD-23 | Retro PR (or Plan PR globs) for retro outputs | R58 |

## Remaining unknowns

- **R39 flip reliability.** The `on_complete` flip is a model instruction. One live Lab run should confirm that the model performs it and prints `FACTORY_RESULT` every time. This needs a `claude` session, which was out of scope here.
- **R35 fallback.** Whether Claude Code's skill loader picks up `.claude/skills` from a Story worktree the session `cd`'d into, rather than the launch directory. This matters only if one session per Epic is kept.
- **R57 project-flow intent.** Whether the model reads `epics.md` for a story's acceptance criteria when only the epic context is "loaded". The proposed dispatch prompt removes the doubt. One live run would confirm.

## Verified facts (scratch experiments, 2026-10-30)

Scratch root: `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-celestia-factory/315ce485-3701-4a11-99e6-d23de20d8995/scratchpad/exp-bmad/`.

| # | Claim | How |
| --- | --- | --- |
| 1 | Override merges by `id`; blank `instruction` drops a lens from the rendered review step | `resolve_customization.py` + `render_skill.py` on `proj/` |
| 2 | `on_complete` and `persistent_facts` render into `workflow.md` | same render, read output |
| 3 | Fresh worktree makes `epic-1-context.md` older than all 41 planning files (3 of 3) | `mt/` repo, `git worktree add`, `find -newer` |
| 4 | `touch` after worktree add fixes it, tree stays clean | `mt/wt4` |
| 5 | `github-sync` scan finds 0 stories in both flows; epics mode parses 6.12.4 `epics.md` | `parse-artifacts.py` on `fx/` |
| 6 | `sprint_plan.py generate` ignores `factory-plan.yaml` and `spec-*.md` (no status lift) | `fx/ia` |
| 7 | Status-only `done` commit merges cleanly with a Plan PR regenerate | `cf/r` |
| 8 | Retro `sprint_status.py update` conflicts with a Plan PR regenerate (`last_updated`, adjacent block) | `cf/r` |
