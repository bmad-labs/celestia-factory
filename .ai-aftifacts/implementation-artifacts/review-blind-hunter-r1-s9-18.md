# Blind Hunter review — Story 9.18, round 1

Story: 9.18 Gates and reviews stay stable.
Diff: `7edbe47f...5487a776` (code + docs). Branch: `feat/epic-9-reliability`.
Every file read at `5487a776`. Lens: Blind Hunter (`bmad-code-review`).
Reviewer: deepseek-v4.1-flash, effort high. Date: 2026-12-08.

Context read: `spec-9-18-gates-and-reviews-stay-stable.md`, `plan-9-18.md`,
`report-builder-9-18.md`, RD-12, AD-16, the detail proposal.

## Finding floor

Diff size: 265,639 bytes = 259.4 kB. `sqrt(259.4) = 16.1`, `floor = 16`, `+1 = 17`,
`min(17, 10) = 10`. Found 12.

## Findings

### F1 — HIGH — the scratchpad root comes from `TMPDIR`, but Claude Code 2.1.308 reads `CLAUDE_CODE_TMPDIR` or `/tmp`

`runtime/celestia/shared/transports/hooks/scratchpad.py:12-14`

```python
def root() -> Path:
    """The folder Claude Code keeps its session folders under, resolved for the guard's prefix test."""
    return Path(tempfile.gettempdir()).resolve() / f"claude-{os.getuid()}"
```

The module docstring (`:3-4`) says "The hook is Claude Code's own child, so both read the same `TMPDIR`".
That is false for the pinned binary. In `~/.celestia/tools/claude/2.1.308/claude`:

```js
function Fm(){let e=a.CLAUDE_CODE_TMPDIR;if(e)return e;return"/tmp"}
function ior(){return `claude-${process.getuid?.()??0}`}
function Od(){return Y(j.of(B().host))}          // join(Fm(), ior())
function Cm(){ ... realpathSync(Od()) + sep }    // the scratchpad root
```

Claude Code never reads `TMPDIR`. Measured with the production rule, a writable `TMPDIR=/tmp/faketmp`:

```
gettempdir: /tmp/faketmp   root: /private/tmp/faketmp/claude-1803062617   (this sandbox's uid)
allow (session's own real path /private/tmp/claude-501/...): False
```

So on any host or runner whose environment carries `TMPDIR` — the normal macOS launchd and login
configuration; this host's shell has `TMPDIR=/var/folders/.../T/` — the guard's root is not Claude
Code's root, `is_own_scratchpad` answers False, and `_check_write` refuses the session's own scratchpad
with `CF210`. AC 5 ("a session writes under its own Claude Code scratchpad folder → the guard allows it")
then fails and R4 is back. The same happens whenever `CLAUDE_CODE_TMPDIR` is set, which the guard never
reads. The builder's open note ("the guest's launchd/tmux environment leaves it unset") is unverified and
does not make the code right.

Fix: `Path(os.environ.get("CLAUDE_CODE_TMPDIR") or "/tmp").resolve() / f"claude-{os.getuid()}"`, and a
test that sets the two variables apart.

### F2 — MEDIUM — the slug rule keeps `_`, `+`, spaces and long paths that Claude Code rewrites

`runtime/celestia/shared/domain/rules/protected_path.py:119-123`

```python
Claude Code names that folder `<root>/<slug of cwd>/<session_id>/scratchpad`, where the slug replaces
`/` and `.` with `-`.
...
slug = str(cwd).replace("/", "-").replace(".", "-")
```

Claude Code's slug is `J0` (`claude` bundle): `e.replace(/[^a-zA-Z0-9]/g,"-")`, and a slug longer than
200 characters is cut and suffixed with `-<base36 hash>` (`J0` and `Le`/`K_e=200`). So every
non-alphanumeric character becomes `-`, not only `/` and `.`. Measured:

```
cwd /Users/admin/acme_shop/work/review-lead
factory slug: -Users-admin-acme_shop-work-review-lead
claude slug : -Users-admin-acme-shop-work-review-lead
allow underscore cwd: False
```

