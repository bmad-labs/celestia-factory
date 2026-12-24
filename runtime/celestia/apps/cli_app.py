# /// script
# requires-python = ">=3.14"
# dependencies = ["jsonschema==4.26.0"]
# ///
import argparse
import functools
import json
import os
import shutil
import sys
import tarfile
import traceback
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import NoReturn, TextIO

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
RUNTIME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME))

from celestia.modules.auth.usecases.read_auth_status_usecase import ReadAuthStatusUseCase
from celestia.modules.auth.usecases.wait_for_login_code_usecase import WaitForLoginCodeUseCase
from celestia.modules.control.usecases.deploy_runtime_usecase import DeployRuntimeUseCase
from celestia.shared.api.impl.app_token_on_first_use import AppTokenOnFirstUse
from celestia.shared.api.impl.claude_auth_api import ClaudeAuthProcessApi
from celestia.shared.api.impl.claude_smoke_process_api import ClaudeSmokeProcessApi
from celestia.shared.api.impl.claude_smoke_test_api import ClaudeSmokeTestApi
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.github_app_token_api import GitHubAppTokenApi
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.macos_clipboard_api import MacosClipboardApi
from celestia.shared.api.impl.macos_iterm_api import MacosItermApi
from celestia.shared.api.impl.macos_keychain_api import MacosKeychainApi
from celestia.shared.api.impl.macos_launchd_api import MacosLaunchdApi
from celestia.shared.api.impl.npm_claude_install_api import NpmClaudeInstallApi
from celestia.shared.api.impl.posix_file_permissions_api import PosixFilePermissionsApi
from celestia.shared.api.impl.runner_rpc_api import RUNNER_NOT_RUNNING, RunnerRpcApi
from celestia.shared.api.impl.runtime_start_check import RuntimeStartCheck
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.config.toml_config_repository import TomlConfigRepository
from celestia.shared.domain.apis.claude_auth_api import ClaudeAuthApi
from celestia.shared.domain.apis.clipboard_api import ClipboardApi
from celestia.shared.domain.apis.iterm_api import ItermApi
from celestia.shared.domain.apis.launchd_api import LaunchdApi, LaunchdJob
from celestia.shared.domain.apis.smoke_test_api import SmokeTestApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import (
    RUNNER_START_ANSWER_TIMEOUT,
    STOP_POLL_ANSWER_TIMEOUT,
)
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.enums.login_state import LoginState
from celestia.shared.domain.rules.agent_commands import AgentCommand, command_at
from celestia.shared.domain.types.factory_home import FactoryHome, claude_tools
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.files.repositories.file_runtime_repository import FileRuntimeRepository, tree_digest
from celestia.shared.files.repositories.file_runtime_shims_repository import FileRuntimeShimsRepository
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.json_stop_repository import JsonStopRepository
from celestia.shared.files.repositories.skill_file_repository import FileSkillRepository
from celestia.shared.files.repositories.user_claude_settings_repository import (
    UserClaudeSettingsRepository,
)
from celestia.shared.transports.cli.agent_command import (
    InputError,
    help_text,
    object_on_stdin,
    params_from,
    wants_help,
)
from celestia.shared.transports.cli.claude_pin import pin_of
from celestia.shared.transports.cli.install_check import (
    VersionProbe,
    check_claude_install,
    claude_requirement,
    probe_tool_version,
    run_install_check,
)
from celestia.shared.transports.cli.iterm_view import ViewAnswer, open_iterm_on_start, open_view
from celestia.shared.transports.cli.login_command import (
    auth_before_runner,
    auth_summary,
    login_summary,
    open_browser,
    open_url,
)
from celestia.shared.transports.cli.runner_commands import (
    blueprint_relative_path,
    call_runner,
    factory_home,
    plain_summary,
    product_repo,
    runner_job,
    runner_label,
    start,
    status,
    stop,
    write_line,
)
from celestia.shared.transports.cli.smoke_test import run_smoke_test
from celestia.utils.error_codes import ErrorCode, Status
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response

# The tool check needs no repo; the skill check reads the product the command runs in, so run it there.
CELESTIA_ROOT = Path.home() / ".celestia"
# `inbox` prints the response object alone and `final-save` fills a hand-run request id, so each keeps its own
# CLI handling; every other Agent command is one call to the runner with its flags as params.
OWN_CLI_COMMANDS = frozenset({"celestia inbox", "celestia final-save"})


