---
title: 'Story 2.6: Lab Wikis and Wiki Proposals'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
baseline_revision: '0e782789fb28b965a350da4e48482aece77e4dd5'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.wiki.write.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.wiki.propose.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/wiki.proposed.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
deferred:
  - summary: >-
      The Factory Wiki has no writer in this Story: `wiki write` refuses `wiki: factory` with `CF201`,
      because the Librarian's write, `closes` and `wiki.proposal-closed` belong to the Operations
      Director path and the Wiki publish PR of Epic 7.
    evidence: >-
      `epics.md` Story 2.6 covers a Lab Wiki write only; `designs/README.md` D17 gives the publish to a
      runner Wiki publish PR, and `modules.md` gives `wiki.proposal-closed` to the Librarian.
    location: runtime/celestia/modules/knowledge/usecases/write_wiki_page_usecase.py
    severity: medium
  - summary: >-
      A retried `wiki write` archives the page it replaced and appends one more `log.md` line. The page
      write appends no record, so there is no request-id key to dedupe it; the design's `request_id`
      contract only names records.
    evidence: >-
      `agent.wiki.write.md` "Result: path" and no record; `06-data-modeling/README.md` "Snapshot: the old
      version goes to `archive/<name>/<time>.json` first".
    location: runtime/celestia/modules/knowledge/usecases/write_wiki_page_usecase.py
    severity: low
  - summary: >-
      The Curator's lint, link repair and duplicate merge run in no command: FR-22 gives them to the
      Curator (the DM for a Lab Wiki), who does them by reading and rewriting pages, so this Story only
      rewrites `index.md`.
    evidence: >-
      PRD FR-22 "The Curator keeps each Wiki consistent: index, links, duplicates, and a regular lint";
      no RPC method in `_api.json` names a lint.
    location: runtime/celestia/shared/domain/rules/wiki.py
    severity: low
  - summary: >-
      An evidence link is checked against this repo's `decisions.jsonl` and GitHub: a Decision Record id
      must resolve, an issue must be filed by `user_github_login`, and a PR must be merged with every
      check run passing. A lesson that cites a link outside this repo is refused `CF101`, because the
      Factory reads only its own product repo.
    evidence: >-
      PRD FR-22 "A lesson is promoted only with evidence: a Decision Record, an issue the User filed, or
      a merged PR that passed all checks"; `github.md` names no read of another repo.
    location: runtime/celestia/modules/knowledge/usecases/lesson_evidence.py
    severity: low
  - summary: >-
      A lesson heading inside a fenced code block is read as a lesson too: `lesson_sections` scans lines
      and does not track fences, so a page that quotes a lesson example needs evidence for the quote.
    evidence: >-
      PRD FR-22 fixes no Markdown subset; the detection is a heading whose text names a lesson, chosen
      because both commands and the writer share one marker and no field was invented.
    location: runtime/celestia/shared/domain/rules/wiki.py
    severity: low
  - summary: >-
      `issue_author` reads one issue's author with `gh issue view <n> --json author`, and `github.md`
      has no row for it; the egress table names only the watch and the create calls.
    evidence: >-
      `04-egress-api/github.md` "Commands" has no "Read issue author"; the call was verified only against
      the stand-in `gh` in the UAT, not against the installed `gh` by `tools/check_gh.py`.
    location: runtime/celestia/shared/api/impl/github_gh_api.py
    severity: low
  - summary: >-
      A Lab id is not checked against a Lab registry: `wiki write` with `lab-9` creates
      `.factory/labs/lab-9/wiki/` even when no Lab 9 exists, because no reader of `labs.jsonl` exists
      before Story 3.x.
    evidence: >-
      `02-factory-records/lab.created.md` is written by the DM's `lab-create` request, which Epic 3
      builds; `agent.wiki.write.md` names no Lab existence check, and D24 keeps a Lab folder after close.
    location: runtime/celestia/modules/knowledge/usecases/write_wiki_page_usecase.py
    severity: low
  - summary: >-
      With a config that does not load, a lesson whose evidence is an issue answers `CF604` rather than
      `CF101`, because the issue check reads `user_github_login`; no design document says what an evidence
      read does when the config is invalid.
    evidence: >-
      `agents` read `user_github_login` from `factory.toml`; `configuration.md` gives `CF604` for a
      required setting that is empty, and `CF608` for any other config problem.
    location: runtime/celestia/modules/knowledge/usecases/lesson_evidence.py
    severity: low
