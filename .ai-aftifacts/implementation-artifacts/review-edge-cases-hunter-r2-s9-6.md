# Review — Edge Cases Hunter, round 2, Story 9.6

Diff: `70c206cd..1cf7e25b` on `feat/9-6-missing-skill-refused`; context `f54debca..1cf7e25b`.
Lens: Edge Cases Hunter only. Session `review-edge-cases-hunter-r2-s9-6`.
No file edited. Path tracing done on the diff, the callee files, and the round-1 reports.

Counts: **1 high, 4 medium, 4 low**. Highest: **H1** — the `start` refusal names the read-only
`work/staging` worktree as "the product" and tells the User to install there; the next start reverts it.

Round-1 rows are not repeated unless the round-1 fix is wrong. Rows re-opened for that reason: the
`install-check` outside-a-product decision (round-1 M3) and the user-level `exists` test surface
(round-1 M4).

---

## H1. `start` sends the User to a worktree no Agent reads, and the next start undoes it

**Severity:** high — **Real.** Reachable on the documented demo path (install, then start without a push).

- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:262`
  `product = self._home.work / STAGING_WORKTREE`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:270`
  `raise FactoryError(ErrorCode.SKILL_MISSING, missing_factory_message(product))`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:274`
  `raise FactoryError(ErrorCode.SKILL_MISSING, missing_skill_message(missing, product))`
- `runtime/celestia/shared/domain/rules/skill_check.py:80`
  `` f"The product at {product} is missing {named}; run `{BMAD_INSTALL_COMMAND}` in {product}, " ``
- `runtime/celestia/shared/domain/rules/skill_check.py:89-90`
  `` f"The product at {product} has no factory-* skill with a `requires-skills` line under {folder}; " ``
  `` f"run `{FACTORY_INSTALL_COMMAND}` in {product}, then run the check again" ``
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:297`
  `self._git.reset_hard(staging, REMOTE_STAGING_BRANCH)`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:300`
  `self._permissions.set_read_only(staging, True)`
- `runtime/celestia/shared/api/impl/claude_cli_process_api.py:91-92`
  `"project",` (the Agents load the project source of `work/<role>`, not `work/staging`)

**Failing scenario.** The User runs `npx celestia-factory install` and BMAD's install in the product, as
`docs/demo/setup.sh` and `docs/demo/live-demo.md:150-151` say, but does not commit and push `.claude/skills`.
`start` syncs, resets `work/staging` to `origin/staging`, finds no Role skill there, and refuses:

```
The product at /Users/<u>/.celestia/<slug>/work/staging has no factory-* skill with a
`requires-skills` line under /Users/<u>/.celestia/<slug>/work/staging/.claude/skills;
run `npx celestia-factory install` in /Users/<u>/.celestia/<slug>/work/staging, then run the check again
```

The named path is not the product, and no Agent reads it: the five sessions run in `work/<role>` worktrees
(`start_factory_usecase.py:301-306`, `:607` for the session cwd). If the User obeys, the installer writes
the tracked `factory-*/SKILL.md` files in `staging` (writable directories, read-only files, so `rm` + copy
succeeds), the next check passes, and the next `start` runs `reset_hard` at `:297`, which restores the
tracked files and refuses again. The loop never ends, and the check can pass while the Agents still lack
the skill. The message also breaks AC3 (`epics.md:2368-2369`), "the BMAD install command for the product
path".

**Smallest fix.** Keep the staging read, but word both refusals with the User's product (the Blueprint path
without the relative tail, as `_check_pushed_blueprint` already speaks for the pushed tree) and the action
"commit and push `.claude/skills` to `main`, then start again". Do not name a worktree as the product and
do not name an install command for it:

```python
raise FactoryError(ErrorCode.SKILL_MISSING, missing_skill_message(missing, product_checkout,
                   action="commit and push the skills to main, then start again"))
```

---

## M1. `install-check` reads the checkout, `start` reads staging; a green check does not predict a start

**Severity:** medium — **Real**; the documented demo gate is false.

- `runtime/celestia/shared/transports/cli/install_check.py:100`
  `found = skills.read(product)`
- `runtime/celestia/apps/cli_app.py:363-364`
  `FileSkillRepository(),` / `Path.cwd(),`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:262`
  `product = self._home.work / STAGING_WORKTREE`
