#!/bin/sh
# Run one command in the factory-lab guest. Section 15's plain ssh picks up too many host keys, so the
# key and the known-hosts file are named explicitly.
exec ssh -i "$HOME/.ssh/factory_lab" -o IdentitiesOnly=yes \
  -o UserKnownHostsFile="$HOME/.tart-box/known_hosts" admin@192.168.64.50 "$@"
