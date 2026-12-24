import hashlib
import json
import logging
import os
import shutil
import stat
import tarfile
import tempfile
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.shared.domain.apis.file_permissions_api import FilePermissionsApi
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.files.repositories.factory_files import replace_file

DEPLOY_RECORD = "runtime.json"
# A copy in flight: a unique folder, so a CLI deploy and a runner deploy never share one.
STAGING_SUFFIX = ".tmp"
ARCHIVE_SUFFIX = ".tar"
# Beside the record in `registry/`. The launcher in the launchd job reads and writes them by these names.
STARTS_FILE = "runner-starts"
GOOD_FILE = "runtime-good"
RETURNED_FILE = "runtime-returned"
# A copy older than ten minutes was left by a killed process: no deploy takes that long.
STALE_COPY_SECONDS = 600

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
        keep: Iterable[str] | None = (),
    ) -> RuntimeDeploy:
        with self._checked_copy(sha, export, check) as staging:
            deployed = self._runtime_folder / sha
            self._discard(deployed)
            staging.rename(deployed)
            # Lock the tree after the rename: macOS 15 refuses to rename a read-only folder, and the
            # digest leaves the mode out, so the order changes nothing else.
            self._permissions.set_read_only(deployed, True)
            _close_folders(deployed)
            record = RuntimeDeploy(sha, tree_digest(deployed), self._clock(), deployed)
            self._record(record)
            if keep is not None:
                self._prune(record.sha, running_sha, keep)
            return record

    def try_out(self, sha: str, export: Callable[[Path], None], check: Callable[[Path], None]) -> None:
        with self._checked_copy(sha, export, check):
            pass

    @contextmanager
    def _checked_copy(
        self, sha: str, export: Callable[[Path], None], check: Callable[[Path], None]
    ) -> Iterator[Path]:
        """The tree in a staging folder, once `check` accepts it; what is left of it goes at the end."""
        self._runtime_folder.mkdir(parents=True, exist_ok=True)
        self._sweep_stale()
        # A unique folder and archive per copy: the CLI and the runner can deploy at the same time.
        staging = Path(tempfile.mkdtemp(prefix=f".{sha}.", suffix=STAGING_SUFFIX, dir=self._runtime_folder))
        archive = staging.with_name(staging.name + ARCHIVE_SUFFIX)
        try:
            export(archive)
            _extract(archive, staging)
            check(staging)
            yield staging
        finally:
            if staging.exists():
                self._discard(staging)
            archive.unlink(missing_ok=True)

    def use(self, sha: str) -> RuntimeDeploy | None:
        root = self._runtime_folder / sha
        if not root.is_dir():
            return None
        record = RuntimeDeploy(sha, tree_digest(root), self._clock(), root)
        self._record(record)
        return record

    def good(self) -> str | None:
        return self._marker(GOOD_FILE)

    def mark_good(self, sha: str) -> None:
        if self.good() != sha:
            replace_file(self._record_file.with_name(GOOD_FILE), f"{sha}\n".encode())
        self.clear_starts(sha)

    def clear_starts(self, sha: str) -> None:
        if self._marker(STARTS_FILE) == sha:
            self._record_file.with_name(STARTS_FILE).unlink(missing_ok=True)

    def returned(self) -> str | None:
        return self._marker(RETURNED_FILE)

    def give_up(self, sha: str) -> None:
        replace_file(self._record_file.with_name(RETURNED_FILE), f"{sha}\n".encode())

    def clear_returned(self) -> None:
        self._record_file.with_name(RETURNED_FILE).unlink(missing_ok=True)

    def _marker(self, name: str) -> str | None:
        """The SHA a marker file starts with, or None when the file is absent or empty."""
        try:
            words = self._record_file.with_name(name).read_text(encoding="utf-8").split()
        except FileNotFoundError:
            return None
        return words[0] if words else None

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

    def _sweep_stale(self) -> None:
        """Remove a copy or archive a killed deploy left; a copy in flight is far younger."""
        cutoff = time.time() - STALE_COPY_SECONDS
        for path in self._runtime_folder.iterdir():
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            if not path.name.startswith(".") or mtime >= cutoff:
                continue
            try:
                if path.is_dir():
                    self._discard(path)
                else:
                    path.unlink(missing_ok=True)
            except OSError as error:
                logger.warning("could not remove the stale runtime copy %s: %r", path, error)

    def _discard(self, folder: Path) -> None:
        """Remove a folder this repository made: its folders are read-only, so they open first."""
        if not folder.exists():
            return
        for directory, _, _ in os.walk(folder):
            os.chmod(directory, 0o755)
        shutil.rmtree(folder)

    def _prune(self, live: str, running: str | None, keep: Iterable[str] = ()) -> None:
        """Keep the live tree, the tree this runner started from, every tree a session still runs, and
        the one before them.

        The running tree holds the code and the `config/` schemas of the process doing the deploy, and
        launchd names it until a restart: removing it would leave the runner supervising nothing. A
        session that waits for its next idle tick still runs its own tree, so the deploy keeps it too.
        Every other old tree costs its whole copy. A tree that will not go is a warning: the deploy
        already succeeded, and the next one tries again.
        """
        # The launcher returns to the good tree when a new one does not run (AD-1).
        protected = {live, running, self.good(), *keep} - {None}
        trees = sorted(
            (
                path
                for path in self._runtime_folder.iterdir()
                if path.is_dir() and not path.name.startswith(".")
            ),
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
