# Sprint change proposal — Story 9.15 Setup-ready docs

Date: 2026-12-07
Source tree: `12774a06`
Status: **Proposed — not applied.** All seven edits are detail. No clause changes a contract.
Owner: the build leader. Writer: correct-course subagent.
Trigger: planning Story 9.15 (`.ai-aftifacts/implementation-artifacts/plan-9-15.md` §7.1–§7.4).
Review pack: `sprint-change-proposal-2026-12-07-9-15-setup-ready-docs.html`.

Four gaps, seven edits, four documents:

| Gap | Clause | Artifact | Tier | Blocks 9.15 |
| --- | --- | --- | --- | --- |
| 1 | G1.1, G1.2 | `designs/04-egress-api/github.md` Commands and Field sources tables | detail | No — the code is written from plan T4 |
| 2 | G2 | `designs/01-project-structure/shared-domain.md:132` | detail | No — same |
| 3 | G3.1, G3.2, G3.3 | `designs/01-project-structure/modules.md:169,181,182` | detail | No — the canon already decides all three |
| 4 | G4 | `spec-9-15-…md:117` (implementation artifact) | detail | No — the plan already uses `find_pr` |

Contract boundary for every clause: AC 2 of Story 9.15 (`epics.md:2562-2564`), the `github.md` tables, the
`modules.md` delivery table. No clause changes a record shape, error code, state edge, RPC method, JSON
schema or config key, so no clause is an approval. The proposal as a whole still needs the User's approval
before an edit lands (AGENTS.md Policy).

## 1. Issue summary

Story 9.15 records a fix-loop head and tells the User a Setup PR is ready. Planning it found four statements
that do not match the code the plan builds.

| # | Gap | Evidence |
| --- | --- | --- |
| 1 | `designs/04-egress-api/github.md:28-53` has no `gh pr edit --add-assignee` row. The design says every command is checked against the installed `gh`, and AC 2 needs the write | `check_gh.py:1-8` reads only this table; neither `github_api.py` nor `github_gh_api.py` holds an `assign` (grep); `designs/` holds no `add-assignee` (grep) |
| 2 | `shared-domain.md:132` lists no `assign` on `GitHubApi`, so the interface the code must implement is not written | the same line lists `comment(n, body, in_reply_to)` and every other method; `github_api.py:30-90` holds no `assign` |
| 3 | `modules.md:182` says `AnnounceSetupReadyUseCase` returns `ClockResponse`; `modules.md:169` omits the runner's `building` write; `modules.md:181` names only a `building` read | `ClockResponse` alone in `modules/clocks/models/responses/clock_response.py:6`, no importer outside `modules/clocks` (grep); `timer_entries` takes `Callable[[], None]` (`delivery_module.py:19`); canon `README.md:169` and AD-6 `:236` name the runner as a `building` writer and the live-claimed read |
| 4 | `spec-9-15:117` says "Find the PR with `pull_for_commit(sha)`"; that method answers only a PR merged into `staging`, and an open Setup PR targets `main`, so it answers `None` and AC 2 never fires | `github_gh_api.py:348-365` with `_merged_into_staging:766-782`; AD-23 Setup row `:571` (`main`); `find_pr` answers by open head (`github_gh_api.py:100-104`) |

## 2. Impact analysis

### Epic and Stories

Epic 9 is not re-sliced. No AC changes. No Story is added or removed.

| Story | Clauses | Effect |
| --- | --- | --- |
| 9.15 | G1.1, G1.2, G2, G3.1–G3.3, G4 | Design and spec name the calls the plan T1, T2, T4, T5 implement; AC 2 becomes reachable |
| 9.16 | — | None. It reads the merge of the Setup PR, not its assignment |
| 9.20 | — | None. The obligation ledger reads records, not PR assignment |

### Artifacts

| Artifact | Change | Clause |
| --- | --- | --- |
| `designs/04-egress-api/github.md` | two rows: Commands, Field sources | G1.1, G1.2 |
| `designs/01-project-structure/shared-domain.md` | one method in one list | G2 |
| `designs/01-project-structure/modules.md` | one Returns cell, one Writes list, one Does sentence | G3.1, G3.2, G3.3 |
| `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md` | one sentence | G4 |
| PRD, spine, `epics.md`, intent, `designs/README.md` | none | AC 2, AD-6 `:236`, AD-23 `:571` and `README.md:169` already state the behaviour |