- `docs/demo/live-demo.md:150-151`
  "Install BMAD-METHOD 6.12.4 in the product and run the full `celestia install-check` before `start`; the
  full check also reads the skills the Role skills name."

**Failing scenario.** A fresh product, or a repeat demo of a product installed by an earlier Factory,
installs the Factory and BMAD into the checkout. `install-check` reads `.claude/skills` of the checkout and
exits 0; `start` reads `work/staging`, which holds only what was pushed, and refuses `CF614`. The docs never
say "commit and push the skills", so the documented gate proves a tree no Agent reads. The same happens
after an installer upgrade: `npx celestia-factory install` overwrites the checkout skills, the check passes,
and `start` still sees the old pushed skills (`found.needs == ()` → `missing_factory_message`).

**Smallest fix.** Make `install-check`, when it runs at a product root, read the same tree `start` reads
(`$FACTORY_HOME/work/staging` when it exists) or say in the pass line that it checked the checkout only; add
"commit and push `.claude/skills`" to `docs/demo/setup.sh` and `docs/demo/live-demo.md` before the full
check.

---

## M2. A stale Role worktree is never checked, so a skill added after it stays missing for that Agent

**Severity:** medium — **Real but narrow.**

- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:262`
  `product = self._home.work / STAGING_WORKTREE`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:301-306`
  `for role in SHARED_ROLES:` … `self._refresh_role_worktree(role, worktree)`
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:327-330`
  `if head != staging:` … `self._stale_worktree(problem, worktree, f"a commit that origin/staging lacks ...")`

**Failing scenario.** A Dev left one unpushed commit in `work/factory-dev`. `_refresh_role_worktree` keeps
it (by design) at an older commit. `main` later gains a skill the Dev needs, or renames one; `staging` has
it, so the check passes. The Dev's session starts in `work/factory-dev`, which lacks it, and answers
`Unknown skill` — the D3 failure the Story exists to stop. The check's docstring says the Agents load
"from the worktrees of `origin/staging`"; it reads one of them.

**Smallest fix.** Check the need against every `work/<role>` tree, not one proxy:

```python
exists = lambda name: all(self._skills.exists(self._home.work / role, name) for role in SHARED_ROLES)
```

and refuse, or open the existing stale-worktree health problem, when the staging tree passes but a Role
worktree does not.

---

## M3. The new tests read the developer's real `~/.claude/skills`, so the suite depends on the machine

**Severity:** medium — **Real, reproduced.** Round-1 M4 fixed `exists` to accept user-level skills; the
tests still default to `Path.home()`.

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:30`
  `for base in (product, self._user_home or Path.home())`
- `runtime/celestia/shared/transports/cli/test_install_check.py:195`
  `response, summary = target(_fake_probe(ALL_PRESENT), _passed_claude(), FileSkillRepository(), tmp_path)`
- same pattern at `:223`, `:238`, `:254`, `:298`, `:312`, `:348-350`

**Failing scenario.** A machine with `~/.claude/skills/bmad-build/SKILL.md` (the User installed BMAD at
user level) makes the "product has no BMAD" tests pass the check. Measured:

```
$ HOME=/tmp/fakehome … pytest runtime/celestia/shared/transports/cli/test_install_check.py -k missing_skill
E  assert 0 == 3
1 failed, 20 deselected
```

`test_should_refuse_naming_the_missing_skill_...` fails; the same input passes on a machine without user
skills. CI or the VM can differ from the reviewer's Mac with no code change.

**Smallest fix.** Inject a scratch home in every full-check test: `FileSkillRepository(user_home=tmp_path /
"home")`, and keep a dedicated test for the user-level pass.

---

## M4. `install-check` outside a product, or in a subfolder, tells the User to install the Factory there

**Severity:** medium — **Real.** The round-1 fix pinned the refusal (round-1 M3) but kept a message that
is wrong for a non-product folder.

- `runtime/celestia/apps/cli_app.py:363-364`
  `FileSkillRepository(),` / `Path.cwd(),`
- `runtime/celestia/shared/transports/cli/install_check.py:106-107`
  `if not found.roles or not found.needs:` / `message = missing_factory_message(product)`
