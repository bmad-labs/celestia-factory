# UAT run 2026-11-08-02 — Story 7.6, TC-7.6-01 and TC-7.6-02 Part A

First run for Story 7.6. Branch `feat/7-6-proposals`, uncommitted. VM `factory-lab`, headless
(`tart-box start`); no `cua-vm` call and no desktop step, because every assertion reads a file, a
response object or the stand-in `gh` call log. Host tree synced with the `AGENTS.md` §15 `rsync`
command before the run. Guest local time is UTC.

TC-7.6-02 Part B is BLOCKED by the case and by the leader; it was not run.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.6-01 | PASS | 8 of 8 checks PASS. The thin Proposal was refused `CF101` before any GitHub call, exit `2`; the complete one opened PR 43 to `main` from `proposal/cheaper-review` with its marker. |
| TC-7.6-02 Part A | PASS | 3 of 3 checks PASS on the installed copy in the product repo: one `## Proposals` section, 43 lines, every one of the 16 wordings found inside it, `missing 0`. |
| TC-7.6-02 Part B | BLOCKED | Declared BLOCKED by the case; not run. |

No product defect found. One case dependency is named below.

## Harness gate

- Control: YES. The real `celestia pr open` ran from a shell registered as the Operations Director, on
  the story-3-7 scratch home, with the stand-in `gh` first on `PATH`. Part A reads files, so it needs
  no turn.
- Observation: YES. The verdicts read the CLI's response object and exit code, the stand-in `gh` call
  log, the `stdin` body of the `pr create` call, and the installed skill file in the product repo.
  The product's own report is not the observation.
- Real GitHub: none. The only `gh` on `PATH` for the runner was `/tmp/cfuat-37/bin/gh`, the stand-in.
  No keychain item was read.

## Environment and preconditions

`start-harness.sh fresh` rebuilt `/tmp/cfuat-37` and printed
`socket_exit=0 deployed_exit=0 cursor_exit=0 main=c02d8ba2c4d1aec55442744d220f5ed80857e440`.
`RUN_DIR/env.sh` and `RUN_DIR/write-session.py` are byte-identical copies of
`tests/uat/harness/story-3-7/env.sh` and `write-session.py`, because the case sources them from
`$RUN_DIR`.

The case asks for "`$UAT_GH_LOG` … holds at least one call from TC-2.11-02". A fresh scratch home has
none, so the run replayed TC-2.11-02's first part verbatim (`seed-gh-log.sh`): the PO opened a Plan PR
from `plan/epic-3`. That wrote a real call, and the count the case reads is a real file.

| Precondition | Command | Observed |
| --- | --- | --- |
| runner socket | `test -S "$FACTORY_HOME/registry/runner.sock"` | present |
| work clone holds `origin/main` | `git -C "$FACTORY_HOME/work" rev-parse --verify origin/main` | `c02d8ba2c4d1aec55442744d220f5ed80857e440` |
| OD worktree absent | `test ! -e "$FACTORY_HOME/work/operations-director"` | absent |
| `$UAT_GH_LOG` non-empty | `test -s "$UAT_GH_LOG"` | `log-ok 7` after the replay |
| evidence folder | `ls "$RUN_DIR/evidence"` | writable |
| product repo and skills | `ls "$PRODUCT_ROOT/.claude/skills"` | the eight `factory` and `factory-<role>` folders |
| `## Proposals` in installed copy before install | `grep -c '^## Proposals$' …` | `0`, so the install is what puts it there |

## TC-7.6-01, values

The seed call is `pr create --head plan/epic-3 --base staging …`, so both sides of the create count are
a real number.

| Check | Command | Expected | Observed |
| --- | --- | --- | --- |
| refusal status, code, message | `python3 -c '… print(d["status"], d["code"], "## Evidence" in d["message"])' tc-7601-thin.json` | `invalid CF101 True` | `invalid CF101 True` |
| refusal exit code | `grep -c '^exit=2$' tc-7601-thin.json` | `1` | `1` |
| no `pr create` reached GitHub | `diff tc-7601-creates-before.txt tc-7601-creates-after.txt` | nothing | nothing (`diff_exit=0`); both files `1` |
| the log is real | `grep -c '^log-present [1-9][0-9]*$' tc-7601-log.txt` | `1` | `1` |
| accepted status, base, PR number | `python3 -c '… print(d["base"], d["pr"] > 0)' tc-7601-open.json` | `main True` | `main True` |
| `pr create` names head and base | `grep -c '"--head", "proposal/cheaper-review".*"--base", "main"' tc-7601-calls.jsonl` | `1` | `1` |
| body ends with the marker | `grep -c 'key=pr:proposal/cheaper-review:' tc-7601-calls.jsonl` | at least `1` | `1` |

The refusal answer, verbatim:

```json
{"status": "invalid", "code": "CF101", "message": "body: add `## Evidence` with at least one line under it; every Proposal carries it"}
```

The accepted answer, verbatim:

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"pr": 43, "url": "https://github.com/acme/uat37/pull/43", "base": "main"}}
```

The `pr create` call the stand-in logged:

