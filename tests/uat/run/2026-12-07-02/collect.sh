#!/bin/zsh
# Collect the evidence files the case names, from the records as they stand.
export PROJECT_ROOT=/Users/admin/celestia-factory
export FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-12-07-02
export PRODUCT_REPO=bmad-labs/celestia-factory-test
export STORY=todo-cli.4
export STORY2=todo-cli.5
export STORY3=todo-cli.6
export FACTORY=$FACTORY_HOME/gate/state/.factory
E=$RUN_DIR/evidence

jq -c "select(.story_id==\"$STORY\")" "$FACTORY/obligations.jsonl" > "$E/s1-obligations.jsonl"
jq -c 'select(.kind=="inbox.item" and .item=="notice" and .to=="delivery-manager")' \
  "$FACTORY/agents/delivery-manager/inbox.jsonl" | grep todo-cli.4 > "$E/s1-dm-ring-notice.jsonl"
jq -c 'select(.problems[]?.check=="obligation-overdue")' "$FACTORY/health.jsonl" > "$E/s1-health.jsonl"
jq -c 'select(.item=="health")' "$FACTORY/agents/operations-director/inbox.jsonl" > "$E/s1-od-items.jsonl"
jq -c "select(.kind==\"escalation.opened\" and .story_id==\"$STORY\")" "$FACTORY/escalations.jsonl" \
  > "$E/s1-escalation.jsonl"

jq -c "select(.story_id==\"$STORY2\")" "$FACTORY/obligations.jsonl" > "$E/s2-obligations.jsonl"
cp "$FACTORY/runs/$STORY2/state.jsonl" "$E/s2-run-state.jsonl" 2>/dev/null || \
  printf 'no run for %s: runs/ holds %s\n' "$STORY2" "$(ls "$FACTORY/runs")" > "$E/s2-run-state.txt"

printf 'NOT RUN: %s never entered a lab, so no run:%s:validating key exists. Runs present: %s\n' \
  "$STORY3" "$STORY3" "$(ls "$FACTORY/runs")" > "$E/s3-not-run.txt"

jq -c 'select(.obligation=="item:04aba564-de61-4431-acd8-a0c1bf33a2eb")' "$FACTORY/obligations.jsonl" \
  > "$E/s4-item-sequence.jsonl"
jq -c 'select(.id=="01a24d58-7d9c-71bc-85ff-a5f357a1c685")' "$FACTORY/agents/operations-director/inbox.jsonl" \
  > "$E/s4-od-health-item.jsonl"
jq -c 'select(.request_id=="runner:obligation:item:04aba564-de61-4431-acd8-a0c1bf33a2eb:escalation")' \
  "$FACTORY/escalations.jsonl" > "$E/s4-escalation.jsonl"
jq -c 'select(.story_id=="todo-cli.4" and .kind=="escalation.opened")' "$FACTORY/escalations.jsonl" \
  > "$E/scope-escalation-105.jsonl"
tail -3 "$FACTORY/health.jsonl" > "$E/health-tail.jsonl"
cat "$FACTORY/budget.json" > "$E/budget.json"

zsh -ilc 'gh issue view 113 --repo bmad-labs/celestia-factory-test --json title,body,labels,assignees,state' \
  > "$E/s4-issue-113.json" 2>&1
zsh -ilc 'gh issue view 105 --repo bmad-labs/celestia-factory-test --json title,body,labels,assignees,state' \
  > "$E/scope-issue-105.json" 2>&1

ls -1 "$E"
