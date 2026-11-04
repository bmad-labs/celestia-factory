# UAT run 2026-11-05-01 — Story 5.2 (Review Lead reviews each PR with fresh eyes)

Fresh runner session. Cases TC-5.2-01 … TC-5.2-04 run on the Tart VM; TC-5.2-05 stays BLOCKED.

## Environment

| Item | Value |
| --- | --- |
| Guest | `factory-lab`, `admin@192.168.64.50`, `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 (`Apple M5 (Virtual)`) |
| Guest checkout | `/Users/admin/celestia-factory` (`PROJECT_ROOT`) |
| Guest run folder | `/tmp/cfuat-run/2026-11-05-01` (`RUN_DIR`, `evidence/`) |
| Host checkout | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` |
| Host branch / SHA | `feat/5-2-review-lead-reviews-each-pr` at `7c235dbdb0adb7d94251feebdac8697ceba5ab58` |
| Sync point | `rsync -a --delete` into the guest at 2026-11-04T08:43Z over the **working tree** (HEAD plus the Story 5.2 uncommitted changes); verified after the run with `rsync -an --delete` (no differences) and by sha256 on `runtime/celestia/shared/domain/rules/review_packet.py`, `runtime/celestia/shared/config/load_config.py`, `runtime/celestia/apps/runner_app.py`, `skills/factory-review-lead/SKILL.md`, `tests/uat/testcases/TC-5.2-01-a-ready-pr-moves-to-reviewing-with-its-packet.md` |
| Mode | Headless (`tart-box start`); no `cua-vm`, no window, no screenshot needed — every assertion reads a record, a JSON answer or a log |
| Clock | Host and guest both read 2026-11-04 UTC during the run; the run folder name is the one assigned to this session |

## Results

| Case | Result | Evidence |
| --- | --- | --- |
| TC-5.2-01 A ready PR moves to `reviewing` with its packet | FAIL — 10 of 11 assertions hold; A11 cannot observe the `gh` read. Product behaviour correct. | `evidence/tc-5201-*`, `evidence/diag-b-*` |
| TC-5.2-02 A red check refuses the review | PASS — 6/6 | `evidence/tc-5202-*` |
| TC-5.2-03 A failed Holdout refuses the review | PASS — 6/6 | `evidence/tc-5203-*` |
| TC-5.2-04 A shared model stops the config | FAIL — 4 of 7 assertions hold; the `When` command answers prose, not JSON. Product behaviour correct. | `evidence/tc-5204-*`, `evidence/diag-a-*` |
| TC-5.2-05 The skill starts one fresh reviewer subagent | BLOCKED — a reviewer subagent is a Claude Code `Task` call inside a live session; the guest cannot show the prompt a subagent received, and this case needs a real Review Lead turn on the User's Mac. | — |

Counts: 2 PASS, 2 FAIL, 1 BLOCKED. No product defect found.

## Failures

### TC-5.2-01 — assertion A11: the `gh` read is not in the log

The case replaces the harness `gh` shim with:

```sh
case "$*" in
  *"/check-runs"*) cat "$RUN_DIR/evidence/tc-5201-checks.json" ;;
  *) exec python3 "$HARNESS/fake-gh.py" "$@" ;;
esac
```

Only `fake-gh.py` appends to `$UAT_GH_LOG` (`tests/uat/harness/story-3-7/fake-gh.py:23`). The `cat` branch logs nothing, so the evidence file is empty and the assertion cannot pass.

Command:

```bash
python3 -c 'import json,sys; a=json.loads(open(sys.argv[1]).readline())["argv"]; print(a)' "$RUN_DIR/evidence/tc-5201-gh-check-runs.jsonl"
```

Observed:

```
Traceback (most recent call last):
  ...
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
```

`evidence/tc-5201-gh-check-runs.jsonl` is 0 bytes. The call is not missing from the product: the earlier `grep` for the PR SHA found nothing, and the only `check-runs` line in `evidence/gh-calls.jsonl` is the loop digest's staging read,
`{"argv": ["api", "repos/acme/uat37/commits/c0c8dadcce9bc3f68828edbc10e407c450415239/check-runs", "--paginate"], ...}`.

Diagnostic re-run with the same shim plus one appended log line produced exactly the expected list, so the product does read the checks once at the PR SHA:

```
{"argv": ["api", "repos/acme/uat37/commits/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345/check-runs", "--paginate"]}
```

That is `evidence/diag-b-gh-check-runs.jsonl`; `evidence/diag-b-reviewing.json` holds the same packet as the real run. Fix: make the case's shim log the argv before `cat`.

All other TC-5.2-01 assertions hold: `answer ok CF000 validating reviewing`, `records 4`,
`last review-lead validating reviewing 3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345 42`, both check lines, `HS-07: pass`, and the exact six-element packet.

### TC-5.2-04 — the `When` command is not JSON

Command:

```bash
celestia status > "$RUN_DIR/evidence/tc-5204-status.json" 2>&1
```

Observed (`evidence/tc-5204-status.json`, 91 bytes):

```
Running. No Agent runs yet.
Budget used today: 0 %. 1 health problem.
No question for you.
```

The facts script then raised `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)`, so `evidence/tc-5204-facts.txt` is 0 bytes and A5, A6 and A7 each printed `0`. The case needs `celestia status --json`; every other case that reads `data.*` uses the flag.

Diagnostic with `--json` (`evidence/diag-a-status.json`) answers:

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"state": "running", "summary": "Running. No Agent runs yet.\nBudget used today: 0 %. 1 health problem.\nNo question for you.", "agents": [], "budget_used": 0.0, "open_escalations": 0, "guard": "normal", "health_problems": ["profiles/review-lead.toml: model: 'claude-sonnet-5-5' is the Dev Agent's model; the Review Lead needs a stronger one"], "runtime_sha": null}}
```

A5 and A6 would pass on that answer. A7 would still fail: the script also opens
`$FACTORY_HOME/registry/sessions.json`, and a fresh harness home has no such file —
`setup.py:218` creates `registry/` and writes no sessions document — so the read raises
`FileNotFoundError: '/tmp/cfuat-37/home/registry/sessions.json'` (`evidence/diag-a-facts.txt`).
"No session starts" is true in the stronger sense that no sessions file exists at all; the case needs
to treat an absent file as zero.

The four Given assertions held: `socket_exit=0` and `deployed_exit=0` on the first start, both Profiles
on `claude-sonnet-5-5` (`True`), and `socket_exit=0` again after the edit on the same home.

## Housekeeping

- No product code, case file, harness file or test-plan row was edited to make a case pass. Only the `**Status**` lines and the test-plan §5 result cells record this run.
- Diagnostics are separate from the case blocks; both are labelled `diag-` in `evidence/`.
- Every case ended with `stop-harness.sh` printing `home_removed=0`; `/tmp/cfuat-37` is absent after the run, and the harness tmux server (`-L celestia`) and runner are gone.
- `pre-existing runner pid 424` (`/Users/admin/uat/celestia-factory-test`, started 08:42:53 at guest boot) is not from this run and was left running, as was the VM.