class _Parser(argparse.ArgumentParser):
    """Raises on bad input, so the CLI answers with the response shape instead of argparse usage."""

    def error(self, message: str) -> NoReturn:
        raise InputError(message)


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="celestia")
    commands = parser.add_subparsers(dest="command", required=True)
    install_check = commands.add_parser(
        "install-check",
        help=(
            "check the tools, the Claude Code pin and the skills this product's Role skills name; "
            "run it at the product root"
        ),
        description=(
            "Check the path tools, the Factory's Claude Code pin and every skill this product's Role "
            "skills name. Run it at the product root."
        ),
    )
    install_check.add_argument(
        "--tools-only",
        action="store_true",
        help="check the PATH tools and Claude Code only; the installer runs this before any skill exists",
    )
    start_command = commands.add_parser("start", help="start the runner if needed, then start the Factory")
    start_command.add_argument(
        "blueprint_path",
        nargs="?",
        help="Blueprint folder for this start's check; without it the check reads factory.toml [layout]",
    )
    open_command = commands.add_parser(
        "open", help="open the Factory view in iTerm2, one tab for the court and one for the Labs"
    )
    status = commands.add_parser("status", help="what the Factory is doing, in plain words")
    auth = commands.add_parser("auth", help="say whether Claude Code is logged in for the Factory")
    login = commands.add_parser(
        "login",
        help=(
            "start the Claude Code login and print its URL; --code <code> feeds the code the page "
            "showed; --clipboard reads the code from the clipboard while the login waits; "
            "--cancel stops the waiting login"
        ),
    )
    login.add_argument("--code", help="the code the login page showed")
    login.add_argument(
        "--clipboard", action="store_true", help="wait for a new code on the clipboard and send it once"
    )
    login.add_argument("--cancel", action="store_true", help="stop the waiting login and clear it")
    pause = commands.add_parser("pause", help="finish the current step, start no new Story, and wait")
    resume = commands.add_parser("resume", help="carry on from the last recorded state")
    stop_command = commands.add_parser("stop", help="save every Agent's work, then stop the Factory")
    hold = commands.add_parser(
        "hold",
        help=(
            "stop typing wake lines into one Agent's pane while you use it; `--off` releases it. "
            "Name a fixed id or a display name"
        ),
    )
    hold.add_argument("agent", help="fixed Agent id, such as review-lead, or a display name")
    hold.add_argument("--off", action="store_true", help="clear the hold and let wakes type again")
    hold.add_argument(
        "--clear-draft",
        action="store_true",
        help="clear the Agent's stuck prompt line and record the cleared text",
    )
    final_save = commands.add_parser(
        "final-save",
        help=(
            "tell the runner your final save is written (Diary, Memory, Wiki); call it last after a "
            'shutdown notice, with {"request_id": "<your id>"} on stdin'
        ),
    )
    smoke_test = commands.add_parser(
        "smoke-test",
        help=(
            "prove that the pinned Claude Code still wakes, guards and meters a session: one scratch "
            "session per check, in a scratch home"
        ),
    )
    commands.add_parser(
        "inbox",
        help=(
            "take the work and notices waiting for you; call it after every [factory-wake] doorbell "
            "and it prints the response object"
        ),
    )
    json_commands = (
        install_check,
        start_command,
        open_command,
        status,
        auth,
        login,
        pause,
        resume,
        stop_command,
        hold,
        final_save,
        smoke_test,
    )
    for command in json_commands:
        command.add_argument("--json", action="store_true", help="print the response object only")
    return parser


