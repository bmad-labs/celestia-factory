# Edge Cases Hunter — Round 1 — Story 9.13

Session `review-edge-cases-hunter-r1-s9-13`, model deepseek-v4.1-flash, effort high.
Object: `git diff 11fa38ba..9beeca9c` on `feat/9-13-runner-runs-deployed`.
Lens: `review-prompts/edge-case-hunter.md` only. No file was edited.

Method: exhaustive path walk over the changed hunks and every boundary they reach.
Read for context: `deploy_runtime_usecase.py`, `file_runtime_repository.py`, `start_factory_usecase.py`,
`sync_staging_handler.py`, `runner_app.py`, `control_module.py`, `runner_rpc_api.py`, `timers.py`,
`prepare_state_usecase.py`, `json_stop_repository` callers, and the Story spec, build report and UAT case.

## Counts

| Severity | Count | Real | Theoretical |
| --- | --- | --- | --- |
| high | 3 | 3 | 0 |
| medium | 4 | 3 | 1 |
| low | 5 | 2 | 3 |
| **total** | **12** | **8** | **4** |

## Highest

**F-1 (high, real): a fresh Factory home cannot start.** The new CLI deploy needs
`~/.celestia/<repo>/gate`, but only the runner creates that clone. `celestia start` on a new home
refuses `CF604` and no runner ever runs to make the gate.

---

## F-1 — Fresh install: CLI deploy needs a gate clone that only the runner makes

- **Severity:** high, **real**.
- **Where:** `runtime/celestia/apps/cli_app.py:272`, `runtime/celestia/apps/cli_app.py:218`
- **Quoted:**
  - `        home.gate,` (`_deploy_runtime` passes the gate to `DeployRuntimeUseCase`)
  - `    def deploy():` … `_deploy_runtime(home, repo(), runtime, starting).execute_for_start()`
- **Failing scenario:** new home, `registry/runtime.json` absent, launchd job not loaded.
  `start` sees `recorded is None`, so it calls `deploy()`. `DeployRuntimeUseCase.execute` returns
  `None` at `deploy_runtime_usecase.py:62` — `        if not self._git.is_repository(self._gate):` —
  because `home.gate` does not exist. `execute_for_start` then raises
  `missing_runtime_error()`: "no .factory-runtime/ is deployed from origin/main; commit the installed
  Factory to origin/main and start again". The product `origin/main` does hold `.factory-runtime/`.
  No plist is written, so no runner starts, so nothing ever runs `PrepareStateUseCase` (the runner's
  `publishing.loop`, `runner_app.py:1184`) or `SyncStagingHandler._clone` to make the gate. The
  message tells the User to do a thing that cannot break the loop. Before this change the first start
  wrote the checkout plist and the runner made the gate.
  The CLI test hides this: `test_should_write_plist_start_runner_and_send_start_when_runner_is_down`
  now starts with `_record_deploy(...)`, so `main` never exercises "no record". UAT `TC-9.13-01`
  Scenario 1 is written for this path but is `NOT RUN`.
- **Smallest fix:** in `_deploy_runtime`, make the gate when it is not a clone (one
  `PrepareStateUseCase`-style clone before `execute_for_start`), or have `DeployRuntimeUseCase`
  clone `home.gate` when `is_repository` is false instead of returning `None`; keep the `CF604`
  refusal for "main holds no `.factory-runtime/`" only.

## F-2 — A failed bootstrap in the reload child leaves the Factory down, silently

- **Severity:** high, **real**.
- **Where:** `runtime/celestia/shared/api/impl/macos_launchd_api.py:81-82`
- **Quoted:** `            'i=0; while ! launchctl bootstrap "$3" "$4" && [ "$i" -lt 5 ]; '`
- **Failing scenario:** the child has already sent `SIGTERM`, so the runner is gone; `launchctl bootout`
  has unloaded the job (so `KeepAlive` cannot bring it back); then `launchctl bootstrap` fails five
  times — invalid or moved plist, launchd throttle after many restarts, a label that bootout removed
  under another name, a bootstrap in the wrong domain. The child exits. `stdout` and `stderr` are
  `DEVNULL` (`:96-98`), and `RestartRunnerUseCase` has already set `_reloaded` (`:52`), but the process
  is dead, so nothing retries. Nothing writes a health problem. The User sees a silently stopped
  Factory with no log line.