---

<intent-contract>

## Intent

**Problem:** Agents learn things that only their Diary keeps, so a Lab repeats its own mistakes. Story
2.6 gives each Lab a shared Wiki its Agents and the Delivery Manager write, and gives every Agent one way
to propose a Factory-wide lesson with its evidence (FR-22). Neither command exists today: the catalog
lists `celestia wiki write` and `celestia wiki propose`, and no module serves them.

**Approach:** one `knowledge` module in the runner with `KnowledgeController`. `WriteWikiPageUseCase`
replaces a Lab Wiki page, archives the version it replaced, appends one `log.md` line and rewrites
`index.md`; `ProposeWikiChangeUseCase` writes the proposal file and one `wiki.proposed` record. Both run
one lesson-evidence check, and both refuse a holdout path.

## Boundaries & Constraints

**Always:** a page is a name inside the wiki folder (the `_api.json` pattern), never an absolute path and
never `..`; the page is replaced atomically (temp, `fsync`, rename); the old version goes to the wiki's
own `archive/`; `index.md` lists every page after every write; every `log.md` write is one line; the Lab
Wiki takes that Lab's Dev and Validator and the Delivery Manager (`CF201` otherwise); a lesson links a
Decision Record id, an issue the User filed, or a merged PR that passed its checks; every `.factory/`
path is journaled for the state commit.

**Never:** a Factory Wiki write (Epic 7 owns the Librarian and the publish PR); a hook that writes
`.factory/`; a pasted file body as a ref; edits to `epics.md`, `sprint-status.yaml`, `designs/`,
`_bmad/`, `.claude/skills/`, `.agents/skills/` or `_input/`; hand-edits inside the generated command
block of a Role skill.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| First Lab write | no wiki folder | `labs/lab-1/wiki/<page>`, `log.md`, `index.md` created | — |
| Write over a page | page exists | old text in `archive/<page>.<time>.md`; page holds the new text | — |
| Second page | `index.md` lists one page | `index.md` lists both, sorted | — |
| Absolute or dotted page | `page: /etc/x.md`, `../x.md` | nothing written | `CF101` naming `page` |
| Runner-owned file | `page: index.md` or `log.md` | nothing written | `CF101` |
| Holdout in the text | text names `planning-artifacts/holdouts/` | nothing written | `CF103` |
| Other Lab's Agent | `lab-2-dev` writes `lab-1` | nothing written | `CF201` |
| Factory Wiki | `wiki: factory` | nothing written | `CF201` |
| Proposal | slug, topic, text | `wiki-proposals/<slug>.md`, one `wiki.proposed` | — |
| Retried proposal | same request id and fields | the first record id; one file, one line | — |
| Proposal refs a holdout | evidence or text | nothing written | `CF103` |
| Lesson without evidence | `## Lesson` with no link | nothing written | `CF101` naming the heading |
| Lesson with a dead decision id | id not in `decisions.jsonl` | nothing written | `CF101` naming the link |
| Lesson with a merged, passing PR | issue/PR URL | written | — |
| Lesson with an open or failing PR | PR URL | nothing written | `CF101` naming the link |
| Non-lesson page | any text with no lesson heading | written, no evidence needed | — |

</intent-contract>

## Code Map

**New — domain**
- `shared/domain/rules/wiki.py` — `FACTORY_WIKI`, `wiki_folder`, `page_problem`, `proposal_path`,
  `proposal_index`, `index_text`, `log_line`, `evidence_problem`, `lesson_sections`; the one place a Wiki
  path or a lesson heading is decided.
- `shared/domain/rules/lesson_evidence.py` — `EvidenceLink`, `evidence_links(text, repo)`,
  `all_checks_passed(runs)`; a Decision Record id, an issue URL and a PR URL are told apart here.
- `shared/domain/repositories/wiki_repository.py` — `page_names`, `replace_page`, `append_line`,
  `write_file`, all relative to `.factory/`.
- `shared/domain/types/github_objects.py` — `PullRequestState`, `CheckRun` beside `PullRequest`.

**New — files**
- `shared/files/repositories/wiki_file_repository.py` — `replace_file` from `factory_files.py` for the
  page, the archive copy under `<folder>/archive/`, and the journal.

