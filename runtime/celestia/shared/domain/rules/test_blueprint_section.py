import hashlib
import re
from pathlib import Path

import pytest

from celestia.shared.domain.rules.blueprint_section import section_hash, slug

SPINE = (
    Path(__file__).resolve().parents[5]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "ARCHITECTURE-SPINE.md"
)
AD_19 = "ad-19--every-story-names-the-blueprint-sections-it-implements"


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


DOCUMENT = """\
# Blueprint

## FR-12 Login

The login form.

### Detail

Nested text.

## FR-14 Reset

Reset text."""
LOGIN = """\
## FR-12 Login

The login form.

### Detail

Nested text."""
RESET = """\
## FR-14 Reset

Reset text."""


@pytest.mark.parametrize(
    ("heading", "expected"),
    [
        ("FR-12 Login", "fr-12-login"),
        ("Reset ##", "reset"),
        ("C++ & Rust", "c--rust"),
        ("Snake_case 2.5", "snake_case-25"),
        ("  Spaced  ", "spaced"),
        ("UPPER", "upper"),
        ("", ""),
    ],
)
def test_should_answer_the_github_slug_when_a_heading_text_is_slugged(heading, expected):
    # Arrange
    text = heading

    # Act
    anchor = slug(text)

    # Assert
    assert anchor == expected


def test_should_hash_the_section_to_the_next_heading_when_a_nested_heading_sits_inside():
    # Arrange
    section = LOGIN

    # Act
    digest = section_hash(DOCUMENT, "fr-12-login")

    # Assert
    assert digest == _digest(section)


def test_should_ship_a_64_lowercase_hex_digest_when_the_section_is_hashed():
    # Arrange
    expected = re.compile(r"^[0-9a-f]{64}$")

    # Act
    digest = section_hash(DOCUMENT, "fr-12-login")

    # Assert
    assert expected.match(digest)


def test_should_keep_the_digest_stable_when_the_supported_whitespace_differs():
    # Arrange
    untidy = "## FR-12 Login  \n\n\n\nThe login form.   \n\n### Detail\n\nNested text.  \n\n\n"

    # Act
    digest = section_hash(untidy, "fr-12-login")

    # Assert
    assert digest == section_hash(DOCUMENT, "fr-12-login")


def test_should_change_the_digest_when_the_section_text_changes():
    # Arrange
    edited = DOCUMENT.replace("Nested text.", "Other text.")

    # Act
    digest = section_hash(edited, "fr-12-login")

    # Assert
    assert digest != section_hash(DOCUMENT, "fr-12-login")


def test_should_end_the_section_at_its_own_level_when_the_next_heading_is_the_same_level():
    # Arrange
    section = RESET

    # Act
    digest = section_hash(DOCUMENT, "fr-14-reset")

    # Assert
    assert digest == _digest(section)


def test_should_end_the_section_at_a_higher_level_when_a_top_heading_follows():
    # Arrange
    document = "# One\n\n## Two\n\nText.\n\n# Three\n\nOther.\n"
    section = "# One\n\n## Two\n\nText."

    # Act
    digest = section_hash(document, "one")

    # Assert
    assert digest == _digest(section)


def test_should_read_to_the_end_when_the_section_is_last():
    # Arrange
    document = "## Last\n\nText.\n\n\n"
    section = "## Last\n\nText."

    # Act
    digest = section_hash(document, "last")

    # Assert
    assert digest == _digest(section)


def test_should_raise_when_no_heading_has_the_anchor():
    # Arrange
    target = section_hash

    # Act
    act = lambda: target(DOCUMENT, "fr-99-missing")

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "fr-99-missing" in str(raised.value)


def test_should_read_an_indented_heading_when_it_has_three_spaces():
    # Arrange
    document = "## A\n\nText.\n\n   ## B\n\nMore.\n"
    section = "## A\n\nText."

    # Act
    digest = section_hash(document, "a")

    # Assert
    assert digest == _digest(section)
    assert section_hash(document, "b") == _digest("   ## B\n\nMore.")


def test_should_read_a_four_space_indent_as_text_when_it_is_not_a_heading():
    # Arrange
    document = "## A\n\nText.\n\n    ## B\n\nMore.\n"
    section = "## A\n\nText.\n\n    ## B\n\nMore."

    # Act
    digest = section_hash(document, "a")

    # Assert
    assert digest == _digest(section)


def test_should_drop_the_closing_hash_run_when_the_heading_has_one():
    # Arrange
    document = "## Reset ##\n\nBody.\n"

    # Act
    digest = section_hash(document, "reset")

    # Assert
    assert digest == _digest("## Reset ##\n\nBody.")


def test_should_hold_no_heading_after_an_unterminated_fence_when_the_fence_never_closes():
    # Arrange
    document = "## A\n\n```\n## Hidden\n"
    target = section_hash

    # Act
    act = lambda: target(document, "hidden")

    # Assert
    with pytest.raises(ValueError):
        act()
    assert target(document, "a") == _digest("## A\n\n```\n## Hidden")


def test_should_hold_the_heading_inside_when_the_closing_fence_is_shorter():
    # Arrange
    document = "## A\n\n````\n## Hidden\n```\n## B\n\nText.\n"
    target = section_hash

    # Act
    act = lambda: target(document, "b")

    # Assert
    with pytest.raises(ValueError):
        act()


def test_should_close_the_fence_when_the_closing_fence_is_longer():
    # Arrange
    document = "## A\n\n```\n## Hidden\n`````\n## B\n\nText.\n"
    section = "## B\n\nText."

    # Act
    digest = section_hash(document, "b")

    # Assert
    assert digest == _digest(section)


def test_should_hold_the_heading_inside_when_the_fence_character_differs():
    # Arrange
    document = "## A\n\n```\n## Hidden\n~~~\n## B\n\nText.\n"
    target = section_hash

    # Act
    act = lambda: target(document, "b")

    # Assert
    with pytest.raises(ValueError):
        act()


def test_should_hash_the_ad_19_section_when_the_spine_is_read():
    # Arrange
    document = SPINE.read_text(encoding="utf-8")

    # Act
    digest = section_hash(document, AD_19)

    # Assert
    assert re.fullmatch(r"[0-9a-f]{64}", digest)