- `runtime/celestia/shared/domain/rules/skill_check.py:89-90`
  `` … "run `npx celestia-factory install` in {product}, then run the check again" ``
- `runtime/celestia/apps/cli_app.py:102` (stale comment)
  `# The Factory-owned tools live beside every repo home, so \`install-check\` needs no repo (AD-22).`

**Failing scenario.** `celestia install-check` from `$HOME`, from `/tmp`, or from `<product>/docs` passes
every tool, finds no `factory-*` skill, and exits 3 with "run `npx celestia-factory install` in
/Users/<u>" (or in `<product>/docs`). A User who follows it installs a Factory tree into their home folder
or a docs folder. The help says "run it at the product root", but the refusal is the text the User acts on,
and the code comment still claims the command needs no repo.

**Smallest fix.** When the folder holds neither `.claude/` nor `.factory-runtime/`, run tools-only and say
"this folder is not a product; the tool check passed"; inside a product, resolve the root with
`git.toplevel` (already used in `runner_commands.py`) before the skill tier. Fix the comment at `:102`.

---

## L1. A YAML comment, a quoted value, or a list form in `requires-skills` is refused as "does not name a skill"

**Severity:** low — **Real** (a hand edit to a Role skill).

- `runtime/celestia/shared/domain/rules/skill_check.py:44-47`
  `value = line.strip()[len(_REQUIRES) :].strip()` … `tuple(_need(role, item.strip()) for item in value.split(",") ...)`
- `runtime/celestia/shared/domain/rules/skill_check.py:10`
  `_NEED = re.compile(r"^(?P<name>[a-z0-9][a-z0-9-]*)(?: \(fallback (?P<fallback>[a-z0-9][a-z0-9-]*)\))?$")`

**Failing scenario.** Measured against the current rule, each of these is a `ValueError` → `CF614`:
`requires-skills: bmad-spec  # the PO skill`, `requires-skills: "bmad-spec"`, and
`requires-skills: [bmad-spec, bmad-build]`. A maintainer who adds a comment (valid YAML) is told the item
"does not name a skill and an optional (fallback <skill>)", which misdiagnoses the line and blocks a healthy
product.

**Smallest fix.** Strip an unquoted ` #` tail before splitting, accept one pair of surrounding quotes, and
refuse with a message that names the expected form ("a comma-separated list of skill names").

---

## L2. Duplicate needs are not grouped, so the refusal names the same skill twice and the count is inflated

**Severity:** low — **Real**; happens with the shipped tree when every BMAD skill is absent.

- `runtime/celestia/shared/domain/rules/skill_check.py:76-82`
  `named = _join([_need_text(need) for need in needs])`
- `runtime/celestia/shared/transports/cli/install_check.py:118-121`
  `skill_summary = skill_lines(found.needs, exists)` … `f"All {len(results)} tools and {len(skill_summary)} skills pass"`

**Failing scenario.** With no BMAD skills, `factory-po` names `bmad-correct-course` and `bmad-build`;
`factory-architect` names `bmad-correct-course`; `factory-dev`'s fallback is `bmad-build`. Measured message:

```
The product at /p is missing bmad-correct-course, bmad-correct-course,
bmad-build-auto (fallback bmad-build) and bmad-build; run `npx bmad-method@6.12.4 install` in /p, ...
```

The pass summary says "10 skills" for 9 distinct names. A User reads two missing skills where one file
fixes both.

**Smallest fix.** Deduplicate the message by resolved name (keep one line per distinct skill, naming the
roles that need it), and make the summary count distinct skills or say "needs".

---

## L3. A fallback chain longer than one is refused with a message that blames the item

**Severity:** low — **Theoretical today** (no shipped declaration chains).

- `runtime/celestia/shared/domain/rules/skill_check.py:10` (one optional fallback group)
- `runtime/celestia/shared/domain/rules/skill_check.py:97-99`
  `f"{role}: \`{_REQUIRES} {item}\` does not name a skill and an optional (fallback <skill>)"`

**Failing scenario.** `requires-skills: a (fallback b (fallback c))` is syntactically a chain the regex
cannot read; it is refused with "does not name a skill", so the author is told the wrong cause. The refusal
is safe (no silent pass), so the risk is diagnosis only.

