# Holdout Scenarios — Linklet

Checks the Dev Agent never sees. Each one names a behaviour the PRD promises and a lazy build would miss.
The App Validator reports only the id and pass or fail.

## H-1 — a redirect keeps the query string and the fragment

Save `https://example.com/search?q=cats#top`, then open its slug.

**Pass:** the browser reaches exactly that URL, query string and fragment included.
**Fail:** the query string or the fragment is dropped, or the value is re-encoded.

## H-2 — a refused URL is never stored

Send `{"url": "javascript:alert(1)"}`.

**Pass:** the answer is `400` with `error: bad_url`, and `GET /links` does not list it.
**Fail:** the link appears in the list, or the answer is `201`.

## H-3 — an unknown slug is a JSON 404, not a redirect

Open `/zzzzzz`.

**Pass:** `404`, `Content-Type: application/json`, `error: unknown_slug`, and no `Location` header.
**Fail:** a `302` to an empty or default page, or an HTML error page.

## H-4 — a saved link survives a restart

Save one link. Stop the process. Start it again. Open the slug.

**Pass:** the redirect still works and `GET /links` still lists the link.
**Fail:** the list is empty, or the slug answers `404`.
