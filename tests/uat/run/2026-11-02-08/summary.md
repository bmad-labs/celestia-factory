# UAT run 2026-11-02-08 — Story 3.8 Clear the deferred items Epic 3 can prove

**Cases**: TC-3.8-01 .. TC-3.8-05, run as written. All five PASS. No correction was needed.
**Verifier**: independent second pass, branch `feat/3-8-clear-deferred-items` at `c516f8a`, Story 3.8 tree
uncommitted.

## Gates (host, repo root)

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `856 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q` | `2599 passed in 49.55s` |
| `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` |

Matches the builder's report: 856 / clean / 2599 / 36.

## The unknown-pid wording fix, re-proved

`tests/uat/run/2026-11-02-08/prove-unknown-pid.py` runs the sole DM recorder
(`runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:53`) with
`to = uds:/tmp/cc-socks/99999.sock`, a registry holding only `review-lead` at pid 48211, and the shipped
`teyvat` names. Output, verbatim (`evidence/unknown-pid-message.txt`):

```
recorded: {'recorded': 0, 'kind': 'channel.message', 'ids': []}
appended: []
key: dm-recipient
message: delivery-manager messaged "uds:/tmp/cc-socks/99999.sock", but no session in the registry has the pid that address names; the message is not recorded
```

- Address named: yes, `uds:/tmp/cc-socks/99999.sock`.
- Real reason named: yes, `no session in the registry has the pid that address names` — the name-map
  miss is not claimed (`display name` is absent).
- Key unchanged: `dm-recipient`, the same key `record_sent_message_usecase.py:23` holds.
- Nothing recorded: `appended: []`, `recorded: 0`.
- `pytest -q runtime/celestia/modules/observing/usecases/test_record_sent_message_usecase.py`:
  `14 passed`.

## Environment

The Tart VM `factory-lab` (macOS 15.7.7, arm64), guest checkout `/Users/admin/celestia-factory`, synced
from the host before the run with (recorded verbatim; `rsync_exit=0`):

```
rsync -a --delete \
  --exclude .git --exclude _input --exclude __pycache__ \
  --exclude .pytest_cache --exclude .ruff_cache --exclude .factory-runtime \
  -e "ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts" \
  /Users/tannt/Work/GIT/Personal/Sources/celestia-factory/ \
  admin@192.168.64.50:/Users/admin/celestia-factory/
```

**Harness.** `start-harness.sh` lays out `/tmp/cfuat-38/home` and `/tmp/cfuat-38/runtime` by
`setup.py` (the five Profile and Term Set config the runner loads, the python preset's `quality.toml`,
a stand-in `claude` at `/tmp/cfuat-38/tools/claude/2.1.308/claude` that answers `--version` and
`agents --json` from the registry), then starts the real
`/tmp/cfuat-38/runtime/celestia/apps/runner_app.py --home /tmp/cfuat-38/home --repo acme/uat`.
`write-session.py` registers a case's shell, as the cases call it.

**Cases run as written.** `extract-case.sh` prints a case's own ```` ```bash ```` blocks and nothing else,
so the commands are the case's, not a transcription. Order follows the case: block, its `**Then**`
checks, next block, its `**Then**` checks, `**Cleanup**`. Two cases give one Given/When/Then as prose
(TC-3.8-01 third Given: "repeat the flow above with `file_path` ending
`.factory-runtime/config/factory.toml`"; TC-3.8-05 second Given: "a page inside the bound ... `message`
`Done`"); those two steps were executed as the prose instructs, by
`tc-3801-config-step.sh` and the tail of `run-3805.sh`.

No GitHub, no keychain, no product repo, no Claude Code turn, no tmux server, no launchd job for the
scratch home.

## Results

| Case | Verdict | Observed (one line) | Evidence |
| --- | --- | --- | --- |
| TC-3.8-01 the hook picks the AD-23 row by branch | PASS | `setup` write: `exit=0`, 0-byte answer; `story` write: `1` deny with `CF202`; setup `.factory-runtime/config/factory.toml`: `exit=0`, 0-byte answer | `evidence/tc-3801-run.txt`, `tc-3801-story.json`, `tc-3801-setup.exit`, `tc-3801-setup-config.exit` |
| TC-3.8-02 a socket-addressed `SendMessage` is recorded | PASS | DM file one line: `delivery-manager ['review-lead'] send-message PR 42 is ready at 3f9a1c2`; unknown pid: `dm-recipient True True`, still one line, no new record | `evidence/tc-3802-run.txt`, `tc-3802-dm.jsonl`, `tc-3802-hook.exit`, `tc-3802-unknown-hook.exit` |
| TC-3.8-03 `celestia status` shows the pause reason | PASS | First line `Paused. No Agent runs yet. The plan rate limit was reached; the Factory waits for the reset.`; `grep -c .` = `4`; `--json` `paused True` with the eight keys; default reason gives `0` hits of `User asked` | `evidence/tc-3803-run.txt`, `tc-3803-status.txt`, `tc-3803-status.json`, `tc-3803-default-reason.txt` |
| TC-3.8-04 an unserved command answers `CF611` | PASS | `{"status": "failed", "code": "CF611", "message": "agent.request is not built yet; a later Story adds it, and no Record was changed"}`, `exit=1`, `0` hits of `CF999` | `evidence/tc-3804-run.txt`, `tc-3804-request.json` |
| TC-3.8-05 `records show --path` stops at the bound | PASS | `text` length `75000`; `message` `Stopped at the 25,000-token cap: returned the first 75,000 characters of wiki/uat-big.md; the rest is cut`; inside the bound: `'short page\n'` with `'Done'` | `evidence/tc-3805-run.txt`, `tc-3805-show.json`, `tc-3805-small.json` |

### TC-3.8-01 steps observed

1. Preconditions, all as the case writes them: shim `shim_exit=0`; deploy carries the Story 3.8 hook
   (`0` from the `cmp` the case gives); `setup/ci-workflow` and `story/3-8-row-by-branch` branch names;
   evidence folder present.
2. The installed deploy the guest had (`8eda3c9c…`, `deployed_at 2026-11-02T07:11:12Z`) predates the
   Story, so the synced tree was installed as deploy `8a0b7743…`. The two trees' four files hashed equal
   (table below), so the case ran Story 3.8 code, not the old tree.
3. The installed home's own runner redeploys and reinstalls the shims every `loop` (60 s,
   `control_module.py:25`), which repoints the shim at the old deploy within a minute. It was booted out
   with `launchctl bootout gui/501/dev.celestia.bmad-labs-celestia-factory-test.runner` for the case and
   started again after the restore.
