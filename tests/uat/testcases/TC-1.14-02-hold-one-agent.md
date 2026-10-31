# TC-1.14-02: Hold one Agent by fixed id or by display name

Proves Story 1.14 acceptance criterion 3 on a real runner: `celestia hold <agent>` sets that Agent's
`hold` flag in `control.json`, `--off` clears it, a display name resolves to the same fixed id, and an
unknown name is refused with `CF102`.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-02`).

**Host / environment**: the scratch home of TC-1.14-01, with the three sessions still registered and
the Factory running. The term set cannot load (the config is missing), so a display name resolves
through the registry only.

## Preconditions

- [ ] `$FACTORY_HOME/gate/state/.factory/control.json` holds no holds (verify: `python3 -c 'import json; print(json.load(open("'$FACTORY_HOME'/gate/state/.factory/control.json"))["holds"])'` prints `[]`)
- [ ] `review-lead` is registered as `Neuvillette` (verify: `python3 -c 'import json; print([s["display_name"] for s in json.load(open("'$FACTORY_HOME'/registry/sessions.json"))["sessions"] if s["agent_id"]=="review-lead"])'` prints `['Neuvillette']`)

---

### TC-1.14-02: Hold, hold by id, release, unknown name

**Priority**: High
**Design Ref**: `03-ingress-api/rpc/control.hold.md` (request, `CF102`, the "is on hold" example); `designs/03-ingress-api/user-control.md` "hold `<agent>` / release `<agent>`"; `ARCHITECTURE-SPINE.md` AD-12 (the `send-keys` gate); `modules/control/usecases/set_hold_usecase.py`

**Given** the Factory runs with no Agent held  
**When** the User says "hold Neuvillette"  
```bash
cd "$SCRATCH_CHECKOUT"
FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia" hold Neuvillette > "$RUN_DIR/evidence/tc-1402-hold-display-name.txt" 2>&1
echo "hold exit=$?" >> "$RUN_DIR/evidence/tc-1402-hold-display-name.txt"
```  
**Then** the summary names the display name — verify: `head -1 "$RUN_DIR/evidence/tc-1402-hold-display-name.txt"` starts `Neuvillette is on hold.`  
**And** `control.json` holds the fixed id — verify: `python3 -c 'import json; print(json.load(open("'$FACTORY_HOME'/gate/state/.factory/control.json"))["holds"])'` prints `['review-lead']`  

**When** the User holds a second Agent by its fixed id  
```bash
FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia" hold po --json > "$RUN_DIR/evidence/tc-1402-hold-by-id.json" 2>&1
```  
**Then** the file holds both ids — verify: the same `control.json` read prints `['po', 'review-lead']`  
**And** the JSON answer names the display name — verify: `grep -o "Nahida is on hold." "$RUN_DIR/evidence/tc-1402-hold-by-id.json"` prints it  

**When** the User releases both  
```bash
FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia" hold Neuvillette --off > "$RUN_DIR/evidence/tc-1402-release.txt" 2>&1
echo "release exit=$?" >> "$RUN_DIR/evidence/tc-1402-release.txt"
FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia" hold po --off > /dev/null
```  
**Then** `control.json` holds no Agent — verify: the same read prints `[]`  
**And** the summary says released — verify: `head -1 "$RUN_DIR/evidence/tc-1402-release.txt"` starts `Neuvillette is released.`  

**When** the User holds an Agent that does not exist  
```bash
FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia" hold nobody --json > "$RUN_DIR/evidence/tc-1402-unknown.json" 2>&1
echo "unknown exit=$?" >> "$RUN_DIR/evidence/tc-1402-unknown.json"
```  
**Then** the answer is `CF102` and the exit code is 2 — verify: `grep -o '"code": "CF102"' "$RUN_DIR/evidence/tc-1402-unknown.json"` prints it, and `grep "unknown exit=2"` matches the file  
**And** `control.json` is unchanged — verify: the holds read still prints `[]`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/control.json"
```

## Observed (2026-11-01)

| Command | Summary | `holds` after |
| --- | --- | --- |
| `hold Neuvillette` | `Neuvillette is on hold.` | `['review-lead']` |
| `hold po --json` | `Nahida is on hold.` (JSON object) | `['po', 'review-lead']` |
| `hold Neuvillette --off` | `Neuvillette is released.` | `['po']` |
| `hold po --off` | `Nahida is released.` | `[]` |
| `hold nobody --json` | `CF102`, exit 2 | `[]` |
