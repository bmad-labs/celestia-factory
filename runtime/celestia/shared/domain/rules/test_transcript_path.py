from pathlib import Path

from celestia.shared.domain.rules.transcript_path import transcript_path


def test_should_slug_every_non_alphanumeric_character_when_the_transcript_path_is_built():
    # Arrange
    claude_config = Path("/Users/tannt/.celestia/tannt-shop/claude")
    cwd = Path("/Users/tannt/.celestia/tannt-shop/work/lab-1/story-1-2")

    # Act
    result = transcript_path(claude_config, cwd, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Assert
    assert result == Path(
        "/Users/tannt/.celestia/tannt-shop/claude/projects/"
        "-Users-tannt--celestia-tannt-shop-work-lab-1-story-1-2/6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5.jsonl"
    )