4. `setup/ci-workflow` + `Write .github/workflows/ci.yml`: `exit=0`, stdout 0 bytes, stderr 0 bytes.
5. `story/3-8-row-by-branch` + the same write: exactly one `"permissionDecision": "deny"` with `CF202`.
6. `setup/ci-workflow` + `.factory-runtime/config/factory.toml`: `exit=0`, stdout 0 bytes, stderr 0 bytes.

### TC-3.8-02 steps observed

1. The calling shell registered as `delivery-manager`; a `sleep 60` child registered as `review-lead`
   and lent its pid. Caller `session_id` and receiver `pid` were read from `registry/sessions.json`, as
   the case writes it.
2. Hook `exit=0`, no stdout, no stderr; `channels/dm-delivery-manager-review-lead.jsonl` gained one
   `channel.message`, `from delivery-manager`, `to ["review-lead"]`, `via send-message`.
3. No `registry/health.json` after that step (`health_absent=0`).
4. `uds:/tmp/cc-socks/99999.sock`: hook `exit=0`, no stdout, no stderr, the DM file still one line, one
   `dm-recipient` problem: `delivery-manager messaged "uds:/tmp/cc-socks/99999.sock", but no session in
   the registry has the pid that address names; the message is not recorded`.
5. The case's `**Then**` checks come before its second Given, so the blocks were run one at a time in
   that order. Running both blocks first and checking afterwards fails the `health.json` check, because
   the second block legitimately opens the problem; that is the order of the case, not a case defect.

### TC-3.8-03 steps observed

1. `celestia pause --json` wrote `control.json`, then the case's own edit set `paused: true` and the
   rate-limit reason. No missing file.
2. First line: `Paused. No Agent runs yet. The plan rate limit was reached; the Factory waits for the
   reset.`
3. `grep -c .` on the output plus the `exit=` line: `4` (three lines).
4. `status --json`: `paused True`, `rate limit` in `summary`, keys `['agents', 'budget_used', 'guard',
   'health_problems', 'open_escalations', 'runtime_sha', 'state', 'summary']`.
5. Default reason `User asked`: first line `Paused. No Agent runs yet.`, `0` hits of `User asked`.

### TC-3.8-04 steps observed

1. `celestia request --help` exits 0.
2. A shell registered as `delivery-manager` ran `celestia request --action sync-staging --request-id
   dm:uat:3804`: `exit=1`, `status failed`, `code CF611`, message names `agent.request`, `CF999` count 0.

### TC-3.8-05 steps observed

1. A 90,000-character `wiki/uat-big.md`: `exit=0`, `text` exactly 75,000 characters, `message` names the
   25,000-token cap and the cut.
2. `wiki/uat-small.md` (`short page\n`): `exit=0`, the whole text, `message` `Done`.

## Case corrections

**none.** Every `TC-3.8-0*` case ran as written. The six defects this run's predecessor reported are
gone: TC-3.8-01 preconditions the deploy (`:20`), TC-3.8-02 registers the caller and a second live
receiver and reads the registry (`:33-46`), TC-3.8-03 pauses first (`:28`), TC-3.8-04 passes `--action`
(`:30`).

## Product defects

**none.** Every acceptance criterion this run can observe held: the branch-keyed row (`CF202` on
`story/*`, allow on `setup/*`), the socket-pid record with the named unknown-pid problem, the pause
reason on the state line with the `--json` keys unchanged, `CF611` naming `agent.request`, and the
records bound with the cut named in `message`. No code, test or doc was edited by this pass.

## Guest restore

