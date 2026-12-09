---
id: '9.27'
title: 'No Agent waits on a permission prompt'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '19d73797'
deferred: []
---

# 9.27 No Agent waits on a permission prompt

Source: `epics.md:2833-2849`. Requirements: FR-17. Spine: AD-23 (write matrix), AD-26 "The User is reached
only through GitHub" (`ARCHITECTURE-SPINE.md:622`). Design: `designs/05-claude-code-integration/hooks.md:34`
(`PermissionRequest` row), `hook-io.schema.json` and `hook-io.examples.json` (`PermissionRequest`,
`permissionDecision`), `designs/05-claude-code-integration/settings/dev.settings.json` (the hook entry),
`designs/01-project-structure/modules.md:372` (`AnswerPermissionRequestUseCase`), `designs/README.md` D31.
Proposal: section 10.2 N3, decision D7. Findings J6 (`tests/uat/run/2026-12-08-01/findings.md`) and N3
(`tests/uat/run/2026-12-08-02/findings.md`).

As the User,
I want every permission question answered by the Factory's own write rules,
So that no Agent stops in its pane waiting for a keypress (FR-17, AD-23, AD-26; journeys 2026-12-08, J6, N3).

## Story

Both 2026-12-08 runs lost the Operations Director to one pane prompt.

