# Sprint Change Proposal — the building row opens on a record that exists

- Date: 2026-12-06
- Status: Proposed. Not applied. Waiting for the User's decision (Option A, Option B, or discuss).
- Trigger: Story 9.20 planning, `spec-9-20:116` ("The push is the `celestia push` record for the Story branch")
  against `09-story-pipeline/obligations.md:21` ("a pushed Story head with no `run.build-result`").
- Mode: Batch.
- Scope: Minor. One technical-design contract, one Story, no Epic or acceptance-criterion change.

## 1. Issue Summary

The `building` obligation row has no opening record. Its trigger names "a pushed Story head", and
`spec-9-20:116` says that push is "the `celestia push` record". No such record kind exists, so a
runner that derives the ledger from the records (`ARCHITECTURE-SPINE.md:618`) cannot open the row.

`agent.push` succeeds and leaves no `.factory/` record. The design says so twice:
`designs/01-project-structure/modules.md:337` ("no `.factory/` record of their own") and
`designs/09-story-pipeline/obligations.md:33-34` ("some writes (`push`, …) leave no `.factory` record").
The catalog confirms it: `runtime/celestia/shared/domain/rules/record_catalog.py:66-70` holds only
`run.state-changed` and `run.build-result` under `run-state`, and no push kind exists anywhere in
the 43 kinds (`:10-154`).

### Evidence

| Statement | Evidence |
| --- | --- |
| No push record kind exists | `runtime/celestia/shared/domain/rules/record_catalog.py:10-154` — no `push` kind; the generated file comes from `02-factory-records/_catalog.json` |
| The push path writes nothing | `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:33-43` — reads `ref_sha`, returns `PushPresenter`, appends no record |
| The design states the absence | `designs/01-project-structure/modules.md:337` — "no `.factory/` record of their own"; `designs/09-story-pipeline/obligations.md:33-34` — "`push` … leave no `.factory` record" |
| The ledger must be records-only | `ARCHITECTURE-SPINE.md:618` — "The ledger is a projection of the records, rebuilt on every runner loop, never a store of its own" |
| The spec assumes the record exists | `spec-9-20:114-116` — "`run:<story>:building:<push record id>` … `push + build_result_wait_min`. The push is the `celestia push` record" |
| The other trigger available is the `building` move | `designs/README.md:168`; `spec-9-15:94-100` — the runner writes `claimed → building` for a live Dev's pushed head |

### Why this is not a 9.15 problem

Story 9.15 makes the runner write the `building` move for the R21 shape, and widens the reader to a
`claimed` run with a live Dev (`spec-9-15:82-102`). It records a move; it does not record the push.
Its AC 1 stays correct under both options.

## 2. Options

### Option A (recommended) — the push writes one record

`agent.push` appends one `branch.pushed` record on success: `branch`, `sha`, optional `story_id`, plus
the envelope's `agent` and `time`. The `building` row opens on it. The ledger stays a projection of
the records, the trigger is the one the design already names, and Story 9.15 can read the pushed head
from the same record later.

`story_id` is not in the brief ("branch, head SHA, agent, time"). It is needed: a Story id may hold
hyphens or a dot, and the branch slug cannot be split off it — the rule's own docstring says so
(`shared/domain/rules/story_worktree.py:27-31`). `story_id_of(worktree)` answers it from the worktree
the push already resolved (`:34-45`), and answers `""` for a shared Agent's branch, so a PO plan push
opens no Story row.

A Story may be pushed more than once before its result is read. The newest push is the open row; a
newer `branch.pushed` of the same Story supersedes the older row. This keeps AD-26's "opens with one
record, closes with the first settling record" and stops a stale head from ringing a healthy build.

### Option B — the building row opens on the `building` move

One clause. `run.state-changed` `to: building` already exists; the Dev writes it at boot and 9.15's
runner writes it for the R21 shape. Cost: the deadline counts from the start of the build, so a
normal build longer than `build_result_wait_min` (10 min) rings the Dev and raises a health problem
for a healthy build. Two smaller faults: the `building` move's `sha` is optional
(`02-factory-records/P_RUN_STATE.schema.json:36-39`; only `claimed` requires it), so "settled at that
head" has no head to compare; and in the R21 evidence the move did not exist at all until 9.15, so
the row would open only after the push was already missed.

