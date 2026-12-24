import io
import json
import logging
import os
import shutil
import stat
import tarfile
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.shared.api.impl.posix_file_permissions_api import PosixFilePermissionsApi
from celestia.shared.files.repositories.file_runtime_repository import FileRuntimeRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SHA = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"
SECOND = "1" * 40
THIRD = "2" * 40
FILES = {"celestia/apps/cli_app.py": "print('cli')\n", "config/factory.toml": "key = 1\n"}


def _archive(path, files=None):
    """The tar `git archive` writes: every file under the tree, no folder entry of its own."""
    with tarfile.open(path, mode="w") as tar:
        for name, text in (files or FILES).items():
            content = text.encode("utf-8")
            info = tarfile.TarInfo(name)
            info.size = len(content)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(content))


def _repository(tmp_path, now=lambda: NOW):
    return FileRuntimeRepository(
        tmp_path / "runtime", tmp_path / "registry" / "runtime.json", PosixFilePermissionsApi(), now
    )


def _write_archive(tmp_path, files=None):
    def export(path):
        _archive(path, files)

    return export


def test_should_copy_the_tree_read_only_and_record_its_sha_and_digest_when_it_installs(tmp_path):
    # Arrange
    target = _repository(tmp_path)

    # Act
    deployed = target.install(SHA, _write_archive(tmp_path), lambda folder: None)

    # Assert
    assert (deployed.sha, deployed.root) == (SHA, tmp_path / "runtime" / SHA)
    assert sorted(path.as_posix() for path in deployed.root.rglob("*") if path.is_file()) == [
        (tmp_path / "runtime" / SHA / "celestia/apps/cli_app.py").as_posix(),
        (tmp_path / "runtime" / SHA / "config/factory.toml").as_posix(),
    ]
    for path in deployed.root.rglob("*"):
        assert not path.lstat().st_mode & 0o222, f"{path} kept a write bit"
    assert json.loads((tmp_path / "registry/runtime.json").read_text()) == {
        "sha": SHA,
        "digest": deployed.digest,
        "deployed_at": "2026-11-02T09:00:00Z",
    }
    assert target.deployed() == deployed
    assert target.digest(SHA) == deployed.digest


