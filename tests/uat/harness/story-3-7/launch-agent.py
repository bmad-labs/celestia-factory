# /// script
# requires-python = ">=3.14"
# dependencies = ["jsonschema==4.26.0"]
# ///
"""Start one real Claude Code session as an Agent of the scratch home, with the product's own launch parts.

`start-agent.sh` runs it under launchd, with `<role>` for a shared Agent and `<role> <agent_id> <worktree>
<story_id>` for a Lab Agent. Three values differ from a launch by the runner: the `claude` binary is the
guest's pinned install, because the scratch home holds the stand-in; `CLAUDE_CONFIG_DIR` is the signed-in
folder in `UAT_CLAUDE_CONFIG`; and `cleanupPeriodDays` is long, because Claude Code would else delete the old
sessions of that shared folder. With `UAT_EXTRA_CA` the session also trusts that one certificate. The login
shell is bash, so the User's zsh files give the Agent no token.
"""

import json
import os
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

HOME = Path(os.environ["FACTORY_HOME"])
DEPLOYED = json.loads((HOME / "registry/runtime.json").read_text(encoding="utf-8"))["sha"]
ROOT = HOME / "runtime" / DEPLOYED
sys.path.insert(0, str(ROOT))

from celestia.shared.api.impl.claude_cli_process_api import ClaudeCliProcessApi
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.config.load_config import load_config
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.first_prompt import first_prompt
from celestia.shared.domain.rules.render_settings import permission_mode, render_settings
from celestia.shared.domain.rules.runtime_root import factory_exec
from celestia.shared.domain.rules.session_environment import session_environment
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.domain.types.session_launch import SessionLaunch
from celestia.shared.files.repositories.file_session_env_repository import FileSessionEnvRepository
from celestia.shared.files.repositories.file_settings_repository import FileSettingsRepository
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository

role = Role(sys.argv[1])
agent_id, worktree, story_id = sys.argv[2:] if len(sys.argv) > 2 else (str(role), None, None)
home = FactoryHome(HOME)
config = load_config(ROOT / "config", JsonschemaValidator())
session_id, marker = str(uuid.uuid4()), "n-uat37"
templates = FileSettingsRepository(ROOT / "settings", home.settings)
settings = render_settings(
    templates.template(role), HOME, marker, agent_id, str(role), DEFAULT_LAYOUT.holdouts_folder
)
settings = {**settings, "cleanupPeriodDays": 3650}
registry = JsonRegistryRepository(home.sessions_file)
held = next((entry.display_name for entry in registry.sessions() if entry.agent_id == agent_id), None)
launch = SessionLaunch(
    session_id,
    False,
    held or config.term_set.display_name(agent_id),
    templates.write(agent_id, settings),
    permission_mode(settings),
    config.profiles[role],
    first_prompt(role),
)
login = {
    name: os.environ[name] for name in ("HOME", "USER", "LOGNAME", "PATH", "TMPDIR") if name in os.environ
}
cwd = Path(worktree) if worktree else home.work / role
environment = session_environment(
    {**login, "SHELL": "/bin/bash", "LANG": "en_US.UTF-8"}, HOME, agent_id, role, cwd, DEFAULT_LAYOUT
)
environment["CLAUDE_CONFIG_DIR"] = os.environ["UAT_CLAUDE_CONFIG"]
if "UAT_EXTRA_CA" in os.environ:
    environment["NODE_EXTRA_CA_CERTS"] = os.environ["UAT_EXTRA_CA"]
claude = ClaudeCliProcessApi(Path.home() / ".celestia/tools/claude", Path(environment["CLAUDE_CONFIG_DIR"]))
argv = claude.launch_argv(config.factory.claude_code_version, launch)
env_file = FileSessionEnvRepository(home.session_env).write(session_id, environment)
pane = TmuxCliApi(lambda: os.environ["PATH"]).new_window(
    "agents", cwd, [*factory_exec(ROOT), session_id, str(env_file), "--", *argv], session_id
)
registry.save(
    Session(
        agent_id,
        role,
        session_id,
        pane.pane_pid,
        launch.display_name,
        pane.window_id,
        marker,
        DEPLOYED,
        datetime.now(UTC),
        SessionStatus.STARTING,
        0,
        0,
        profile=launch.profile,
        story_id=story_id,
    )
)
print(json.dumps({"pane": pane.window_id, "session_id": session_id, "argv": argv[1:]}, indent=1))