## 3. Option A — clauses

Seventeen clauses. Approval tier: technical-design contract (a new record kind; stored-data signature).
Owning Story: 9.20 for every clause. "Blocks 9.20" means the clause must land before 9.20's
building-row test can pass.

### A1. `designs/02-factory-records/_catalog.json:1358-1360` — new kind entry (source)

Insert before the `holdout.result` entry, which starts at `:1358`.

OLD:

```json
  {
    "kind": "holdout.result",
    "name": "Holdout Result",
```

NEW:

```json
  {
    "kind": "branch.pushed",
    "name": "Branch Pushed",
    "path": "pushes.jsonl",
    "class": "log",
    "schema": "P_BRANCH_PUSHED",
    "writer": "runner, for the caller's `celestia push` (`agent.push`)",
    "module": "github_writes",
    "when": "An Agent pushed its own branch to GitHub and the runner has the head SHA (AD-8, AD-26).",
    "readers": "The obligation sweep (the `building` row).",
    "requirements": "AD-8, AD-14, AD-26",
    "examples": [
      {
        "title": "A Dev pushes the Story branch",
        "message": {
          "id": "0199a6f0-0104-7000-8000-000000000104",
          "time": "2026-12-06T03:27:41Z",
          "agent": "lab-1-dev",
          "kind": "branch.pushed",
          "request_id": "lab-1-dev:push:1-2:2fde47a1",
          "branch": "story/1-2-login-lockout",
          "sha": "2fde47a1e5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0",
          "story_id": "1-2"
        }
      }
    ],
    "errors": [
      [
        "Reader gets an unknown `kind` or field",
        "Ignore it",
        "\u2014"
      ],
      [
        "Writer repeats a `request_id` with the same fields",
        "Return the first record; write nothing",
        "\u2014"
      ],
      [
        "Writer repeats a `request_id` with different fields",
        "Refuse",
        "`CF104`"
      ]
    ]
  },
  {
    "kind": "holdout.result",
    "name": "Holdout Result",
```

Why: the catalog is the only source of kinds (`02-factory-records/README.md:85`). Blocks 9.20: yes.

### A2. `designs/02-factory-records/P_BRANCH_PUSHED.schema.json` — new payload schema (source)

NEW file:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "P_BRANCH_PUSHED.schema.json",
  "title": "P_BRANCH_PUSHED",
  "description": "A branch an Agent pushed with `celestia push` (AD-8, AD-26)",
  "type": "object",
  "required": [
    "branch",
    "sha"
  ],
  "properties": {
    "branch": {
      "type": "string",
      "minLength": 1
    },
    "sha": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/sha"
    },
    "story_id": {
      "$ref": "../06-data-modeling/_common.schema.json#/$defs/storyId",
      "description": "The Story whose worktree pushed; absent for a shared Agent's branch"
    }
  }
}
```

Blocks 9.20: yes.

### A3. `designs/README.md:109` — canon record catalog row

OLD:

```
| `run.build-result` | `runs/<story-id>/state.jsonl` | log | runner | The runner read a Lab run result from the spec, `git status` and `HEAD` (AD-6) |
```

NEW:

```
| `run.build-result` | `runs/<story-id>/state.jsonl` | log | runner | The runner read a Lab run result from the spec, `git status` and `HEAD` (AD-6) |
| `branch.pushed` | `pushes.jsonl` | log | runner, for the caller's `celestia push` | An Agent pushed its own branch; the head SHA is in the record (AD-8, AD-26) |
```

Blocks 9.20: yes, the canon is read before the build.

### A4. `designs/01-project-structure/modules.md:337` — `github_writes` writes row

OLD:

```
| Writes | GitHub objects with the bound id marker; no `.factory/` record of their own |
```

NEW:

```
| Writes | GitHub objects with the bound id marker; one `branch.pushed` for each successful `agent.push` (`pushes.jsonl`) |
```

Blocks 9.20: no (documentation of the code A15 adds).

### A5. `designs/01-project-structure/modules.md:341` — `PushOwnBranchUseCase` row

OLD:

```
| `PushOwnBranchUseCase` | `agent.push` | Own branch only (`CF206`); `HEAD:refs/heads/<branch>` | `PushResponse` |
```

NEW:

```
| `PushOwnBranchUseCase` | `agent.push` | Own branch only (`CF206`); `HEAD:refs/heads/<branch>`; appends one `branch.pushed` keyed by the call's `request_id` | `PushResponse` |
```

Blocks 9.20: no.

### A6. `designs/09-story-pipeline/obligations.md:21` — the building row

OLD:

```
| `run:<story>:building:<record id>` | a pushed Story head with no `run.build-result` | the Lab's Dev Agent | `run.build-result` at that head | `build_result_wait_min` after the push |
```

NEW:

```
| `run:<story>:building:<push record id>` | the newest `branch.pushed` of a Story with no `run.build-result` at its `sha` | the Lab's Dev Agent | `run.build-result` at that `sha`, or a newer `branch.pushed` of the same Story | `build_result_wait_min` after the push record |
```

Blocks 9.20: yes.

### A7. `designs/09-story-pipeline/obligations.md:32-34` — outcome list drops `push`

OLD:

```
An outcome is any of these, between the session's last `Stop` and now (RD-14). The runner marks each one in the
session's registry entry as it happens, because some writes (`push`, `pr open`, `comment`, `issue open`) leave no
`.factory` record:
```

NEW:

```
An outcome is any of these, between the session's last `Stop` and now (RD-14). The runner marks each one in the
session's registry entry as it happens, because some writes (`pr open`, `comment`, `issue open`) leave no
`.factory` record:
```

Blocks 9.20: no (it is true only once A15 lands; land both together).

### A8. `.ai-aftifacts/specs/spec-factory-reliability/reliability-decisions.md:102-105` — RD-14

OLD:

```
- Since the session's last `Stop`: a successful `celestia` write call, a `channel.message` from its
  `SendMessage`, or `turn.ended` `next: none` from `celestia turn done --reason`. The runner marks each in the
  session's registry entry, because `push`, `pr open`, `comment` and `issue open` leave no `.factory` record.
  The Agent chooses which; the runner judges only that one exists (AD-26).
