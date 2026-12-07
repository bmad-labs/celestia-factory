# Verifier report — Story 9.18

Story: `spec-9-18-gates-and-reviews-stay-stable.md`.
Commit under test: `664efb17` (`fix(9-18): allow a nested file in the session's own scratchpad`).
Base: `69a49623`; the C1 design row is in `e394eace`. Branch `feat/epic-9-reliability`.
Method: pristine `git archive 664efb17` into a scratch folder, four gates, the design checks and one
mutant there, folder removed. The live tree was not used.

Verdict: **PASS**. F1 is fixed and pinned, F3 and F4 are closed, and the AC 6 observation is now in the
journey brief. What remains open is the live run itself.

## 1. Gates

| # | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1182 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `7161 passed in 441.90s (0:07:21)`, exit `0` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match `report-builder-9-18-fix2.md:16-19`.

## 2. F1 — a nested file in the session's own scratchpad

`is_own_scratchpad` now reads the path relative to the resolved root and accepts
`<slug>/<session_id>/scratchpad/<one or more parts>` (`protected_path.py:126-146`). Measured on the
archive with a real temp root, a symlinked file and a non-matching session:

| Case | Answer | Expected |
| --- | --- | --- |
| `…/<session>/scratchpad/sub/deep.md` | `True` | allowed |
| `…/<session>/scratchpad/report.md` | `True` | allowed |
| `…/<session>/scratchpad` (the folder itself) | `False` | refused |
| `…/<other>/scratchpad/sub/deep.md` | `False` | refused |
| `…/<session>/scratchpad/out.md` → symlink to a file outside | `False` | refused |

Tests: `test_should_allow_a_nested_write_when_it_stays_under_the_sessions_scratchpad` and
`test_should_refuse_a_nested_write_when_the_scratchpad_belongs_to_another_session` are new; the
direct-child, other-session, folder, lookalike, wrong-uid, slug and symlink tests stay green.

## 3. F3 and F4

- **F3 closed.** `test_should_ignore_only_the_root_report_folder_when_a_preset_ships` now loads the python
  and go preset commands and reads their actual `--ignore` globs. It no longer reads its own constant; it
  fails if either preset carries a nested `**/report/**`.
- **F4 closed.** `spec-9-18:270` reads "the preset's 13 globs". The AC 1 implementation note at `:82` still
  shows the seven-glob command it was written against; that is history in the note, not the shipped preset.

## 4. Falsification

| Mutant | Test | Observed |
| --- | --- | --- |
| Require exactly one part below `scratchpad/` (`len(parts) != 4`) | nested allow test | **red**: `assert False is True`, `test_protected_path.py:165`; direct, other-session and folder tests stay green |

The file was restored (SHA-1 equal to the commit blob) and the archive removed. Rounds 1 and 2 mutants
(jscpd `--ignore`, Ticket Tree paths, `done` + live, cross-session scratchpad, `attribution`, `TMPDIR`
root, base-name paths, `**/report/**`, `/`-and-`.` slug) were not re-run; their rules and tests are
unchanged, and all pass in gate 3.

## 5. Design and contract

No design file changes in this round (`git diff 69a49623..664efb17 -- .ai-aftifacts/planning-artifacts/
architecture` is empty). The design state verified at `69a49623` stands: C1's row at `shared-domain.md:58`,
C2's line and SVG, C3's clause in `hooks.md:33`; no intent, PRD, spine, `epics.md`, error-code or schema
file touched. Re-checked here: `check_settings.py` `files 2, problems 0`; `check_states.py` `25/25`, `4/4`,
`5/5`.

## 6. UAT and the final journey

- The live court is covered by `tests/uat/run/2026-12-08-01/` (reset fixture and journey map UJ-1..UJ-3).
- **AC 6 now has an observation.** The verifier added `## AC 6 — no commit trailer` to
  `2026-12-08-01/README.md`: fetch, `git log` over the `story/`, `setup/`, `plan/` and `retro/` branches,
  `grep -c -i '^Co-Authored-By:'` must print `0`, and the PR-body query must print nothing. It names
  `TC-9.18-01` scenario 5 as its source.
- `tests/uat/test-plan.md:646` now reads `NOT RUN — final journey covers the live paths and AC 6`, the same
  annotation rows 643-645 and 648 carry. `TC-9.18-01` itself stays NOT RUN and untouched.
- AC 1 still reaches new installs only (`installer/install.mjs:73,84`).

## 7. What remains unverified

- The live journey and every AC's live observation; the run folder holds only the reset fixture and brief.
- AC 1's real-tree `0`: `npx jscpd` was not run here; the preset text, the `|| echo 0` tail and the glob
  tests are verified, and the round-2 mutant shows the glob test can fail.
- The scratchpad root and slug on the guest: taken from the pinned 2.1.308 bundle and a recorded alert path,
  not re-probed; the journey and `TC-9.18-01` scenario 4 are the observation.
- A session that changed directory keeps the current `cwd`'s slug (`originalCwd` is not in the request); the
  spec Open records the risk.
