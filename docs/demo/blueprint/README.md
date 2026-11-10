# What this Blueprint is

A complete, small Blueprint for the live demo of Celestia Factory. It is the whole input the PO Agent
needs: intent, PRD, architecture, technical design and holdout scenarios.

The product is **Linklet**, a URL shortener with four endpoints, on purpose. The demo shows the Factory,
not the product, so the plan must be small enough to finish in one act.

| Folder | Holds | Required by `start` |
| --- | --- | --- |
| `intent/` | problem, users, success measures, out of scope | yes |
| `prds/` | glossary, FR-n, NFR-n | yes |
| `architecture/` | shape and decisions `AD-n` | yes |
| `design/` | endpoints, bodies, data model | yes |
| `holdouts/` | the checks the Dev Agent never sees | no, but they remove the start warning |

Copy it into a product repo as `.ai-aftifacts/planning-artifacts`. `docs/demo/setup.sh` does that.