**Smallest fix.** Detect a second `(fallback` in the item and refuse with "a fallback cannot itself name a
fallback", or parse the chain and check each link.

---

## L4. A half-copied skill with `name:` but no `description:` is counted as present

**Severity:** low — **Theoretical** (a half-copied or hand-made file; the Claude Code requirement is the
assumption).

- `runtime/celestia/shared/files/repositories/skill_file_repository.py:50`
  `return any(line.strip().startswith("name:") for line in front)`

**Failing scenario.** `bmad-build/SKILL.md` is `---\nname: bmad-build\n---\n`, copied without its
`description:`. `_declares_skill` answers True, so the check passes; a skill frontmatter without a
description does not load correctly, and the Agent then answers `Unknown skill`. The same holds for
`name:` with an empty value, which this test accepts.

**Smallest fix.** Require a non-empty `name:` and `description:` value:

```python
fields = {line.split(":", 1)[0].strip(): line.split(":", 1)[1].strip() for line in front if ":" in line}
return bool(fields.get("name")) and bool(fields.get("description"))
```

---

## L5. A repeat demo still runs BMAD's installer and never checks the skills it prints

**Severity:** low — **Real** (a repeat demo on a product that already has BMAD).

- `docs/demo/setup.sh:65-66`
  `printf '  0. Install BMAD-METHOD 6.12.4 in the product, then check the skills:\n'`
  `printf '     (cd "%s" && npx bmad-method@6.12.4 install && %s install-check)\n' "$DEMO_REPO" "$CELESTIA"`
- `docs/demo/setup.sh:56`
  `"$CELESTIA" install-check --tools-only || die ...`

**Failing scenario.** The product already holds BMAD 6.12.4. Setup prints the install step with no
condition, so a repeat demo re-runs `npx bmad-method@6.12.4 install` (re-copy or prompt), and the only gate
it runs is `--tools-only`, which cannot see a missing or stale Role declaration. The failure is then left
for `start`, which refuses with H1's message.

**Smallest fix.** Print the BMAD step only when `[ ! -d "$DEMO_REPO/_bmad" ]`, and run the full
`install-check` (after the commit and push that M1 adds) before the demo.

---

## Checked, no finding

- **`origin/staging` missing.** `SyncStagingCommand` runs before `_prepare_work_clone`; with no staging on
  the remote, `base = REMOTE_MAIN_BRANCH` and the merge creates and pushes the branch
  (`sync_staging_handler.py:201-219`). The work clone then fetches it.
- **A fetch failure.** `with_token(... fetch)` retries only `GITHUB_REJECTED` and re-raises anything else;
  `start` refuses before `_check_skills`, so no stale tree is read silently
  (`with_token.py:10-15`).
- **A skill on `main` but not `staging`.** The sync merges `main` into `staging` on every start; a conflicted
  merge refuses the start earlier with `CF609`, so the skill check never sees the split.
- **A product with no `staging` branch.** Same as above; the sync creates it from `main`.
- **`--tools-only` on a product with no skills.** `run_install_check` returns before any skill read, and the
  test `test_should_check_tools_only_when_the_installer_asks_and_the_product_has_no_skill` pins it.
- **A skill added only in the working tree.** The staging read refuses it (correct); only the message and
  the tree the User is sent to are wrong (H1).
- **A duplicate `requires-skills` line.** Only the first is read; round-1 recorded this as not real today;
  nothing in this round changes that.
- **Empty frontmatter `---\n---`.** Refused as "no readable frontmatter"; the refusal is safe and the
  message is only imprecise.

## Verification notes

- Ran `pytest runtime/celestia/apps/test_cli_app.py -k "help or cf614"` → 4 passed.
- Reproduced the home-dependent failure with `HOME=/tmp/fakehome` and a user-level `bmad-build`: the
  missing-skill test fails with `assert 0 == 3`.
- Ran the parser against comment, quoted, list, two-level fallback, empty-frontmatter and duplicate-line
  inputs; quoted/comment/list/two-level/empty all raise `ValueError`, the duplicate line keeps only the
  first.
- No product code, test or doc was edited.
