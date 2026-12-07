# Edge Cases Hunter review — Story 9.18, round 1 (`7edbe47f..5487a776`)

Lens: Edge Cases Hunter. Read the code at `5487a776` on `feat/epic-9-reliability`. No edit was made to
the tree. No VM run. Probes ran in the system temp folder and were removed. The lens is **not clean**.

What I ran on the host:

- `git diff 7edbe47f...5487a776` for all 43 files, code hunks only.
- Probe of `staging_move_offender(..., ticket_tree=True)` over eight paths (table under finding 3 and
  finding 4).
- Probe of `is_own_scratchpad` with `root = /var/folders/…/T/claude-501` and the emitted `file_path`
  in both its written and its resolved form (finding 2).
- `jscpd 5.4.3` (already on the host) on a scratch tree: preset globs vs no globs (finding 1).

Count: **0 high, 4 medium, 5 low.**

## Corners that came out clean — not repeated

- **A tree with `.venv` and a real duplicate.** With the preset's seven globs, a top-level `.venv/lib.py`
  is skipped (`sources: 1`) and a real duplicate outside it is still measured: `50.0` without globs,
  and the pair still named. `**/…` matches a root-level folder, so the zero-segment case holds.
- **A setup sync `README.md`.** Refused, `test_should_refuse_when_a_setup_sync_brought_a_product_file`.
- **A Plan PR over a Plan PR.** Refused by the unchanged Plan call, `:821` →
  `test_should_refuse_a_plan_pr_when_staging_moved_by_another_plan_pr`.
- **A one-part start warning.** `start_factory_usecase.py:222-224` picks `it` on one part and the
  zero-part case returns `""` above it (`:219`).
- **Another session's scratchpad, and the lookalike path.** Both refused; `scratchpadoops` fails the
  `f"{prefix}/"` boundary.
- **A dead Dev pid.** `flock` drops the lock when the process dies, so `is_held` answers false and the
  `done` + no-live branch writes `blocked`. The pid-reuse case is already guarded by the command-line
  check in `live_session.py:31-32`.
- **A Plan PR body with a gap list.** The runner's `**Gaps**` heading is gone; the PO body carries
  `**The question**` then its own gap list.

## Findings