```
argv: ['pr', 'create', '--head', 'proposal/cheaper-review', '--base', 'main',
       '--title', 'Move the Review Lead to Sonnet', '--body-file', '-', '--repo', 'acme/uat37']
token: uat-token-1 config_dir: /tmp/cfuat-37/home/gh
stdin: **[Asmoday · Operations Director]** … <!-- factory-agent=operations-director;
       key=pr:proposal/cheaper-review:efdb948db513 -->
```

The call log holds 13 lines across the run: 5 from the harness warm-up, `6` `pr list --head plan/epic-3`
and `7` its seed `pr create`, `8` `pr list --head proposal/cheaper-review` and `9` its `pr create`, then
4 `loop`-timer reads. No line sits between `7` and `8`, so the refused body made no GitHub call at all,
not even the `find_pr` lookup.

The case's cleanup removed the worktree and the branch: `worktree-absent`, and `git branch --list
'proposal/*'` printed nothing.

## TC-7.6-02 Part A, values

The branch was installed into the product repo first, because the case reads the **installed** copy:
`node /Users/admin/celestia-factory/installer/cli.mjs install --stack python`, `install_exit=0`,
`All 5 tools pass.`, `Installed Celestia Factory 0.1.0`, `Kept 10 config files you already have.`
The installed `SKILL.md` is byte-identical to `skills/factory-operations-director/SKILL.md`
(`diff -q` → `diff_exit=0`).

| Check | Command | Expected | Observed |
| --- | --- | --- | --- |
| one section | `head -1 tc-7602-skill.txt` | `section 1` | `section 1` |
| section not empty | `awk 'NR == 2 && $2 > 30 {print "section-lines ok"}'` | `section-lines ok` | `section-lines ok` (`section-lines 43`) |
| every wording inside it | `grep -c '^missing 0$' tc-7602-skill.txt` | `1` | `1` |

Counts for the 16 wordings, all at least 1: `one small change 1`, `proposal/<slug> 1`,
`The PR base is \`main\` 1`, `plain summary 1`, `## Evidence 1`, `## Metric 1`, `and the amount 1`,
`## Past cases 2`, `## Cost 2`, `per finished Story 1`, `SM-2, SM-3, SM-5 or SM-8 2`,
`Blueprint Change PR 1`, `locked deploy 1`, `next daily reports 1`, `rollback Proposal 1`,
`You never merge one 1`.

## Defects

None in the product. One case dependency, not patched:

| Id | Case line | Note |
| --- | --- | --- |
| C1 | Precondition 4 | "`$UAT_GH_LOG` … holds at least one call from TC-2.11-02" cannot hold on a fresh scratch home: `start-harness.sh fresh` truncates the log. The run satisfies it by replaying TC-2.11-02's first part verbatim, which is a real call from that case. A clean run of TC-7.6-01 alone needs this step written into the case. |

## Evidence

`tests/uat/run/2026-11-08-02/`

| Path | Holds |
| --- | --- |
| `case-7601.sh`, `case-7601.log` | TC-7.6-01's blocks verbatim and every verify value |
| `case-7602a.sh`, `case-7602a.log` | Part A's block and its three checks |
| `preflight.sh`, `preflight.log`, `evidence/preflight.txt` | The preconditions and the state before the cases |
| `seed-gh-log.sh`, `seed.log` | TC-2.11-02's first part, replayed to fill the call log |
| `install.log` | The installer's answer for the product repo |
| `evidence/gh-calls.jsonl` | Every stand-in `gh` call with argv, stdin, token and config folder |
| `evidence/tc-7601-thin.json` | The refusal's response object and `exit=2` |
| `evidence/tc-7601-creates-before.txt`, `…-creates-after.txt`, `…-log.txt` | `1`, `1`, `log-present 7` |
| `evidence/tc-7601-open.json`, `…-calls.jsonl`, `…-create-call.txt` | The accepted answer, the two calls, and the body |
| `evidence/tc-7602-skill.txt`, `…-proposals.md`, `…-installed-skill.md` | Part A's counts, the installed section, and the installed file |
| `evidence/product-status-before.txt`, `…-after.txt` | The product repo before and after the install |
| `evidence/runner.log` | The scratch runner's log |

## VM and guest

- `tart-box start` before the run, `tart-box stop` after; `tart-box status` reads
  `tart-box: factory-lab is off` and `tart list` reads `stopped`.
- Guest restored: `stop-harness.sh` removed `/tmp/cfuat-37` (`home_removed=0`), killed the private
  tmux server and the scratch runner. The product repo is back to `ab0c819` with no tracked change
  and no `.github/`, `_bmad/` or `proposal.py` left behind. No commit was made and nothing was pushed.
- The product repo held a leftover runner from the 7.5 run (pids 442 and 635) whose launchd job was
  already gone. `celestia stop` cleared it; `pgrep -fl runner_app.py` then printed nothing.
- No config value was lowered, no profile changed. The `gh` token was the scratch stand-in
  `uat-token-1`; no real token was read, printed or written.
- Host: only this untracked run folder is new. No source edit, no commit, no push, no GitHub object.
