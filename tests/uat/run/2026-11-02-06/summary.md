# UAT run 2026-11-02-06 — Story 3.4 Setup Stories first when the repo is not ready

**Cases**: TC-3.4-01, TC-3.4-02, TC-3.4-03. Second verification pass: the case text changed since run
`2026-11-02-05`, so this run replaces it as the evidence for the current text.
**Where**: the Tart VM `factory-lab` (macOS 15.7.7), `admin@192.168.64.50`. Factory checkout
`/Users/admin/celestia-factory`, product repo `/Users/admin/uat/celestia-factory-test`, Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, Claude Code 2.1.308.
**Verified at**: branch `feat/3-4-setup-stories-first`, HEAD `264d2a7` plus the uncommitted Story 3.4
changes.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-3.4-01 the start records the readiness grade of `staging` | PASS (third attempt; the first two failed on guest→GitHub connectivity, see section 3) | `evidence/tc-3401-*.txt`, `evidence/tc-3401-readiness.jsonl`, `evidence/tc-3401-tail.json`, `evidence/tc-3401-runner-log.txt` |
| TC-3.4-02 the PO skill plans setup Stories first | PASS, no correction | `evidence/tc-3402-section.txt`, `evidence/tc-3402-render.txt`, `evidence/tc-3402-plan.txt` |
| TC-3.4-03 a setup PR targets `main` and needs its Story id | PASS with one case-text defect (line 44, section 5) | `evidence/tc-3403-setup-pr.json`, `evidence/tc-3403-setup-calls.jsonl`, `evidence/tc-3403-no-story.json`, `evidence/tc-3403-creates-*.txt` |

## 1. Source sync

The plain `rsync` of `AGENTS.md` section 15 fails in this environment with `Too many authentication
failures`; the form that works names the key and the known-hosts file:

```
rsync -a --delete \
  --exclude .git --exclude _input --exclude __pycache__ \
  --exclude .pytest_cache --exclude .ruff_cache --exclude .factory-runtime \
  -e "ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts" \
  /Users/tannt/Work/GIT/Personal/Sources/celestia-factory/ \
  admin@192.168.64.50:/Users/admin/celestia-factory/
```

Exit 0. `guest.sh` in this folder holds the same key options for one-off guest commands.

## 2. Harness reset before the run

- The runner of run `2026-11-02-05` was still up under launchd, and
  `$FACTORY_HOME/gate/state/.factory/grades/readiness.jsonl` held run 05's record. The case's
  precondition needs no earlier grade. `celestia stop`, then the record was copied to
  `evidence/previous-run-readiness.jsonl` and removed, so the case starts from `no-grade`.
- The product repo's `main` already held the Story 3.4 runtime from run 05. The deployed
  `readiness_grade.py` and `open_pull_request_request.py` are byte-identical to the host files
  (section 4), so no reinstall was needed.
- A non-interactive SSH shell starts with `/usr/bin:/bin:/usr/sbin:/sbin`; Homebrew's `uv` is absent.
  The run scripts export `PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"`. This is the harness shell,
  not the case text: an interactive guest shell has `uv` already.

## 3. Cases

### TC-3.4-01 — PASS

Attempts:

1. The first `When` run exited `127` with `uv: command not found` — the harness `PATH` above, fixed
   before the case was judged.
2. The second `When` run wrote the grade but exited `1` with
   `git fetch: fatal: unable to access 'https://github.com/bmad-labs/celestia-factory-test.git/': Failed to connect to github.com port 443 after 75002 ms: Couldn't connect to server`.
   The guest could reach `https://github.com/` with `curl` (HTTP 200) at the same time, so this is a
   transient guest→GitHub failure on the git path, not a product defect and not a case-text defect. The
   Factory was stopped and the record removed before the retry.
3. The third run is the one judged. Every step below is its output.

Given, observed (`evidence/tc-3401-files.txt`):

```
README.md no
.gitignore no
.github/workflows yes
.github/pull_request_template.md no
.github/PULL_REQUEST_TEMPLATE no
app_start_command = "uv run main.py"          # from the stack preset; "" = not set (D28); …
```

When `celestia start .ai-aftifacts/planning-artifacts`: `exit=0`.

Then, observed:

