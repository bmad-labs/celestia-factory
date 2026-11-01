import json

from celestia.shared.files.repositories import schema_files
from celestia.shared.files.repositories.schema_files import bundled_schema


def test_should_keep_the_root_definitions_when_the_schema_links_another_file(tmp_path, monkeypatch):
    # Arrange
    root = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "properties": {
            "mine": {"$ref": "#/$defs/mine"},
            "other": {"$ref": "common.schema.json#/$defs/other"},
        },
        "$defs": {"mine": {"type": "string"}},
    }
    common = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$defs": {"other": {"type": "integer"}},
    }
    (tmp_path / "root.schema.json").write_text(json.dumps(root), encoding="utf-8")
    (tmp_path / "common.schema.json").write_text(json.dumps(common), encoding="utf-8")
    monkeypatch.setattr(schema_files, "SCHEMAS", tmp_path)
    target = bundled_schema

    # Act
    schema = target("root.schema.json")

    # Assert
    assert set(schema["$defs"]) == {"mine", "common.schema.json"}
    assert schema["$defs"]["mine"] == {"type": "string"}
    assert schema["$defs"]["common.schema.json"]["$defs"]["other"] == {"type": "integer"}
