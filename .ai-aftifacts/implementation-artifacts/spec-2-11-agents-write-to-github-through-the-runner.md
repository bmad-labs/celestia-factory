---
title: 'Story 2.11: Agents write to GitHub through the runner'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/error-codes.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.push.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.pr.open.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.comment.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.issue.open.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
deferred:
  - summary: >-
      No Story writes `worktrees.json` yet (AD-8 gives it to `ReconcileRunsUseCase`, a later Epic). This Story
      finds the caller's worktree from the AD-8 layout in the work clone, so a Lab worktree that is not on disk
      is `CF206` rather than a registry lookup.
    evidence: |-
      `01-project-structure/modules.md` `delivery.ReconcileRunsUseCase` writes `worktrees.json`;
      `shared/domain/rules/agent_command_catalog.py:1270` already names the file, and no module writes it.
      `modules/github_writes/usecases/own_branch.py` builds `<work>/<role>`, `<work>/lab-<n>/validator` and, for a
      Dev Agent, the `<work>/lab-<n>/story-*` folder that `own_branch` matches with the branch.
    location: runtime/celestia/modules/github_writes/usecases/own_branch.py
    severity: medium
  - summary: >-
      `CF104` is never answered: `github_writes` writes no `.factory/` record of its own (modules.md), so the
      only idempotency source is the GitHub lookup, and a found object is returned. A reused request id with
      other words returns the first object instead of refusing.
    evidence: |-
      `01-project-structure/modules.md` `github_writes` "no `.factory/` record of their own"; the four
      `agent.*.md` error tables still list `CF104`; `RecordRepository.find_by_request_id` needs a record.
    location: runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py
    severity: low
  - summary: >-
      `github.md` asks for a `health.digest` problem after a second `401`. This Story raises `CF502` and stops
      there: the health digest is the 15-minute script's record (`RunHealthDigestUseCase`, `clocks`), and no
      module writes a problem for a GitHub refusal yet.
    evidence: |-
      `04-egress-api/github.md` "Answer handling" row `exit 4, or HTTP 401`; `modules/clocks` has
      `RunHealthDigestUseCase` only.
    location: runtime/celestia/shared/api/impl/github_gh_api.py
    severity: low
  - summary: >-
      `GITHUB_CALL_TIMEOUT` and `RUNNER_ANSWER_TIMEOUT` are both 30 s, so a `gh` timeout answers `CF501` at
      the runner just after the CLI has answered `CF601`. The Agent's retry with the same request id is still
      safe, but it never sees `CF501` from the CLI.
    evidence: |-
      `constants/timings.py` `GITHUB_CALL_TIMEOUT` (30 s) and `RUNNER_ANSWER_TIMEOUT` (30 s); TC-2.11-05 reads
      `CF501` with `rpc.py`, and `celestia comment` with the same queued timeout answered `CF601`.
    location: runtime/celestia/shared/domain/constants/timings.py
    severity: medium
  - summary: >-
      An Agent's own `git commit` takes the User's identity from `~/.gitconfig`; AD-14 wants the Factory bot as
      author. The Role skills add the two trailers, but no Story sets `GIT_AUTHOR_*`/`GIT_COMMITTER_*` in the
      session environment.
    evidence: |-
      AD-14 "Commits: author `<bot-slug>[bot]` … No `Co-authored-by` for Agents"; `session_environment()` sets
      no git identity, `GitCliApi` isolates only the runner's own calls (`GIT_CONFIG_GLOBAL=/dev/null`), and a
      commit in the UAT worktree succeeded with the machine's own user.
    location: runtime/celestia/shared/domain/rules/session_environment.py
    severity: medium
---

<intent-contract>

## Intent

**Problem:** the four GitHub write commands are in the command catalog, print their contracts, and answer JSON-RPC "method not found". No Agent can push a branch, open a PR, comment or open an issue, so the Factory writes nothing on GitHub, every PR is the User's own work, and no body carries the Agent marker FR-19 asks for. The three `factory:*` labels exist nowhere, and a commit made by an Agent carries no `Factory-Agent` trailer.

**Approach:** a new `github_writes` module with one controller (`agent.push`, `agent.pr.open`, `agent.comment`, `agent.issue.open`) and one use case per entry. A pure rule module, `shared/domain/rules/github_writes.py`, holds the body shape (header, text, marker), the outside-action key (AD-16), the PR kind's base and author (AD-23), which Roles own which branch kind, and who may assign the User. A new `GitHubApi` interface and its `GitHubGhApi` adapter run `gh` with the App token and the Factory `GH_CONFIG_DIR`, the body on stdin, the two retries `github.md` names, and one runner-wide write gate. `StartFactoryUseCase` creates the three labels at start. Every Role skill gains one short commit-trailer section.