- **Smallest fix:** do not boot out a working job until the replacement is proven: `launchctl bootstrap`
  the new plist first where launchd allows it, or keep the plist under a temporary label and swap; at
  minimum retry with no small cap and write the failure to `logs/runner.err.log` (or a health file)
  from the child before it exits.

## F-3 — A runner that launchd restarts from the old plist after a deploy never reloads

- **Severity:** high, **real**.
- **Where:** `runtime/celestia/modules/control/usecases/restart_runner_usecase.py:44`,
  `runtime/celestia/apps/runner_app.py:468-474`
- **Quoted:** `        if deployed is None or deployed.sha == self._running_sha or self._requested != deployed.sha:`
- **Failing scenario:** the loop deploys SHA B and calls `request(B)` (`deploy_runtime_usecase.py:88`);
  before the loop's last entry runs, the runner crashes or the Mac reboots. The plist on disk still
  names tree A (the loop only rewrites it at reload time), so `KeepAlive`/`RunAtLoad` starts A again.
  The new process has `_requested = None`, and `runtime_sha` is A. The deploy entry then calls
  `_is_current` and returns the record early without `request_restart`, so `control.restart-runner`
  sees `self._requested != deployed.sha` forever and returns. The Factory runs A until the next
  deploy or a manual `celestia start`. The in-memory pair `_requested`/`_reloaded` is the only replay
  record, and there is no `control.restart-runner` RPC (`control_module.py:8-15` lists only
  `control.start|status|pause|resume|stop|hold`), so a lost request cannot be replayed at all.
- **Smallest fix:** in `build_runner`, after `deployed = runtime.deployed()`:
  `if deployed is not None and deployed.sha != runtime_sha: restart_runner.request(deployed.sha)`.
  Also make `DeployRuntimeUseCase` request the reload when `deployed.sha != self._running_sha()` even
  on the `_is_current` return, so a repeated deploy re-arms a lost request.

## F-4 — A recorded deploy whose `runtime/<sha>` is gone is trusted; the job names a missing folder

- **Severity:** medium, **real**.
- **Where:** `runtime/celestia/shared/files/repositories/file_runtime_repository.py:169`,
  `runtime/celestia/shared/transports/cli/runner_commands.py:136`,
  `runtime/celestia/modules/control/usecases/restart_runner_usecase.py:48`
- **Quoted:**
  - `    return RuntimeDeploy(sha, digest_value, moment, runtime_folder / sha)`
  - `            launchd_job = job(target.root)`
  - `        launchd_job = self._job(deployed.root)`
- **Failing scenario:** the record survives while the folder does not: a hand-deleted tree; a `_prune`
  that removed the wrong tree (F-7); or a same-SHA redeploy that fails after `_discard(deployed)`
  (`file_runtime_repository.py:72`) and before `staging.rename` — the record then names a tree that
  was deleted. `celestia start` writes a plist whose `ProgramArguments[3]` is
  `<home>/runtime/<sha>/celestia/apps/runner_app.py` under a folder that is not there; launchd starts
  `uv`, python cannot open the script, `_wait_until_running` burns 10 s and answers `CF601`. The
  loop path is worse: `_job(deployed.root)` → `reload_after_exit` kills the runner and then
  cannot bootstrap (F-2).
- **Smallest fix:** make `deployed()` return `None` when `not root.is_dir()` (and in `start`,
  `recorded = None` then triggers a redeploy), or check `recorded.root.is_dir()` before
  `job(target.root)` in both places.

## F-5 — A reload requested before a stop can start the Factory again after `celestia stop`

- **Severity:** medium, **real**.
- **Where:** `runtime/celestia/modules/control/usecases/restart_runner_usecase.py:42-52`
- **Quoted:** `        if deployed.sha == self._reloaded or self._live_on_old_tree():` … followed by
  `        self._launchd.reload_after_exit(launchd_job.label, self._launchd.write_plist(launchd_job))`
- **Failing scenario:** a deploy landed and the reload is blocked only because sessions still record
  the old tree. The User runs `celestia stop`. The stop's sessions end, so the registry no longer
  records the old tree, and the next loop's last entry spawns the reload child — the only condition
  it checks is the registry, never `registry/stop.json`. The child `SIGTERM`s the runner and, after
  `bootout`, `bootstrap`s the plist. If the CLI's own `bootout` already unloaded the job, the
  bootstrap is the last writer: the Factory comes back up right after the User stopped it. If the
  bootstrap loses the race, the CLI's stop wait polls a runner that is gone for `STOP_WAIT` (about
  180 s + grace + 3 ticks) and then answers `CF601`. The child also kills the runner that is
  advancing the stop's per-session steps.
