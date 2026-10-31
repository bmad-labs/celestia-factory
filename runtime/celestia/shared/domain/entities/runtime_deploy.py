from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class RuntimeDeploy:
    """One locked deploy of `.factory-runtime/` at a `main` SHA (AD-9, AD-22).

    `sha` is the tree SHA of `.factory-runtime/`, so a commit that leaves the folder alone deploys nothing.
    `digest` is the content digest the runner recomputes every loop: a tree that changed on disk is redeployed.
    """

    sha: str
    digest: str
    deployed_at: datetime
    root: Path
