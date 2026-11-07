"""FR-22: the three lint checks the daily run makes over a Wiki.

A Wiki is written in steps: a page lands, its `log.md` line follows, then `index.md` lists it. A crash
between the steps leaves an index that names a page which is gone, or a page the index never learned. A
relative link to a page that is not there, and two pages that teach under one heading, are the other two
ways a Wiki stops being readable. These are the pure rules; the module writes the notices.
"""

import posixpath
import re
from collections.abc import Sequence
from dataclasses import dataclass

from celestia.shared.domain.rules.wiki import INDEX_PAGE, LOG_PAGE

INDEX_MISSING = "index-missing"
INDEX_EXTRA = "index-extra"
INDEX_DUPLICATE = "index-duplicate"
LINK_MISSING = "link-missing"
HEADING_REPEATED = "heading-repeated"

_LINK = re.compile(r"\[[^\]]*\]\((?P<target>[^)\s]+)\)")
_H1 = re.compile(r"^#\s+(?P<title>.+?)\s*#*\s*$")
_FRAGMENT = "#"
_REMOTE_PREFIXES = ("http://", "https://", "mailto:")
_MARKDOWN = ".md"


@dataclass(frozen=True)
class WikiProblem:
    """One thing wrong with one Wiki: the page it belongs to, and the one line that names it.

    `target` is the page, index entry or link the finding is about. Two findings of one kind on one page
    differ only in it, so it is what keeps their notices apart.
    """

    page: str
    kind: str
    detail: str
    target: str


def lint_wiki(pages: Sequence[tuple[str, str]]) -> tuple[WikiProblem, ...]:
    """Every problem of one Wiki, from its pages and its `index.md`, named `(page name, text)`."""
    texts = dict(pages)
    names = tuple(sorted(name for name in texts if name not in (INDEX_PAGE, LOG_PAGE)))
    problems = [
        *index_problems(texts.get(INDEX_PAGE, ""), names),
        *(problem for name in names for problem in link_problems(name, texts[name], names)),
        *heading_problems([(name, texts[name]) for name in names]),
    ]
    return tuple(problems)


def index_problems(index: str, names: Sequence[str]) -> tuple[WikiProblem, ...]:
    """`index.md` entries the Wiki does not hold, pages it leaves out, and entries it repeats."""
    listed = list(_targets(index))
    problems: list[WikiProblem] = []
    for page in names:
        if page not in listed:
            problems.append(
                WikiProblem(
                    page,
                    INDEX_MISSING,
                    f"index.md does not list {page}; write the page again to rebuild the index",
                    page,
                )
            )
    seen: set[str] = set()
    for page in listed:
        if page not in names:
            problems.append(
                WikiProblem(
                    page,
                    INDEX_EXTRA,
                    f"index.md lists {page}, which is not a page of this wiki",
                    page,
                )
            )
        elif page in seen:
            problems.append(WikiProblem(page, INDEX_DUPLICATE, f"index.md lists {page} twice", page))
        seen.add(page)
    return tuple(problems)


def link_problems(name: str, text: str, names: Sequence[str]) -> tuple[WikiProblem, ...]:
    """A relative `.md` link of one page that names no page of this Wiki."""
    problems: list[WikiProblem] = []
    for target in _targets(text):
        page = _resolve(name, target)
        if page in names:
            continue
        problems.append(
            WikiProblem(
                name,
                LINK_MISSING,
                f"{name} links to {page}, which is not a page of this wiki",
                page,
            )
        )
    return tuple(problems)


def heading_problems(pages: Sequence[tuple[str, str]]) -> tuple[WikiProblem, ...]:
    """Two pages whose first H1 reads the same, compared case-folded."""
    firsts: dict[str, str] = {}
    problems: list[WikiProblem] = []
    for name, text in pages:
        heading = _first_heading(text)
        if heading is None:
            continue
        key = heading.casefold()
        earlier = firsts.setdefault(key, name)
        if earlier != name:
            problems.append(
                WikiProblem(
                    name,
                    HEADING_REPEATED,
                    f'{name} and {earlier} share the heading "{heading}"',
                    earlier,
                )
            )
    return tuple(problems)


def _targets(text: str) -> tuple[str, ...]:
    """Every page a text links to: relative `.md` targets, without a fragment.

    A link to `index.md` or `log.md` is dropped: the runner writes those two, so a page naming one
    cannot point at a page that is missing. An `http(s)` link, an anchor and any other scheme is not a
    page of this Wiki.
    """
    targets: list[str] = []
    for match in _LINK.finditer(text):
        target = match["target"]
        if target.startswith(_REMOTE_PREFIXES) or target.startswith((_FRAGMENT, "/")):
            continue
        page = target.split(_FRAGMENT, 1)[0]
        if not page.endswith(_MARKDOWN) or page in (INDEX_PAGE, LOG_PAGE):
            continue
        targets.append(page)
    return tuple(targets)


def _resolve(name: str, target: str) -> str:
    """The page a relative link of `name` names: `testing/a.md` + `b.md` is `testing/b.md`."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(name), target))


def _first_heading(text: str) -> str | None:
    for line in text.splitlines():
        match = _H1.match(line)
        if match is not None:
            return match["title"]
    return None
