#!/usr/bin/env python3
"""Build case04.sh from the case file: its fenced bash blocks verbatim, in file order, with each prose
verify command spliced in after the block it checks. Nothing in a block is retyped."""
import pathlib
import re
import sys

CASE = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2])
text = CASE.read_text(encoding="utf-8")
lines = text.splitlines()

fence = re.compile(r"^```bash$")
blocks = []  # (start_line_no_of_first_body_line, [body lines])
i = 0
while i < len(lines):
    if fence.match(lines[i]):
        body = []
        j = i + 1
        while j < len(lines) and not lines[j].startswith("```"):
            body.append(lines[j])
            j += 1
        blocks.append((i + 2, body))
        i = j + 1
    else:
        i += 1

if len(blocks) != 4:
    sys.exit(f"expected 4 bash blocks, found {len(blocks)}")

given, merge, park, cleanup = (b for _, b in blocks)

VERIFIES = {
    156: ("the runner restarted over the seeded home",
          ["""grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6404-restart.txt\""""]),
    157: ("Story 6-2's run reads building",
          ["""grep -c '"to":"building"' "$FACTORY/runs/6-2/state.jsonl\""""]),
    191: ("the merge still answered ok",
          ["""python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6404-merge.json\""""]),
    192: ("no restart record was written",
          ["""grep -c '^stop_present False$' "$RUN_DIR/evidence/tc-6404-facts.txt\""""]),
    193: ("no Epic-restart notice in either inbox, one outcome item for the merge alone",
          ["""grep -c '^notices delivery-manager 0$' "$RUN_DIR/evidence/tc-6404-facts.txt\"""",
           """grep -c '^notices review-lead 0$' "$RUN_DIR/evidence/tc-6404-facts.txt\"""",
           """grep -c '^outcomes delivery-manager 1$' "$RUN_DIR/evidence/tc-6404-facts.txt\"""",
           """grep -c '^outcomes review-lead 0$' "$RUN_DIR/evidence/tc-6404-facts.txt\""""]),
    194: ("the refusal kept the ask, marked by the unit and its last Story",
          ["""grep -c '^asks 1$' "$RUN_DIR/evidence/tc-6404-facts.txt\"""",
           """grep -c '^ask epic-6 6-2$' "$RUN_DIR/evidence/tc-6404-facts.txt\""""]),
    195: ("the claim is refused while the ask holds",
          ["""python3 -c 'import json,sys; answer=json.load(open(sys.argv[1])); print(answer["code"], "epic-restart" in answer["message"], "epic-6" in answer["message"])' "$RUN_DIR/evidence/tc-6404-claim.json\""""]),
    196: ("the runner logged why it waits",
          ["""grep -c 'epic-6: Story 6-2 has not ended; the Epic restart waits' "$RUN_DIR/evidence/tc-6404-runner.log\""""]),
    231: ("the park ran through the runner",
          ["""python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["status"])' "$RUN_DIR/evidence/tc-6404-park.json\""""]),
    232: ("Story 6-2 reads parked, so the unit has no Story left that runs",
          ["""grep -c '"to":"parked"' "$FACTORY/runs/6-2/state.jsonl\""""]),
    233: ("the held ask became a real restart, one record with both steps",
          ["""grep -c '^steps 2$' "$RUN_DIR/evidence/tc-6404-retry.txt\""""]),
    234: ("each Role holds one notice keyed by the unit, Story 6-2 and the Role",
          ["""grep -c '^notices delivery-manager 1$' "$RUN_DIR/evidence/tc-6404-retry.txt\"""",
           """grep -c '^key runner:notice:epic-restart:epic-6:6-2:delivery-manager$' "$RUN_DIR/evidence/tc-6404-retry.txt\"""",
           """grep -c '^key runner:notice:epic-restart:epic-6:6-2:review-lead$' "$RUN_DIR/evidence/tc-6404-retry.txt\""""]),
    235: ("the pending ask is dropped once the steps land",
          ["""grep -c '^ask_units -$' "$RUN_DIR/evidence/tc-6404-retry.txt\""""]),
}


def verify_block(caption, commands):
    out = [f'echo "--- verify: {caption}"', "set -x", *commands, 'echo "verify_exit=$?"', "set +x", ""]
    return out


