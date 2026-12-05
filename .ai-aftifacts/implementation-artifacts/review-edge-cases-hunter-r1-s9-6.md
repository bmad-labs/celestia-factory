# Review — Edge Cases Hunter, round 1, Story 9.6

Diff: `f54debca..70c206cd` on `feat/9-6-missing-skill-refused`. Lens: Edge Cases Hunter only.
No file edited. Path tracing done on the diff and the callees it names.

Counts: **1 high, 5 medium, 8 low**. Highest finding: **H1** — the new check passes
vacuously on any product whose Role skills were installed before this Story.

---

## H1. A product with pre-9.6 Role skills passes the check without reading anything

**Severity:** high — **Real.** Assumption stated: the Factory upgrade path is a deploy, not a
re-install.

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:14-19`
  `for need in named_skills(path.parent.name, path.read_text(encoding="utf-8"))`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:274-276`
  `lines = skill_lines(found.needs, exists)` / `if not lines: return ""`
- `runtime/celestia/modules/control/usecases/deploy_runtime_usecase.py:65`
  `sha = self._git.tree_sha(self._gate, f"refs/remotes/{REMOTE_MAIN_BRANCH}:{RUNTIME_FOLDER}")`

**Failing scenario.** The product's `.claude/skills/factory-*` files were copied by an installer
that ran before Story 9.6, so they carry no `requires-skills` line. `celestia start` then deploys the
9.6 runtime from `main` (only the `runtime/` subtree moves, so the product's skill files are
unchanged), reads the old files, gets `roles` non-empty and `needs == ()`, and passes. The exact
incident D3 records — `Unknown skill: bmad-build-auto` after the Run started — is not caught. Same in
`install-check`: `All 5 tools and 0 skills pass`. `tests/e2e/factory_scratch.py:286-292` copies the
new `skills/` tree, so the e2e test cannot see this. `TC-9.6-01` does not re-run the installer in its
preconditions (`tests/uat/testcases/TC-9.6-01-a-missing-skill-stops-the-start.md:42` runs
`install-check` only), so the UAT case observes a pass where it expects `CF614`.

**Smallest fix.** In both call sites, treat a product whose Role skills declare zero needs as an
older Factory install, not a pass:

```python
if not found.roles or not found.needs:
    raise FactoryError(ErrorCode.SKILL_MISSING, missing_factory_message(product))
```

and add one line to the UAT preconditions that re-runs `npx celestia-factory install` in the product
before `install-check`. A version stamp in `.claude/skills` is the more honest fix; it costs an
installer change.

---

## M1. `exists` accepts a `SKILL.md` the Skill tool cannot load

**Severity:** medium — **Real** (a half-finished install or a hand-made placeholder).

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:22`
  `return (product / SKILLS_FOLDER / name / "SKILL.md").is_file()`

**Failing scenario.** `bmad-build/SKILL.md` exists but is empty or has no frontmatter: a partial
copy, an interrupted write, or a `touch`. The file has no `name:`/`description:`, so Claude Code does
not load it, yet `is_file()` answers True and the start passes. The Dev then answers
`Unknown skill: bmad-build`, which is the failure this Story exists to prevent.

**Smallest fix.** Require a parseable frontmatter with a `name:` key, not a file:

```python
return _declares_skill(product / SKILLS_FOLDER / name / "SKILL.md")
```

---

## M2. An unreadable Role skill counts as a Role skill that names nothing

**Severity:** medium — **Real** (truncated file, BOM, no closing `---`).

- `runtime/celestia/shared/domain/rules/skill_check.py:112-117`
  `if not lines or lines[0].strip() != "---": return ()` … `return ()`
- `runtime/celestia/shared/files/repositories/skill_file_repository.py:13`
  `roles = tuple(path.parent.name for path in paths)`

**Failing scenario.** `factory-dev/SKILL.md` is truncated mid-frontmatter, starts with a UTF-8 BOM,
or holds `requires-skills` in the body. `_frontmatter` answers `()`, so `named_skills` answers `()`,
`roles` still holds `factory-dev`, `needs` is empty, and the start passes. Claude Code cannot load
that Role skill either, so no Role Agent works, and the check that was meant to prove the Roles can
load reports success.

**Smallest fix.** Refuse at read time when a `factory-*` file has no parseable frontmatter:

```python
def named_skills(role, text):
    front = _frontmatter(text)
    if not front:
        raise ValueError(f"{role}: the file has no readable frontmatter")
```

(and let `read` keep returning `()` only for a genuine body-less file, which cannot exist).

---

## M3. `install-check` now refuses outside a product, though AD-22 says it needs no repo

**Severity:** medium — **Real.**

- `runtime/celestia/apps/cli_app.py:357` `Path.cwd(),`
- `runtime/celestia/apps/cli_app.py:102`
  `# The Factory-owned tools live beside every repo home, so `install-check` needs no repo (AD-22).`
