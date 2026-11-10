#!/bin/sh
# Host-side seamless login for a Factory running in the Tart guest.
#
# The guest runs `celestia login`, which holds the OAuth child and its URL. This script opens that URL
# on the host, waits for the code the page offers to be copied, sends it to the guest, and verifies.
# The code is never printed, logged or written to a file.
set -eu

GUEST=admin@192.168.64.50
SSH_KEY="$HOME/.ssh/factory_lab"
KNOWN="$HOME/.tart-box/known_hosts"
REMOTE="cd ~/uat/celestia-factory-test && ~/.celestia/bmad-labs-celestia-factory-test/bin/celestia"
SSH="ssh -i $SSH_KEY -o IdentitiesOnly=yes -o UserKnownHostsFile=$KNOWN $GUEST"

out=$($SSH "zsh -lic '$REMOTE login'" 2>&1)
url=$(printf '%s' "$out" | grep -o 'https://claude\.com/cai/oauth/authorize[^ ,]*' | head -1)
if [ -z "$url" ]; then
  printf '%s\n' "$out"
  exit 1
fi

echo "Opening the Claude Code sign-in page on this Mac."
open "$url"

# A code is a token-like string the page offers to copy, never the URL and never prose.
is_code() {
  printf '%s' "$1" | grep -Eq '^[A-Za-z0-9_-]{16,}(#[A-Za-z0-9_-]+)?$'
}

base=$(pbpaste 2>/dev/null || true)
echo "Sign in, then click Copy code on the page. Waiting up to five minutes."
i=0
while [ "$i" -lt 600 ]; do
  sleep 0.5
  i=$((i + 1))
  code=$(pbpaste 2>/dev/null || true)
  [ "$code" = "$base" ] && continue
  is_code "$code" || continue
  base=$code
  $SSH "zsh -lic '$REMOTE login --code \"$code\"'" >/dev/null 2>&1 || true
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    if $SSH "zsh -lic '$REMOTE auth'" 2>/dev/null | grep -q 'logged in'; then
      $SSH "zsh -lic '$REMOTE auth'"
      exit 0
    fi
    sleep 1
  done
  echo "That code was not accepted; copy the code the page shows and I will try again."
done

echo "No code was copied in five minutes; the login expires."
exit 1
