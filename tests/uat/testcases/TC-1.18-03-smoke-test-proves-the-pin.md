# TC-1.18-03: `celestia smoke-test` proves the pinned Claude Code in a scratch home

Proves Story 1.18 acceptance criterion 2 on a real Claude Code 2.1.308: eight checks, each proved by a
real session in a scratch home and a scratch config folder, with the real hook inputs logged.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-07`).

**Host / environment**: this Mac and the User's Claude Code provider in `~/.claude/settings.json`
(the key is fetched by `apiKeyHelper`, never copied). The run starts three sessions of the pinned
binary: two headless turns, one interactive session, one short session whose turn the smoke test's own
stub endpoint rejects, and one session that waits on a permission prompt. It writes only inside its
scratch folder and `~/.celestia/tools/claude/2.1.308/smoke-test.jsonl`. It costs about $0.12 through
the User's provider.

## Preconditions

- [ ] `$PROJECT_ROOT` holds the runtime tree (verify: `test -d "$PROJECT_ROOT/runtime/celestia"`)
- [ ] The Factory install answers the pin (verify: `~/.celestia/tools/claude/2.1.308/claude --version`)

---

### TC-1.18-03: Eight checks, one run, and the evidence on disk

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-22 "The runner runs the upgrade smoke test (R18, R61) before
it restarts any Agent"; `05-claude-code-integration/README.md` "Rules (what Claude Code must keep doing)"

**Given** the pin is `2.1.308` and its install is present  
**When** the User runs `celestia smoke-test --json`  
```bash
uv run --no-project runtime/celestia/apps/cli_app.py smoke-test --json
```  
**Then** the response is `CF000`, `passed` is true, and it names all eight checks  
  — verify: `evidence/tc-1.18-03-smoke-test.json` lists `settings-hooks`, `pre-tool-use-deny`,
  `pre-trust`, `messaging-socket`, `status-line-cost`, `file-changed-wake`, `stop-failure-input`,
  `agent-statuses`, each `passed: true`  
**And** the evidence holds one real input and its field names for `SessionStart`, `PreToolUse`,
`StopFailure` and `FileChanged`, and the pre-trust key it wrote  
  — verify: `evidence` in the same file: `hook_fields` names `error` for `StopFailure` and `file_path`
  for `FileChanged`; `pre_trust_key.key` is `projects["<abs cwd>"].hasTrustDialogAccepted`  
**And** no secret appears in that file  
  — verify: `grep -E "sk-ant|ANTHROPIC_API_KEY|token" "$RUN_DIR/evidence/tc-1.18-03-smoke-test.json"`
  prints nothing  
**And** the run is recorded once in the pin's log  
  — verify: `tail -1 ~/.celestia/tools/claude/2.1.308/smoke-test.jsonl` holds `"passed": true`  
**And** the passing run removes its scratch folder  
  — verify: `test ! -d <the scratch path in the file>`; tmux leaves an empty socket file under
  `/tmp/tmux-<uid>/` when its server exits, and the next run replaces it

### TC-1.18-03b: The scratch home is the run's own

**Priority**: Critical
**Design Ref**: Story constraint 1

**Given** the User's own `~/.claude` holds their skills, history and settings  
**When** the smoke test runs  
**Then** every session ran with `CLAUDE_CONFIG_DIR` inside the scratch folder  
  — verify: `evidence/tc-1.18-03-smoke-test.json` `hook_inputs.SessionStart.transcript_path` starts with
  the scratch folder under the system temp folder, not with `/Users/tannt/.claude`  
**And** no live Factory home was written  
  — verify: `ls -la ~/.celestia/bmad-labs-celestia-factory-test/registry/` shows no `smoke-test.jsonl`

**Cleanup**:
```bash
rm -rf /var/folders/*/*/T/celestia-smoke-*
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-07/summary.md`.
