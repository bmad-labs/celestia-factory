from dataclasses import dataclass
from typing import Any

from celestia.modules.talk.models.requests.agent_call import bound_agent
from celestia.shared.domain.rules.channel import ref_problem
from celestia.shared.domain.rules.holdout_path import first_holdout
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

POSTED = "channel-post"
OPEN = "open"


@dataclass(frozen=True)
class PostToChannelRequest:
    """`agent.channel.post`: one message to the Channel's receivers (FR-19, AD-3)."""

    agent_id: str
    request_id: str
    channel: str
    to: tuple[str, ...]
    topic: str
    text: str
    status: str = OPEN
    refs: tuple[str, ...] = ()
    reply_to: str | None = None

    @classmethod
    def from_params(
        cls, params: dict[str, Any], caller: Caller, holdouts: str = DEFAULT_LAYOUT.holdouts_folder
    ) -> PostToChannelRequest:
        agent_id = bound_agent(caller)
        refs = tuple(params.get("refs") or ())
        _check_refs(refs, holdouts)
        return cls(
            agent_id,
            str(params["request_id"]),
            str(params["channel"]),
            tuple(params["to"]),
            str(params["topic"]),
            str(params["text"]),
            str(params.get("status", OPEN)),
            refs,
            params.get("reply_to"),
        )

    def fields(self) -> dict[str, Any]:
        fields: dict[str, Any] = {
            "channel": self.channel,
            "from": self.agent_id,
            "to": list(self.to),
            "topic": self.topic,
            "status": self.status,
            "text": self.text,
            "via": POSTED,
        }
        if self.refs:
            fields["refs"] = list(self.refs)
        if self.reply_to:
            fields["reply_to"] = self.reply_to
        return fields


def _check_refs(refs: tuple[str, ...], holdouts: str) -> None:
    problem = ref_problem(refs)
    if problem is not None:
        raise FactoryError(ErrorCode.INPUT_INVALID, problem)
    holdout = first_holdout(refs, holdouts)
    if holdout is not None:
        raise FactoryError(
            ErrorCode.HOLDOUT_PATH_REFUSED,
            f"refs: {holdout} is a holdout path; Factory commands do not serve it",
        )