```

NEW:

```
- Since the session's last `Stop`: a successful `celestia` write call, a `channel.message` from its
  `SendMessage`, or `turn.ended` `next: none` from `celestia turn done --reason`. The runner marks each in the
  session's registry entry, because `pr open`, `comment` and `issue open` leave no `.factory` record; `push`
  writes `branch.pushed`. The Agent chooses which; the runner judges only that one exists (AD-26).
```

Blocks 9.20: no. This is a decision register, not the spine; the User approves it with the rest.

### A9. `spec-9-20:102-103` — the rule reads the pushes log

OLD:

```
- **Run rows.**
  - Read `runs/*/state.jsonl` (the glob is in `run_health_digest_usecase.py:67`).
```

NEW:

```
- **Run rows.**
  - Read `runs/*/state.jsonl` (the glob is in `run_health_digest_usecase.py:67`) and `pushes.jsonl` for the
    `branch.pushed` records the building row opens on.
```

Blocks 9.20: yes.

### A10. `spec-9-20:114-116` — the building row note names the kind

OLD:

```
- **Building row (R21).** A pushed Story head with no `run.build-result` at that head opens
  `run:<story>:building:<push record id>`, owned by the Lab's Dev, with the deadline
  `push + build_result_wait_min`. The push is the `celestia push` record for the Story branch.
```

NEW:

```
- **Building row (R21).** The newest `branch.pushed` record whose `story_id` is the Story, with no
  `run.build-result` at its `sha`, opens `run:<story>:building:<push record id>`, owned by the Lab's Dev,
  with the deadline `push time + build_result_wait_min`. A newer push of the Story supersedes the row.
```

Blocks 9.20: yes.

### A11. `designs/03-ingress-api/_api.json:3628` — the push description

OLD:

```json
    "description": "Push your own worktree branch to GitHub with the Factory identity.",
```

NEW:

```json
    "description": "Push your own worktree branch to GitHub with the Factory identity, and write one branch.pushed record.",
