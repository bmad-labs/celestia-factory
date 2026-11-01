# TC-2.11-08: the Factory start creates `factory:story`, `factory:escalation` and `factory:release`

Proves Story 2.11 acceptance criterion 5: `control.start` runs `gh label create <name> --repo <r> --force` for
the three labels, and a refused label is logged without refusing the start.

**Status**: BLOCKED (2026-11-01, `tests/uat/run/2026-11-01-15`)

**Host / environment**: needs a full `celestia start`: the User's GitHub App and keychain, a real product repo,
the Claude Code pin with a passing smoke test, launchd and tmux. The agent cannot run it here, so the start is
covered by unit tests (`test_start_factory_usecase.py`) and this case stays for the User.

## Preconditions

- [ ] A product repo the User owns, with the Factory installed and `factory.toml` filled
- [ ] The App key in the keychain, and the pinned Claude Code installed
- [ ] A local `gh` that answers `gh auth status` for the Factory config folder

---

### TC-2.11-08: the three labels exist after `celestia start`

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md` "Labels"; `StartFactoryUseCase`

**Given** a product repo with no `factory:*` label  
**When** the User runs `celestia start <blueprint path>`  
```bash
# The User runs this; the agent cannot.
celestia start "$PROJECT_ROOT/.ai-aftifacts/planning-artifacts"
gh label list --repo <owner>/<name> | grep '^factory:' 
```
**Then** the start answers `ok`  
**And** `gh label list` shows `factory:story`, `factory:escalation` and `factory:release`  
**And** a second start succeeds without an error: `--force` makes the call repeatable  

### TC-2.11-08 (second part): a refused label never refuses the start

**Priority**: High

**Given** an App without the `issues: write` permission, so `gh label create` answers `403`  
**When** the User starts the Factory  
```bash
# The User runs this with the App permission removed.
celestia start "$PROJECT_ROOT/.ai-aftifacts/planning-artifacts"
```
**Then** the start still answers `ok` and launches the shared Agents  
**And** the runner log holds `the label factory:story was not created: gh label: HTTP 403 …`  

**Cleanup**:
```bash
true
```

## Observed

Not run: this case needs the User's GitHub App, keychain and product repo. Unit tests cover both halves with a
fake `GitHubApi`: three `create_label` calls in `factory:story`, `factory:escalation`, `factory:release` order,
and a start that still launches the five Agents when every call raises `CF502`.
