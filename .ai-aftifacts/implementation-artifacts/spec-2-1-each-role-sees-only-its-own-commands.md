---
title: 'Story 2.1: Each Role sees only its own commands'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '56fced179e0eef0ccfa2962d9047332595ecc318'
warnings:
  - oversized
deferred:
  - summary: >-
      `celestia <command>` for a command this build does not serve answers `CF999` through the CLI, because
      the runner replies JSON-RPC `-32601` and the CLI maps a protocol fault to `CF999`. Story 2.1 forwards
      all 31 Agent commands, but only `agent.inbox` and `agent.final-save` have a handler until 2.2–2.13.
    evidence: |-
      Measured 2026-11-01 on the scratch runner: `celestia records tail --record diary` from a bound `po`
      session printed `{"status": "failed", "code": "CF999", "message": "The runner refused the call
      (-32601): Method not found: agent.records.tail"}`. Every Story of Epic 2 that registers a controller
      closes one command; until then an Agent that calls one sees CF999, whose message names the protocol
      error rather than a Factory one. A build-era refusal naming the Story that adds the command would
      read better, and `03-ingress-api/agent-commands.md` has no code for it.
    location: runtime/celestia/shared/api/impl/runner_rpc_api.py
    severity: medium
  - summary: >-
      `control.hold` takes a fixed id or a display name, but its `_api.json` schema requires
      `common:agentId`, which a display name cannot match. Nothing validates `control.*` input, so the
      mismatch is invisible today; a later Story that validates every method would refuse a display name.
    evidence: |-
      `designs/03-ingress-api/_api.json` `control.hold` input requires `agent_id` with
      `{"$ref": "common:agentId"}`, whose pattern is the fixed-id form only. `03-ingress-api/user-control.md`
      and the `factory` skill both say a display name works, and `SetHoldUseCase` resolves it. Story 2.1
      validates `agent.*` only, so the case stands; the design owns the fix.
    location: .ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/_api.json
    severity: low
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/agent-commands.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/runner-socket.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/error-codes.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** the `celestia` CLI knows `inbox` and `final-save` only, and its help is hand-written
`argparse` text that can drift from `_api.json`. The runner binds the caller (AD-2) but does not check
that the caller's Role may call the method, and it never checks the input against the command's schema or
refuses a holdout path. The Role skills name no command at all, so an Agent cannot know which commands it
may use without reading the whole design package (D19).

**Approach:** one generated catalog, rendered from `designs/03-ingress-api/_api.json` by a repo script,
feeds three readers: the CLI's `--help` and its generic forwarding of every Agent command, the runner's
Role allow-list and input checks, and the command list of each Role skill. The runner refuses an
out-of-Role command with `CF201`, input that breaks the command's schema with `CF101` naming the field,
and any holdout path with `CF103`.

## Boundaries & Constraints

**Always:** `_api.json` is the one source; nothing reads the design package at run time. The CLI is a
thin client: it sends one JSON-RPC call and prints the response object for an Agent command. `--help` is
served locally, so a command's help needs no runner and no session. The runner binds the caller from the
socket peer's process tree and never trusts `FACTORY_ROLE`. `shared/domain/` imports the standard library
only. Every Role skill lists only its Role's commands and keeps the boot read order Handover Note, Agent
Memory, User Priorities, Blueprint terms.

**Never:** a hand-written second copy of a command list or a field list; reading `_api.json` from a
runner, a hook or the CLI; validating `control.*` or `hook.*` input (their callers are not Agents); a Role
that can learn which commands another Role's build serves; holdout content in an answer, a record or a
log.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Help, any command | `celestia records tail --help`, no runner, no repo | exit 0; description, flags, input schema and errors from `_api.json` | — |
| Help, another Role's command | `celestia session-log --help` from a `po` session | the same kind of help, exit 0 | — |
| Flags | `--record diary --agent-id lab-1-dev --n 5` | params `{"record": "diary", "agent_id": "lab-1-dev", "n": 5}`; `n` is an integer | a non-integer gives `CF101` naming `--n` |
| Stdin wins | `--record diary` plus `{"record": "memory"}` on stdin | params are the stdin object | `CF101` if it is not one JSON object |
| Unknown flag | `--record-name diary` | refused before any repo or runner lookup | `CF101`, exit 2, names the flag |
| Out of Role | `dev` calls `agent.contacts.set` | refused before the handler lookup | `CF201`, exit 3 |
| Schema mismatch | `{"record": "nope"}` | `CF101` names `record` | `CF101` |
| Missing required field | `{}` for `agent.records.tail` | `CF101` names `record` | `CF101` |
| Holdout ref | a `text` or `refs` value under `planning-artifacts/holdouts/` | refused | `CF103`, exit 3 |
| Method not served | `agent.records.tail` before Story 2.3 | JSON-RPC `-32601` after the Role and input checks | `CF999` through the CLI (deferred) |
| Unknown `agent.*` method | `agent.nope` | refused: no Role may call a method the catalog does not list | `CF201` |