## Boundaries & Constraints

**Always:** the caller's fixed id, Role and display name come from the bound process tree and the registry, never from input (`CF207`). A body is `**[<display name> · <Role>]**`, blank line, the caller's text, blank line, `<!-- factory-agent=<fixed id>; key=<key> -->`. The PR base comes from the kind: `story`, `plan`, `retro` → `staging`; `blueprint`, `proposal`, `setup` → `main`. Every write looks its key up first and returns the object it finds. Writes go one at a time, at least one second apart, through one gate in the adapter. `401` renews and retries once; a rate limit waits at most 60 s and then `CF501`; another refusal is `CF502` with GitHub's message; a timeout or a server fault is `CF501`. A push runs `git -C <caller's worktree> push origin HEAD:refs/heads/<own branch>`. The labels are created with `--force`, and a failure is logged, never a start refusal.

**Never:** a token in argv or in a log; a `.factory/` record for a GitHub write; a base the Agent chose; a second write while one is in flight; a GitHub call before `CF207`, `CF101`, `CF201` or `CF206`; edits to `epics.md`, `sprint-status.yaml`, `designs/`, `_bmad/`, `.claude/skills/`, `.agents/skills/` or `_input/`; a hand edit inside the generated command block of a Role skill.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Own branch | `po`, worktree on `plan/uat` | push from `work/po`, `{branch, sha}` | — |
| Another Role's branch | `po` names `retro/uat` | nothing pushed | `CF206` |
| Branch not in the worktree | `po` names `plan/other` | nothing pushed | `CF206`, names `git switch -c` |
| No worktree of its own | a Review Lead pushes | nothing pushed | `CF206` |
| Rejected push | origin moved under the branch | nothing moved | `CF503` |
| Plan PR | `plan/uat` | `gh pr create --base staging` | — |
| Blueprint PR | `blueprint/uat` | `gh pr create --base main` | — |
| PR of another Role's kind | Architect asks `plan` | nothing written | `CF201` |
| PR the lookup finds | open PR on the branch | returns it, no write | — |
| Plain comment | PR 42 | `gh issue comment 42 --body-file -` | — |
| Thread reply | PR 42, `in_reply_to` 1001 | `gh api …/comments/1001/replies --input -` | — |
| Reply on an issue | `target: issue`, `in_reply_to` | nothing written | `CF101` |
| Release issue | DM, `factory:release`, `assign_user` | `--label`, `--assignee <login>` | — |
| Dev assigns the User | `assign_user: true` | nothing written | `CF201` |
| Issue the key finds | the body carries the key | returns it, no write | — |
| `gh` answers `401` | once | renews, retries once, success | second `401`: `CF502` |
| Rate limit | `retry-after` 3 | waits 3 s, retries, success | second limit: `CF501` |
| Other `403`, `404`, `422` | GitHub's message | nothing written | `CF502` |
| Timeout, `5xx`, no `gh` | — | nothing written | `CF501` |
| Two writes in a row | any two Agents | at least 1 s apart | — |
| Label refused at start | `gh` says no | start goes on, one warning per label | — |

</intent-contract>

## Code Map

**New — domain**
- `shared/domain/apis/github_api.py` — `GitHubApi`: `create_label`, `find_pr`, `open_pr`, `find_comment`, `comment`, `find_issue`, `open_issue`.
- `shared/domain/types/github_objects.py` — `NewPullRequest`, `PullRequest`, `Comment`, `NewIssue`, `Issue`.
- `shared/domain/rules/github_writes.py` — `ROLE_TITLES`, `PR_BASES`, `PR_KIND_ROLES`, `BRANCH_PREFIXES`, `ASSIGN_USER_ROLES`, `agent_header`, `agent_marker`, `body_for`, `outside_action_key`, `pr_base`, `may_open_kind`, `may_assign_user`, `own_branch`.
- `shared/domain/constants/labels.py` — `FACTORY_LABELS`.
- `shared/domain/constants/timings.py:29`, `:31` — `GITHUB_WRITE_INTERVAL`, `GITHUB_RATE_LIMIT_WAIT`.

**New — `GitHubGhApi`**
- `shared/api/impl/github_gh_api.py` — the `gh` argv, the env, the two retries, the 60 s cap, the pace gate, the URL and comment-id parsers.

**New — `github_writes` module**
- `modules/github_writes/github_writes_controller.py`, `github_writes_module.py` — the four JSON-RPC entries.
- `modules/github_writes/models/requests/{agent_call,push_branch_request,open_pull_request_request,post_comment_request,open_issue_request}.py`.
- `modules/github_writes/models/presenters/{push,pull_request,comment,issue}_presenter.py`.
- `modules/github_writes/usecases/{push_own_branch,open_pr,post_comment,open_issue}_usecase.py`, `usecases/own_branch.py` (which worktree, which branch), `usecases/__init__.py` (`USE_CASES`), `usecases/fakes.py`.

**Changed**
- `modules/control/usecases/start_factory_usecase.py:21`, `:60`, `:79`, `:104`, `:117` — the `GitHubApi` import, the dependency, its field, the label call before the launches, and `_create_labels`.
- `apps/runner_app.py:43-48`, `:116`, `:136`, `:197`, `:313-314`, `:446-451`, `:478`, `:709` — the module imports, `GitHubGhApi` and `GitHubApi`, the `github` factory on `OutsideCalls`, one `RenewAppTokenUseCase` for the timer and the `401`, the controller, and the RPC table.
- `skills/factory-*/SKILL.md` (7) — the `## Commit trailers` section, outside the generated block.