**New — `knowledge`**
- `models/requests/{agent_call,propose_wiki_change_request,write_wiki_page_request}.py`,
  `models/presenters/{proposal_presenter,wiki_page_presenter}.py`,
  `usecases/{propose_wiki_change_usecase,write_wiki_page_usecase,lesson_evidence,fakes}.py`,
  `knowledge_controller.py`, `knowledge_module.py`.

**Changed**
- `shared/domain/apis/github_api.py:48` — `read_pr`, `check_runs`, `issue_author` after `issue_comments`.
- `shared/api/impl/github_gh_api.py:171` — the three reads with `gh pr view --json
  number,url,headRefOid,state,mergedAt`, `gh api repos/<r>/commits/<sha>/check-runs --paginate` and
  `gh issue view <n> --json author`.
- `apps/runner_app.py:311` — one `WikiFileRepository`; `:485` the controller; `:509` its methods.
- `skills/factory-*/SKILL.md` (7) — one line on proposing a lesson with evidence; the Dev, Validator and
  Delivery Manager skills gain the Lab Wiki line.

**Read-only evidence**
- `modules/talk/models/requests/post_to_channel_request.py:63` — the holdout refusal a request model owns.
- `modules/help/usecases/record_decision_usecase.py:60` — the request-id repeat contract.
- `shared/domain/rules/record_files.py:80` — `lab_of`, the one Lab id of a fixed Agent id.
- `shared/files/repositories/factory_files.py:60` — `replace_file`, the atomic write.
- `shared/files/repositories/json_snapshot_repository.py:46` — archive-then-replace, the same order.

## Tasks & Acceptance

**Execution:**
- `shared/domain/rules/wiki.py`, `rules/lesson_evidence.py`, `repositories/wiki_repository.py` -- the
  paths, the lesson and the evidence rules.
- `shared/files/repositories/wiki_file_repository.py` -- one wiki folder on disk.
- `shared/domain/types/github_objects.py`, `apis/github_api.py`, `api/impl/github_gh_api.py` -- the
  three reads a lesson's evidence needs.
- `modules/knowledge/…` -- the requests, the two use cases, the evidence check, the controller, the module.
- `apps/runner_app.py` -- the store, the controller and the method map.
- `skills/factory-*/SKILL.md` (7) -- the lesson line and the Lab Wiki line.
- Tests beside each subject; the UAT cases and the run in `tests/uat/run/2026-11-01-19`.

**Acceptance Criteria:**
- Given a Lab Agent or the Delivery Manager runs `celestia wiki write` for `.factory/labs/<lab-id>/wiki/`,
  then the page is replaced, its old version moves to that wiki's `archive/`, one line is appended to
  `log.md`, and `index.md` lists every page.
- Given any other Role writes a Lab Wiki, then the runner refuses it with `CF201` and writes nothing.
- Given any Agent runs `celestia wiki propose`, then the proposal is written to
  `.factory/wiki-proposals/<slug>.md` and `wiki.proposed` is appended to `wiki-proposals/index.jsonl`.
- Given a proposal that refs a holdout path, then the runner refuses it with `CF103`.
- Given a lesson is proposed or written, then it links its evidence and the runner refuses one without
  evidence with `CF101` naming the missing evidence.
- Given `tools/render_agent_commands.py --check`, then every Role skill still matches its generated
  command list.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **Which heading is a lesson.** A lesson is a Markdown section whose heading names one: a level 1–6
   heading whose text holds "lesson", case folded (`## Lesson`, `## Lessons learned`). The section is its
   body until the next heading of the same or a higher level. No new field is invented, and both
   commands read the same marker.
2. **What counts as evidence.** A UUIDv7 that resolves to a `decision.recorded` in `decisions.jsonl`; an
   issue URL of this repo whose author is `user_github_login`; a PR URL of this repo that is merged
   (`mergedAt` set) with at least one check run, every one completed and successful, skipped or neutral.
   A lesson in a proposal may put its links in `evidence` instead of the body; a page has no such field,
   so its links are in the text.
3. **The three GitHub reads.** `github.md` names `gh pr view --json …` and the check-runs call, and no
   read of one issue's author; the author check uses `gh issue view <n> --json author`, the smallest call
   that answers it, and all three are faked in tests.
4. **The Factory Wiki is refused here.** `wiki: factory` is `CF201` for every caller, the Operations
   Director included: the Librarian's write, `closes` and `wiki.proposal-closed` are Epic 7's, with the
   publish PR. A Lab Wiki write that names `closes` is `CF101` for the same reason.