def _runner_command(
    arguments: argparse.Namespace, environment: Mapping[str, str], launchd: LaunchdApi | None
) -> Response:
    git = GitCliApi()
    repo = functools.cache(lambda: product_repo(git, Path.cwd()))
    home = factory_home(environment, repo)
    runner = RunnerRpcApi(home.socket)
    if arguments.command == "status":
        launchd = launchd or MacosLaunchdApi(Path.home() / "Library" / "LaunchAgents")
        return status(runner, launchd, lambda: runner_label(repo()))
    if arguments.command in ("pause", "resume"):
        return call_runner(runner, f"control.{arguments.command}", {})
    if arguments.command == "hold":
        params = {"agent_id": arguments.agent}
        if arguments.clear_draft:
            params["clear_draft"] = True
        if arguments.off or not arguments.clear_draft:
            params["hold"] = not arguments.off
        return call_runner(runner, "control.hold", params)
    if arguments.command == "stop":
        launchd = launchd or MacosLaunchdApi(Path.home() / "Library" / "LaunchAgents")
        return stop(
            runner,
            launchd,
            runner_label(repo()),
            saving=lambda: _saving(home),
            # The wait reads status with a short bound of its own: a stalled poll must not empty the screen.
            poll_runner=RunnerRpcApi(home.socket, answer_timeout=STOP_POLL_ANSWER_TIMEOUT),
        )

    runtime = FileRuntimeRepository(home.runtime, home.runtime_record, PosixFilePermissionsApi())

    def job(root: Path) -> LaunchdJob:
        return runner_job(repo(), home, root, _uv())

    def deploy():
        # A fresh home has no gate clone; the CLI's own tree is the installer's source, so it deploys
        # itself until the runner's first clone exists (AD-9).
        if not GitCliApi().is_repository(home.gate):
            return _install_checkout_runtime(home, runtime)
        return _deploy_runtime(home, repo(), runtime).execute_for_start()

    launchd = launchd or MacosLaunchdApi(Path.home() / "Library" / "LaunchAgents")
    product = git.toplevel(Path.cwd())
    blueprint_path = relative_path = None
    if arguments.blueprint_path is not None:
        # The runner does not run in the CLI's folder, so a relative path would point elsewhere.
        blueprint = Path(arguments.blueprint_path)
        blueprint_path = str(blueprint.absolute())
        # The Agents read `staging` of the work clone, so the runner needs the path below the repo root.
        relative_path = blueprint_relative_path(git, Path.cwd(), blueprint)
    elif product is None:
        return Response.failure(
            ErrorCode.INPUT_INVALID,
            "celestia start: run it inside the product repo, or name the Blueprint folder",
        )
    starting = RunnerRpcApi(home.socket, answer_timeout=RUNNER_START_ANSWER_TIMEOUT)
    return start(
        blueprint_path,
        relative_path,
        starting,
        launchd,
        job,
        runtime.deployed,
        deploy,
        product_path=None if product is None else str(product),
    )


def _uv() -> str:
    """The `uv` the job and the shims run; a launchd job has no shell that could find it itself."""
    uv = shutil.which("uv")
    if uv is None:
        raise FactoryError(
            ErrorCode.TOOL_CHECK_FAILED, "uv is missing; run `brew install uv` and start again"
        )
    return uv


def _deploy_runtime(
    home: FactoryHome, repo: GitHubRepo, runtime: FileRuntimeRepository
) -> DeployRuntimeUseCase:
    """The deploy `start` runs when `registry/runtime.json` names none and the gate clone exists."""
    config = TomlConfigRepository(RUNTIME / "config", JsonschemaValidator())
    keychain = MacosKeychainApi()
    app_token = AppTokenOnFirstUse(
        config,
        lambda loaded: GitHubAppTokenApi(
            keychain,
            repo,
            loaded.factory.github_app_id,
            loaded.factory.github_installation_id,
            home.app_token_file,
            home.app_identity_file,
        ),
    )
    return DeployRuntimeUseCase(
        GitCliApi(),
        app_token,
        runtime,
        _shims(home),
        JsonHealthProblemRepository(home.health_file),
        home.gate,
        _check_runtime,
        keep_shas=lambda: _session_shas(home),
        main_branch=config.load().factory.main_branch,
    )


def _install_checkout_runtime(home: FactoryHome, runtime: FileRuntimeRepository) -> RuntimeDeploy:
    """Install the CLI's own tree, the installer's source, when no gate clone can fetch `main` yet."""
    deployed = runtime.install(
        tree_digest(RUNTIME)[:40],
        _export_checkout,
        _check_config,
        keep=_session_shas(home),
    )
    _shims(home).install(deployed.root)
    return deployed


def _export_checkout(archive: Path) -> None:
    """The CLI's runtime tree as the tar `FileRuntimeRepository.install` expects, at its root."""
    with tarfile.open(archive, mode="w") as tar:
        for child in sorted(RUNTIME.iterdir(), key=lambda path: path.name):
            tar.add(child, arcname=child.name)


def _check_config(folder: Path) -> None:
    TomlConfigRepository(folder / "config", JsonschemaValidator()).load()


