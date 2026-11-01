import pytest

from celestia.shared.api.impl.pyyaml_parser import PyYamlParser


def test_should_parse_a_mapping_when_the_text_is_yaml():
    # Arrange
    target = PyYamlParser()
    text = "version: 1\nstories:\n  - id: 1-1\n"

    # Act
    document = target.parse(text)

    # Assert
    assert document == {"version": 1, "stories": [{"id": "1-1"}]}


def test_should_answer_none_when_the_text_is_empty():
    # Arrange
    target = PyYamlParser()
    text = ""

    # Act
    document = target.parse(text)

    # Assert
    assert document is None


def test_should_refuse_the_second_value_when_a_key_repeats():
    # Arrange
    target = PyYamlParser()
    text = "version: 1\nstories: [a]\nstories: [b]\n"

    # Act
    act = lambda: target.parse(text)

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "stories" in str(raised.value)
    assert "line 3" in str(raised.value)


def test_should_refuse_the_repeat_when_a_nested_mapping_repeats_a_key():
    # Arrange
    target = PyYamlParser()
    text = "stories:\n  - id: 1-1\n    id: 1-2\n"

    # Act
    act = lambda: target.parse(text)

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "id" in str(raised.value)


def test_should_refuse_the_text_when_it_is_not_yaml():
    # Arrange
    target = PyYamlParser()
    text = "stories: [1-1\n"

    # Act
    act = lambda: target.parse(text)

    # Assert
    with pytest.raises(ValueError):
        act()


def test_should_load_the_merged_keys_when_the_document_uses_a_merge_key():
    # Arrange
    target = PyYamlParser()
    text = "base: &base\n  unit: epic-1\nstory:\n  <<: *base\n  title: A Story\n"

    # Act
    document = target.parse(text)

    # Assert
    assert document == {
        "base": {"unit": "epic-1"},
        "story": {"unit": "epic-1", "title": "A Story"},
    }