| Assertion | Observed |
| --- | --- |
| one record | `wc -l` → `1` |
| `sha` is the `staging` SHA the sync pushed | `37d1eaee85ebedd3b14df28e3742a5b01d99dc7e` = `git -C $FACTORY_HOME/gate rev-parse refs/remotes/origin/staging` |
| `trigger` `start`, no `previous`, no `merge_pr` | `start False False` |
| `grade` matches the file list | `bronze` (README, `.gitignore`, PR template absent; `ci-workflow` fails because `.github/workflows/` holds no workflow) |
| `failed_checks` | `['readme', 'gitignore', 'ci-workflow', 'pr-template', 'ci-green', 'holdouts-on-staging']` |
| record read under the name `readiness` | `{"status": "ok", "code": "CF000", "message": "Done", "data": {"records": [{"id": "01a19a10-51ff-72a6-8163-b6bddf3d7afa", … "kind": "grade.readiness", …}]}}`, exit 0 |
| runner log | `readiness of 37d1eae is bronze; failed checks: readme, gitignore, ci-workflow, pr-template, ci-green, holdouts-on-staging` |

The record (`evidence/tc-3401-readiness.jsonl`):

```json
{"id":"01a19a10-51ff-72a6-8163-b6bddf3d7afa","time":"2026-11-02T02:22:03.263Z","agent":"runner","kind":"grade.readiness","request_id":"runner:readiness:start:37d1eaee85eb","sha":"37d1eaee85ebedd3b14df28e3742a5b01d99dc7e","grade":"bronze","trigger":"start","failed_checks":["readme","gitignore","ci-workflow","pr-template","ci-green","holdouts-on-staging"]}
```

It validates against the bundled `02-factory-records/P_GRADE_READINESS.schema.json` with
`JsonschemaValidator.first_violation` → `None`.

The record-name step ran from a shell registered as a throwaway `lab-9-dev` session, the way the case
text now says: `write-session.py` from this run folder, the registry backed up to
`evidence/tc-3401-sessions.json` and restored afterwards; `grep -c 'lab-9-dev'` prints `0`.

### TC-3.4-02 — PASS, no correction

Section read (`evidence/tc-3402-section.txt`): every rule line answers ≥ 1 —
`celestia records tail --record readiness --n 1 -> 1`, `failed_checks -> 1`,
`Bronze and Silver tiers -> 1`, `before any feature Story -> 1`, `` `other` preset -> 1 ``,
`` `app_start_command` -> 3 ``, `` `checks.<name>.command` -> 2 ``, `kind: setup -> 3`,
`story_id -> 1`, `` `main` → `staging` sync -> 1 ``; each of the eight check ids answers ≥ 1
(`readme 1`, `gitignore 1`, `blueprint 1`, `ci-workflow 1`, `pr-template 1`, `app-start 2`,
`ci-green 1`, `holdouts-on-staging 1`).

Renderer: `uv run --no-project tools/render_agent_commands.py --check` → `exit=0`.

Plan example read by `YamlPlanRepository` → `[('checkout.setup', 'setup'), ('checkout.1', 'feature')]`
(`evidence/tc-3402-plan.txt`). `grep -A5 'id: checkout.1'` reaches
`depends_on: ["checkout.setup"]`. The scratch plan folder was removed by the case's cleanup.

### TC-3.4-03 — PASS, one case-text defect

Scratch home `/tmp/cfuat-34` (TC-2.11-02's harness: `setup.py`, `fake-gh.py`, `write-session.py`,
`env.sh`, `start-runner.sh` in this folder), the real `runner_app.py` from a copy of the checkout's
`runtime/` with a stand-in App token, a local bare `origin`, and `$RUN_DIR/bin/gh` first on `PATH`
logging to `evidence/gh-calls.jsonl`. No GitHub, no keychain, no product repo, no tmux.

Preconditions: socket present, work clone present, `grep -c 'story-3-4'` → `0`.