### Runtime and shipped copies

`find . -name github.md -o -name modules.md -o -name shared-domain.md` returns the design package,
`research/github.md` and the skill templates. `research/` is evidence, not a contract. The
`architecture-design` templates are a different document class: they hold placeholders, not this project's
tables. No copy sits in `runtime/`, `installer/` or `skills/`. Each edit has no second copy to keep in step.

### Design checks

| Check | Effect |
| --- | --- |
| `tools/check_gh.py` | G1 adds one command. It runs `gh pr edit --help` and checks `--repo` and `--add-assignee`; `gh` 2.103.0 lists both (`--add-assignee login` at help line 39). The report goes from `commands 33` to `commands 34`; no file asserts that count |
| `tools/check_states.py` | No edit to `README.md`'s canon table, so the edges do not change |
| `tools/render_api.py`, `render_records.py` | No source file under `02-factory-records/` or `03-ingress-api/` changes; a diff in the generated output is a finding |
| Other checks (`check_api.py`, `check_data.py`, `check_settings.py`, `check_hooks_negative.py`, `check_records_negative.py`, `validate_json.py`) | None read these two tables or the Story spec |

## 3. Recommended approach

**Direct adjustment.** Seven edits, no rollback, no scope change.

- G1 and G2: record the write the plan already builds. Without them a builder reads a closed API list, and
  the egress check has no row for a command the code issues. The edits are two table rows and one method
  name.
- G3: align three cells with the canon and with the code. `ClockResponse` is a clocks model; the module
  layering rule (D18) forbids the import, and no code writes it. The `building` write and the live-claimed
  read are facts AD-6 `:236` and `README.md:169` already carry.
- G4: correct one sentence in the Story spec, which the 9.15 build owns. The plan's T5 already uses
  `find_pr(branch)`, and the UAT finds the PR by head (`TC-9.15-01:97-99`), so the sentence is the only
  place that still promises a lookup that cannot answer.

Effort: low. Risk: low. No timeline change. Land all seven before or with the 9.15 build.

## 4. Detailed change proposals

### G1 — the egress tables record the assign write

Tier: **detail**. Owning Story: **9.15** (plan T4, T5). Blocks 9.15: **no** — the `gh` call is in the plan.

Two rows, one operation: the command, then the source of its flag value.

#### G1.1 — `designs/04-egress-api/github.md:34` (the Commands table)

OLD:

```markdown
| Comment on an issue or PR | `gh issue comment <n> --repo <r> --body-file -` | bot | `PostCommentUseCase`, `RecordDecisionUseCase` (copy) | comment URL on stdout | `gh issue view <n> --repo <r> --json comments` |
```

NEW:

```markdown
| Comment on an issue or PR | `gh issue comment <n> --repo <r> --body-file -` | bot | `PostCommentUseCase`, `RecordDecisionUseCase` (copy) | comment URL on stdout | `gh issue view <n> --repo <r> --json comments` |
| Assign a PR | `gh pr edit <n> --repo <r> --add-assignee <login>` | bot | `AnnounceSetupReadyUseCase` | exit code | — (adding the same assignee twice is harmless) |
```

The row sits after Comment because the two writes belong to one use case and run in that order: assign,
then comment. Identity is `bot`: the runner calls `GitHubGhApi`, which puts the App token in `GH_TOKEN`
(`github_gh_api.py:55-65`). The lookup cell follows the Ready row's form (`github.md:40`): the call is a
state write, and a repeat is harmless, so no lookup precedes it.

Boundary: the Commands table is the egress contract, and AC 2 (`epics.md:2562-2564`) names the assignment
without fixing a command. Adding a row records an operation; it changes no existing row.

Evidence: `check_gh.py:1-8` checks every `gh …` span in this table against the installed `gh`, so an
unwritten command is an unchecked command. `gh pr edit --help` lists `--add-assignee` and `--repo` (gh
2.103.0). The Open PR row already uses `--assignee` on create; no row assigns an existing PR.

#### G1.2 — `designs/04-egress-api/github.md:75` (the last row of Field sources)

OLD:

