#!/bin/sh
# Stop the Story 3.7 harness and remove its scratch home. The deployed runtime is installed read-only, so
# the home is made writable before the removal.
pgrep -fl "runner_app.py --home /tmp/cfuat-37" | awk '{print $1}' | xargs -r kill 2>/dev/null || true
sleep 1
if [ -d /tmp/cfuat-37 ]; then
  chmod -R u+w /tmp/cfuat-37 2>/dev/null || true
  rm -rf /tmp/cfuat-37
fi
test ! -e /tmp/cfuat-37
echo "home_removed=$?"
