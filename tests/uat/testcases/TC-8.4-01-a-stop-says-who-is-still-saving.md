# TC-8.4-01: A stop says who is still saving, at least every 5 s

Proves Story 8.4 acceptance criteria 1 and 2 (`epics.md:2116-2121`, FR-43, NFR-7) on a real runner: after
`control.stop`, `celestia stop` prints the headline `Stopping. Each Agent saves its work first.` once (the
standard summary, so a health clause may follow it), then one progress line at least every 5 s that names
how many Agents still save and how long it has waited, and the next line counts one fewer when a save
lands.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`; a scratch Factory home `$RUN_DIR/home` served by the real
`runner_app.py` of this checkout under the scratch launchd label `dev.celestia.cfuat-uat84.runner`; the real
`celestia` CLI; the Factory's private tmux server `-L celestia`, which `TmuxCliApi` is fixed to, with five
panes of this run's own session `uat84` whose pids are registered as the five shared Agents. No GitHub,
keychain, product repo or Claude Code turn is used: the config is deliberately missing, so no wake reaches
a pane. The five panes save nothing until the case sends `celestia final-save` to two of them.

**Harness gate**: Control YES — the case drives the real runner, the real CLI and the real tmux panes.
Observation YES — it reads the CLI's own timestamped progress lines and `registry/stop.json`, never the
product's own report.

## Preconditions

- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/runner_app.py"; echo $?` prints `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  

---

### TC-8.4-01: Five Agents save, two of them finish first

**Priority**: High
**Design Ref**: `epics.md:2116-2121` (Story 8.4, FR-43, NFR-7); `ARCHITECTURE-SPINE.md` AD-1 "Shutdown"
(`registry/stop.json` holds the progress); `03-ingress-api/user-control.md` (stdout is the summary);
`shared/domain/entities/shutdown.py` `Shutdown.saving`; `shared/domain/constants/timings.py`
`STOP_PROGRESS_SECONDS`; `shared/transports/cli/runner_commands.py` `StopWatch` and `_progress_line`

**Given** a scratch runner with five registered sessions that have not saved  
```bash
export RUN_DIR PROJECT_ROOT
export FACTORY_HOME="$RUN_DIR/home"
LABEL="dev.celestia.cfuat-uat84.runner"
mkdir -p "$FACTORY_HOME/registry" "$FACTORY_HOME/logs" "$RUN_DIR/evidence"
# The cases of one run share this scratch home, and a failed case keeps its state: start from the state a
# fresh home has, so the "no stop is recorded yet" assertion below is about this case.
rm -f "$FACTORY_HOME/registry/sessions.json" "$FACTORY_HOME/registry/stop.json"

# `celestia stop` boots out the label of the checkout it runs in, `<label> = dev.celestia.<origin slug>.runner`,
# so the case runs in a scratch checkout whose origin slug is `cfuat-uat84`: the label above, never the
# Factory repo's own.
mkdir -p "$RUN_DIR/product"
git -C "$RUN_DIR/product" init -q
git -C "$RUN_DIR/product" remote add origin https://github.com/cfuat/uat84 2>/dev/null || \
  git -C "$RUN_DIR/product" remote set-url origin https://github.com/cfuat/uat84

cat > "$RUN_DIR/env84.sh" <<ENV
export PROJECT_ROOT="$PROJECT_ROOT"
export FACTORY_HOME="$FACTORY_HOME"
celestia() { FACTORY_HOME="\$FACTORY_HOME" uv run --no-project "\$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" "\$@"; }
ENV

# A launchd job of this run's own label, so `celestia stop` has a job to boot out.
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

# The first `uv run` builds an environment and may say so on stderr; one warm call keeps the progress
# capture below to the stop's own lines.
. "$RUN_DIR/env84.sh"
celestia status > /dev/null 2>&1 || true

# Five panes, one per shared Agent, on the Factory's own tmux server: the runner closes a session's
# window by the id it read here, so both must name one server. A pane's shell pid is its session pid.
tmux -L celestia kill-session -t uat84 2>/dev/null || true
tmux -L celestia new-session -d -s uat84 -n po -x 200 -y 50
for agent in architect delivery-manager review-lead operations-director; do
  tmux -L celestia new-window -d -t uat84 -n "$agent"
