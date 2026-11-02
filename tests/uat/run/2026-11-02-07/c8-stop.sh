#!/bin/sh
# C8: reproduce `celestia stop` with five idle sessions and time it.
# The runner of /tmp/cfuat-38/home serves; the five sessions are live `sleep` processes registered as
# Agents of the five Roles. A launchd job holds the label `celestia stop` boots out, so the command runs
# to its own end instead of failing the bootout.
set -u
R=/Users/admin/celestia-factory/tests/uat/run/2026-11-02-07
H=/tmp/cfuat-38/home
export FACTORY_HOME="$H"
export PATH="$H/bin:/opt/homebrew/bin:$PATH"

rm -f "$H/registry/sessions.json" "$H/registry/stop.json" "$R/evidence/c8-pids.txt"
for pair in "po po" "architect architect" "delivery-manager delivery-manager" \
  "review-lead review-lead" "lab-1-dev dev"; do
  set -- $pair
  sleep 900 &
  pid=$!
  SESSION_PID=$pid python3 "$R/write-session.py" "$1" "$2" >> "$R/evidence/c8-pids.txt"
done

cat > /tmp/cfuat-38/c8.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>dev.celestia.bmad-labs-celestia-factory-test.runner</string>
  <key>ProgramArguments</key><array><string>/bin/sleep</string><string>3600</string></array>
  <key>RunAtLoad</key><true/>
</dict>
</plist>
PLIST
launchctl bootout "gui/$(id -u)/dev.celestia.bmad-labs-celestia-factory-test.runner" 2>/dev/null
launchctl bootstrap "gui/$(id -u)" /tmp/cfuat-38/c8.plist
echo "label: $(launchctl print gui/$(id -u)/dev.celestia.bmad-labs-celestia-factory-test.runner >/dev/null 2>&1; echo $?)"

cd /Users/admin/uat/celestia-factory-test
start=$(date +%s)
"$H/bin/celestia" stop --json > "$R/evidence/c8-stop.json" 2>&1
code=$?
end=$(date +%s)
echo "exit=$code" >> "$R/evidence/c8-stop.json"
echo "elapsed_seconds=$((end - start))" > "$R/evidence/c8-elapsed.txt"
cat "$R/evidence/c8-elapsed.txt" "$R/evidence/c8-stop.json"
echo "== registry after"; cat "$H/registry/sessions.json"
echo "== stop.json after"; cat "$H/registry/stop.json" 2>&1