5. **`index.md` and `log.md` are the runner's.** A page named `index.md`, `log.md`, or a path under
   `archive/` is `CF101`; the index is a heading and one link per page, rewritten after every write, and
   the log holds one line per write and no header.
6. **The proposal file is `<slug>.md`, not `<record id>.md`.** `_api.json` takes `slug` and the record's
   `proposal_path` is `wiki-proposals/<slug>.md`; the record id is in `index.jsonl` and in the answer.
   The file carries the topic as its heading, the body, then an `## Evidence` list when there is one.
7. **The evidence check runs before the write.** A refusal leaves the wiki, the proposal file and the
   record untouched, so an Agent fixes the call and sends it again.
8. **The proposal record goes before its file.** A refused call writes no file, and a retry whose first
   attempt stopped between the two writes finishes the file; the store keys the record by `request_id`,
   so the retry writes no second line.
9. **A page cannot be the wiki's own file or a name outside it.** The `_api.json` page pattern refuses an
   absolute path and `..`; the rule also refuses `index.md`, `log.md` and anything under `archive/`,
   because the runner writes the first two and never replaces the third.
10. **Two new reads on the GitHub port, one gap in the egress table.** `read_pr` and `check_runs` are the
    calls `github.md` names; `issue_author` has no row there, and `gh issue view <n> --json author` is the
    smallest call that answers "an issue the User filed".
11. **A Lab id is not checked against a Lab registry.** No `.factory/labs.jsonl` reader exists before
    Story 3.x, so `lab-9` creates `labs/lab-9/wiki/` even when no such Lab was ever created; the write
    still follows the Lab Wiki rule, and the Lab folder is kept after a Lab closes (D24).

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass
- `uv run --no-project tools/render_agent_commands.py --check` — expected: no drift

**UAT:** `tests/uat/testcases/TC-2.6-*.md`, run folder `tests/uat/run/2026-11-01-19`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 797 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 2401 passed in 12.13s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail
- `uv run --no-project tools/render_agent_commands.py --check`: no drift, exit 0

**UAT (2026-11-01, `tests/uat/run/2026-11-01-19`):**
- TC-2.6-01 PASS: three writes created the folders, replaced the page, kept the old version in
  `archive/testing/seed-user.20261101T044501446350Z.md`, added exactly three stamped `log.md` lines, and
  `index.md` listed both pages.
- TC-2.6-02 PASS: Lab 2's Dev and `po` were refused `CF201`, the Factory Wiki `CF201` naming the
  Librarian, `/etc/hosts.md` and `../outside.md` `CF101` on `page`, and `closes` `CF101`; no refused call
  wrote a page.
- TC-2.6-03 PASS: one proposal file with its `## Evidence` list, one `wiki.proposed`, the same record id
  on the retry with no second line, and `CF103` for a holdout in the text and in `evidence`.
- TC-2.6-04 PASS: a lesson with no link and a lesson with a dead decision id were `CF101` naming the
  missing evidence; the seeded Decision Record id was accepted.
- TC-2.6-05 PASS: the User's issue was accepted, the bot's issue refused, an open PR and a failed check
  refused, a merged PR with every check passing accepted; the `gh` log shows only the two issue reads,
  the three PR reads and the two check-run reads on `acme/uat26`.
- TC-2.6-06 PASS: all seven Role skills carry the evidence line, the three Lab-facing skills carry the
  Lab Wiki line, and the renderer's `--check` reported no drift.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)