A product repo or home folder with `_`, a space or a mapped-drive path loses AC 5 for every session. A
cwd over 200 characters does the same. Fix: use the same character class and truncation, or read the
path Claude Code reports for the session (the `SessionStart` input carries it, or the transcript).

### F3 — MEDIUM — a symlink inside the scratchpad still writes outside the worktree

`runtime/celestia/shared/domain/rules/protected_path.py:125-126`

```python
candidate = posixpath.normpath(str(path))
return candidate.startswith(f"{prefix}/") and len(candidate) > len(prefix) + 1
```

The new pre-check in `check_tool_use_usecase.py:82` runs before `inside_worktree` (`:84`) and answers on
text alone. `inside_worktree` resolves symlinks twice (`_relative`, `:249`, both written and resolved
target), precisely because AD-9 says a session writes only its own worktree. Any symlink the session
creates under its own scratchpad (`ln -s <product>/src/x.py <scratch>/link`, then `Write` to
`<scratch>/link`) is a textual path under the prefix, so the write passes; the target lives outside the
worktree. Verified that the link resolves outside with the system Python:

```
is_symlink: True  real: /private/etc/passwd
```

Fix: resolve the candidate too (`Path(path).resolve(strict=False)`), and refuse when the resolved path is
not under the resolved prefix. A same-directory link is harmless.

### F4 — MEDIUM — `**/report/**` also hides a product's own `report/` source from the duplication gate

`installer/presets/python/quality.toml:18`, `installer/presets/go/quality.toml:18`,
pinned by `runtime/config/test_default_config.py:252`

```toml
command = "npx jscpd . --ignore \"**/.venv/**,...,**/report/**,**/.git/**\" --reporters json; jq -r ..."
```

Glob `**/report/**` matches a `report` folder at any depth. AC 1 means jscpd's output folder at the
repo root; the same glob drops a source package named `report`. Measured with jscpd 4.3.0 and the
preset's exact globs:

```
tree with duplicates only in src/report/a.py + src/report/b.py: with=0    (without the globs, scoped: 49.33)
```

