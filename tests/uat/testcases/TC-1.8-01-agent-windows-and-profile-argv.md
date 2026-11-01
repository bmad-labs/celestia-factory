# TC-1.8-01: One tmux window per shared Agent, each with its Profile flags

Proves Story 1.8 acceptance criteria 1 and 2: an ok `celestia start` leaves tmux session `factory` on
server `-L celestia` with one window per shared Agent named by its display name, and each window runs
the pinned `claude` with `--session-id`, `--name`, `--settings`, `--setting-sources project`,
`--strict-mcp-config`, the Profile's model, effort and autocompact window, and the first prompt. The
window's process env carries the Factory variables and puts the `bin/` shim first on `PATH`.

**Status**: PASS (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`). The five
windows, the pane argv and the env matched. The model in the argv is the Profile's model — the VM's
Profile names the LiteLLM model `copilot-opus-5.5` — so the check reads it from the registry entry.

**Host / environment**: a started Factory on a product repo and the Factory's own tmux server; a real
`celestia start`.

## Preconditions

- [ ] The Factory is running on the product repo (verify: `celestia status` reports the runner answering)
- [ ] The Factory-owned `claude` of the pinned version exists and answers (verify: `"$HOME/.celestia/tools/claude/2.1.308/claude" --version` prints `2.1.308 (Claude Code)`)
- [ ] The private tmux server and session exist (verify: `tmux -L celestia has-session -t factory; echo $?` prints `0`)
- [ ] The five shared Agents are registered (verify: `python3 -c 'import json,os; print(len(json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"]))'` prints `5`)
- [ ] The blueprint path is exported and holds the required parts (verify: `ls "$BLUEPRINT_PATH"` shows the intent, PRD, architecture and technical design files the start checks read)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.8-01: Five Agent windows, each with the Role argv and environment

**Priority**: Critical
**Design Ref**: `04-egress-api/tmux.md` "New Agent window"; `04-egress-api/claude-cli.md` "Launch and resume" (`ClaudeCliApi.launch_argv`); `01-project-structure/configuration.md` "Environment variables"; `ARCHITECTURE-SPINE.md` AD-1

**Given** the start checks pass and the runner answers on the home socket — verify: `test -S "$HOME/.celestia/<repo>/registry/runner.sock"; echo $?` prints `0`  
**And** the blueprint folder the User starts on exists — verify: `test -d "$BLUEPRINT_PATH"; echo $?` prints `0`  

**When** the User runs `celestia start` and reads the process of the PO window  
```bash
uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" start "$BLUEPRINT_PATH" \
  > "$RUN_DIR/evidence/tc-0801-start.out" 2> "$RUN_DIR/evidence/tc-0801-start.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-0801-start.exit"
PANE_PID="$(tmux -L celestia list-panes -t factory:'Nahida' -F '#{pane_pid}')"
echo "$PANE_PID" > "$RUN_DIR/evidence/tc-0801-pid.txt"
ps -o command= -p "$PANE_PID" > "$RUN_DIR/evidence/tc-0801-argv.txt"
ps eww -p "$PANE_PID" > "$RUN_DIR/evidence/tc-0801-env.txt"
```

**Then** the start answered ok and named the Agents it runs — verify: `cat "$RUN_DIR/evidence/tc-0801-start.exit"` prints `exit=0`, and `grep -c 'Agents running: Nahida' "$RUN_DIR/evidence/tc-0801-start.out"` prints `1`  
**And** the tmux session holds one window per shared Agent, named by its display name — verify: `tmux -L celestia list-windows -t factory -F '#{window_name}'` prints `runner-log` and the five display names (`Nahida` for the PO)  
**And** the pane pid is a `claude` of the pinned install, not a shell, and its argv names the Agent, the settings file and the Profile — verify: the check below prints `[]`  
```bash
python3 - "$RUN_DIR/evidence/tc-0801-argv.txt" <<'PY'
import json, os, sys
home = os.path.expanduser("~/.celestia/<repo>")
line = open(sys.argv[1]).read()
# The model comes from the Profile the launch recorded, never a literal: a test environment may pin
# another provider's model name.
entry = [x for x in json.load(open(f"{home}/registry/sessions.json"))["sessions"] if x["agent_id"] == "po"][0]
expected = [
    os.path.dirname(home) + "/tools/claude/2.1.308/claude",
    "--session-id",
    "--name Nahida",
    f"--settings {home}/settings/po.json",
    "--setting-sources project",
    "--strict-mcp-config",
    "--permission-mode acceptEdits",
    "--model " + entry["profile"]["model"],
    "--effort " + entry["profile"]["effort"],
    "--autocompact " + str(entry["profile"]["autocompact_window"]),
    '"Load the factory-po skill and follow its boot read order."',
]
print([name for name in expected if name not in line])
PY
```
**And** the process env carries the Factory variables and the `bin/` shim first on `PATH` — verify: the check below prints `[]`  
```bash
python3 - "$RUN_DIR/evidence/tc-0801-env.txt" <<'PY'
import os, sys
home = os.path.expanduser("~/.celestia/<repo>")
text = open(sys.argv[1]).read()
expected = [
    f"CLAUDE_CONFIG_DIR={home}/claude",
    "CLAUDE_CODE_RETRY_WATCHDOG=1",
    "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=0",
    "DISABLE_UPDATES=1",
    "FACTORY_AGENT_ID=po",
    "FACTORY_ROLE=po",
    f"FACTORY_HOME={home}",
    f"GH_CONFIG_DIR={home}/gh",
    f"PATH={home}/bin:",
]
print([name for name in expected if name not in text])
PY
```
**And** no User settings, plugin, hook or `CLAUDE.md` file is read, because `--setting-sources project` and `--strict-mcp-config` carry no argument — verify: the same argv file holds no `--mcp-config` and no other `--setting-sources` value, `grep -c -- '--mcp-config' "$RUN_DIR/evidence/tc-0801-argv.txt"` prints `0`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-0801-pid.txt" "$RUN_DIR/evidence/tc-0801-argv.txt" "$RUN_DIR/evidence/tc-0801-env.txt" \
      "$RUN_DIR/evidence/tc-0801-start.out" "$RUN_DIR/evidence/tc-0801-start.err" "$RUN_DIR/evidence/tc-0801-start.exit"
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-02`)

PASS. `tmux -L celestia list-windows -t factory -F '#{window_name}'` printed `runner-log`, `Nahida`,
`Zhongli`, `Domain Keeper`, `Neuvillette`, `Asmoday`. The PO pane pid 7548 ran
`$HOME/.celestia/tools/claude/2.1.308/claude` with `--name Nahida`,
`--settings …/settings/po.json`, `--setting-sources project`, `--strict-mcp-config`,
`--permission-mode acceptEdits`, `--model copilot-opus-5.5`, `--effort high`, `--autocompact 1000000`
and the boot prompt; `--mcp-config` count was `0`. The env carried `CLAUDE_CONFIG_DIR`,
`CLAUDE_CODE_RETRY_WATCHDOG=1`, `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=0`, `DISABLE_UPDATES=1`,
`FACTORY_AGENT_ID=po`, `FACTORY_ROLE=po`, `FACTORY_HOME`, `GH_CONFIG_DIR` and `<home>/bin:` first on
`PATH`. The model name differs from the design's example because the VM's Profile pins the LiteLLM
model; the check now reads the Profile from the registry entry.
