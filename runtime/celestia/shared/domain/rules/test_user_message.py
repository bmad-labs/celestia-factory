import re
import time
from datetime import UTC, datetime

import pytest

from celestia.shared.domain.rules.user_message import (
    QUOTE_LIMIT,
    before_after,
    closed_fence,
    local_time,
    mention_problem,
    picture,
    plain_quote,
    raw_id_problem,
    reply_number,
    reply_table,
    technical_details,
)

RECORD_ID = "01a24939-546a-76a7-8299-9057865b81a1"


def test_should_mark_the_current_step_in_words_and_colour_when_the_picture_is_drawn():
    # Arrange
    steps = ("Write the code", "Review the code", "Merge it")

    # Act
    drawing = picture(steps, 2)

    # Assert
    assert drawing.startswith("```mermaid\nflowchart LR\n")
    assert '    s1["Write the code"]\n' in drawing
    assert '    s2["Review the code<br/>(we are here)"]\n' in drawing
    assert "    s1 --> s2 --> s3\n" in drawing
    assert "    class s2 current\n```" in drawing


def test_should_escape_every_special_character_when_a_step_label_holds_one():
    # Arrange
    steps = ('Say "hi" | <b>\n[now]; `x` #1', "end")

    # Act
    drawing = picture(steps, 2)

    # Assert
    [label] = re.findall(r's1\["(.*)"\]', drawing)
    assert re.fullmatch(r"(?:\w| |#\d+;)*", label)
    assert "#34;hi#34; #124; #60;b#62; #91;now#93;" in label


def test_should_keep_one_row_per_reply_when_a_cell_holds_special_characters():
    # Arrange
    options = ("Run `a | b`", "Use <details>\nor | wait")

    # Act
    table = reply_table(options, ("It runs.", "It waits."), 2)

    # Assert
    assert table.splitlines() == [
        "| Reply | Your choice | What happens |",
        "| --- | --- | --- |",
        "| **1** | Run `a \\| b` | It runs. |",
        "| **2** (recommended) | Use &lt;details> or &#124; wait | It waits. |",
    ]


def test_should_keep_the_block_closed_at_its_end_when_the_details_hold_a_closing_tag():
    # Arrange
    details = "before </details> after"

    # Act
    block = technical_details({"Story": "1-2", "Commit": None}, details)

    # Assert
    assert block.count("</details>") == 1
    assert block.endswith("</details>")
    assert "- Story: `1-2`" in block
    assert "Commit" not in block


def test_should_show_the_time_of_the_mac_when_the_moment_is_utc(monkeypatch):
    # Arrange
    monkeypatch.setenv("TZ", "Asia/Ho_Chi_Minh")
    time.tzset()
    moment = datetime(2026, 11, 3, 20, 5, tzinfo=UTC)

    # Act
    try:
        text = local_time(moment)
    finally:
        monkeypatch.undo()
        time.tzset()

    # Assert
    assert text == "Wednesday 4 November 2026 at 03:05"


@pytest.mark.parametrize(
    ("words", "number"),
    [
        ("2", 2),
        (" 2. ", 2),
        ("Option 2", 2),
        ("reply #1", 1),
        ("**2**", 2),
        ("3", None),
        ("0", None),
        ("not 2", None),
        ("2 hours", None),
        ("2 please", 2),
        ("No. 2", 2),
        ("Reply 2: thanks", 2),
        ("2?", None),
        ("-2", None),
        ("2 days from now", None),
        ("1. 2", None),
        ("", None),
    ],
)
def test_should_read_a_reply_number_only_when_the_words_are_the_number_alone(words, number):
    # Arrange
    count = 2

    # Act
    found = reply_number(words, count)

    # Assert
    assert found == number


@pytest.mark.parametrize(
    "text",
    [
        f"See {RECORD_ID}.",
        f"See {RECORD_ID.upper()}.",
        f"Inline `{RECORD_ID}` code",
        f"```\nx\n```\nthen {RECORD_ID}",
        f"<details>x</details> then {RECORD_ID}",
        f"<details> never closed {RECORD_ID}",
    ],
)
def test_should_quote_the_id_when_a_text_shows_one_to_the_user(text):
    # Arrange
    target = raw_id_problem

    # Act
    problem = target(text)

    # Assert
    assert RECORD_ID in problem.lower()
    assert "describe the thing in words" in problem
    assert "`<details>` block or a fenced code block" in problem


