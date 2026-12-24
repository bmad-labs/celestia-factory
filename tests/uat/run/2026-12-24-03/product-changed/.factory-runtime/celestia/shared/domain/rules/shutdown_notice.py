"""The words one Agent reads before its session ends (FR-36, AD-1).

One notice per end, and never two for the same end: the stop order sends this line once, and the Role
skill names the files that Role keeps. A pause stops no process, so its notice asks the Agent to finish
its step and wait; a crash, a closed window or a destroyed Lab leaves no time for a notice at all.
"""

from typing import Literal

from celestia.shared.domain.types.session_verdict import EndReason

type ShutdownCause = Literal[
    "stop",
    "epic-restart",
    "story-end",
    "daily-run",
    "runtime-update",
    "signal-restart",
]
SAVE = "Write your Diary, Agent Memory and a Wiki Proposal, then run `celestia final-save`."

CAUSES: dict[ShutdownCause, str] = {
    "stop": "The Factory is stopping.",
    "epic-restart": "The Epic is done and its sessions restart.",
    "story-end": "The Story run is ending.",
    "daily-run": "The daily run is ending.",
    "runtime-update": "The Factory moves this session to the runtime merged on main.",
    "signal-restart": "This session restarts at its launch Profile limit.",
}


def shutdown_notice(cause: ShutdownCause) -> str:
    """Why this session ends, then what to save; the Role skill says which files that Role keeps.

    A caller hands over an `EndReason`; only the ends that leave time for a notice have a line, so a
    crash, a closed window or a destroyed Lab is not a key here.
    """
    return f"{CAUSES[cause]} {SAVE}"


def notice_for(reason: EndReason) -> str | None:
    """The line one end reason has, or None for one that leaves no line (a Lab destroy sends its own)."""
    return CAUSES.get(reason)