**Read-only evidence**
- `shared/common/utils/with_token.py` — the existing renew-and-retry-once helper the push uses.
- `shared/api/impl/git_cli_api.py:153` `push` — already `HEAD:refs/heads/<branch>`.
- `modules/publishing/usecases/renew_app_token_usecase.py` — the one renewal entry over `AppTokenApi.renew()`.
- `shared/domain/rules/record_files.py:18` `LAB_AGENT` — the Lab Agent id pattern.

## Tasks & Acceptance

**Execution:**
- `shared/domain/rules/github_writes.py` — the body, the key, the kind map, the branch walls.
- `shared/domain/apis/github_api.py`, `types/github_objects.py` — the port and its objects.
- `shared/api/impl/github_gh_api.py` — `gh` argv, env, retries, pace, parsers.
- `modules/github_writes/…` — requests, presenters, the four use cases, the worktree helper, controller and module.
- `modules/control/usecases/start_factory_usecase.py` — the three labels, logged on refusal.
- `apps/runner_app.py` — the `github` factory, the renewal, the controller, the RPC table.
- `skills/factory-*/SKILL.md` — the trailers; leave the generated block.
- Tests beside each subject, plus the UAT cases and this run.

**Acceptance Criteria:**
- Given an Agent runs `celestia push`, then the runner pushes `HEAD:refs/heads/<own branch>` from the caller's worktree, another branch is `CF206`, and a rejected push is `CF503`.
- Given `celestia pr open`, `celestia comment` (also in a review thread) or `celestia issue open`, then the runner runs the `gh` command of `04-egress-api/github.md` with the App token and the Factory `GH_CONFIG_DIR`, the body on stdin, starting with `**[<display name> · <Role>]**` and ending with `<!-- factory-agent=<fixed id>; key=<outside-action key> -->`; it looks the key up first and returns the existing object; the PR base comes from the kind; writes go one at a time, at most one per second.
- Given `gh` fails, then `401` renews the token and retries once, a rate limit waits up to 60 s and then `CF501`, another refusal is `CF502` with GitHub's message, and a timeout is `CF501`.
- Given an Agent commits in its worktree, then its Role skill adds `Factory-Agent: <fixed id>` and `Factory-Role: <role>` and no `Co-authored-by`.
- Given the Factory starts, then `factory:story`, `factory:escalation` and `factory:release` exist.

## Design Notes

**What the design did not settle, and what this Story decides.**

1. **The outside-action key's third part.** AD-16 names `<kind>:<story-or-pr>:<sha-or-seq>` and no source for
   it. The key uses the first 12 hex characters of the SHA-256 of the request id: a retry sends the same id, so
   it computes the same key. The kind is `pr`, `comment` or `issue`; the middle part is the branch, the
   `<target>-<number>`, or the caller's fixed id for an issue.
2. **The lookup per write.** `shared-domain.md` lists one `find_by_key(key)`; `github.md` names a different
   lookup per row, and its fields. The port follows the rows (`find_pr(branch)`, `find_comment(number, key,
   review_thread)`, `find_issue(key)`), because a PR is found by its head branch and a comment by its body.
3. **The caller's worktree.** No snapshot holds it yet (see the deferred item). The rule uses the AD-8 layout:
   `<work>/<role>` for a shared Agent, `<work>/lab-<n>/validator` for a Validator, and, for a Dev Agent, the
   `<work>/lab-<n>/story-<id>` whose id the branch names — a Lab keeps a parked Story's worktree beside the
   active one, so the branch, not the folder count, picks it. A Role without one is `CF206`, as the Story
   brief allows.
