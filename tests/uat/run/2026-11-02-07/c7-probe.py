"""C7: the runner's own `claude agents --json` call, with the Factory `CLAUDE_CONFIG_DIR`.

Runs `ClaudeCliProcessApi.agents` exactly as `refresh_session_status_use_case` does. The parent shell's
environment holds no `CLAUDE_CONFIG_DIR`, so an entry in the answer proves the API sets it.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "celestia-factory/runtime"))

from celestia.shared.api.impl.claude_cli_process_api import ClaudeCliProcessApi

HOME = Path.home() / ".celestia" / "bmad-labs-celestia-factory-test"


def main() -> int:
    api = ClaudeCliProcessApi(Path.home() / ".celestia/tools/claude", HOME / "claude")
    print("api agents:", api.agents("2.1.308"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
