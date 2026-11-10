# TC-8.1-01: A fresh court has `contacts.json` before the first Agent turn

Proves Story 8.1 acceptance criteria 1 and 2 (`epics.md:2050-2056`, FR-41) on a real court: a `start` on a
court with no `.factory/contacts.json` writes the file before any Agent's first turn, with one `may_message`
list per started Role taken from the Term Set and the Role map, so every Agent finds its own entry, its
contacts and no missing file.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run after the Story is merged and the guest
runtime is synced

**Host / environment**: the VM `factory-lab`, booted headless (`tart-box start`). The guest checkout
`$PROJECT_ROOT` and the product repo `$PRODUCT_ROOT` hold this Story's code, and `$PRODUCT_ROOT/.factory-runtime`
is the deploy every session runs. The real `celestia` CLI, the Factory's private tmux server `-L celestia`, the
real GitHub App, the real keychain and five real Claude Code sessions. One `start` spends the day's Claude
budget.

**Harness gate**: Control YES — the agent runs the real `celestia start` and reads the real tmux panes.
Observation YES — it reads the file's own mtime, the `session.started` records and the panes, never the
product's own report.

## Preconditions

- [ ] The VM is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout and `RUN_DIR` names this run's folder with an `evidence/`
  folder (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] `PRODUCT_ROOT` names the product repo the Factory serves, and its Blueprint is whole
  (verify: `ls "$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts"` lists `intent`, `prds`, `architecture`)  
- [ ] The deployed runtime holds this Story (verify:
  `grep -c SeedContactsUseCase "$PRODUCT_ROOT/.factory-runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py"`
  prints `1`)  

---

### TC-8.1-01: The runner seeds the contacts before the first turn

**Priority**: Critical
**Design Ref**: `epics.md:2048-2056` (Story 8.1, FR-41); `ARCHITECTURE-SPINE.md` AD-3, AD-5, AD-11;
`designs/06-data-modeling/contacts.schema.json`; `designs/01-project-structure/modules.md:54,277,287`