- **Smallest fix:** in `execute`, return while the stop record is not finished — inject
  `StopRepository` and skip when `record is not None and record.finished_at is None`; also hand the
  stop file to the child and re-check it right before `launchctl bootstrap`.

## F-6 — Two deployers share one staging folder and one archive path

- **Severity:** medium, **theoretical** (narrow window).
- **Where:** `runtime/celestia/shared/files/repositories/file_runtime_repository.py:62-63`, reached by
  the new `runtime/celestia/apps/cli_app.py:218`
- **Quoted:**
  - `        staging = self._runtime_folder / f".{sha}{STAGING_SUFFIX}"`
  - `        archive = self._runtime_folder / ARCHIVE_NAME`
- **Failing scenario:** the CLI's `deploy()` is new, so two deploys can now run for the same SHA in
  the same `runtime/` folder. Example: `celestia start` on a home with no record while launchd's
  `KeepAlive` starts a runner at the same moment — `runner.is_running()` is false because the socket
  is not listening yet, so the CLI deploys; the runner's `control.start` deploys too. One
  `_discard(staging)` deletes the other's half-extracted tree; the shared `runtime.tar` is unlinked by
  the loser's `finally` while the winner still needs it. Result: both deploys fail, or one records a
  SHA whose tree came from two archives. Two timer deploys in one loop are not possible (one
  `control.deploy-runtime` entry); this is CLI-vs-runner only.
- **Smallest fix:** make the staging folder and archive unique per deploy
  (`tempfile.mkdtemp(dir=self._runtime_folder)` for staging, archive inside it), or take a
  `flock` on `runtime/.deploy.lock` in `install`.

## F-7 — `_prune` can delete the tree a registered session still runs

- **Severity:** medium, **real**.
- **Where:** `runtime/celestia/shared/files/repositories/file_runtime_repository.py:116`
- **Quoted:** `        protected = {live, running} - {None}`
- **Failing scenario:** the running SHA and the live SHA are protected, plus the newest other tree.
  A session that a restart limit keeps on an older tree (or that simply has not been restarted yet)
  is not protected. Two further deploys in succession — two merges, or a merge plus a hand-fix — make
  that session's tree the second-oldest non-protected tree, and the next deploy deletes it. The
  Agent's `celestia` shim target, its transcript paths under `$FACTORY_HOME/runtime/<sha>` and its
  tmux cwd vanish; its next restart cannot use the tree. The new reload design assumes the old tree
  survives until sessions restart; `_prune` does not know that set.
- **Smallest fix:** pass the distinct `session.runtime_sha` values from the registry into
  `install(...)` and add them to `protected` (`install` already receives `running_sha`).

## F-8 — A failed copy during `celestia start` is reported as "no runtime on main"

- **Severity:** low, **real**.
- **Where:** `runtime/celestia/modules/control/usecases/deploy_runtime_usecase.py:92-96`, called from
  `runtime/celestia/apps/cli_app.py:219`
- **Quoted:** `        deployed = self.execute()` / `        if deployed is None:` /
  `            raise missing_runtime_error()`
- **Failing scenario:** `main` holds `.factory-runtime/`, but the copy fails mid-way (disk full,
  `runtime/` not writable, a bad `config/` schema, a killed `git archive`). `execute` catches it,
  logs, and returns the previous record — `None` on a first start. `execute_for_start` maps that to
  `CF604` "no .factory-runtime/ is deployed from origin/main; commit … and start again", which is
  false and sends the User to GitHub instead of the disk. A second identical run gives the same
  answer, and the CLI's throwaway use-case instance also drops the `FAILURES_BEFORE_PROBLEM`
  counter.
- **Smallest fix:** give `execute_for_start` its own path that re-raises the deploy `FactoryError`
  (or returns the refusal only for the "no tree on main" branch, not for a failed install).

## F-9 — The child waits on the runner pid with no bound

