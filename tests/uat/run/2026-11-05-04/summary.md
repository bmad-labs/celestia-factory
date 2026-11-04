# UAT run 2026-11-05-04 — Story 5.3, corrected case TC-5.3-02

One case ran. TC-5.3-02 was corrected after run `2026-11-05-03` failed on its own expected text (status
`refused`, partial message). The corrected case expects `invalid CF101` and the full `citation_refusal`
message. It passed. Cases 01, 03, 04 and 05 keep their PASS from run `2026-11-05-03`; they did not run
again here. No product code and no case body was edited during this run.

## Environment

| Item | Value |
| --- | --- |
| Guest | `factory-lab` at `192.168.64.50`, `Manageds-Virtual-Machine`, macOS 15.7.7 (24G720), arm64 |
| Guest checkout | `/Users/admin/celestia-factory` (`PROJECT_ROOT`), no `.git` |
| Guest toolchain | `uv 0.12.22` (Homebrew), `tmux 3.7c`, `Python 3.14.8`, all from `/opt/homebrew/bin` |
| Guest run folder | `/tmp/cfuat-run/2026-11-05-04` (`RUN_DIR`, `evidence/`) |
| Host checkout | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` |
| Host branch / SHA | `feat/5-3-one-verdict-one-inline-comment` at `a3cee65c6276bb7833333ad28e253923fd242e0a` (same SHA as run `2026-11-05-03`) |
| Sync point | `rsync -a --delete` of the host **working tree** (HEAD plus the staged Story 5.3 changes) into the guest before the case. Verified after the run: `rsync -an --delete --itemize-changes` listed only the run folder this session created under `tests/uat/run/2026-11-05-04/`, so the product tree matched the host |
| Mode | Headless (`tart-box start`); no `cua-vm`, no window, no screenshot. Every assertion reads the `gh` stand-in log, a record or a file |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37/home`, real `runner_app.py`; one `start-harness.sh fresh` and one `stop-harness.sh` |
| Clock | Host and guest both read 2026-11-04 UTC; the run folder name is the one assigned to this session |

## Results

| Case | Result | Evidence |
| --- | --- | --- |
| TC-5.3-01 A send-back posts one review with two inline comments | PASS — 15/15, carried from run `tests/uat/run/2026-11-05-03/` | `tests/uat/run/2026-11-05-03/evidence/tc-5301-*` |
| TC-5.3-02 A finding with no citation is refused | PASS — 7/7, this run | `evidence/tc-5302-*` |
| TC-5.3-03 A finding with no line becomes a PR comment | PASS — 10/10, carried from run `tests/uat/run/2026-11-05-03/` | `tests/uat/run/2026-11-05-03/evidence/tc-5303-*` |
| TC-5.3-04 A refused inline comment moves to a PR comment | PASS — 18/18, carried from run `tests/uat/run/2026-11-05-03/` | `tests/uat/run/2026-11-05-03/evidence/tc-5304-*` |
| TC-5.3-05 The same `request_id` posts one review | PASS — 11/11, carried from run `tests/uat/run/2026-11-05-03/` | `tests/uat/run/2026-11-05-03/evidence/tc-5305-*` |

Counts for Story 5.3 after this run: 5 PASS, 0 FAIL, 0 BLOCKED.

## TC-5.3-02 — what this run observed

Seven checks, all `1` in `evidence/tc-5302-asserts.txt`.

| Check | Observed |
| --- | --- |
| `socket_exit=0` in `tc-5302-harness.txt` | `socket_exit=0` |
| `deployed_exit=0` in `tc-5302-harness.txt` | `deployed_exit=0` |
| session registered | `registered review-lead review-lead Aether 3551` |
| answer line | `answer invalid CF101` |
| message line | `message cites: finding 1 names no citation; cite a Blueprint section, a Story criterion or a failed holdout id` |
| GitHub writes | `github writes 0` |
| verdict file | `file exists False` |

The call answered `{"status": "invalid", "code": "CF101", "message": "cites: finding 1 names no citation;
cite a Blueprint section, a Story criterion or a failed holdout id"}` (`evidence/tc-5302-verdict.json`).

`evidence/tc-5302-gh-calls.jsonl` holds three reads and no write: `api
repos/acme/uat37/commits/<sha>/check-runs --paginate`, `pr list --state open --json …`, `api
repos/acme/uat37/commits/main`. No `pulls/42/reviews` and no `issue comment 42` call happened.

The one-space `cites` reaches the rule, not the schema: the space passes `minLength: 1`, and
`shared/domain/rules/review_verdict.py:74` `citation_refusal` refuses it as blank. The case correction
matches the product.

## Left running

No harness session, runner or tmux server of this run remains: `home_gone=0` (`/tmp/cfuat-37` removed),
`tmux -L celestia ls` reports no server, `pgrep -fl "runner_app.py --home /tmp/cfuat-37"` matches nothing.
The pre-existing product-repo runner at `/Users/admin/uat/celestia-factory-test/.factory-runtime/` was
already running before this case and was not touched. The VM stays on, as instructed.
