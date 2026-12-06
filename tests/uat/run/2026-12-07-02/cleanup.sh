#!/bin/zsh
# Cleanup for TC-9.20-01: stop the court, remove the seeded records, restore factory.toml.
export PROJECT_ROOT=/Users/admin/celestia-factory
export PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test
export FACTORY_HOME=/Users/admin/.celestia/bmad-labs-celestia-factory-test
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-12-07-02
export CELESTIA=$FACTORY_HOME/bin/celestia
export FACTORY=$FACTORY_HOME/gate/state/.factory
E=$RUN_DIR/evidence

cd "$PRODUCT_ROOT" || exit 2
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$E/s4-dm-inbox-before-clean.jsonl"
cp "$FACTORY/agents/delivery-manager/turns.jsonl" "$E/s4-dm-turns-before-clean.jsonl"

"$CELESTIA" stop > "$E/cleanup-stop.txt" 2>&1
printf '%s stop exit %s\n' "$(date -u +%FT%TZ)" "$?"

python3 -I - "$FACTORY/agents/delivery-manager/inbox.jsonl" "$FACTORY/agents/delivery-manager/turns.jsonl" <<'PY'
import json, sys
for path, prefix in ((sys.argv[1], "uat:9-20:s4:item:"), (sys.argv[2], "uat:9-20:s4:turn:")):
    kept = []
    removed = 0
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip() and json.loads(line).get("request_id", "").startswith(prefix):
                removed += 1
            else:
                kept.append(line)
    with open(path, "w", encoding="utf-8") as handle:
        handle.writelines(kept)
    print(path, "removed", removed)
PY

cp "$E/factory.toml.before" "$PRODUCT_ROOT/.factory-runtime/config/factory.toml"
git -C "$PRODUCT_ROOT" commit -qam "chore: restore factory.toml after TC-9.20-01"
git -C "$PRODUCT_ROOT" push -q origin main
printf '%s factory.toml restored and pushed, exit %s\n' "$(date -u +%FT%TZ)" "$?"
git -C "$PRODUCT_ROOT" log --oneline -1
git -C "$PRODUCT_ROOT" status --short
