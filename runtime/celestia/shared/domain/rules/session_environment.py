import re
from collections.abc import Mapping
from pathlib import Path

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.lab_slot import port_base
from celestia.shared.domain.rules.record_files import lab_of
from celestia.shared.domain.types.product_layout import ProductLayout

# A name that looks like a secret never leaves the User's login shell for an Agent (AD-15).
SECRET_NAME = re.compile(
    r"TOKEN|SECRET|PASSW|PASSPHRASE|CREDENTIAL|PRIVATE|API_?KEY|ACCESS_?KEY|AUTH", re.IGNORECASE
)
# What an Agent needs of the User's login shell. Any other name stays there, because a key can have a name
# that does not look like a secret.
LOGIN_NAMES = frozenset(
    {
        # The User, the shell and the text settings.
        "HOME",
        "USER",
        "LOGNAME",
        "SHELL",
        "PATH",
        "FPATH",
        "MANPATH",
        "INFOPATH",
        "TMPDIR",
        "LANG",
        "LANGUAGE",
        "TZ",
        "EDITOR",
        "VISUAL",
        "PAGER",
        "LESS",
        "LSCOLORS",
        "LS_COLORS",
        "CLICOLOR",
        "NO_COLOR",
        "__CF_USER_TEXT_ENCODING",
        # The network: certificates and proxies.
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "NODE_EXTRA_CA_CERTS",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
        # The places of build tools.
        "JAVA_HOME",
        "ANDROID_HOME",
        "ANDROID_SDK_ROOT",
        "GOPATH",
        "GOROOT",
        "CARGO_HOME",
        "RUSTUP_HOME",
        "PYENV_ROOT",
        "BUN_INSTALL",
        "PNPM_HOME",
        "VOLTA_HOME",
        "DEVELOPER_DIR",
        "SDKROOT",
        "DOCKER_HOST",
        "DOCKER_CONTEXT",
        "DOCKER_CONFIG",
        "HOMEBREW_PREFIX",
        "HOMEBREW_CELLAR",
        "HOMEBREW_REPOSITORY",
        "NVM_DIR",
        "NVM_BIN",
        "NVM_INC",
        "NVM_CD_FLAGS",
        "COREPACK_ENABLE_AUTO_PIN",
        "UV_CACHE_DIR",
        "UV_PYTHON_INSTALL_DIR",
        "PIP_CACHE_DIR",
        "PLATFORMIO_CORE_DIR",
        "XDG_CONFIG_HOME",
        "XDG_CACHE_HOME",
        "XDG_DATA_HOME",
        "XDG_STATE_HOME",
        # The User's choice to send no usage data.
        "DISABLE_TELEMETRY",
        "DO_NOT_TRACK",
        "HOMEBREW_NO_ANALYTICS",
    }
)
LOCALE_PREFIX = "LC_"


def session_environment(
    login: Mapping[str, str], home: Path, agent_id: str, role: Role, worktree: Path, layout: ProductLayout
) -> dict[str, str]:
    """The env of an Agent window: the known names of the User's login env without secret-looking ones, then
    the Factory's own variables, the same on start and resume (configuration.md, Environment variables).

    `worktree` is the one the launch gave the session; the hooks judge every write against it (AD-23).
    `layout` gives the `CELESTIA_*` variables, so a Role skill names the product's folders, not literals.
    The App Validator alone also gets its Lab's three values, because it starts the app and no other Role
    does (AD-20 `:522`, `app-under-test.md:9`)."""
    kept = {
        name: value
        for name, value in login.items()
        if (name in LOGIN_NAMES or name.startswith(LOCALE_PREFIX)) and not SECRET_NAME.search(name)
    }
    login_path = kept.get("PATH", "")
    environment = {
        **kept,
        "CLAUDE_CONFIG_DIR": str(home / "claude"),
        "CLAUDE_CODE_RETRY_WATCHDOG": "1",
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1",
        "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "0",
        "DISABLE_UPDATES": "1",
        "DISABLE_AUTOUPDATER": "1",
        "FACTORY_AGENT_ID": agent_id,
        "FACTORY_ROLE": str(role),
        "FACTORY_HOME": str(home),
        "FACTORY_WORKTREE": str(worktree),
        "GH_CONFIG_DIR": str(home / "gh"),
        "PATH": f"{home / 'bin'}:{login_path}" if login_path else str(home / "bin"),
        **layout.environment(),
    }
    if role is Role.VALIDATOR:
        environment.update(_lab_environment(agent_id))
    return environment


def _lab_environment(agent_id: str) -> dict[str, str]:
    """The App Validator's Lab: its port range, database name and container project (AD-20).

    An id that names no Lab gets none of them: the values are the runner's to compute, and a session that
    is not a Lab's App Validator has no Lab to name.
    """
    lab = lab_of(agent_id)
    if lab is None:
        return {}
    return {
        "FACTORY_LAB_PORT_BASE": str(port_base(lab)),
        "FACTORY_LAB_DB": lab,
        "FACTORY_LAB_PROJECT": lab,
    }