```

Blocks 9.20: no. The input and output schemas of `agent.push` do not change.

### A12. `tools/render_record_catalog.py:59-60` — the read-name join

The renderer owns the join from a read name to its kinds, and refuses a log kind no name serves
(`:148-162`). Without this line the renderer fails.

OLD:

```python
    "obligations": ("obligation.overdue",),
}
```

NEW:

```python
    "obligations": ("obligation.overdue",),
    "pushes": ("branch.pushed",),
}
```

The rendered entry must be
`{"name": "pushes", "kinds": ("branch.pushed",), "root": "factory", "path": "pushes.jsonl"}`:
the catalog path `pushes.jsonl` is a factory-root file, so `runtime_path` (`:105-119`) answers
`factory` and the plain path. The renderer runs from the repository root, not from `designs/`:
`uv run --no-project tools/render_record_catalog.py`.

Blocks 9.20: yes, no build starts until the catalog renders.

### A13. `runtime/celestia/shared/files/repositories/test_schemas.py:58-60` — kind count

OLD:

```python
def test_should_know_the_43_catalog_kinds_when_the_record_schemas_are_read():
    # Arrange
    expected_count = 43
```

NEW:

```python
def test_should_know_the_44_catalog_kinds_when_the_record_schemas_are_read():
    # Arrange
    expected_count = 44
```

Blocks 9.20: yes, it is a test of the shipped copies.

### A14. `runtime/celestia/modules/github_writes/models/requests/push_branch_request.py:13-20` — carry the call key

`agent.push` requires `request_id` in its input (`designs/03-ingress-api/_api.json:3629-3646`), and the
sibling request classes already carry it (`open_pull_request_request.py:28`, `:59`).
`PushBranchRequest` drops it, so the use case has no key for the record.

OLD:

```python
    agent_id: str
    role: Role
    branch: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> PushBranchRequest:
        call = bound_caller(caller)
        return cls(agent_id=call.agent_id, role=call.role, branch=str(params["branch"]))
```

NEW:

```python
    agent_id: str
    role: Role
    request_id: str
    branch: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> PushBranchRequest:
        call = bound_caller(caller)
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=str(params["request_id"]),
            branch=str(params["branch"]),
        )
```

The dataclass is frozen, and `from_params` is the only construction site. Tests build the request
through it too: `usecases/test_push_own_branch_usecase.py:31`, `:178`, and
`test_github_writes_controller.py:63` already pass `request_id` in the params, so they need no
change; the use case test file gains the record assertions in A17. `bound_caller` (`agent_call.py:17`)
stays the only source of `agent_id` and `role`.

The record keeps the call's `request_id`, so a retried call writes nothing twice; a different head
with the same key is refused `CF104` after the push, which needs a new `request_id`.

Blocks 9.20: yes, A15 cannot key the record without it.

### A15. `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:21-43` — write the record

Current constructor (`:21-31`) and `execute` (`:33-43`). Imports gain `Callable`, `datetime`,
`Record`, `RecordRepository`, `record_source`, `story_id_of`; the module gains
`PUSHES = "pushes"` and `BRANCH_PUSHED = "branch.pushed"`.

OLD:

```python
    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        work: Path,
        snapshots: SnapshotRepository | None = None,
    ) -> None:
        self._git = git
        self._app_token = app_token
        self._work = work
        self._snapshots = snapshots
```

NEW:

```python
    def __init__(
        self,
        git: GitApi,
        app_token: AppTokenApi,
        work: Path,
        records: RecordRepository,
        snapshots: SnapshotRepository | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._git = git
        self._app_token = app_token
        self._work = work
        self._records = records
        self._snapshots = snapshots
        self._now = now
```

OLD:

```python
        with_token(self._app_token, lambda token: self._git.push(worktree, request.branch, token))
        sha = self._git.ref_sha(worktree, "HEAD")
        if sha is None:
            raise FactoryError(
                ErrorCode.GITHUB_UNAVAILABLE, "The worktree has no commit to push; commit your work first"
            )
        return PushPresenter(request.branch, sha)
```

NEW:

```python
        with_token(self._app_token, lambda token: self._git.push(worktree, request.branch, token))
        sha = self._git.ref_sha(worktree, "HEAD")
        if sha is None:
            raise FactoryError(
                ErrorCode.GITHUB_UNAVAILABLE, "The worktree has no commit to push; commit your work first"
            )
        self._write_push(request, worktree, sha)
        return PushPresenter(request.branch, sha)

    def _write_push(self, request: PushBranchRequest, worktree: Path, sha: str) -> None:
        """One `branch.pushed` per success; the store answers a repeated `request_id` with the first record."""
        path = record_source(PUSHES)
        if path is None:
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN,
                "pushes: the record catalog holds no file for a push; the Factory needs a restart",
            )
        fields: dict[str, object] = {"branch": request.branch, "sha": sha}
        story_id = story_id_of(worktree)
        if story_id:
            fields["story_id"] = story_id
        self._records.append(
            path,
            Record.create(request.agent_id, BRANCH_PUSHED, request.request_id, fields, self._now()),
        )
