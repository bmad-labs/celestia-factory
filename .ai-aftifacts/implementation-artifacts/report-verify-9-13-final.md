# Verify report — Story 9.13, final

Story 9.13 The runner runs the code it deployed (`epics.md:2506-2520`; CAP-13; AD-1).
Branch `feat/9-13-runner-runs-deployed`, head `4bcc7043`, base `main` `11fa38ba`.
Verifier: independent of the builder. Verdict: **PASS**. Safe to merge.

## Gates (own run)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1141 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest -q` | **6347 passed, 0 failed** (392.25 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Counts match `spec-9-13…:144` and `report-build-9-13.md:73`.

## Final rows

| Item | Code | Verdict |
| --- | --- | --- |
| H1 real liveness | `restart_runner_usecase.py:106-112` holds a session only while it is registered, not `DOWN`, its newest record is not `session.ended` (`_ended`, `:114-124`), and its pid answers an RSS (`rss_mb`) | OK — `test_restart_runner_usecase.py:231` (ended) and `…no_process` reload; `…live_session_still_runs_the_old_tree` waits |
| Clear on success | `:65-67` clears the marker and the `runtime-reload` row whenever the running tree is the deploy | OK — `test_should_clear_the_reload_record_and_row_when_the_runner_runs_the_deploy:367` |
| Prune safety | `file_runtime_repository.py:89` skips the prune when `keep is None`; `deploy_runtime_usecase.py:102-108` and `cli_app.py:312-317` answer `None` on an unreadable registry; `_sweep_stale:112-129` removes a hidden copy older than 600 s | OK — three tests, `keep=None` keeps every tree, a stale copy goes, a fresh one stays |
| Child stop re-read | `macos_launchd_api.py:92-96,104` greps `registry/stop.json` for `"stopping": true` and `"mode": "stop"` before the signal and before the bootstrap; the use case gate also needs `stopping` (`:92`) | OK — `test_macos_launchd_api.py:249`; a finished stop still reloads |
| Gone-tree plist | `runner_commands.py:139-144` refuses `CF604` and writes no plist when the redeploy still leaves no tree | OK — `test_should_write_no_plist_when_a_gone_tree_cannot_be_redeployed` |
| Previous-plist restore | `macos_launchd_api.py:109` bootstraps `$5` then copies it over `$4`; `:61-65` drops a stale `.previous` when no plist is loaded | OK — the executed child leaves `plist == plist.previous` |
| AC2 e2e | `test_runner_app.py:1589-1665`: a real new tree holds `celestia/apps/runner_app.py`; the old process fires `loop`; the plist names the new tree, one reload; the next process fires one `tick` and answers the new `runtime_sha` with the session kept | OK |
| Text | report names every commit (`:9`); the case marks the FULL gate unmeasured and reads `.factory-runtime/VERSION` | OK |

## Mutations (own edits, each restored; `git status --short runtime/` empty)

| Mutation | Test | Result |
| --- | --- | --- |
| H1 back to the `DOWN` guard only | `test_restart_runner_usecase.py` | **RED** — `…really_ended` and `…has_no_process` |
| clear-on-success removed (`:65-67`) | `test_restart_runner_usecase.py` | **RED** — `…clear_the_reload_record_and_row…` |
| prune fail-open (`_keep` returns `()`) | `test_deploy_runtime_usecase.py` | **RED** — `…fail_closed_and_prune_nothing…` |
| both child `stopping "$8" && exit 0` guards removed | `test_macos_launchd_api.py` | **RED** — `…skip_the_bootstrap_when_a_stop_is_recorded` |
| e2e marker write removed | `test_runner_app.py -k reload_the_running_runner…` | **RED** — but circular (its own file read); the meaningful check is below |
| second process pointed at `old_tree` | same test | **RED** — `runtime_sha` `a…a` != `b…b`, so `runtime_sha` is the real new-code proof |
| `cp "$5" "$4"` removed | same file, fallback test | **RED** — the plist was not restored |
| gone-tree refusal removed | `test_runner_commands.py` | **RED** — a plist was written for a missing tree |

## AC check

**AC1 PASS.** `cli_app.py:218-219` builds the job from the resolved root; `runner_commands.py:133-146`
reads the record, refuses a gone tree, deploys when none is recorded, refuses `CF604` with no plist.
A fresh home deploys the installer's own tree (`cli_app.py:224-226,285-292`).

**AC2 PASS.** `registry/runtime.json` is the durable request; the gate now uses the session's records and
pid; the reload clears on success, honours a stop in the use case and in the child, and restores the
previous plist when the new one will not bootstrap. The e2e test proves the next process answers the new
`runtime_sha` and keeps the registered session.

## Findings (non-blocking)

1. `ProcessApi.rss_mb` answers `None` for a gone pid **and** for a failed `ps`
   (`posix_process_api.py:49-63`), so an unreadable process reads as gone and the reload may run while a
   session still holds the old tree. Consequence is small: the reload replaces the runner, not the
   sessions. Say "best-effort liveness" in the docstring.
