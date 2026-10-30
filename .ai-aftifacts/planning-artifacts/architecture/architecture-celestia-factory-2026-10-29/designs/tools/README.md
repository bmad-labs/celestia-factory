# tools — Generators and validators

Run every command from the `designs/` folder. `V` below stands for
`uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987 python`.

| Script | Reads | Writes | Run |
| --- | --- | --- | --- |
| `render_c4.py` | its own layout | `00-c4/context.svg`, `00-c4/container.svg` | `python3 tools/render_c4.py` |
| `render_records.py` | `02-factory-records/_catalog.json`, `P_*.schema.json`, envelope, `_common.schema.json` | `<kind>.schema.json`, `<kind>.examples.json`, `<kind>.md`, the README index | `python3 tools/render_records.py` |
| `check_records_negative.py` | the record schemas and catalog examples | report; exit 1 when a broken record passes | `V tools/check_records_negative.py` |
| `render_api.py` | `03-ingress-api/_api.json`, `_response.schema.json`, `_common.schema.json`, `error-codes.md` | `rpc/openrpc.json`, per method `.md`, `.schema.json`, `.examples.json`, the README index, the Role table in `agent-commands.md` | `python3 tools/render_api.py` |
| `check_api.py` | `openrpc.json`, exchange schemas, `vendor/` meta-schemas | report; exit 1 on any problem | `V tools/check_api.py` |
| `check_gh.py` | `04-egress-api/github.md` (every `gh …` code span), the installed `gh` | report; exit 1 on an unknown subcommand or flag | `python3 tools/check_gh.py [doc.md]` |
| `check_settings.py` | `05-claude-code-integration/settings/*.settings.json`, `vendor/claude-code-settings.meta.json` | report; exit 1 on a schema or Factory-rule problem | `uv run --with jsonschema python tools/check_settings.py [file ...]` |
| `check_hooks_negative.py` | `hook-io.schema.json`, `hook-io.examples.json` | report; exit 1 when a broken hook answer passes | `V tools/check_hooks_negative.py` |
| `check_data.py` | `06-data-modeling/*.example.{json,toml,yaml}` and their schemas | report; exit 1 on an invalid example or a broken copy that passes | `uv run --with jsonschema --with referencing --with rfc3339-validator --with ruamel.yaml python tools/check_data.py` |
| `check_states.py` | canon state tables, `06-data-modeling/*-states.puml` | edge diff; exit 1 on any difference | `python3 tools/check_states.py` |
| `render_pipeline.py` | its `STEPS` table | `09-story-pipeline/pipeline.svg` | `python3 tools/render_pipeline.py 09-story-pipeline/pipeline.svg` |
| `validate_json.py` (skill `scripts/`) | every `*.schema.json` under the root | report; exit 1 on failure | `V <skill>/scripts/validate_json.py <folder> .` |

## Check the whole package

```sh
python3 tools/render_c4.py
python3 tools/render_records.py
python3 tools/render_api.py
for d in 02-factory-records 03-ingress-api 05-claude-code-integration 06-data-modeling; do V <skill>/scripts/validate_json.py $d .; done
V tools/check_records_negative.py
V tools/check_api.py
python3 tools/check_gh.py
V tools/check_settings.py
V tools/check_hooks_negative.py
uv run --with jsonschema --with referencing --with rfc3339-validator --with ruamel.yaml python tools/check_data.py
python3 tools/check_states.py
(cd 06-data-modeling && for f in *.puml; do plantuml -tsvg -failfast2 "$f"; done)
for f in 00-c4/*.svg 09-story-pipeline/*.svg; do xmllint --noout "$f"; done
```

Folders `07` – `09` add their own lines when they are built. `vendor/` holds the OpenRPC meta-schemas ([`vendor/README.md`](vendor/README.md)).
