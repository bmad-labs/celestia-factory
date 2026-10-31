# TC-1.18-04: A failing smoke test refuses the start with `CF606` and launches nothing

Proves Story 1.18 acceptance criterion 3 on a real runner: a new pin whose smoke test fails refuses
`control.start`, opens the health problem `claude-smoke`, and starts no Agent. The same pin is not proved
again once it has passed.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-07`).

**Host / environment**: the real `build_runner` from the runtime tree, a real runner socket and a real
`control.start` call over it, on a scratch home at `/tmp/cfuat-18/runner`. Only the outside calls are
stand-ins: the Factory install, the smoke test, git, the App token, tmux, the login environment, the
clock and the process tree. Nothing leaves this Mac and no Claude Code session starts.
`tests/uat/run/2026-11-01-07/tc-1.18-04-driver.py` is the driver.

## Preconditions

- [ ] `$PROJECT_ROOT` holds the runtime tree (verify: `test -d "$PROJECT_ROOT/runtime/celestia"`)
- [ ] The scratch home is empty (verify: `test ! -d /tmp/cfuat-18/runner/home`)

---

### TC-1.18-04: `CF606`, a health problem, and no launch

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-22 "It refuses to restart Agents on the new version until the
test passes"; `01-project-structure/modules.md` `StartFactoryUseCase` (`CF606`)

**Given** a pin whose smoke test fails at `file-changed-wake`  
**When** the User runs `celestia start`  
```bash
uv run --no-project --with jsonschema python3 \
  tests/uat/run/2026-11-01-07/tc-1.18-04-driver.py /tmp/cfuat-18/runner
```  
**Then** the answer is `refused` with `CF606`, and the message names the failed check and its reason  
  — verify: `"code": "CF606"`, `failed at file-changed-wake (FileChanged with asyncRewake wakes an idle
  session)`  
**And** it says the Agents stay on the version they run  
**And** `registry/health.json` holds the problem key `claude-smoke` with that message  
**And** no Agent launched, because the start refused before the first launch  
  — verify: no `new-window` call reached tmux, and no `session.started` record exists  
**When** the same pin has a passing smoke run  
**Then** the start no longer refuses with `CF606`, and the smoke test does not run a second time  
  — verify: `no CF606: True` and `smoke runs: ['2.1.308']` (one run)  
  — evidence: `evidence/tc-1.18-04-cf606.txt`

**Cleanup**:
```bash
rm -rf /tmp/cfuat-18
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-07/summary.md`.
