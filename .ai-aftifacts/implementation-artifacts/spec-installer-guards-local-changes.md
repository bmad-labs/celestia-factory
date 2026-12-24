---
title: 'The installer stops before it deletes local Factory changes'
type: 'feature'
created: '2026-12-24'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `npx celestia-factory install` replaces the Factory folders of a product repo. A fix that the product made to its installed runtime or skills is deleted, and the installer says nothing. Three such fixes exist in a product repo and not in the release.

**Approach:** Each install records the hash of every file it wrote. The next install compares the files with that record before it writes. When the product changed a file that the install would replace, the installer lists the files, writes nothing and exits; `--force` installs anyway. The three product fixes move into the Factory with tests: an idle shared Role worktree follows `origin/staging` at each restart, a Lab member keeps its own display name after a restart, and a live build with no spec yet writes no result.

</frozen-after-approval>

## Implementation Notes

- The User picked both parts together, so one spec holds the installer check and the three fixes.
- The record is `.factory-runtime/MANIFEST.json`: `{version, files: {path: sha256}}`. It lists every written file except `.factory-runtime/config/`, which an install never replaces.
- A file is a lost change when its hash differs from the record and also from the new release. A fix that the new release holds is therefore not listed.
- The check covers every file the install would write, and every file in a folder it removes first. A file the product added there is listed too.
- An install by 0.7.0 or older has no record. The installer then stops one time when any file differs from the new release, because it cannot tell a local change from an old release.
- The User asked in the same session that no text shows a pronoun label such as `Name (he/him)`. The seven Role skills told each Agent to write it. They now say: write the bare name, and use the pronouns only to choose the words of a sentence. The Term Set and the Lab records keep the pronouns.
- While this change was built, the product repo merged three more fixes to its installed runtime. They are here too, for the same reason: a restart fetches `origin/staging` before it moves a worktree, a dispatch into a kept worktree fetches the claim's commit so the Dev can merge a newer `staging`, and a re-dispatched Story whose files still describe the build before the claim gets no new result.
- The last fix replaces an older rule: a push that repeats a reported commit after a new claim gave a second result. Now only a new commit gives one, and the Dev skill says to push an empty commit when nothing needs a change. Three tests changed with it.
- The User approved the design edits: `CF615` in `error-codes.md`, the check in `README.md` D28 and `configuration.md`, and the moved fixes in `modules.md`.

## Review Triage Log

- high: a missing `VERSION` turned the check off while the manifest was there. Fixed, with a test.
- medium: a link to a folder crashed the check, and a link to nothing was not listed. Fixed, with tests.
- medium: `TC-1.2-02` expected the old behaviour, and no case covered the check. Fixed; `TC-1.2-04` is new.
- medium: the upgrade block in the setup guide committed after a refused install. Fixed.
- medium: `CF615` is in no catalogue. Added to `error-codes.md` and `error_codes.py` with the User's approval.
- medium: a restart moved a worktree to a stale `origin/staging`. Fixed by the product's own later fix.
- medium: no use-case test for a live Dev with no spec. Added.
- low: tool caches counted as changes. Fixed for the common names; CRLF files are not handled, because the Factory runs on macOS only.
- low: the guide said the installer lists files when an old install has no manifest. Text corrected.
- medium, deferred: a first install replaces a product file of the same path; older than this change.
- medium, deferred: a relaunch does not detach a squash-merged branch, and a crash resume does not refresh.
- medium, deferred: a live Dev that ends with no spec and no push raises no signal.
- low, rejected: the pronoun test looks for two phrases only; `CLAUSE` pins the whole rule word for word.
- low, rejected: `LABS_LOG` is one more module constant of the same kind as eight others; a shared constant is a separate refactor.
- false: the spec does not match the change. The notes record each request the User added.

## Verification

- `TC-1.2-02`, `TC-1.2-04`: PASS on the VM, run folder `tests/uat/run/2026-12-24-03/`.
- The three later product fixes and the skill text have unit tests only; no live Agent ran them here.
