# Story 1.21 review round 2 — triage

Base commit: `a304de72` (product `e27a3b87`). Round 1 fixes already applied. No high findings; 3 medium
(test/verification gaps) and 5 low.

## Builder rows — builder-1-21-fix3

| Id | Source | Finding | Required fix | Regression risk and test |
| --- | --- | --- | --- | --- |
| R2-1 | F1 (medium) | Baseline clipboard value is never asserted absent from logs/output/errors; logging a baseline passes all tests. | Use a distinctive baseline marker (for example `baseline-secret-BASE`) in the parametrized use-case redaction tests and CLI verified/rejected/not-a-code/ended tests; assert baseline absent from `caplog.text`, stdout, stderr, reports, opens and exception strings; include unreadable-then-readable baseline path. Mutation proof: adding a log line with baseline must fail. | Neighbour: existing new-secret assertions stay; deliberate baseline log must turn red. |
| R2-2 | F2 (medium) | Authorize URL exclusion from logs/records is unpinned (caplog only checks code secret). | Assert `auth.url`/`URL` not in `caplog.text` in CLI caplog tests (open_browser=false, open failure, `--json` paths) and use-case parametrized redaction tests. Mutation proof: logging URL must fail. | Neighbour: stdout of default open_browser=false still contains URL (allowed), only logs excluded. |
| R2-3 | M1 (medium) | Shape table rows `"\u00a0"`, `"\u2028"`, `"\x85"` strip to empty, so ASCII-only whitespace rule passes; use internal characters. | Change rows to internal-token cases `("co\u00a0de", False)`, `("co\u2028de", False)`, `("co\x85de", False)` (optionally `"co\u3000de"`); keep standalone blank row; prove ASCII-only whitespace mutant fails. | Neighbour: valid ASCII/non-ASCII token rows stay true. |
| R2-4 | F3, L1 (low) | Raw non-code baseline returning later is untested; deleting `value == baseline` passes. | Add use-case test clipboard sequence `["old prose baseline", "new prose", "old prose baseline", "new-code"]`; assert `reports == [WAITING, NOT_A_CODE]` and only `new-code` sent; prove mutant deleting raw baseline skip fails. | Neighbour: code-shaped baseline tests unchanged. |
| R2-5 | L2 (low) | CF601 mid-wait mapping has no test; only startup CF601 pinned. | Add CLI test where start returns pending then 5th-tick status (and optionally code send) raises CF601; assert exit 1, exact `celestia start`/`celestia auth` guidance, no further clipboard reads/sends, no URL/secret leak in JSON/default output. | Neighbour: startup CF601 tests unchanged; verify no child/runner left in fake. |
| R2-6 | BH-R2-1 (low) | `MacosClipboardApi` `Run` type still `CompletedProcess[str]` while code decodes bytes; `run_fakes` types contradict bytes tests. | Change `Run` to `CompletedProcess[bytes]` (or explicitly handle bytes/str); update `run_fakes.Answer`/`FakeRun` annotations to bytes-compatible; add/adjust type-covering test if needed. | Neighbour: existing bytes tests and strict invalid UTF-8 test pass. |

## Verifier rows — verifier-1-21-fix2 (after builder commit)

| Id | Source | Finding | Required fix |
| --- | --- | --- | --- |
| V2-1 | F4 (low) | `TC-1.21-04` secret scan is prose, not fail-closed. | Add a runnable fail-closed check that reads the live clipboard value inside the check without writing it to evidence, scans evidence/log files for the value and prints `secret-absent-ok` only when absent; keep live case BLOCKED. |
| V2-2 | F5, BH-R2-2, BH-R2-3 (low) | Committed cases lack `code_challenge=` scan; r3 report cites ad hoc checks; Part C `no-clipboard-ok` cannot detect a `--code` clipboard read; TC-04 auth-status pipeline ignores `claude` exit status. | Fold `code_challenge=` scan into committed case commands (01/02/03); add a trapping `pbpaste` marker check for `--code` Part C (keep empty-bin invocation for VM path); preserve/assert `claude` exit status in TC-1.21-04 (scratch stdout/`pipefail`); align test-plan wording; keep results tied to committed case text and schedule fresh UAT rerun `2026-12-17-07`. |
| V2-3 | F5 (low) | verify tree at `a304de72` still says NOT RUN for 01-03 while `report-uat-1-21-r3` claims PASS for -06; spec/test-plan stale pending text. | After fresh UAT rerun -07, record observed PASS/BLOCKED + run folder in spec Verification, case headers, test-plan; update case-fix report addendum. Before rerun, keep NOT RUN/BLOCKED and note -06 historical evidence; no claim pending. |
