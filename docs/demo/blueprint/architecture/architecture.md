# Architecture — Linklet

## Shape

One process, one store, one HTTP surface. The service is small on purpose: the demo shows the Factory, not
the product.

```
  POST /links  ─┐
  GET  /{slug} ─┼─>  http.server handler  ──>  Store (SQLite file)  ──>  links.db
  GET  /links  ─┤
  GET  /health ─┘
```

## Decisions

- **AD-1 — standard library only.** `http.server` and `sqlite3`. A framework would add a dependency and a
  build step for four endpoints. Chosen over Flask and FastAPI.
- **AD-2 — one SQLite file.** `links.db` beside the code, with a table `links(slug TEXT PRIMARY KEY, url
  TEXT NOT NULL, created_at TEXT NOT NULL)`. No migration tool: the schema is created at start when the
  table is absent.
- **AD-3 — one process, one port.** Port 8000 by default, `PORT` to change it. No worker pool. SQLite
  serialises writes; the team is small.
- **AD-4 — one module per concern.** `app.py` (entry and routing), `store.py` (SQLite), `slug.py` (slug
  creation), `test_*.py` beside each.

## Folder layout

```
linklet/
  pyproject.toml
  app.py
  store.py
  slug.py
  links.db          # created at first start, not committed
  test_app.py
  test_store.py
  test_slug.py
```

## Failure behaviour

- A refused URL never reaches the store.
- A slug collision is retried up to five times, then answers `500`.
- A store that cannot open stops the process at start, with one line on stderr.

## Testing

`pytest` from the repository root. Every handler gets a test that drives the real `http.server` on a
random free port against a temporary store, so no test needs a network or a fixed port.
