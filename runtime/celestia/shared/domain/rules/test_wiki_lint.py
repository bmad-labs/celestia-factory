from celestia.shared.domain.rules.wiki_lint import (
    HEADING_REPEATED,
    INDEX_DUPLICATE,
    INDEX_EXTRA,
    INDEX_MISSING,
    LINK_MISSING,
    heading_problems,
    index_problems,
    link_problems,
    lint_wiki,
)

INDEX = "index.md"
PAGES = ["a.md"]


def _kinds(problems):
    return [problem.kind for problem in problems]


def test_should_name_every_page_the_index_leaves_out_when_the_index_is_linted():
    # Arrange
    target = (("# Index\n\n- [a.md](a.md)\n"), ["a.md", "b.md"])

    # Act
    problems = index_problems(*target)

    # Assert
    assert [(problem.page, problem.kind) for problem in problems] == [("b.md", INDEX_MISSING)]


def test_should_name_an_entry_with_no_page_when_the_index_is_linted():
    # Arrange
    target = ("# Index\n\n- [a.md](a.md)\n- [gone.md](gone.md)\n", PAGES)

    # Act
    problems = index_problems(*target)

    # Assert
    assert [(problem.page, problem.kind) for problem in problems] == [("gone.md", INDEX_EXTRA)]


def test_should_name_a_page_listed_twice_when_the_index_is_linted():
    # Arrange
    target = ("# Index\n\n- [a.md](a.md)\n- [a.md](a.md)\n", PAGES)

    # Act
    problems = index_problems(*target)

    # Assert
    assert [(problem.page, problem.kind) for problem in problems] == [("a.md", INDEX_DUPLICATE)]


def test_should_answer_no_problem_when_the_index_lists_every_page_once():
    # Arrange
    target = ("# Index\n\n- [a.md](a.md)\n- [testing/b.md](testing/b.md)\n", ["a.md", "testing/b.md"])

    # Act
    problems = index_problems(*target)

    # Assert
    assert problems == ()


def test_should_name_a_relative_link_with_no_page_when_a_page_is_linted():
    # Arrange
    target = ("a.md", "# A\n\nSee [b](testing/b.md) and [c](c.md#part).\n", ["a.md", "testing/b.md"])

    # Act
    problems = link_problems(*target)

    # Assert
    assert [(problem.page, problem.kind) for problem in problems] == [("a.md", LINK_MISSING)]
    assert "c.md" in problems[0].detail


def test_should_ignore_a_remote_link_an_anchor_and_the_runners_own_files_when_a_page_is_linted():
    # Arrange
    text = (
        "# A\n\n[http](https://example.com/x.md) [https](https://example.com/y.md) "
        "[jump](#part) [index](index.md) [log](log.md) [abs](/docs/z.md)\n"
    )
    target = ("a.md", text, PAGES)

    # Act
    problems = link_problems(*target)

    # Assert
    assert problems == ()


def test_should_name_the_second_page_when_two_pages_share_their_first_heading():
    # Arrange
    target = [("a.md", "# Seed user\n\nOne.\n"), ("b.md", "# seed USER\n\nTwo.\n")]

    # Act
    problems = heading_problems(target)

    # Assert
    assert _kinds(problems) == [HEADING_REPEATED]
    assert problems[0].page == "b.md"
    assert "a.md" in problems[0].detail


def test_should_compare_a_heading_whatever_its_case_when_two_pages_are_read():
    # Arrange
    target = [("a.md", "# Testing\n\nOne.\n"), ("b.md", "# Delivery\n\nTwo.\n")]

    # Act
    problems = heading_problems(target)

    # Assert
    assert problems == ()


def test_should_read_every_check_over_the_pages_and_the_index_when_a_wiki_is_linted():
    # Arrange
    target = [
        ("a.md", "# Seed\n\nSee [gone](gone.md).\n"),
        ("b.md", "# seed\n"),
        (INDEX, "# Index\n\n- [a.md](a.md)\n"),
    ]

    # Act
    problems = lint_wiki(target)

    # Assert
    assert _kinds(problems) == [INDEX_MISSING, LINK_MISSING, HEADING_REPEATED]
    assert [problem.page for problem in problems] == ["b.md", "a.md", "b.md"]


def test_should_resolve_a_link_from_the_pages_own_folder_when_a_page_is_linted():
    # Arrange
    target = (
        "testing/a.md",
        "# A\n\nSee [b](b.md) and [up](../notes.md).\n",
        ["testing/a.md", "testing/b.md", "notes.md"],
    )

    # Act
    problems = link_problems(*target)

    # Assert
    assert problems == ()


def test_should_name_the_resolved_page_when_a_relative_link_names_none():
    # Arrange
    target = ("testing/a.md", "# A\n\nSee [b](notes/b.md).\n", ["testing/a.md", "testing/b.md"])

    # Act
    problems = link_problems(*target)

    # Assert
    assert problems[0].target == "testing/notes/b.md"
    assert "testing/notes/b.md" in problems[0].detail
