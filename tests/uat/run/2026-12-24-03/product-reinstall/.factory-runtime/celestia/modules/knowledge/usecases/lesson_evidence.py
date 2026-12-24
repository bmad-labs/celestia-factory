"""FR-22: the one evidence check `wiki propose` and `wiki write` both run before either writes.

A lesson stands on evidence the Factory can see: a `decision.recorded` of this repo, an issue the User
filed, or a merged PR that passed all its checks. A link the check cannot resolve is refused, so a lesson
never carries a claim nobody can follow.
"""

from celestia.shared.domain.apis.github_api import GitHubApi
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.decision import DECISIONS_LOG
from celestia.shared.domain.rules.lesson_evidence import (
    DECISION,
    ISSUE,
    PULL,
    EvidenceLink,
    all_checks_passed,
    evidence_links,
)
from celestia.shared.domain.rules.wiki import lesson_sections
from celestia.shared.domain.types.github_repo import GitHubRepo

EVIDENCE_KINDS = "a Decision Record id, an issue the User filed, or a merged PR that passed all checks"


class LessonEvidence:
    """The lesson check of a Wiki page or a Wiki Proposal: why a lesson has no evidence, or None."""

    def __init__(
        self,
        records: RecordRepository,
        github: GitHubApi,
        config: ConfigRepository,
        repo: GitHubRepo,
    ) -> None:
        self._records = records
        self._github = github
        self._config = config
        self._repo = repo

    def refusal(self, text: str, evidence: tuple[str, ...] = ()) -> str | None:
        """Why a lesson of `text` lacks evidence, or None when every lesson stands on one.

        `evidence` is the proposal's own refs; a page has no such field and carries its links in the text.
        """
        sections = lesson_sections(text)
        if not sections:
            return None
        decisions = self._decisions()
        for section in sections:
            links = evidence_links(section.body, self._repo) + evidence_links(" ".join(evidence), self._repo)
            if not links:
                return f'the lesson "{section.heading}" has no evidence; link {EVIDENCE_KINDS}'
            problem: str | None = None
            for link in links:
                problem = self._problem(link, decisions)
                if problem is None:
                    break
            if problem is not None:
                return f'the lesson "{section.heading}" {problem}'
        return None

    def _problem(self, link: EvidenceLink, decisions: frozenset[str]) -> str | None:
        if link.kind == DECISION:
            return None if link.text in decisions else f"names {link.text}, which is not a Decision Record"
        if link.kind == ISSUE:
            login = self._config.load().factory.user_github_login
            return (
                None
                if self._github.issue_author(link.number) == login
                else f"names {link.text}, which is not an issue the User filed"
            )
        if link.kind == PULL:
            pull = self._github.read_pr(link.number)
            passed = pull.merged_at is not None and all_checks_passed(self._github.check_runs(pull.head_sha))
            return None if passed else f"names {link.text}, which is not a merged PR that passed all checks"
        return f"names {link.text}, which is not evidence"

    def _decisions(self) -> frozenset[str]:
        return frozenset(record.id for record in self._records.records(DECISIONS_LOG))
