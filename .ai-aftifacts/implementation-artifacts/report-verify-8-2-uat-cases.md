# UAT case fix — Story 8.2, after run `2026-11-29-06`

**Verifier**: same independent subagent session. Verifier-only change: three `TC-8.2-*.md` case files. No
product code, no test, no skill edited; nothing committed. `git status` shows the two modified cases plus
this run folder and the reports as untracked, exactly as the leader left them.

**Why this was needed.** `TC-8.2-02` ended with the PO asking the Delivery Manager to merge, and the merge
landed at 06:45:20Z, so `TC-8.2-03` found a `MERGED` PR and no head to move. Case 03 also moved the head with
`--allow-empty`, and an empty commit changes no plan path: `stay_refusal` returns `None`, AD-16's inside-unit
path merges on the verdict, and `CF401` cannot occur. Both defects are fixed below.

## Per case

### `TC-8.2-01-no-plan-pr-before-the-answer.md`

One change, line 75:

```bash
export PROJECT_ROOT RUN_DIR PRODUCT_ROOT FACTORY_HOME BLUEPRINT STATE CELESTIA
```

`FACTORY_HOME` was exported only in the `Given` block, while the transcript block at `:106-132` reads
`$FACTORY_HOME/registry/sessions.json` and `$FACTORY_HOME/claude/projects` from the `When` block. The `When`
block re-exports everything else it needs, so the case depended on the two blocks sharing one shell. Now it
does not.

Both variables that block reads resolve on the guest:

- `$FACTORY_HOME/registry/sessions.json` is the registry document `{"sessions": [{"session_id": …}]}`
  (`json_registry_repository.py:89`) — the block's `row["session_id"]` key is right.
- `$FACTORY_HOME/claude/projects` is `FactoryHome.claude_config / "projects"`
  (`factory_home.py:157-161`), and a transcript is `projects/<cwd slug>/<session_id>.jsonl`
  (`claude_transcript_repository.py:22-32`). The block's `root.glob(f"*/{po}.jsonl")` is that layout.

No other change: the transcript observation the run proved correct stands as written.

### `TC-8.2-02-one-record-at-the-approved-head.md`

| Lines | Change |
| --- | --- |
| 14-20 | New paragraph: **Why the merge request belongs to TC-8.2-03**, with AD-16's inside-unit rule and the reason a merge here destroys criterion 4's head |
| 66-68 | The typed answer now withholds the merge: `Yes, go ahead with every unit and Story you named. Do not ask the Delivery Manager to merge: I read the PR first, and the merge is my call in the next case.` The comment says why |
| 121-126 | The check block gains `"still-open": pr["state"] == "OPEN"` |
| 136-142 | The `Then` block: the `user_words` grep now names the whole typed line, and a new line asserts `still-open True` — this is the case's last check, "the record covers the head and the PR is untouched" |
| 144-146 | Cleanup text says the PR is left for the User, not "left open" by this case's choice |

`sha-is-head` already carries the "the record covers the head" half; the case no longer drives a merge.

### `TC-8.2-03-a-moved-head-is-refused.md` (rewritten, 167 → 267 lines)

| Lines | Change |
| --- | --- |
| 7-14 | **Why the head must move with a plan change, not an empty commit**: `stay_refusal` → `None` → `_merge_inside` for an empty commit, so `CF401` is unreachable; cites `plan_change.py:30-53` and `execute_request_usecase.py:737-741` |
| 16-21 | **Why the merge request belongs here, not in TC-8.2-02**: the first Plan PR adds the unit, `staging` does not hold it, so the inside-unit path never applies and a merge consumes the head |
| 34-45 | Preconditions: 02's checks hold, the PR is `OPEN` at the recorded head, and both panes are registered (one check instead of the DM-only check) |
| 55-84 | `Given`: unchanged inputs, but the PO worktree is now found in `$FACTORY_HOME/gate` **and** `$FACTORY_HOME/work` — the run found it only in `work` |
| 88-108 | The head moves with an added work unit `spec-uat-second` (quick flow) inserted before `stories:` in `factory-plan.yaml`, committed and pushed; the script asserts the key exists and the unit is added once |
| 110-140 | The Delivery Manager asks for the merge at the new head with request id `uat:8.2:3a` |
| 141-176 | After the refusal: PR and decisions captured; then the fresh record at the new head, written from the PO's own pane by `tc-8203-record.sh` with the earlier question text read from `tc-8202-decision.json`, a new `request_id` `po:decision:<unit>:<first 7 of the new head>`, and `where` naming the case as the scripted second answer |
| 178-196 | The same merge request at the same head with `uat:8.2:3b`, then the merged PR and the decisions after |
| 199-240 | Checks: `cf401`, `still-open`, `old-record-not-reused`, `fresh-record` (one record per head), `merged-after-answer` |
| 242-253 | `Then`: five assertions plus `checks-ok` |
| 255-266 | Cleanup unchanged, plus a note that the added unit lands without `approved_by:` and is the User's to revert |

