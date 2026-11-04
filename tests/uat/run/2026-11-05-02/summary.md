# UAT run 2026-11-05-02 — Story 5.2 (Review Lead reviews each PR with fresh eyes)

Fresh runner session. Cases TC-5.2-01 … TC-5.2-04 run on the Tart VM; TC-5.2-05 stays BLOCKED.

This run reruns the two cases corrected after run `2026-11-05-01` (TC-5.2-01, TC-5.2-04) and repeats the
two that passed there (TC-5.2-02, TC-5.2-03) on the corrected harness checkout.

## Environment

| Item | Value |
| --- | --- |
| Guest | `factory-lab`, `admin@192.168.64.50`, `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 (`Apple M5 (Virtual)`) |
| Guest checkout | `/Users/admin/celestia-factory` (`PROJECT_ROOT`) |
| Guest run folder | `/tmp/cfuat-run/2026-11-05-02` (`RUN_DIR`, `evidence/`) |
| Host checkout | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` |
| Host branch / SHA | `feat/5-2-review-lead-reviews-each-pr` at `7c235dbdb0adb7d94251feebdac8697ceba5ab58` |
| Sync point | `rsync -a --delete` of the host **working tree** (HEAD plus the Story 5.2 uncommitted changes, including the two corrected cases) into the guest before the run; verified at 2026-11-04T08:57Z with `rsync -an --delete` (no differences), and after the run by sha256 on `runtime/celestia/shared/domain/rules/review_packet.py`, `runtime/celestia/shared/config/load_config.py` and both corrected case files: host and guest digests match |
| Mode | Headless (`tart-box start`); no `cua-vm`, no window, no screenshot needed — every assertion reads a record, a JSON answer or a log |
| Clock | Host and guest both read 2026-11-04 UTC during the run; the run folder name is the one assigned to this session |

## Results

| Case | Result | Evidence |
| --- | --- | --- |
| TC-5.2-01 A ready PR moves to `reviewing` with its packet | PASS — 11/11 | `evidence/tc-5201-*` |
| TC-5.2-02 A red check refuses the review | PASS — 6/6 | `evidence/tc-5202-*` |
| TC-5.2-03 A failed Holdout refuses the review | PASS — 6/6 | `evidence/tc-5203-*` |
| TC-5.2-04 A shared model stops the config | PASS — 7/7 | `evidence/tc-5204-*` |
| TC-5.2-05 The skill starts one fresh reviewer subagent | BLOCKED — a reviewer subagent is a Claude Code `Task` call inside a live session; the guest cannot show the prompt a subagent received, and this case needs a real Review Lead turn on the User's Mac. | — |

Counts: 4 PASS, 0 FAIL, 1 BLOCKED. No product defect found.

### What each PASS observed

- **TC-5.2-01**: `celestia run set` answered `{"status": "ok", "code": "CF000", … "from": "validating",
  "to": "reviewing"}`, `state.jsonl` grew to 4 records with `last review-lead validating reviewing
  3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345 42`, and `data.review_packet` is exactly
  `["## CI at 3f9a1c2", "factory-quality: success", "factory-quality/tests: success", "", "## Holdout Scenarios at 3f9a1c2", "HS-07: pass"]`.
  The corrected `gh` shim logged the single call
  `["api", "repos/acme/uat37/commits/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345/check-runs", "--paginate"]`
  (`evidence/tc-5201-gh-check-runs.jsonl`, 139 bytes).
- **TC-5.2-02**: answer `refused CF304`, message
  ``factory-quality is not green at `3f9a1c2`: factory-quality: failure``, `state.jsonl` unchanged (`3	3`).
- **TC-5.2-03**: answer `refused CF304`, message ``Holdout Scenario HS-07 failed at `3f9a1c2` ``,
  `state.jsonl` unchanged (`3	3`).
- **TC-5.2-04**: after the scratch `profiles/review-lead.toml` took the Dev model (`True` for equal
  models), the runner answered again (`socket_exit=0`) and `celestia status --json` returned exactly one
  health problem: `profiles/review-lead.toml: model: 'claude-sonnet-5-5' is the Dev Agent's model; the
  Review Lead needs a stronger one`; `sessions 0` (the scratch home has no `registry/sessions.json`).

## Failures

None. TC-5.2-01 assertion A11 and TC-5.2-04 assertions A4–A7, which failed in run `2026-11-05-01`,
pass on the corrected cases:

- `python3 -c 'import json,sys; a=json.loads(open(sys.argv[1]).readline())["argv"]; print(a)' "$RUN_DIR/evidence/tc-5201-gh-check-runs.jsonl"`
  printed the three-element list above.
- `grep -c '^config profiles/review-lead.toml: model: ' …` printed `1`, the shared-model sentence printed
  `1`, and `grep -c '^sessions 0$' …` printed `1`.

## Housekeeping

- No product code, case file or harness file was edited to make a case pass. Only the case `**Status**`
  lines and test-plan §5 result cells record this run.
- Each case ran in one guest shell so the registered `SESSION_PID` stayed alive for the `When` block.
- Every case ended with `stop-harness.sh` printing `tmux_stopped=0` and `home_removed=0`; `/tmp/cfuat-37`
  is absent after the run and the harness tmux server (`-L celestia`) is gone.
- `pre-existing runner pid 424` (`/Users/admin/uat/celestia-factory-test`) is not from this run and was
  left running. The VM was left running as instructed (`tart-box status`: `factory-lab is running`).
