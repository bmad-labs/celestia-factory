import logging
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from celestia.shared.domain.constants.timings import CLAUDE_VERSION_TIMEOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

NPM_PACKAGE = "@anthropic-ai/claude-code"
# npm writes the binary here inside a prefix; the Factory path is `<prefix>/claude` (AD-22).
NPM_BINARY = ("bin", "claude")
# A first install downloads about 273 MB; npm itself answered in 6 s on 2026-11-01.
INSTALL_TIMEOUT_SECONDS = 900

type Run = Callable[..., subprocess.CompletedProcess[str]]


class NpmClaudeInstallApi:
    """Installs one pinned Claude Code into its own folder under `tools`, apart from the User's install.

    The source is npm, the documented per-version installer, and the official page asks for exactly this
    layout: "install each new version next to the old ones and move users to it", because an in-place
    upgrade deletes the binary a running session reads (https://code.claude.com/docs/en/setup).
    """

    def __init__(self, tools: Path, run: Run = subprocess.run) -> None:
        self._tools = tools
        self._run = run

    def binary(self, pin: str) -> str:
        return str(self._tools / pin / "claude")

    def installed(self, pin: str) -> bool:
        """A real file of the Factory's own that answers the pin; a symlink to any other install is not."""
        binary = self._tools / pin / "claude"
        if binary.is_symlink() or not binary.is_file():
            return False
        return self._version(binary) == pin

    def install(self, pin: str) -> str:
        """Install `pin` into `.<pin>.tmp`, link the real binary, then rename the folder into place.

        The rename is the only step that touches `tools/<pin>/`, so a failed install never leaves a
        folder that later looks installed.
        """
        staging = self._tools / f".{pin}.tmp"
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True)
        try:
            self._npm_install(pin, staging)
            self._place_binary(staging)
            if self._version(staging / "claude") != pin:
                raise FactoryError(
                    ErrorCode.CLAUDE_VERSION_MISMATCH,
                    f"the install in {staging} does not answer {pin}; the pinned Claude Code did not install",
                )
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        target = self._tools / pin
        shutil.rmtree(target, ignore_errors=True)
        os.replace(staging, target)
        logger.info("installed Claude Code %s at %s", pin, self.binary(pin))
        return self.binary(pin)

    def prune(self, pin: str) -> None:
        """Keep `pin` and the version installed before it; every other folder costs about 273 MB (AD-22).

        The one before stays because a session that started under it may still read its binary. A
        folder that will not go is a warning: the pin already installed and passed its smoke test.
        """
        folders = sorted(
            (path for path in self._tools.iterdir() if path.is_dir() and not path.name.startswith(".")),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        for folder in [path for path in folders if path.name != pin][1:]:
            try:
                shutil.rmtree(folder)
            except OSError as error:
                logger.warning("could not remove the Claude Code install %s: %r", folder, error)

    def _npm_install(self, pin: str, prefix: Path) -> None:
        try:
            completed = self._run(
                ["npm", "install", "-g", "--prefix", str(prefix), f"{NPM_PACKAGE}@{pin}"],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=INSTALL_TIMEOUT_SECONDS,
                check=False,
            )
        except OSError, subprocess.TimeoutExpired:
            raise FactoryError(
                ErrorCode.CLAUDE_VERSION_MISMATCH,
                f"npm did not install Claude Code {pin}; is npm on PATH?",
            ) from None
        if completed.returncode != 0:
            raise FactoryError(
                ErrorCode.CLAUDE_VERSION_MISMATCH,
                f"npm did not install Claude Code {pin}: {completed.stderr.strip() or completed.returncode}",
            )

    def _place_binary(self, staging: Path) -> None:
        """`<prefix>/claude` is a real file: a hardlink of npm's binary, or a copy where linking fails.

        The npm binary is self-contained (273 MB on 2.1.308), so a hardlink costs no second copy and the
        Factory path is a file, not a link to another install.
        """
        source = staging.joinpath(*NPM_BINARY)
        if source.is_symlink():
            source = source.resolve()
        if not source.is_file():
            raise FactoryError(
                ErrorCode.CLAUDE_VERSION_MISMATCH,
                f"npm installed no claude binary in {staging}; check that npm allows optional dependencies",
            )
        target = staging / "claude"
        try:
            os.link(source, target)
        except OSError:
            shutil.copy2(source, target)

    def _version(self, binary: Path) -> str | None:
        """The first word of `claude --version`, which prints `2.1.308 (Claude Code)`."""
        try:
            completed = self._run(
                [str(binary), "--version"],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=CLAUDE_VERSION_TIMEOUT.total_seconds(),
                check=False,
            )
        except OSError, subprocess.TimeoutExpired:
            return None
        words = completed.stdout.split()
        return words[0] if completed.returncode == 0 and words else None
