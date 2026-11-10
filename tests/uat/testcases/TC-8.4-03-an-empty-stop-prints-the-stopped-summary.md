# TC-8.4-03: An empty stop prints the stopped summary and no progress line

Proves Story 8.4 acceptance criterion 4 (`epics.md:2126-2127`, FR-43, NFR-7): with no Agent saving, the
stop answers at once with `Stopped. No Agent runs.` and exit 0, prints no headline and no `Waited` line,
and still boots the launchd job out.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`; a scratch Factory home `$RUN_DIR/home` served by the real
`runner_app.py` of this checkout under the scratch launchd label `dev.celestia.cfuat-uat84.runner`; the
real `celestia` CLI. No session is registered, so nothing saves. No GitHub, keychain, product repo or
Claude Code turn is used.

**Harness gate**: Control YES — the case drives the real runner and the real CLI. Observation YES — it
reads the CLI's own stdout, stderr and exit code, never the product's own report.

## Preconditions

- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/runner_app.py"; echo $?` prints `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  

---

### TC-8.4-03: No Agent runs, so the stop answers at once

**Priority**: High
**Design Ref**: `epics.md:2126-2127` (Story 8.4, FR-43, NFR-7); `modules/control/usecases/stop_factory_usecase.py`
(no session records `stopping: false` and `finished_at`); `shared/transports/cli/runner_commands.py`
`_wait_until_stopped` (a first answer of `stopped` returns before any headline); `03-ingress-api/user-control.md`

**Given** a scratch runner with no registered session  
```bash
export RUN_DIR PROJECT_ROOT
export FACTORY_HOME="$RUN_DIR/home"
LABEL="dev.celestia.cfuat-uat84.runner"
mkdir -p "$FACTORY_HOME/registry" "$FACTORY_HOME/logs" "$RUN_DIR/evidence"
# The cases of one run share this scratch home, and a failed case keeps its state: start from the state a
# fresh home has, which is the Given this case asserts.
rm -f "$FACTORY_HOME/registry/sessions.json" "$FACTORY_HOME/registry/stop.json"

# `celestia stop` boots out the label of the checkout it runs in, so the case runs in a scratch
# checkout whose origin slug is `cfuat-uat84`: the label above, never the Factory repo's own.
mkdir -p "$RUN_DIR/product"
git -C "$RUN_DIR/product" init -q
git -C "$RUN_DIR/product" remote add origin https://github.com/cfuat/uat84 2>/dev/null || \
  git -C "$RUN_DIR/product" remote set-url origin https://github.com/cfuat/uat84

cat > "$RUN_DIR/env84.sh" <<ENV
export PROJECT_ROOT="$PROJECT_ROOT"
export FACTORY_HOME="$FACTORY_HOME"
celestia() { FACTORY_HOME="\$FACTORY_HOME" uv run --no-project "\$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" "\$@"; }
ENV

cat > "$FACTORY_HOME/runner.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array>
    <string>$(command -v uv)</string><string>run</string><string>--no-project</string>
    <string>$PROJECT_ROOT/runtime/celestia/apps/runner_app.py</string>
    <string>--home</string><string>$FACTORY_HOME</string>
    <string>--repo</string><string>cfuat/uat84</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$FACTORY_HOME/logs/runner.out.log</string>
  <key>StandardErrorPath</key><string>$FACTORY_HOME/logs/runner.err.log</string>
  <key>EnvironmentVariables</key><dict>
    <key>SSL_CERT_FILE</key><string>/etc/ssl/cert.pem</string>
  </dict>
</dict></plist>
PLIST
# Each case owns this label. A case that shares the scratch home may have left it loaded, and `bootstrap`
# then answers `Bootstrap failed: 5` while the old job keeps serving; the stale socket would also satisfy
# the wait below before the new runner binds. The runner unlinks a stale socket when it starts.
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$FACTORY_HOME/registry/runner.sock"
launchctl bootstrap "gui/$(id -u)" "$FACTORY_HOME/runner.plist"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 60 1 -- test -S "$FACTORY_HOME/registry/runner.sock"
```  
**Then** the runner answers and no session is registered  
(verify: `. "$RUN_DIR/env84.sh"; celestia status` exits 0, and
`python3 -c 'import json,os,sys; p=os.environ["FACTORY_HOME"]+"/registry/sessions.json"; print(json.load(open(p))["sessions"] if os.path.exists(p) else [])'`
prints `[]`)  
**And** no stop is recorded yet (verify: `test ! -f "$FACTORY_HOME/registry/stop.json"` exits 0)  

**When** the User runs `celestia stop`  
```bash
export RUN_DIR PROJECT_ROOT
. "$RUN_DIR/env84.sh"
export FACTORY_HOME="$RUN_DIR/home"
cd "$RUN_DIR/product"
celestia stop > "$RUN_DIR/evidence/tc-8403-stop-out.txt" 2> "$RUN_DIR/evidence/tc-8403-stop-err.txt"
echo "exit=$?" > "$RUN_DIR/evidence/tc-8403-exit.txt"
cat "$RUN_DIR/evidence/tc-8403-stop-out.txt" "$RUN_DIR/evidence/tc-8403-stop-err.txt" \
  "$RUN_DIR/evidence/tc-8403-exit.txt"

# The probe must tell "no match" (grep 1) from "file missing" (grep 2): an unreadable evidence file must
# never read as a pass.
if [ ! -f "$RUN_DIR/evidence/tc-8403-stop-err.txt" ] \
  || [ ! -f "$RUN_DIR/evidence/tc-8403-stop-out.txt" ]; then
  echo "PROGRESS-PROBE-ERROR: an evidence file is missing"
else
  grep -c 'Waited\|Stopping. Each Agent saves\|No Agent is saving' \
    "$RUN_DIR/evidence/tc-8403-stop-err.txt" \
    "$RUN_DIR/evidence/tc-8403-stop-out.txt" \
    > "$RUN_DIR/evidence/tc-8403-progress-count.txt"
  echo "grep=$?" >> "$RUN_DIR/evidence/tc-8403-progress-count.txt"
  cat "$RUN_DIR/evidence/tc-8403-progress-count.txt"
  if [ "$(grep -c ':0$' "$RUN_DIR/evidence/tc-8403-progress-count.txt")" = "2" ]; then
    echo PROGRESS-NONE
  else
    echo PROGRESS-FOUND
  fi
fi
```  
**Then** it prints `Stopped. No Agent runs.` and exits 0  
(verify: `head -1 "$RUN_DIR/evidence/tc-8403-stop-out.txt"` prints `Stopped. No Agent runs.` and
`cat "$RUN_DIR/evidence/tc-8403-exit.txt"` prints `exit=0`)  
**And** it prints no headline and no progress line  
(verify: the probe prints `PROGRESS-NONE` and never `PROGRESS-PROBE-ERROR`; both counts are `0` and the
probe's `grep=` line is `1`, which is "no match", not a missing file)  
**And** the launchd job is gone  
(verify: `launchctl print "gui/$(id -u)/dev.celestia.cfuat-uat84.runner"` fails with `Could not find service`)  

**Cleanup**:
```bash
launchctl bootout "gui/$(id -u)/dev.celestia.cfuat-uat84.runner" 2>/dev/null || true
rm -rf "$RUN_DIR/home" "$RUN_DIR/product"
```