- `runtime/celestia/shared/transports/cli/install_check.py:104`
  `if not found.roles:`

**Failing scenario.** A User runs `celestia install-check` from `~`, from a folder that is not a
product, or from a Role worktree under `$FACTORY_HOME/work/<role>` (Agents do run `celestia` from
there). Every tool passes, the skill read finds no `.claude/skills`, and the command exits 3 with
`The product at /Users/<name> has no factory-* skill`. The pre-install tool check is now a false
refusal, and the refusal names a path the User did not mean.

**Smallest fix.** Skip the skill tier when the folder does not look like a product, and say so:

```python
product = Path.cwd()
is_product = (product / ".factory-runtime").is_dir() or (product / ".claude").is_dir()
run_install_check(..., FileSkillRepository(), product, tools_only or not is_product)
```

---

## M4. A skill available at user level is judged missing

**Severity:** medium — **Real for a user-level Claude Code install.** Assumption: the checked
product installed BMAD at project level, as this repo does.

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:11`
  `folder = product / SKILLS_FOLDER`
- `runtime/celestia/shared/transports/cli/install_check.py:77`
  `"""Check every required tool and, unless `tools_only`, every skill a Role skill names.` (start
  docstring makes the same claim at `start_factory_usecase.py:257`: "the path the Skill tool
  resolves")

**Failing scenario.** The User installed BMAD into `~/.claude/skills` (Claude Code's personal skills
folder) or through a plugin. The Dev Agent loads `bmad-build-auto` correctly, but the check reads only
`<product>/.claude/skills`, answers missing, and refuses a start that would have worked. The
docstring claims to read "the path the Skill tool resolves"; it reads one of several.

**Smallest fix.** Either state the product-only rule in the docstring and in `CF614`, or resolve both
folders:

```python
def exists(self, product, name):
    return any((base / name / "SKILL.md").is_file()
               for base in (product / SKILLS_FOLDER, Path.home() / SKILLS_FOLDER))
```

---

## M5. A malformed `requires-skills` line is silently read as "no needs"

**Severity:** medium — **Real** (one edited file).

- `runtime/celestia/shared/domain/rules/skill_check.py:39-41`
  `value = line[len(_REQUIRES) :].strip()` / `if not value: return ()`
- `runtime/celestia/shared/domain/rules/skill_check.py:36`
  `line = next((line for line in _frontmatter(text) if line.startswith(_REQUIRES)), None)`

**Failing scenario.** A Dev writes `requires-skills:` with nothing after it, indents the key
(`  requires-skills: bmad-spec`), or continues the list on a second YAML line. All three answer no
needs, so that Role is never checked and the module's own promise ("An item that does not name a
skill … is refused rather than guessed") is not kept.

**Smallest fix.** Refuse an empty value, and match a stripped key:

```python
line = next((line for line in _frontmatter(text) if line.strip().startswith(_REQUIRES)), None)
...
if not value:
    raise ValueError(f"{role}: `{_REQUIRES}` names no skill")
```

---

## L1. `_product_root` slices with `-0`, so relative `.` names `/` as the product

**Severity:** low — **Theoretical today** (the pushed-Blueprint check refuses a repo-root Blueprint
first for a repo whose parts are nested).

- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:288`
  `tail = Path(*request.blueprint_path.parts[-len(relative.parts) :])`

**Failing scenario.** `celestia start .` in a product gives `blueprint_relative_path == "."`
(`Path(".").parts == ()`, verified). `parts[-0:]` is `parts[0:]`, so `tail` is the whole absolute path,
`tail != relative`, and the method returns `blueprint_path.parent` — the folder above the product.
The skill read then looks at the wrong tree and would refuse `CF614` on a healthy product.

**Smallest fix.**

```python
if not relative.parts:
    return request.blueprint_path
```

---

## L2. An OS error on a skill file answers `CF999`, not `CF614`

**Severity:** low — **Real but unlikely** (ownership or mode change, or `SKILL.md` replaced by a
folder).

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:17`
  `path.read_text(encoding="utf-8")`
- `runtime/celestia/shared/transports/cli/install_check.py:99` `except ValueError as error:`
  (same at `start_factory_usecase.py:264`)

**Failing scenario.** `SKILL.md` is a directory (verified: `IsADirectoryError`), a dangling symlink
(`FileNotFoundError`), or owned by another user (`PermissionError`). Only `ValueError` is caught, so
`start` answers `CF999 Unexpected error` and `install-check` prints a traceback to stderr and exits
with the generic failure, not the skill refusal the User can act on.

**Smallest fix.** `except (ValueError, OSError) as error:` at both call sites.

---

## L3. The Role name comes from the folder, not the frontmatter

**Severity:** low — **Theoretical.**

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:13`
  `roles = tuple(path.parent.name for path in paths)`

**Failing scenario.** A folder `factory-dev` holds `name: factory-po`. The check reports the need as
`factory-dev: bmad-build-auto`, one role short, and `roles` says a role exists that Claude Code loads
under another name.

**Smallest fix.** Take `name:` from the frontmatter when it parses, else refuse.

---

## L4. A fallback that names itself passes

**Severity:** low — **Theoretical.**

- `runtime/celestia/shared/domain/rules/skill_check.py:9`
  `_NEED = re.compile(r"^(?P<name>[a-z0-9][a-z0-9-]*)(?: \(fallback (?P<fallback>[a-z0-9][a-z0-9-]*)\))?$")`

**Failing scenario.** `requires-skills: bmad-build (fallback bmad-build)` is accepted, `exists` is
asked twice for one name, and a miss prints `bmad-build (fallback bmad-build)` — one skill named
twice. It reads as two skills and hides a typo.

**Smallest fix.** Refuse `fallback == name` in `_need`.

---

## L5. A case-only difference matches on APFS and nothing on a case-sensitive volume

**Severity:** low — **Theoretical on this Mac**, real on a case-sensitive checkout or CI.

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:12`
  `paths = sorted(folder.glob("factory-*/SKILL.md"))`
- `:22` `(product / SKILLS_FOLDER / name / "SKILL.md").is_file()`

**Failing scenario.** `.claude/skills/BMAD-Spec/Skill.md` satisfies nothing on a case-sensitive
volume, so a healthy-looking folder is reported missing. On the default APFS it passes, so the same
tree answers differently on two Macs.

**Smallest fix.** Document the exact-name rule in `CF614`, or scan the folder and compare
case-insensitively after a miss.

---

## L6. `run_install_check` answers green when a caller forgets `product`

**Severity:** low — **Real API footgun**, no caller today.

- `runtime/celestia/shared/transports/cli/install_check.py:90`
  `if tools_only or skills is None or product is None:`

**Failing scenario.** A new caller passes `FileSkillRepository()` but no `product`, and the check
silently reports `All N tools pass` with no skill tier. The signature makes an omission look like a
pass, not an error. The docstring only constrains `skills`.

**Smallest fix.** Drop `product is None` and require the argument whenever `skills` is given, or
raise when the pair is incomplete.

---

## L7. The installer never sees the skills it copies

**Severity:** low — **Real, narrow** (a packaging fault, not a normal install).

- `installer/install.mjs:268`
  `["run", "--no-project", cliApp, "install-check", "--tools-only"],`

**Failing scenario.** The package ships a `skills/` tree that is incomplete or a copy that omits a
folder; `npx celestia-factory install` succeeds, and only the first `celestia start` refuses
`CF614`. The installer's own verification no longer covers what it just wrote.

**Smallest fix.** Run the full `install-check` after the copy as a warning, and keep the refusal for
a missing tool:

```js
runToolCheckWithUv(packageRoot, run, { toolsOnly: false, warnOnly: true });
```

---

## L8. The "no Role skill" refusal names no command

**Severity:** low — **Real**, hunt item "`_bmad` present but the skills absent".

- `runtime/celestia/shared/domain/rules/skill_check.py:83-86`
  `f"The product at {product} has no factory-* skill under {folder}; install the Celestia Factory "`
  `"skills, then run the check again"`

**Failing scenario.** A product has `_bmad/` installed (BMAD ran there) but its `.claude/skills` was
never copied or was deleted. The refusal is correct, but unlike every other `CF614` sentence it
gives no command. The User is told to "install the Celestia Factory skills" with no way to know it is
`npx celestia-factory install`.

**Smallest fix.** Add the command constant, parallel to `BMAD_INSTALL_COMMAND`.

---

## Checked and handled (no finding)

- A Role skill with no `requires-skills` line: `review-lead` and `validator` are meant to carry none
  (`spec-9.6` Implementation Notes); the path is handled.
- A skill name with a path, a version, or uppercase: `_NEED` refuses it with `ValueError` → `CF614`.
- `--tools-only` on a product with no skills: handled and tested.
- The installer run before BMAD: handled by `--tools-only`; the installer test pins the argv.
- A start with `_bmad` present and the skills absent: refused `CF614`; only the message gap (L8).
- A symlinked skill whose target is readable: `glob` and `is_file` follow it; the broken-symlink case
  is L2.
- A dismissal of an extra `requires-skills` line: only the first is read; no refusal. Not a real
  scenario today.

## Verification notes

- `Path(".").parts == ()` and `Path("/product").parts[-0:] == ("/", "product")` were run on this
  Mac; the `-0` slice in L1 is the measured behavior.
- A folder named `SKILL.md` was created and read: `IsADirectoryError` confirmed for L2.
- No test was run and no code was changed. The counts above are findings, not test results.
