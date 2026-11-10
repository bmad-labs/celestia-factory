# PRD — Linklet

## 1. Glossary

| Term | Meaning |
| --- | --- |
| **Link** | One saved URL, its slug and its creation time. |
| **Slug** | The short name that stands for a link, such as `k3f9xq`. |
| **Redirect** | The answer that sends the reader to the saved URL. |
| **Store** | The SQLite file that holds every link. |

## 2. Functional requirements

- **FR-1**: The service saves a URL and answers with the new link: its slug, the URL and the creation time.
- **FR-2**: The service serves a slug as a redirect to its URL.
- **FR-3**: An unknown slug answers `404` with a short JSON body. It never answers a redirect to an empty
  page.
- **FR-4**: The service lists every link, newest first, with slug, URL and creation time.
- **FR-5**: A URL that is not `http` or `https` is refused with `400` and a short JSON body. The service
  never stores it.
- **FR-6**: A saved link survives a restart of the service.
- **FR-7**: The service answers a health call with `200` and no body content.

## 3. Non-functional requirements

- **NFR-1**: Python 3.14 and the standard library only. No web framework, no ORM.
- **NFR-2**: The whole service runs with `uv run --no-project app.py` from the repository root.
- **NFR-3**: Every requirement above has an automated test that runs with `pytest`.
- **NFR-4**: A slug is 6 characters from `a-z0-9` and is unique.

## 4. Out of scope

The same list as the intent: no accounts, no analytics, no custom slugs, no expiry, no web page.

## 5. Success measures

SM-1 to SM-4 from the intent. Each release reports which of them it met.
