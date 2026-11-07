#!/bin/bash
# Run one case script on the guest, detached from the ssh channel.
# The case's own stand-ins (`sleep 3600 &`) inherit the script's stdout, so an attached ssh call would wait an
# hour for them; the script writes to a guest log instead and the caller polls for the CASE_EXIT marker.
#   run-case.sh <case-name>   e.g. case02
set -u
CASE_ID="$1"
GUEST=admin@192.168.64.50
SSH=(ssh -i "$HOME/.ssh/factory_lab" -o IdentitiesOnly=yes -o UserKnownHostsFile="$HOME/.tart-box/known_hosts" "$GUEST")
RUN=2026-11-07-06
GUEST_RUN=/Users/admin/celestia-factory/tests/uat/run/$RUN
GUEST_LOG="/tmp/${CASE_ID}.log"
HOST_RUN=/Users/tannt/Work/GIT/Personal/Sources/celestia-factory/tests/uat/run/$RUN
FOLDER="tc-64${CASE_ID#case}"

"${SSH[@]}" "rm -rf $GUEST_RUN/$FOLDER; mkdir -p $GUEST_RUN/$FOLDER"
scp -q -i "$HOME/.ssh/factory_lab" -o IdentitiesOnly=yes -o UserKnownHostsFile="$HOME/.tart-box/known_hosts" \
  "$HOST_RUN/$CASE_ID.sh" "$GUEST:$GUEST_RUN/$CASE_ID.sh"
"${SSH[@]}" "cd /Users/admin/celestia-factory && rm -f $GUEST_LOG && nohup bash -c 'bash $GUEST_RUN/$CASE_ID.sh; echo CASE_EXIT=\$? >> $GUEST_LOG' > $GUEST_LOG 2>&1 & echo launched"
for _ in $(seq 1 150); do
  sleep 10
  if "${SSH[@]}" "grep -q '^CASE_EXIT=' $GUEST_LOG" 2>/dev/null; then break; fi
done
"${SSH[@]}" "tail -1 $GUEST_LOG"
scp -q -i "$HOME/.ssh/factory_lab" -o IdentitiesOnly=yes -o UserKnownHostsFile="$HOME/.tart-box/known_hosts" \
  "$GUEST:$GUEST_LOG" "$HOST_RUN/$CASE_ID.log"
scp -q -r -i "$HOME/.ssh/factory_lab" -o IdentitiesOnly=yes -o UserKnownHostsFile="$HOME/.tart-box/known_hosts" \
  "$GUEST:$GUEST_RUN/$FOLDER/evidence/." "$HOST_RUN/$FOLDER/evidence/"
echo "pulled $CASE_ID"
