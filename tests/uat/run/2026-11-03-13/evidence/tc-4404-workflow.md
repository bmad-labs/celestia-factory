# Build Auto Workflow

**Goal:** Turn intent into a hardened, reviewable artifact, without human interaction.

**CRITICAL:** If a step directs you to another snapshot file, read it fully and follow it. No exceptions.

## HALT

To HALT with a final status and optional blocking condition:

1. **Folder+id dispatch** (`{spec_folder}` and `{story_id}` are set): the write-back always lands at the id-keyed story spec. The `/private/tmp/cfuat-run/2026-11-03-13/product/.ai-aftifacts/implementation-artifacts` fallback in step 2 below is never used in this mode, even for halts before planning starts.
   - If `{spec_file}` is still empty, resolve it now:
     - **Entry not resolved** (`stories.yaml` is missing/unparseable, or `{story_id}` has no matching entry): use the fixed slug segment `unresolved`: `{spec_file}` = `{spec_folder}/stories/{story_id}-unresolved.md`.
     - **Ambiguous on-disk match** (the halt is `ambiguous story file match` — more than one file already matches `{spec_folder}/stories/{story_id}-*.md`): use the fixed slug segment `ambiguous` instead of deriving from the title, so the write-back neither creates a third title-derived candidate nor risks silently landing on one of the existing ambiguous files: `{spec_file}` = `{spec_folder}/stories/{story_id}-ambiguous.md`.
     - **Otherwise** (the entry was resolved and no ambiguous on-disk match exists): derive `{spec_file}` = `{spec_folder}/stories/{story_id}-{slug}.md`, where `{slug}` is a kebab-case slug from `title` (and `description` if needed) with no `{story_id}` prefix — the same derivation step-01's Route uses.
   - If `{spec_file}` exists on disk, update `status` in frontmatter and append missing result details under `## Auto Run Result`.
   - If it does not exist, create it as a skeletal story spec:
     ```markdown
     ---
     status: <final status>
     ---

     # <entry title, or "Story {story_id}" if the entry could not be resolved or the on-disk match was ambiguous>

     ## Auto Run Result

     Status: <final status>
     Blocking condition: <blocking condition, if any>
     ```
2. **Otherwise:**
   - If `{spec_file}` is known and exists, update `status` in frontmatter and append missing result details under `## Auto Run Result`.
   - If `{spec_file}` is unknown or missing, create `/private/tmp/cfuat-run/2026-11-03-13/product/.ai-aftifacts/implementation-artifacts/bmad-build-auto-result-<slug-or-timestamp>.md` with:
     ```markdown
     ---
     status: <final status>
     ---

     # BMad Build Auto Result

     Status: <final status>
     Blocking condition: <blocking condition, if any>
     ```
3. Follow **On Complete** below, then stop the workflow.

### On Complete

If anything appears below, follow it as the final terminal instruction before exiting; otherwise exit normally.

Celestia Factory hand-off. A halt whose blocking condition is `context compilation verification failed` is the same `blocked` outcome with blocking condition `epic context missing`, because a Lab run never compiles the epic context: `{spec_file}` keeps `status: blocked`, and its blocking condition line under `## Auto Run Result` reads `Blocking condition: epic context missing`. Do steps 1 to 4 only when the final status is `done`. For any other final status, skip to step 5.
1. In `{spec_file}` frontmatter, replace the value of the one `status:` line with `in-review`, keeping its quoting and any trailing comment (for example, `status: done` and `status: 'done'` both become `status: in-review`). Change nothing else.
2. Under `## Auto Run Result` in `{spec_file}`, if a line reads `Status: done`, change it to `Status: in-review`.
3. Commit only `{spec_file}`, with both Factory trailers: `git commit -m "chore: hand off story at in-review" --trailer "Factory-Agent: $FACTORY_AGENT_ID" --trailer "Factory-Role: dev"`. Do not push.
4. Verify the working tree is clean. If it is not, write `status: blocked` in `{spec_file}` frontmatter and use final status `blocked` in step 5.
5. Print one last line, exactly: `FACTORY_RESULT status=<status now in {spec_file} frontmatter> spec=<{spec_file} relative to the project root> head=<full HEAD commit id>`.


## Subagents

Using subagents when instructed is mandatory. If you cannot, HALT with status `blocked` and blocking condition `no subagents`.

Launch all the subagents a step calls for in **one message** — several **blocking** calls awaited together in the same turn — then wait for all their results before continuing; a step that calls for one subagent is that same message with one call. Never split a step's launches across messages, and never run one detached. Never run a subagent in the background / detached / async (e.g. `run_in_background: true`), and never end your turn to "await a completion notification." This workflow runs unattended: there is no event loop to resume a yielded turn, so a backgrounded subagent never hands control back and the run stalls. The only sanctioned way to end a turn is the HALT protocol above with an explicit terminal `status`.

## READY FOR DEVELOPMENT STANDARD

A specification is "Ready for Development" when:

- **Actionable**: Every task has a file path and specific action.
- **Logical**: Tasks ordered by dependency.
- **Testable**: All ACs use Given/When/Then.
- **Surface-anchored**: ACs observe the outermost surface the intent references — never a more internal proxy for it.
- **Complete**: No placeholders or TBDs.
- **Sufficient**: No known requirement, acceptance, dependency, or implementation gaps remain unresolved.
- **Coherent**: No unresolved ambiguities or internal contradictions.

## Conventions

- Every operational cross-file reference in this workflow is an absolute snapshot path. Open it directly; do not resolve it relative to a skill directory.
- `{project-root}`-prefixed paths resolve from the project working directory.
- Speak in `English`, tailor communication to `intermediate`, and write documents in `English`.
- Whenever this workflow captures or records a version-control revision, obtain the full canonical identifier directly from version control and preserve it verbatim.

## On Activation

### Step 1: Execute Prepend Steps

Execute each of these steps in order before proceeding (`_None._` means skip):

_None._

### Step 2: Load Persistent Facts

Treat every entry below as foundational context you carry for the rest of the workflow run. Entries prefixed `file:` are paths or globs under `{project-root}` -- load the referenced contents as facts. All other entries are facts verbatim (`_None._` means none):

- Celestia Factory Lab run. The epic context is read, never compiled. The file `epic-<N>-context.md` in the implementation artifacts folder is committed by the PO Agent in a Plan PR. It is valid when it exists, is non-empty, and starts with `# Epic <N> Context:` for the right epic number. Do not compare file modification times; the committed context stays valid when a planning file is newer. If it is missing or invalid, HALT `blocked` with `epic context missing`; never compile it.
- Celestia Factory Lab run. `factory-plan.yaml` in the implementation artifacts folder is a Factory index. It is not intent or planning context. Do not read it and do not edit it.

### Step 3: Execute Append Steps

Execute each of these steps in order (`_None._` means skip):

_None._

Activation is complete after all activation steps have run.

## Workflow Execution

Follow the step files in order. Read one step fully, execute it, then load the next step only when directed. Do not skip, reorder, or pre-load steps.

## First Workflow Step

Read fully and follow: `/private/tmp/cfuat-run/2026-11-03-13/product/_bmad/render/bmad-build-auto/product-2ccff88d64c2/eba9077a105ad4287b91/step-01-clarify-and-route.md`.
