# Triage — Story 8.5, round 3

Head to fix: `e950830` (N1, N2, N3 applied). The two lenses read `4b81f62`, so part of what they report is
already closed: N1's dead-end sentence and N2's error-class swallowing. What remains is one unpinned input and
four case defects.

## Fix now

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| P1 | medium | `apps/cli_app.py:339` | The CLI's pin reaches `ReadAuthStatusUseCase` with no test. `ReadAuthStatusUseCase(reader, "9.9.9")` keeps all 5,909 tests green, and on a product pinning another version a signed-in machine would answer `CF607`, so AC 1 would fail with the suite green. `FakeAuth` records its pin but the AC 1 test does not read it | Seed a product `factory.toml` pin in the local signed-in test and assert the reader was asked for that pin. Mutate the pin to prove it |
| P2 | medium | `tests/uat/testcases/TC-8.5-*.md` | Every precondition runs `grep -c "\"auth_before_runner\"\|auth_before_runner" … = 1`, but `cli_app.py` holds three such lines (`:66`, `:314`, `:346`), so the cases stop at their Given | Count the definition only: `grep -c "^def auth_before_runner" cli_app.py` or `grep -c "from celestia.shared.transports.cli.login_command import"`, and state the number that must appear. The verifier owns this edit |
| P3 | low | same cases | A cleanup line runs `celestia stop` before any `cd "$PRODUCT_ROOT"`, so it answers `CF101` and stops nothing | `cd "$PRODUCT_ROOT"` first. Verifier |
| P4 | low | `TC-8.5-02` | The precondition's SSH premise cannot fail, so it proves nothing | Assert the value the premise claims, or drop the line. Verifier |

## Deferred, with the reason

| Finding | Reason |
| --- | --- |
| `designs/01-project-structure/error-codes.md:52` lists `CF607`'s users as `celestia install-check`, installer, and now the CLI's `auth` path emits it too | A design-package row. It is a detail change, but it belongs in the epic-close correct-course batch with the other residue rather than a mid-Story design edit |
| `install-check` judges the pin by `--version` only | Pre-existing depth, own Story |
| A second `start` during an install can remove the live staging folder | Installer concurrency in `control`, own Story |

## Round rule

P1 is the one that can hide a wrong AC 1 answer; P2 is a case that cannot run. After this batch: gates, the
mutants, the verifier's re-run with the case edits, and the final diff read by the leader. No fourth lens round
for test-only and case-only changes.
