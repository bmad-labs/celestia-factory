# Intent — Linklet

## Problem

A small team shares links in chat and loses them. The same article is pasted three times, and nobody can
find last month's link. A hosted shortener is the usual answer, and it brings an account, a tracker and a
vendor the team does not want.

## What we want

A small service the team runs itself. One command starts it. A link is stored, given a short slug, and
served back. Nothing else is tracked.

## Users

- **The sharer**: saves a link and gets a slug in one call.
- **The reader**: opens the slug and reaches the page.
- **The operator**: runs the service and reads the list of links.

## Success looks like

- **SM-1**: a saved link is reachable through its slug in under one second, on the operator's machine.
- **SM-2**: every saved link appears in the list with its creation time.
- **SM-3**: the service starts and stops with one command and no manual step.
- **SM-4**: no link is lost when the service restarts.

## Out of scope

- Accounts, logins and per-user link lists.
- Click counts, referrers and any analytics.
- Custom slugs chosen by the sharer.
- Link expiry.
- A web page or a browser form. The service is an HTTP API.

## Constraints

- Python 3.14, standard library only. No web framework.
- SQLite on disk. One file, no server.
- macOS is enough for the first version.