4. **Own branch.** A branch is the caller's own when its prefix is one AD-23 gives the Role (`plan/`,
   `blueprint/`, `retro/`, `proposal/`, `story/<own id>-`) **and** it exists in the caller's worktree. Both
   checks are needed: the prefix alone lets an Agent push a branch it never made, and existence alone lets a PO
   push another Role's branch. A Review Lead and an App Validator own no branch.
5. **The Role word of the header.** The Term Set names Agents, not Roles, and no display name exists for a
   Role. The header uses a fixed title per Role: `PO`, `Architect`, `Delivery Manager`, `Review Lead`,
   `Operations Director`, `Dev Agent`, `App Validator`.
6. **The 401 path and `RenewAppTokenUseCase`.** The runner app builds one `RenewAppTokenUseCase(app_token)` and
   hands its `execute` to `GitHubGhApi` as the renew callable, so the 55-minute timer and a refused token go
   through the same object; importing a `publishing` use case into an adapter would break D18. `celestia push`
   renews through `with_token`, the existing helper that renews the same `AppTokenApi` and runs the call once
   more.
7. **`CF104`.** It is not answered (see the deferred item): with no record, the lookup is the idempotency source,
   and a found object is returned rather than refused.
8. **The pace gate.** It lives in `GitHubGhApi`, one instance per runner, with a lock and a monotonic stamp:
   the gate covers the whole runner, not one Agent, and looks up nothing. A retry passes the gate again.
9. **A refused label never refuses a start.** Each call is caught on its own, so one failure still lets the other
   two run, and the start goes on with a warning per label.
10. **`find_issue` needs the App slug.** `gh issue list --app` takes it, and `AppTokenApi.identity()` caches it
    in `registry/app-identity.json`; a start that could not reach GitHub still reads the cached identity.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass
- `uv run --no-project tools/render_agent_commands.py --check` — expected: no drift
- `python3 tools/check_gh.py` from `designs/` — expected: no problem

**UAT:** `tests/uat/testcases/TC-2.11-*.md`, run folder `tests/uat/run/2026-11-01-15`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 702 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed!
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 2090 passed in 11.60s
- `node --test "installer/**/test_*.mjs"`: 36 tests, 36 pass, 0 fail
- `uv run --no-project tools/render_agent_commands.py --check`: exit 0, no output
- designs `python3 tools/check_gh.py`: `commands 25, subcommands 15, problems 0`

**UAT (2026-11-01, `tests/uat/run/2026-11-01-15`):**
- TC-2.11-01 PASS: `plan/uat` reached origin at the worktree HEAD; `retro/uat` and `plan/other` were `CF206`,
  exit 3, and moved nothing.
- TC-2.11-02 PASS: the Plan PR was created with `--base staging`, `GH_TOKEN=uat-token-1` and
  `GH_CONFIG_DIR=$FACTORY_HOME/gh`; the body held the PO header and the marker; the retry found PR 42 without a
  second create; the Blueprint PR used `--base main`; `CF201` and `CF206` reached no `gh` call.
- TC-2.11-03 PASS: the comment and the review-thread reply ran the two `gh` commands, with the marker; the retry
  answered 1003 and posted nothing; `in_reply_to` on an issue was `CF101`, exit 2.
- TC-2.11-04 PASS: the issue carried `factory:release` and `octocat`; the retry found issue 60 through
  `--app celestia-factory`; the Dev Agent's assign request was `CF201`, exit 3.
- TC-2.11-05 PASS: `401` renewed (`uat-token-1` → `uat-token-2`) and the write went through; the rate limit
  retried and succeeded; the other `403` was `CF502` with GitHub's words, exit 1; the timeout was `CF501` after
  30.07 s.
- TC-2.11-06 PASS: two writes from the DM and the Architect were 1.04 s apart, each signed with its own name.
- TC-2.11-07 PASS: all seven skills hold the section and the two trailers, the ban names `Co-authored-by` once,
  and the renderer exited 0.
