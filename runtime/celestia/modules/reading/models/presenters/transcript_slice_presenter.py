from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class SliceFile:
    """One slice file the runner wrote for one session, as `agent.session-log` reports it."""

    session_id: str
    path: str
    entries: int
    compacted: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "path": self.path,
            "entries": self.entries,
            "compacted": self.compacted,
        }


@dataclass(frozen=True)
class TranscriptSlicePresenter:
    """`data` of `agent.session-log`: the slice files, one per session, with their paths."""

    slices: tuple[SliceFile, ...] = ()
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"slices": [slice_file.to_dict() for slice_file in self.slices]}
