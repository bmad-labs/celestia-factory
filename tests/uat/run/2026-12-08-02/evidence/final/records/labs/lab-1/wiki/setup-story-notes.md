# Setup Story notes (lab-1)

- Story id for a quick-flow spec is in the `sessions` record: `celestia records search --record sessions --query <slug>` shows `story_id`.
- `celestia run set`, `push`, `pr open` and `turn done` all need `--request-id`.
- For `kind: setup`, keep the spec's in-review flip, Triage Log and Auto Run Result uncommitted; commit product files only.
- The plan-first commit of the spec adds an untracked spec file to the branch, so the PR carries it. Flag it in the PR body.
- Review layers return only low findings on a tiny config file; reject those that add entries the spec does not list.