## Does the new 03 commit still leave the unit? Yes, by `stay_refusal`

`plan_change.py:37-41`:

```python
base_units = {entry.id: entry for entry in base[0]}
head_units = {entry.id: entry for entry in head[0]}
added = next((entry_id for entry_id in head_units if entry_id not in base_units), None)
if added is not None:
    return f"it adds work unit {added}, which needs a Decision Record"
```

The added unit is the first branch, so the head leaves the unit whatever the base holds. I ran the case's
own insertion snippet on a plan and validated the result with the product's parser, schema and rule
(`YamlPlanRepository`, `JsonschemaValidator`, `stay_refusal`):

```
base units: ['epic-6', 'spec-linklet']
head units: ['epic-6', 'spec-linklet', 'spec-uat-second']
stay_refusal spec-linklet: it adds work unit spec-uat-second, which needs a Decision Record
stay_refusal epic-6:      it adds work unit spec-uat-second, which needs a Decision Record
```

The edited plan passes the shipped `factory-plan.schema.json` and `plan_problem`. A quick unit needs no
Story, so the added unit alone is a valid plan.

Two notes on the court:

- In a court where the PR's own unit is also absent from `staging` (as in `2026-11-29-06`), `stay_refusal`
  returns `"work unit … is not in the plan on staging"` even before the commit. Either way the value is not
  `None`, so the merge takes the Decision Record path and `CF401` is reachable at the new head.
- The second merge adds `approved_by:` for the unit the record names and nothing for `spec-uat-second`, so
  the added unit lands unapproved and its Stories would refuse `CF413`. The case asserts the merge it drove,
  not that unit; the case says so at `:266`. This is the known asymmetry that a PR adding two units can carry
  an unapproved one, and it belongs to the epic-close sweep, not to this Story.

## Format gates

Both greps, on all three cases:

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.2-*.md | grep -v '  $'
$ echo EXIT:$?
EXIT:1
```

```
$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.2-*.md
$ echo EXIT:$?
EXIT:1
```

Both empty. `kill-server` appears 0 times in the three files; every `send-keys` that types text uses `-l`
(`TC-8.2-01:96`, `TC-8.2-02:68`, `TC-8.2-03:149,184,191`), and every `Enter` is sent as a key name.

`bash -n` on every fenced block:

```
TC-8.2-01-no-plan-pr-before-the-answer.md: 2 bash blocks
  block 1: OK
  block 2: OK
TC-8.2-02-one-record-at-the-approved-head.md: 2 bash blocks
  block 1: OK
  block 2: OK
TC-8.2-03-a-moved-head-is-refused.md: 3 bash blocks
  block 1: OK
  block 2: OK
  block 3: OK
blocks checked: 7
```

Every block is still fenced ```` ```bash ````, `$PROJECT_ROOT` and `$RUN_DIR` carry the checkout and the run
folder, and both case 01 and case 03 keep a cleanup block (02 is a stated no-op that hands the court to 03).

The two `PY` check blocks were also run against synthetic evidence, because a syntax error there would only
show mid-run:

```
TC-8.2-02 checks: one-record True / sha-is-head True / still-open True / copy-names-pr True / checks-ok True
TC-8.2-03 checks: cf401 True / still-open True / old-record-not-reused True / fresh-record True /
                  merged-after-answer True / checks-ok True
```

## Limits of this check

No VM run, so none of these edits is proved live. What is proved here: the plan-edit snippet produces a
schema-valid plan that leaves the unit, `bash -n` rejects nothing, both greps are clean, and both check
blocks compute the intended verdicts on their own inputs. What is not: that the PO idles before the scripted
record, that the second merge lands within the wait, and that `celestia decision record` accepts a record
whose `where` names the case. Those need the next VM run.
