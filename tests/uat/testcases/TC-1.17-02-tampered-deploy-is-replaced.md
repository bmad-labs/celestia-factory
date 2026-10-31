# TC-1.17-02: A deployed tree changed on disk is redeployed from `main`

Proves Story 1.17 acceptance criterion 2 for the content hash: when the tree on disk no longer matches the
digest in `registry/runtime.json`, the runner copies the SHA again from `main` instead of running what is on
disk.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-06`).

**Host / environment**: the same scratch home as TC-1.17-01, after its first deploy.

## Preconditions

- [ ] `registry/runtime.json` names a deployed SHA (verify: `cat "$FACTORY_HOME/registry/runtime.json"`)
- [ ] Every file of that tree is read-only (verify: `find "$FACTORY_HOME/runtime/<sha>" -type f -perm +222 | wc -l` prints `0`)

---

### TC-1.17-02: An edited file in the deploy comes back from `main`

**Priority**: High
**Design Ref**: AD-9 "The deploy is read-only to sessions. The runner checks its hash every loop."

**Given** the deploy of `474cb8ea…` runs  
**When** someone with the same OS user opens the write bit of `config/factory.toml` and appends
`tampered = true`  
```bash
chmod u+w "$FACTORY_HOME/runtime/474cb8ea…/config" "$FACTORY_HOME/runtime/474cb8ea…/config/factory.toml"
printf 'tampered = true\n' >> "$FACTORY_HOME/runtime/474cb8ea…/config/factory.toml"
```  
**Then** the next loop copies `474cb8ea…` again from `main`  
  — verify: `grep -c "deployed runtime 474cb8ea" "$RUN_DIR/evidence/runner-tc1701-tc1702.log"` prints `2`  
**And** the file holds its committed 18 lines with no `tampered` line, mode `-r--r--r--`  
  — verify: `grep -c tampered "$FACTORY_HOME/runtime/474cb8ea…/config/factory.toml"` prints `0`  
**And** no health problem is opened, because the copy converged  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-17
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-06/summary.md`.
