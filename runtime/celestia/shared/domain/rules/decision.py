"""The one record that counts as the User's answer, and the copy the User can correct (FR-18, AD-14).

Every Role that hears the User say something runs `celestia decision record`; the words go into
`.factory/decisions.jsonl`, and a copy on the issue or PR shows the User what the Factory wrote down. A
message between Agents that says "the User said yes" is not a Decision Record and approves nothing.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from celestia.shared.domain.entities.record import Record

DECISIONS_LOG = "decisions.jsonl"
DECISION = "decision.recorded"
# The fields the copy shows: the answer first, then the question, then where the User said it.
COPY_TITLE = "**The User's answer, recorded**"
COPY_WHERE = "**Said at:** "
# `P_DECISION` link fields: a call that names one carries it, and the record carries no empty field.
LINK_FIELDS = ("escalation_id", "pr", "sha", "work_unit", "approves")
# The two subjects whose answer approves a Plan PR's split (FR-5, AD-16 step 2).
PLAN_SUBJECTS = ("split", "new-epic")
# The subject whose answer approves merging one Silver PR at the graded SHA (AD-16 step 1, FR-33).
SILVER_SUBJECT = "silver-pr"


def copy_text(
    question: str, user_words: str, where: str, chosen: str | None = None, approves: bool | None = None
) -> str:
    """The copy posted on the issue or PR: the User's own words first, so a wrong record is easy to see.

    `chosen` is the reply a bare number names: "2" alone would not show the User what was recorded.
    `approves` says whether the Factory may merge on this answer; None is an answer about no merge.
    """
    quoted = "\n".join(f"> {line}" for line in user_words.strip().splitlines())
    meaning = [f"**This means:** {chosen}", ""] if chosen else []
    if approves is not None:
        meaning += [f"**Counts as your approval:** {'yes' if approves else 'no'}", ""]
    return "\n".join(
        [COPY_TITLE, "", quoted, "", *meaning, f"**Question:** {question}", "", f"{COPY_WHERE}{where}"]
    )


def decision_fields(
    subject: str,
    question: str,
    user_words: str,
    where: str,
    links: Mapping[str, Any],
) -> dict[str, Any]:
    """The `P_DECISION` fields of one record, the copy's URL aside: it is minted on GitHub."""
    fields: dict[str, Any] = {
        "subject": subject,
        "question": question,
        "user_words": user_words,
        "where": where,
    }
    fields.update({name: links[name] for name in LINK_FIELDS if links.get(name) is not None})
    return fields


def same_decision(record: Record, agent_id: str, fields: Mapping[str, Any]) -> bool:
    """True when a record with this request id already holds this same decision (a retry, not a reuse).

    The copy's URL is left out: it is minted on GitHub, and a retry finds the same comment by its key.
    """
    expected = {name: value for name, value in fields.items() if name != "copy_url"}
    stored = {name: value for name, value in record.fields.items() if name != "copy_url"}
    return record.kind == DECISION and record.agent == agent_id and stored == expected


def approves_plan(records: Iterable[Record], pr: int, sha: str, work_unit: str) -> Record | None:
    """The User's approval of that Plan PR, at that head SHA, for that unit, or None.

    A `split` or `new-epic` record always names its Plan PR and head, so the approval covers the SHA the
    User read (FR-5, FR-18); a record for another PR, head or unit approves nothing.
    """
    return _approval(
        record
        for record in records
        if record.kind == DECISION
        and record.fields.get("subject") in PLAN_SUBJECTS
        and record.fields.get("pr") == pr
        and record.fields.get("sha") == sha
        and record.fields.get("work_unit") == work_unit
    )


def approves_silver(records: Iterable[Record], pr: int, sha: str) -> Record | None:
    """The User's approval of merging that Silver PR at that graded SHA, or None (AD-16 step 1)."""
    return _approval(
        record
        for record in records
        if record.kind == DECISION
        and record.fields.get("subject") == SILVER_SUBJECT
        and record.fields.get("pr") == pr
        and record.fields.get("sha") == sha
    )


def refuses_silver(records: Iterable[Record], pr: int, sha: str) -> bool:
    """Whether the User's newest answer about merging that PR at that graded SHA is not an approval."""
    answered = [
        record
        for record in records
        if record.kind == DECISION
        and record.fields.get("subject") == SILVER_SUBJECT
        and (record.fields.get("pr"), record.fields.get("sha")) == (pr, sha)
    ]
    return bool(answered) and _approval(answered) is None


def _approval(answers: Iterable[Record]) -> Record | None:
    """The newest of these answers when it approves, else None: a later "no" takes an earlier "yes" back.

    A record from before the `approves` field holds none, and every such record was an approval.
    """
    newest = next(reversed(tuple(answers)), None)
    return newest if newest is not None and newest.fields.get("approves") is not False else None
