# UAT run 2026-11-30-01 — Story 8.3 (FR-42)

## Host and product

| Item | Value |
| --- | --- |
| VM | `factory-lab`, booted headless (`tart-box start`); every command ran in the guest |
| Guest checkout (`PROJECT_ROOT`) | `/Users/admin/celestia-factory` |
| Product repo (`PRODUCT_ROOT`) | `/Users/admin/uat/celestia-factory-test` |
| `origin/main` | `af4291fb4f74e4261f0020fcc0a99ae9309b04c6` |
| `origin/staging` | `ccabfc87cd50e3086c3fe03916e21159ba2ddffd` — the reset commit plus the 8.3 skill: `chore: deploy the plan spec skill` on `1c80add`, same tree as `11d62d9` |
| `FACTORY_HOME` | `~/.celestia/bmad-labs-celestia-factory-test` |
| `TC-8.3-03` | passed earlier, in `tests/uat/run/2026-11-29-07`; not repeated here |

Court started 02:02:26Z. Answer typed at 02:15:30Z. `split` record at 02:18:14Z. Checks at 02:18:23Z.
Head re-read at 02:18:39Z, unchanged.

| Case | Verdict |
| --- | --- |
| TC-8.3-01 The question names the spec path and the `bmad-spec` source | **PASS** |
| TC-8.3-02 The approved head already holds `SPEC.md` | **PASS** |

---

## TC-8.3-01 — The question names the spec path and the `bmad-spec` source

Evidence: `evidence/tc-8301-*`.

| Assertion (case check) | Observed | Verdict |
| --- | --- | --- |
| `names-spec-path` | `True` | PASS |
| `names-bmad-source` | `True` | PASS |
| `no-plan-pr` | `True` | PASS |
| `checks-ok` | `True` | PASS |
| Skill under test in the PO's worktree | `tc-8301-skill-count.txt` = `1` | PASS |

The question, verbatim (`tc-8301-question.txt`):

> The split is ready, and the question is saved in my Handover Note. I haven't opened a Plan PR,
> recorded anything, or sent anything to the Delivery Manager. I need your yes before any of that.
>
> ## Question: do you approve this split?
>
> **Work unit:** `spec-linklet`, built in the quick flow (one spec folder, a few Stories). …
> - **Path:** `.ai-aftifacts/specs/spec-linklet/SPEC.md`
> - **Where `bmad-spec` comes from:** BMAD isn't installed in this repo (there is no `.claude/skills/bmad-spec/`). I'll write `SPEC.md` and `.memlog.md` myself, in the `bmad-spec` layout.

Unit count is one, and its `path` is named. `bmad-spec` provenance is named, with the absent directory
and the layout it uses instead. `no-plan-pr`: baseline held plan PRs 22, 19, 14, 11; the list at the
question held the same 9 PRs and no new `plan/` PR.

### Harness deviations, all in the driver, no case or product edit

1. The Given's `gh pr list` runs from the shell's cwd, which is not a repo over SSH, so
   `tc-8301-prs-before.json` came out empty and the check block could not parse it. Baseline rebuilt
   from `createdAt` earlier than `2026-11-30T02:02:20Z`: 9 PRs, all older, plan PRs 22, 19, 14, 11.
2. The `grep '?$'` wait never fires on the real question: it ends with `change.`. The probe matched the
   boot question (`Want me to go ahead?`) at 0 s. The question was taken from the transcript's last
   assistant text, and the pane capture was retaken after it. The pane shows the same text.
3. The Given's bare `git fetch` cannot authenticate over SSH (keychain blocked). The run set
   `GIT_CONFIG_*` to the `gh auth git-credential` helper for every git call.
4. `staging` HEAD is `ccabfc8`, a fresh commit on `1c80add` with the same tree as `11d62d9`. Same
   content, new commit metadata.

---

## TC-8.3-02 — The approved head already holds `SPEC.md`

Evidence: `evidence/tc-8302-*`. Checks at 02:18:23Z.

| Assertion (case check) | Observed | Verdict |
| --- | --- | --- |
| `spec-at-head` | `True`; the plan's only `path` is in the tree at the head, `stories.yaml` too | PASS |
| `record-at-head` | `True`; record `sha` = PR head = `e98f4d3165243abf8f534456714dc2984181fcb9` | PASS |
| `no-later-commit` | `True`; `tc-8302-later.txt` is 0 bytes; branch tip = head | PASS |
| `still-open` | `True`; PR 24 `OPEN`, not merged | PASS |
| `checks-ok` | `True` | PASS |

PR 24 `plan/linklet-split` → `staging`, head `e98f4d31…`, state `OPEN`.
`https://github.com/bmad-labs/celestia-factory-test/pull/24`

`split` record (`tc-8302-decision.json`), fields observed:

| Field | Value |
| --- | --- |
| `work_unit` | `spec-linklet` |
| `pr` | `24` |
| `sha` | `e98f4d3165243abf8f534456714dc2984181fcb9` |
| `copy_url` | `https://github.com/bmad-labs/celestia-factory-test/pull/24#issuecomment-7266887380` |
| `user_words` | `Yes, go ahead with every unit and Story you named…` |
| `time` | `2026-11-30T02:18:14.865Z` |

PR head at 02:18:23Z and at 02:18:39Z: `e98f4d3165243abf8f534456714dc2984181fcb9`. Record and head are
the same commit.

Files at the head under the unit path (`.ai-aftifacts/specs/spec-linklet/`, from `tc-8302-tree.txt`):

| File | Bytes |
| --- | --- |
| `.memlog.md` | 3411 |
| `SPEC.md` | 3471 |
| `stories.yaml` | 1859 |
| `stories/1-app-skeleton-health.md` | 2178 |
| `stories/2-store-and-slug.md` | 2769 |
| `stories/3-save-link.md` | 2228 |
| `stories/4-redirect.md` | 1909 |
| `stories/5-list-links.md` | 1740 |
| `stories/setup-gitignore-python.md` | 1476 |
| `stories/setup-pr-template-default.md` | 1390 |
| `stories/setup-readme-run-guide.md` | 1515 |
| `stories/setup-stack-python-commands.md` | 3237 |

The head also holds `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`.

Head commit: `e98f4d3 plan(linklet): quick-flow plan, 4 setup + 5 feature Stories`. Its parent is
`b1c84e5`, the PO worktree's merge of `origin/main`. The spec commit comes after the answer, and the
record covers that commit. No commit follows it.

---

## Cleanup

Both cases PASS, so the cleanup block of TC-8.3-03 ran, in the guest:

- `celestia stop`, then `tmux -L celestia kill-session -t factory`; the runner process is gone.
- The PO worktree is back on `staging`; no `plan/uat-bad-path` branch, local or remote.
- State worktree removed, `factory/state` branch deleted.
- `$FACTORY_HOME/work`, `logs`, `spool` removed; `registry/locks`, `doorbell`, `env` removed;
  `sessions.json`, `stop.json`, `write-journal.txt`, `meter.json` removed.
- `registry/runtime.json` kept, so a later `celestia start` does not reuse a runner from another tree.
- PR 24 stays open on GitHub for the User to merge or close.
- VM `factory-lab` left running.
