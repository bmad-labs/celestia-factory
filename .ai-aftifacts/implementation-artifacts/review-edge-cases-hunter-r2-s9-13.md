# Edge Cases Hunter — Round 2 — Story 9.13

Session `review-edge-cases-hunter-r2-s9-13`, model deepseek-v4.1-flash, effort high.
Object: `git diff 9beeca9c..10bd6851` on `feat/9-13-runner-runs-deployed`; `11fa38ba..10bd6851` for context.
Lens: `review-prompts/edge-case-hunter.md` only. No file was edited.
Round-1 rows are re-checked only where the fix is wrong; unchanged rows are not repeated.

Method: path walk over every changed hunk in this commit and every boundary it reaches. Read for context:
`deploy_runtime_usecase.py`, `file_runtime_repository.py`, `restart_runner_usecase.py`,
`macos_launchd_api.py`, `cli_app.py`, `runner_commands.py`, `runner_app.py`,
`sync_staging_handler.py`, `start_factory_usecase.py`, `advance_stop_usecase.py`, `shutdown.py`,
`json_registry_repository.py`, and the round-2 tests that pin the new behaviour.

## Counts

| Severity | Count | Real | Theoretical |
| --- | --- | --- | --- |
| high | 0 | 0 | 0 |
| medium | 4 | 4 | 0 |
| low | 6 | 3 | 3 |
| **total** | **10** | **7** | **3** |

No high finding: round 1's two story-breaking rows (a fresh home cannot start, and the reload request is
lost) hold after this commit. The medium rows are gaps the round-2 fixes leave open.

## Highest

**F-1 (medium, real): the reload still beats a `celestia stop` that starts after the loop's check.**
The new guard is in the loop only. The child, which is the last writer, never re-reads the stop record.

---

## F-1 — A stop issued between the loop's check and the child's `bootstrap` still loses

- **Severity:** medium, **real**.
- **Where:** `runtime/celestia/modules/control/usecases/restart_runner_usecase.py:66`,
  `runtime/celestia/shared/api/impl/macos_launchd_api.py:88-102`
- **Quoted:**
  - `        if self._stopping() or self._live_on_old_tree() or not deployed.root.is_dir():`
  - `            'if [ -f "$5" ]; then launchctl bootstrap "$3" "$5"; fi; '`