done
# `-s` is required: `list-panes -t <session>` lists the current window only, and the five `new-window`
# calls leave `po` current, so the registry step below would see one pane.
tmux -L celestia list-panes -s -t uat84 -F '#{window_name} #{pane_pid} #{window_id}' \
  > "$RUN_DIR/evidence/tc-8401-panes.txt"

python3 - "$FACTORY_HOME" "$RUN_DIR/evidence/tc-8401-panes.txt" <<'PY'
import json, sys, uuid
from datetime import UTC, datetime
from pathlib import Path

home, panes = Path(sys.argv[1]), Path(sys.argv[2])
roles = ["po", "architect", "delivery-manager", "review-lead", "operations-director"]
windows = {
    name: (int(pid), window_id)
    for name, pid, window_id in (line.split() for line in panes.read_text().splitlines())
}
missing = [role for role in roles if role not in windows]
if missing:
    raise SystemExit(f"tc-8401: no pane for {missing}; list-panes printed {sorted(windows)}")
now = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
document = {
    "sessions": [
        {
            "agent_id": role,
            "role": role,
            "session_id": str(uuid.uuid4()),
            "pid": windows[role][0],
            "display_name": role,
            "window_id": windows[role][1],
            "marker": f"uat84-{role}",
            "runtime_sha": "0" * 40,
            "started_at": now,
            "status": "idle",
            "compactions": 0,
            "compactions_unplanned": 0,
        }
        for role in roles
    ],
    "updated_at": now,
}
Path(home, "registry", "sessions.json").write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
print("registered", sorted(role for role in windows))
PY
```  
**Then** the runner answers and the registry holds five Agents  
(verify: `python3 -c 'import json,os; print([s["agent_id"] for s in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"]])'`
prints the five ids)  
**And** no stop is recorded yet (verify: `test ! -f "$FACTORY_HOME/registry/stop.json"` exits 0)  

**When** the User runs `celestia stop` and, after its first progress line, two Agents finish their save  
```bash
export RUN_DIR PROJECT_ROOT
. "$RUN_DIR/env84.sh"
export FACTORY_HOME="$RUN_DIR/home"
cd "$RUN_DIR/product"
mkfifo "$RUN_DIR/evidence/tc-8401-progress.fifo"
while IFS= read -r line; do
  printf '%s %s\n' "$(python3 -c 'import time; print(f"{time.time():.2f}")')" "$line"
done < "$RUN_DIR/evidence/tc-8401-progress.fifo" > "$RUN_DIR/evidence/tc-8401-stop.txt" &
READER=$!
( celestia stop > "$RUN_DIR/evidence/tc-8401-stop-out.txt" \
    2> "$RUN_DIR/evidence/tc-8401-progress.fifo"
  echo "exit=$?" > "$RUN_DIR/evidence/tc-8401-exit.txt" ) &

# A progress line proves the wait is under way, so the saves land on a running stop, not a guess.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 30 1 -- grep -q 'Waited' "$RUN_DIR/evidence/tc-8401-stop.txt"
cp "$FACTORY_HOME/registry/stop.json" "$RUN_DIR/evidence/tc-8401-stop-record-notice.json"

tmux -L celestia send-keys -t uat84:po \
  "FACTORY_HOME=$FACTORY_HOME uv run --no-project $PROJECT_ROOT/runtime/celestia/apps/cli_app.py final-save" Enter
tmux -L celestia send-keys -t uat84:architect \
  "FACTORY_HOME=$FACTORY_HOME uv run --no-project $PROJECT_ROOT/runtime/celestia/apps/cli_app.py final-save" Enter

# The two saves drop the count; one more progress line proves it before the record is read.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 60 1 -- \
  grep -Eq '[0-3] Agents? (is|are) still saving|No Agent is saving now' "$RUN_DIR/evidence/tc-8401-stop.txt"
cp "$FACTORY_HOME/registry/stop.json" "$RUN_DIR/evidence/tc-8401-stop-record-saved.json"

"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 240 2 -- test -f "$RUN_DIR/evidence/tc-8401-exit.txt"
wait "$READER"

# Read the evidence: the timestamps, the gaps, the counts, the saves and the answer, all from the run's
# own files. The count may drop when a step ends as well as when a save lands (a killed Agent ends too),
# so the drop is tied to the two `final-save` calls this case made, not to the number alone.
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8401-checks.txt" <<'PY'
import json, re, sys
from pathlib import Path