```

Behaviour: the append runs after the push succeeded, so a record never names a head GitHub did not
take. A retry with the same `request_id` returns the first record and writes nothing; a retry with a
different head and the same `request_id` is refused `CF104` after the push, which is the existing
idempotency rule and needs a new `request_id`.

Blocks 9.20: yes.

### A16. `runtime/celestia/apps/runner_app.py:718` — wire the records repository

OLD:

```python
        PushOwnBranchUseCase(outside.git, app_token, home.work, snapshots),
```

NEW:

```python
        PushOwnBranchUseCase(outside.git, app_token, home.work, records, snapshots),
```

Blocks 9.20: yes (`records` is already in scope at that point, as `GithubWritesController`'s
neighbours show at `:702-717`).

### A17. `runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py` — three tests

NEW:

- `test_should_write_a_branch_pushed_record_when_a_push_succeeds` — one record, `branch` and `sha`
  from the call, `story_id` from the worktree, `agent` from the caller.
- `test_should_write_no_second_record_when_the_same_request_id_is_pushed_again` — one record after
  two calls.
- `test_should_omit_story_id_when_a_shared_agent_pushes_its_own_branch` — no `story_id` field.

Blocks 9.20: yes.

## 4. Option B — exact edit (alternative)

One clause, `designs/09-story-pipeline/obligations.md:21`.

OLD:

```
| `run:<story>:building:<record id>` | a pushed Story head with no `run.build-result` | the Lab's Dev Agent | `run.build-result` at that head | `build_result_wait_min` after the push |
```

NEW:

```
| `run:<story>:building:<record id>` | a `run.state-changed` `to: building` with no `run.build-result` | the Lab's Dev Agent | `run.build-result` at the head of that move | `build_result_wait_min` after the move |
```

Option B also needs `spec-9-20:114-116` to match:

OLD:

```
- **Building row (R21).** A pushed Story head with no `run.build-result` at that head opens
  `run:<story>:building:<push record id>`, owned by the Lab's Dev, with the deadline
  `push + build_result_wait_min`. The push is the `celestia push` record for the Story branch.
```

NEW:

```
- **Building row (R21).** A `run.state-changed` `to: building` with no `run.build-result` opens
  `run:<story>:building:<record id>`, owned by the Lab's Dev, with the deadline
  `move time + build_result_wait_min`.