- TC-2.11-08 BLOCKED: the labels need a full `celestia start` (the User's App, keychain, product repo).
- TC-2.11-09 PASS: the diverged branch answered `CF503`, exit 1, origin did not move, and the commit stayed in
  the worktree.

**Tests added (70 functions):**
- `shared/domain/rules/test_github_writes.py` (9): the body shape, the Role titles, the marker, the key's
  stability, the bases, the kind authors, the assign Roles, the own branches, the refusals.
- `shared/api/impl/test_github_gh_api.py` (24): the env and the token, `--repo` versus `gh api`, the stdin body,
  the three lookups, the URL and comment-id parsers, the review reply, the labels and assignee, `401` twice, the
  `retry-after` wait, the 60 s cap, a second rate limit, three refusals, a `5xx`, a timeout, no `gh`, the pace,
  and no wait after a second.
- `modules/github_writes/usecases/test_push_own_branch_usecase.py` (10): the push and its worktree, another
  Role's branch, a missing branch, no worktree, a Dev's own Story, another Story, `CF503`, the renew, `CF207`,
  the work path.
- `modules/github_writes/usecases/test_open_pr_usecase.py` (7): the Plan and Blueprint bodies and bases,
  `CF201`, `CF206`, the found PR, a Story PR with no `story_id`, `CF207`.
- `modules/github_writes/usecases/test_post_comment_usecase.py` (6): the body and key, the lookup targets, the
  thread reply, the found comment, `CF101`, `CF207`.
- `modules/github_writes/usecases/test_open_issue_usecase.py` (5): the body, labels and no assignee, the
  assignee, `CF201`, the found issue, `CF207`.
- `modules/github_writes/test_github_writes_controller.py` (4) and `test_github_writes_module.py` (2): the four
  answer shapes, the method list, the User refused with `CF207` on all four.
- `modules/control/usecases/test_start_factory_usecase.py` (2): the three labels in order, and a start that goes
  on and warns when a label is refused.
- `apps/test_runner_app.py` (1): `agent.issue.open` over the socket, with the bound display name in the body.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the leader
reviews the diff and commits.

Summary: the four GitHub write commands now run. `celestia push` pushes the caller's own branch from its own
worktree; `celestia pr open`, `celestia comment` and `celestia issue open` run the `gh` commands of
`04-egress-api/github.md` with the App token and the Factory `GH_CONFIG_DIR`, the body on stdin, the Agent header
and the hidden marker, the key found before the write, the base from the PR kind and one write per second across
the runner. A `401` renews once, a rate limit waits up to 60 s, any other refusal is `CF502` with GitHub's words
and a timeout is `CF501`. The start makes the three labels, and every Role skill carries the two commit trailers.

Files changed:
- `runtime/celestia/shared/domain/apis/github_api.py`, `types/github_objects.py`, `rules/github_writes.py`,
  `constants/labels.py`, `constants/timings.py` — the port, its objects, the pure rules, the labels and the two
  timings.
- `runtime/celestia/shared/api/impl/github_gh_api.py` — the adapter.
- `runtime/celestia/modules/github_writes/` — the module: controller, module, five requests, four presenters,
  four use cases, the worktree helper, the fakes.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py` — the labels.
- `runtime/celestia/apps/runner_app.py` — the `github` factory, the one renewal, the controller, the RPC table.
- `skills/factory-*/SKILL.md` (7) — the commit-trailer section.
- `runtime/celestia/**/test_*.py` — 70 test functions; `tests/uat/` — nine cases, the plan rows, the run in
  `2026-11-01-15`.

Review findings: no review subagent is available in this harness, so the pass is a self-review; the smells read
on the diff are in the Review Triage Log.

Residual risks: no `worktrees.json` yet (deferred, medium); `CF104` is never answered (deferred, low); the
`health.digest` problem after a second `401` is not written (deferred, low); the CLI gives up at the same 30 s a
`gh` timeout needs (deferred, medium); an Agent's commit carries the User's git identity, not the bot's
(deferred, medium). TC-2.11-08 needs a real start, so the User runs it.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 4 findings — high 0, medium 0, low 4, false 0, maybe-false 0, accepted 4
- findings:
  - `[accepted]` **Long Parameter List:** `NewIssue` and `NewPullRequest` carry four to five fields each. They
    are the port's input objects; a builder would hide the `gh` flag mapping the adapter owns.
  - `[accepted]` **Duplicated Code:** the four use cases each resolve the display name and compose a body. Each
    composes a different text (summary plus body, comment text, issue body) through the one `body_for`, and the
    name lookup is one shared helper, so the duplicate is one line per use case.
  - `[accepted]` **Primitive Obsession:** the PR kind and the comment target stay `str` values, as the schemas
    and every other module keep them; the kind maps are the only readers.
  - `[accepted]` **Message Chains:** `config.load().factory.user_github_login` reaches two levels. The config
    entity has no getter for one setting, and the other modules read the same chain.
