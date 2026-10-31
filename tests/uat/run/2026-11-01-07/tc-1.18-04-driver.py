"""TC-1.18-04: a failing smoke test refuses `control.start` with CF606 and launches nothing.

Runs the real `build_runner` from the runtime tree with a scratch home and a real runner socket. Only the
outside calls are stand-ins: the Factory install, the smoke test, git, the App token, tmux and the login
environment. Nothing leaves this Mac.
"""

import asyncio
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "runtime"))

from celestia.apps.runner_app import OutsideCalls, build_runner
from celestia.modules.control.usecases.fakes import (
    FakeClaude,
    FakeClaudeInstall,
    FakePower,
    FakeSmokeTest,
)
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.usecases.fakes import FakeProcess


class FakeProcessTree:
    """The caller is the User: no Factory session owns this process."""

    def ancestors(self, pid):
        return [pid, 1]


from celestia.shared.api.impl.login_shell_env_api import LoginShellEnvApi
from celestia.shared.api.impl.runner_rpc_api import RunnerRpcApi
from celestia.shared.api.impl.system_clock_api import SystemClockApi
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.config.fakes import install_config
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.domain.types.smoke_check import FILE_CHANGED_WAKE

HOME = Path(sys.argv[1])
REPO = GitHubRepo("acme", "shop")
CONFIG = HOME / "config"
BLUEPRINT = HOME / "blueprint"


def _run(argv, **kwargs):
    return subprocess.CompletedProcess(argv, 0, "", "")


def _outside(smoke) -> OutsideCalls:
    return OutsideCalls(
        FakeGit(),
        FakeProcessTree(),
        lambda config: FakeAppToken(),
        FakeClaude(),
        TmuxCliApi(lambda: "", _run),
        LoginShellEnvApi({}, _run),
        FakePower(),
        lambda records: SystemClockApi(records),
        FakeProcess(),
        FakeClaudeInstall(),
        smoke,
    )


async def _start(home: FactoryHome, runner, blueprint: Path) -> dict:
    stop = asyncio.Event()
    serving = asyncio.create_task(runner.serve(stop))
    deadline = asyncio.get_running_loop().time() + 10
    while not home.socket.exists() and asyncio.get_running_loop().time() < deadline:
        await asyncio.sleep(0.01)
    try:
        return await asyncio.to_thread(
            RunnerRpcApi(home.socket).call, "control.start", {"blueprint_path": str(blueprint)}
        )
    finally:
        stop.set()
        await serving


def main() -> int:
    for part in [
        "intent/intent.md",
        "prds/prd-shop/prd.md",
        "architecture/arch-shop/ARCHITECTURE-SPINE.md",
        "architecture/arch-shop/designs/README.md",
        "specs/spec-shop/SPEC.md",
        "holdouts/checkout.md",
    ]:
        (BLUEPRINT / part).parent.mkdir(parents=True, exist_ok=True)
        (BLUEPRINT / part).write_text("text\n")
    install_config(CONFIG, "node")
    home = FactoryHome(HOME / "home")

    print("== a new pin whose smoke test fails")
    smoke = FakeSmokeTest(failing=FILE_CHANGED_WAKE, detail="the bell line never woke the idle session")
    runner = build_runner(home, REPO, CONFIG, _outside(smoke))
    try:
        answer = asyncio.run(_start(home, runner, BLUEPRINT))
    finally:
        runner.executor.shutdown()
    print("response:", json.dumps(answer))
    print("smoke runs:", smoke.runs)
    problems = json.loads(home.health_file.read_text())["problems"] if home.health_file.exists() else []
    print("health problems:", [(problem["key"], problem["message"]) for problem in problems])

    print()
    print("== the same pin once its smoke test passes")
    print("   (this scratch repo has no .factory-runtime on main, so the start stops at the next check)")
    smoke = FakeSmokeTest()
    runner = build_runner(home, REPO, CONFIG, _outside(smoke))
    try:
        answer = asyncio.run(_start(home, runner, BLUEPRINT))
    finally:
        runner.executor.shutdown()
    print("response code:", answer.get("code"), "| status:", answer.get("status"))
    print("no CF606:", answer.get("code") != "CF606")
    print("smoke runs:", smoke.runs, "(one run only: a passed pin is not proved again)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
