import pytest

from celestia.shared.domain.rules.wiki_publish import (
    wiki_branch,
    wiki_digest,
    wiki_key,
    wiki_publish_only,
)

PREFIX = "docs/wiki/"


def test_should_answer_none_when_every_path_is_under_the_prefix():
    # Arrange
    paths = ("docs/wiki/index.md", "docs/wiki/testing/seed-user.md", "docs/wiki/log.md")

    # Act
    result = wiki_publish_only(paths, PREFIX)

    # Assert
    assert result is None


def test_should_name_the_first_path_outside_the_prefix_when_the_publish_changes_one():
    # Arrange
    paths = ("docs/wiki/index.md", "docs/priorities.md", "src/auth/login.py")

    # Act
    result = wiki_publish_only(paths, PREFIX)

    # Assert
    assert result == "docs/priorities.md"


def test_should_refuse_a_sibling_folder_that_only_shares_the_prefix_text_when_it_is_named():
    # Arrange
    paths = ("docs/wiikipedia.md",)

    # Act
    result = wiki_publish_only(paths, PREFIX)

    # Assert
    assert result == "docs/wiikipedia.md"


@pytest.mark.parametrize("prefix", ("docs/wiki", "docs/wiki/", "/docs/wiki/"))
def test_should_accept_the_prefix_with_or_without_slashes_when_the_path_is_under_it(prefix):
    # Arrange
    paths = ("docs/wiki/index.md",)

    # Act
    result = wiki_publish_only(paths, prefix)

    # Assert
    assert result is None


def test_should_refuse_every_path_when_the_prefix_is_empty():
    # Arrange
    paths = ("docs/wiki/index.md",)

    # Act
    result = wiki_publish_only(paths, "")

    # Assert
    assert result == "docs/wiki/index.md"


def test_should_answer_the_day_branch_when_the_branch_is_named():
    # Arrange
    day = "2026-11-08"

    # Act
    result = wiki_branch(day)

    # Assert
    assert result == "wiki/2026-11-08"


def test_should_answer_the_date_and_sha_key_when_the_key_is_named():
    # Arrange
    day, sha = "2026-11-08", "abc1234"

    # Act
    result = wiki_key(day, sha)

    # Assert
    assert result == "wiki:2026-11-08:abc1234"


def test_should_answer_the_same_digest_when_the_pages_read_in_another_order():
    # Arrange
    first = {"index.md": "# Index\n", "testing/a.md": "# A\n"}
    second = {"testing/a.md": "# A\n", "index.md": "# Index\n"}

    # Act
    result = wiki_digest(first)

    # Assert
    assert result == wiki_digest(second)


def test_should_answer_another_digest_when_a_page_text_changes():
    # Arrange
    before = {"index.md": "# Index\n", "testing/a.md": "# A\n"}
    after = {"index.md": "# Index\n", "testing/a.md": "# A changed\n"}

    # Act
    result = wiki_digest(before)

    # Assert
    assert result != wiki_digest(after)


def test_should_answer_another_digest_when_a_page_moves():
    # Arrange
    here = {"testing/a.md": "# A\n"}
    there = {"testing/b.md": "# A\n"}

    # Act
    result = wiki_digest(here)

    # Assert
    assert result != wiki_digest(there)


def test_should_answer_the_known_digest_when_the_pages_are_read():
    # Arrange
    pages = {"index.md": "# Index\n"}

    # Act
    result = wiki_digest(pages)

    # Assert
    assert result == "21715c9d403e4a5eb7bc73fb26f68fc4134b34b0b5b75350d07019671a586d86"
