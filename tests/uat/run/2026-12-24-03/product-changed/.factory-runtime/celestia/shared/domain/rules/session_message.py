"""AD-12: the one JSON line a session's inbox socket takes, a user turn."""

import json


def user_turn_line(text: str) -> str:
    """The socket line the session shows as a user message; the wake path and `/compact` share it."""
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}})
