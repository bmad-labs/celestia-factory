# UAT run 2026-11-05-07 — Story 5.5 (rescue after five Review Cycles)

## Environment

- **Guest**: Tart VM `factory-lab` (`tart-box status` at run start: `factory-lab is running (pid 18636) at 192.168.64.50`), user `admin`, reached over SSH with `~/.ssh/factory_lab`. Headless: the run used `tart-box start`; no `gui`/`vnc` boot and no desktop step.
- **Guest checkout**: `/Users/admin/celestia-factory` (rsync copy, no `.git`, so no guest SHA). Paths substituted in the cases: `PROJECT_ROOT=/Users/admin/celestia-factory`, `RUN_DIR=/tmp/cfuat-run/2026-11-05-07`.
- **Host checkout**: `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` at `12d34a9c6450b2d5aaa5e632cd922d1c31c90228`, working tree dirty (13 modified, 5 untracked — the Story 5.5 build).
- **Sync point**: guest tree mtime `Nov 4 17:11` (guest clock); verified byte-identical at run start by `shasum -a 256` on `runtime/celestia/shared/domain/rules/escalation.py` (`2d8f357e…c35c4a` host and guest) and `tests/uat/testcases/TC-5.5-01-…md` (`d11ce3a1…7b6b8266` host and guest).
- **Harness**: `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37`, real `runner_app.py`, `fake-gh.py` stand-in, `claude-stand-in.py`. No real GitHub, keychain, product repo or Claude Code turn.

## Results

| Case | Verdict | Checks | Evidence |
| --- | --- | --- | --- |
| TC-5.5-01 The fifth Review Cycle is allowed and the sixth is refused | FAIL | 13/19 | `evidence/tc5501-checks.txt`, `evidence/tc5501-script.log` |
| TC-5.5-02 The rescue Escalation reaches the User | FAIL | 11/12 | `evidence/tc5502-checks.txt`, `evidence/tc-5502-facts.txt` |
| TC-5.5-03 The parked Story waits and resumes after the answer | FAIL | 14/15 | `evidence/tc5503-checks.txt`, `evidence/tc-5503-park-facts.txt` |

Counts: 0 PASS, 3 FAIL, 0 BLOCKED. Every failing check is in the case's own evidence step. Each product fact the three cases assert was observed true; see **Product behaviour observed** below.

## Failures

### TC-5.5-01 — the refusal summary reads a file the case just made invalid JSON

The case appends `exit=$?` to `tc-5501-sixth.json`, then loads that same file with `json.load`:

```bash
celestia run set <<'JSON' > "$RUN_DIR/evidence/tc-5501-sixth.json" 2>&1
...
echo "exit=$?" >> "$RUN_DIR/evidence/tc-5501-sixth.json"
python3 - "$RUN_DIR/evidence/tc-5501-sixth.json" > "$RUN_DIR/evidence/tc-5501-refusal.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
```

Observed, `evidence/tc5501-script.log:39`:

```
json.decoder.JSONDecodeError: Extra data: line 2 column 1 (char 179)
```

So `evidence/tc-5501-refusal.txt` is 0 bytes and checks `tc5501-10`, `-11`, `-13`, `-14`, `-15`, `-16` fail. The refused answer itself is right (`evidence/tc-5501-sixth.json`):

```
{"status": "refused", "code": "CF413", "message": "`review_cycle`: Story 5-5 has spent 5 Review Cycles, the cap of 5; raise a `rescue` Escalation and wait for the User's answer"}
exit=3
```

### TC-5.5-02 — the label assertion does not match the value the case prints

The case prints a Python list, then greps a pattern that allows one character around the label:

```bash
print("labels:", [argv[i + 1] for i, word in enumerate(argv) if word == "--label"])
...
grep -c '^labels: .factory:escalation.$' "$RUN_DIR/evidence/tc-5502-facts.txt"
```

Observed, `evidence/tc-5502-facts.txt:1`:

```
labels: ['factory:escalation']
```

`['` and `']` are two characters each, so the pattern cannot match. Check `tc5502-05` fails; the other 11 pass.

### TC-5.5-03 — the escalation-record grep expects a space the record writer never writes

```bash
grep -c '"escalation_kind": "rescue"' "$FACTORY/escalations.jsonl"
```

The JSONL writer emits compact separators (`runtime/celestia/shared/files/repositories/jsonl_record_repository.py:182`), and the record on disk carries `"escalation_kind":"rescue"` — captured in `evidence/tc-5503-record-shape.txt` and `evidence/tc-5503-escalations.jsonl` (a diagnostic run of the case's own Given block, same product path). Check `tc5503-03` fails; the other 14 pass.

## Product behaviour observed

- Fifth claim from `review_cycle` 4 answered `ok` and wrote `reviewing claimed lab-1` with `review_cycle 5`, `lab_loop 0` (`evidence/tc-5501-fifth-record.json`).
- Sixth claim answered `refused CF413`, exit `3`, and the run log line count did not change: `tc-5501-lines-before.txt` = `tc-5501-lines-after.txt` = `4` (`evidence/tc-5501-lines.diff` empty).
- `celestia records tail --record run-state --story-id 5-5 --n 1` answered `tail-count: 5`, `tail-move: validating reviewing` (`evidence/tc-5501-tail-facts.txt`).
- Rescue open answered `ok` with `issue: 60`, `url: https://github.com/acme/uat37/issues/60`, a deadline; the `gh issue create` call carried `--label factory:escalation`, `--assignee octocat`, `--repo acme/uat37`, the code in a fenced block; the record read `escalation.opened delivery-manager rescue`, `link: 5-5 55`, `options: 2`, `default: Story 5-5 waits; other Stories go on False` (`evidence/tc-5502-facts.txt`, `evidence/tc-5502-open.json`).
- Park wrote `reviewing parked` with `counters: 5 0` and `parked: True story/5-5-rescue` (`evidence/tc-5503-park-facts.txt`).
- The User's comment produced `reply: 1 delivery-manager user-reply` and `wakes: 1` (`evidence/tc-5503-answer-facts.txt`).
- The resume after the Decision Record wrote `parked claimed lab-1` with `counters: 5 0` (`evidence/tc-5503-resume-facts.txt`).

## Cleanup

`stop-harness.sh` ran at the end of each case: `/tmp/cfuat-37` removed, no `runner_app.py --home /tmp/cfuat-37` process, no `sleep 900`, no `celestia` tmux server. The VM stays running, as instructed.
