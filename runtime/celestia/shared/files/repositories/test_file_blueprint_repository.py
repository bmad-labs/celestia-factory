from celestia.shared.files.repositories.file_blueprint_repository import FileBlueprintRepository


def test_should_list_every_file_relative_to_the_blueprint_when_it_is_a_folder(tmp_path):
    # Arrange
    (tmp_path / "prds/prd-shop").mkdir(parents=True)
    (tmp_path / "prds/prd-shop/prd.md").write_text("prd\n")
    (tmp_path / "intent").mkdir()
    (tmp_path / "SPEC.md").write_text("spec\n")
    target = FileBlueprintRepository()

    # Act
    result = target.files(tmp_path)

    # Assert
    assert sorted(result) == ["SPEC.md", "prds/prd-shop/prd.md"]


def test_should_return_none_when_the_blueprint_is_not_a_folder(tmp_path):
    # Arrange
    (tmp_path / "file.md").write_text("x\n")
    paths = [tmp_path / "absent", tmp_path / "file.md"]
    target = FileBlueprintRepository()

    # Act
    result = [target.files(path) for path in paths]

    # Assert
    assert result == [None, None]


def test_should_skip_hidden_entries_and_node_modules_when_listing(tmp_path):
    # Arrange
    for path in [
        "intent/.DS_Store",
        ".git/HEAD",
        "prds/node_modules/x/prd.md",
        "prds/.hidden/prd.md",
        "prds/p.md",
    ]:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("x\n")
    target = FileBlueprintRepository()

    # Act
    result = target.files(tmp_path)

    # Assert
    assert result == ["prds/p.md"]


def test_should_list_a_hidden_root_folder_and_skip_hidden_entries_below_it_when_it_is_listed(tmp_path):
    # Arrange
    root = tmp_path / ".ai-artifacts" / "planning-artifacts"
    (root / "intent" / ".cache").mkdir(parents=True)
    (root / "intent" / "intent.md").write_text("intent\n")
    (root / "intent" / ".cache" / "x.md").write_text("x\n")
    (root / ".DS_Store").write_text("x\n")
    target = FileBlueprintRepository()

    # Act
    result = target.files(root)

    # Assert
    assert result == ["intent/intent.md"]
