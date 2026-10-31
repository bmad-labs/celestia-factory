from celestia.shared.domain.rules.record_files import (
    agent_dir,
    channel_file,
    is_snapshot_path,
    record_field,
    record_globs,
    record_source,
)


def test_should_read_the_shared_log_when_the_record_is_not_an_agents_own():
    # Arrange
    target = record_source

    # Act
    path = target("help")

    # Assert
    assert path == "help/requests.jsonl"


def test_should_read_the_callers_log_when_the_record_is_one_agents_own():
    # Arrange
    target = record_source

    # Act
    path = target("diary", agent_id="po")

    # Assert
    assert path == "agents/po/diary/entries.jsonl"


def test_should_read_the_lab_folder_when_the_agent_is_a_lab_agent():
    # Arrange
    target = record_source

    # Act
    path = target("memory", agent_id="lab-2-validator")

    # Assert
    assert path == "labs/lab-2/agents/lab-2-validator/memory/entries.jsonl"


def test_should_read_the_agents_handover_notes_when_the_name_is_handover():
    # Arrange
    target = record_source

    # Act
    path = target("handover", agent_id="review-lead")

    # Assert
    assert path == "agents/review-lead/handover/notes.jsonl"


def test_should_read_the_runs_folder_when_the_record_is_of_one_story():
    # Arrange
    target = record_source

    # Act
    path = target("run-state", story_id="1-2")

    # Assert
    assert path == "runs/1-2/state.jsonl"


def test_should_read_the_second_holdout_file_when_the_staging_results_are_asked():
    # Arrange
    target = record_source

    # Act
    staging = target("staging-holdouts")
    story = target("holdouts", story_id="1-2")

    # Assert
    assert (staging, story) == ("grades/staging-holdouts.jsonl", "runs/1-2/holdouts.jsonl")


def test_should_drop_the_lab_prefix_when_the_channel_belongs_to_a_lab():
    # Arrange
    target = channel_file

    # Act
    lab = target("lab-1-general")
    factory = target("general")

    # Assert
    assert (lab, factory) == ("labs/lab-1/channels/general.jsonl", "channels/general.jsonl")


def test_should_scan_every_agent_folder_when_a_record_is_shown_by_id():
    # Arrange
    target = record_globs

    # Act
    patterns = target("handover")

    # Assert
    assert patterns == (
        "agents/*/handover/notes.jsonl",
        "labs/lab-*/agents/*/handover/notes.jsonl",
    )


def test_should_scan_the_channel_files_when_a_channel_message_is_shown_by_id():
    # Arrange
    target = record_globs

    # Act
    patterns = target("channel")

    # Assert
    assert patterns == ("channels/*.jsonl", "labs/lab-*/channels/*.jsonl")


def test_should_scan_the_run_folders_when_a_story_record_is_shown_by_id():
    # Arrange
    target = record_globs

    # Act
    patterns = target("holdouts")

    # Assert
    assert patterns == ("runs/*/holdouts.jsonl",)


def test_should_name_no_file_when_the_record_name_is_not_in_the_catalog():
    # Arrange
    target = record_source

    # Act
    path = target("nope")

    # Assert
    assert path is None


def test_should_name_no_file_when_a_story_record_has_no_story():
    # Arrange
    target = record_source

    # Act
    path = target("grades")

    # Assert
    assert path is None


def test_should_name_the_story_field_when_the_record_needs_one():
    # Arrange
    target = record_field

    # Act
    field = target("cost")

    # Assert
    assert field == "story_id"


def test_should_name_no_field_when_the_file_is_fixed():
    # Arrange
    target = record_field

    # Act
    field = target("decisions")

    # Assert
    assert field is None


def test_should_refuse_the_path_when_it_leaves_the_factory_folder():
    # Arrange
    target = is_snapshot_path

    # Act
    allowed = target("../secrets.json")

    # Assert
    assert allowed is False


def test_should_refuse_the_path_when_it_is_a_log():
    # Arrange
    target = is_snapshot_path

    # Act
    allowed = target("agents/po/diary/entries.jsonl")

    # Assert
    assert allowed is False


def test_should_refuse_the_path_when_it_is_in_the_archive():
    # Arrange
    target = is_snapshot_path

    # Act
    allowed = target("archive/control.json")

    # Assert
    assert allowed is False


def test_should_serve_the_page_when_the_path_is_a_wiki_page():
    # Arrange
    target = is_snapshot_path

    # Act
    allowed = target("wiki/decisions.md")

    # Assert
    assert allowed is True


def test_should_place_the_shared_agent_when_the_id_is_not_a_lab_id():
    # Arrange
    target = agent_dir

    # Act
    folder = target("operations-director")

    # Assert
    assert folder == "agents/operations-director"
