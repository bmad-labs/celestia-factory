#!/bin/sh
OUT="$1/tc-8102-set.json"
"$FACTORY_HOME/bin/celestia" contacts set --request-id uat:8.1:1 \
  --contacts '{"delivery-manager": ["review-lead"]}' | tee "$OUT"
