import pytest

from celestia.shared.domain.rules.prompt_draft import prompt_has_draft

# `capture-pane -p -e` keeps the SGR codes: the empty prompt's hint is drawn dim or grey.
DIM_HINT = "❯ \x1b[2mAsk Claude to build a feature…\x1b[0m"
GREY_HINT = "❯ \x1b[90mAsk Claude…\x1b[0m"


@pytest.mark.parametrize(
    ("captured", "expected"),
    [
        (DIM_HINT, False),
        (GREY_HINT, False),
        ("❯ \n", False),
        ("some tool output\n❯ ", False),
        ("no prompt line at all\n", True),
        ("❯ fix the failing test\n", True),
        ("❯  a\n", True),
        ("❯ \x1b[2mhint\x1b[0m fix it\n", True),
        ("❯ \x1b[2mhint\x1b[22mhand\n", True),
        ("❯ \x1b[1m\x1b[2mstill only a hint\x1b[0m\n", False),
        ("❯ first draft\n❯ second\n", True),
        ("❯ \x1b[2mhint\x1b[0m\n❯ typed\n", True),
    ],
    ids=[
        "dim-hint",
        "grey-hint",
        "empty",
        "empty-after-output",
        "no-prompt",
        "typed",
        "typed-one-character",
        "typed-after-hint",
        "typed-after-dim-off",
        "bold-dim-hint",
        "last-line-wins",
        "typed-on-last-line",
    ],
)
def test_should_tell_a_draft_from_a_hint_when_the_prompt_line_is_read(captured, expected):
    # Arrange
    target = prompt_has_draft

    # Act
    result = target(captured)

    # Assert
    assert result is expected
