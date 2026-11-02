"""Run the bash blocks of one UAT case file, in order, in this run folder.

Each block is one shell, as the case writes it; `RUN_DIR` and the run's variables come from `env.sh`,
which every block sources itself. `PROJECT_ROOT` is the guest checkout. Each block's exit code is
printed, so a block whose own `assert` fired is visible in the transcript.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

run_dir = Path(__file__).resolve().parent
project = run_dir.parents[3]
case = Path(sys.argv[1])
blocks = re.findall(r"```bash\n(.*?)```", case.read_text(encoding="utf-8"), re.DOTALL)
environment = {**os.environ, "RUN_DIR": str(run_dir), "PROJECT_ROOT": str(project)}
for number, block in enumerate(blocks, start=1):
    print(f"--- block {number}")
    answer = subprocess.run(
        ["bash", "-c", f'. "{run_dir}/env.sh"\n{block}'],
        cwd=run_dir,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
        timeout=400,
    )
    sys.stdout.write(answer.stdout)
    sys.stderr.write(answer.stderr)
    sys.stdout.flush()
    print(f"--- block {number} exited {answer.returncode}")
