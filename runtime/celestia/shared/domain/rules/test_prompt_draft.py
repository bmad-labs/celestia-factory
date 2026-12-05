import pytest

from celestia.shared.domain.rules.prompt_draft import prompt_has_draft, prompt_line_text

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


def test_should_read_no_text_when_the_hint_is_the_only_visible_line():
    # Arrange
    captured = DIM_HINT

    # Act
    result = prompt_line_text(captured)

    # Assert
    assert result == ""


def test_should_keep_only_the_typed_text_when_a_hint_sits_beside_it():
    # Arrange
    captured = "❯ \x1b[2mhint\x1b[0m fix it"

    # Act
    result = prompt_line_text(captured)

    # Assert
    assert result == "fix it"


def test_should_keep_every_line_when_the_draft_wraps():
    # Arrange
    captured = "❯ rm -rf build\n  && git push --force\n"

    # Act
    result = prompt_line_text(captured)

    # Assert
    assert result == "rm -rf build\n&& git push --force"


def test_should_answer_none_when_the_capture_holds_no_prompt_line():
    # Arrange
    captured = "the prompt scrolled away"

    # Act
    result = prompt_line_text(captured)

    # Assert
    assert result is None


REAL_BOX = (
    "──── Nahida ─\n"
    "❯ rm -rf build\n"
    "  && git push --force\n"
    "────────────────────────────────────\n"
    "  Nahida · $0.08 · ctx 6 · 5h 1\n"
    "  ⏵⏵ accept edits on (shift+tab to cycle) · gh auth login for PR status\n"
)


def test_should_stop_at_the_closing_rule_and_drop_the_footer_when_the_real_box_is_read():
    # Arrange
    captured = REAL_BOX

    # Act
    result = prompt_line_text(captured)

    # Assert
    assert result == "rm -rf build\n&& git push --force"


def test_should_answer_empty_when_the_real_box_holds_no_draft():
    # Arrange
    captured = "──── Nahida ─\n❯ \n────────────────────\n  Nahida · $0.08 · ctx 6 · 5h 1\n"

    # Act
    result = prompt_line_text(captured)

    # Assert
    assert result == ""


def test_should_mark_the_visible_tail_once_when_a_long_draft_loses_its_head():
    # Arrange
    tail = "\n".join(f"line {index}" for index in range(300))
    captured = f"──── Nahida ─\n❯ {tail}\n────────────────────\n  Nahida · $0.08 · ctx 6 · 5h 1\n"

    # Act
    result = prompt_line_text(captured)

    # Assert
    assert result is not None
    assert result.startswith("earlier lines omitted\n")
    assert result.count("earlier lines omitted") == 1
    assert result.endswith("line 299")


def test_should_keep_a_pasted_rule_line_when_the_box_edge_is_later():
    # Arrange
    captured = (
        "──── Nahida ─\n"
        "❯ rm -rf build\n"
        "──────────\n"
        "  git push --force\n"
        "────────────────────────────────────\n"
        "  Nahida · $0.08 · ctx 6 · 5h 1\n"
    )

    # Act
    result = prompt_line_text(captured)

    # Assert
    assert result == "rm -rf build\n──────────\ngit push --force"


def test_should_strip_sgr_and_other_terminal_controls_from_the_text():
    # Arrange
    captured = "❯ echo \x1b[31mred\x1b[0m \x1b]52;c;ZXZpbA==\x07done"

    # Act
    result = prompt_line_text(captured)

    # Assert
    assert result == "echo red done"