| Thing | Before the run | During | After |
| --- | --- | --- | --- |
| installed deploy `~/.celestia/bmad-labs-celestia-factory-test` | `8eda3c9c…`, digest `2e333906…`, `deployed_at 2026-11-02T07:11:12Z`, one runtime folder | `8a0b7743…` (the synced Story 3.8 tree) | `evidence/installed-runtime-before.json` copied back byte for byte: `8eda3c9c…`, `2e333906…`, `2026-11-02T07:11:12Z`, one runtime folder, shim repointed to it (`evidence/tc-3801-restore.txt`) |
| installed runner | running under launchd `dev.celestia.bmad-labs-celestia-factory-test.runner` | booted out | bootstrapped again: pid 1234 under that label |
| case scratch state | `/tmp/cfuat-38` absent, `$RUN_DIR/repos` absent | five scratch homes, four runner processes, two git repos | case cleanups run: `/tmp/cfuat-38` gone, `$RUN_DIR/repos` gone, `/tmp/tc-38*.sh` removed |
| tokens and keys | guest's own keychain items only | untouched | untouched |

The guest checkout `/Users/admin/celestia-factory` holds the synced host tree, as the plan's rsync step
requires; it is the same checkout every run syncs, and it was not put back to an older tree.

No secret was copied into the guest and none was printed; this run used no GitHub token, no App key and
no Claude Code turn.

## Guest and host hashes

Host hashes from the checkout, guest hashes from `/Users/admin/celestia-factory` after the rsync. Every
row matches.

| File | Host = Guest |
| --- | --- |
| `tests/uat/testcases/TC-3.8-01-hook-picks-the-row-by-branch.md` | `70cae4b6183ab80d3d9dbed814ba4062ad701ed36805d174329e20da69f62a2a` |
| `tests/uat/testcases/TC-3.8-02-socket-addressed-message-recorded.md` | `72e6701306de9d7e7ec31dd9149cf41150340ba716a6783a5f8850d7e4e1f8fb` |
| `tests/uat/testcases/TC-3.8-03-status-shows-the-pause-reason.md` | `62b987048ce18131f591a144b2ba3d52ef6b0fa946c74b71c452c98ce5bd9b63` |
| `tests/uat/testcases/TC-3.8-04-unserved-command-answers-cf611.md` | `ac759bf47d40f34bf017928e860da12999d89335262f5e59c3aa193dc979566f` |
| `tests/uat/testcases/TC-3.8-05-records-show-stops-at-the-bound.md` | `37d1b2d3f646ea4e0327157169ac267446381b34bb3c82c7aefb7020dc8ed998` |
| `runtime/celestia/shared/transports/hooks/worktree_branch.py` | `682393c3adf36ce050e331edbbdad68ecd5d82ff28c2ce7d31b91396de4e805d` |
| `runtime/celestia/apps/hook_app.py` | `29f771b911d53627a175862dc1c8c8763dd63e2dadf085fea75aa1686760db31` |
| `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py` | `fe941c8c719abc5936c91f32ac79f067c898efd51a4dbe0062672f1547803f72` |
| `runtime/celestia/shared/domain/rules/protected_path.py` | `967bc0c2a2d1790087cc15a066bf7d1b465b3a9dd8b36971e2bd0bc25e38ede7` |
| `runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py` | `724bc3b50cc7eb93b519bd651e6fd453ab8c701bfab7e7affdc4d24737756adf` |
| `runtime/celestia/shared/domain/rules/display_names.py` | `5788c0f9be6919fcb440de4064441bc20b5242c3806e291cc060b20ab7d147eb` |
| `runtime/celestia/shared/files/repositories/yaml_plan_repository.py` | `1461bfa63d449ec90f074b48e49fe137e595a8597e6dcb9d88fe22090700b454` |
| `runtime/celestia/shared/transports/rpc/rpc_server.py` | `92677811bf4e036f8170969b3a7bab8b3231f009c7fbdf6db512d3e30ec3c31b` |
| `runtime/celestia/utils/error_codes.py` | `b0684eaf17907e62d77b10ac41033219076c7df23bfbc1350dfc9670ee0dda43` |

The four files the deploy carried into `~/.celestia/…/runtime/8a0b7743…/` before the restore hashed
equal to the checkout too: `worktree_branch.py` `682393c3…`, `hook_app.py` `29f771b9…`,
`check_tool_use_usecase.py` `fe941c8c…`, `protected_path.py` `967bc0c2…` (`prep-3801.sh` output). The
new deploy folder was removed by the restore, so those four hashes are the ones the precondition step
printed.

## Harness files left in this run folder

`setup.py`, `start-harness.sh`, `write-session.py`, `claude-stand-in.py`, `env.sh`,
`install-runtime.py`, `restore-3801.sh`, `extract-case.sh`, `run-3801.sh`, `run-3802.sh`, `run-3803.sh`,
`run-3804.sh`, `run-3805.sh`, `tc-3801-config-step.sh`, `prep-3801.sh`, `prove-unknown-pid.py`.
`extract-case.sh` reads each case and prints only that case's own fenced blocks, so the case files stay
the source of the commands.
