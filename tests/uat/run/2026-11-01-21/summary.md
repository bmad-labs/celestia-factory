# UAT run 2026-11-01-21 — Story 3.2

**Case**: TC-3.2-01 — the PO skill plans a small requirement in the quick flow
**Verdict**: PASS (re-run 2026-11-02 after the review fixes)
**Environment**: Tart VM `factory-lab` (guest `Manageds-Virtual-Machine.local`), checkout synced to
`/Users/admin/celestia-factory` with `rsync`, so the guest has no `.git`.

## What the PASS was run against

| Fact | Value |
| --- | --- |
| Repo commit of the host checkout | `80d31305fd30c9a85565e902065ad963f1b2aacd` (the Story 3.2 work is uncommitted on top of it) |
| `skills/factory-po/SKILL.md` sha256 | `821b897857152b8e14fb9a9f882ffb92392b69abfe17226bb37636a28a3ab2ef` |
| Where the sha256 is recorded | `evidence/tc-3201-preconditions.txt` (guest, at run time) and `evidence/tc-3201-greps-host.txt` (host, same file) |
| Case file | `tests/uat/testcases/TC-3.2-01-po-plans-a-quick-flow-spec.md` |
| Script that ran | `tests/uat/run/2026-11-01-21/run-cases.sh` (mode 755) |

The guest sha256 and the host sha256 are the same value, so the text this PASS covers is the text in
the checkout.

**Not used**: runner, GitHub, keychain, Claude Code turns. The case needs only the skill file and the
Story 3.1 reader.

Note on the folder name: the assigned name `2026-11-01-01` already holds the Story 1.13 run
(`TC-1.13-01..03`). This run used the next free number on the same date, so that run's evidence is
untouched. The first pass ran on 2026-11-01; the fixes from review changed the skill text, the case and
the scripts, so the run was made again on 2026-11-02 in the same folder.

## Result per Then line

| Part | Then line | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | The section names `bmad-spec`, `factory-plan.yaml`, `stories.yaml` and `kind: plan` | PASS | `evidence/tc-3201-names.txt`, `evidence/tc-3201-greps-host.txt` |
| 1 | It forbids a `status` field, requires a `blueprint_refs` entry on every Story, and orders overlapping `touches` globs | PASS | `tc-3201-no-status.txt`, `tc-3201-refs.txt`, `tc-3201-touches.txt`, each `1`, each printed `ok` |
| 1 | The example plan prints one `flow=quick` unit and one Story, the reader exits `0`, and it finds `stories/<id>-<slug>.md` | PASS | `evidence/tc-3201-plan-read.txt`, `tc-3201-extracted-plan.yaml`, `tc-3201-asserts.txt` |
| 2 | The renderer exits `0` and prints nothing | PASS | `evidence/tc-3201-render.txt`, `tc-3201-asserts.txt` |

## What the observed output shows

`evidence/tc-3201-preconditions.txt` holds the guest host name, both paths, `plan-heading-count=1`, and
the `SKILL.md` sha256 quoted above. `evidence/tc-3201-greps-host.txt` is the host copy of the counts:

```
plan_headings: 1
no_status_rule: 1
blueprint_refs_rule: 1
touches_rule: 1
bmad-spec_mentions: 3
factory-plan_mentions: 3
stories.yaml_mentions: 5
kind_plan_mentions: 1
```

`evidence/tc-3201-names.txt` holds the matching lines, for example line 36
`` `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`. The index lists every work unit and every ``
and line 143 `` Run `celestia pr open` with `request_id`, `kind: plan`, `branch`, `title`, `summary` and `body`. ``

The three rule greps each print `1` and each assertion printed `ok`:

```
no-status=ok
refs=ok
touches=ok
plan-read=ok
```

The `awk` is bounded to the `## Plan` section and takes the one fenced `yaml` block there that opens with
`version: 1`, so the `stories.yaml` snippet is skipped. `evidence/tc-3201-extracted-plan.yaml` holds the
extracted text. The Story 3.1 reader printed:

```
unit=spec-password-reset flow=quick reason=One small, self-contained requirement.
story=password-reset.1 unit=spec-password-reset kind=feature spec=1-reset-by-email-link.md
exit=0
```

`spec=1-reset-by-email-link.md` is the file name inside the spec folder the case created, so the reader
resolved `stories/<id>-<slug>.md` and the plan read on the first try.

Second part: `evidence/tc-3201-render.txt` holds only `exit=0`; the renderer printed nothing.

`evidence/tc-3201-asserts.txt` holds `reader_rc=0` and `render_rc=0`, captured with `set -o pipefail`, so
the exit status is not the `tee` process's.

Cleanup ran: `spec-tree` removed (`exists=no`), and no other file was written.

## Files

| File | Content |
| --- | --- |
| `env.sh` | `RUN_DIR` defaults to this folder; `PROJECT_ROOT` from `git` when it can answer, else four levels up; Homebrew on `PATH` |
| `run-cases.sh` | The case's two bash blocks, mode 755; makes `evidence/`, captures both exit codes |
| `evidence/tc-3201-preconditions.txt` | Host, paths, plan heading count, `SKILL.md` sha256 |
| `evidence/tc-3201-greps-host.txt` | Labelled grep counts, repo commit and `SKILL.md` sha256, from the host |
| `evidence/tc-3201-names.txt` | `grep -n` of the four names |
| `evidence/tc-3201-no-status.txt` | `1` |
| `evidence/tc-3201-refs.txt` | `1` |
| `evidence/tc-3201-touches.txt` | `1` |
| `evidence/tc-3201-extracted-plan.yaml` | The plan the case extracted from the section |
| `evidence/tc-3201-plan-read.txt` | Reader output and `exit=0` |
| `evidence/tc-3201-asserts.txt` | `reader_rc=0`, `render_rc=0` |
| `evidence/tc-3201-render.txt` | `exit=0`, nothing else |
