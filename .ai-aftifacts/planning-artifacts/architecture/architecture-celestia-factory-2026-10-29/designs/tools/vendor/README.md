# vendor — copies of public meta-schemas

Used only by the checkers in `../` to validate protocol and settings files offline. Data, never code. Fetched
2026-10-30.

| File | Source | Used by |
| --- | --- | --- |
| `openrpc-meta.meta.json` | https://raw.githubusercontent.com/open-rpc/meta-schema/master/schema.json | `check_api.py` |
| `json-schema-tools-meta.meta.json` | https://raw.githubusercontent.com/json-schema-tools/meta-schema/master/src/schema.json (referenced by the OpenRPC meta-schema) | `check_api.py` |
| `claude-code-settings.meta.json` | https://json.schemastore.org/claude-code-settings.json (SchemaStore) | `check_settings.py` |

Files end in `.meta.json`, not `.schema.json`, so the package validators do not load them as design schemas.

The OpenRPC `master` meta-schema holds a build placeholder in `properties.openrpc.enum`. `check_api.py` replaces that one
entry with the pattern `^1\.[0-9]+\.[0-9]+$` before it validates; the rest of the meta-schema is used as is.