def _check_runtime(folder: Path) -> None:
    _check_config(folder)
    RuntimeStartCheck(_uv())(folder)


def _shims(home: FactoryHome) -> FileRuntimeShimsRepository:
    return FileRuntimeShimsRepository(home.bin, home.root.parent / "bin", _uv())


def _session_shas(home: FactoryHome) -> tuple[str, ...] | None:
    """The trees live sessions run; None when the registry did not read, so nothing is pruned."""
    try:
        return tuple({entry.runtime_sha for entry in JsonRegistryRepository(home.sessions_file).sessions()})
    except KeyError, OSError, TypeError, ValueError:
        return None


def _saving(home: FactoryHome) -> tuple[str, ...] | None:
    """The Agents a stop still waits for, from the runner's own record: the CLI reads it between polls.

    None is "the record did not read": a missing or unreadable `registry/stop.json` means the CLI cannot
    say who is saving, and claiming that no Agent is would be a false all-clear.
    """
    shutdown = JsonStopRepository(home.stop_file).read()
    return shutdown.saving if shutdown is not None else None


def _with_view(response: Response, view: ViewAnswer) -> Response:
    """The start's answer and the view's sentence, whichever view came back.

    A refused view never hides that the Factory started: its answer keeps `Started.` and its data, adds
    the one sentence with `CF613` named, and exits 0. `celestia open` alone is the command that fails on
    the view (`CF613`, exit 1).
    """
    summary = f"{plain_summary(response)} {view.sentence}"
    if view.failed:
        summary = f"{plain_summary(response)} CF613: {view.sentence}"
    return Response.ok(
        response.message,
        (response.data or {}) | {"summary": summary},
    )


def _install_check(
    probe: VersionProbe,
    install: NpmClaudeInstallApi | None,
    config_directory: Path,
    tools_only: bool = False,
) -> tuple[Response, str]:
    """`celestia install-check`: the tools, Claude Code, and every skill a Role skill names.

    Outside a product the command runs the tool check only and says so; it never tells the User to
    install the Factory into the folder they ran it from.
    """
    tools = claude_tools(CELESTIA_ROOT)
    claude = install or NpmClaudeInstallApi(tools)
    pin = pin_of(Path.cwd(), config_directory)
    requirement = claude_requirement(tools, pin)
    product = Path.cwd()
    is_product = (product / ".factory-runtime").is_dir()
    response, summary = run_install_check(
        probe,
        lambda: check_claude_install(requirement, claude, pin),
        FileSkillRepository(),
        product,
        tools_only or not is_product,
    )
    if not is_product:
        summary += (
            "\nThis folder is not a product; the tool check passed. Run install-check at the product root."
        )
    return response, summary


def _smoke() -> SmokeTestApi:
    """The smoke test of the pin: the Factory's shared install, the User's provider, a private server.

    It needs no Factory home and no repo: `~/.celestia/tools/claude/` is shared by every repo, so an
    upgrade can be tested before the Factory of any product repo exists (AD-22).
    """
    settings = Path.home() / ".claude" / "settings.json"
    provider = UserClaudeSettingsRepository(settings).provider()
    server = f"celestia-smoke-{uuid.uuid4().hex[:8]}"
    return ClaudeSmokeTestApi(claude_tools(CELESTIA_ROOT), ClaudeSmokeProcessApi(server), provider, settings)


def _inbox(environment: Mapping[str, str], source: TextIO) -> Response:
    """`celestia inbox`: forward the stdin JSON to `agent.inbox`, the runner acks what it returns."""
    return call_runner(_runner_for(environment), "agent.inbox", _object_from_stdin(source, "inbox"))


def _final_save(environment: Mapping[str, str], source: TextIO) -> Response:
    """`celestia final-save`: report the final save of the caller's own session (AD-1)."""
    params = _object_from_stdin(source, "final-save")
    # The Agent picks the id when it sends one; a hand-run call gets one, so it needs no bookkeeping.
    params.setdefault(
        "request_id", f"{environment.get('FACTORY_AGENT_ID', 'agent')}:final-save:{uuid.uuid4()}"
    )
    return call_runner(_runner_for(environment), "agent.final-save", params)


