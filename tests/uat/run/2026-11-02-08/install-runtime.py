"""Install the checkout's runtime as a deploy of the guest's installed Factory home.

TC-3.8-01 names the installed `$FACTORY_HOME/bin/celestia-hook`, and that shim points at the deployed
tree. The guest's deploy predates Story 3.8, so this installs the current tree the way
`DeployRuntimeUseCase` does (archive, check the config, lock, record, reinstate the shims) and prints the
old and the new SHA so `restore-runtime.py` can put the old one back.
"""

import json
import shutil
import sys
import tarfile
from pathlib import Path

PROJECT = Path("/Users/admin/celestia-factory")
HOME = Path("/Users/admin/.celestia/bmad-labs-celestia-factory-test")
sys.path.insert(0, str(PROJECT / "runtime"))

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.posix_file_permissions_api import PosixFilePermissionsApi
from celestia.shared.config.toml_config_repository import TomlConfigRepository
from celestia.shared.files.repositories.file_runtime_repository import (
    FileRuntimeRepository,
    tree_digest,
)
from celestia.shared.files.repositories.file_runtime_shims_repository import (
    FileRuntimeShimsRepository,
)

SOURCE = PROJECT / "runtime"


def export(archive: Path) -> None:
    """The checkout's package, and the deployed home's own `config/`, `settings/` and `VERSION`.

    The checkout's `runtime/config/factory.toml` is the template with the required keys empty; the
    installed home holds the filled one a deploy is checked against.
    """
    old_root = HOME / "runtime" / json.loads((HOME / "registry/runtime.json").read_text())["sha"]
    with tarfile.open(archive, mode="w") as tar:
        for entry in sorted(SOURCE.iterdir()):
            if entry.name in {"__pycache__", "config", "settings", "VERSION"}:
                continue
            tar.add(entry, arcname=entry.name, filter=_skip_cache)
        for name in ("config", "settings", "VERSION"):
            tar.add(old_root / name, arcname=name, filter=_skip_cache)


def _skip_cache(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
    return None if "__pycache__" in Path(info.name).parts else info


def main() -> int:
    old = json.loads((HOME / "registry/runtime.json").read_text(encoding="utf-8"))["sha"]
    repository = FileRuntimeRepository(
        HOME / "runtime", HOME / "registry/runtime.json", PosixFilePermissionsApi()
    )
    shims = FileRuntimeShimsRepository(HOME / "bin", HOME.parent / "bin", shutil.which("uv"))
    sha = tree_digest(SOURCE)
    deploy = repository.install(
        sha,
        export,
        lambda folder: TomlConfigRepository(folder / "config", JsonschemaValidator()).load(),
    )
    shims.install(deploy.root)
    (Path(__file__).resolve().parent / "evidence/installed-runtime.txt").write_text(
        f"old {old}\nnew {sha}\ndigest {deploy.digest}\n", encoding="utf-8"
    )
    print(f"old {old}\nnew {sha}\ndigest {deploy.digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