| # | Sev | Location | Quoted code | Fix |
| --- | --- | --- | --- | --- |
| 1 | medium | `installer/presets/python/quality.toml:18`, `installer/presets/go/quality.toml:18` | `--ignore "**/.venv/**,**/.claude/**,**/.factory-runtime/**,**/_bmad/**,**/.ai-aftifacts/**,**/report/**,**/.git/**"` | `**/report/**` is not "the report jscpd writes". It matches a `report/` folder **at any depth**, so a product module named `report` is never measured and the gate reads 0 — a false pass, on the check AC 1 exists to make honest. Probe on jscpd 5.4.3, a tree whose only duplicate pair is `src/app/a.py` and `src/report/b.py`: preset globs → `sources: 1`, `pct: 0.0`, `duplicates: []`; no globs → `pct: 50.0`, `firstFile: src/app/a.py`. Ignore the output folder only: `report/**` (root), or move the output with `--output <dir>` outside the source tree. Add a case where the duplicate pair sits in `src/report/` and the percentage must be non-zero. |
| 2 | medium | `runtime/celestia/shared/transports/hooks/scratchpad.py:14` + `runtime/celestia/shared/domain/rules/protected_path.py:116-124` | `return Path(tempfile.gettempdir()).resolve() / f"claude-{os.getuid()}"` and `candidate = posixpath.normpath(str(path))` | The root is canonicalised, the candidate is not. macOS `/var` is a symlink to `/private/var`, so with `TMPDIR=/var/folders/…/T` — the normal user-session case — the guard prefix is `/private/var/folders/…/T/claude-501/…` while the session's `file_path` is `/var/folders/…/T/claude-501/…`. Probe: `is_own_scratchpad(as_written)` → `False`, `is_own_scratchpad(resolved)` → `True`. Every real scratchpad write is then refused `CF210` and AC 5 fails. The build's own note says the probe was not re-run and assumes `TMPDIR` is unset on the guest; that assumption is the whole defect. Either canonicalise both sides (`Path(path).resolve(strict=False)`) or compare the two roots. This becomes **high** if the guest sets `TMPDIR`, so probe it before the UAT verdict. |
| 3 | medium | `runtime/celestia/shared/domain/rules/staging_move.py:21,56-65` | `_QUICK_SPEC = re.compile(r"^\.ai-aftifacts/specs/.+/stories/[^/]+\.md$")` | The quick flow's own Ticket Tree files still stale a graded Story PR: the unit's plan list `.ai-aftifacts/specs/<unit>/stories.yaml` and `<unit>/SPEC.md` are both refused (probe: `offender='.ai-aftifacts/specs/spec-x/stories.yaml'`, `offender='…/SPEC.md'`). `stories.yaml` is what a quick-flow Plan PR edits — it is the plan file of that flow, the same kind RD-12 names — so R17 comes back for every quick-flow product. `board.STORIES` already names the file (`board.py:23`). Add it under the unit folder, and reuse `story_spec.spec_folder`/`spec_pattern` instead of the second copy of the layout in `_QUICK_SPEC`. |
| 4 | medium | `runtime/celestia/shared/domain/rules/staging_move.py:59,65` | `if name == PLAN_FILE: return True` / `return name == "RETROSPECTIVE.md" or fnmatch.fnmatch(name, _RETRO_FILE)` | The match is on the base name at any depth, so a product file with one of those names is a Ticket Tree commit. Probe: `deploy/factory-plan.yaml`, `src/RETROSPECTIVE.md` and `src/epic-1-retro-notes.md` all answer `offender=None`. A product commit then merges over a moved `staging` with no rebase, which AC 2 forbids ("a commit that brings a product file still needs the rebase"). `RETROSPECTIVE.md` in a product root is plausible — the product may keep its own retrospectives. Constrain the three names to `.ai-aftifacts/implementation-artifacts/` (and `<unit>/` for the quick flow), as the project-spec branch already does. |
| 5 | low | `runtime/celestia/shared/domain/rules/read_back.py:37` | `parts = [UNDERSTOOD, summary.strip(), body.strip()]` | An empty PO body now yields an empty section: `"…summary\n\n" + "\n\n" + "" + "\n\n**The spec**"` reads as four newlines between the summary and the spec. Before, the `**Gaps**` heading gave that slot a name. Append the body only when it is non-empty, or write one line ("No body from the PO" / `NONE_NAMED`-style). |
| 6 | low | `skills/factory-review-lead/SKILL.md:110-113` | `A changed path outside `touches` is a finding.` | No rule for an entry with no `touches`, or for a Story whose entry is absent from `factory-plan.yaml` (a setup Story, a quick-flow Story). With `touches` empty or missing, the literal rule makes every changed path a finding, so a correct PR is rejected — the opposite of R19's drift and just as expensive. Add one sentence: an empty or absent `touches` means the plan does not constrain the review, and the finding rule does not apply. |
| 7 | low | `runtime/celestia/shared/domain/rules/protected_path.py:116-124` | `slug = str(cwd).replace("/", "-").replace(".", "-")` | The slug is the **call-time** hook `cwd`, not the folder Claude Code made the scratchpad in. A session that moved (`CwdChanged`) or resumed in another folder writes to the folder it was given at start, and the guard refuses it `CF210`. The same string rule lets a path under the scratchpad that is a symlink to elsewhere pass, because no part is resolved. Compare against the session's start folder when the registry holds it, and accept either slug. |
| 8 | low | `runtime/celestia/shared/domain/rules/build_result.py:151` | `if spec_status == DONE and dev_live:` | The new branch has no upper bound. A `done` spec whose Dev session stays live — an idle pane, a wedged process holding the lock — writes nothing at the hook (`execute` passes `live=True`) and nothing at the loop (the loop reads the same `live_story_dev`), so the run sits in `building` until the session dies. AD-6 chose this; name the boundary in the spec's open list so a stuck run is read as a design limit, not a new finding in the next journey. |
| 9 | low | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:2110` | `offender = staging_move_offender(moved, wiki, ticket_tree)` | `staging_move_harmless` lost its only production caller and now has none outside tests (`grep`: definition, delegation, tests). `diff_paths.py:3` still names it. Keep it as the boolean face of one rule and say so, or delete it — one rule with two entry points and no caller is the shape the next reader mistrusts. |

## Not counted

- **AC 6 and a subagent commit.** No read of the settings file can prove it; `TC-9.18-01` scenario 5 is
  the only proof and is NOT RUN. Already in the spec's `## Verification`.
- **A later Plan PR that also edits `sprint-status.yaml`.** A non-`done` line there still stales a graded
  Story PR. RD-12 chose three kinds and the report names it; not a defect of this Story.
- **`is_live` reads an unreadable lock as held** (`live_session.py:19-23`). Pre-existing, and it only
  widens finding 8.
- **The build's `touches` wording.** The plan says `_pass` passes `live_dev_session`'s answer; the code
  passes the narrower `live_story_dev`, which was already there. No behaviour change, so no finding.
