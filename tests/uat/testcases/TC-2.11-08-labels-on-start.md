# TC-2.11-08: the Factory start creates `factory:story`, `factory:escalation` and `factory:release`

Proves Story 2.11 acceptance criterion 5: `control.start` runs `gh label create <name> --repo <r> --force` for
the three labels, and a refused label is logged without refusing the start.

**Status**: first half PASS 2026-11-03 (`tests/uat/run/2026-11-03-01`); second half NOT RUN, it needs an App
whose token lacks `issues: write`.

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` at `$PRODUCT_ROOT`, its Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, the App token the runner minted at
`$FACTORY_HOME/secrets/app-token`, and the pinned Claude Code. `gh` must run with that token, because the User's
own `gh` account is not a member of the repository's organisation.

## Preconditions

- [ ] The product repo with the Factory installed and `factory.toml` filled (verify: `celestia status` answers)
- [ ] The App key in the keychain, and the pinned Claude Code installed (TC-1.5-01 and TC-1.7-03 prove both)
- [ ] The App token grants `issues: write` on the repository (verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh label list --repo bmad-labs/celestia-factory-test` answers a list)

---

### TC-2.11-08: the three labels exist after `celestia start`

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md` "Labels"; `StartFactoryUseCase`

**Given** the product repo carries no `factory:release` label — verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh label list --repo bmad-labs/celestia-factory-test | grep -c '^factory:release'` prints `0`  
**When** the User runs `celestia start <blueprint path>`  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
cd "$PRODUCT_ROOT"
"$FACTORY_HOME/bin/celestia" start .ai-aftifacts/planning-artifacts > "$RUN_DIR/evidence/tc-start2.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-start2.out"
```
**Then** the start answers `ok` — verify: `tail -1 "$RUN_DIR/evidence/tc-start2.out"` prints `exit=0`  
**And** `gh label list` shows `factory:story`, `factory:escalation` and `factory:release` — verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh label list --repo bmad-labs/celestia-factory-test | grep '^factory:'` prints three lines  
**And** a second start succeeds without an error: `--force` makes the call repeatable  

**Cleanup**: none. Deleting the labels is not needed; the next start recreates any that are missing.

### TC-2.11-08 (second part): a refused label never refuses the start

**Priority**: High
**Status**: NOT RUN. It needs an App whose token lacks `issues: write`, which means changing the App's permissions
for the run. The unit test covers it with a fake `GitHubApi`.

**Given** an App without the `issues: write` permission, so `gh label create` answers `403`  
**When** the User starts the Factory  
**Then** the start still answers `ok` and launches the shared Agents  
**And** the runner log holds `the label factory:story was not created: gh label: HTTP 403 …`  

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS on the first half, and the run made the "this start created them" part observable without trusting a
pre-existing label list:

1. Before the second start, `factory:release` was deleted with the App token, so `gh label list | grep -c '^factory:'`
   printed `2` (`evidence/tc-21108-label-deleted.txt`).
2. The second start answered `exit=0`.
3. After it, `gh label list` printed the three labels again:
   `factory:story #B60205`, `factory:escalation #C5DEF5`, `factory:release #E99695`
   (`evidence/tc-start2-checks.txt`).

So `control.start` really runs the three `gh label create --force` calls; the colours change between runs because
`--force` reassigns the default colour.

Evidence: `evidence/tc-21108-labels.txt`, `evidence/tc-21108-label-deleted.txt`,
`evidence/tc-start2-checks.txt`.