- **Severity:** low, **theoretical**.
- **Where:** `runtime/celestia/shared/api/impl/macos_launchd_api.py:76`
- **Quoted:** `            'while kill -0 "$1" 2>/dev/null; do sleep '`
- **Failing scenario:** `SIGTERM` only sets the asyncio event. `Runner.serve` then cancels the timer
  tasks and calls `executor.shutdown()` (`runner_app.py:337-342`); a worker thread stuck in a git or
  HTTP call is joined by the interpreter at exit. The process lives for minutes, the child keeps
  polling, the job is never reloaded, and `_reloaded` is already set in the dying process. When the
  process finally exits the reload does happen; nothing recovers it if the thread never returns.
- **Smallest fix:** bound the wait and escalate (`kill -KILL` after a fixed budget, e.g. 60 s), and
  log that escalation so the delayed reload is visible.

## F-10 — The child signals a pid, not a job; a reused pid gets the `SIGTERM`

- **Severity:** low, **theoretical**.
- **Where:** `runtime/celestia/shared/api/impl/macos_launchd_api.py:91`
- **Quoted:** `                    str(os.getpid()),`
- **Failing scenario:** the runner exits between `Popen` and the child's `kill -TERM` (crash, a normal
  stop). The pid is reused before the child reads it and the child terminates an unrelated process,
  then bootouts and bootstraps the job. The window is milliseconds.
- **Smallest fix:** have the child confirm the pid still belongs to the job before the `TERM`
  (`launchctl print "$2" | grep pid`, or `ps -o comm= -p "$1"`), and skip the kill when it does not.

## F-11 — The plist is written non-atomically, and the reload child bootstraps it

- **Severity:** low, **theoretical**.
- **Where:** `runtime/celestia/shared/api/impl/macos_launchd_api.py:60`
- **Quoted:** `        plist.write_bytes(plistlib.dumps(document))`
- **Failing scenario:** the process dies between the truncate and the full write (a second reload's
  `TERM` during this write, a disk-full error). The truncated plist is what
  `reload_after_exit` bootstraps, so launchd refuses every attempt and the Factory stays down (F-2).
  The same file is written by the CLI `start` path.
- **Smallest fix:** write to a sibling temp file and `os.replace` (or the repo's `replace_file`) onto
  the plist path.

## F-12 — Claims: "the runner writes nothing after it asks launchd", and the loop-order guarantee

- **Severity:** low, **real (claim gap, small consequence)**.
- **Where:** `runtime/celestia/apps/runner_app.py:803-805`
- **Quoted:** `    # The reload is the loop's last entry: it comes after `publishing.loop` committed the state, and the`
- **Failing scenario:** two claims fail.
  (a) `Timer.fire` catches each entry (`timers.py:60-70`), so the restart entry runs even when
  `publishing.loop` failed and nothing was committed; "after `publishing.loop` committed" is only
  true when that entry succeeded.
  (b) `Runner.serve` cancels the timer tasks, but the timer's work runs on the single worker thread
  and an in-flight RPC also runs there; `executor.shutdown()` / interpreter exit only joins it, so
  writes can continue after `reload_after_exit` returns. The child then waits for the process to die
  before the `bootout`, which keeps the data safe but makes "the runner writes nothing after it asks"
  false and can delay the reload by the length of a late entry.
- **Smallest fix:** correct the comment to "after every earlier entry ran", and decide explicitly
  whether a failed state commit should still reload (today it does).

---

## Hunt list: covered, no finding

- **A deploy that fails mid-copy** — `FileRuntimeRepository.install` cleans staging and the archive in
  `finally`; the record is written only after the rename. The gap is the failure *report* (F-8) and
  the same-SHA `_discard` before the rename (folded into F-4).
- **A detached child whose parent is already gone** — handled: `start_new_session=True`,
  `close_fds=True`, `DEVNULL`, and `kill -0` false walks straight to `bootout`/`bootstrap`.
- **A launchd label missing** — a missing/unloaded label makes `bootout` and `print` fail, and the
  script proceeds to `bootstrap`, which is the right path for a first start. (A label that *changed*
  leaves the old job loaded and the socket held; not reachable from this diff without a repo rename.)
- **A runner that exits before the child waits** — handled by the same `kill -0` check.
- **A deploy of the same SHA twice** — `_is_current` (digest) deduplicates the normal case; the
  consequence when it does not (touched tree) is in F-4.
- **A CLI run from the product checkout with no runtime** — the deploy object is built lazily inside
  `deploy()`, so no keychain, config or `uv` is touched when the runner is current. The defect is the
  gate (F-1), not the checkout.