- **Failing scenario:** the loop passes `_stopping()`, writes the plist and spawns the child. The User
  runs `celestia stop` 0.5 s later; the runner writes `registry/stop.json` and tells the sessions to
  save. The child then sends `SIGTERM` to the runner — the process that advances the stop steps — and,
  after the wait, `bootout`s the job and `bootstrap`s the new plist. The Factory comes back up while the
  stop is still `stopping: true`, and the CLI's stop either sees a runner that answers again or times out
  `CF601`. The child never inspects `registry/stop.json`.
  Round-1 F-5 named this exact step ("hand the stop file to the child and re-check it right before
  `launchctl bootstrap`"); this commit added only the loop-side check.
- **Smallest fix:** pass `str(stop_file)` as `$8` and, before the `bootstrap` lines, skip them when the
  stop owns the Factory, e.g. `[ "$(plutil -extract stopping raw -o - "$8" 2>/dev/null)" = true ] && exit 0`
  (test the same file for `mode` `stop`), and let the CLI's bootout be the last writer.

## F-2 — A registry that does not read makes the deploy prune the trees live sessions run

- **Severity:** medium, **real** (rare trigger, destructive result).
- **Where:** `runtime/celestia/modules/control/usecases/deploy_runtime_usecase.py:102-108`,
  `runtime/celestia/apps/cli_app.py:312-319`, `runtime/celestia/shared/files/repositories/file_runtime_repository.py:125`
- **Quoted:**
  - `        except (FactoryError, KeyError, OSError, TypeError, ValueError) as error:` …
    `            return ()`
  - `        return tuple({entry.runtime_sha for entry in JsonRegistryRepository(home.sessions_file).sessions()})`
  - `        protected = {live, running, *keep} - {None}`
- **Failing scenario:** `registry/sessions.json` is unreadable when a deploy runs (a corrupt document, a
  future entry shape, a permissions change). `_keep()` answers `()`, `install` passes `keep=()`, and
  `_prune` deletes every non-protected old tree — including the tree a live session still runs. The
  Agent's shim target, transcript folder and tmux cwd point at a deleted folder; its next restart cannot
  use the tree. `RestartRunnerUseCase._live_on_old_tree` treats the same failure as "keep the tree", so
  the two paths disagree. The new test
  `test_should_protect_no_tree_when_the_registry_does_not_read` pins the unsafe answer.
- **Smallest fix:** make an unreadable registry mean "keep set unknown": return `None` from `_keep()` and
  `_session_shas`, and skip `_prune` in `install` when it is `None`. The deploy still succeeds; nothing is
  deleted on a guess.

## F-3 — The reload fallback is unchecked, so the failure that keeps the Factory down is invisible

- **Severity:** medium, **real**.
- **Where:** `runtime/celestia/shared/api/impl/macos_launchd_api.py:98-101`,
  `runtime/celestia/apps/cli_app.py:200` (status path answers `CF601` when the runner is down)
- **Quoted:**
  - `            'if [ "$i" -ge 5 ]; then '`
  - `            'if [ -n "$7" ]; then printf "%s\\n" "$6" > "$7"; fi; '`
  - `            'if [ -f "$5" ]; then launchctl bootstrap "$3" "$5"; fi; '`
- **Failing scenario:** all five bootstraps of the new plist fail. The child falls back to the previous
  plist, but that bootstrap has the same cause (wrong domain or label, launchd throttle, a plist folder
  that is gone) and fails too; or `$5` does not exist. No process is left running. The marker `$7` is
  written for "the next loop", but the runner is dead — there is no next loop. `celestia status` answers
  `CF601` from the socket and never reads `registry/reload.json` or the health file, so the User sees a
  stopped Factory with no reason. The docstring claims "the Factory stays up on the tree it ran".
- **Smallest fix:** check the fallback's return code and append that to the marker; and make the CLI show
  `registry/reload.json` (and the health file) when the runner does not answer, so the marker is
  observable without a live loop.

## F-4 — A failed redeploy after a gone tree still writes a plist for the gone tree

- **Severity:** medium, **real**.
- **Where:** `runtime/celestia/shared/transports/cli/runner_commands.py:134-138`,
  `runtime/celestia/modules/control/usecases/deploy_runtime_usecase.py:83-85` and `:93-96`
- **Quoted:**
  - `        if recorded is not None and not recorded.root.is_dir():` … `            recorded = None`
  - `            target = recorded if recorded is not None else deploy()`
  - `            self._deploy_failed(sha, error)` / `            return deployed`
- **Failing scenario:** the record names `S`, `runtime/S` is gone, the gate exists. `start` clears
  `recorded`, calls `deploy()`; the install fails (disk full, a bad `config/`, a killed `git archive`);
  `execute()` returns the *previous record* `S`, which is still the gone tree. `execute_for_start` sees a
  non-`None` result and returns it, so `start` writes a plist whose `ProgramArguments[3]` is under the
  missing folder, restarts launchd, and `_wait_until_running` burns its wait and answers `CF601`. The
  round-2 guard checks only the record read before the deploy.
- **Smallest fix:** re-check after the branch: `if not target.root.is_dir(): return
  Response.failure(...)` naming the deploy failure (and let `execute_for_start` raise when the install
  failed, not return the stale record).

## F-5 — A stale `.previous` plist is never cleared, so the fallback can load a tree that is not the job

- **Severity:** low, **theoretical** (needs the plist to be absent or replaced outside the Factory).
- **Where:** `runtime/celestia/shared/api/impl/macos_launchd_api.py:60-61`
- **Quoted:** `        if plist.exists():` / `            shutil.copy2(plist, _previous(plist))`
- **Failing scenario:** the plist is deleted or replaced by hand, by an uninstall or by another tool.
  The next `write_plist` finds no file, so it makes no new copy — but the `.previous` file from an older
  reload is still there. If the new bootstrap fails, the child bootstraps that stale plist, whose tree
  may be long pruned: launchd loads a job for a missing program and crash-loops.
- **Smallest fix:** in the `else` of that branch, `_previous(plist).unlink(missing_ok=True)`.

## F-6 — Unique staging folders and archives have no sweeper; a killed deploy leaks a tree copy each

- **Severity:** low, **real** (deletion check: a contract was removed).
- **Where:** `runtime/celestia/shared/files/repositories/file_runtime_repository.py:68-72`,
  `runtime/celestia/shared/files/repositories/file_runtime_repository.py:126-131`
- **Quoted:**
  - `    # A unique folder and archive per copy: the CLI and the runner can deploy at the same time.`
  - `                if path.is_dir() and not path.name.startswith(".")`
- **Failing scenario:** round 1 held one `runtime.tar` that "the next deploy replaces". The new code
  makes a unique `.{sha}.<random>.tmp/` folder and a unique `.{sha}.<random>.tmp.tar` beside it, and both
  cleanup paths (`finally`, `_prune`) skip them: the `finally` cannot run after a `SIGKILL` or a power
  loss, and `_prune` excludes every hidden name. Each killed deploy leaves a full tree plus its archive
  under `runtime/` for good; the next deploy does not replace them.
- **Smallest fix:** sweep in `install` before creating the new copy — remove hidden `*.tmp` folders and
  `*.tmp.tar` files whose mtime is older than a day (or name them with the owner pid and remove the dead
  owner's).

## F-7 — The child's `SIGKILL` is unconditional, so a reused pid can be killed

- **Severity:** low, **theoretical** (the reuse window is microseconds).
- **Where:** `runtime/celestia/shared/api/impl/macos_launchd_api.py:90-92`
- **Quoted:** `            '; i=$((i+1)); done; kill -KILL "$1" 2>/dev/null; '`
- **Failing scenario:** the runner exits during the first poll, so the `while kill -0` ends; the script
  then sends `SIGKILL` to a pid that no longer belongs to the runner. If the pid was reused in that
  instant (a busy Mac), an unrelated process dies. This line is new in this commit; round 1 had no
  `SIGKILL` at all.
- **Smallest fix:** `kill -0 "$1" 2>/dev/null && kill -KILL "$1" 2>/dev/null`, or first test
  `ps -o comm= -p "$1" | grep -q runner_app`.

## F-8 — Two reload children can queue on a second deploy, and the earlier one deletes the later's marker

- **Severity:** low, **real** (needs a second deploy inside the child's wait).
- **Where:** `runtime/celestia/modules/control/usecases/restart_runner_usecase.py:58-72`,
  `runtime/celestia/shared/api/impl/macos_launchd_api.py:99-101`
- **Quoted:**
  - `        if deployed is None or deployed.sha == self._running_sha or deployed.sha == self._reloaded:`
  - `            'else if [ -n "$7" ]; then rm -f "$7"; fi; fi'`
- **Failing scenario:** the loop requests a reload into `S1` and sets `_reloaded = S1`. A second merge
  records `S2` before the child finishes (the child may wait up to 60 s for the pid). The next loop sees
  `deployed` `S2` ≠ running and ≠ `_reloaded`, so it spawns a second child. Child 2 bootouts and
  bootstraps over the runner child 1 just started; child 1's success branch `rm -f "$7"` can erase the
  failure marker child 2 wrote. The window is the child's wait, not a race of two deploys in one loop.
- **Smallest fix:** refuse to spawn while a reload is in flight (an intent file naming the sha and the
  child pid, cleared by the child), and have a child whose `$6` no longer equals the current plist sha
  exit without `bootout`.

## F-9 — A recorded checkout deploy is trusted after the CLI tree changes

- **Severity:** low, **real** (the gate-less state is transient).
- **Where:** `runtime/celestia/apps/cli_app.py:221-226`, `runtime/celestia/shared/transports/cli/runner_commands.py:137-138`
- **Quoted:**
  - `        if not GitCliApi().is_repository(home.gate):` / `            return _install_checkout_runtime(home, runtime)`
  - `            target = recorded if recorded is not None else deploy()`
- **Failing scenario:** the first start deploys the CLI tree under digest `D` and then fails before the
  gate exists (auth, keychain, a refused blueprint). The user upgrades `.factory-runtime`; the next
  `celestia start` finds the record `D` with its folder present, so `recorded` is used and `deploy()` is
  never called — the upgraded tree is ignored until a gate or a new record appears.
- **Smallest fix:** when the gate is not a repository, have `deployed()` answer `None` if the record's sha
  ≠ `tree_digest(RUNTIME)[:40]`, so the checkout is reinstalled from the current tree.

## F-10 — A record naming a gone tree is silent in the runner and leaves the shims broken

- **Severity:** low, **theoretical** (needs the gate gone as well).
- **Where:** `runtime/celestia/apps/runner_app.py:466-467`,
  `runtime/celestia/modules/control/usecases/restart_runner_usecase.py:66`
- **Quoted:**
  - `    _install_shims(shims, deployed.root if deployed is not None else RUNTIME)`
  - `        if self._stopping() or self._live_on_old_tree() or not deployed.root.is_dir():`
- **Failing scenario:** `runtime/S` is deleted by hand; the record still names it. A runner restart
  installs shims that name `runtime/S/celestia/apps/cli_app.py`, so every Agent's `celestia` call fails;
  the loop's reload entry returns on `not deployed.root.is_dir()` with no health problem. With the gate
  present, the deploy entry repairs it on the next loop; with the gate gone too (`execute()` returns
  `None`), nothing repairs it and the cause is only in the runner log.
- **Smallest fix:** in `build_runner`, install the shims from `RUNTIME` when `not deployed.root.is_dir()`;
  in `execute`, add a `runtime` health problem when the record's tree is gone.

---

## Hunt list: covered, no finding

- **A fresh home with no product checkout** — fixed as far as the deploy goes: `cli_app.py:224`
  installs `RUNTIME` under a content digest, writes the plist from it, and `control.start` →
  `SyncStagingCommand` → `SyncStagingHandler._clone` (`sync_staging_handler.py:174-176`) clones the gate
  *before* `deploy_for_start`, so the follow-on `CF604` cannot fire on a successful start. The new
  `test_should_deploy_the_checkout_runtime_when_the_home_has_no_gate` stops at `_check_blueprint`
  (`exit_code == 2`, the `bp` refusal), so the `control.start` leg is still unproven by that test; that is
  the verification-gap lens, not a defect in this code.
- **A reboot with the reload pending** — the durable record covers it: the plist names the old tree, the
  new process reads `registry/runtime.json`, and `deployed.sha != _running_sha` reloads.
- **A deploy of the same sha twice** — `_is_current` skips the normal case; the same-sha reinstall
  (`_discard` then rename) recreates identical content in one short window, and `keep` protects the
  session trees from `_prune`. No new finding beyond F-6.
- **A previous plist that is also gone** — the fallback is guarded by `[ -f "$5" ]`; the silent outcome
  is F-3, and the stale copy is F-5.
- **A bootstrap that fails all retries** — the retry count and the marker are correct; the unchecked
  fallback and the invisible marker are F-3.
- **A `runtime.json` that names a gone sha** — `runner_commands.py:134` redeploys on the CLI path; the
  runner-side silence is F-10.
- **A stop racing the reload** — the loop-side check works; the remaining window is F-1.
- **A prune with an active session tree** — `keep` protects every registered sha; the unreadable-registry
  case is F-2.
- **The loop order after a repaired config** — `_move_restart_last` is correct in both paths, and the
  final call runs after every other registration.
