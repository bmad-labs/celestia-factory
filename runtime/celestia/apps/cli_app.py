# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///
import argparse
import functools
import json
import os
import shutil
import sys
import traceback
from collections.abc import Mapping
from pathlib import Path
from typing import NoReturn, TextIO

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
RUNTIME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME))

from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.macos_iterm_api import MacosItermApi
from celestia.shared.api.impl.macos_launchd_api import MacosLaunchdApi
from celestia.shared.api.impl.runner_rpc_api import RunnerRpcApi
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.domain.apis.iterm_api import ItermApi
from celestia.shared.domain.apis.launchd_api import LaunchdApi, LaunchdJob
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import RUNNER_START_ANSWER_TIMEOUT
from celestia.shared.transports.cli.install_check import (
    VersionProbe,
    probe_tool_version,
    run_install_check,
)
from celestia.shared.transports.cli.iterm_view import open_iterm_on_start, open_view
from celestia.shared.transports.cli.runner_commands import (
    call_runner,
    factory_home,
    plain_summary,
    product_repo,
    runner_job,
    start,
)
from celestia.utils.error_codes import ErrorCode, Status
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response


class _InputError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    """Raises on bad input, so the CLI answers with the response shape instead of argparse usage."""

    def error(self, message: str) -> NoReturn:
        raise _InputError(message)


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="celestia")
    commands = parser.add_subparsers(dest="command", required=True)
    install_check = commands.add_parser(
        "install-check",
        help="check that uv, tmux, git, gh and claude are installed at their minimum versions",
    )
    start_command = commands.add_parser("start", help="start the runner if needed, then start the Factory")
    start_command.add_argument(
        "blueprint_path", help="initiative folder with intent, PRD, architecture, design"
    )
    open_command = commands.add_parser("open", help="open the Factory view in iTerm2, one tab per Agent")
    status = commands.add_parser("status", help="what the Factory is doing, in plain words")
    commands.add_parser(
        "inbox",
        help=(
            "take the work and notices waiting for you; call it after every [factory-wake] doorbell "
            "and it prints the response object"
        ),
    )
    for command in (install_check, start_command, open_command, status):
        command.add_argument("--json", action="store_true", help="print the response object only")
    return parser


def _runner_command(
    arguments: argparse.Namespace, environment: Mapping[str, str], launchd: LaunchdApi | None
) -> Response:
    git = GitCliApi()
    repo = functools.cache(lambda: product_repo(git, Path.cwd()))
    home = factory_home(environment, repo)
    if arguments.command == "status":
        return call_runner(RunnerRpcApi(home.socket), "control.status", {})

    def job() -> LaunchdJob:
        uv = shutil.which("uv")
        if uv is None:
            raise FactoryError(
                ErrorCode.TOOL_CHECK_FAILED, "uv is missing; run `brew install uv` and start again"
            )
        return runner_job(repo(), home, RUNTIME, uv)

    launchd = launchd or MacosLaunchdApi(Path.home() / "Library" / "LaunchAgents")
    # The runner does not run in the CLI's folder, so a relative path would point elsewhere.
    blueprint_path = str(Path(arguments.blueprint_path).absolute())
    runner = RunnerRpcApi(home.socket, answer_timeout=RUNNER_START_ANSWER_TIMEOUT)
    return start(blueprint_path, runner, launchd, job)


def _with_view(response: Response, view: str) -> Response:
    return Response.ok(
        response.message, (response.data or {}) | {"summary": f"{plain_summary(response)} {view}"}
    )


def _inbox(environment: Mapping[str, str], source: TextIO) -> Response:
    """`celestia inbox`: forward the stdin JSON to `agent.inbox`, the runner acks what it returns."""
    git = GitCliApi()
    repo = functools.cache(lambda: product_repo(git, Path.cwd()))
    home = factory_home(environment, repo)
    return call_runner(RunnerRpcApi(home.socket), "agent.inbox", _params(source))


def _params(source: TextIO) -> dict:
    """The request object on stdin; `agent.inbox` takes no field, so an empty stdin or a TTY means `{}`."""
    if source.isatty():
        return {}
    text = source.read().strip()
    if not text:
        return {}
    try:
        document = json.loads(text)
    except ValueError:
        raise _InputError("The inbox input is not JSON") from None
    if not isinstance(document, dict):
        raise _InputError("The inbox input must be one JSON object")
    return document


def main(
    argv: list[str] | None = None,
    probe: VersionProbe = probe_tool_version,
    environment: Mapping[str, str] = os.environ,
    launchd: LaunchdApi | None = None,
    tmux: TmuxApi | None = None,
    iterm: ItermApi | None = None,
    config_directory: Path = RUNTIME / "config",
    source: TextIO | None = None,
) -> int:
    argv = sys.argv[1:] if argv is None else argv
    tmux = tmux or TmuxCliApi(lambda: environment.get("PATH", ""))
    iterm = iterm or MacosItermApi()
    # `celestia inbox` is read by an Agent, so every outcome, even an input error, prints the object.
    as_object = "--json" in argv or argv[:1] == ["inbox"]
    try:
        arguments = _build_parser().parse_args(argv)
        if arguments.command == "install-check":
            response, summary = run_install_check(probe)
        elif arguments.command == "open":
            response = Response.ok(ErrorCode.OK.message, {"summary": open_view(tmux, iterm)})
            summary = plain_summary(response)
        elif arguments.command == "inbox":
            response = _inbox(environment, source or sys.stdin)
            summary = json.dumps(response.to_dict())
        else:
            response = _runner_command(arguments, environment, launchd)
            if (
                arguments.command == "start"
                and response.status is Status.OK
                and open_iterm_on_start(config_directory)
            ):
                response = _with_view(response, open_view(tmux, iterm))
            summary = plain_summary(response)
    except _InputError as error:
        response = Response.failure(ErrorCode.INPUT_INVALID, str(error))
        summary = response.message
    except FactoryError as error:
        response = Response.failure(error.error_code, error.message)
        summary = response.message
    except Exception:  # noqa: BLE001 -- every CLI outcome, even a crash, uses the response shape
        # The CLI keeps no log, so the detail goes to stderr; stdout stays the response shape.
        traceback.print_exc()
        response = Response.failure(ErrorCode.UNKNOWN)
        summary = response.message
    print(json.dumps(response.to_dict()) if as_object else summary)
    return response.exit_code


if __name__ == "__main__":
    sys.exit(main())
