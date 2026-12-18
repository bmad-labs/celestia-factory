# TC-mb-01: The Factory runs on the branch `main_branch` names and leaves `main` alone

Proves the `main_branch` setting (`.ai-aftifacts/implementation-artifacts/spec-main-branch-setting.md`, AC 1):
with `main_branch = "idea/x"` on a product whose `main` and `idea/x` differ, `celestia start` deploys
`.factory-runtime/` from `origin/idea/x`, creates `staging` from `idea/x`, and does not move `main`.

**Status**: **BLOCKED** — not yet run on the VM. It needs this branch deployed in the guest and a scratch
product whose `staging` can be removed for the case. Planned after merge, with the first real product setup.

**Host / environment**: the VM `factory-lab`, its scratch product `/Users/admin/uat/celestia-factory-test`
(its GitHub origin is the scratch repo, never the User's product repo), its Factory home and the `celestia`
CLI shim. The host is not the test bed.

**Harness gate**: Control FULL — the agent edits and pushes branches of the scratch product and runs the
real installer and the real `celestia` CLI. Observation FULL — the case reads the remote SHAs with
`git ls-remote`, the deploy record `registry/runtime.json` and the tree SHA of `.factory-runtime/` on
`origin/idea/x`. The printed `celestia start` summary is evidence only, never the pass condition.

**Priority**: Critical.

**Design ref**: `ARCHITECTURE-SPINE.md` `## Invariants & Rules` ("`main` is a setting"), AD-7, AD-9, AD-23;
`designs/01-project-structure/configuration.md` `main_branch`; `designs/01-project-structure/shared-domain.md`
`MainBranch`.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export PRODUCT="${PRODUCT:-/Users/admin/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
export CELESTIA="${CELESTIA:-$FACTORY_HOME/bin/celestia}"
export BLUEPRINT="${BLUEPRINT:?export BLUEPRINT to the product Blueprint path}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The guest checkout is this branch: `git -C "$PROJECT_ROOT" log -1 --format=%H` names the tested SHA  
- [ ] No Agent runs: `"$CELESTIA" stop` answers `Stopped.`  
- [ ] The product is clean on `main`: `git -C "$PRODUCT" status --porcelain` prints nothing  
- [ ] The heads before the case are saved:
  `git -C "$PRODUCT" ls-remote origin main staging > "$RUN_DIR/evidence/tc-mb01-before.txt"`  
- [ ] `$FACTORY_HOME/registry/runtime.json` is kept; the case never deletes it  

---

### Scenario 1: deploy and first sync use `idea/x`, and `main` does not move

**Priority**: Critical
**Design Ref**: spec AC 1; AD-7 sync; AD-9 deploy

**Given** origin holds `main` with one commit that `idea/x` does not hold, and `idea/x` holds the
installed Factory with `main_branch = "idea/x"`  
```bash
cd "$PRODUCT"
git fetch --quiet origin
git checkout --quiet -b idea/x origin/main
sed -i '' 's/^main_branch = .*/main_branch = "idea\/x"/' .factory-runtime/config/factory.toml
grep -q '^main_branch = "idea/x"' .factory-runtime/config/factory.toml \
  || echo 'main_branch = "idea/x"' >> .factory-runtime/config/factory.toml
npx --yes "$PROJECT_ROOT" install --main-branch idea/x > "$RUN_DIR/evidence/tc-mb01-install.txt" 2>&1
git add -A && git commit --quiet -m "chore: run the Factory on idea/x"
git push --quiet origin idea/x
git checkout --quiet main
echo "main only" > tc-mb01-main-only.txt
git add tc-mb01-main-only.txt && git commit --quiet -m "chore: a commit only main holds"
git push --quiet origin main
git checkout --quiet idea/x
git push --quiet origin --delete staging
git ls-remote origin main idea/x staging > "$RUN_DIR/evidence/tc-mb01-given.txt"
export MAIN_BEFORE="$(git rev-parse origin/main)"
export MAIN_ONLY="$MAIN_BEFORE"
export IDEA="$(git rev-parse origin/idea/x)"
```  
**When** the User runs `celestia start` on the Blueprint  
```bash
"$CELESTIA" start "$BLUEPRINT" > "$RUN_DIR/evidence/tc-mb01-start.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-mb01-start.txt"
git -C "$PRODUCT" fetch --quiet origin
git -C "$PRODUCT" ls-remote origin main idea/x staging > "$RUN_DIR/evidence/tc-mb01-after.txt"
cp "$FACTORY_HOME/registry/runtime.json" "$RUN_DIR/evidence/tc-mb01-runtime.json"
```  
**Then** the deploy SHA is the tree of `.factory-runtime/` on `idea/x`  
(verify: `jq -r .sha "$RUN_DIR/evidence/tc-mb01-runtime.json"` equals
`git -C "$PRODUCT" rev-parse "$IDEA:.factory-runtime"`)  

**And** `staging` starts at `idea/x` and holds no commit that only `main` holds  
(verify: `git -C "$PRODUCT" merge-base --is-ancestor "$IDEA" origin/staging` exits 0, and
`git -C "$PRODUCT" merge-base --is-ancestor "$MAIN_ONLY" origin/staging` exits 1)  

**And** `main`'s SHA is unchanged  
(verify: `git -C "$PRODUCT" rev-parse origin/main` equals `$MAIN_BEFORE`)  

## Cleanup

```bash
"$CELESTIA" stop
cd "$PRODUCT"
STAGING_BEFORE="$(awk '$2 == "refs/heads/staging" {print $1}' "$RUN_DIR/evidence/tc-mb01-before.txt")"
MAIN_SAVED="$(awk '$2 == "refs/heads/main" {print $1}' "$RUN_DIR/evidence/tc-mb01-before.txt")"
git checkout --quiet main
git push --quiet --force origin "$STAGING_BEFORE:refs/heads/staging" "$MAIN_SAVED:refs/heads/main"
git push --quiet origin --delete idea/x
git reset --quiet --hard "$MAIN_SAVED"
git branch --quiet -D idea/x
"$CELESTIA" start "$BLUEPRINT" && "$CELESTIA" stop
```

The last start deploys the runtime of `main` again, so the next case finds the Factory it expects. Keep
`registry/runtime.json`. Stop the VM after the run: `tart-box stop`.
