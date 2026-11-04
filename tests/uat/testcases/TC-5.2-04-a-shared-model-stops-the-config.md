# TC-5.2-04: A shared model stops the config

Proves Story 5.2 acceptance criterion 4 (`epics.md:1509-1510`, FR-9, AD-21): given a scratch home whose
`profiles/review-lead.toml` names the Dev Agent's model, config load refuses it with `CF608` naming the
file and the key, the runner keeps answering `celestia status` with that problem, and no session starts.

**Status**: PASS 2026-11-05 (VM, run `tests/uat/run/2026-11-05-02/`), 7/7 checks

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. The case edits only the scratch copy of the Profile, which is Protected in a real product
repo; no real GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.2-04: `CF608` names `profiles/review-lead.toml` and `model`, and nothing starts

**Priority**: High
**Design Ref**: `01-project-structure/configuration.md:34-58` (the Profiles and their models);
`01-project-structure/error-codes.md:52` (`CF608`); `shared/config/load_config.py` `_check_review_lead_model`;
`apps/runner_app.py:425-427` (the `config` health problem); AD-21; FR-9

**Given** a started harness home whose Review Lead Profile names the Dev Agent's model  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5204-harness-first.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5204-harness-first.txt"
. "$HARNESS/env.sh"
DEV_MODEL=$(python3 -c 'import sys,tomllib; print(tomllib.load(open(sys.argv[1], "rb"))["model"])' \
  "$FACTORY_HOME/config/profiles/dev.toml")
python3 - "$FACTORY_HOME/config/profiles/review-lead.toml" "$DEV_MODEL" <<'PY'
import re, sys
path, model = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
open(path, "w", encoding="utf-8").write(re.sub(r"(?m)^model = .*$", f'model = "{model}"', text, count=1))
PY
grep '^model' "$FACTORY_HOME/config/profiles/dev.toml" "$FACTORY_HOME/config/profiles/review-lead.toml" \
  | tee "$RUN_DIR/evidence/tc-5204-models.txt"
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-5204-harness-second.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5204-harness-second.txt"
```  
**Then** the first start answered and the deploy finished — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5204-harness-first.txt"` prints `1` and `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-5204-harness-first.txt"` prints `1`  
**And** both Profiles name the same model — verify: `python3 -c 'import sys; lines=[l.split("=")[1].strip() for l in open(sys.argv[1])]; print(lines[0] == lines[1])' "$RUN_DIR/evidence/tc-5204-models.txt"` prints `True`  
**And** the runner answered again after the edit — verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-5204-harness-second.txt"` prints `1`  

**When** the runner answers `celestia status`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
celestia status --json > "$RUN_DIR/evidence/tc-5204-status.json" 2>&1
cat "$RUN_DIR/evidence/tc-5204-status.json"
python3 - "$RUN_DIR/evidence/tc-5204-status.json" "$FACTORY_HOME/registry/sessions.json" \
  > "$RUN_DIR/evidence/tc-5204-facts.txt" <<'PY'
import json, os, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))["data"]
config = [problem for problem in data["health_problems"] if "profiles/review-lead.toml" in problem]
print("problems", len(data["health_problems"]))
for problem in config:
    print("config", problem)
sessions = json.load(open(sys.argv[2], encoding="utf-8"))["sessions"] if os.path.exists(sys.argv[2]) else []
print("sessions", len(sessions))
PY
cat "$RUN_DIR/evidence/tc-5204-facts.txt"
```  
**Then** one health problem names the Profile file and its key — verify: `grep -c '^config profiles/review-lead.toml: model: ' "$RUN_DIR/evidence/tc-5204-facts.txt"` prints `1`  
**And** the problem quotes the shared model, so the User sees what to change — verify: `grep -c "is the Dev Agent's model" "$RUN_DIR/evidence/tc-5204-facts.txt"` prints `1`  
**And** no session starts — verify: `grep -c '^sessions 0$' "$RUN_DIR/evidence/tc-5204-facts.txt"` prints `1`  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