def _runner_unavailable(message: str) -> tuple[Response, str]:
    """`CF601` in the User's words: the start hint, or the slow-runner suffix when the runner listens."""
    if message != RUNNER_NOT_RUNNING:
        # The runner listens but is slow: the call may still finish, so `celestia start` would mislead.
        message = f"{message}. Run `celestia auth` to see the login state."
    else:
        message = "The Factory runner is not running; run `celestia start`, then run `celestia login` again."
    return Response.failure(ErrorCode.RUNNER_UNAVAILABLE, message), message


def _auth_command(
    arguments: argparse.Namespace,
    environment: Mapping[str, str],
    config_directory: Path,
    auth: ClaudeAuthApi | None,
    clipboard: ClipboardApi | None = None,
    as_object: bool = False,
) -> tuple[Response, str]:
    """`celestia auth` and `celestia login`: the User's two calls on the login protocol (FR-39, AD-25).

    `login` opens the URL only when `open_browser` is true; a VM leaves it false and the User opens the
    printed URL on the host. `login --clipboard` waits for a new clipboard code through
    `WaitForLoginCodeUseCase`; the other login paths never build or read the clipboard.
    """
    if (
        arguments.command == "login"
        and arguments.clipboard
        and (arguments.code is not None or arguments.cancel)
    ):
        raise InputError("--clipboard cannot be used with --code or --cancel")
    runner = _runner_for(environment)
    if arguments.command == "auth":
        response = call_runner(runner, "control.auth", {})
        if response.error_code is ErrorCode.RUNNER_UNAVAILABLE:
            return _auth_without_runner(environment, config_directory, auth)
        return response, auth_summary(response)
    if arguments.code and arguments.cancel:
        raise InputError("--code and --cancel cannot be used together")
    if arguments.clipboard:
        return _login_clipboard(runner, config_directory, clipboard, as_object)
    if arguments.cancel:
        action = "cancel"
        params = {"action": action}
    elif arguments.code:
        action = "code"
        params = {"action": action, "code": arguments.code}
    else:
        action = "start"
        params = {"action": action}
    response = call_runner(runner, "control.login", params)
    if response.error_code is ErrorCode.RUNNER_UNAVAILABLE:
        return _runner_unavailable(response.message)
    url = (response.data or {}).get("url")
    if (
        response.status is Status.OK
        and action == "start"
        and isinstance(url, str)
        and url
        and open_browser(config_directory)
    ):
        open_url(url)
    return response, login_summary(response, action)


def _login_clipboard(
    runner: RunnerRpcApi,
    config_directory: Path,
    clipboard: ClipboardApi | None,
    as_object: bool,
) -> tuple[Response, str]:
    """`celestia login --clipboard`: open the URL when allowed, then wait for the code on the clipboard."""
    report = None if as_object else lambda line: write_line(sys.stdout, line)

    def open_authorize_url(url: str) -> None:
        if open_browser(config_directory) and open_url(url):
            return
        if report is not None:
            report(f"Sign in at {url}")

    use_case = WaitForLoginCodeUseCase(
        runner,
        clipboard if clipboard is not None else MacosClipboardApi(),
        open_authorize_url=open_authorize_url,
        report=report,
    )
    try:
        presenter = use_case.execute()
    except FactoryError as error:
        if error.error_code is ErrorCode.RUNNER_UNAVAILABLE:
            return _runner_unavailable(error.message)
        raise
    if presenter.state is LoginState.VERIFIED:
        response = Response.ok(presenter.message, presenter.to_data())
    else:
        response = Response(ErrorCode.LOGIN_REQUIRED, presenter.message)
    return response, login_summary(response, "clipboard")


def _auth_without_runner(
    environment: Mapping[str, str], config_directory: Path, auth: ClaudeAuthApi | None
) -> tuple[Response, str]:
    """`celestia auth` with no runner: read the sign-in here, and name `celestia start` when signed out.

    The state comes from the Factory's own `claude auth status`, so a machine that has never started
    can fix the sign-in before its first `start` (FR-44).
    """
    home = _factory_home(environment)
    pin = pin_of(Path.cwd(), config_directory)
    if auth is None:
        if not (home.claude_tools / pin / "claude").is_file():
            message = (
                "The Factory's Claude Code is not installed; run `celestia start`: it installs "
                "the pinned version and prints the sign-in step."
            )
            return Response.failure(ErrorCode.TOOL_CHECK_FAILED, message), message
        reader: ClaudeAuthApi = ClaudeAuthProcessApi(home.claude_tools, home.claude_config)
    else:
        reader = auth
    try:
        presenter = ReadAuthStatusUseCase(reader, pin).execute()
    except FactoryError:
        message = "The Factory's Claude Code did not answer; run `celestia start` and read its log."
        return Response.failure(ErrorCode.UNKNOWN, message), message
    message = auth_before_runner(presenter.state)
    data = presenter.to_data()
    if presenter.state is LoginState.VERIFIED:
        return Response.ok(message, data), message
    return Response(ErrorCode.LOGIN_REQUIRED, message, data), message


