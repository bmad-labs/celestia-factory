# UAT run 2026-11-05-03 — Story 5.3 (One verdict, one inline comment per finding)

Fresh UAT runner session. Cases TC-5.3-01 … TC-5.3-05 ran in order on the Tart VM. No product code and no
case file was edited during the run.

## Environment

| Item | Value |
| --- | --- |
| Guest | `factory-lab`, `admin@192.168.64.50`, `Manageds-Virtual-Machine.local`, macOS 15.7.7 (24G720), arm64 (`Apple M5 (Virtual)`) |
| Guest checkout | `/Users/admin/celestia-factory` (`PROJECT_ROOT`), no `.git`; guest toolchain `uv 0.12.22`, `tmux 3.7c`, `/opt/homebrew/bin` |
| Guest run folder | `/tmp/cfuat-run/2026-11-05-03` (`RUN_DIR`, `evidence/`) |
| Host checkout | `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` |
| Host branch / SHA | `feat/5-3-one-verdict-one-inline-comment` at `a3cee65c6276bb7833333ad28e253923fd242e0a` |
| Sync point | `rsync -a --delete` of the host **working tree** (HEAD plus the staged Story 5.3 changes) into the guest; verified before the first case at 2026-11-04T13:10Z by a dry run (`rsync -an --delete`, no differences) |
| Mode | Headless (`tart-box start`); no `cua-vm`, no window, no screenshot. Every assertion reads the `gh` stand-in log, a record or a file |
| Harness | `tests/uat/harness/story-3-7/`, scratch home `/tmp/cfuat-37/home`, real `runner_app.py`; one `start-harness.sh fresh` and one `stop-harness.sh` per case |
| Clock | Host and guest both read 2026-11-04 UTC; the run folder name is the one assigned to this session |

## Results

| Case | Result | Evidence |
| --- | --- | --- |
| TC-5.3-01 A send-back posts one review with two inline comments | PASS — 15/15 | `evidence/tc-5301-*` |
| TC-5.3-02 A finding with no citation is refused | FAIL — 5/7 | `evidence/tc-5302-*` |
| TC-5.3-03 A finding with no line becomes a PR comment | PASS — 10/10 | `evidence/tc-5303-*` |
| TC-5.3-04 A refused inline comment moves to a PR comment | PASS — 18/18 | `evidence/tc-5304-*` |
| TC-5.3-05 The same `request_id` posts one review | PASS — 11/11 | `evidence/tc-5305-*` |

Counts: 4 PASS, 1 FAIL, 0 BLOCKED. All five cases started from a clean scratch home and each cleanup
removed `/tmp/cfuat-37` (`home_gone=0`) and stopped the harness tmux server.

### What each PASS observed

- **TC-5.3-01**: answer `ok CF000` with
  `verdict_path reviews/42/3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345.json` and
  `review_url https://github.com/acme/uat37/pull/42#pullrequestreview-1000`; one `POST` on
  `repos/acme/uat37/pulls/42/reviews`, `event COMMENT`, body `Send back: 2 findings.`, two inline comments
  `src/auth/lock.py 18 RIGHT 1. [blocking] PRD FR-12 AC2: …` and
  `src/auth/lock.py 7 RIGHT 2. [should-fix] architecture §4.3: …`, no `issue comment 42` call, and the file
  holds `finding 1`/`finding 2` numbered from 1.
- **TC-5.3-03**: one review with one inline comment (`1. [blocking] PRD FR-12 AC2: The lock never ends.`) and
  exactly one `issue comment 42` whose first body line is `**[Aether · Review Lead]**` and whose finding line
  is `2. [suggestion] Story 4-2 criterion 3: The PR title does not name the Story id.`; the file holds both
  findings.
- **TC-5.3-04**: first review `POST` seeded to answer `HTTP 422`; the retry carried `event COMMENT` and
  `retry comments 0`; two `issue comment 42` calls, each with its own anchor (`src/auth/lock.py:18`,
  `src/auth/lock.py:7`) and its own marker
  `<!-- factory-agent=review-lead; key=review.verdict:4-2:42-3f9a1c2b7d4e#1 -->` and `… #2 -->`; the deleted
  file was rebuilt on the second call under `review-lead:verdict:42:demote:again` with `review posts 2` in
  total, so the adoption posted no comment.
- **TC-5.3-05**: two calls with the same JSON both answered `ok CF000` with the same `review_url`,
  `review posts 1`, `first lookups 1`, `review lookups 1`, `pr comments 0`, and the file kept the first URL.

### Shape traps checked (builder's two changes)

No defect in the two that the cases exercise; the third is unexercised by these five cases.

- The stand-in serves `user.login` on `repos/acme/uat37/issues/<n>/comments`: TC-5.3-04's adoption read the
  two marker comments through it and posted no duplicate. The `pulls/<n>/comments` branch is not called by
  any of the five cases — the product reads `pulls/42/reviews/1000/comments` and `issues/42/comments` — so
  it stays unverified here.
- The marker text is exactly `<!-- factory-agent=review-lead; key=review.verdict:4-2:42-3f9a1c2b7d4e#<n> -->`
  (TC-5.3-04 A14/A15 pass).
- The review-lookup counter filtered `argv[:2]` and counted `1` both before the first post and after the
  second call (TC-5.3-05 A8/A9 pass).

## Failures

### TC-5.3-02 — the answer status and message text do not match the case

Case defect, not a product defect. Two assertions fail; the other five pass (`socket_exit=0`,
`deployed_exit=0`, session registered, `github writes 0`, `file exists False`).

| Assertion | Command | Expected | Observed |
| --- | --- | --- | --- |
| A4 | `grep -c '^answer refused CF101$' "$RUN_DIR/evidence/tc-5302-facts.txt"` | `1` | `0` |
| A5 | `grep -c '^message cites: finding 1 names no citation$' "$RUN_DIR/evidence/tc-5302-facts.txt"` | `1` | `0` |

Observed lines, `evidence/tc-5302-facts.txt`:

```
answer invalid CF101
message cites: finding 1 names no citation; cite a Blueprint section, a Story criterion or a failed holdout id
```

**Why the product is right.** `designs/01-project-structure/error-codes.md:14` fixes the status of `CF101`:

```
| invalid | CF101 | `INPUT_INVALID` | The input does not match the command schema; … | every method |
```

`03-ingress-api/rpc/agent.review.verdict.md` "Errors" lists `CF101` as `invalid` too, and the product test
`runtime/celestia/modules/story/usecases/test_submit_verdict_usecase.py:354` asserts `ErrorCode.INPUT_INVALID`.
The AC prose in `epics.md:1523` says "refused with `CF101`", which the design table overrides. The product
message is the one actionable sentence `shared/domain/rules/review_verdict.py:74` renders
(`citation_refusal`); the case expects only its first clause.

**Case correction needed:** expect `answer invalid CF101`, and match the full message (or its prefix).
The case is left as it was; the correction is for the case owner.

## Left running

No harness session, runner or tmux server of this run remains (`pgrep -f runner_app.py` matches only the
pre-existing product-repo runner at `/Users/admin/uat/celestia-factory-test/.factory-runtime/`, started
before this run and untouched). The VM stays on, as instructed.
