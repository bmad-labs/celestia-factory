import pytest

from celestia.shared.domain.rules.login_code_shape import login_code_shape


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (None, False),
        ("", False),
        ("   \n\t  ", False),
        ("code", True),
        ("  example-code\n", True),
        ("code-ø", True),
        ("x", True),
        ("x" * 512, True),
        ("x" * 513, False),
        ("not a code", False),
        ("line\nbreak", False),
        ("tab\there", False),
        ("nul\x00here", False),
        ("escape\x1bhere", False),
        ("del\x7fhere", False),
        ("co\u00a0de", False),
        ("co\u2028de", False),
        ("co\x85de", False),
        ("co\u3000de", False),
        ("\u200b", False),
        ("\ufeff", False),
        ("\u202e", False),
        ("\ud800", False),
        ("between 2026 and 2027", False),
        ("单击Copy code按钮", False),
        ("\ufffd\ufffd", False),
    ],
    ids=[
        "none",
        "empty",
        "blank",
        "token",
        "trimmed-token",
        "non-ascii-code",
        "one-char",
        "512-chars",
        "513-chars",
        "internal-space",
        "internal-newline",
        "internal-tab",
        "nul",
        "escape",
        "del",
        "nbsp-in-token",
        "line-separator-in-token",
        "c1-next-line-in-token",
        "ideographic-space-in-token",
        "zero-width-space",
        "bom",
        "bidi-override",
        "lone-surrogate",
        "prose",
        "non-code-text",
        "replacement-char",
    ],
)
def test_should_answer_whether_the_value_has_login_code_shape_when_checked(text, expected):
    # Arrange
    target = login_code_shape

    # Act
    result = target(text)

    # Assert
    assert result is expected