```markdown
| Merge gate check | JSON | `name: factory/graded` (DQ-1), `head_sha`, `status: completed`, `conclusion: success`, `external_id: merge:<pr>:<sha>`, `output.title` = grade, `output.summary` = checks passed | |
```

NEW:

```markdown
| Merge gate check | JSON | `name: factory/graded` (DQ-1), `head_sha`, `status: completed`, `conclusion: success`, `external_id: merge:<pr>:<sha>`, `output.title` = grade, `output.summary` = checks passed | |
| Assign a PR | `--add-assignee` | `user_github_login` (config `factory.user_github_login`, `config.py:56`) | always the User; the runner writes it, so the Agent gate `may_assign_user` does not apply (`github_writes.py:125-127`) |
```

Evidence: the table gives the source and rule for every flag whose value the Factory computes. Line 72
already does this for the issue `--assignee`; the PR assign is the same field with a different gate.

### G2 — `GitHubApi` lists `assign`

Tier: **detail**. Owning Story: **9.15** (plan T4). Blocks 9.15: **no**.

#### G2 — `designs/01-project-structure/shared-domain.md:132` (a substring of the `GitHubApi` row)

OLD:

```markdown
`comment(n, body, in_reply_to)`, `issue_comments(n)`
```

NEW:

```markdown
`comment(n, body, in_reply_to)`, `assign(n, login)`, `issue_comments(n)`
```

Signature in the protocol: `assign(self, number: int, login: str) -> None`, with the docstring
"`gh pr edit <n> --add-assignee <login>`: adding the same assignee twice is harmless" (plan T4). The list
keeps its short form, `n` for the PR number, as every other entry does.

Boundary: this row is the `GitHubApi` interface list; G1 is its outside-call counterpart. Both grow by one
entry for the same use case.

Evidence: the same line lists `comment`, `find_comment` and `ready_pr`; `github_api.py` holds no `assign`
(grep). `announce_setup_ready_usecase.py` cannot implement the interface without it.

### G3 — the delivery table matches the canon and the loop pattern

Tier: **detail**. Owning Story: **9.15** (plan T1, T2, T5). Blocks 9.15: **no** — `README.md:169` and
AD-6 `:236` carry the contract, and `timer_entries` decides the return type.

#### G3.1 — `designs/01-project-structure/modules.md:182` (the Returns cell)

OLD:

```markdown
routes no Agent (AD-23, AD-26) | `ClockResponse` |
```

NEW:

```markdown
routes no Agent (AD-23, AD-26) | — |
```

`—` is the table's form for a loop that answers nothing, as `AnnounceReleaseUseCase` (`modules.md:187`) and
`AnnounceRetroUseCase` (`modules.md:186`) already do. `execute_loop() -> None` is the house pattern
(`announce_release_usecase.py:56`).

Evidence: `ClockResponse` is defined only in `modules/clocks/models/responses/clock_response.py:6`, and no
file outside `modules/clocks` imports it (grep). `timer_entries` declares
`dict[str, dict[str, Callable[[], None]]]` (`delivery_module.py:19`), so a use case that returned
`ClockResponse` would not fit the entry it is registered in, and `delivery` would import another module's
model, which D18 forbids. The Story spec already fixes `execute_loop() -> None` (`spec-9-15:106-107`).

#### G3.2 — `designs/01-project-structure/modules.md:169` (the Writes list)

OLD:

```markdown
`run.state-changed` (`grading`, `merging`, `merged`)
```

NEW:

```markdown
`run.state-changed` (`building`, `grading`, `merging`, `merged`)
```

Evidence: canon row `README.md:169` names `Dev Agent, runner` for `claimed → building`; AD-6 `:236` says
"for such a run it writes the `building` move itself before the result". Plan T2 writes it inside
`ReadBuildResultUseCase`, which is this module. `RUN_STATE_MOVES` (`run.py:23`) allows only `"dev"` today,
so the table is the code that disagrees; T2 fixes the code.

#### G3.3 — `designs/01-project-structure/modules.md:181` (the Does cell)

OLD:

```markdown
Reads spec status, `git status` and `HEAD` vs `baseline_revision`;
```

NEW:

```markdown
Reads spec status, `git status` and `HEAD` vs `baseline_revision`, for every `building` run and for a
`claimed` run whose Dev session is live (R21); for a `claimed` run the head is the newest `branch.pushed`
after the claim, and the runner writes that run's `building` move before the result;
```