- verdicts: 7 findings — high 0, medium 1, low 3, false 0, maybe-false 3
- findings:
  - `[medium]` `[patch]` **A direct call could name a proposal slug outside `wiki-proposals/`** — the
    transport checks the `slug` pattern, but `propose_path(slug)` composes a path with no check of its
    own; the request model now refuses a slug that is not `^[a-z0-9-]+$` with `CF101` naming `slug`.
  - `[low]` `[patch]` **The file store composed `<folder>/<page>` with no path check** — `replace_page`,
    `append_line` and `write_file` now run `relative_path`, so a `..` or a non-`.md` name is `CF101` at
    the store too, beside the request-model check.
  - `[low]` `[defer]` **A lesson heading inside a fenced code block is read as a lesson** — the rule scans
    lines and tracks no fences; recorded in `deferred` as low, because FR-22 fixes no Markdown subset and
    a fence-aware scan is more than a direct correction.
  - `[low]` `[defer]` **A retried `wiki write` archives again and adds a second log line** — the page
    write appends no record, so the design's request-id key has nothing to dedupe; recorded in `deferred`.
  - `[low]` `[reject]` **`index_text` and the log stamp use one second** — two writes in the same second
    share a stamp; the archive name carries microseconds, so nothing is lost, and a user reading the log
    meets the defect only as a repeated time; the fix would add a sequence number the design does not name.
  - `[maybe-false]` `[defer]` **`issue_author` has no row in the egress table** — recorded in the Design
    Notes and in `deferred`; `gh` accepts the call, and `check_gh.py` was not run against the new read.
  - `[maybe-false]` `[defer]` **An issue-author read needs a loadable config** — with a broken config the
    lesson check answers `CF604` instead of `CF101`; what would settle it is a policy for evidence reads
    when the config is invalid, which no design document names.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the
leader reviews the diff and commits.

Summary: the runner's `knowledge` module serves `agent.wiki.write` and `agent.wiki.propose`. A write
replaces a Lab Wiki page atomically, keeps the version it replaced in that wiki's `archive/`, appends one
stamped line to `log.md` and rewrites `index.md`; the Role check refuses another Lab's Agent and the
Factory Wiki with `CF201`. A proposal writes `wiki-proposals/<slug>.md` and one `wiki.proposed`. Both run
one lesson check, which refuses a lesson with no evidence with `CF101` and resolves the three kinds the
PRD names: a `decision.recorded` of this repo, an issue the User filed, or a merged PR whose every check
passed. A holdout in the text or a ref is `CF103`.

Files changed:
- `runtime/celestia/shared/domain/rules/wiki.py` — the wiki folders, the page and slug checks, the index,
  the log line, the lesson sections and the write refusal.
- `runtime/celestia/shared/domain/rules/lesson_evidence.py` — the links a lesson may stand on and the
  check-run verdict.
- `runtime/celestia/shared/domain/repositories/wiki_repository.py`,
  `runtime/celestia/shared/files/repositories/wiki_file_repository.py` — one wiki folder on disk, archived
  and journaled.
- `runtime/celestia/shared/domain/types/github_objects.py`, `apis/github_api.py`,
  `api/impl/github_gh_api.py` — `PullRequestState`, `CheckRun`, `read_pr`, `check_runs`, `issue_author`.
- `runtime/celestia/modules/knowledge/…` — the two requests, the two presenters, the evidence check, the
  two use cases, the controller and the module.
- `runtime/celestia/apps/runner_app.py` — the file store, the controller and its two methods.
- `skills/factory-*/SKILL.md` (7) — the evidence line, and the Lab Wiki line in the three Lab-facing
  skills.
- `runtime/celestia/**/test_*.py` — 113 new cases: 46 `wiki` rules, 12 `lesson_evidence`, 9 file store,
  20 write use case, 16 propose use case, 2 controller, 2 module, 2 runner wiring, 4 `GitHubGhApi`; the
  suite grew from 2288 to 2401.
- `tests/uat/` — six cases, the plan's harness row and index rows, the run in `2026-11-01-19`.

Review findings: no review subagent is available in this harness, so the pass is a self-review; the
findings are in the Review Triage Log — two patches applied (a slug check, a store path check), four
deferred, one rejected, two maybe-false deferred.

Smells read on the diff, accepted with their reason: **Shotgun Surgery** — the Story touches the runner,
the domain rules, the GitHub port and the Role skills, which is the module layout `modules.md` names;
**Duplicated Code** — `evidence_problem` repeats the shape check of `rules/channel.py` `ref_problem`
because its message names `evidence`, not `refs`, and the two callers would disagree on one shared
message; **Divergent Change** — `WriteWikiPageUseCase` checks the Role, the evidence and the three files,
which is the one use case `modules.md` names for the write; **Data Clumps** — `(folder, page)` travels
together in three store methods, and the design names no value object for a page.

Residual risks: the Factory Wiki, its `closes` and the publish PR are Epic 7 (deferred, medium); a
retried `wiki write` archives and logs again (deferred, low); a lesson heading inside a code fence counts
(deferred, low); `issue_author` has no egress-table row (deferred, low, unverified against a real `gh`);
a Lab id is not checked against a Lab registry (deferred, low); a live Claude Code session's final save is
not proven here (no case for it in this Story).