def test_should_refuse_the_copy_and_keep_the_previous_deploy_when_the_check_raises(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    first = target.install(SHA, _write_archive(tmp_path), lambda folder: None)

    def refuse(folder):
        raise FactoryError(ErrorCode.CONFIG_INVALID, "config/factory.toml: key is missing")

    # Act
    act = lambda: target.install("f" * 40, _write_archive(tmp_path), refuse)

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert target.deployed() == first
    assert not (tmp_path / "runtime" / ("f" * 40)).exists()
    assert [path.name for path in (tmp_path / "runtime").iterdir()] == [SHA]


def test_should_replace_the_tree_when_the_same_sha_installs_again(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    first = target.install(SHA, _write_archive(tmp_path), lambda folder: None)
    os.chmod(first.root, 0o755)
    (first.root / "config/factory.toml").chmod(0o644)
    (first.root / "config/factory.toml").write_text("key = 2\n")

    # Act
    second = target.install(SHA, _write_archive(tmp_path), lambda folder: None)

    # Assert
    assert second.digest == first.digest
    assert (second.root / "config/factory.toml").read_text() == "key = 1\n"
    assert stat.S_IMODE((second.root / "config/factory.toml").stat().st_mode) == 0o444


def test_should_answer_no_deploy_when_the_record_is_missing_or_does_not_read(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    (tmp_path / "registry").mkdir()

    # Act
    missing = target.deployed()
    (tmp_path / "registry/runtime.json").write_text("[]")
    unreadable = target.deployed()

    # Assert
    assert (missing, unreadable) == (None, None)


def test_should_answer_no_digest_when_the_tree_of_the_record_is_gone(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    deployed = target.install(SHA, _write_archive(tmp_path), lambda folder: None)
    os.chmod(deployed.root, 0o755)
    (deployed.root / "config").chmod(0o755)

    # Act
    act = lambda: _remove(deployed.root)

    # Assert
    act()
    assert target.digest(SHA) is None


def test_should_keep_the_tree_a_session_still_runs_when_another_deploys(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    session_tree = target.install(SHA, _write_archive(tmp_path), lambda folder: None)
    target.install(SECOND, _write_archive(tmp_path), lambda folder: None, keep=(SHA,))
    target.install(THIRD, _write_archive(tmp_path), lambda folder: None, keep=(SHA,))

    # Act
    fourth = target.install("3" * 40, _write_archive(tmp_path), lambda folder: None, keep=(SHA,))

    # Assert
    assert session_tree.root.is_dir()
    assert fourth.root.is_dir()


def test_should_keep_every_tree_when_the_registry_did_not_read(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    first = target.install(SHA, _write_archive(tmp_path), lambda folder: None)
    second = target.install(SECOND, _write_archive(tmp_path), lambda folder: None)

    # Act
    third = target.install(THIRD, _write_archive(tmp_path), lambda folder: None, keep=None)

    # Assert
    assert (first.root.is_dir(), second.root.is_dir(), third.root.is_dir()) == (True, True, True)


def test_should_remove_a_stale_hidden_copy_a_killed_deploy_left(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    (tmp_path / "runtime").mkdir()
    stale = tmp_path / "runtime" / f".{SHA}.dead.tmp"
    stale.mkdir()
    (stale / "celestia").mkdir()
    (stale / "celestia" / "cli_app.py").write_text("stale")
    archive = tmp_path / "runtime" / f".{SHA}.dead.tmp.tar"
    archive.write_text("stale")
    old = time.time() - 3600
    os.utime(stale, (old, old))
    os.utime(archive, (old, old))

    # Act
    target.install(SHA, _write_archive(tmp_path), lambda folder: None)

    # Assert
    assert not stale.exists()
    assert not archive.exists()


def test_should_keep_a_fresh_hidden_copy_of_a_deploy_in_flight(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    (tmp_path / "runtime").mkdir()
    fresh = tmp_path / "runtime" / f".{SHA}.live.tmp"
    fresh.mkdir()

    # Act
    target.install(SHA, _write_archive(tmp_path), lambda folder: None)

    # Assert
    assert fresh.is_dir()


def test_should_use_a_separate_staging_folder_and_archive_when_two_installs_run(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    archives = []

    def export(path):
        archives.append(path)
        _archive(path)

    # Act
    first = target.install(SHA, export, lambda folder: None)
    second = target.install(SECOND, export, lambda folder: None)

    # Assert
    assert len(set(archives)) == 2
    assert (first.root.is_dir(), second.root.is_dir()) == (True, True)


def test_should_keep_the_live_tree_and_the_one_before_it_when_another_deploys(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    target.install(SHA, _write_archive(tmp_path), lambda folder: None)
    second = target.install(SECOND, _write_archive(tmp_path), lambda folder: None)

    # Act
    third = target.install(THIRD, _write_archive(tmp_path), lambda folder: None)

    # Assert
    assert sorted(path.name for path in (tmp_path / "runtime").iterdir()) == sorted([second.sha, third.sha])
    assert third.root.is_dir()
    assert target.deployed() == third


def test_should_keep_the_live_tree_and_log_a_warning_when_an_old_tree_will_not_go(
    tmp_path, monkeypatch, caplog
):
    # Arrange
    target = _repository(tmp_path)
    first = target.install(SHA, _write_archive(tmp_path), lambda folder: None)
    target.install(SECOND, _write_archive(tmp_path), lambda folder: None)
    real_rmtree = shutil.rmtree

    def refuse(folder, *arguments, **options):
        if Path(folder) == first.root:
            raise OSError("the folder is busy")
        return real_rmtree(folder, *arguments, **options)

    monkeypatch.setattr(shutil, "rmtree", refuse)

    # Act
    with caplog.at_level(logging.WARNING):
        third = target.install(THIRD, _write_archive(tmp_path), lambda folder: None)

    # Assert
    assert third.root.is_dir()
    assert first.root.is_dir()
    assert "could not remove the runtime tree" in caplog.text


def _remove(folder):
    """Remove a read-only tree the way the runner would, folder by folder."""
    for directory, _, _ in os.walk(folder):
        os.chmod(directory, 0o755)
    shutil.rmtree(folder)


def test_should_keep_the_tree_the_runner_runs_from_when_an_older_one_would_go(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    running = target.install(SHA, _write_archive(tmp_path), lambda folder: None)
    second = target.install(SECOND, _write_archive(tmp_path), lambda folder: None, running.sha)
    target.install(THIRD, _write_archive(tmp_path), lambda folder: None, running.sha)

    # Act
    fourth = target.install("3" * 40, _write_archive(tmp_path), lambda folder: None, running.sha)

    # Assert
    assert running.root.is_dir()
    assert fourth.root.is_dir()
    # The live tree, the tree this runner runs from, and one tree to fall back to.
    assert sorted(path.name for path in (tmp_path / "runtime").iterdir()) == sorted(
        [running.sha, THIRD, fourth.sha]
    )
    assert not second.root.exists()


def test_should_check_a_copy_and_leave_nothing_when_a_tree_is_tried_out(tmp_path):
    # Arrange
    archive = _write_archive(tmp_path)
    target, seen = _repository(tmp_path), []

    # Act
    target.try_out(SHA, archive, lambda folder: seen.append(folder.is_dir()))

    # Assert
    assert seen == [True]
    assert target.deployed() is None
    assert [path.name for path in tmp_path.rglob(f"*{SHA}*")] == []


def test_should_keep_and_reuse_the_good_tree_when_newer_ones_deploy(tmp_path):
    # Arrange
    archive = _write_archive(tmp_path)
    target = _repository(tmp_path)
    shas = [letter * 40 for letter in "abcd"]

    # Act
    for sha in shas:
        target.install(sha, archive, lambda folder: None)
        if sha == shas[0]:
            target.mark_good(sha)
    reused = target.use(shas[0])

    # Assert
    assert (target.good(), reused.sha, target.deployed().sha) == (shas[0], shas[0], shas[0])
    assert reused.digest == target.digest(shas[0])
    assert target.use("0" * 40) is None


def test_should_forget_only_its_own_starts_when_a_runner_completes_a_loop(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    target.mark_good("a" * 40)
    starts = next(tmp_path.rglob("runtime-good")).with_name("runner-starts")
    starts.write_text(f"{'b' * 40} 3\n")

    # Act
    target.mark_good("a" * 40)
    kept = starts.exists()
    target.mark_good("b" * 40)

    # Assert
    assert (kept, starts.exists()) == (True, False)
