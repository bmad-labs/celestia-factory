import hashlib
import json
import logging
import os
import shutil
import stat
import tarfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.shared.domain.apis.file_permissions_api import FilePermissionsApi
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.files.repositories.factory_files import replace_file

DEPLOY_RECORD = "runtime.json"
# A copy in flight: a runner killed mid-deploy leaves it, and the next deploy replaces it.
STAGING_SUFFIX = ".tmp"
ARCHIVE_NAME = "runtime.tar"

logger = logging.getLogger(__name__)


class FileRuntimeRepository:
    """`runtime/<sha>/` deploys and `registry/runtime.json`, the record of the one sessions may run (AD-9).

    A copy is extracted outside the deploy folder, loses the write bit of every file and folder, passes the
    `check` of its `config/`, and only then is renamed into place and recorded with its digest. So a deploy
    that fails at any step leaves the previous SHA and its record exactly as they were.
    """

    def __init__(
        self,
        runtime_folder: Path,
        record_file: Path,
        permissions: FilePermissionsApi,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._runtime_folder = runtime_folder
        self._record_file = record_file
        self._permissions = permissions
        self._clock: Callable[[], datetime] = now

    def deployed(self) -> RuntimeDeploy | None:
        try:
            document = json.loads(self._record_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            logger.warning("skipped %s, it does not read: %r", self._record_file, error)
            return None
        return _deploy(document, self._runtime_folder)

    def install(
        self,
        sha: str,
        export: Callable[[Path], None],
        check: Callable[[Path], None],
        running_sha: str | None = None,
    ) -> RuntimeDeploy:
        staging = self._runtime_folder / f".{sha}{STAGING_SUFFIX}"
        archive = self._runtime_folder / ARCHIVE_NAME
        try:
            self._runtime_folder.mkdir(parents=True, exist_ok=True)
            export(archive)
            self._discard(staging)
            staging.mkdir()
            _extract(archive, staging)
            check(staging)
            deployed = self._runtime_folder / sha
            self._discard(deployed)
            staging.rename(deployed)
            # Lock the tree after the rename: macOS 15 refuses to rename a read-only folder, and the
            # digest leaves the mode out, so the order changes nothing else.
            self._permissions.set_read_only(deployed, True)
            _close_folders(deployed)
            record = RuntimeDeploy(sha, tree_digest(deployed), self._clock(), deployed)
            self._record(record)
            self._prune(record.sha, running_sha)
            return record
        finally:
            self._discard(staging)
            archive.unlink(missing_ok=True)

    def digest(self, sha: str) -> str | None:
        root = self._runtime_folder / sha
        return tree_digest(root) if root.is_dir() else None

    def _record(self, deployed: RuntimeDeploy) -> None:
        document = {
            "sha": deployed.sha,
            "digest": deployed.digest,
            "deployed_at": deployed.deployed_at.astimezone(UTC)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z"),
        }
        replace_file(self._record_file, (json.dumps(document, indent=2) + "\n").encode("utf-8"))

    def _discard(self, folder: Path) -> None:
        """Remove a folder this repository made: its folders are read-only, so they open first."""
        if not folder.exists():
            return
        for directory, _, _ in os.walk(folder):
            os.chmod(directory, 0o755)
        shutil.rmtree(folder)

    def _prune(self, live: str, running: str | None) -> None:
        """Keep the live tree, the tree this runner started from, and the one before them.

        The running tree holds the code and the `config/` schemas of the process doing the deploy, and
        launchd names it until a restart: removing it would leave the runner supervising nothing. Every
        other old tree costs its whole copy. A tree that will not go is a warning: the deploy already
        succeeded, and the next one tries again.
        """
        protected = {live, running} - {None}
        trees = sorted(
            (path for path in self._runtime_folder.iterdir() if path.is_dir()),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        for folder in [path for path in trees if path.name not in protected][1:]:
            try:
                self._discard(folder)
            except OSError as error:
                logger.warning("could not remove the runtime tree %s: %r", folder, error)


def tree_digest(root: Path) -> str:
    """One SHA-256 over every file of the tree: its path and its content, in path order.

    The mode is left out: the deploy clears every write bit itself, and a session that added or edited a
    file is what this digest finds.
    """
    hasher = hashlib.sha256()
    for path in sorted(
        (path for path in root.rglob("*") if path.is_file()), key=lambda path: path.as_posix()
    ):
        hasher.update(path.relative_to(root).as_posix().encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(hashlib.sha256(path.read_bytes()).digest())
    return hasher.hexdigest()


def _extract(archive: Path, folder: Path) -> None:
    """Unpack the tree the runner itself asked git for; `data` refuses paths and links that escape it."""
    with tarfile.open(archive, mode="r:") as tar:
        tar.extractall(folder, filter="data")


def _close_folders(folder: Path) -> None:
    """A folder that keeps its write bit lets Python write `__pycache__` into the deploy, which a session
    shares: the copy would then disagree with its SHA on every loop."""
    for directory, _, _ in os.walk(folder, topdown=False):
        mode = stat.S_IMODE(Path(directory).stat().st_mode)
        Path(directory).chmod(mode & ~stat.S_IWUSR & ~stat.S_IWGRP & ~stat.S_IWOTH)


def _deploy(document: Any, runtime_folder: Path) -> RuntimeDeploy | None:
    if not isinstance(document, dict):
        return None
    sha, digest_value, deployed_at = document.get("sha"), document.get("digest"), document.get("deployed_at")
    if not all(isinstance(value, str) and value for value in (sha, digest_value, deployed_at)):
        return None
    try:
        moment = datetime.fromisoformat(deployed_at)
    except ValueError:
        return None
    return RuntimeDeploy(sha, digest_value, moment, runtime_folder / sha)
