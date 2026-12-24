"""The Factory Wiki as one `(page name, text)` map: what a publish copies and what its digest covers.

Both files live in the `publishing` module, so the digest gate and the copy read the Wiki the same way:
`index.md`, `log.md` and every topic page, and no Lab Wiki and nothing under `archive/`, which is the
`.factory/` history the published tree does not carry (D17, 06-data-modeling).
"""

from celestia.shared.domain.repositories.wiki_repository import WikiRepository
from celestia.shared.domain.rules.wiki import FACTORY_FOLDER, INDEX_PAGE, LOG_PAGE

# The runner's own Wiki files, beside the topic pages `page_names` answers.
RUNNER_PAGES = (INDEX_PAGE, LOG_PAGE)


def factory_wiki_pages(wiki: WikiRepository) -> dict[str, str]:
    """Every page a publish copies, by name inside the Wiki folder; a page that does not read is skipped."""
    pages = {
        name: text for name in wiki.page_names(FACTORY_FOLDER) if (text := _page(wiki, name)) is not None
    }
    for name in RUNNER_PAGES:
        text = _page(wiki, name)
        if text is not None:
            pages[name] = text
    return pages


def _page(wiki: WikiRepository, name: str) -> str | None:
    return wiki.page_text(FACTORY_FOLDER, name)