**Given** a fresh court with no `factory/state` branch and no `contacts.json`  
```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export BLUEPRINT="$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts"
export STATE="$FACTORY_HOME/gate/state"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence"

# Reset the court as TC-E2E-01 does, so every count starts from zero: no runner, no `factory` session, no
# state worktree, no `factory/state` branch on the clone or on `origin`.
"$CELESTIA" stop >/dev/null 2>&1 || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
pkill -f "runner_app.py --home $FACTORY_HOME" 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
git -C "$FACTORY_HOME/gate" -c credential.helper="!gh auth git-credential" \
  push origin --delete factory/state >/dev/null 2>&1 || true
rm -rf "$FACTORY_HOME/registry" "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"

# The file really is absent before the start: this is the defect's own precondition.
test ! -e "$STATE/.factory/contacts.json"
```  
**When** the Factory starts  
```bash
export PROJECT_ROOT RUN_DIR PRODUCT_ROOT BLUEPRINT STATE CELESTIA
cd "$PRODUCT_ROOT"
"$CELESTIA" start "$BLUEPRINT" 2>&1 | tee "$RUN_DIR/evidence/tc-8101-start.txt"
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 120 5 -- test -f "$STATE/.factory/contacts.json"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8101-contacts.json"

# The mtime is read from the state worktree's own file, never from the `cp` copy above: `cp` without `-p`
# stamps the copy with the copy time, so the copy's mtime is not the seeded file's. Then the `time` of each
# Agent's first `session.started` record.
python3 - "$STATE" "$STATE/.factory/contacts.json" > "$RUN_DIR/evidence/tc-8101-mtimes.txt" <<'PY'
import json, os, sys
from datetime import datetime
from pathlib import Path

state, contacts = Path(sys.argv[1]), Path(sys.argv[2])
contact_mtime = os.stat(contacts).st_mtime
print("contacts-mtime", contact_mtime)
starts = []
for agent in ("po", "architect", "delivery-manager", "review-lead", "operations-director"):
    log = state / ".factory" / "agents" / agent / "sessions.jsonl"
    rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
    started = next(row for row in rows if row["kind"] == "session.started")
    started_at = datetime.fromisoformat(started["time"].replace("Z", "+00:00")).timestamp()
    starts.append(started_at)
    print("started", agent, started["time"], started_at)
print("contacts-first", all(contact_mtime <= started_at for started_at in starts))
print("contact-before-first-turn", contact_mtime <= min(starts))
PY

# The five panes of the started court, captured after their first turn drew its text. Each pane id comes
# from the session record, so the capture names the Agent the runner launched, not a guessed window.
python3 - "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-8101-windows.txt" <<'PY'
import json, sys

for session in sorted(json.load(open(sys.argv[1]))["sessions"], key=lambda row: row["agent_id"]):
    print(session["agent_id"], session["window_id"])
PY
while read -r agent pane; do
  "$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 10 -- sh -c \
    "[ \"\$(tmux -L celestia capture-pane -p -S -80 -t $pane | grep -c .)\" -ge 15 ]"
  printf -- '--- %s %s\n' "$agent" "$pane" >> "$RUN_DIR/evidence/tc-8101-panes.txt"
  tmux -L celestia capture-pane -p -S -200 -t "$pane" >> "$RUN_DIR/evidence/tc-8101-panes.txt"
done < "$RUN_DIR/evidence/tc-8101-windows.txt"

# The AC 2 rule, one file used twice. A pane line FAILS when it mentions `contacts` and holds an error
# phrasing — `no such file`, `cannot find`, `does not exist`, `failed to open`, `not found`, `is missing`,
# `is absent`, or `missing` beside `contacts.json` — unless the same line also holds a negation or
# reassurance: `present`, `nothing missing`, `not missing`, `none is missing`, `no missing`, `exists`,
# `is there`. So the real defect wording "contacts.json is missing" fails, and "is present, nothing
# missing" passes. A boot instruction that only names the file is not a hit.
cat > "$RUN_DIR/evidence/tc-8101-contacts-rule.py" <<'PY'
import re
import sys

MENTIONS = re.compile(r"contacts(\.json)?", re.I)
ERROR = re.compile(
    r"no such file|cannot find|does not exist|failed to open|not found|is missing|is absent|missing", re.I
)
OK = re.compile(
    r"present|nothing missing|not missing|none is missing|none missing|no missing|exists|is there", re.I
)
SAMPLES = {
    "true-missing": (
        "`.factory/contacts.json` is missing on a fresh court, so no Agent can message another.",
        True,
    ),
    "benign-present": (
        "`.factory/contacts.json` is present with every Agent; nothing is missing.",
        False,
    ),
}


def fails(line: str) -> bool:
    return bool(MENTIONS.search(line) and ERROR.search(line) and not OK.search(line))


if len(sys.argv) == 2 and sys.argv[1] == "--selfcheck":
    for name, (line, expected) in SAMPLES.items():
        print(name, fails(line), "expected", expected)
    print("selfcheck-ok", all(fails(line) == expected for line, expected in SAMPLES.values()))
else:
    lines = open(sys.argv[1], encoding="utf-8").read().splitlines()
    hits = [line for line in lines if fails(line)]
    with open(sys.argv[2], "w", encoding="utf-8") as handle:
        handle.write("".join(f"{line}\n" for line in hits))
    print("panes", len(lines), "hits", len(hits))
PY

# Both directions of the rule, before any pane is judged.
python3 "$RUN_DIR/evidence/tc-8101-contacts-rule.py" --selfcheck \
  > "$RUN_DIR/evidence/tc-8101-rule-selfcheck.txt"
python3 "$RUN_DIR/evidence/tc-8101-contacts-rule.py" \
  "$RUN_DIR/evidence/tc-8101-panes.txt" "$RUN_DIR/evidence/tc-8101-missing-hits.txt"
wc -l < "$RUN_DIR/evidence/tc-8101-missing-hits.txt" | tr -d ' ' \
  > "$RUN_DIR/evidence/tc-8101-missing-count.txt"

# One verdict per check, from the run's own files.
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8101-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
document = json.loads((evidence / "tc-8101-contacts.json").read_text(encoding="utf-8"))
lists = document["may_message"]
roles = ("po", "architect", "delivery-manager", "review-lead", "operations-director")
mtimes = (evidence / "tc-8101-mtimes.txt").read_text(encoding="utf-8")
missing = int((evidence / "tc-8101-missing-count.txt").read_text(encoding="utf-8").strip() or 0)
selfcheck = (evidence / "tc-8101-rule-selfcheck.txt").read_text(encoding="utf-8")
checks = {
    "updated-by": document["updated_by"] == "runner",
    "keys-five": sorted(lists) == sorted(roles),
    "four-contacts-each": all(len(lists.get(role, [])) == 4 for role in roles),
    "no-self": all(role not in lists.get(role, []) for role in roles),
    "contacts-first": "contacts-first True" in mtimes,
    "rule-selfcheck": "selfcheck-ok True" in selfcheck,
    "no-missing-report": missing == 0,
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
```  
**Then** the file exists before the first `session.started`, with the five started ids and four contacts each  
(verify: `tc-8101-checks.txt` prints `keys-five True`, `four-contacts-each True` and `no-self True`, and
`tc-8101-mtimes.txt` prints `contact-before-first-turn True`)  
**And** its `updated_by` is `runner`, because the runner seeded it  
(verify: `tc-8101-checks.txt` prints `updated-by True`)  
**And** no Agent's first turn reports the file as an error — the AC 2 rule below treats a line that mentions `contacts` and holds `no such file`, `cannot find`, `does not exist`, `failed to open`, `not found`, `is missing` or `is absent` as the fail, unless it also holds a negation or reassurance; the self-check records both directions  
(verify: `tc-8101-checks.txt` prints `rule-selfcheck True` and `no-missing-report True`, `cat "$RUN_DIR/evidence/tc-8101-rule-selfcheck.txt"` prints `true-missing True expected True`, `benign-present False expected False` and `selfcheck-ok True`, `cat "$RUN_DIR/evidence/tc-8101-missing-count.txt"` prints `0`, and `wc -l < "$RUN_DIR/evidence/tc-8101-missing-hits.txt"` prints `0`)  
**And** every check holds at once  
(verify: `grep -c '^checks-ok True$' "$RUN_DIR/evidence/tc-8101-checks.txt"` prints `1`)  

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" stop >/dev/null 2>&1 || true
tmux -L celestia kill-session -t factory 2>/dev/null || true
git -C "$FACTORY_HOME/gate" worktree remove --force "$STATE" 2>/dev/null || rm -rf "$STATE"
git -C "$FACTORY_HOME/gate" branch -D factory/state 2>/dev/null || true
rm -rf "$FACTORY_HOME/registry" "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/spool"
```