The rest of the cell (the `kind: setup` worktree read, `run.build-result`, the two rings) stays as written.

Evidence: AD-6 `:236` — "The runner reads every run in `building`, and a run in `claimed` whose Dev session
is live, because a fix-loop Dev may push without the `building` move (R21)". The head rule is plan T1.3:
`git HEAD` can name an unpublished commit, and the claim-time guard keeps a stale push out. Record kind,
key and shape are unchanged, so no schema edit follows.

### G4 — the Story spec names the lookup that can answer

Tier: **detail**. Owning Story: **9.15** (plan T5). Blocks 9.15: **no** — the plan already deviates, and
the AC does not fix a method.

#### G4 — `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md:117`

OLD:

```markdown
- Find the PR with `pull_for_commit(sha)`. Assign it to `user_github_login`
```

NEW:

```markdown
- Find the PR from the Story's newest `branch.pushed` record whose `sha` is the run's `validated_sha`:
  `find_pr(branch)` (`github_api.py:36`), then `read_pr(number)` must answer `OPEN` at that head. Assign it
  to `user_github_login`
```

The next lines (the `assign` signature, the comment, the key) stay as written. The prose in this spec
wraps near 100 columns.

Boundary: AC 2 (`epics.md:2562-2564`) says "assigns its Setup PR"; it names no lookup. The correction keeps
the AC satisfied and makes the sentence true of the shipped API.

Evidence:

- `pull_for_commit` (`github_gh_api.py:348-365`) keeps only entries that `_merged_into_staging`
  (`:766-782`) accepts, and that helper rejects every base but `staging`.
- A Setup PR targets `main` (AD-23 `:571`) and is open when the announce runs, so `pull_for_commit` answers
  `None` and the use case would skip every Story.
- `find_pr` (`github_api.py:36`, impl `github_gh_api.py:100-104`) answers the open PR whose head is the
  branch. The plan T5.4 adds the head check through `read_pr`, so a newer push waits for its own
  validation.
- `TC-9.15-01:97-99` already finds the PR by head SHA among open PRs, so the UAT needs no change.
- `pull_for_commit` keeps its other caller, `GradeReadinessUseCase` (a PR merged into `staging`); no edit
  there.

Adjacent observation, no clause: `spec-9-15:118` cites `shared/domain/entities/config.py:47` for
`user_github_login`; the field is at `config.py:56`. A builder finds it either way; correct it in the same
pass if the line is already open.

## 5. Implementation handoff

Scope: minor. Developer agent, after the User approves the proposal.

Order: G1.1 → G1.2 → G2 → G3.1 → G3.2 → G3.3 → G4. G1 and G2 first, because the 9.15 build reads them
as its interface; G4 last, because T5 reads the corrected sentence.

Then run, from the `designs/` folder:

```sh
python3 tools/check_gh.py
python3 tools/check_states.py
```

`check_gh.py` must report `problems 0` and `commands 34`. `check_states.py` must report the same edge counts
as before, since `README.md` is untouched. Then the four repo gates (`AGENTS.md` §9) as usual.

Success criteria:

- `check_gh.py` passes and names 34 commands.
- `grep -n "add-assignee" designs/04-egress-api/github.md` returns two rows (Commands and Field sources),
  and its flags exist in the installed `gh`.
- `grep -n "assign(n, login)" designs/01-project-structure/shared-domain.md` returns line 132.
- `grep -n "ClockResponse" designs/01-project-structure/modules.md` returns nothing.
- `modules.md:169` names `building`; `:181` names the live-claimed read and the pushed head.
- `grep -n "pull_for_commit" spec-9-15…` returns nothing; `find_pr` appears at `:117`.
- `git diff --name-only` lists only the four documents above.

## 6. Checklist record

| Section | Result |
| --- | --- |
| 1. Trigger and context | Done — plan-9-15 §7.1–§7.4, four gaps, evidence above |
| 2. Epic impact | Done — Epic 9 unchanged, no re-slice, 9.16 and 9.20 untouched |
| 3. Artifact conflicts | Done — three design files, one spec sentence; PRD and spine none |
| 4. Path forward | Done — direct adjustment, low effort, low risk |
| 5. Proposal content | Done — this document |
| 6. Final review | Open — awaits the User's approval to apply |
