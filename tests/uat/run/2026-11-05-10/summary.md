# Run 2026-11-05-10 — Story 5.6, five cases rerun

Rerun of the five Story 5.6 cases after their material was corrected following run 2026-11-05-09.

## Environment

| Fact | Value |
| --- | --- |
| Guest | Tart VM `factory-lab`, macOS 15.7.7 (build 24G720), arm64 (VMAPPLE), `Manageds-Virtual-Machine.local`, user `admin`, `192.168.64.50` |
| Guest checkout | `/Users/admin/celestia-factory` (no `.git`; the tree is an rsync copy) |
| Guest tools | `uv` 0.12.22, `git` 2.39.5, `tmux` 3.7c, Python 3.14.8, all under `/opt/homebrew/bin` |
| VM mode | headless (`tart-box start`); the run needed no window, no click and no `cua-vm` call |
| Host SHA | `3fd5ea0a9d06a9c45f0b85fe00490d26caf6b3ac` (`merge: Story 5.5, rescue after five review cycles`) with Story 5.6 changes uncommitted |
| Sync point | guest tree equals the host working tree at that SHA; checked by `shasum -a 256` on `runtime/celestia/shared/domain/rules/pr_grade.py` (`705c0a1c6f78`), `quality_contract.py` (`f160b1fb7ab2`), `protected_path.py` (`9764093c4d12`), `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` (`50c1e3c413fb`), `tests/uat/harness/story-3-7/env.sh` (`fbbaa2c25f04`) and `tests/uat/testcases/TC-5.6-01-a-clean-pr-grades-gold.md` (`ad1d6cf7d3ba`) — all six match on both sides |
| Guest clock | the guest ran at `2026-11-04T19:5xZ`; every record below carries that clock |
| Runner | the real `runner_app.py` over `/tmp/cfuat-37/home`, repo `acme/uat37`, one scratch home per case |
| Evidence | `tests/uat/run/2026-11-05-10/evidence/`, copied from guest `/tmp/cfuat-run/2026-11-05-10/evidence/` |

Each case ran as one shell so its registered session PID stayed the caller the runner bound (AD-2). The
case script ran with stdin `/dev/null`, because `celestia` reads stdin when stdin is not a terminal
(`shared/transports/cli/agent_command.py:55-68`); a script fed on stdin is read as JSON input.

## Results

| Case | Behaviour | Result | Checks | Evidence |
| --- | --- | --- | --- | --- |
| TC-5.6-01 | A clean PR grades `gold` with both arrays empty, one `reviewing → grading` record and one `request-outcome` item | PASS | 8/8 | `tc-5601-checks.txt`, `tc-5601-grades.json` (`gold [] []`, sha `6e7f8fd4c80b1b183df7f871f1cbd82dec4d6b5e`) |
| TC-5.6-02 | A path in `always_review` grades `silver` and names `src/auth/login.py` | PASS | 4/4 | `tc-5602-checks.txt`, `tc-5602-grades.json` (`silver []`, `[{"flag": "always-review", "path": "src/auth/login.py"}]`) |
| TC-5.6-03 | A failing `factory-quality/tests` grades `bronze`, then the claim writes `grading → claimed` with `review_cycle` 2 | PASS | 5/5 | `tc-5603-checks.txt`, `tc-5603-grades.json` (`bronze ['factory-quality/tests']`), `tc-5603-claim-state.json` (`grading claimed 2 0`) |
| TC-5.6-04 | A second grade at one SHA answers the first after `staging` moved, with one grade and one `grading` record | PASS | 6/6 | `tc-5604-checks.txt` (`accepted accepted True`, grade count `1`, state lines `2`, grading count `1`) |
| TC-5.6-05 | An added dependency grades `silver` with `unplanned-dependency`, a compatible bump grades `gold` | PASS | 6/6 | `tc-5605-checks.txt`, `tc-5605-first-grades.json` (`silver []`, `[{"flag": "unplanned-dependency", "path": "package.json"}]`), `tc-5605-second-grades.json` (`gold [] []`) |

Counts: 5 PASS, 0 FAIL, 0 BLOCKED. 29 of 29 assertions held.

## Failures

None.

## Cleanup

Each case removed its scratch clones and ran `stop-harness.sh`. After the last case the guest held no
`cfuat-37` process, no `claude-stand-in` process, no `/tmp/cfuat-37` and no tmux server on `-L celestia`.
The VM stays running. This run added `tests/uat/run/2026-11-05-10/` and the status edits; no product
code changed and nothing was committed.
