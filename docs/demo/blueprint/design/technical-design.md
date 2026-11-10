# Technical design — Linklet HTTP API

## Endpoints

| Method | Path | Request | Success | Failure |
| --- | --- | --- | --- | --- |
| `POST` | `/links` | `{"url": "https://example.com/a"}` | `201` `{"slug","url","created_at"}` | `400` bad or missing URL |
| `GET` | `/{slug}` | — | `302` `Location: <url>` | `404` unknown slug |
| `GET` | `/links` | — | `200` `{"links":[{"slug","url","created_at"}]}` | — |
| `GET` | `/health` | — | `200` no body | — |

## Bodies

A refusal is one JSON object, always this shape:

```json
{"error": "unknown_slug", "message": "No link has that slug."}
```

| Code | `error` | When |
| --- | --- | --- |
| `400` | `bad_url` | absent, empty, or not `http`/`https` |
| `404` | `unknown_slug` | the slug is not in the store |
| `500` | `store_error` | five collisions, or SQLite refused the write |

## Data model

```sql
CREATE TABLE IF NOT EXISTS links (
  slug       TEXT PRIMARY KEY,
  url        TEXT NOT NULL,
  created_at TEXT NOT NULL   -- ISO 8601, UTC, seconds
);
```

## Rules

1. A slug is 6 characters from `a-z0-9`, made with `secrets.choice`.
2. `created_at` is `datetime.now(UTC).replace(microsecond=0).isoformat()`.
3. `GET /links` orders by `created_at` descending, then `slug` ascending, so the order is stable inside one
   second.
4. Every response carries `Content-Type: application/json` except `/health` and the redirect.
5. The handler reads `PORT` from the environment; the default is `8000`.
