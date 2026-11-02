# UAT run 2026-11-02-05 — Story 3.4 Setup Stories first when the repo is not ready

**Cases**: TC-3.4-01, TC-3.4-02, TC-3.4-03.
**Where**: the Tart VM `factory-lab` (macOS 15.7.7), `admin@192.168.64.50`. Factory checkout
`/Users/admin/celestia-factory`, product repo `/Users/admin/uat/celestia-factory-test`, Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, Claude Code 2.1.308.
**Verified at**: branch `feat/3-4-setup-stories-first`, HEAD `ef02320` plus the uncommitted Story 3.4 changes.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-3.4-01 the start records the readiness grade of `staging` | PASS (one step run with a registered session, see below) | `evidence/tc-3401-*.txt`, `evidence/tc-3401-readiness.jsonl`, `evidence/tc-3401-tail.json`, `evidence/tc-3401-runner-log.txt` |
| TC-3.4-02 the PO skill plans setup Stories first | PASS with two corrected commands (case text defects, see below) | `evidence/tc-3402-section.txt`, `evidence/tc-3402-render.txt`, `evidence/tc-3402-plan-fixed.txt`, `evidence/tc-3402-depends.txt` |
| TC-3.4-03 a setup PR targets `main` and needs its Story id | PASS | `evidence/tc-3403-setup-pr.json`, `evidence/tc-3403-setup-calls.jsonl`, `evidence/tc-3403-no-story.json`, `evidence/tc-3403-creates-*.txt` |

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

Exit 0. The guest runs every case under `bash`: the guest login shell is `zsh`, where `for path in …`
in the TC-3.4-01 Given block overwrites the tied `PATH` array.

## 2. Runtime install (TC-3.4-01 harness)

The product repo's `main` held a runtime from Story 2.5, so the start would have run code without
`GradeReadinessCommand`. Installed the checkout's runtime into the product repo, then pushed the two
harness commits on `main` of the scratch repo:

```
cd ~/uat/celestia-factory-test
node ~/celestia-factory/installer/cli.mjs install --stack python
git add -A .factory-runtime && git commit -m "chore: install the Story 3.4 runtime for the readiness-grade UAT"
git add .claude/skills/factory-po/SKILL.md && git commit -m "chore: install the PO setup-stories skill section"
git -c credential.helper= -c credential.helper="!gh auth git-credential" push origin main
```

`d1ade8e`, `37d1eae` on `main`, pushed. The deployed
`.factory-runtime/celestia/shared/domain/rules/readiness_grade.py` has the same sha256 as the host file
(see section 4).

## 3. Cases

### TC-3.4-01 — PASS

Preconditions: App key `celestia.bmad-labs-celestia-factory-test.app-key` present; `claude --version`
prints `2.1.308`; no `grades/readiness.jsonl` before the start; the Factory was stopped first
(`celestia stop` in the product repo — a runner from the previous run was up).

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
| `grade` matches the file list | `bronze` (`.github/workflows/` is empty, so `ci-workflow` answers no; README, .gitignore and the PR template are absent) |
| `failed_checks` | `['readme', 'gitignore', 'ci-workflow', 'pr-template', 'ci-green', 'holdouts-on-staging']` |
| runner log | `readiness of 37d1eae is bronze; failed checks: readme, gitignore, ci-workflow, pr-template, ci-green, holdouts-on-staging` |

The record the start wrote (`evidence/tc-3401-readiness.jsonl`):

```json
{"id":"01a199f9-c0b1-70e6-ad26-f605c68b03c3","time":"2026-11-02T01:57:24.273Z","agent":"runner","kind":"grade.readiness","request_id":"runner:readiness:start:37d1eaee85eb","sha":"37d1eaee85ebedd3b14df28e3742a5b01d99dc7e","grade":"bronze","trigger":"start","failed_checks":["readme","gitignore","ci-workflow","pr-template","ci-green","holdouts-on-staging"]}
```

It validates against `02-factory-records/P_GRADE_READINESS.schema.json` (bundled, `JsonschemaValidator`):
violation `none`.