```

Consequences the User should weigh:

- The deadline runs from the start of the build. A healthy build longer than `build_result_wait_min`
  (10 min, `configuration.md:101`) rings the Dev, raises `obligation-overdue`, then opens an
  Escalation for a build that is going well.
- The `building` move's `sha` is optional (`P_RUN_STATE.schema.json:36-39`; required only for
  `claimed`), so "at the head of that move" may have no head.
- In the R21 evidence (`spec-9-15:39-45`) no `building` move existed at all. The row would open only
  because 9.15's runner writes the move after the push, so the guarantee depends on the reader that
  already missed the head.
- Story 9.15 cannot read the pushed head from a record; it keeps reading `git`.
- No new kind, no schema, no renderer, no shipped copy, no code. One clause and its spec note.

## 5. Recommendation

Option A. It is the trigger the design already names, it keeps the ledger a projection of the
records (AD-26, `ARCHITECTURE-SPINE.md:618`), and it measures the deadline from the push, which is
the fact the deadline is about. Option B is one clause but buys it with a false ring on every build
longer than ten minutes and a head that may not exist.

Neither option changes the User's work, the PRD, the intent, or an Epic.

## 6. Rendered output and shipped schemas (Option A)

Follow `designs/tools/README.md` from the `designs/` folder. Never hand-edit a generated file.

1. `python3 tools/render_records.py` — writes `02-factory-records/branch.pushed.schema.json`,
   `branch.pushed.examples.json`, `branch.pushed.md`, and the record index row in
   `02-factory-records/README.md` (`:37` is regenerated, not typed).
2. `uv run --no-project tools/render_record_catalog.py` — rewrites
   `runtime/celestia/shared/domain/rules/record_catalog.py` from the catalog and the `A12` join.
3. `python3 tools/render_api.py` — writes `03-ingress-api/rpc/agent.push.md` and
   `rpc/openrpc.json` from the `A11` description.
4. Copy the two design schemas byte for byte into
   `runtime/celestia/shared/files/repositories/schemas/02-factory-records/`:
   `branch.pushed.schema.json` and `P_BRANCH_PUSHED.schema.json`. `test_schemas.py:47-55` compares
   each copy with its design file; `:31-40` fails when a design schema has no copy.
5. Checks: `uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987
   python <skill>/scripts/validate_json.py 02-factory-records .` and
   `uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987
   python tools/check_records_negative.py`, then the four repository commands (`ruff format --check`,
   `ruff check`, `pytest`, `node --test`).

The drift test `runtime/celestia/shared/domain/rules/test_record_catalog.py:22` fails if step 2 is
skipped. The kind count test fails if step 4 is skipped.

## 7. Impact analysis

### Epic impact

None. No Epic scope, order, or acceptance criterion changes. `epics.md:2676-2702` (Story 9.20) already
says "derives the open obligations of `obligations.md`", which stays true.

### Story impact

| Story | Clause | Effect |
| --- | --- | --- |
| 9.20 | A1-A3, A6, A9-A10, A12-A17 | Builds the push record and the row. Its AC 1 test `test_should_open_a_building_row_when_a_pushed_head_has_no_result` (`spec-9-20:227`) needs A15 and A17 first. |
| 9.15 | none | Unchanged. It still writes the `building` move and reads `git`; the push record is an extra fact it may read later. |
| 9.13, 9.19 | A8 only | The outcome-list wording. No code. |

### Artifact impact

- Design package sources edited: `02-factory-records/_catalog.json`, `designs/README.md`,
  `01-project-structure/modules.md`, `09-story-pipeline/obligations.md`, `03-ingress-api/_api.json`.
- Design package source created: `02-factory-records/P_BRANCH_PUSHED.schema.json`.
- Generated by the renderers: three `branch.pushed.*` files and the records README row, the
  `agent.push` method doc and `rpc/openrpc.json`, and `runtime/.../record_catalog.py`.
- Specs and register: `spec-9-20` (two notes), `reliability-decisions.md` RD-14 (wording).
- Tool: `tools/render_record_catalog.py` (the read-name join).
- Code: `push_branch_request.py` (the call key), the push use case, its composition root line, its
  tests, one test count.
- Intent and PRD: no change.

### Technical impact

- One record kind, one file `pushes.jsonl` at the factory root (not under a Story folder, because a
  shared Agent's push has no Story). Rollover and locking come from the existing repository.
- One extra append per successful push. A push is already a network call, so the cost is one local
  write under `flock`.
- One new required constructor argument on `PushOwnBranchUseCase`; the only caller is
  `runner_app.py:718`.
- `celestia records tail pushes` becomes available through the catalog.
- No migration: no existing record changes shape.

### If not applied

Story 9.20 cannot build its building row from the records. Its builder must either invent a trigger
(the Option B failure modes) or read git to infer a push, which the ledger must not do.

## 8. Handoff

Minor scope: Developer agent, inside Story 9.20's build. Sequence:

1. Apply clauses A1-A13 and A11's renderer output; run the design checks.
2. Add A14-A17: the request field, the use case append, the wiring, the tests; copy the shipped
   schemas; update A13.
3. Build 9.20's rule against `pushes.jsonl` (A9, A10).
4. UAT for 9.20 covers the R21 replay; no separate UAT for this contract.

If the User prefers a smaller 9.20, the same clauses become a new Story 9.21 "the push writes a
record", built before 9.20; no Epic change is needed either way.

## 9. Approval

Tier: **approval** — technical-design contract, new record kind. The User chooses:

- **A** — add `branch.pushed` and open the building row on it (recommended).
- **B** — open the building row on the `building` move; one clause, wrong deadline.
- **Discuss** — refine the record fields or the owner before either.

No file in this proposal has been edited.