@pytest.mark.parametrize(
    "text",
    [
        "Plain words",
        f"```json\n{RECORD_ID}\n```",
        f"~~~\n{RECORD_ID}\n~~~\nafter",
        f"````\n```\n{RECORD_ID}\n```\n````",
        f"> ```\n> {RECORD_ID}\n> ```",
        f"```\n{RECORD_ID}",
        f"- ```\n  {RECORD_ID}\n  ```",
        f"1. ~~~\n   {RECORD_ID}\n   ~~~",
        f"<details>\n<summary>Technical details</summary>\n\n{RECORD_ID}\n</details>",
        "A version 4 id: 6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    ],
)
def test_should_accept_the_text_when_no_id_reaches_the_reader(text):
    # Arrange
    target = raw_id_problem

    # Act
    problem = target(text)

    # Assert
    assert problem is None


def test_should_hide_ids_and_name_the_agents_when_another_agents_words_are_quoted():
    # Arrange
    text = f"lab-1-dev:\n did `{RECORD_ID}` at d049ace9091d <b> for po, defaced 1234567 " + "x" * 400

    # Act
    quote = plain_quote(text, {"lab-1-dev": "Albedo", "po": "the Product Owner"})

    # Assert
    assert quote.startswith(
        "Albedo: did '(an id)' at (a commit) &lt;b> for the Product Owner, defaced 1234567 x"
    )
    assert len(quote.replace("&lt;", "<")) == QUOTE_LIMIT
    assert quote.endswith("…")


@pytest.mark.parametrize("tag", ["</DETAILS>", "</details >", "<details>"])
def test_should_make_the_tag_inert_when_the_details_hold_one_in_another_spelling(tag):
    # Arrange
    details = f"before {tag} after"

    # Act
    block = technical_details({}, details)

    # Assert
    assert f"&lt;{tag[1:]}" in block
    assert block.count("<details>") == 1


@pytest.mark.parametrize(
    ("text", "closed"),
    [
        ("plain", "plain"),
        ("```py\nx", "```py\nx\n```"),
        ("```\nx\n```", "```\nx\n```"),
        ("~~~\n```\nx", "~~~\n```\nx\n~~~"),
        ("````\n```\nx", "````\n```\nx\n````"),
    ],
)
def test_should_close_only_an_open_fence_when_a_text_holds_code(text, closed):
    # Arrange
    target = closed_fence

    # Act
    result = target(text)

    # Assert
    assert result == closed


def test_should_keep_the_block_closed_when_the_details_leave_a_fence_open():
    # Arrange
    details = "```\nopen"

    # Act
    block = technical_details({}, details)

    # Assert
    assert "```\nopen\n```\n" in block
    assert block.endswith("</details>")


def test_should_use_neutral_words_when_a_quoted_time_is_in_no_calendar():
    # Arrange
    text = "due 2026-13-45T99:99:00Z"

    # Act
    quote = plain_quote(text, {})

    # Assert
    assert quote == "due (a time)"


def test_should_make_mentions_and_images_inert_when_a_message_is_quoted():
    # Arrange
    text = "ask @bob ![x](https://a.example/b.png) about #12"

    # Act
    quote = plain_quote(text, {})

    # Assert
    assert quote == "ask @\u200bbob !\\[x](https://a.example/b.png) about #12"


@pytest.mark.parametrize(
    "text",
    [
        "@octocat please merge",
        "Ask (@OctoCat).",
        "a\n\n> @octocat: yes",
        "_@octocat_ and __@octocat__",
        "Use ` here.\n\n@octocat please merge.\n\nThen ` there",
        "see`x`@octocat",
        "I close it. ```\n@octocat\n```",
    ],
)
def test_should_refuse_the_text_when_it_mentions_the_user(text):
    # Arrange
    target = mention_problem

    # Act
    problem = target(text, "octocat")

    # Assert
    assert "mentions the User" in problem


@pytest.mark.parametrize(
    "text",
    [
        "octocat wrote it",
        "@octocat-bot and @octocats",
        "me@octocat.example",
        "https://example.com/@octocat",
        "Use `@octocat` in the file.",
        "Use ``a ` @octocat`` and `C:\\\\@octocat`.",
        "Import @octocat/tools, or ask @octocat_corp.",
        "```\n* @octocat\n```",
    ],
)
def test_should_accept_the_text_when_github_notifies_no_user(text):
    # Arrange
    target = mention_problem

    # Act
    problem = target(text, "octocat")

    # Assert
    assert problem is None


def test_should_draw_the_old_steps_above_the_new_ones_when_a_change_is_shown():
    # Arrange
    target = before_after

    # Act
    drawing = target(("One question", 'It says: "none"'), ("Two questions",))

    # Assert
    assert drawing.startswith("```mermaid\nflowchart TB\n")
    assert drawing.index('subgraph before["Before"]') < drawing.index('subgraph after["After this change"]')
    assert "before1 --> before2" in drawing
    assert 'before2["It says#58; #34;none#34;"]' in drawing
    assert "after1 -->" not in drawing
    assert drawing.endswith("```")


def test_should_describe_the_steps_and_the_current_one_when_the_picture_is_drawn():
    # Arrange
    steps = ("Write the code", "Review the code.")

    # Act
    lines = picture(steps, 2).splitlines()

    # Assert
    assert lines[1:4] == [
        "flowchart LR",
        "    accTitle: Where the work is now",
        "    accDescr: Step 1 is Write the code. Step 2 is Review the code (we are here).",
    ]


def test_should_describe_both_rows_when_a_change_is_shown():
    # Arrange
    target = before_after

    # Act
    lines = target(("Locked",), ("Open for 15 minutes",)).splitlines()

    # Assert
    assert lines[1:4] == [
        "flowchart TB",
        "    accTitle: Before and after this change",
        "    accDescr: Before this change. Step 1 is Locked. After this change. Step 1 is Open for 15 minutes.",
    ]


@pytest.mark.parametrize(
    "draw", [lambda step: picture((step, "end"), 2), lambda step: before_after((step,), ("end",))]
)
def test_should_keep_the_description_plain_and_on_one_line_when_a_step_holds_special_characters(draw):
    # Arrange
    step = 'Say "hi":\n<b>50%</b>; {now} #1'

    # Act
    drawing = draw(step)

    # Assert
    [description] = re.findall(r"^    accDescr: (.*)$", drawing, re.MULTILINE)
    assert "Step 1 is Say hi b 50% /b now 1." in description