</frozen-after-approval>

## Code Map

**Generated — new**
- `runtime/celestia/shared/domain/rules/agent_command_catalog.py` — `COMMANDS`, one dict per Agent method:
  command words, method, description, `roles`, resolved input schema, errors. Rendered; do not edit.

**Renderer — new**
- `tools/render_agent_commands.py` — reads `_api.json` and `_common.schema.json`, writes the catalog and the
  block between `<!-- commands:start -->` and `<!-- commands:end -->` of each `skills/factory-<role>/SKILL.md`.
  `--check` compares and writes nothing; it is the drift test's whole subject.

**Domain — new**
- `runtime/celestia/shared/domain/rules/agent_commands.py` — `AgentCommand` value object, `COMMANDS`,
  `METHODS`, `command_at(argv)` (longest command prefix), `may_call(role, method)`, `flag`, `field_of`.
- `runtime/celestia/shared/domain/rules/holdout_path.py` — `HOLDOUT_FOLDER`, `is_holdout(text)`,
  `first_holdout(value)` (walks lists and objects).

**Transport — new**
- `runtime/celestia/shared/transports/cli/agent_command.py` — `InputError` (the CLI's `CF101` source),
  `wants_help`, `help_text`, `params_from`, `object_on_stdin`, flag typing from the command's schema.

**Transport — changed**
- `runtime/celestia/shared/transports/rpc/rpc_server.py` — `RpcServer` takes a `SchemaValidator`; `_dispatch`
  answers `None` for an unserved method so the protocol error stays `-32601`; `_refusal` adds the Role rule;
  `_input_problem` adds `CF101`/`CF103`.
- `runtime/celestia/apps/cli_app.py` — `command_at` before argparse, local `--help`, `_agent_call` for the 29
  commands without their own handling; `_object_from_stdin` now delegates to `object_on_stdin`.
- `runtime/celestia/apps/runner_app.py` — passes `JsonschemaValidator()` to `RpcServer`.

**Skills — changed**
- `skills/factory-po|architect|delivery-manager|review-lead|operations-director|dev|validator/SKILL.md` —
  a boot section with the spine order and the two paths, and the generated command list.

**Config**
- `pyproject.toml` — ruff `include` covers `tools/**/*.py`, so the renderer is formatted and linted by the
  gates.

## Tasks & Acceptance

**Execution:**
- `tools/render_agent_commands.py` — NEW — one renderer for the catalog and the seven skill blocks.
- `runtime/celestia/shared/domain/rules/agent_command_catalog.py` — GENERATED — the shared source.
- `runtime/celestia/shared/domain/rules/agent_commands.py` — NEW — the command type and the Role rule.
- `runtime/celestia/shared/domain/rules/holdout_path.py` — NEW — the holdout rule (AD-10).
- `runtime/celestia/shared/transports/cli/agent_command.py` — NEW — local help and the flags to params.
- `runtime/celestia/apps/cli_app.py` — help first, then one call per Agent command.
- `runtime/celestia/shared/transports/rpc/rpc_server.py` — Role, schema and holdout refusals.
- `runtime/celestia/apps/runner_app.py` — inject the validator.
- `skills/factory-*/SKILL.md` — boot order and the Role's command list.
- `runtime/celestia/shared/domain/rules/test_agent_command_catalog.py` — NEW — the drift test.
- `runtime/celestia/shared/transports/cli/test_agent_command.py` — NEW — help and flag parsing.
- `runtime/celestia/shared/domain/rules/test_agent_commands.py`, `test_holdout_path.py` — NEW — the rules.
- `runtime/celestia/shared/transports/rpc/test_rpc_server.py`, `apps/test_cli_app.py` — the refusals and
  the forwarding, on the real server and the real CLI.

**Acceptance Criteria:**
- Given the method list in `_api.json`, when an Agent runs `celestia <command> --help`, then the CLI prints
  the description, input schema and errors of that method, with no runner and no session.
- Given an Agent calls a command not listed for its Role in `agent-commands.md`, then the runner refuses it
  with `CF201` before it looks for a handler.
- Given any Agent command input, then it is one JSON object on stdin or flags (`--<field>`, `_` as `-`),
  stdin wins, and a schema mismatch is refused with `CF101` naming the field; a path or ref under the
  holdout folder is refused with `CF103`.
- Given a Role skill, then it lists only its Role's commands and has a boot section that reads the User
  Priorities (`user_priorities_path`) and the Blueprint's terms in the spine order, and tells the Agent to
  use those terms the same way everywhere (FR-28).

## Design Notes

**The design did not settle these four points; each is decided here.**

1. **Where the generated source lives.** A Python module under `shared/domain/rules/`, not a JSON asset:
   both the CLI transport and the `rpc` transport read it, and a module keeps it inside the import graph
   that the domain's standard-library-only test already guards. `# fmt: off` keeps `ruff format` from
   rewriting generated text the renderer must reproduce byte for byte; `ruff check` still runs on it.
2. **Which layer validates input.** The `RpcServer`, not each module: the acceptance criterion is about
   *any* Agent command, and Story 2.2 onward would otherwise repeat the same check 29 times. `control.*`
   and `hook.*` are excluded on purpose: the User's `celestia hold` takes a display name that
   `common:agentId` would refuse.
3. **The order of the refusals.** Bind the caller, then the Role (`CF201`), then the input (`CF101`,
   `CF103`), then the handler lookup (`-32601`). In the finished Factory every catalog method has a
   handler, so the last step never matters; today it lets the Role and input refusals be observed before
   Stories 2.2–2.13 register their controllers.
4. **What the CLI does itself.** Help, flag typing and the `CF101` for a bad flag; everything else is the
   runner's answer. The CLI cannot check a Role: `FACTORY_ROLE` is display-only (AD-2), so an early
   refusal would trust a value an Agent controls.

**Two exceptions kept.** `celestia inbox` always printed the response object and `celestia final-save`
filled a hand-run `request_id`; both keep that behaviour (`OWN_CLI_COMMANDS` in `cli_app.py`) so Story
1.12's and 1.14's cases and tests stand. Their help now comes from the catalog like every other command.

**Which commands a Role sees.** The list is the `callers` of each method in `_api.json`, which uses the
Role names (`dev`, `validator`), not the fixed ids (`lab-1-dev`, `lab-1-validator`); `may_call` therefore
compares a `Role`, never an id.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-2.1-*.md`, run folder `tests/uat/run/2026-11-01-08`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 524 files already formatted
- `uv run --no-project --with ruff ruff check`: All checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1750 passed
- `node --test "installer/**/test_*.mjs"`: 36 passed

**UAT (2026-11-01, `tests/uat/run/2026-11-01-08`):**
- TC-2.1-01 PASS: `celestia records tail --help` printed 69 lines and exited 0 from an empty, non-git
  folder with no runner; the description, the `record` enum, the `n` bounds, every flag and the four
  errors matched `_api.json`. `celestia session-log --help` printed the same kind of contract.
- TC-2.1-02 PASS: a shell registered as `lab-1-dev` / `dev` got `CF201` (exit 3) for `celestia contacts
  set`, and `CF000` with an empty inbox for `celestia inbox`, so the caller was bound and only the Role
  rule refused.
- TC-2.1-03 PASS: `CF101` naming `record` for a bad enum and again when the stdin object overrode
  `--record diary`; `CF101` naming `--n` for `five`; `CF103` (exit 3) for a `--text` naming
  `.ai-aftifacts/planning-artifacts/holdouts/HS-07.md`, with no Channel file written.
- TC-2.1-04 PASS: all seven skills matched the API in order and count (22 / 22 / 28 / 25 / 25 / 23 / 24),
  each boot section named the four reads in the spine order, `user_priorities_path` and FR-28.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 8 findings — high 0, medium 0, low 4, false 0, maybe-false 0, accepted 4
- findings:
  - `[low]` `[patch]` **A test in `shared/domain/` imported `subprocess`.** The drift test ran the renderer
    as a child process, which the domain import test refuses. It now loads the script by path with
    `importlib.util` and calls `main(["--check"])`; `pytest` is still the only non-standard import.
  - `[low]` `[patch]` **The CLI looked for a repo before it read the flags.** `celestia records tail
    --record-name diary` outside a checkout answered `CF101` about the missing origin instead of the unknown
    flag. `_agent_call` now builds the params first; TC-2.1-03 depends on it.
  - `[low]` `[patch]` **Duplicated Code**: the CLI read the stdin object in two places; `object_on_stdin`
    now serves `params_from`, `inbox` and `final-save`.
  - `[low]` `[patch]` **A one-Role list rendered as a string.** `("delivery-manager")` has no trailing comma,
    so importing the catalog for `agent.contacts.set` raised `ValueError: 'd' is not a valid Role`. The
    renderer now always writes the comma; `# fmt: off` keeps the formatter out of the generated file, and
    the drift test pins its bytes.
  - `[accepted]` **Primitive Obsession**: the catalog holds dicts, not models; it is generated data that
    the loader turns into `AgentCommand` once.
  - `[accepted]` **Long Method**: `_flag_params` is one loop with four cases because a flag is `--name
    value`, `--name=value` or a bare boolean; splitting it would pass the schema around.
  - `[accepted]` **Speculative Generality** check: `AgentCommand.words`, `flag` and `field_of` each have
    two callers (the CLI and the tests) — the naming canon of the flag rule, not a seam.
  - `[accepted]` **Dead Code** check: every symbol this Story adds has a caller (`OWN_CLI_COMMANDS`,
    `HELP_FLAGS`, `BOOLEANS`, `METHODS`, `AGENT_PREFIX`, `HOLDOUT_FOLDER`, `first_holdout`, `may_call`).

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the
leader reviews the diff and commits. A first part of the work was picked up by the leader's commit
`1ab90b6`, so `git diff 56fced1` shows the remainder; the file list below is the whole Story.

Summary: `celestia <command>` now serves all 31 Agent commands of `_api.json`. `--help` prints a
command's description, input schema and errors from the generated catalog, locally and with no session;
the command itself is one JSON-RPC call whose params come from one stdin object or from `--flags` (stdin
wins, `_` written as `-`, values typed from the schema). The runner allows a method only to the Roles the
API lists (`CF201`), checks the params against the command's schema (`CF101`, naming the field) and
refuses any holdout path or ref (`CF103`). The seven Role skills list their own commands and carry the
boot read order with `user_priorities_path` and the Blueprint's terms.

Files changed:
- `tools/render_agent_commands.py` — new: the one renderer, with `--check`.
- `runtime/celestia/shared/domain/rules/agent_command_catalog.py` — new: generated catalog.
- `runtime/celestia/shared/domain/rules/agent_commands.py` — new: `AgentCommand`, `command_at`,
  `may_call`, `flag`, `field_of`.
- `runtime/celestia/shared/domain/rules/holdout_path.py` — new: `is_holdout`, `first_holdout`.
- `runtime/celestia/shared/transports/cli/agent_command.py` — new: help, flags, stdin.
- `runtime/celestia/apps/cli_app.py` — help branch, generic Agent call, `InputError`.
- `runtime/celestia/shared/transports/rpc/rpc_server.py` — Role, schema and holdout checks; a validator
  dependency; `-32601` kept for a method this build does not serve.
- `runtime/celestia/apps/runner_app.py` — passes `JsonschemaValidator()`.
- `skills/factory-*/SKILL.md` — boot section and generated command list.
- `pyproject.toml` — ruff covers `tools/`.
- Tests: `test_agent_command_catalog.py` (1, the drift test), `test_agent_commands.py` (29),
  `test_holdout_path.py` (19), `test_agent_command.py` (45), plus 7 additions in `test_rpc_server.py` and
  4 in `test_cli_app.py` (1750 tests in all).
- `tests/uat/` — four cases, four test-plan rows, the harness row, the known limitation, and the run in
  `2026-11-01-08`.

Review findings: 4 patches applied (the domain import, the flag-before-repo order, the duplicated stdin
read, the one-Role tuple), 0 deferred in this pass's triage (both deferred items live in frontmatter and
`deferred-work.md`), 0 rejected, 4 accepted with their reasons in the triage log. No patch was high or
medium, so `followup_review_recommended` is `false`.

Residual risks: only `agent.inbox` and `agent.final-save` have handlers, so every other forwarded command
answers `CF999` through the CLI until its Story lands (deferred, medium). The holdout rule matches the
`planning-artifacts/holdouts` folder name rather than a config key, because no config key names it; AD-10
fixes that path. No review subagent was available in this harness, so the review pass is a self-review.
