source /tmp/uat8107/env.sh
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export STATE="$FACTORY_HOME/gate/state"
mkdir -p "$RUN_DIR/evidence"
test -f "$STATE/.factory/contacts.json"

# The loop runs every 60 s. `git log` exits 0 with no output when no commit names the path, so the wait
# must ask for both facts: a commit that names the file, and a working copy equal to `HEAD`.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- sh -c \
  'git -C "$1" log --format=%H -n 1 -- .factory/contacts.json | grep -q . &&
   test -z "$(git -C "$1" status --porcelain -- .factory/contacts.json)"' _ "$STATE"
SHA="$(git -C "$STATE" log --format=%H -n 1 -- .factory/contacts.json)"
git -C "$STATE" log --format='%H %s' -n 3 -- .factory/contacts.json \
  | tee "$RUN_DIR/evidence/tc-8103-state-log.txt"
git -C "$STATE" show "$SHA:.factory/contacts.json" > "$RUN_DIR/evidence/tc-8103-state-show.json"
git -C "$STATE" show --stat --format='%H %s' "$SHA" > "$RUN_DIR/evidence/tc-8103-state-stat.txt"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8103-working.json"

python3 - "$RUN_DIR/evidence" "$SHA" > "$RUN_DIR/evidence/tc-8103-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence, sha = Path(sys.argv[1]), sys.argv[2]
subject = (evidence / "tc-8103-state-log.txt").read_text(encoding="utf-8").splitlines()[0].split(" ", 1)[1]
committed = json.loads((evidence / "tc-8103-state-show.json").read_text(encoding="utf-8"))
working = json.loads((evidence / "tc-8103-working.json").read_text(encoding="utf-8"))
roles = ("po", "architect", "delivery-manager", "review-lead", "operations-director")
checks = {
    "commit-subject": subject.startswith("state: "),
    "commit-names-the-file": ".factory/contacts.json" in (evidence / "tc-8103-state-stat.txt").read_text(encoding="utf-8"),
    "committed-five-lists": sorted(committed["may_message"]) == sorted(roles),
    "committed-by-runner": committed["updated_by"] == "runner",
    "same-as-working": committed == working,
}
print("sha", sha)
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
cat "$RUN_DIR/evidence/tc-8103-checks.txt"