With `story_id`:

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"pr": 42, "url": "https://github.com/acme/uat34/pull/42", "base": "main"}}
```

`gh` call (`evidence/tc-3403-setup-calls.jsonl`):

```
pr create --head story/3-4-setup --base main --title "3-4: set the app start command" --body-file - --repo acme/uat34
```

Body ends `<!-- factory-agent=lab-1-dev; key=pr:3-4:ee97d7bfd9bc -->`, so the marker carries the Story
id.

Without `story_id`:

```json
{"status": "invalid", "code": "CF101", "message": "'story_id' is a required property; fix the named field and call again"}
exit=2
```

`diff` of the `pr create` count before and after prints nothing (`diff_exit=0`). The worktree was
removed by the case's cleanup.

## 4. Guest vs host hashes

Every file the cases depend on, sha256, guest `/Users/admin/celestia-factory` vs the host checkout.
All equal (`evidence/hashes-guest.txt`).

| File | sha256 |
| --- | --- |
| `skills/factory-po/SKILL.md` | `30e2a73f3a522db4966ac27affeb8c852707faf6897e0bf2530f960f07cf304e` |
| `runtime/celestia/shared/domain/rules/readiness_grade.py` | `0f428cd46f2f4a39deda4c0504a7e1b50e0c6ddf71832ebf7faa14b12eb1ae84` |
| `runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py` | `ca14820b1b0cad9b6b32dd86c481f5c4a6ffc30074f9ac3594f19c2aa77e1711` |
| `runtime/celestia/modules/control/usecases/start_factory_usecase.py` | `d9f92e0ab7161836b6d05a2460ab8b9ad887fc99aa44ec72dab35ba587c0608b` |
| `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py` | `49ae3660a095221c916d0de456e03e92d465259cfb56adbe2e1b17bcec7eb668` |
| `tools/render_agent_commands.py` | `a89d62f82485685e8bc49d3ef65ec55ca3d7370557629ccdadb543b4d7fb4038` |
| `runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py` | `b334d55a015bf97e43dbb162c8d42790c7c9f56412da3e0e18c257c53e4cd809` |
| `runtime/celestia/shared/files/repositories/po_skill_section.py` | `cc875674f9551e55ee39307a24be0f44f49275bdd65f2e2a6c0a5d8cb51b94be` |
| `tests/uat/testcases/TC-3.4-01-start-records-the-readiness-grade.md` | `0bff8c7b0ea8f53b1bae8d34cc5b9bf7d394b236fe9f8bb7b33988340a4bd83b` |
| `tests/uat/testcases/TC-3.4-02-po-skill-plans-setup-stories-first.md` | `bbb0f7eeb6bafafbd48a48ec9660cbfd579039deee677fc0958b4df06acc16fd` |
| `tests/uat/testcases/TC-3.4-03-a-setup-pr-targets-main.md` | `94b6e332d8aeda05ce6d5513c8f1179dd4e7047c015b33683d875d349eb321f2` |

The deployed product runtime `.factory-runtime/…/readiness_grade.py` is `0f428cd4…` and
`open_pull_request_request.py` is `49ae3660…`, the same as the host, so the start graded with the Story
3.4 code.

## 5. Case-text defects

| Case | Line | Defect |
| --- | --- | --- |
| TC-3.4-03 | 44 | The verify says "the call log holds `--base main`", but the log is JSONL of argv, so the literal string is absent (`grep -Fc -- '--base main'` → `0`); the log holds `"--base", "main"` (`grep -Fc -- '"--base", "main"'` → `1`). The assertion is true in substance and false as written. |

The five defects of run 05 are fixed in the current text and did not recur: `for item` no longer
clobbers `PATH` (TC-3.4-01:36), the `CF207` read now runs from a registered session
(TC-3.4-01:20,52–64), `--with jsonschema==4.26.0 --with pyyaml==6.0.2` is present
(TC-3.4-02:74), `grep -A5` reaches `depends_on` (TC-3.4-02:88), and the worktree precondition matches
the When block (TC-3.4-03:18).

No other correction was needed. The `PATH` export and the scratch-home reset are harness setup, not
case text.

## 6. Product defects

None found. One observation outside the Story's assertions: `celestia stop` printed `stopping 5
session(s)` and did not return within three minutes; the five idle Claude sessions stayed alive. The
run was ended by killing those sessions, the tmux server and the launchd runner job. The guest had
already failed a `git fetch` to github.com on the same run (section 3), so the sessions may have been
waiting on their model endpoint. This is not a Story 3.4 assertion and was not investigated further.

## 7. Teardown

- Live Factory stopped: the launchd job `dev.celestia.bmad-labs-celestia-factory-test.runner` was
  booted out, the tmux server `-L celestia` killed, no `runner_app.py` or `claude` process remains.
- Scratch runner for TC-3.4-03 killed; `/tmp/cfuat-34` holds only the harness state.
- Guest registry restored byte for byte after the throwaway session.
- The product repo `main` is unchanged (`37d1eae`, no new commit, no push).
- `~/bin/tart-box stop` → `tart-box: factory-lab is off`, `tart-box: mcp off`, `tart list` says
  `stopped`.
