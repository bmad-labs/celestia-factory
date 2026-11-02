"""Put the guest's installed Factory home back on the deploy it ran before the run."""

import json
import os
import shutil
import sys
from pathlib import Path

PROJECT = Path("/Users/admin/celestia-factory")
HOME = Path("/Users/admin/.celestia/bmad-labs-celestia-factory-test")
sys.path.insert(0, str(PROJECT / "runtime"))

from celestia.shared.files.repositories.file_runtime_shims_repository import (
    FileRuntimeShimsRepository,
)

OLD = "8eda3c9c8e02b400a87e7a0304b2f5942f682408"


def main() -> int:
    old = sys.argv[1] if len(sys.argv) > 1 else OLD
    record = HOME / "registry/runtime.json"
    document = json.loads(record.read_text(encoding="utf-8"))
    root = HOME / "runtime" / old
    document.update({"sha": old, "digest": tree_digest_of(root), "deployed_at": "2026-11-02T01:57:25Z"})
    record.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    for path in (HOME / "runtime").iterdir():
        if path.is_dir() and path.name != old:
            for directory, _, _ in os.walk(path):
                os.chmod(directory, 0o755)
            shutil.rmtree(path)
    shims = FileRuntimeShimsRepository(HOME / "bin", HOME.parent / "bin", shutil.which("uv"))
    shims.install(root)
    print(f"restored {old}")
    return 0


def tree_digest_of(root: Path) -> str:
    from celestia.shared.files.repositories.file_runtime_repository import tree_digest

    return tree_digest(root)


if __name__ == "__main__":
    sys.exit(main())
