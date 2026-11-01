"""One JSON-RPC call to the run's runner socket, so a case never touches launchd.

Usage: python3 call.py <method> [params-json]
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, "/tmp/cfuat-27/runtime")

from celestia.shared.api.impl.runner_rpc_api import RunnerRpcApi
from celestia.shared.domain.types.factory_home import FactoryHome

home = FactoryHome(Path(os.environ["FACTORY_HOME"]))
params = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
print(json.dumps(RunnerRpcApi(home.socket).call(sys.argv[1], params), indent=2))
