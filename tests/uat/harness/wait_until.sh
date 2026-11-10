#!/bin/sh
#
# Poll a command until it succeeds, then say how long it took.
#
# A live Agent is ready when a fact is true, not when a timer expires: `celestia status` reads
# `Running. 5 idle.`, a record line appears, a process is gone. Sleeping for a guessed duration either
# wastes the wait or returns too early and reads a half-written state.
#
# Usage: wait_until.sh <timeout_seconds> <interval_seconds> -- <command> [args...]
# Exit:  0 the command succeeded; 1 the timeout passed; 2 bad usage.
#
# Example, over SSH into the VM:
#   wait_until.sh 420 10 -- ssh guest \
#     'grep -q decision.recorded "$HOME/.celestia/demo/gate/state/.factory/decisions.jsonl"'

usage() {
    echo "usage: wait_until.sh <timeout_seconds> <interval_seconds> -- <command> [args...]" >&2
}

if [ "$#" -lt 4 ]; then
    usage
    exit 2
fi

timeout=$1
interval=$2
shift 2

case $timeout in
    '' | *[!0-9]*)
        echo "timeout_seconds must be a positive integer, got '$timeout'" >&2
        exit 2
        ;;
esac
case $interval in
    '' | *[!0-9]*)
        echo "interval_seconds must be a positive integer, got '$interval'" >&2
        exit 2
        ;;
esac
if [ "$timeout" -le 0 ] || [ "$interval" -le 0 ]; then
    echo "timeout_seconds and interval_seconds must be greater than zero" >&2
    exit 2
fi

if [ "$1" != "--" ]; then
    usage
    exit 2
fi
shift

start=$(date +%s)
attempt=0
while :; do
    attempt=$((attempt + 1))
    if "$@" >/dev/null 2>&1; then
        echo "met after $(( $(date +%s) - start ))s (attempt $attempt): $*"
        exit 0
    fi
    elapsed=$(( $(date +%s) - start ))
    if [ "$elapsed" -ge "$timeout" ]; then
        echo "not met after ${elapsed}s (attempt $attempt): $*" >&2
        exit 1
    fi
    echo "  ${elapsed}s: not yet"
    sleep "$interval"
done