So a product can put duplicated code in `report/` and the gate reads 0 — a false pass on the one check
the Story exists to make honest. Fix: anchor the output folder (`report/jscpd-report.json` is written at
the check's `cwd`) and leave nested `report/` folders in scope, or make the rule explicit in the AC and
the design that any `report/` is exempt.

### F5 — MEDIUM — tool folders the preset still leans on `.gitignore` for

`installer/presets/python/quality.toml:18`, `installer/presets/go/quality.toml:18`

The seven globs cover the R15 folders. `venv/` (no dot), `node_modules/` and Go's `vendor/` are not in
the list; jscpd's `--gitignore` default hides them only when the product's `.gitignore` names them.
Measured, duplicates only under `venv/lib/`:

```
no .gitignore:      with=48.53
.gitignore "venv/": with=0
```

A product whose `.gitignore` lacks the entry still reads the tool's duplicates and fails the gate;
AC 1's "a product with no duplicate code reads 0" is false for it. Fix: add `**/venv/**`,
`**/node_modules/**`, `**/vendor/**`, `**/__pycache__/**`, `**/dist/**`, `**/build/**` (and the same in
`JSCPD_IGNORED_FOLDERS`), or state the `.gitignore` dependency.

### F6 — HIGH — a product file named `RETROSPECTIVE.md`, `epic-*-retro-*.md` or `factory-plan.yaml` is harmless on the Story path

`runtime/celestia/shared/domain/rules/staging_move.py:56-65`

```python
name = path.rsplit("/", 1)[-1]
if name == PLAN_FILE:
    return True
...
return name == "RETROSPECTIVE.md" or fnmatch.fnmatch(name, _RETRO_FILE)
```

The test is the base name only; the folder is never checked. Measured with the production rule:

```
docs/RETROSPECTIVE.md              harmless(story)=True
deploy/factory-plan.yaml           harmless(story)=True
docs/epic-3-retro-2026.md          harmless(story)=True
src/auth/login.py                  harmless(story)=False
README.md                          harmless(story)=False
```

AC 2 says "a commit that brings a product file still needs the rebase", and R17 was exactly a
`main → staging` setup sync. A product that keeps `docs/RETROSPECTIVE.md` or a deployment
`factory-plan.yaml` gets that file through the sync, and a graded Story PR merges at the old grade
without rebasing — the stale-base cost the Story removes, hidden. Fix: match the DM's and the Story's
real locations (`DM_RETRO_DOCUMENTS`, `TICKET_TREE`, the two spec folders), not any base name; a test
with a product file at a nested path is missing.

### F7 — MEDIUM — "the Factory goes on without it" is wrong for the plural optional part

`runtime/celestia/modules/control/usecases/start_factory_usecase.py:221-224`

```python
f" Warning: the Blueprint has no {' and no '.join(check.optional_missing)}; "
f"the Factory goes on without {'it' if len(check.optional_missing) == 1 else 'them'}."
```

The pronoun follows the count, not the noun. The two optional parts are `"spec"` and
`"Holdout Scenarios"` (`blueprint_parts.py:22-23`). A Blueprint with a spec and no holdouts reads:

```
Warning: the Blueprint has no Holdout Scenarios; the Factory goes on without it.
```

AC 7 asks for "one correct sentence". The new test
`test_should_say_without_it_when_one_optional_part_is_missing` removes only `specs/`, so the plural
single-part case is untested. Fix: carry the pronoun per part (`spec` → it, `Holdout Scenarios` → them),
or word the clause without a pronoun ("the Factory goes on without the missing parts").

### F8 — LOW — the slug is keyed to the hook's current `cwd`, but Claude Code keys it to the session's `originalCwd`

`runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:82`

```python
if is_own_scratchpad(Path(path), request.worktree, request.session_id, self._scratchpad_root):
```

`request.worktree` is `Path(cwd)` from the hook input (`check_tool_use_request.py:55`): the **current**
directory. Claude Code builds the folder from `ke()` = `originalCwd` (`function TT`/`MA` in the bundle).
A session that changed directory (`CwdChanged`; the design has a hook for it) then computes another
slug and its own scratchpad is refused. Fix: take the session's original worktree from the registry, not
the hook's current cwd.

### F9 — LOW — a tree whose only code is ignored produces no jscpd report, so `jq` fails instead of reading 0

`installer/presets/python/quality.toml:19`

jscpd 4.3.0 with `--ignore` covering every file exits 0, prints no number, and writes no
`report/jscpd-report.json`. Measured on a tree whose only files were under `report/`: `report/` absent
after the run, `jq` prints nothing. The quality app then fails closed for a missing number. AC 1's "a
product with no duplicate code reads 0" is then a failure, not a 0, for that product shape. Fix: run
jscpd with a guaranteed report (e.g. keep one scanned file), or read a missing report as 0 in the
preset.

### F10 — LOW — the Review Lead text has no branch for a Story with no plan entry

`skills/factory-review-lead/SKILL.md:103-115`

```text
entry: its `touches`, `dependencies` and `blueprint_refs`. ...
A changed path outside `touches` is a finding.
```

With no plan entry (a Story dispatched before its entry, a malformed plan, or a product that keeps the
plan elsewhere) `touches` is empty, so every changed path is a finding and every review is sent back.
`git show origin/staging:...` also fails loudly. The skill says nothing about the missing case. Fix: name
the fallback (treat the Story spec's `files`/`blueprint_refs`, or ask the DM) and test it.

### F11 — LOW — the design row and the code disagree on the rule's input, and `staging_move_harmless` is production-dead

`designs/01-project-structure/shared-domain.md:58` (changed by this diff) says the rule takes "the diff
of `staging` since the graded base, **the PR kind** and `factory_wiki_path`". The code takes
`(diff_text, wiki_path, ticket_tree: bool)` (`staging_move.py:31`): a bool cannot tell Plan from Epic
from Retro. `staging_move_harmless` (`:26`) now has no production caller
(`execute_request_usecase.py:2110` uses `staging_move_offender`), only tests. Low, but the naming canon
is the authoritative surface and the rule's contract no longer matches it. Fix: name the bool for what
it is in the design row, or take the kind; delete or keep the wrapper with a named reason.

### F12 — LOW — AC 6's subagent behaviour has no automated proof, only the unrun UAT

`runtime/settings/*.json` (seven files), `designs/05-claude-code-integration/settings/*.json` (two)

All nine files carry the object, and `test_should_hide_the_commit_trailer_when_any_role_settings_file_renders`
runs over the seven templates; `check_settings.py` reports `files 2, problems 0`. That proves the key is
written. It does not prove a `bmad-build-auto` subagent's commit loses the trailer, which is AC 6's
observable. The spec says scenario 5 is "the only proof of AC 6" and that UAT is NOT RUN. No test
launches a subagent or runs a commit under the rendered settings. Fix: one smoke/unit assertion on the
launch argv/settings for a subagent, or leave AC 6 open rather than "built".

## Verified — the hunt items that hold

- jscpd flag: `npx jscpd . --ignore "<list>" --reporters json` works with jscpd 4.3.0; a clean tree reads
  0, and the seven listed folders (`.venv`, `.claude`, `.factory-runtime`, `_bmad`, `.ai-aftifacts`,
  `report/`, `.git`) are skipped at the root. The CLI does not replace a default ignore list — jscpd has
  none (`initIgnore` starts from `options.ignore` plus `.gitignore`).
- `jq` tail unchanged; `MEASURED_TAILS` green; node preset still `npx jscpd src`, no `--ignore`.
- `staging_move_offender` names the first bad path; Plan/Epic/Retro callers keep `ticket_tree=False`
  (`:821`, `:869`, `:933`); only `_moved_base` (`:1153`) passes True; the new CF402 text names the path,
  and the Plan-PR-vs-Plan-PR refusal test exists.
- `build_outcome(..., dev_live)` is required, the only caller passes its live flag (hook `True` because
  the hook is the Dev's own Stop; loop `live_story_dev`), `done` + live returns None, `done` + dead
  returns today's blocked text, and the flip commit writes `in-review` (new use-case test).
- Scratchpad: another session under the same slug is refused; `scratchpadoops` is refused `CF210` with
  an alert; a bare `scratchpad` is refused; the guard checks before the worktree refusal.
- Settings: the vendored `claude-code-settings.meta.json` types `attribution` as an object with exactly
  `commit`/`pr`/`sessionUrl`; `check_settings.py` passes on the two design files; all seven Role
  templates and both design files carry it.
- Texts: two-part and one-part (`spec`) start warnings are right; `**Gaps**` is gone, the PO body goes
  after the summary, and no production code references `GAPS`.
- Local gates for the touched rules: 268 passed
  (`test_staging_move`, `test_build_result`, `test_protected_path`, `test_read_back`,
  `test_default_config`).

## Verification methods

`git diff 7edbe47f...5487a776` read at `5487a776`. `~/.celestia/tools/claude/2.1.308/claude` read as a
binary (strings + bytecode around `getScratchpadDir`, `Od`, `Cm`, `J0`, `Fm`) to settle the root and the
slug. jscpd 4.3.0 installed from the npm tarball in `/tmp/jscpd-lab` and run with the preset's exact
command over fixture trees (A2/B/B2/D/D2/E2/F); the lab, the tarball and the fake temp roots were
deleted. `check_settings.py` run with `--with jsonschema==4.26.0`. The rule tests run with the AGENTS
pytest command. No repo file was edited.

## Blocking

- F1. AC 5's mechanism is wrong on the normal launchd environment, and it says the opposite of what the
  pinned Claude Code does.
- F6. A product file at a nested path is harmless, which falsifies AC 2's "a commit that brings a product
  file still needs the rebase".

## Verdict

**FAIL — round 1.** Fix F1 and F6. F2-F5 and F7 are strong recommendations before merge.
