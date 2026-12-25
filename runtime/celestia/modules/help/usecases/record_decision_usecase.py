import re
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.control.commands.pause_factory_command import PauseFactoryCommand
from celestia.modules.github_writes.models.requests.agent_call import refuse_mention
from celestia.modules.help.models.presenters.decision_presenter import DecisionPresenter
from celestia.modules.help.models.requests.record_decision_request import RecordDecisionRequest
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.decision import (
    DECISION,
    DECISIONS_LOG,
    copy_text,
    decision_fields,
    same_decision,
)
from celestia.shared.domain.rules.escalation import (
    ESCALATION_LOG,
    KEEP_PAUSED_OPTION,
    RUNNER,
    answered_record,
    escalations_from,
)
from celestia.shared.domain.rules.github_writes import (
    body_for,
    display_name_of,
    issue_or_pr_number,
    outside_action_key,
)
from celestia.shared.domain.rules.user_message import reply_number
from celestia.shared.domain.types.github_objects import Comment
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class RecordDecisionUseCase:
    """`agent.decision.record`: the User's words become one `decision.recorded`, and a copy (FR-18).

    The copy is posted before the record, because the record carries its URL; a retry finds the copy by
    its outside-action key and writes the record it lost. A linked Escalation gets `escalation.answered`
    after the record, so its deadline clock stops only once the answer is on disk.
    """

    def __init__(
        self,
        github: GitHubApi,
        records: RecordRepository,
        sessions: RegistryRepository,
        bus: CommandBus,
        config: ConfigRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._github = github
        self._records = records
        self._sessions = sessions
        self._bus = bus
        self._config = config
        self._now = now

    def execute(self, request: RecordDecisionRequest) -> DecisionPresenter:
        now = self._now()
        escalation = self._escalation(request)
        fields = decision_fields(
            request.subject, request.question, request.user_words, request.where, request.links()
        )
        earlier = self._records.find_by_request_id(DECISIONS_LOG, request.request_id)
        if earlier is not None:
            return self._answer_again(earlier, request, fields, escalation, now)
        login = self._config.load().factory.user_github_login
        refuse_mention(login, question=request.question, where=request.where)
        number = self._copy_target(request, escalation)
        key = outside_action_key("decision", str(number), request.request_id)
        copy = self._github.find_comment(number, key, review_thread=False) or self._post_copy(
            number, key, request, escalation
        )
        record = self._records.append(
            DECISIONS_LOG,
            Record.create(
                request.agent_id,
                DECISION,
                request.request_id,
                {**fields, "copy_url": copy.url},
                now,
            ),
        )
        self._answer(escalation, record.id, request.agent_id, now)
        self._keep_paused(escalation, request)
        return DecisionPresenter(record.id, copy.url)

    def _answer_again(
        self,
        earlier: Record,
        request: RecordDecisionRequest,
        fields: dict,
        escalation: Escalation | None,
        now: datetime,
    ) -> DecisionPresenter:
        """The first answer of a retried call; a reused request id with other words is `CF104`."""
        if not same_decision(earlier, request.agent_id, fields):
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{DECISIONS_LOG}: request id {request.request_id} was used with different input",
            )
        self._answer(escalation, earlier.id, request.agent_id, now)
        self._keep_paused(escalation, request)
        return DecisionPresenter(earlier.id, str(earlier.fields["copy_url"]))

    def _keep_paused(self, escalation: Escalation | None, request: RecordDecisionRequest) -> None:
        """A User who chose to keep the Factory paused gets a User pause, so no tick resumes it.

        The answer is the option's number or free words that name it (`names_keep_paused`). Only the
        runner's own Escalation offers it, and a User pause outranks every runner reason.
        """
        if escalation is None or escalation.opener != RUNNER:
            return
        if KEEP_PAUSED_OPTION not in escalation.options:
            return
        number = reply_number(request.user_words, len(escalation.options))
        if number is not None:
            keeps = escalation.options[number - 1] == KEEP_PAUSED_OPTION
        else:
            keeps = names_keep_paused(request.user_words)
        if not keeps:
            return
        self._bus.execute(PauseFactoryCommand())

    def _answer(self, escalation: Escalation | None, decision_id: str, agent_id: str, now: datetime) -> None:
        """`escalation.answered` for a linked Escalation; a second write of the same decision writes nothing."""
        if escalation is None:
            return
        self._records.append(ESCALATION_LOG, answered_record(escalation, decision_id, agent_id, now))

    def _escalation(self, request: RecordDecisionRequest) -> Escalation | None:
        if request.escalation_id is None:
            return None
        for escalation in escalations_from(self._records.records(ESCALATION_LOG)):
            if escalation.id == request.escalation_id:
                return escalation
        raise FactoryError(ErrorCode.RECORD_UNKNOWN, f"No Escalation {request.escalation_id}")

    def _copy_target(self, request: RecordDecisionRequest, escalation: Escalation | None) -> int:
        """The issue or PR the copy goes on: `post_on`, else the Escalation's issue, else the PR.

        `copy_url` is a required field, so every Decision Record needs one place the User can see it.
        """
        if request.post_on is not None:
            number = issue_or_pr_number(request.post_on)
            if number is not None:
                return number
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "post_on: name an issue or pull request URL on GitHub"
            )
        if escalation is not None:
            return escalation.issue
        if request.pr is not None:
            return request.pr
        raise FactoryError(
            ErrorCode.INPUT_INVALID,
            "post_on: the copy needs an issue or a pull request; name its URL, or link an Escalation",
        )

    def _post_copy(
        self, number: int, key: str, request: RecordDecisionRequest, escalation: Escalation | None
    ) -> Comment:
        """The one `gh issue comment`: the User's words, under the Agent's header and marker (github.md)."""
        options = escalation.options if escalation is not None else ()
        reply = reply_number(request.user_words, len(options))
        chosen = options[reply - 1] if reply is not None else None
        text = copy_text(request.question, request.user_words, request.where, chosen, request.approves)
        body = body_for(
            text,
            display_name_of(request.agent_id, self._sessions.sessions()),
            request.role,
            request.agent_id,
            key,
        )
        return self._github.comment(number, body)


def names_keep_paused(words: str) -> bool:
    """True when the answer names the keep option, with no negation before it.

    The decision record carries the User's text, not an option id, so the known labels are matched
    whole (`\\b`), and a keep verb just before "paused" is the paraphrase of the same choice. A negator
    before the choice ("do not leave ...") or the word "unpaused" is no instruction.
    """
    normalized = " ".join(words.split()).casefold()
    label = re.search(rf"\b{re.escape(KEEP_PAUSED_OPTION.casefold())}\b", normalized)
    keep = re.search(r"\b(?:keep|leave|stay|hold)\b[^.?!]{0,40}\bpaused\b", normalized)
    match = label or keep
    if match is None:
        return False
    before = normalized[: match.start()]
    return re.search(r"\b(?:not|never|no|don't|cannot|can't)\b", before) is None