HEADLINE = "Stopping. Each Agent saves its work first."
evidence = Path(sys.argv[1])
rows = [
    line.split(" ", 1)
    for line in (evidence / "tc-8401-stop.txt").read_text(encoding="utf-8").splitlines()
    if line
]
stamps = [float(stamp) for stamp, _ in rows]
texts = [text for _, text in rows]
counts = []
for text in texts:
    match = re.match(r"(\d+) Agents? (?:is|are) still saving", text)
    if match:
        counts.append(int(match.group(1)))
    elif text.startswith("No Agent is saving now"):
        counts.append(0)
gaps = [later - earlier for earlier, later in zip(stamps, stamps[1:])]
headlines = sum(text.startswith(HEADLINE) for text in texts)
record = json.loads((evidence / "tc-8401-stop-record-saved.json").read_text(encoding="utf-8"))
steps = {step["agent_id"]: step for step in record["sessions"]}
saved = all("final_save_at" in steps.get(agent, {}) for agent in ("po", "architect"))


def count_line(text):
    return bool(re.match(r"(\d+) Agents? (?:is|are) still saving", text)) or text.startswith(
        "No Agent is saving now"
    )


count_lines = [index for index, text in enumerate(texts) if count_line(text)]
drop_at = next((position for position, count in enumerate(counts) if count <= 3), None)
# The stamp of the line that carried the drop, measured from the headline: the 180 s kill lands far later.
drop_seconds = None if drop_at is None else stamps[count_lines[drop_at]] - stamps[0]
summary = (evidence / "tc-8401-stop-out.txt").read_text(encoding="utf-8").splitlines()[0]
exit_line = (evidence / "tc-8401-exit.txt").read_text(encoding="utf-8").strip()
print("headline", texts[0].startswith(HEADLINE))
print("headline-count", headlines)
print("lines", len(texts))
print("gaps", [round(gap, 2) for gap in gaps])
print("gap-ok", all(gap <= 5.0 for gap in gaps))
print("counts", counts)
print("count-drops", bool(counts) and counts[0] == 5 and min(counts) <= 3)
print("saved", saved)
print("drop-seconds", drop_seconds)
print("drop-inside-180", drop_seconds is not None and drop_seconds < 180.0)
print("summary", summary)
print("exit", exit_line)
print(
    "checks-ok",
    all(
        [
            texts[0].startswith(HEADLINE),
            headlines == 1,
            all(gap <= 5.0 for gap in gaps),
            bool(counts) and counts[0] == 5 and min(counts) <= 3,
            saved,
            drop_seconds is not None and drop_seconds < 180.0,
            summary.startswith("Stopped. No Agent runs."),
            exit_line == "exit=0",
        ]
    ),
)
PY
cat "$RUN_DIR/evidence/tc-8401-checks.txt"
```  
**Then** exactly one line begins with the headline, and the first line is that one  
(verify: `tc-8401-checks.txt` prints `headline True`, `headline-count 1`)  
**And** the gap between lines is never more than 5 s, read from fractional stamps  
(verify: `tc-8401-checks.txt` prints `gap-ok True` and no `gaps` entry above `5.0`)  
**And** the first progress line counts five and a later line counts three or fewer, after the two saves  
this case sent  
(verify: `tc-8401-checks.txt` prints `counts` with `5` first, `count-drops True`, `saved True` for `po`  
and `architect`, and `drop-inside-180 True` — the drop cannot be the 180 s kill)  
**And** the stop answers `Stopped. No Agent runs.` with exit 0  
(verify: `tc-8401-checks.txt` prints `summary Stopped. No Agent runs.` and `exit exit=0`)  
**And** every check holds at once  
(verify: `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8401-checks.txt"` prints `1`)  

**Cleanup**:
```bash
launchctl bootout "gui/$(id -u)/dev.celestia.cfuat-uat84.runner" 2>/dev/null || true
# Only the session this case opened: the server is the Factory's own, so it keeps its other sessions.
tmux -L celestia kill-session -t uat84 2>/dev/null || true
rm -f "$RUN_DIR/evidence/tc-8401-progress.fifo"
rm -rf "$RUN_DIR/home" "$RUN_DIR/product"
```