def _factory_home(environment: Mapping[str, str]) -> FactoryHome:
    """The Factory home this process belongs to, or `CF101` when its socket path cannot fit."""
    git = GitCliApi()
    repo = functools.cache(lambda: product_repo(git, Path.cwd()))
    return factory_home(environment, repo)


def _runner_for(environment: Mapping[str, str]) -> RunnerRpcApi:
    """The socket of the Factory home this process belongs to."""
    return RunnerRpcApi(_factory_home(environment).socket)


def _agent_call(
    command: AgentCommand, argv: list[str], environment: Mapping[str, str], source: TextIO
) -> Response:
    """`celestia <command>`: one JSON-RPC call with the stdin object or the flags as its params (D20)."""
    # The input is read first: a bad flag is refused with CF101 before the CLI looks for a repo.
    params = params_from(command, argv, source)
    return call_runner(_runner_for(environment), command.method, params)


def _object_from_stdin(source: TextIO, command: str) -> dict:
    """The request object on stdin; an empty, silent or terminal stdin means `{}`, as a field it does not take."""
    return object_on_stdin(source, command) or {}


def main(
    argv: list[str] | None = None,
    probe: VersionProbe = probe_tool_version,
    environment: Mapping[str, str] = os.environ,
    launchd: LaunchdApi | None = None,
    tmux: TmuxApi | None = None,
    iterm: ItermApi | None = None,
    config_directory: Path = RUNTIME / "config",
    source: TextIO | None = None,
    install: NpmClaudeInstallApi | None = None,
    smoke: SmokeTestApi | None = None,
    auth: ClaudeAuthApi | None = None,
    clipboard: ClipboardApi | None = None,
) -> int:
    argv = sys.argv[1:] if argv is None else argv
    tmux = tmux or TmuxCliApi(lambda: environment.get("PATH", ""))
    iterm = iterm or MacosItermApi()
    command = command_at(argv)
    # The help comes from the generated list, so it needs no runner and no session (D19).
    if command is not None and wants_help(command, argv):
        print(help_text(command))
        return 0
    agent_call = command is not None and command.command not in OWN_CLI_COMMANDS
    # Agent commands print the response object; `--json` asks for it on the User's commands too.
    as_object = "--json" in argv or argv[:1] == ["inbox"] or agent_call
    try:
        arguments = None if agent_call else _build_parser().parse_args(argv)
        if agent_call:
            response = _agent_call(command, argv, environment, source or sys.stdin)
            summary = json.dumps(response.to_dict())
        elif arguments.command == "install-check":
            response, summary = _install_check(probe, install, config_directory, arguments.tools_only)
        elif arguments.command == "smoke-test":
            response, summary = run_smoke_test(smoke or _smoke(), pin_of(Path.cwd(), config_directory))
        elif arguments.command == "open":
            view = open_view(tmux, iterm)
            if view.failed:
                response = Response.failure(ErrorCode.VIEW_FAILED, view.sentence)
            else:
                response = Response.ok(ErrorCode.OK.message, {"summary": view.sentence})
            summary = plain_summary(response)
        elif arguments.command == "inbox":
            response = _inbox(environment, source or sys.stdin)
            summary = json.dumps(response.to_dict())
        elif arguments.command == "final-save":
            response = _final_save(environment, source or sys.stdin)
            summary = plain_summary(response)
        elif arguments.command in ("auth", "login"):
            response, summary = _auth_command(
                arguments, environment, config_directory, auth, clipboard, as_object
            )
        else:
            response = _runner_command(arguments, environment, launchd)
            if (
                arguments.command == "start"
                and response.status is Status.OK
                and open_iterm_on_start(config_directory)
            ):
                response = _with_view(response, open_view(tmux, iterm))
            summary = plain_summary(response)
    except InputError as error:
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
    write_line(sys.stdout, json.dumps(response.to_dict()) if as_object else summary)
    return response.exit_code


if __name__ == "__main__":
    sys.exit(main())