The "runner serves it under the record name `readiness`" step needs a caller the runner can bind. From the
SSH shell the CLI answered `{"status": "refused", "code": "CF207", "message": "This process is not inside a
session the Factory runner started"}`, because `agent.records.tail` is Agent-only
(`runtime/celestia/shared/domain/rules/agent_command_catalog.py:1203`). Re-ran it from a shell registered as
a throwaway `lab-9-dev` session, the way TC-2.3-01 does, with the registry backed up and restored
(sha256 `540e685c…` before and after, five original sessions intact):

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"records": [{"id": "01a199f9-c0b1-70e6-ad26-f605c68b03c3", … "grade": "bronze", "trigger": "start", …}]}}
```

Same id as the file record. The live Factory was then stopped (`celestia stop`).

### TC-3.4-02 — PASS with two corrected commands

Read `~/celestia-factory/skills/factory-po/SKILL.md`. Every rule line and all eight check ids answer ≥ 1
(`evidence/tc-3402-section.txt`): `celestia records tail --record readiness --n 1 -> 1`, `failed_checks ->
1`, `Bronze and Silver tiers -> 1`, `before any feature Story -> 1`, `` `other` preset -> 1 ``,
`` `app_start_command` -> 2 ``, `` `checks.<name>.command` -> 1 ``, `kind: setup -> 3`, `story_id -> 1`,
`` `main` → `staging` sync -> 1 ``, and `readme gitignore blueprint ci-workflow pr-template app-start
ci-green holdouts-on-staging` each ≥ 1.

Renderer: `uv run --no-project tools/render_agent_commands.py --check` → `exit=0`.

The example plan read by `YamlPlanRepository` → `[('checkout.setup', 'setup'), ('checkout.1', 'feature')]`,
and the feature Story carries `depends_on: ["checkout.setup"]`. Two steps of the case fail as written:

- `uv run --no-project python` has no `jsonschema` → `ModuleNotFoundError: No module named 'jsonschema'`
  (TC-3.4-02 line 74). Re-ran with `--with jsonschema==4.26.0 --with pyyaml==6.0.2`, the suite's own deps.
- `grep -A3 'id: checkout.1'` stops at `kind: feature`; `depends_on` is the next line (TC-3.4-02 line 88).
  Re-ran with `-A5`.

### TC-3.4-03 — PASS

Scratch home `/tmp/cfuat-34` (TC-2.11-02's harness: `setup.py`, `fake-gh.py`, `write-session.py`,
`env.sh`, `start-runner.sh` in this folder), the real `runner_app.py` from a copy of the checkout's
`runtime/` with a stand-in App token, a local bare `origin`, and `$RUN_DIR/bin/gh` first on `PATH` logging to
`evidence/gh-calls.jsonl`. No GitHub, no keychain, no product repo, no tmux.

With `story_id`:

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"pr": 42, "url": "https://github.com/acme/uat34/pull/42", "base": "main"}}
```

`gh` call (`evidence/tc-3403-setup-calls.jsonl`):

```
pr create --head story/3-4-setup --base main --title "3-4: set the app start command" --body-file - --repo acme/uat34
```

Body ends `<!-- factory-agent=lab-1-dev; key=pr:3-4:ee97d7bfd9bc -->`, so the marker carries the Story id.

Without `story_id`:

```json
{"status": "invalid", "code": "CF101", "message": "'story_id' is a required property; fix the named field and call again"}
exit=2
```

`diff` of the `pr create` count before and after prints nothing (`no-new-create`). Worktree removed by the
case's cleanup.

## 4. Guest vs host hashes

Every file the cases depend on, sha256, guest `/Users/admin/celestia-factory` vs host checkout. All equal.

| File | sha256 |
| --- | --- |
| `skills/factory-po/SKILL.md` | `eeb290ec7ad4ce2d1bc7dc170fe24ebaae76f789dcad99b5e1bd8c9e06b31456` |
| `runtime/celestia/shared/domain/rules/readiness_grade.py` | `0f428cd46f2f4a39deda4c0504a7e1b50e0c6ddf71832ebf7faa14b12eb1ae84` |
| `runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py` | `ca14820b1b0cad9b6b32dd86c481f5c4a6ffc30074f9ac3594f19c2aa77e1711` |
| `runtime/celestia/modules/control/usecases/start_factory_usecase.py` | `d9f92e0ab7161836b6d05a2460ab8b9ad887fc99aa44ec72dab35ba587c0608b` |
| `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py` | `49ae3660a095221c916d0de456e03e92d465259cfb56adbe2e1b17bcec7eb668` |
| `…/schemas/02-factory-records/P_GRADE_READINESS.schema.json` | `4dcdbdbbf4035344f3a02b995675099042075cae2dd02e0e9c0dc74286c597cf` |
| `tools/render_agent_commands.py` | `a89d62f82485685e8bc49d3ef65ec55ca3d7370557629ccdadb543b4d7fb4038` |
| `runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py` | `fdcccc631b8d93cc7f182712d318357d60559e13fa6aa96cf09f7c9fc38bd915` |
| `runtime/celestia/shared/domain/rules/test_readiness_grade.py` | `96060528ddd6c8f6335d27f9e95ced58e813c39368bd626d8bc6f48aa326fb73` |

The deployed product runtime `.factory-runtime/…/readiness_grade.py` is `0f428cd4…` and
`open_pull_request_request.py` is `49ae3660…`, the same as the host, so the start graded with the Story 3.4
code.

## 5. Case-text defects found

| Case | Line | Defect |
| --- | --- | --- |
| TC-3.4-01 | 34–41 | `for path in …` overwrites the tied `PATH` array under `zsh`, the guest login shell; the block must run under `bash`. |
| TC-3.4-01 | 52–56 | `celestia records tail` from the SSH shell is `CF207`; the step needs a shell registered as a session (TC-2.3-01's `write-session.py`), or a User-facing read path. |
| TC-3.4-02 | 74 | `uv run --no-project python` lacks `jsonschema` and `pyyaml`; add `--with jsonschema==4.26.0 --with pyyaml==6.0.2`. |
| TC-3.4-02 | 88 | `grep -A3 'id: checkout.1'` does not reach `depends_on`; use `-A5`. |
| TC-3.4-03 | 18 | The `story-3-4` worktree precondition is only true after the When block creates it. |

No product defect found.

## 6. Teardown

- Live Factory stopped (`celestia stop`), scratch runner killed.
- Guest registry restored byte for byte after the throwaway session (`540e685c…`).
- The scratch repo `main` keeps the two harness commits (`d1ade8e`, `37d1eae`), as every earlier runtime
  install did.
- `~/bin/tart-box stop` → `tart-box: factory-lab is off`, `tart-box: mcp off`, `tart list` says `stopped`.
