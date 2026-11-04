# UAT run 2026-11-05-05 — Story 5.4

Four cases ran, in order, each with its own `start-harness.sh fresh` and `stop-harness.sh`. One passed.
Three failed, and all three failures sit in the case file, not in the product: the case expects a
record shape, a record kind or a body prefix that the design package does not hold. The product
behaviour each case targets was observed correct (`tc-5401-product-read.txt`,
`tc-5402-facts.txt`, `tc-5403-facts.txt`). No product code and no case body was edited during this
run; only the case `**Status**` lines and the test plan §5 rows are updated.

## Environment

| Item | Value |
| --- | --- |
| Guest | `factory-lab` at `192.168.64.50`, `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 |
| Guest checkout | `/Users/admin/celestia-factory` (`PROJECT_ROOT`), no `.git` |
| Guest toolchain | `uv 0.12.22` (Homebrew), `tmux 3.7c`, `git 2.39.5`, `Python 3.14.8` |
| Guest run folder | `/tmp/cfuat-run/2026-11-05-05` (`RUN_DIR`, `evidence/`) |
| Host checkout | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` |
| Host branch / SHA | `feat/5-4-dm-settles-review-comments` at `8048b0e86359d560c092f109c6b10863e1390962`, plus the uncommitted Story 5.4 working-tree changes |
| Sync point | `rsync -a --delete` of the host **working tree** into the guest before the first case. Verified after the run: `rsync -an --delete --itemize-changes` listed only modification times (`f..t....`) on three product files, plus the two host-only edits this session made (`tests/uat/test-plan.md` §5 rows and the run folder), so every product file matched the host byte for byte |
| Mode | Headless (`tart-box start`); no `cua-vm`, no window, no screenshot. Every assertion reads a record, a file or the `gh` stand-in log |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37/home`, real `runner_app.py` |

## Results

| Case | Result | Evidence |
| --- | --- | --- |
| TC-5.4-01 A send-back wakes the DM and spends one Review Cycle | FAIL — 4/10, case helper crashes | `evidence/tc-5401-*` |
| TC-5.4-02 The fix list reaches the Lab | FAIL — 4/5, wrong expected kind | `evidence/tc-5402-*` |
| TC-5.4-03 A reply lands in the finding's own thread | FAIL — 6/7, wrong expected body prefix | `evidence/tc-5403-*` |
| TC-5.4-04 A finding with no thread is answered at PR level | PASS — 9/9 | `evidence/tc-5404-*` |

Counts for Story 5.4 after this run: 1 PASS, 3 FAIL, 0 BLOCKED.

## Failures

### TC-5.4-01 — the facts helper crashes on its own second argument

Command (case body, `TC-5.4-01-…md:114-127`):

```sh
python3 - "$RUN_DIR/evidence/tc-5401-dm-inbox.jsonl" "$RUN_DIR/evidence/tc-5401-claim-record.json" \
  "$PR_SHA" > "$RUN_DIR/evidence/tc-5401-facts.txt" <<'PY'
...
record = json.loads(sys.argv[2])
PY
```

Observed (`evidence/tc-5401-facts-crash.txt:1-4`):

```
Traceback (most recent call last):
  File "<stdin>", line 4, in <module>
  ...
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
```

`sys.argv[2]` is a path, so `json.loads` reads it as a JSON text. The helper also reads
`item["fields"]["to"]` and `record["fields"]["from"]`, and the runner writes both records flat
(`evidence/tc-5401-dm-inbox.jsonl:1` keys: `agent, id, item, kind, ref, request_id, summary, time, to`).
`tc-5401-facts.txt` is empty, so the six `grep -c` checks that read it print `0`.

The product itself did what the case's Then lines ask, read independently
(`evidence/tc-5401-product-read.txt`):

```
item delivery-manager verdict
ref reviews/42/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345.json
summary Review verdict: send-back, 1 finding.
items 1
move reviewing claimed lab-1
cycles 1 0
```

Checks that hold: `socket_exit=0`, `deployed_exit=0`, session registered,
`"status": "ok"` in `tc-5401-verdict.json` (`evidence/tc-5401-asserts.txt`).

### TC-5.4-02 — the case expects the kind `handover`, the design holds `handover.written`

Command (case body, `TC-5.4-02-…md:77`): `grep -c '^story 4-2 handover$' "$RUN_DIR/evidence/tc-5402-facts.txt"`

Observed: `0` (`evidence/tc-5402-asserts.txt`), against
`story 4-2 handover.written` in `evidence/tc-5402-facts.txt:3`.

The kind is fixed by the design package: `designs/02-factory-records/_catalog.json:227` `"kind":
"handover.written"` and `runtime/celestia/shared/domain/rules/record_catalog.py:25`
`"kinds": ("handover.written",)`. Both findings and both wordings were in the note
(`names 1. src/auth/lock.py:18 True`, `names 2. src/auth/lock.py:7 True`,
`names the lock never ends True`, `names session store True`), and the DM's write answered `ok`.

### TC-5.4-03 — the case expects the reply body to start with the text, the design puts the Agent header first

Command (case body, `TC-5.4-03-…md:95`):

```sh
grep -F -c '^body Finding 1 cites FR-12 AC2' "$RUN_DIR/evidence/tc-5403-facts.txt"
```

Observed: `0` (`evidence/tc-5403-asserts.txt`), against the facts line
`body **[Nahida · Delivery Manager]**` (`evidence/tc-5403-facts.txt:4`).

`designs/04-egress-api/github.md:21`: "every Agent body starts with `**[<display name> · <Role>]**`",
applied by `runtime/celestia/shared/domain/rules/github_writes.py:68` `body_for`. The reply itself was
correct: `answer ok CF000`, `replies 1`, `method POST`, `comment id 3001`, `issue comments 0`.

## TC-5.4-04 — what this run observed

Nine checks, all `1` in `evidence/tc-5404-asserts.txt`. The adopted review answered
`verdict_path reviews/42/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345.json`. The written file holds
`first id 1001` and `second id absent` (`evidence/tc-5404-facts.txt`). The DM's `celestia comment` with
no `in_reply_to` logged one `issue comment 42` call and no `/replies` call, answered `comment id 3001`,
and its body names `Finding 2` and `src/auth/lock.py:7`.

## Method notes

- The first TC-5.4-01 attempt ran the Given and the When in two SSH shells, so the registered
  `review-lead` PID no longer matched the caller and the verdict answered `refused CF207`. That attempt
  was discarded; the run above keeps both blocks in one shell, as the case's `SESSION_PID=$$` requires.
- The first TC-5.4-02 attempt delivered the case script on the SSH stdin, and `celestia records tail`
  read the rest of that script as its JSON input (`invalid CF101`). Every case now runs from a script
  file with an empty stdin.

## Left running

None. `stop-harness.sh` ran after each case: no `runner_app.py --home /tmp/cfuat-37` process, no
`tmux -L celestia` server, and `/tmp/cfuat-37` removed. The VM stays on (`tart-box: factory-lab is
running`), as the run instruction asks.