2. The child's stop check greps the JSON text. `JsonStopRepository.save` writes `indent=2`, so
   `"stopping": true` matches today; a change to the writer breaks the guard silently. A comment that
   names the writer would keep the pair together.
3. `DeployRuntimeUseCase._keep` does `tuple(self._keep_shas())` and `cli_app._session_shas` answers
   `None`; `tuple(None)` raises and is caught. It works, but the same "unknown" is spelled two ways.
4. The e2e `RELOAD_MARKER` assertion is tautological: no product code reads that file. The `runtime_sha`
   assertion is the proof, and it is falsifiable (mutation row above).
5. `TC-9.13-01` stays `NOT RUN`. A real GUI-domain launchd child and a live court's restart timing are
   still unproven, as the spec says.

## Smells in this diff

No Shotgun Surgery, Long Method or Duplicated Code. `_ended` reads up to 50 records per entry per loop —
Feature Envy is arguable (it knows the session log layout), but the rule lives with the use case that
needs it and no other caller exists. `RestartRunnerUseCase` is now eleven constructor arguments (Long
Parameter List); accepted for one composition root, but a small `ReloadContext` would read better.

---

## Round 3 — micro-fix `d82e11a1`

Head `d82e11a1`. Verdict: **PASS**. Safe to merge. All earlier rows still hold; this section covers the
micro-fix only.

### Gates (own run)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1141 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest -q` | **6356 passed, 0 failed** (380.01 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Counts match `spec-9-13…:165` and `report-build-9-13.md:92`.

### Rows M1-M3 and the lows

| Item | Code | Verdict |
| --- | --- | --- |
| M1 `ps` fault waits | `ProcessApi.pid_alive` is tri-state (`process_api.py:15-17`); `PosixProcessApi.pid_alive` returns `False` only on a non-zero code and `None` on a subprocess fault or unparseable output (`posix_process_api.py:28-44`); `restart_runner_usecase.py:114-121` keeps the tree on `None` | OK — `test_should_keep_the_tree_when_ps_cannot_answer:278` |
| M2 Lab Dev record | `restart_runner_usecase.py:132` reads `agent_dir(agent_id)`, which answers `labs/lab-<n>/agents/<id>` for a Lab Agent (`record_files.py:74-78`) | OK — `test_should_read_the_end_record_of_a_lab_agent:291` |
| M3 AC2 gate on the old SHA | the e2e entry starts on `old_sha` with a live pid; the first loop reloads nothing (`test_runner_app.py:1637`), the ended record releases the next loop | OK |
| Post-spawn stop clears | `restart_runner_usecase.py:83-85`: `_reloaded` stays unset when a stop lands after the spawn | OK — `test_should_retry_the_reload_when_a_stop_lands_after_the_check:341` |
| Real stop document | the child stop tests now save through `JsonStopRepository`, so the writer's `indent=2` text and the child's grep are proved together | OK — `test_macos_launchd_api.py:249,274` |
| `keep=None` | the protocol takes `Iterable[str] | None` and `_keep` answers `None` without a `TypeError` (`deploy_runtime_usecase.py:102-110`) | OK — the fail-closed prune tests |
| `.previous` kept | `macos_launchd_api.py:61-65,71-75`: the stale copy goes only when `launchctl print` says the label is not loaded; a `launchctl` fault keeps it | OK — `test_should_keep_the_previous_plist_when_the_label_is_still_loaded:310` |
| Report count | `report-build-9-13.md:9,92` name four commits and 6356 | OK |

### Mutations (own edits, each restored; `git status --short runtime/` empty)

| Mutation | Test | Result |
| --- | --- | --- |
| M1 fail-open: `None` treated as gone | `test_restart_runner_usecase.py` | **RED** — `…keep_the_tree_when_ps_cannot_answer` |
| M2 shared path `agents/<id>/sessions.jsonl` | same | **RED** — `…read_the_end_record_of_a_lab_agent` |
| M3 gate removed from `execute` | restart + runner tests | **RED** — `…wait_while_a_live_session_still_runs_the_old_tree` and the e2e `jobs == []` |
| post-spawn clear reverted to `_reloaded = deployed.sha` | restart tests | **RED** — `…retry_the_reload_when_a_stop_lands_after_the_check` |

### AC check

**AC1 PASS**, unchanged from round 2 (`cli_app.py:218-226,285-292`; `runner_commands.py:133-146`).
**AC2 PASS** and stronger: the end-to-end test now holds the reload while a live session still records the
old SHA and releases it on that session's end record, then the next process answers the new `runtime_sha`
(`test_runner_app.py:1589-1690`).

### Findings

None new. The earlier note about the child's stop grep is now covered by a test that writes the real
document. `TC-9.13-01` stays `NOT RUN`; the GUI-domain child and a live court's timing remain unproven.
