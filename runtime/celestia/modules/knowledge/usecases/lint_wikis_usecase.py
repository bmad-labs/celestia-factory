"""FR-22: the daily Wiki lint, and the one notice each finding earns.

The Operations Director reads the Factory Wiki and fixes it; a Lab Wiki belongs to that Lab and the
Delivery Manager, so a Lab problem reaches the Delivery Manager as one notice and the Operations Director
never writes there. The pass runs once a local day: `registry/wiki-lint.json` holds the day it covered.
"""

import hashlib
import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.knowledge.models.presenters.wiki_lint_presenter import WikiLintPresenter
from celestia.modules.knowledge.models.requests.lint_wikis_request import LintWikisRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.wiki_lint_day_repository import WikiLintDayRepository
from celestia.shared.domain.repositories.wiki_repository import WikiRepository
from celestia.shared.domain.rules.inbox import ITEM, NOTICE, RUNNER, inbox_log, summary
from celestia.shared.domain.rules.wiki import FACTORY_FOLDER, INDEX_PAGE
from celestia.shared.domain.rules.wiki_lint import WikiProblem, lint_wiki
from celestia.utils.factory_error import FactoryError

# Ten findings per wiki per run: one notice is one inbox line, so a wiki whose index broke under a bulk
# write would otherwise bury every other item. The first ten findings are enough to show the fault, and
# the next day's pass carries the rest while the pages stay broken.
NOTICE_CAP = 10

OPERATIONS_DIRECTOR = str(Role.OPERATIONS_DIRECTOR)
DELIVERY_MANAGER = str(Role.DELIVERY_MANAGER)
# The record key's `requestId` is capped at 128 characters, and a page name plus a link target passes that.
# Twelve hex characters of a digest over the finding keep the key short and still apart per finding; 12
# rather than 8 stays collision-free for the hundreds of findings a day can hold (birthday bound ~7e9).
DIGEST_LENGTH = 12
_SEPARATOR = "\x1f"

logger = logging.getLogger(__name__)


class LintWikisUseCase:
    """`loop`: lint the Factory Wiki and every Lab Wiki once a local day, and tell the wiki's owner."""

    def __init__(
        self,
        records: RecordRepository,
        wiki: WikiRepository,
        days: WikiLintDayRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._wiki = wiki
        self._days = days
        self._bus = bus
        self._now = now

    def execute(self, request: LintWikisRequest) -> WikiLintPresenter:
        now = self._now()
        today = now.astimezone().date().isoformat()
        if self._days.day() == today:
            return WikiLintPresenter(0, 0)
        by_folder = {folder: self._findings(folder) for folder in self._wiki.folders()}
        if by_folder and all(problems is not None for problems in by_folder.values()):
            self._days.save(today)
        notices = self._notices(by_folder, today, now)
        found = sum(len(problems or ()) for problems in by_folder.values())
        return WikiLintPresenter(found, notices)

    def _findings(self, folder: str) -> tuple[WikiProblem, ...] | None:
        """The problems of one Wiki, as `(page name, text)` pairs; None when a read failed."""
        try:
            names = self._wiki.page_names(folder)
            texts = {name: self._wiki.page_text(folder, name) or "" for name in names}
            texts[INDEX_PAGE] = self._wiki.page_text(folder, INDEX_PAGE) or ""
        except (FactoryError, OSError, ValueError) as error:
            logger.warning(
                "%s did not read, so the day is not recorded and the next loop retries: %r", folder, error
            )
            return None
        return lint_wiki(tuple(texts.items()))

    def _notices(
        self, by_folder: dict[str, tuple[WikiProblem, ...] | None], today: str, now: datetime
    ) -> int:
        """One `notice` per finding to the wiki's owner, at most `NOTICE_CAP` per wiki."""
        woken: list[str] = []
        written = 0
        for folder, problems in by_folder.items():
            agent_id = OPERATIONS_DIRECTOR if folder == FACTORY_FOLDER else DELIVERY_MANAGER
            for problem in (problems or ())[:NOTICE_CAP]:
                if not self._write_item(folder, problem, agent_id, today, now):
                    continue
                written += 1
                if agent_id not in woken:
                    woken.append(agent_id)
        self._wake(woken)
        return written

    def _write_item(
        self, folder: str, problem: WikiProblem, agent_id: str, today: str, now: datetime
    ) -> bool:
        """Append one notice; a refused write is logged, and the next day's pass writes it again."""
        record = Record.create(
            RUNNER,
            ITEM,
            f"runner:wiki-lint:{today}:{folder}:{_digest(problem)}",
            {
                "to": agent_id,
                "item": NOTICE,
                "ref": f"{folder}/{problem.page}",
                "summary": summary(problem.detail),
            },
            now,
        )
        try:
            self._records.append(inbox_log(agent_id), record)
        except (FactoryError, OSError) as error:
            logger.warning("%s: a wiki notice did not write: %s", agent_id, error)
            return False
        return True

    def _wake(self, agent_ids: list[str]) -> None:
        """Ring each Agent that gained an item; a failed wake leaves it for the tick."""
        for agent_id in agent_ids:
            try:
                self._bus.execute(WakeAgentCommand(agent_id, NOTICE))
            except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
                logger.warning("%s: the wiki lint wake failed: %r", agent_id, error)


def _digest(problem: WikiProblem) -> str:
    """Twelve hex over the finding: its page, kind and target, so two of a kind stay two notices."""
    parts = _SEPARATOR.join((problem.page, problem.kind, problem.target))
    return hashlib.sha256(parts.encode("utf-8")).hexdigest()[:DIGEST_LENGTH]