SNAP = """
# --- out of band: content snapshots of the ask, the stop record, the run state, health and both inboxes
snapshot() {
  local tag="$1"
  mkdir -p "$tag"
  for f in registry/epic-restart.json registry/stop.json runs/6-2/state.jsonl registry/health.json \\
           gate/state/.factory/agents/delivery-manager/inbox.jsonl \\
           gate/state/.factory/agents/review-lead/inbox.jsonl; do
    if [ -e "$FACTORY_HOME/$f" ]; then
      cp "$FACTORY_HOME/$f" "$tag/$(printf '%s' "$f" | tr / _)"
    fi
  done
}
(
  last=""
  while [ ! -e "$RUN_DIR/evidence/tc-6404-watch-stop" ]; do
    ts=$(date -u +%Y%m%dT%H%M%SZ)
    now=""
    for f in registry/epic-restart.json registry/stop.json runs/6-2/state.jsonl registry/health.json; do
      p="$FACTORY_HOME/$f"
      if [ -e "$p" ]; then now="$now $f=$(shasum -a 256 "$p" | cut -c1-12)"; fi
    done
    if [ "$now" != "$last" ]; then
      last="$now"
      snapshot "$RUN_DIR/evidence/tc-6404-snap-$ts"
      echo "$ts$now" >> "$RUN_DIR/evidence/tc-6404-snapshots.txt"
    fi
    sleep 2
  done
) & WATCH=$!
"""

HELD = """
# --- held state, captured between the merge and the park
snapshot "$RUN_DIR/evidence/tc-6404-held"
cp "$FACTORY/runs/6-2/state.jsonl" "$RUN_DIR/evidence/tc-6404-state-before-park.jsonl"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6404-inbox-dm-before-park.jsonl"
cp "$FACTORY/agents/review-lead/inbox.jsonl" "$RUN_DIR/evidence/tc-6404-inbox-lead-before-park.jsonl" 2>/dev/null || true
cp "$FACTORY_HOME/registry/epic-restart.json" "$RUN_DIR/evidence/tc-6404-ask-before-park.json"
"""

AFTER = """
# --- final state, after the restart landed
snapshot "$RUN_DIR/evidence/tc-6404-after"
cp "$FACTORY/runs/6-2/state.jsonl" "$RUN_DIR/evidence/tc-6404-run-state.jsonl"
cp "$FACTORY_HOME/registry/stop.json" "$RUN_DIR/evidence/tc-6404-stop.json" 2>/dev/null || echo "stop record absent"
cp "$FACTORY_HOME/registry/health.json" "$RUN_DIR/evidence/tc-6404-health.json" 2>/dev/null || echo "no health.json (no health problem)"
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6404-inbox-dm.jsonl"
cp "$FACTORY/agents/review-lead/inbox.jsonl" "$RUN_DIR/evidence/tc-6404-inbox-lead.jsonl"
test -e "$FACTORY_HOME/registry/epic-restart.json" \\
  && cp "$FACTORY_HOME/registry/epic-restart.json" "$RUN_DIR/evidence/tc-6404-ask-after.json"
test ! -e "$FACTORY_HOME/registry/epic-restart.json"; echo "ask_after_absent=$?"
test ! -e "$FACTORY_HOME/registry/health.json"; echo "health_absent=$?"
# the watcher stops before the cleanup removes the home
: > "$RUN_DIR/evidence/tc-6404-watch-stop"
wait "$WATCH" 2>/dev/null
"""

out = [
    "#!/bin/bash",
    "# Generated from tests/uat/testcases/TC-6.4-04-a-running-story-holds-the-restart-back.md: each fenced",
    "# bash block verbatim and in file order, with each prose verify command spliced after the block it",
    "# checks. The only added lines are the guest PATH, the RUN_DIR/PROJECT_ROOT prefix the test plan",
    "# exports, and the out-of-band snapshots the run brief asks for.",
    'export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"',
    "export PROJECT_ROOT=/Users/admin/celestia-factory",
    "export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-07",
    'mkdir -p "$RUN_DIR/evidence"',
    "",
    "# --- case fenced block 1 (Given), file line %d" % blocks[0][0],
    *given,
    "",
    *verify_block(*VERIFIES[156]),
    *verify_block(*VERIFIES[157]),
    SNAP,
    "# --- case fenced block 2 (When: the Retro merge), file line %d" % blocks[1][0],
    *merge,
    "",
    *verify_block(*VERIFIES[191]),
    *verify_block(*VERIFIES[192]),
    *verify_block(*VERIFIES[193]),
    *verify_block(*VERIFIES[194]),
    *verify_block(*VERIFIES[195]),
    *verify_block(*VERIFIES[196]),
    HELD,
    "# --- case fenced block 3 (When: the park), file line %d" % blocks[2][0],
    *park,
    "",
    *verify_block(*VERIFIES[231]),
    *verify_block(*VERIFIES[232]),
    *verify_block(*VERIFIES[233]),
    *verify_block(*VERIFIES[234]),
    *verify_block(*VERIFIES[235]),
    AFTER,
    "# --- case fenced block 4 (Cleanup), file line %d" % blocks[3][0],
    *cleanup,
    "",
    "echo CASE_DONE",
]
OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"wrote {OUT} from {len(blocks)} blocks")
