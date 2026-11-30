#!/bin/sh
set -u
cd "/Users/admin/.celestia/bmad-labs-celestia-factory-test/work/po"
"/Users/admin/.celestia/bmad-labs-celestia-factory-test/bin/celestia" pr open < "/Users/admin/celestia-factory/tests/uat/run/2026-11-29-07/evidence/tc-8303-request.json" \
  > "/Users/admin/celestia-factory/tests/uat/run/2026-11-29-07/evidence/tc-8303-answer.json" 2>&1
echo $? > "/Users/admin/celestia-factory/tests/uat/run/2026-11-29-07/evidence/tc-8303-exit.txt"