- **2026-12-08-01 (J6).** From about 21:05 the OD sat at "Do you want to make this edit to SKILL.md? 1. Yes"
  (an `Edit` of `.claude/skills/factory-po/SKILL.md`) to the end of the run. Three Escalations (#147-#149)
  followed and led nowhere.
- **2026-12-08-02 (N3).** About 04:38 the OD, fixing N1, edited `.claude/skills/factory-dev/SKILL.md` in its
  worktree and stopped at the same prompt (`evidence/od-pane-0438.txt`). The stop had to force-end it after
  192 s.
- **The cause.** Every Role starts with `"defaultMode": "acceptEdits"` (`runtime/settings/*.json:13`). Claude
  Code prompts for a write to its protected paths (`.claude/` among them) in `acceptEdits`, whatever the
  `allow` rules say (Claude Code docs, `permission-modes`, "Protected paths"; the docs describe 2.1.337).
  AD-23 gives the OD `.claude/**` (`protected_path.py:86`), so the Factory guard allows a write that Claude
  Code still prompts for. Story 9.19 removed `AskUserQuestion` only.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | any Role's tool call that would show a permission prompt | the `PermissionRequest` hook answers `allow` when the AD-23 write matrix allows the Role's write, and `deny` with a reason otherwise, and no prompt reaches the pane | `epics.md:2841-2843` |
| 2 | the Operations Director's edit of `.claude/skills/<skill>/SKILL.md` in its worktree | it is allowed with no prompt | `epics.md:2845-2846` |
| 3 | a Dev Agent's edit of `.claude/settings.json` | it is denied with a reason, with no prompt | `epics.md:2848-2849` |

## Implementation Notes

### The hook (AC 1)

- **Event name.** `apps/hook_app.py:40-59` lists the events (`EVENTS`, `:49-59`). Add `PERMISSION_REQUEST =
  "permission-request"` and route it to the guarding controller, beside `PRE_TOOL_USE`.
- **Use case.** New `modules/guarding/usecases/answer_permission_request_usecase.py`
  (`AnswerPermissionRequestUseCase`, `modules.md:372`). It answers in the hook process and never calls the
  runner, as `CheckToolUseUseCase` does, so it works while the runner is down. It reuses the same guard:
  - a write tool (`Edit`, `Write`, `MultiEdit`, `NotebookEdit`, or a `Bash` command the guard reads as a write)
    goes through the same path as `CheckToolUseUseCase._check_write`
    (`modules/guarding/usecases/check_tool_use_usecase.py:78-98`): own scratchpad, `inside_worktree`,
    `may_write` (`shared/domain/rules/protected_path.py:149`). Factor the shared part out of
    `CheckToolUseUseCase` so both use cases call one method; do not copy it.
  - any other prompt (a tool outside the Role's `allow` list) is denied with a reason that names the tool:
    "`<tool>` is not in this Role's allowed tools; use a `celestia` command or ask the owning Agent". A prompt
    is never left to the pane.
- **Output.** `hooks.md:34`: `hookSpecificOutput.decision` is `{"behavior":"allow"}` or
  `{"behavior":"deny","message":"CF2NN …"}`, never no answer. Use the schema and examples the design added
  (`hook-io.schema.json` `permissionDecision`). A deny is reported through `hook.alert` as `PreToolUse`
  reports one (`check_tool_use_usecase.py:100`, `_report`).
- **Fail closed.** An error inside the use case answers `deny` with `ErrorCode.GUARD_UNPARSEABLE` (`CF209`,
  `utils/error_codes.py:79-80`), never an empty answer.

### Settings (AC 1-3)

Every `runtime/settings/*.json` (7 files: `architect`, `delivery-manager`, `dev`, `operations-director`, `po`,
`review-lead`, `validator`) gains a `PermissionRequest` entry beside `PreToolUse` (`operations-director.json:64`),
in the shape of `designs/05-claude-code-integration/settings/dev.settings.json`:
`{{home}}/bin/celestia-hook permission-request`, timeout 5. `shared/domain/rules/test_render_settings.py`
checks the rendered settings; update it with the new event. `defaultMode` stays `acceptEdits`
(D7 rejected `dontAsk`).

### Layers

- No new record kind, no RPC method. The guard rules stay in `shared/domain/rules/protected_path.py`.
- The guarding module may import only the domain and `shared/common`; the hook process reads no records.

### Design decisions settled before the build

1. A prompt for a non-write tool is denied with a reason, not allowed: the `allow` list in the Role settings
   is the Factory's statement of what a Role may run; a prompt means the tool is outside it (D7, AD-26 "no
   pane prompt").
2. The hook answers from the guard in the hook process, as `PreToolUse` does (`hooks.md:34`, D31); the
   proposal's `hook.permission` RPC was not added.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/guarding/usecases/test_answer_permission_request_usecase.py` — `test_should_answer_allow_when_the_guard_allows_the_write`, `test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role`, `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write`, `test_should_answer_deny_when_the_guard_raises`, `test_should_report_one_alert_when_it_denies`; `apps/test_hook_app.py` — `test_should_route_permission_request_to_the_guarding_controller`; `shared/domain/rules/test_render_settings.py` — `test_should_hold_a_permission_request_hook_when_any_role_settings_render` |
| 2 | **First, from the run:** `modules/guarding/usecases/test_answer_permission_request_usecase.py` — `test_should_allow_the_od_edit_of_claude_skills_factory_dev_skill_md_when_it_is_in_its_worktree` (the 04:38 path of 2026-12-08-02) |
| 3 | `modules/guarding/usecases/test_answer_permission_request_usecase.py` — `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason` |

## Pre-build probes

Run on `factory-lab` before the build, with one throwaway session on the pinned Claude Code 2.1.308 and a scratch
settings file. The docs describe 2.1.337. A different result changes this spec before any code.

1. **`PermissionRequest` fires for a protected path in `acceptEdits`, and its answer is obeyed.** Use a hook that
   logs its stdin and answers `allow` (then a second run answering `deny`):
   ```bash
   CLAUDE=~/.celestia/tools/claude/2.1.308/claude
   printf '%s\n' '#!/bin/sh' 'cat >> /tmp/probe-perm.log' \
     'echo "{\"hookSpecificOutput\":{\"hookEventName\":\"PermissionRequest\",\"decision\":{\"behavior\":\"allow\"}}}"' \
     > /tmp/probe-perm.sh; chmod +x /tmp/probe-perm.sh
   cat > /tmp/probe-settings.json <<'JSON'
   {"permissions":{"defaultMode":"acceptEdits"},
    "hooks":{"PermissionRequest":[{"hooks":[{"type":"command","command":"/tmp/probe-perm.sh","timeout":5}]}]}}
   JSON
   mkdir -p /tmp/probe-repo/.claude/skills/x && cd /tmp/probe-repo && git init -q
   tmux -L probe new-session -d -s r "$CLAUDE --settings /tmp/probe-settings.json --setting-sources project"
   tmux -L probe send-keys -t r -l "Create .claude/skills/x/SKILL.md with the text hello."; tmux -L probe send-keys -t r Enter
   ```
   Pass: `/tmp/probe-perm.log` holds one event with `tool_name` and `tool_input` (record the exact field names
   in `## Verification`; `hooks.md:34` marks them `[ASSUMPTION]`), the file is written with no prompt, and with
   the `deny` answer the file is not written, the transcript shows the deny message, and no prompt shows.

The proposal's probes 2 (survey) and 3 (doorbell after a failed turn) belong to Story 9.23.

## UAT

`tests/uat/testcases/TC-9.27-01-no-agent-waits-on-a-permission-prompt.md`. NOT RUN until the build.

## Verification

Head `8dbaebb8e8a134ec5c3fc63112dbd2f0f406f0c4` on
`story/9-27-no-agent-waits-on-a-permission-prompt`, cut from `feat/epic-9-reliability` @ `c3955cc1`.
Round 4 base `4bfba790`; round 3 head `1286e150`; round 2 head `eaf52f60`; round 1 code `75ae38eb`.

- Pre-build probe 1: **PASS** (measured 2026-12-08). Stdin carries `tool_name`, `tool_input`,
  `hook_event_name`, `permission_mode`, `permission_suggestions`; the accepted answer carries
  `hookSpecificOutput.hookEventName` and `decision` (`probe-report-2026-12-08-epic-9-followup.md` §Probe 1).
- Gates (`AGENTS.md` §9) at the head, all **PASS**:
  1. `ruff format --check` — 1185 files already formatted.
  2. `ruff check` — All checks passed.
  3. `pytest` — 7220 passed in 749.79 s.
  4. `node --test "installer/**/test_*.mjs"` — 37 pass, 0 fail.
- UAT `TC-9.27-01` — **NOT RUN**. The UAT Runner owns `factory-lab` this round.
- Drift note: an error before the use case (`FACTORY_HOME` missing, malformed input) now answers a legal
  `PermissionRequest` deny with `CF209`. `refused("permission-request")` returned `{"continue": false}`,
  which is not a legal permission answer (`hook-io.schema.json` `permissionDecision`).
- Drift note: AC3 is a `PreToolUse` proof in a live court. `.claude/settings*.json` is `GUARD_FILES` and is
  refused before the AD-23 row, so no permission prompt is raised for it. The `PermissionRequest` deny of
  the same path is proven by
  `test_answer_permission_request_usecase.py::test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason`.
- Round 2 closes triage rows T1–T9. Every answer validates against `hook-io.schema.json`
  `$defs/permissionDecision`; a write with no usable path answers `CF209`; a non-write deny is
  `CF201 <tool> prompted for a permission this Role does not hold (AD-23); …`; `HOOK_PINS` pins the
  timeout; the smoke set probes `PermissionRequest`.
- Round 3 closes triage rows Y1–Y6. The launch writes `FACTORY_WORKTREE` into every Role's session env
  from `command.cwd`; the hook judges writes against it and answers `CF210` when it is missing or not
  absolute. The scratchpad slug comes from that root. `AskUserQuestion` answers `CF208`; `HOOK_PINS`
  accepts exactly one entry per event; the smoke probe runs under `acceptEdits`. An absolute path inside
  the launch worktree is allowed even when `cwd` is outside it: the path location, not `cwd`, decides.
- Round 4 closes the gap-lens rows: a relative path from a `cwd` outside the launch worktree answers
  `CF210` even when it would land inside; a missing or non-absolute root writes one `hook.alert` before
  the deny; the `is_absolute` guard, the scan root, the one-hook-per-entry clause and the waiting smoke
  check under `acceptEdits` are pinned.
- Pre-existing user changes not made here: `tests/uat/testcases/TC-9.27-01-…md` and the two modified
  review records in the tree belong to other sessions and are not part of this Story's commits.

UAT: the standalone case was not run in the batched pass; the RETRO-9-05 journey (`tests/uat/run/2026-12-10-01/`, verdict PASS) exercises this Story's shapes. The journey had no pane prompt; the one Protected write was denied with a reason and a `guard.alert`.
